# macOS builds and releases

[Stable download](https://github.com/shoal-rat/econoclast/releases/latest) · [Previews and older versions](https://github.com/shoal-rat/econoclast/releases) · [Build history](https://github.com/shoal-rat/econoclast/actions/workflows/ci.yml)

Use the Apple silicon DMG on macOS 14 or later. Each preview identifies its exact source commit. The version inside the app is the package version and can be the same across several previews. Download the matching DMG and checksum from **one release**, then run the checksum command shown in its release notes from the download directory. The app is ad-hoc signed, the DMG is unsigned, and neither has Apple notarization.

## Publishing

- A pull request runs the Python matrix, desktop checks and the existing `python tools/macos/build.py` on an Apple silicon runner. It cannot publish a release.
- After merge to `main`, all checks run again. The build verifies the app inside the mounted image. Only the DMG and its SHA-256 file pass to the release job.
- To cut a stable release, update `pyproject.toml` and `src/econoclast/version.py` together to a new `MAJOR.MINOR.PATCH`. CI creates `vMAJOR.MINOR.PATCH` and publishes it in that same run. A matching stable tag pushed for a commit on main also works.
- When the version tag already belongs to a different commit, a merge produces `vMAJOR.MINOR.PATCH-pre.<full commit SHA>`. Previews leave the latest stable download in place.
- To retry, open **Actions → CI** and rerun the original workflow or select **Run workflow** on main or the matching stable tag. An existing public release stays intact. A matching automation draft can resume after interruption. Inspect conflicting drafts or failed uploads before retrying.

Local builds need Xcode command line tools, Python 3.10+ and `uv`. Run `python3 tools/macos/build.py` from the repository root. The build creates an app and a disk image in `dist/` without installing them.
