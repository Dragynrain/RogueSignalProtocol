# Windows Batch & PowerShell Reference

## Batch syntax rules

- **No `else if`.** Nest instead: `) else ( if ... )`.
- Inside a parenthesized block, `%VAR%` and `%ERRORLEVEL%` are expanded when the block is parsed. Use `setlocal enabledelayedexpansion` and `!VAR!` / `!ERRORLEVEL!` for values set inside the block.
- `.bat` files must have CRLF line endings. `.gitattributes` enforces `*.bat text eol=crlf`; a file written by a tool with LF endings may need `unix2dos`.

```batch
REM WRONG - else if does not exist
if "%BUILD_TYPE%"=="alpha" (
    echo ALPHA
) else if "%BUILD_TYPE%"=="release" (
    echo RELEASE
)

REM CORRECT - nested if (pattern used in build\build.bat and build\push-all.bat)
if /i "%BUILD_TYPE%"=="alpha" (
    echo ALPHA
) else ( if /i "%BUILD_TYPE%"=="beta" (
    echo BETA
) )
```

## Paths

Scripts in `build\` start with `cd /d "%~dp0.."` to move to the repo root, then use paths relative to it (`dist\`, `releases\`, `game_content.json`). Keep that pattern so a script works no matter where it is launched from; do not hardcode absolute paths like `D:\...`. Use `%~dp0` for files next to the script (for example `%~dp0butler\butler.exe`).

## Python and PyInstaller

Call the venv interpreter as a module: `build\build.bat` runs `.venv\Scripts\python.exe -m PyInstaller --clean RogueSignalProtocol.spec`. Do not call a bare `python` or `pyinstaller.exe`.

## Testing batch files from Bash

Test every `.bat` change before committing. Prefer invocations with no side effects (no args prints usage for the push scripts):

```bash
cmd.exe //c "build\\push-itch.bat"
```

For output capture from a script that may pause or open a new window:

```bash
powershell.exe -Command "Start-Process -FilePath 'cmd.exe' -ArgumentList '/c','build\push-itch.bat' -Wait -NoNewWindow -RedirectStandardOutput 'stdout.txt' -RedirectStandardError 'stderr.txt'"
```

Then read `stdout.txt` and `stderr.txt` and delete them.

## Archives

`Compress-Archive` is not used. The build needs 7-Zip at `C:\Program Files\7-Zip\7z.exe` (`build\build.bat` calls it to create `releases\RogueSignalProtocol_<type>_<version or date>.zip`).
