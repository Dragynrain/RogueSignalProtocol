# Rogue Signal Protocol - Build Guide

How to build the game locally and what the build scripts do. For the full
release procedure (version bump, tagging, GitHub release, itch.io, AUR) follow
[docs/RELEASE_CHECKLIST.md](../docs/RELEASE_CHECKLIST.md).

## Quick Start (Windows)

```bat
build\build.bat                    :: release build, date-named archive
build\build.bat beta               :: beta build (debug logging on)
build\build.bat release 1.0.1      :: release build, version-named archive
```

Usage: `build.bat [alpha|beta|release] [version]`. The type defaults to
`release`. Requires the project venv (`.venv\Scripts\python.exe`) and 7-Zip at
`C:\Program Files\7-Zip\7z.exe`.

`build.bat` does the following:

1. Regenerates the wiki from game data (`docs\generate_wiki.py`). A failure here
   is a warning, not an error.
2. Deletes `dist\` and `build\RogueSignalProtocol\`.
3. Runs PyInstaller with `RogueSignalProtocol.spec`.
4. Copies the game data and assets into `dist\`.
5. For `alpha` and `beta`, writes `dist\debug_mode.flag`.
6. Zips `dist\` to `releases\RogueSignalProtocol_<type>_<YYYY-MM-DD>.zip`, or
   `releases\RogueSignalProtocol_<type>_<version>.zip` when a version is given,
   and writes a matching `.sha256` file.

## What Ends Up in dist/

```
dist/
├── RogueSignalProtocol.exe
├── README.txt
├── LICENSE
├── game_content.json
├── game_rules.json
├── narrative_content.json
├── graphics_tiles.json
├── default_bindings.json
├── KreativeSquare.ttf
├── logo.png
├── debug_mode.flag       (alpha/beta only)
├── graphics/
├── sound/
└── music/
```

The console window is disabled in both spec files (`console=False`).

## Build Types and Logging

| Type | debug_mode.flag | Log level | Log file |
|------|-----------------|-----------|----------|
| alpha | written | DEBUG | `game_debug.log` |
| beta | written | DEBUG | `game_debug.log` |
| release | not written | WARNING | `game_errors.log` |

At startup the game changes to the executable's directory and checks for
`debug_mode.flag` there (`RogueSignalProtocol.py`). The build type only decides
whether that file is shipped. Anyone can switch modes by creating or deleting
the file next to the executable and restarting; `README.txt` explains this to
players under "ADVANCED - LOGGING CONTROL".

Logs are written to `<data dir>/logs/`. The data dir is the executable's folder
when it is writable (portable mode). Otherwise it is
`%LOCALAPPDATA%\RogueSignalProtocol` on Windows or
`~/.local/share/RogueSignalProtocol` on Linux (`src/rsp/core/file_paths.py`).
Both log files are overwritten each session.

The first log line says which mode is active: `Game started in DEBUG mode`, or
`Game started in RELEASE mode (errors logged to ...)`.

`build.bat` does not write `build_info.txt`. Only the CI workflow does.

When running from source (`.venv\Scripts\python.exe RogueSignalProtocol.py`),
create `debug_mode.flag` in the project root to get debug logs.

## CI Builds (GitHub Actions)

`.github/workflows/release.yml` runs when a GitHub release is published, or
manually through workflow_dispatch with a `build_type` input (default
`release`) and a `version` input. It builds Windows and Linux, smoke-tests the
binaries, writes `build_info.txt`, and attaches these files to the release:

- `RogueSignalProtocol-<version>-Windows.zip`
- `RogueSignalProtocol-<version>-Linux.tar.gz`
- `RogueSignalProtocol-<version>-x86_64.AppImage`

On published releases it also pushes all three to itch.io, but only when the
repo variable `ENABLE_ITCH_PUSH` is `true`. Linux packaging details are in
[packaging/linux/README.md](../packaging/linux/README.md).

## itch.io (butler)

The Windows scripts look for butler at `build\butler\butler.exe`, then on PATH.
Run `butler login` once. Channels:

- `windows` - Windows zip
- `linux` - Linux tarball
- `linux-appimage` - AppImage

## Scripts in build/

| Script | What it does |
|--------|--------------|
| `build.bat [type] [version]` | Windows build, described above. |
| `build-linux.sh` | Local Linux build. Run from the project root; runs PyInstaller with `RogueSignalProtocol-linux.spec` and copies assets into `dist/`. No archive, no debug flag. |
| `clean.bat` | Deletes `build\RogueSignalProtocol\`, `dist\` and `RogueSignalProtocol.spec`. Run it from inside `build\` (it does `cd ..`). |
| `push-itch.bat <version>` | Pushes the first `releases\*<version>*.zip` to the `windows` channel. |
| `push-itch-linux.sh <version>` | Pushes `releases/RogueSignalProtocol-<version>-Linux.tar.gz` to `linux` and the AppImage to `linux-appimage`. Needs butler on PATH. |
| `push-all.bat <version> [type]` | Pushes the Windows zip, Linux tarball and AppImage to all three channels. Downloads the Linux files from the GitHub release with `gh` if they are not in `releases\`. Type defaults to `beta`; use `release` for tag `v<version>`. |
| `bump-version.py <old> <new> [type]` | Rewrites version strings in `game_rules.json`, READMEs, the wiki home page and the Linux packaging files. Type defaults to `beta`, so pass `release` for stable versions. `--check <version> <type>` only reports mismatches. CHANGELOG.md is still manual. |
| `validate-release.py` | Pre-release checks: JSON configs, Unicode in logging calls, stray debug prints, TODO/FIXME, version consistency, then the full pytest run. |
| `extract-release-notes.py [version]` | Prints one version's section of CHANGELOG.md (latest if omitted) for GitHub release notes. |
| `new-release.bat <version>` | Copies `docs\RELEASE_CHECKLIST.md` to `RELEASE_CHECKLIST_<version>.md` in the project root as a working copy. Delete it when the release is done. |
| `update-aur.bat <version> [type]` | Gets the Linux tarball (downloads with `gh` if needed), updates PKGBUILD via `update-pkgbuild.ps1`, generates `.SRCINFO` in Docker if available, and copies the files to `D:\Projects\aur-rogue-signal-protocol-bin` if that clone exists. |
| `update-pkgbuild.ps1` | Called by `update-aur.bat`. Sets `pkgver`, `_vertag` and `sha256sums` in PKGBUILD and fails if the result does not verify. |

## Tracked vs Ignored

Ignored by git: `dist/`, `releases/`, `build/RogueSignalProtocol/`.
Both `RogueSignalProtocol.spec` and `RogueSignalProtocol-linux.spec` are
tracked because CI uses them.

## Troubleshooting

- **Module not found during build:** reinstall dependencies into the venv with
  `.venv\Scripts\python.exe -m pip install -r requirements.txt`.
- **Assets missing in dist:** check the copy list in `build.bat` against the
  project root.
- **Exe will not start:** run it from `dist\`, not from `build\`, and check
  `logs\game_errors.log` in the data dir. Antivirus can block a fresh
  PyInstaller exe.
- **Testing:** builds are not needed for tests. Use `pytest` (see
  `.claude/TESTING_GUIDE.md`).
