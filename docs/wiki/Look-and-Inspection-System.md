# Look and Inspection System

Complete guide to examining entities, terrain, and items in Rogue Signal Protocol.

## Overview

The **Look Mode** (also called **Inspection System**) allows you to examine any tile on the map for detailed information. It's accessed by pressing the **L** key and provides tactical intelligence crucial for planning your approach.

**Key Features:**
- Examine enemies to see stats and state
- Inspect terrain for descriptions
- View item details before collection
- Pan the camera around the explored map
- No turn cost - look freely

---

## Activating Look Mode

### Basic Activation
**Key:** Press **L** to enter Look Mode

**Visual Changes:**
- A cyan `◎` cursor appears, starting on your position
- The camera follows the cursor, so you can look at explored areas off-screen
- The info panel (top right) shows details for the tile under the cursor
- No turns pass while you look
- The bottom line shows "LOOK MODE" with the movement and exit keys

**Controls:**
- **Arrow Keys / WASD / QEZC / Numpad:** Move cursor
- **Mouse:** Move or click to put the cursor on a tile
- **L / ESC / Right-Click:** Exit Look Mode
- **Gamepad:** Left trigger toggles Look Mode, D-pad moves the cursor, B exits

Details update as the cursor moves; there is no need to confirm a tile.

---

## What You Can Inspect

### Entities (Living Things)

#### Player Character
**Information Shown:**
- Current CPU / Max CPU
- Current Heat / Max Heat
- Total RAM
- Current Trace %
- Active status effects

**Example:**
```
Player (You)

Your digital infiltration agent

CPU: 75/100
Heat: 45/100
RAM: 8
Trace: 42%
Status: Speed Boost (2 turns)
```

#### Enemies
**Information Shown:**
- Enemy name (panel title)
- Description
- Current state (Unaware/Alert/Hostile), in the state's color
- Current CPU / Max CPU
- Base vision range and damage
- Turns left if disabled
- Movement behavior
- While aiming a damaging exploit: a damage preview, like `25+10 -> ELIMINATED`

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

**Tactical Value:**
- Check enemy health before engaging
- Know vision range to avoid detection
- See damage to assess threat level
- Understand movement patterns
- Check if enemy is aware/hostile

---

### Terrain (Map Features)

#### Walls
**Name:** Security Barrier
**Description:** Impenetrable firewall protecting restricted network segments. Blocks both movement and line of sight.

**Tactical Notes:**
- Cannot pass through
- Blocks vision (good for hiding)
- Use for cover and positioning

#### Floor
**Name:** Data Corridor
**Description:** Standard network pathway where data flows freely. Visible to security monitoring systems.

**Tactical Notes:**
- Open, traversable space
- No cover or concealment
- Enemies can see you here

#### Blind Spots
**Name:** Digital Shadows
**Description:** Unmonitored network dead zones where surveillance coverage is weak. Concealment reduces enemy detection range.

**Visual:** `♠` symbol

**Tactical Notes:**
- **+10 damage bonus** when attacking from here
- Enemies can only see you here from an adjacent tile
- Essential for stealth gameplay
- Ghost Nodes also function as blind spots

#### Gateway
**Name:** Network Gateway
**Description:** Secure tunnel to the next network layer. Step here to progress deeper into the system.

**Visual:** `>` symbol

**Tactical Notes:**
- Level exit/goal
- Must reach to advance
- Ends current level

---

### Items (Collectibles)

#### Code Hack (❀)
**Name:** The code's color name, like "Crimson Code"

**Additional Info:**
- Type: Code Fragment
- Color indicates effect type (randomized per run)
- Discovered colors show their effect description
- Unknown colors show "Effect: ???" and "(Use to discover)"
- The color is listed at the bottom, like "Color: Crimson"

**Tactical Value:**
- Identify which code hack type before collecting
- Plan collection routes
- See if already discovered

#### Exploit Pickup (⚠)
**Name:** The exploit's name

**Additional Info:**
- Full exploit description
- Category (Stealth, Combat, Utility or Emergency)
- RAM and heat cost
- Damage, for damaging exploits

**Example:**
```
System Hop

Instantly teleport to any
visible blind spot within
6 tiles. Requires line of
sight. Perfect for
repositioning or escaping.

Category: Stealth
RAM: 3 | Heat: 30
```

#### Permanent Upgrades (▣ ♥ ♦)
**Name:** Varies by type
**Description:** Permanent stat increase

**Types:**
- **Memory Expansion (▣):** +4 RAM
- **Processing Core (♥):** +20 max CPU
- **Cooling Matrix (♦):** +20 max Heat

**Example:**
```
Memory Expansion

High-capacity memory
module. Permanently
expands RAM by 4GB -
equip more complex
exploits simultaneously.

Bonus: +4 RAM
```

#### Data Fragment (♫)
**Name:** Data Fragment
**Description:** Piece of hidden lore - collect to read

**Additional Info:**
- Shows the fragment number

**Tactical Value:**
- Story content (no spoilers in inspection)
- Safe to collect
- No combat impact, but it counts toward the Explorer achievement

---

### Special Nodes

#### Cooling Node (♢)
**Name:** Cooling Node
**Description:** Heat sink process that dissipates 20 units of operational heat. Single-use per visit.

**Effect:** -20°C heat instantly
**Visual:** Hollow diamond, cyan color

**Tactical Value:**
- Plan paths to cooling nodes
- Know locations for heat management
- Use Network Scan to reveal all

#### CPU Recovery Node (♡)
**Name:** CPU Recovery Node
**Description:** Emergency processing restoration point. Recovers 20 CPU when accessed.

**Effect:** +20 CPU instantly
**Visual:** Hollow heart, red color

**Tactical Value:**
- Emergency healing locations
- Plan combat near CPU nodes
- Save for critical moments

#### Ghost Node (♤)
**Name:** Ghost Node
**Description:** Trace obfuscation relay that reduces detection signature by 20%. Also functions as monitoring blind spot for concealment.

**Effect:** -20% trace reduction + blind spot benefits
**Visual:** Hollow spade, purple color

**Tactical Value:**
- Dual purpose (trace reduction + stealth)
- Most useful on Level 3, where trace climbs fastest
- Plan routes through ghost nodes

---

## Info Panel

The info panel in the top right of the screen shows what is under the look cursor.

### Panel Sections

**Title: Entity/Terrain Name**
- Shown in the panel border
- E.g., "Hunter"

**Description**
- Lore-friendly explanation

**Details (if applicable)**
- State, CPU, Vision, Damage, movement (enemies)
- Category, costs, bonus (items)
- A short hint for nodes and blind spots, like "Step on to activate"

**Controls Hint**
- The bottom line of the screen shows the Look Mode keys

---

## Quick Inspection (Mouse)

### Mouse Hover
**Method:** Move the mouse over any seen tile while not in Look Mode

**Effect:**
- The info panel shows the same details Look Mode would
- No mode to enter or exit

**Note:** Left-clicking during normal play does not inspect. Clicking an adjacent tile moves or attacks there, clicking a distant tile auto-walks to it, and clicking yourself waits a turn.

**Use Case:**
- Quick enemy checks during gameplay
- Rapid terrain inspection
- Faster than keyboard navigation

**Example Workflow:**
1. See unknown enemy
2. Hover the mouse over it
3. Read stats in the info panel
4. Make tactical decision

---

## Tactical Applications

### Pre-Combat Scouting

**Check Enemy Stats:**
1. Enter Look Mode (L)
2. Navigate to enemy
3. Read CPU, damage, vision
4. Assess threat level
5. Plan approach accordingly

**Identify Priorities:**
- High-damage enemies (Hunters: 15 dmg)
- High-health tanks (Firewalls: 80 CPU)
- Non-combat threats (Scanners: 0 dmg but alert)
- Special abilities (Viruses: status effects)

### Stealth Planning

**Vision Range Assessment:**
1. Inspect enemy
2. Note vision range (3-8 tiles; Ascension can raise it above what's shown)
3. Calculate safe paths
4. Use blind spots for approach

**Movement Prediction:**
- Check enemy movement type
- "Patrols route" = predictable
- "Random movement" = unpredictable
- "Static guard" = stationary

### Resource Management

**Node Location:**
1. Use Network Scan exploit (reveals all nodes)
2. Inspect nodes via Look Mode
3. Plan routes to cooling/CPU/ghost nodes
4. Prioritize based on needs

**Item Prioritization:**
- Inspect upgrades to know type
- Check exploit pickups for loadout decisions
- Identify code hack colors (if discovered)

### Distance Calculation

**Manual Distance Check:**
- Move cursor from player to target
- Count tiles (slow but accurate; diagonal steps count as 1)
- Determine if in exploit range

**Better Method:**
- Use exploit targeting mode (shows range automatically)
- Threat Scan reveals vision ranges
- Network Scan reveals node locations

---

## Look Mode Best Practices

### For New Players
1. **Inspect everything** - Learn enemy types and terrain
2. **Check unknown enemies** - See stats before engaging
3. **Read item descriptions** - Understand what you're collecting
4. **Learn symbols** - Associate symbols with types
5. **Use freely** - No turn cost, look as much as needed

### For Experienced Players
1. **Mouse hover** - Faster than keyboard navigation
2. **Focus on unknowns** - Skip inspecting familiar enemies
3. **Priority checks** - Only inspect when decision-critical
4. **Muscle memory** - Recognize enemies by color/state without inspecting

### For Speedrunners
1. **Minimal inspection** - Only when absolutely necessary
2. **Enemy state colors** - Yellow/Orange/Red identification without inspection
3. **Item skipping** - Don't inspect items you're not collecting
4. **Pre-run knowledge** - Memorize enemy stats to skip inspection

---

## Advanced Inspection Techniques

### Enemy State Analysis
**Unaware (Yellow):**
- Following patrol/random behavior
- Hasn't detected player
- Safe to approach carefully

**Alert (Orange):**
- Investigating suspicious activity
- Short duration (1 turn)
- May become hostile or return to unaware

**Hostile (Red):**
- Actively pursuing player
- Uses optimal pathfinding
- Alerts nearby enemies

**Disabled (Blue):**
- Cannot move, see, or attack
- From Denial of Service or System Crash
- Safe to ignore or eliminate

### Movement Queue Reading
**When Visible (any moving enemy):**
- Shows next 3 planned moves
- Arrows indicate direction (→ ↑ ← ↓)
- Diagonals (↗ ↖ ↙ ↘)
- Plan around predicted positions

**Queue Invalidation:**
- Changes when enemy state changes
- Recalculates when move blocked
- Hostile enemies get new paths

### Threat Assessment Matrix

**High Threat (Inspect Always):**
- Admin Avatar (250 CPU, 45 damage, 50% resist)
- Hunter (50 CPU, 15 damage, 6 vision)
- Hostile enemies near player

**Medium Threat (Inspect If Uncertain):**
- Patrol (40 CPU, 10 damage, predictable)
- Firewall (80 CPU, 5 damage, blocks paths)
- Virus (35 CPU, 0 damage, inflicts status)

**Low Threat (Rarely Inspect):**
- Scanner (35 CPU, 0 damage, static)
- Bot (25 CPU, 8 damage, but low health)
- Inhibitor (30 CPU, 0 damage, slows only)

---

## Keyboard vs Mouse Inspection

### Keyboard Method
**Pros:**
- Precise tile-by-tile navigation
- Good for methodical exploration
- Works without mouse

**Cons:**
- Slower for distant targets
- Requires entering Look Mode first
- More button presses

**Plus:** The camera follows the cursor, so you can inspect explored areas outside the current view

**Best For:**
- Keyboard-only players
- Scanning large areas systematically
- When precision navigation needed

### Mouse Method
**Pros:**
- Instant (just hover)
- Fast for specific tiles
- Natural and intuitive

**Cons:**
- Requires accurate pointing
- Only covers what's on screen
- A stray click outside Look Mode moves you

**Best For:**
- Quick enemy checks
- Rapid item inspection
- Casual exploration

---

## Common Inspection Scenarios

### Scenario 1: Unknown Enemy Ahead
1. **Spot** unfamiliar symbol
2. **Enter Look Mode** (L), or hover the mouse over it
3. **Inspect** enemy
4. **Read** stats (CPU, damage, vision)
5. **Decide** approach (fight, avoid, stealth)
6. **Exit** Look Mode (L/ESC)

### Scenario 2: Planning Stealth Route
1. **Enter Look Mode**
2. **Inspect** each enemy on path
3. **Note** vision ranges
4. **Check** blind spot positions
5. **Calculate** safe route
6. **Execute** plan

### Scenario 3: Pre-Combat Assessment
1. **Inspect** all nearby enemies
2. **Prioritize** targets (high damage first)
3. **Check** if in exploit range
4. **Plan** attack sequence
5. **Estimate** heat cost of plan
6. **Engage** or reposition

### Scenario 4: Resource Location
1. **Use Network Scan** (reveals all nodes)
2. **Enter Look Mode**
3. **Inspect** revealed nodes
4. **Note** closest cooling/CPU/ghost node
5. **Plan** route to resources
6. **Navigate** accordingly

---

## Inspection Shortcuts

### Quick Reference
- **L:** Enter/Exit Look Mode
- **ESC / Right-Click:** Exit Look Mode
- **Arrows/WASD:** Navigate cursor
- **Mouse:** Move the cursor

### Pro Tips
1. **Mouse hover** - Map tiles and exploit slots show details in the info panel without Look Mode
2. **Exploit targeting** - Built-in range indicators (better than manual distance)
3. **Damage preview** - While aiming a damaging exploit, hovered enemies show the expected result
4. **Threat Scan** - Reveals enemy vision without inspecting each
5. **Network Scan** - Reveals all nodes without inspecting individually

---

## Troubleshooting

**Problem: Info panel not showing details**
- **Solution:** Only tiles you can see or have explored show details. Move the cursor onto a seen tile

**Problem: Can't exit Look Mode**
- **Solution:** Press L, ESC, or right-click

**Problem: Cursor not visible**
- **Solution:** Move cursor - it may be off-screen or same color as background

**Problem: Mouse not moving the cursor**
- **Solution:** Ensure game window has focus and the pointer is over the map

---

## Inspection Philosophy

**Design Intent:**
- **Little hidden information** - Enemy stats and states are visible (code effects stay hidden until used)
- **No turn cost** - Look freely without penalty
- **Tactical empowerment** - Make informed decisions
- **Accessibility** - Both keyboard and mouse supported

**Player Advantage:**
- Know enemy stats
- Plan before engaging
- Understand terrain
- No surprises (except random movement)

---

For related systems:
- **[UI and HUD Guide](UI-and-HUD-Guide)** - Understanding the interface
- **[Enemy Database](Enemy-Database)** - Complete enemy stats reference
- **[Gameplay Mechanics](Gameplay-Mechanics)** - Core game systems
- **[Keybindings](Keybindings)** - All controls including Look Mode
