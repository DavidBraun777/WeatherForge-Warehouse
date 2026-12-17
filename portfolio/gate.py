"""Validate the offline atlas, or stage a complete release in a new directory."""
import argparse
from pathlib import Path
import subprocess
import sys


ROOT = Path(__file__).resolve().parents[1]
PORTFOLIO = ROOT / "portfolio"
SERVING = PORTFOLIO / "data/serving.json"


def run(*command):
    print("+", *command, flush=True)
    subprocess.run(command, cwd=ROOT, check=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stage", type=Path, metavar="NEW_DIRECTORY",
                        help="Requires the full verified BigQuery export. Never deploys.")
    dest = parser.parse_args().stage
    if dest is not None:
        if dest.exists() or dest.is_symlink():
            parser.error("Choose a new directory. Existing paths will not be overwritten.")
    if not SERVING.is_file():
        parser.error("Import the full SQL 13 export with portfolio/serving.py first.")

    python = sys.executable
    run(python, "portfolio/serving.py", "--check")

    run(python, "portfolio/parquet_exports.py", "--check")
    run(python, "portfolio/episode.py", "--check")
    run(python, "portfolio/security.py", "--check")

    for suite in ("tests", "product", "portfolio"):
        if not any((ROOT / suite).glob("test_*.py")):
            parser.error(f"No test files found in {suite}")
        run(python, "-m", "unittest", "discover", "-s", suite, "-v")
    run(python, "product/build_report.py", "--check")
    for js in ("app.js", "case.js", "orbit.js"):
        run("node", "--check", f"portfolio/{js}")
    run(python, "portfolio/build.py", "--check")

    if dest is None:
        print("Checks passed. No files staged.")
        return

    # Whitelist the verified static entry point. Never copy the repository tree.
    page = (PORTFOLIO / "index.html").read_bytes()
    if not page.strip():
        parser.error("Refusing to stage an empty page.")
    dest.mkdir(exist_ok=False)
    (dest / ".nojekyll").touch(exist_ok=False)
    (dest / "index.html").write_bytes(page)
    run(python, "portfolio/security.py", "--check", "--stage", str(dest.resolve()))
    print(f"Verified release staged at {dest}. Nothing has been published.")


if __name__ == "__main__":
    try:
        main()
    except subprocess.CalledProcessError as exc:
        sys.exit(exc.returncode)
