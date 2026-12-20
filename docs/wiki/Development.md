# Development Guide

A short overview for developers, contributors and modders. The full guide is
[README_DEV.md on GitHub](https://github.com/Dragynrain/RogueSignalProtocol/blob/main/docs/README_DEV.md).

## Setup

You need Python 3.12 (the version CI uses) and Git.

```bash
git clone https://github.com/Dragynrain/RogueSignalProtocol.git
cd RogueSignalProtocol
python -m venv .venv
.venv\Scripts\activate          # Windows
source .venv/bin/activate       # Linux
pip install -r requirements.txt
python RogueSignalProtocol.py
```

## Running Tests

```bash
# Full suite (parallel, with coverage, settings in pytest.ini)
python -m pytest

# One module
python -m pytest tests/unit/test_<module>.py -v --no-cov

# Re-run last failures
python -m pytest --lf --tb=short --no-cov
```

The repository does not ship a pre-commit hook, so run the tests yourself before
you push. CI runs the full suite on Windows and Linux for every pull request.

## Building

```bash
build\build.bat            # release build (default)
build\build.bat alpha      # alpha or beta build with DEBUG logging
./build/build-linux.sh     # Linux
```

The Windows build needs 7-Zip at `C:\Program Files\7-Zip\7z.exe`. Details are in
[build/BUILD_GUIDE.md](https://github.com/Dragynrain/RogueSignalProtocol/blob/main/build/BUILD_GUIDE.md).

## Code Layout

- **RogueSignalProtocol.py** - Entry point
- **src/rsp/core/loop.py** - Main loop
- **src/rsp/core/engine.py** - Turns and game state
- **src/rsp/level/generator.py** - Level generation
- **src/rsp/entities/** - Player and enemies
- **src/rsp/combat/** - Exploits and turn processing
- **src/rsp/input/** - Keyboard, mouse and gamepad
- **src/rsp/rendering/** - Graphics and glyph rendering
- **src/rsp/systems/audio.py** - Sound and music (miniaudio)

## Configuration Files

All game data is loaded from JSON. The game will not start if a required file is missing.

- **game_content.json** - Enemies, exploits, upgrades, networks
- **game_rules.json** - Balance values, colors, gameplay constants
- **narrative_content.json** - Story fragments
- **graphics_tiles.json** - Sprite mappings
- **default_bindings.json** - Default controls
- **user_settings.json** - User preferences (the only file with built-in defaults)

## Modding

Stats for enemies and exploits can be changed in `game_content.json` without
touching code. New exploits and new enemy behaviors need code. See the
modding section of
[README_DEV.md](https://github.com/Dragynrain/RogueSignalProtocol/blob/main/docs/README_DEV.md)
for the field reference and steps, and the [Enemy Database](Enemy-Database) and
[Exploit Database](Exploit-Database) for current values.

## Contributing

See [CONTRIBUTING.md](https://github.com/Dragynrain/RogueSignalProtocol/blob/main/CONTRIBUTING.md).

- **Discord:** https://discord.gg/5fykUtECqz
- **GitHub Issues:** https://github.com/Dragynrain/RogueSignalProtocol/issues
- **Email:** roguesignalprotocol@gmail.com

## License

MIT License. See the LICENSE file in the repository.

---

**Author:** Adam Forster ([@Dragynrain](https://github.com/Dragynrain))
