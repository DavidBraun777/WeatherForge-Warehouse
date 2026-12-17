"""Negative cases exercise release controls offline with generated markers."""
import base64
import hashlib
import json
from pathlib import Path
import tempfile
import unittest

if __package__:
    from . import security
else:
    import security


def document(code="const x = 1", extra="", assets=None):
    digest = base64.b64encode(hashlib.sha256(code.encode()).digest()).decode()
    records = {"base": "https://github.com/DavidBraun777/WeatherForge-Warehouse/blob/" + "a" * 40,
               "downloads": assets if assets is not None else dict.fromkeys(security.DOWNLOADS, "YQ==")}
    return f"""<!doctype html><html><head>
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'sha256-{digest}';
style-src 'unsafe-inline'; img-src 'none'; connect-src 'none'; object-src 'none';
base-uri 'none'; form-action 'none'; frame-src 'none'; worker-src 'none'">
</head><body><a href="#map">Map</a><svg><path fill="url(#hatch)"/></svg>{extra}
<script id="records" type="application/json">{json.dumps(records)}</script>
<script>{code}</script></body></html>"""


class SecurityTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.data = Path(folder.name)
        for name in security.DOWNLOADS:
            (self.data / name).write_bytes(b"a")

    def test_policy_binds_script_and_forbids_remote_connections(self):
        valid = document()
        security.check_html(valid, self.data)
        for changed in (valid.replace("x = 1", "x = 2"), valid.replace("connect-src 'none'", "connect-src *"),
                        valid.replace("Content-Security-Policy", "refresh"), document("fetch('/data')"),
                        valid.replace("a" * 40, "master"),
                        document("navigator.sendBeacon('/log')"), document("new WebSocket('wss://example.org')")):
            with self.assertRaises(ValueError):
                security.check_html(changed, self.data)

    def test_active_content_and_untrusted_navigation_fail(self):
        for tag in ('<img src="/track">', '<iframe></iframe>', '<form></form>', '<script>1</script>',
                    '<svg onload="f()"></svg>', '<a href="javascript:alert(1)">x</a>',
                    '<a href="https://github.com@other.example/">x</a>',
                    '<a href="https://github.com/" target="_blank">x</a>',
                    '<style>div {background: url("https://example.org/x")}</style>'):
            with self.subTest(tag=tag), self.assertRaises(ValueError):
                security.check_html(document(extra=tag), self.data)

    def test_only_exact_downloads_pass(self):
        for name in ("extra.txt", "county_hazard_rank.parquet"):
            assets = dict.fromkeys(security.DOWNLOADS, "YQ==")
            assets[name] = "Yg=="
            with self.assertRaises(ValueError):
                security.check_html(document(assets=assets), self.data)

    def test_source_scan_blocks_key_patterns_without_printing_them(self):
        security.scan_sources(self.data)
        for marker in ("AI" + "za" + "a" * 35, "ya" + "29." + "x" * 20,
                       json.dumps({"type": "service_" + "account"}), "-----BEGIN " + "PRIVATE KEY-----"):
            (self.data / "example.txt").write_text(marker)
            with self.assertRaises(ValueError) as failure:
                security.scan_sources(self.data)
            self.assertNotIn(marker, str(failure.exception))

    def test_stage_is_an_exact_copy_with_an_empty_marker(self):
        stage = self.data / "site"
        stage.mkdir()
        (stage / ".nojekyll").touch()
        (stage / "index.html").write_bytes(b"verified")
        security.check_stage(stage, b"verified")
        with self.assertRaises(ValueError):
            security.check_stage(stage, b"other")
        (stage / ".env").touch()
        with self.assertRaises(ValueError):
            security.check_stage(stage, b"verified")


if __name__ == "__main__":
    unittest.main()
