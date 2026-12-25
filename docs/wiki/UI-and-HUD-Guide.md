# UI and HUD Guide

Complete reference for the user interface and heads-up display in Rogue Signal Protocol.

## Overview

The game UI is divided into distinct regions, each serving specific purposes. Understanding the HUD helps you make informed tactical decisions.

**Screen Layout (80x50 characters):**
- **Top:** Status bar (1 line)
- **Center:** Game viewport (55x44 glyph / ~27x21 graphics)
- **Bottom:** Status panel and message log
- **Right:** Sidebar (when applicable)

---

## Top Status Bar

Located at the very top of the screen, showing critical real-time stats. Behind each stat is a bar that fills with its share of the maximum. When you play above Ascension 0, the bar also shows your Ascension level (like `A3`).

### CPU (Health)
**Format:** `CPU: [current]/[max]`
**Example:** `CPU: 75/100`

**Color Coding:**
- **Green:** 60% of your max CPU or more (healthy)
- **Yellow:** 30% to 59% (caution)
- **Red:** below 30% (danger). At the starting 100 that is below 30 CPU

**What It Means:**
- Your digital consciousness integrity
- 0 CPU = death and permadeath
- Max CPU increases with Processing Core upgrades (+20 each)
- Default: 100, Max possible: 200

**Monitoring:**
- Watch for red - use CPU nodes or Restore CPU code hacks
- Plan healing before major encounters
- Don't let Virus tick you to death

---

### Heat (Exploit Resource)
**Format:** `Heat: [current]°C`, or `Heat: [current]/[max]°C` once upgrades raise your max above 100
**Example:** `Heat: 45°C`

**Color Coding:**
- **Green:** up to 60% of your max heat (safe)
- **Yellow:** above 60% (warm)
- **Red:** above 80% (critical). At the starting 100 that is above 80°C

**What It Means:**
- Generated when using exploits
- Exceeding max (100°C default) causes overheat damage
- Passively cools 2°C/turn (3°C with buff)
- Max heat increases with Cooling Matrix upgrades (+20 each)
- Default: 100, Max possible: 200

**Monitoring:**
- Stay below 80°C for safety margin
- Use cooling nodes or Reduce Heat code hacks when yellow/red
- Plan exploit usage around heat budget

---

### Trace (Detection Level)
**Format:** `Trace: [percentage]%`
**Example:** `Trace: 42%`

**Color Coding:**
- **Green:** Trace up to 50% (safe)
- **Yellow:** Trace 51-75% (elevated)
- **Red:** Trace above 75% (dangerous)

**What It Means:**
- Your detection signature/threat level
- Passively increases every 25 turns (1% on Level 1, 2% on Level 2, 3% on Level 3)
- Increases faster when enemies detect you and while hostile enemies can see you
- Resets to 0 when you advance to the next level
- At 100% the Admin Avatar spawns, on any level
- The message log warns at 25%, 50%, 75% and 90% ("CRITICAL: Admin spawn imminent!")

**Monitoring:**
- Use ghost nodes or Log Wiper to reduce
- Watch it closely on Level 3, where it rises fastest
- For No Trace achievement, keep below 50%

---

### RAM (Exploit Capacity)
**Format:** `RAM:[used]/[max]GB`
**Example:** `RAM:6/8GB`

**Color Coding:**
- **Green:** Equipped exploits fit in your RAM
- **Red:** Equipped exploits need more RAM than you have

**What It Means:**
- Determines how many exploits you can equip
- Each exploit costs 1-3 RAM
- Max 5 exploits can be equipped regardless of RAM
- Max RAM increases with Memory Expansion upgrades (+4 each)
- Default: 8 GB, Max possible: 32 GB

**Monitoring:**
- Compare used and max to see how much room is left
- Unequip exploits to free RAM for different ones
- Plan loadouts around RAM budget

---

## Bottom Status Panel

Located at bottom of screen, shows equipped exploits and active status effects.

### Equipped Exploits (Keys 1-5)
**Format:** `[Number].[Exploit Name]`, after the "Exploits:" label. Slots 1-3 are on the first line, 4-5 on the second. Empty slots are not shown.

**Example Display:**
```
Exploits: 1.System Hop  2.Code Injection  3.Threat Scan
```

**Color Coding:**
- **Green:** Heat cost fits under your max heat
- **Red:** Using it would push heat past your max (overheat)

**What It Shows:**
- Which exploits are equipped
- Which number key activates each
- Hover an exploit to see its RAM and heat cost in the info panel

**Usage:**
- Press 1-5, or click an exploit, to activate it
- Green = safe to use
- Red = would exceed max heat (don't use unless accepting overheat)

---

### Active Status Effects
**Format:** `[Effect Name]([turns remaining])`, after the "Conditions:" label

**Examples:**
```
Invisible(5)
Speed Boost(3)
Slowed(2)
Virus(7)
```

**What It Shows:**
- All active buffs and debuffs, plus Threat Scan and leftover Speed Moves
- Remaining turn count
- Multiple effects are listed side by side, harmful ones (Slowed, Virus) first. When the row is full it ends with "+N more"

**Color Coding:**
- **Code hack buffs:** Shown in the color of the code that gave them, once known
- **Invisible (Traffic Masquerade):** Blue
- **Slowed:** Yellow, the same as the player's halo
- **Virus:** Green

**Monitoring:**
- Plan around buff expirations
- Prioritize removing debuffs (Virus, Slowed)
- Track buff durations for optimal use

---

### Mode Line
While you aim an exploit or use look mode, the bottom line names the mode and lists the keys that work in it.

---

## Info Panel

Top right. With nothing hovered it shows the level, the turn, how many hostiles are left, and whether you are hidden:
- **Undetected:** no enemy is looking for you
- **? Searching:** how many enemies are investigating
- **! Hunting you:** how many enemies are hostile (disabled enemies are not counted)
- **! Admin sees you:** the Admin is active on this level. It sees you wherever you are, so it has no vision cone

Hover a tile, or use look mode, to see what is there. While aiming an exploit, the panel describes the tile under the aiming cursor. Enemies are only described when the map shows them. Text that does not fit ends with a "(+N more lines)" line.

---

## Message Log

Scrolling text log of recent game events, displayed in lower portion of screen.

### Message Types & Colors

Most messages are colored by keywords in their text. Some messages, like trace warnings and friendly fire, use a fixed color instead.

**Critical (Pink-Red):**
- Enemy eliminations
- Admin Avatar events
- `Eliminated Hunter (+5 CPU)`

**Error (Orange):**
- Failed or invalid actions

**Warning (Gold):**
- Enemy detections and alerts
- `Hunter detected you!`
- `Patrol investigating`

**Success (Green):**
- Resource restoration and equipping
- `CPU restored: +35`

**Info (Cyan):**
- Buffs and status changes
- `Speed boost active (3 enemy turns)`

**Default (Light Gray):**
- Everything else

---

### Message Log Features

**Scrolling:**
- Newest messages at bottom
- Automatically scrolls
- Shows as many recent messages as fit in the log area
- A message repeated in a row is shown once with a count, such as `(x3)`
- Wrapped lines are indented

**Reading:**
- Messages appear in real-time
- No need to press anything
- Crucial tactical info displayed here

**Importance:**
- Watch for detection warnings
- Monitor damage dealt/received
- Track resource collection

---

## Game Viewport

**Central play area (55x44 glyph / ~27x21 graphics)** showing the game world.

### Viewport Elements

**Player (`☺`):**
- Your character
- Center of viewport (typically)
- In graphics mode: a cyan gem standing in a white ring. Nothing else has a ring.

**Enemies (S/P/B/F/H/V/I/A):**
- **Yellow:** Unaware
- **Orange:** Alert
- **Red:** Hostile
- **Blue:** Disabled/Stunned

**Terrain:**
- **Walls:** Double-line box-drawing characters (`═ ║ ╔ ╗ ╚ ╝`)
- **Floor:** `•` dots
- **Blind Spots:** `♠` symbols (purple)
- **Gateway:** `>` symbol (goal)

**Items:**
- **Code Hack:** `❀` (in the code's color)
- **Exploit Pickup:** `⚠` (colored by exploit category)
- **Upgrade:** `♥` (CPU), `♦` (heat), `▣` (RAM)
- **Data Fragment:** `♫` symbol (color cycles)

**Special Nodes:**
- **Cooling Node:** `♢` hollow diamond (cyan)
- **CPU Node:** `♡` hollow heart (red)
- **Ghost Node:** `♤` hollow spade (purple)

### Visual Indicators

**Enemy Movement Queue:**
- Arrows showing next 3 planned moves for each visible enemy
- `→ → ↑` = move right, right, up
- Invalidates when blocked or state changes
- In graphics mode, dots join the arrows to their enemy

**Hit Feedback (graphics mode):**
- A number rises from anyone who loses CPU, and from you when you gain it
- The map's edge flashes red when you are hit (not with Reduced Motion)

**Enemy Vision (with Threat Scan):**
- Shaded overlay showing detection ranges
- Darker shade = enemy vision cone
- Helps plan stealth routes

**Targeting Overlay (when using exploits):**
- Range indicator showing valid targets (walls you know about are left out)
- AOE indicator for area attacks
- `◎` cursor for aiming: white when the shot works, gray when it would fail (out of range, no enemy you can see on a single-target attack), red when the blast would hit you too

---

## Sidebar (Context-Specific)

Appears in certain modes (look mode, targeting, inventory).

### Inspection (Look Mode)
**Activated:** Press L key. Details appear in the info panel; see [Look and Inspection System](Look-and-Inspection-System).

**Contents:**
- Entity name
- Description
- Stats (if enemy)
- Special properties

**Example:**
```
Hunter

Elite security algorithm
with advanced threat
detection and powerful
attack protocols. Highly
dangerous.

State: Hostile
CPU: 50/50
Vision: 6
Damage: 15
Random movement
```

### Inventory Sidebar (Inventory Mode)
**Activated:** Press I key

**Contents:**
- Equipped exploits (top section)
- Collected code hacks and exploits (below)
- Controls hint (bottom)

**Navigation:**
- Up/Down to navigate
- Enter or click to use/equip/unequip
- I/ESC/Right-click to close

---

## Additional UI Elements

### Targeting Cursor
**Appears When:** Using targeted exploits

**Visual:**
- `◎` at the cursor position: white when the shot works, gray when it would fail, red when the blast would hit you too
- Range overlay

**Controls:**
- Arrow keys/WASD to move cursor
- Enter to confirm target
- ESC/Right-click to cancel

**Colors:**
- **Green:** Valid target within range
- **Red:** Invalid target or out of range
- **Yellow:** Valid area (for AOE)

---

### Dialogue Boxes
**Appears For:** Confirmations, warnings, story fragments

**Visual:**
- Centered box with border
- Title at top
- Content in middle
- Button options at bottom

**Controls:**
- Enter to confirm
- ESC/Right-click to cancel
- Mouse click on buttons

**Types:**
- **Warning:** System Crash self-damage alert
- **Confirmation:** Level transition prompts
- **Story:** Narrative fragments
- **Tutorial:** First-time tips

---

### Achievement Popup
**Appears When:** Achievement unlocked (unless popups are turned off)

**Visual:**
- Center of screen
- Achievement tag, name and description
- Fades after 3 seconds, or dismiss with Enter or a click

**Example:**
```
[BLOOD] ACHIEVEMENT UNLOCKED!
First Blood
Kill your first enemy
```

**Behavior:**
- Queues up if several unlock at once, showing one after another
- To turn popups off, set `show_achievement_popups` to `false` in `user_settings.json`; there is no toggle in the Settings menu

---

## HUD Customization

### UI Color Theme
**Customizable:** Yes (8 color options in settings)
**Affects:**
- Menu borders
- Button highlights
- Selected items
- UI accents

**Does NOT Affect:**
- Status bar colors (fixed by value)
- Message log colors (fixed by type)
- Enemy colors (fixed by state)

**Options:**
- Cyan (default)
- Purple
- Magenta
- Golden
- Crimson
- Azure
- Emerald
- Ivory

---

## Tips for Reading the HUD

### Priority Information (Check Every Turn)
1. **CPU** - Am I low on health?
2. **Heat** - Can I use exploits?
3. **Enemies** - Where are threats?
4. **Message log** - Did I get detected?

### Secondary Information (Check Periodically)
5. **Trace** - Am I close to Admin Avatar spawn?
6. **RAM** - Do I have capacity for new exploits?
7. **Status effects** - Are buffs/debuffs about to expire?

### Situational Information (Check When Relevant)
8. **Movement queues** - Where are enemies going?
9. **Targeting overlay** - What's in range?
10. **Inventory** - What resources do I have?

---

## Common HUD Warnings

**CPU Shown in Red:**
- Critical health (below 30% of your max CPU)
- Find CPU node or use Restore CPU code hack ASAP

**Heat Shown in Red:**
- Above 80% of your max heat, close to overheating
- Stop using exploits, find cooling node

**"CRITICAL: Admin spawn imminent!":**
- Trace has passed 90%; the Admin Avatar spawns at 100%
- Use Log Wiper or ghost nodes immediately

**All Exploits Showing Red:**
- Heat too high to use any abilities
- Wait for passive cooling or use Reduce Heat code hack

**"Virus (X)" in Status Panel:**
- Taking 3 CPU/turn damage
- Use Antivirus exploit to cure

---

## Accessibility Features

### Visual Clarity
- High contrast colors
- Large readable text
- Clear stat indicators
- Color-blind friendly (multiple cues)

### Information Density
- All critical info visible
- No hidden stats
- Transparent systems
- Real-time feedback

### Customization
- 8 UI color themes
- Graphics vs glyph mode
- Adjustable volumes
- Achievement popups can be turned off in Settings

---

For more information:
- **[Gameplay Mechanics](Gameplay-Mechanics)** - Core systems explained
- **[Status Effects Reference](Status-Effects-Reference)** - Status panel effects
- **[Settings and Configuration](Settings-and-Configuration)** - UI customization
- **[Keybindings](Keybindings)** - All controls reference
