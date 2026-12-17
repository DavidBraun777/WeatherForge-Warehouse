"""Check the public atlas and release directory locally. No credentials required."""
import argparse
import base64
import hashlib
import json
import os
from pathlib import Path
import re
from urllib.parse import urlsplit

from lxml import html

BASE = Path(__file__).resolve().parent
DOWNLOADS = {"county_hazard_month.parquet", "county_hazard_rank.parquet", "snapshot_manifest.json"}
# These are visible navigation links. Nothing should be fetched during exploration.
HOSTS = {"github.com", "www.dbraun.io", "dbraun.io"}
BLOCKED_TAGS = set("base link img image iframe frame frameset object embed form audio video source track".split())
ACTIVE_ATTRS = set("src srcset srcdoc ping action formaction poster background manifest".split())
REMOTE_CSS = re.compile(r"""@import\b|url\(\s*['"]?(?![\s'"#])""", re.I)
NETWORK_JS = re.compile(
    r"\b(?:fetch|XMLHttpRequest|WebSocket|EventSource|sendBeacon|Worker|SharedWorker|importScripts|"
    r"RTCPeerConnection|WebTransport|import|eval|Function|open)\s*\(|\bserviceWorker\b|"
    r"\b(?:(?:document|window)\.location|location\.href)\s*=(?!=)|\blocation\.(?:assign|replace)\s*\(|"
    r"\b(?:bigquery|oauth2|iamcredentials)\.googleapis\.com\b")
# Deliberately narrow. A project ID, event ID or SHA-256 digest is public metadata.
CREDENTIAL = re.compile(
    rb"-----BEGIN (?:[A-Z0-9 ]+ )?PRIVATE KEY-----|\bAIza[\w-]{35}\b|"
    rb"\bya29\.[\w.-]{15,}|\bgh[pousr]_[A-Za-z0-9]{30,}|\bgithub_pat_[\w]{30,}|"
    rb"""(?i:["'](?:private_key|client_secret|refresh_token|access_token)["']\s*:\s*["'][^"']+["']|"""
    rb"""["']type["']\s*:\s*["'](?:service_account|authorized_user)["']|"""
    rb"\bBearer\s+[\w.-]{20,})")


def require(ok, message):
    if not ok:
        raise ValueError(message)


def scan_sources(directory=BASE):
    def fail(error):
        raise error

    for parent, dirs, files in os.walk(directory, onerror=fail):
        dirs[:] = [d for d in dirs if d not in {".venv", "venv", "__pycache__", ".pytest_cache"}]
        for name in dirs + files:
            path = Path(parent) / name
            require(not path.is_symlink(), "Symlink in public source tree")
        for name in files:
            path = Path(parent) / name
            require(path.is_file(), "Unexpected entry in public source tree")
            require(not name.lower().endswith((".pem", ".p12", ".pfx", ".key", ".env"))
                    and not name.startswith(".env."), "Remove local key or environment file")
            # Never include a matched string or source line in CI logs.
            require(not CREDENTIAL.search(path.read_bytes()), f"Possible credential in {path.name}")


def check_link(value):
    if value.startswith("#"):
        return
    url = urlsplit(value)
    require(url.scheme == "https" and url.netloc in HOSTS and not url.query
            and not re.search(r"[\x00-\x20\\]", value), "Unapproved navigation target")


def check_html(source, data_dir=BASE / "data"):
    require(not CREDENTIAL.search(source.encode()), "Possible credential in HTML")
    doc = html.document_fromstring(source)
    scripts = doc.xpath("//script")
    require(len(scripts) == 2 and scripts[0].get("type") == "application/json"
            and scripts[0].get("id") == "records" and not scripts[1].attrib,
            "Expected one data block and one inline script")
    code = scripts[1].text or ""
    require(code.strip() and not NETWORK_JS.search(code), "Unexpected active script or network call")
    digest = base64.b64encode(hashlib.sha256(code.encode()).digest()).decode("ascii")
    expected = {"default-src 'none'", "style-src 'unsafe-inline'", f"script-src 'sha256-{digest}'",
                "img-src 'none'", "connect-src 'none'", "object-src 'none'", "base-uri 'none'",
                "form-action 'none'", "frame-src 'none'", "worker-src 'none'"}
    policies = doc.xpath("//meta[@http-equiv]")
    require(len(policies) == 1 and policies[0].get("http-equiv").lower() == "content-security-policy"
            and policies[0].getparent().tag == "head"
            and not policies[0].xpath("preceding::style | preceding::script"),
            "Missing or misplaced Content Security Policy")
    directives = [d.strip() for d in policies[0].get("content", "").split(";") if d.strip()]
    require(len(directives) == len(expected) and set(directives) == expected,
            "Unexpected Content Security Policy or script digest")

    for node in doc.iter():
        if not isinstance(node.tag, str):
            continue
        require(node.tag not in BLOCKED_TAGS, "Active resources and forms are forbidden")
        for attr, value in node.attrib.items():
            require(attr not in ACTIVE_ATTRS and not attr.startswith("on"), "Active attribute")
            if attr in ("href", "xlink:href"):
                if node.tag == "a":
                    check_link(value)
                else:
                    require(value.startswith("#"), "External resource link")
            require(not REMOTE_CSS.search(value), "External CSS resource")
        if node.tag == "style":
            require(not REMOTE_CSS.search(node.text or ""), "External CSS resource")
        if node.get("target") == "_blank":
            require("noopener" in node.get("rel", "").split(), "Missing opener isolation")

    records = json.loads(scripts[0].text or "{}")
    require(re.fullmatch(r"https://github\.com/DavidBraun777/WeatherForge-Warehouse/blob/[0-9a-f]{40}",
                         records.get("base", "")), "Unpinned or unexpected evidence link")
    assets = records.get("downloads", {})
    require(set(assets) == DOWNLOADS, "Unexpected download set")
    for name in DOWNLOADS:
        file = data_dir / name
        require(file.is_file() and not file.is_symlink() and
                base64.b64decode(assets[name], validate=True) == file.read_bytes(),
                f"Embedded download does not match {name}")


def check_stage(directory, checked):
    require(directory.is_dir() and not directory.is_symlink(), "Expected a real staging directory")
    items = list(directory.iterdir())
    require({p.name for p in items} == {"index.html", ".nojekyll"} and
            all(p.is_file() and not p.is_symlink() for p in items), "Unexpected staged contents")
    require((directory / ".nojekyll").stat().st_size == 0 and
            (directory / "index.html").read_bytes() == checked, "Staged content changed")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", required=True)
    parser.add_argument("--stage", type=Path, help="Also verify this staged directory")
    args = parser.parse_args()
    try:
        scan_sources()
        index = BASE / "index.html"
        check_html(index.read_text(encoding="utf-8"))
        if args.stage is not None:
            check_stage(args.stage, index.read_bytes())
    except (ValueError, OSError, TypeError, AttributeError) as exc:
        parser.exit(1, f"Atlas safety check failed: {exc}\n")
    print("PASS | credential patterns, offline content policy, downloads and release boundary")
