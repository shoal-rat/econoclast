#!/usr/bin/env python3
"""Build a local preview using the signed 2.1.0 bundle already in dist/.

Run with Python 3.10+ on macOS. No installation, downloads, DMG, notarization or
release build. This is for Python and web changes with unchanged dependencies.
--check rehearses the same build and removes its temporary copy on exit.
"""

from __future__ import annotations

import argparse
import base64
import csv
import hashlib
import plistlib
import shutil
import sys
import tempfile
from pathlib import Path

import build

SOURCE = build.ROOT / "src" / "econoclast"
BASE = build.DIST / "Econoclast.app"
BUNDLE_ID = "io.github.shoal-rat.econoclast"
VERSION = "2.1.0"
NAME = "Econoclast Preview"


def package_files(root: Path) -> dict[Path, bytes]:
    """Mirror package sources and web assets, ignoring caches and hidden files."""
    files = {}
    for item in sorted(root.rglob("*")):
        path = item.relative_to(root)
        if any(part.startswith(".") or part == "__pycache__" for part in path.parts):
            continue
        if item.is_symlink():
            sys.exit(f"unexpected link in package: {path}")
        if item.is_file() and (item.suffix == ".py" or path == Path("py.typed")
                               or path.parts[:2] == ("app", "web")):
            files[path] = item.read_bytes()
    return files


def refresh_package(site: Path, sources: dict[Path, bytes]) -> None:
    """Replace the entire staged package, including old unchecked-hash bytecode."""
    package = site / "econoclast"
    record = site / f"econoclast-{VERSION}.dist-info" / "RECORD"
    if not package.is_dir() or not record.is_file():
        sys.exit("unexpected bundle package layout")
    shutil.rmtree(package)
    with record.open(newline="", encoding="utf-8") as fh:
        rows = [row for row in csv.reader(fh) if not row[0].startswith("econoclast/")]
    for rel, data in sources.items():
        dest = package / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(data)
        digest = base64.urlsafe_b64encode(hashlib.sha256(data).digest()).decode().rstrip("=")
        rows.append([dest.relative_to(site).as_posix(), f"sha256={digest}", str(len(data))])
    with record.open("w", newline="", encoding="utf-8") as fh:
        csv.writer(fh).writerows(rows)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="test only, keep no preview")
    args = parser.parse_args()
    if sys.platform != "darwin" or not BASE.is_dir() or BASE.resolve() != BASE:
        sys.exit(f"need a local macOS bundle at {BASE}")
    info = plistlib.loads((BASE / "Contents" / "Info.plist").read_bytes())
    if (info["CFBundleIdentifier"] != BUNDLE_ID or info["CFBundleShortVersionString"] != VERSION
            or build.read_version() != VERSION):
        sys.exit(f"expected matching Econoclast {VERSION} sources and bundle")
    build.step("verify the original bundle")
    build.run("/usr/bin/codesign", "--verify", "--deep", "--strict", str(BASE))
    sources = package_files(SOURCE)
    digest = hashlib.sha256()
    for path, data in sources.items():
        digest.update(path.as_posix().encode() + b"\0" + hashlib.sha256(data).digest())
    revision = digest.hexdigest()
    dest = build.DIST / f"{NAME}-{revision[:12]}.app"
    with tempfile.TemporaryDirectory(prefix=".preview-", dir=build.DIST) as stage:
        app = Path(stage) / dest.name
        build.step(f"copy runtime, refresh {len(sources)} source and web files ({revision[:12]})")
        build.run("/usr/bin/ditto", str(BASE), str(app))
        contents = app / "Contents"
        pyhome = contents / "Resources" / "python"
        site = pyhome / "lib" / f"python{build.PY_VERSION}" / "site-packages"
        if any(p.is_symlink() and not p.resolve().is_relative_to(app) for p in app.rglob("*")):
            sys.exit("staged bundle contains an external link")
        refresh_package(site, sources)
        info.update(CFBundleName=NAME, CFBundleDisplayName=NAME,
                    CFBundleIdentifier=f"{BUNDLE_ID}.preview", EconoclastSourceSHA256=revision)
        (contents / "Info.plist").write_bytes(plistlib.dumps(info))
        py = str(pyhome / "bin" / f"python{build.PY_VERSION}")
        env = {"HOME": stage, "PATH": "/usr/bin:/bin", "PYTHONDONTWRITEBYTECODE": "1"}
        build.run(py, "-I", "-B", "-m", "compileall", "-q", "--invalidation-mode", "unchecked-hash",
                  "-s", str(pyhome), "-p", f"/{dest.name}/Contents/Resources/python",
                  str(site / "econoclast"), env=env)
        build.step("ad-hoc sign the copy and smoke-test its interpreter and launcher")
        # Nested binaries are untouched and already signed in the verified original.
        build.run("/usr/bin/codesign", "--force", "--sign", "-", "--timestamp=none", str(app))
        build.run(py, "-I", "-B", "-c", build.SMOKE, str(SOURCE / "app" / "web"), env=env)
        build.smoke_launcher(contents / "MacOS" / build.APP_NAME)
        build.run("/usr/bin/codesign", "--verify", "--deep", "--strict", str(app))
        if package_files(site / "econoclast") != sources:
            sys.exit("preview package differs from the source snapshot")
        if args.check:
            print("Snapshot checks passed. Temporary copy will be removed.")
        elif package_files(SOURCE) != sources:
            sys.exit("source changed during the build, run again with stable sources")
        elif dest.exists() or dest.is_symlink():
            sys.exit(f"already exists, leaving untouched: {dest}")
        else:
            app.rename(dest)
            print(f"Preview verified: {dest}")


if __name__ == "__main__":
    main()
