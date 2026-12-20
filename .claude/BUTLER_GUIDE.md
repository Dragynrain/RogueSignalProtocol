# Butler (itch.io CLI) Reference

Butler uploads build files to itch.io channels. It does not edit the store page, devlog, screenshots, tags, or pricing; do that in the itch.io web interface.

## Location

- Windows scripts use `build/butler/butler.exe`, falling back to `butler` on PATH.
- `build/push-itch-linux.sh` requires `butler` on PATH.

## Account selection

Butler keeps one global credential at `%USERPROFILE%\.config\itch\butler_creds`. The project keeps per-account snapshots in `.secrets/butler/<account>_creds` (gitignored).

- `scripts/butler-save-account.ps1 -Account <name>` - after `butler login`, copy the current global credential into `.secrets/butler/`.
- `scripts/butler-use-account.ps1 -Account <name>` - copy a saved snapshot back over the global credential. Run before any push to make sure the right account is active.

`<name>` must be one of the values in the scripts' `ValidateSet`.

## Channels

The project page is `dragynrain/rogue-signal-protocol`. Only three channels are used:

| Channel | File pushed |
|---------|-------------|
| `windows` | Windows zip from `releases/` |
| `linux` | `releases/RogueSignalProtocol-<suffix>-Linux.tar.gz` |
| `linux-appimage` | `releases/RogueSignalProtocol-<suffix>-x86_64.AppImage` |

All pushes use `--userversion <version>`. Scripts push the archives in `releases/`, not the `dist/` folder.

## Scripts

**`build\push-all.bat <version> [type]`** (type defaults to `beta`)
- Release tag is `v<version>` for `release`, otherwise `v<version>-<type>`; the Linux filename suffix follows the same rule.
- Windows zip: first `releases\*<version>*.zip`. Fails if none (build it with `build\build.bat <type> <version>` so the version is in the name).
- Linux tarball and AppImage: downloaded from the GitHub release with `gh release download` if not already in `releases\`.
- Pushes all three channels, then runs `butler status`.

**`build\push-itch.bat <version>`**
- Windows only. Channel is hardcoded to `windows`; no build-type argument.
- Pushes the first `releases\*<version>*.zip`.

**`build/push-itch-linux.sh <version>`**
- Pushes `releases/RogueSignalProtocol-<version>-Linux.tar.gz` to `linux` and the matching AppImage to `linux-appimage`.
- Does not download; prints the `gh release download` command if files are missing.

## Manual commands

```bash
butler version
butler login
butler status dragynrain/rogue-signal-protocol
butler push --dry-run <file> dragynrain/rogue-signal-protocol:windows
butler push <file> dragynrain/rogue-signal-protocol:windows --userversion <version>
```

Useful flags: `--dry-run`, `--userversion X.Y.Z`, `--if-changed`.
