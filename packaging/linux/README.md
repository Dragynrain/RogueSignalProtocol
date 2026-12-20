# Linux Packaging

Linux builds are made by CI (`.github/workflows/release.yml`) when a GitHub
release is published. Three formats ship: a tarball, an AppImage, and the AUR
package `rogue-signal-protocol-bin`. All of them contain the PyInstaller binary,
so Python is bundled.

## Repo Version: 1.0.1 (last published release: v1.0.0)

## Package Formats

### Tarball

`RogueSignalProtocol-1.0.1-Linux.tar.gz`, built in CI from `dist/` after
PyInstaller runs with `RogueSignalProtocol-linux.spec`. Besides the game files
it includes `info.aforster.roguesignalprotocol.desktop` and
`info.aforster.roguesignalprotocol.metainfo.xml` from this directory.

For a local build, run `./build/build-linux.sh` from the project root.

Distribution: GitHub Releases, itch.io (`linux` channel).

### AppImage

`RogueSignalProtocol-1.0.1-x86_64.AppImage`. CI builds it inline in
`release.yml` with appimagetool. That step writes its own desktop entry,
AppStream file and `AppRun` wrapper; it does not use the files in this
directory.

To build one locally after a PyInstaller build:

```bash
./packaging/linux/build-appimage.sh 1.0.1
```

`build-appimage.sh` follows the same steps as the CI job. `AppImageBuilder.yml`
is an alternative recipe for `appimage-builder`. Neither is called by CI.

Distribution: GitHub Releases, itch.io (`linux-appimage` channel).

### AUR (Arch Linux)

`PKGBUILD` repackages the release tarball into `/opt/rogue-signal-protocol`,
adds a `/usr/bin/rogue-signal-protocol` launcher, and writes its own desktop
entry. `rogue-signal-protocol-bin.install` refreshes the icon cache and desktop
database after install, upgrade and removal.

Local test, from this directory:

```bash
makepkg -si
```

The AUR git repo (`ssh://aur@aur.archlinux.org/rogue-signal-protocol-bin.git`)
holds `PKGBUILD`, `.SRCINFO` and the `.install` file. `.SRCINFO` is not kept in
this repo; generate it with `makepkg --printsrcinfo > .SRCINFO`.

## Files

| File | Purpose |
|------|---------|
| `PKGBUILD` | AUR package build script |
| `rogue-signal-protocol-bin.install` | AUR post-install hooks (icon cache, desktop database) |
| `build-appimage.sh` | Local AppImage build script |
| `AppImageBuilder.yml` | Alternative AppImage recipe for appimage-builder |
| `info.aforster.roguesignalprotocol.desktop` | Desktop entry, shipped in the tarball |
| `info.aforster.roguesignalprotocol.metainfo.xml` | AppStream metadata and release history, shipped in the tarball |
| `logo-256.png` | 256px icon (no build script references it) |
| `TEST_CHECKLIST.md` | Manual test checklist for Linux packages |

## Updating for a New Release

1. `python build/bump-version.py <old> <new> release` updates the version in
   `PKGBUILD`, `AppImageBuilder.yml`, this README, and adds a release entry to
   the metainfo file. That entry gets placeholder text and
   `type="development"`, so edit both by hand.
2. After CI has attached the new tarball to the GitHub release, run
   `build\update-aur.bat <version>`. It sets `pkgver`, `_vertag` and
   `sha256sums` through `build\update-pkgbuild.ps1`, generates `.SRCINFO`
   (needs Docker), and copies the files into the local AUR clone.
3. Commit and push in the AUR clone.

The full order of steps is in `docs/RELEASE_CHECKLIST.md`.

## Notes

- The game expects its data files in the working directory. The binary changes
  to its own directory at startup, and the AUR launcher and AppImage `AppRun`
  also `cd` there first.
- Saves, settings and logs go to the game directory if it is writable,
  otherwise to `~/.local/share/RogueSignalProtocol/`. The AUR install (`/opt`)
  and the AppImage (read-only mount) therefore use `~/.local/share`.
