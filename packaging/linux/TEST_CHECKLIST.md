# Linux Package Testing Checklist

Use this checklist to verify each package format before release.

## Test Environments

- [ ] Steam Deck (SteamOS - Arch-based)
- [ ] Linux Mint (dedicated machine - Debian-based)
- [ ] Fedora Latest (optional, for Wayland testing)

---

## Checks for Every Package

Run these for each format below (AppImage, AUR, tarball).

### Functionality
- [ ] Game launches without errors
- [ ] Main menu renders correctly
- [ ] Can start new game
- [ ] Gameplay works (movement, actions)

### Audio
- [ ] Sound effects play
- [ ] Music plays
- [ ] Volume controls work

### Input
- [ ] Keyboard controls work
- [ ] Mouse controls work
- [ ] Gamepad detected (if connected)
- [ ] Gamepad controls work

### Save System
- [ ] Can save and load
- [ ] Settings persist between launches
- [ ] Save location correct: the game directory if it is writable, otherwise
      `~/.local/share/RogueSignalProtocol/`

### Graphics
- [ ] Fullscreen mode works
- [ ] Windowed mode works
- [ ] Resolution changes work
- [ ] No rendering glitches

---

## AppImage

**Test on a clean system (no Python installed)**

- [ ] Download AppImage from release
- [ ] Make executable: `chmod +x RogueSignalProtocol-*.AppImage`
- [ ] Run: `./RogueSignalProtocol-*.AppImage`
- [ ] Saves go to `~/.local/share/RogueSignalProtocol/` (the AppImage mount is read-only)
- [ ] Can add to Steam as non-Steam game

---

## AUR Package

### Installation
- [ ] Install with yay: `yay -S rogue-signal-protocol-bin`
- [ ] OR install manually: `makepkg -si`
- [ ] No dependency errors

### Launch
- [ ] Launch via command: `rogue-signal-protocol`
- [ ] Launch via desktop entry
- [ ] Saves go to `~/.local/share/RogueSignalProtocol/` (`/opt` is not writable)

### Desktop Integration
- [ ] Desktop entry in app menu
- [ ] Icon displays correctly
- [ ] Launches from menu

### Uninstall
- [ ] Clean uninstall: `pacman -R rogue-signal-protocol-bin`
- [ ] No orphaned files in `/opt/rogue-signal-protocol/`

---

## Tarball

- [ ] Extract into an empty folder (the archive has no top-level folder):
      `tar -xzf RogueSignalProtocol-*-Linux.tar.gz`
- [ ] Run from the extracted folder: `./RogueSignalProtocol`
- [ ] Saves go to the extracted folder (portable mode)

---

## Steam Deck Specific Tests

### Desktop Mode
- [ ] AppImage runs in Desktop Mode
- [ ] Game launches from app menu
- [ ] Keyboard/mouse work (with dock)

### Gaming Mode
- [ ] Add as non-Steam game
- [ ] Launches from Steam library
- [ ] Gamepad controls work
- [ ] D-pad navigation works
- [ ] Face buttons work

### Display
- [ ] Renders at 1280x800
- [ ] Text readable at handheld distance
- [ ] UI elements properly sized

### System
- [ ] Suspend/resume works (power button)
- [ ] Battery drain reasonable (< 15W)
- [ ] No thermal throttling

---

## Common Issues to Watch For

1. **Missing libraries**: Game fails to start with "library not found"
   - Check ldd output: `ldd RogueSignalProtocol`
   - Ensure SDL2 libraries are available

2. **Audio not working**: No sound or errors
   - Check PulseAudio/PipeWire status
   - Audio uses miniaudio, not SDL audio. Check `logs/game_errors.log` in the
     data directory (`game_debug.log` in debug mode) for miniaudio or missing
     audio file messages

3. **Gamepad not detected**: Controller not recognized
   - Check /dev/input permissions

4. **Save files not persisting**: Settings reset
   - Check write permissions to the data directory
   - With debug logging on, the log's "Data storage:" line shows which
     directory is in use

5. **Resolution issues**: Game too small/large
   - Check display scaling settings
   - Verify fullscreen mode

---

## Test Results Template

```
Package: [AppImage/AUR/tarball]
Version: X.X.X
Test Date: YYYY-MM-DD
Tester: [Name]
System: [Distro/Version]

[ ] PASS / [ ] FAIL

Issues Found:
- [Issue 1]
- [Issue 2]

Notes:
[Additional observations]
```
