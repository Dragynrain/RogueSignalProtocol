# Settings & Configuration

Complete reference for all settings and configuration options in Rogue Signal Protocol.

## Accessing Settings

**From Main Menu:**
- Select "Settings" from main menu

**From In-Game:**
- Press **ESC** to save and return to the main menu
- Select "Settings"

Gamepad options and key remapping are in a separate main menu entry, **Controls** (see [Controls Menu](#controls-menu) below).

**Layout:** options are grouped under three headings:
- **Audio:** Master, SFX and Music Volume, Music Boost
- **Display:** Graphics Mode, then (graphics mode only) Particle Effects, Reduced Motion, High-Vis Cones and Map Tile Size, then UI Color
- **Notifications:** Achievement Popups, Overclock Warnings, System Crash Warnings

**Navigation:**
- **Up/Down** - Navigate options (headings are skipped)
- **Left/Right** - Adjust values
- **Enter** - Toggle or confirm settings
- **ESC** - Save and exit settings

---

## Audio Settings

### Master Volume
- **Range:** 0.0 - 1.0 (0% - 100%)
- **Default:** 0.7 (70%)
- **Description:** Controls overall audio output for all sounds and music
- **Effect:** Adjusts both SFX and music together

### SFX Volume
- **Range:** 0.0 - 1.0 (0% - 100%)
- **Default:** 0.75 (75%)
- **Description:** Controls sound effect volume
- **Includes:**
  - Exploit activation sounds
  - Combat hit/miss sounds
  - Item pickup sounds
  - Enemy detection alerts
  - UI interaction sounds
- **Independent:** Works separately from music volume

### Music Volume
- **Range:** 0.0 - 1.0 (0% - 100%)
- **Default:** 0.6 (60%)
- **Description:** Controls background music volume
- **Includes:**
  - Level 1: Corporate Network theme (level1_stealth.ogg)
  - Level 2: Government System theme (level2_infiltration.ogg)
  - Level 3: Military Backbone theme (level3_core.ogg)
  - Menu background music
- **Independent:** Works separately from SFX volume

**Audio Tips:**
- Set Master to 0 to mute everything instantly
- Balance SFX higher than music for gameplay clarity
- Music can be distracting during stealth - lower it for focus

---

## Graphics Settings

### Graphics Mode
- **Options:** Classic | Graphics
- **Default:** Graphics
- **Description:** Choose between sprite-based graphics or classic ASCII/Unicode characters

#### Graphics Mode (Sprites)
- **Visual Style:** Cyberspace sprites rendered as PNG images
- **Features:**
  - 64x64 sprite tiles
  - Particle effects for exploits (if enabled)
  - Smooth animations
  - Full-color sprites
- **Performance:** Slightly higher resource usage
- **Best For:** Modern aesthetic, visual clarity

#### Classic Mode (ASCII/Unicode)
- **Visual Style:** Classic roguelike ASCII/Unicode characters
- **Features:**
  - Unicode character set
  - KreativeSquare TrueType font
  - Faster rendering
  - Traditional roguelike feel
- **Performance:** Lower resource usage
- **Best For:** Classic roguelike fans, lower-end systems, performance

**Switching Modes:**
- Changes take effect immediately
- No game restart required
- Gameplay identical in both modes
- Preference is personal - try both!

### Particle Effects
- **Options:** On | Off
- **Default:** On
- **Description:** Enable/disable particle effects for exploits in graphics mode
- **Includes:**
  - Exploit activation particles
  - Combat effect particles
  - Environmental effects
- **Note:** Only affects Graphics mode, no effect in Classic mode
- **Performance:** Disable for better FPS on slower systems

### Reduced Motion
- **Options:** On | Off
- **Default:** Off
- **Description:** Stops pulsing halos, idle animation and the pulsing trace frame, and turns off explosions
- **Note:** Only affects Graphics mode

### High-Vis Cones
- **Options:** On | Off
- **Default:** Off
- **Description:** Draws enemy vision cones with stronger fills and thicker outlines
- **Note:** Only affects Graphics mode

---

## UI Settings

### UI Color Theme
- **Options:** 8 color themes
- **Default:** Cyan
- **Description:** Choose UI accent color for menus, borders, and highlights

#### Color Themes

**Cyan** (Default)
- RGB: [20, 255, 200]
- Cool, tech aesthetic
- High contrast on dark backgrounds

**Purple**
- RGB: [200, 60, 255]
- Vibrant, energetic
- Popular alternative

**Magenta**
- RGB: [255, 20, 255]
- Bold, striking
- High visibility

**Golden**
- RGB: [255, 240, 0]
- Warm, classic
- Excellent readability

**Crimson**
- RGB: [255, 20, 80]
- Aggressive, intense
- Warning aesthetic

**Azure**
- RGB: [0, 200, 255]
- Bright, clean
- Calm vibe

**Emerald**
- RGB: [0, 255, 100]
- Matrix-style green
- Hacker aesthetic

**Ivory**
- RGB: [245, 245, 235]
- Subtle, elegant
- Easy on eyes

**What Colors Affect:**
- Menu borders and highlights
- Button outlines
- Selected items
- UI accents
- Status bar elements

**What Colors DON'T Affect:**
- Gameplay colors (enemies, terrain)
- Message log colors (fixed by message type)
- Health/heat/trace indicators (fixed by value)

### Achievement Popups
- **Options:** ON/OFF (Settings menu, both modes; saved as `show_achievement_popups`)
- **Default:** ON
- **Description:** Show popup notifications when achievements unlock
- **When `false`:** Achievements still unlock silently. View them with the **V** key

---

## Gameplay Settings

### Overclock Warnings
- **Options:** On | Off
- **Default:** On
- **Description:** Ask for confirmation before an exploit pushes you over your heat limit and costs CPU

### System Crash Warnings
- **Options:** On | Off
- **Default:** On
- **Description:** Ask for confirmation before System Crash damages you

Both warnings can also be turned off from the dialogue itself by choosing "Don't ask again" (**D** on keyboard, **X** on gamepad). Turn them back on here. The choices are stored under `dialogue_preferences` in `user_settings.json`.

---

## Controls Menu

Select **Controls** from the main menu. It has three sections:

- **Keyboard Bindings** - Remap any keyboard action
- **Gamepad Bindings** - Remap gamepad buttons, with separate tabs for gameplay and menus (switch tabs with LB/RB)
- **Gamepad Settings** - The options below

### Gamepad Enabled
- **Options:** On | Off
- **Default:** On
- **Description:** Enable controller/gamepad support

### Stick Deadzone
- **Range:** 0.05 - 0.40 (steps of 0.05)
- **Default:** 0.15
- **Description:** Ignores small stick movements
- **Tip:** Increase if experiencing stick drift

### Movement Threshold
- **Range:** 0.10 - 0.50 (steps of 0.05)
- **Default:** 0.20
- **Description:** How far you push the stick before movement triggers
- **Tip:** Lower for more sensitive controls

### Direction Locking
- **Options:** On | Off
- **Default:** On
- **Description:** When on, moving the stick locks to one direction until you release it (prevents accidental extra moves)

### Swap Sticks
- **Options:** On | Off
- **Default:** Off
- **Description:** Swap left and right stick functions
- **When On:** Right stick moves, left stick enters look mode

---

## Ascension System

Post-game difficulty scaling with 20 levels of stacking modifiers. Press **N** in-game to access.

See **[Ascension System](Ascension-System)** for the full modifier list.

---

## Advanced Settings

### Map Tile Size
- **Options:** Auto | Compact | Normal (saved as `ui_scale` in user_settings.json)
- **Default:** Auto (Compact on Steam Deck, Normal elsewhere)
- **Description:** Size of the map tiles in graphics mode: 64 px for Normal, 48 px for Compact
- **On 4K displays:** Tiles are doubled, so you see the same part of the map as at 1080p. Pick Compact to see more of it.
- **Takes effect:** After a restart
- **Does not change:** The size of the text and panels, which always fill the window as an 80x50 grid

### Music Boost
- **Options:** Auto | On | Off
- **Default:** Auto (on for Linux, off elsewhere)
- **Description:** When on, music plays 1.5x louder (capped at full volume)
- **Use Case:** Music can sound quiet next to sound effects on some Linux audio setups

### Custom Keybindings
- **Description:** Keyboard remaps made in **Controls > Keyboard Bindings**
- **Location:** `custom_keyboard_bindings` in user_settings.json

### Custom Gamepad Bindings
- **Description:** Gamepad remaps made in **Controls > Gamepad Bindings**
- **Location:** `custom_gamepad_bindings` in user_settings.json

---

## Display Settings

**Note:** Display settings are configured in `game_rules.json` and are not user-adjustable in-game. These are fixed by design.

### Fixed Display Parameters
- **Screen Size:** 80x50 characters
- **Game Viewport:** 55x44 glyph / ~27x21 graphics (visible play area)
- **UI Panels:** Fixed layout
- **Status Bar:** Top of screen (1 line height)
- **Message Log:** Bottom of screen (scrollable)

---

## Settings Storage

### Settings File Location
**File:** `saves/user_settings.json`

### What's Saved
All user preferences:
- Master, SFX, and music volumes
- Music boost
- Graphics mode (graphics or glyph)
- Particle effects, reduced motion, and high-vis cones toggles
- Map tile size and UI color theme
- Achievement popup toggle
- Overclock and System Crash warning toggles (dialogue preferences)
- Gamepad settings and custom bindings

### When Settings Are Saved
- Immediately when changed in Settings menu
- On game exit
- Survives game crashes (last saved state restored)

### Settings Persistence
- **Survives:** Death, game uninstall (if file backed up)
- **Doesn't survive:** File deletion, save folder reset
- **Reset Settings:** Delete `saves/user_settings.json` to restore defaults

---

## Default Settings (Fresh Install)

When `user_settings.json` doesn't exist, defaults are:

```json
{
  "master_volume": 0.7,
  "sfx_volume": 0.75,
  "music_volume": 0.6,
  "graphics_mode": "graphics",
  "show_particle_effects": true,
  "reduced_motion": false,
  "high_contrast_cones": false,
  "ui_color": "cyan",
  "show_achievement_popups": true,
  "dialogue_preferences": {},
  "gamepad_enabled": true,
  "gamepad_deadzone": 0.15,
  "gamepad_threshold": 0.20,
  "gamepad_direction_locking": true,
  "gamepad_swap_sticks": false,
  "ui_scale": "auto",
  "music_boost": null,
  "custom_keyboard_bindings": {},
  "custom_gamepad_bindings": {}
}
```

---

## Graphics Preview Feature

### Accessing Graphics Preview
**From Main Menu:**
- Select "Graphics Preview"
- Only listed when Graphics mode is on

### Features
- **Browse All Sprites:** View all included sprite variants for each entity
- **Cycle Variants:** Switch between different visual styles for:
  - Player sprites
  - Enemy sprites (all 8 types)
  - Terrain sprites
  - Item sprites
  - UI elements
- **Live Preview:** See sprites rendered in demo environment
- **Animated Demo:** Enemies cycle through alert states (yellow → orange → red)
- **Automatic Saving:** Selected sprites saved on exit

### Preview Controls
- **Up/Down:** Select an entity
- **Left/Right:** Cycle that entity's sprite variants
- **Space:** Cycle the demo enemies' alert state
- **ESC:** Exit preview (saves selections)
- **Mouse:** Click the arrows to cycle variants

### Sprite Selection Export
**Location:** `logs/graphic-preview.log` in the game folder
**Contents:**
- Your selected sprite variants
- Instructions for modifying `graphics_tiles.json`
- Perfect for modders wanting to customize sprites

---

## Advanced Configuration

### Modding Settings (JSON Files)

**For Modders:**
Settings beyond user options require editing JSON files:

#### game_rules.json
- Display dimensions
- Gameplay balance values
- Color definitions (non-UI)
- Balance constants
- Room generation parameters

#### game_content.json
- Enemy stats
- Exploit definitions
- Upgrade values
- Network configurations
- Loot tables

#### graphics_tiles.json
- Sprite mappings
- Entity-to-sprite associations
- Variant definitions

**Warning:** Editing JSON files can break the game if done incorrectly. Always backup before modifying.

---

## Troubleshooting Settings

### Settings Won't Save
- **Cause:** File permission issues
- **Fix:** Ensure `saves/` folder is writable
- **Check:** `saves/user_settings.json` exists and isn't read-only

### Audio Not Working
1. Check Master Volume isn't at 0
2. Check SFX/Music volumes aren't at 0
3. Verify audio files exist in `sound/` and `music/` folders
4. Restart game

### Graphics Mode Won't Switch
- **Fix:** Should switch immediately - restart game if stuck
- **Check:** `graphics_tiles.json` and `graphics/` folder exist

### UI Color Theme Not Changing
- **Check:** Color applies to UI elements only, not gameplay
- **Test:** Look at menu borders and button highlights
- **Verify:** Setting saved in `user_settings.json`

### Settings Reset After Update
- **Normal:** Game updates may reset settings if format changed
- **Backup:** Copy `saves/user_settings.json` before updating
- **Restore:** Replace file after update if compatible

---

## Recommended Settings

### For New Players
- **Graphics Mode:** Graphics (easier to read)
- **System Crash Warnings:** On (prevent accidents)
- **SFX Volume:** 75% (hear important cues)
- **Music Volume:** 50% (less distraction)

### For Experienced Players
- **Graphics Mode:** Personal preference
- **Overclock and System Crash Warnings:** Off (faster gameplay)
- **Volumes:** Adjusted to taste

### For Performance
- **Graphics Mode:** Classic (faster rendering)
- **Particle Effects:** Off (reduce GPU load)
- **Master Volume:** Lower (reduce CPU audio processing)

### For Streamers/Content Creators
- **Graphics Mode:** Graphics (more visually appealing)
- **Particle Effects:** On (more dynamic)
- **Music Volume:** 40% (allow commentary)
- **UI Color Theme:** High contrast (Crimson, Magenta, or Azure)

---

## Keyboard Shortcuts in Settings

- **Up/Down:** Navigate options
- **Left/Right:** Adjust values (volume, cycle options)
- **Enter:** Confirm/toggle boolean options
- **ESC:** Save and exit
- **Mouse Click:** Select and adjust (mouse support)
- **Mouse Wheel:** Scroll if menu extends beyond screen

---

## Settings Philosophy

**Design Principles:**
1. **Sensible Defaults:** Game playable without touching settings
2. **Non-Intrusive:** Settings don't affect core gameplay balance
3. **Persistent:** Preferences survive across sessions
4. **Accessible:** Easy to find and modify
5. **Forgiving:** Can't break game by changing settings

**What's NOT Configurable In-Game:**
- Display resolution (fixed to 80x50 console)
- Game rules (requires JSON modding)

**Configurable in the Controls menu:**
- Keyboard bindings
- Gamepad bindings and gamepad settings

**Configurable only via JSON:**
- Achievement popups (`show_achievement_popups` in user_settings.json)

Settings are about **comfort and preference**, not **gameplay advantage**.

---

For modding beyond settings, see the **[Development Guide](Development)**.
