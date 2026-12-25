# Status Effects Reference

Complete guide to all temporary status effects in Rogue Signal Protocol.

## Overview

Status effects are temporary conditions that modify player or enemy behavior. Player effects are listed in the **bottom status panel** with their remaining turns.

**Key Features:**
- Several effects can be active at once
- Turn counters shown next to effect names
- Effects expire automatically when their counter runs out
- Virus and Movement Slowed can be removed early with the Antivirus exploit
- Timed effects are not cleared when you take the gateway; they keep counting down on the next level

---

## Positive Effects (Player Buffs)

Beneficial status effects that enhance your capabilities.

### Traffic Masquerade (Invisibility)

**Source:** Traffic Masquerade exploit
**Duration:** 5 turns
**RAM Cost:** 2 | **Heat Cost:** 25

**Effect:**
- Enemies can't see you, so they can't spot you or escalate their alert state from seeing you
- Enemies other than the Admin Avatar can't attack you while it lasts
- Walk through enemy vision cones freely
- Exploit and bump attacks get the +10 shadow damage bonus while you're invisible

**Limitations:**
- **The Admin Avatar sees through it** and can still attack you
- Attacking does not end invisibility, but an enemy you damage and don't kill turns Hostile
- Nothing ends it early; it simply runs out after 5 turns

**Strategic Uses:**
- Bypass dense enemy clusters
- Reposition for ambushes
- Escape from pursuit
- Explore danger zones safely

**Tips:**
- Use before entering high-threat areas
- Combine with System Hop for maximum mobility
- Don't waste turns - move aggressively while active
- Plan ambush positions for when invisibility expires

---

### Speed Boost

**Source:** Code hack (which color is random each run)
**Duration:** 3 enemy turns

**Effect:**
- You get extra actions before enemies act: after an enemy turn you get 2 free actions, then your next action ends the turn as normal
- Moves, bump attacks, exploits and waiting all use up an action
- The status bar shows `Speed Moves(N)` while you have free actions left
- Using a second Speed Boost while one is active does nothing (the code is still used up)
- If you are slowed by an Inhibitor, Speed Boost cancels the slow first and only the leftover turns become a boost

**Strategic Uses:**
- Rapid repositioning
- Double damage output in combat
- Quick escapes from danger
- Explore large areas fast

**Tips:**
- Don't waste on waiting - stay active
- Best used in combat for double attacks
- Combine with high-damage exploits
- Great for speedrun attempts

---

### Enhanced Vision

**Source:** Code hack (which color is random each run)
**Duration:** 5 turns (using another adds 5 more)

**Effect:**
- **+2 vision range** added to player base vision (15 to 17 tiles)
- Lets you see through walls while active
- See enemies farther away
- Plan routes more effectively
- Spot threats before they spot you

**Strategic Uses:**
- Scouting ahead in unexplored areas
- Early enemy detection
- Better positioning for ambushes
- Safer navigation

**Tips:**
- Best used when exploring new areas
- Less useful in small rooms
- Combine with Threat Scan for maximum awareness
- Good for stealth-focused runs

---

### Exploit Efficiency

**Source:** Code hack (which color is random each run)
**Duration:** 8 turns (using another adds 8 more)

**Effect:**
- **-40% heat cost** for all exploits
- Rounded down (e.g., 25 heat to 15 heat)
- Bump attacks generate 30% less heat
- Passive cooling rises from 2 to 3 heat per turn

**Strategic Uses:**
- Spam high-heat exploits (System Crash, Denial of Service, Logic Bomb)
- Combat-heavy approaches
- Rapid exploit chaining
- Heat management for long fights

**Tips:**
- Save high-heat exploits for when this is active
- Longest duration buff (8 turns) - use aggressively
- Great for Heat Master achievement (stay under 50 heat)
- Plan ahead: Activate before big fights

---

## Negative Effects (Debuffs)

Harmful status effects that hinder player capabilities.

### Virus

**Source:** Virus enemy attacks
**Duration:** +3 turns per hit, capped at 10
**Damage:** 3 CPU per turn

**Effect:**
- **Continuous CPU damage** every turn while active
- Damage can kill you if CPU reaches 0
- Each Virus hit adds 3 turns to the counter, up to a maximum of 10
- Stacks with other sources of damage

**Curing:**
- **Antivirus exploit** removes immediately
- **Time:** Expires after duration
- **Cannot** be cured by CPU restoration

**Strategic Response:**
- **Priority:** Use Antivirus as soon as possible
- **Math:** 10 turns = 30 CPU damage (1/3 of base health!)
- **Avoid:** Stay away from Virus enemies (V symbol)
- **Early game:** More dangerous when CPU is lower

**Enemy Behavior:**
- Virus enemies (V) deal no direct damage; their attack applies the virus instead
- They attack from any adjacent tile, diagonals included
- One hit is enough to infect you

**Tips:**
- Always equip Antivirus when Viruses are present
- Don't let virus stack with combat damage
- Avoid Virus enemies in tight corridors
- Use ranged attacks (Code Injection) to kill from safety

---

### Movement Slowed

**Source:** Inhibitor enemy attacks
**Duration:** +2 turns per hit, capped at 5
**Effect Type:** Action disadvantage

**Effect:**
- **Enemies get 2 moves for each action you take**
- The message log shows "Movement inhibition: Enemies get double moves"
- Shown in the status bar with a counter, like `Slowed(2)`
- If you have Speed Boost active, an Inhibitor hit removes boost turns first; only the excess becomes slow

**Curing:**
- **Antivirus exploit** removes it immediately
- **Speed Boost** code hack cancels it (leftover boost turns still apply)
- **Time:** Expires when the counter runs out

**Strategic Response:**
- **Immediate threat:** Use Antivirus or a known Speed Boost code
- **Alternative:** Kill the Inhibitor before it hits you again
- **Combat:** Every action you take still lets enemies act twice, including exploits

**Enemy Behavior:**
- Inhibitor enemies (I) deal no direct damage
- 30 CPU, 4 vision, random movement
- Their attack applies the slow instead of damage

**Tips:**
- Slow is less dangerous than Virus on its own (no damage), but deadly next to other enemies
- Ranged exploits let you deal with threats before they close the gap
- Antivirus is usually a lower priority than curing a Virus

---

### Disabled (Enemy-Only)

**Source:** Denial of Service exploit (player uses on enemies)
**Duration:** 5 turns
**Targets:** Enemies in radius 1 of target point

**Effect on Enemies:**
- **Cannot move, see, or attack** for 5 turns
- Resets the enemy to Unaware
- Shown in blue on the map
- Still visible and targetable
- Disabled enemies can't alert others

**Strategic Uses:**
- Crowd control for grouped enemies
- Create safe paths through enemy clusters
- Temporary removal of threats
- Buying time for positioning

**Notes:**
- Player cannot be disabled
- Exploit-only effect (no enemy can disable you)
- Disabled and Stunned are the same enemy state; durations add together if applied again

---

### Stunned (Enemy-Only)

**Source:** System Crash exploit (radius 3 around you)
**Duration:** 3 turns
**Targets:** Enemies in radius that survive the 30 damage

**Effect on Enemies:**
- **Cannot move, see, or attack** for 3 turns
- Same state as Disabled, just shorter
- Resets the enemy to Unaware

**Effect on Player:**
- **You take 30 damage** (System Crash self-damage)
- You are not stunned and can act right away
- High risk, high reward

**Strategic Uses:**
- Last resort when surrounded
- Take multiple enemies out of combat at once
- Stun the group, then walk away while they recover

**Warning:**
- Self-damage can kill you!
- The System Crash warning dialogue helps prevent accidents (turn it off with System Crash Warnings in Settings, or "Don't warn again" in the dialogue)

---

## Effect Interactions

### Stacking Rules

**Multiple Buffs:**
- Can have multiple positive effects simultaneously
- Example: Invisibility + Speed Boost + Enhanced Vision all active
- No diminishing returns

**Multiple Debuffs:**
- Can have Virus + Slowed simultaneously
- Both effects apply independently
- Very dangerous situation

**Buff + Debuff:**
- Can have positive and negative effects together
- Example: Enhanced Vision while Virus is ticking
- Exception: Speed Boost and Movement Slowed cancel each other out
- Must manage both

### Effect Priorities

**Critical (Remove ASAP):**
1. Virus (deals damage over time)

**Important (Remove When Convenient):**
2. Slowed (enemies act twice per action)

### Antivirus Exploit

**What It Removes:**
- Virus
- Movement Slowed
- Does NOT remove buffs (only debuffs)

**Cost:**
- **RAM:** 2
- **Heat:** 25
- **Range:** 0 (self-only)
- **Targeting:** None (instant cleanse)

**When to Use:**
- Virus active and ticking
- Movement Slowed hindering strategy
- Both debuffs active (panic situation)

**When NOT to Use:**
- No debuffs active (wastes turn and heat)
- Debuff about to expire naturally (1 turn left)
- A known Speed Boost code would clear the slow anyway

---

## Status Effect Display

### Bottom Status Panel

**Location:** Bottom of screen in the UI panel, after the "Conditions:" label
**Format:** `Effect Name(turns)`

**Examples:**
- `Invisible(5)` - Traffic Masquerade, invisible for 5 more turns
- `Virus(7)` - Virus ticking for 7 more turns
- `Speed Boost(2)` - 2 enemy turns of boost left
- `Speed Moves(2)` - free actions left before enemies act
- `Slowed(2)` - enemies get double moves for 2 more turns
- `Enhanced Vision(5)`, `Exploit Efficiency(8)`, `Threat Scan(5)`

**Multiple Effects:**
Active effects are listed one after another, harmful ones first. When the row is full it ends with "+N more".

### Turn Counter Behavior

**Decrements:**
- Once per full turn (each time enemies act)
- Free actions from Speed Boost don't count down effects
- Visible countdown lets you plan ahead

**Expiration:**
- Effect removes when counter reaches 0
- The message log notes when most effects expire (for example "Virus purged from system")

---

## Strategic Effect Usage

### Offensive Combinations

**Speed Boost + High Damage:**
- Speed Boost, then use Buffer Overflow twice before the enemy acts
- 40 + 40 = 80 damage, if your heat allows it

**Invisibility + Ambush:**
- Traffic Masquerade, then walk into position and attack
- The +10 shadow bonus applies while invisible as well as in blind spots

**Exploit Efficiency + AOE Spam:**
- Exploit Efficiency (-40% heat), then Logic Bomb
- Normally 35 heat, 21 heat with the buff
- Can use multiple times

### Defensive Combinations

**Invisibility + Speed Boost:**
- Invisible, with extra moves per enemy turn
- Maximum escape potential
- Cover a lot of ground safely

**Enhanced Vision + Threat Scan:**
- See enemies farther (Enhanced Vision +2)
- See their vision cones (Threat Scan)
- Ultimate awareness

**Invisibility + System Hop:**
- Already invisible, then teleport to reposition
- Extremely safe

### Recovery Combinations

**Antivirus + CPU Node:**
- Clear the virus, then restore CPU
- Stops damage + heals
- Priority when low health

**Exploit Efficiency + Cooling Node:**
- Use high-heat exploits cheaply, then cool down
- Maximum exploit usage

---

## Tips & Best Practices

### For Status Management

1. **Track durations** - Plan around expiration times
2. **Use buffs aggressively** - Don't waste turns
3. **Cure debuffs quickly** - Don't let Virus tick for full duration
4. **Combine effects** - Synergies are powerful
5. **Save Antivirus** - Keep it equipped when Viruses present

### For Buff Optimization

1. **Speed Boost** - Plan your extra actions before using it
2. **Invisibility** - Use for high-risk areas, not safe zones
3. **Enhanced Vision** - Best for exploration, not combat
4. **Exploit Efficiency** - Save high-heat exploits for this buff

### For Debuff Prevention

1. **Avoid Virus enemies** - Stay out of melee range
2. **Kill Inhibitors early** - Remove the slow source
3. **Carry Antivirus** - Always available when needed
4. **Don't use System Crash** - Unless truly desperate

### For Combat

1. **Buff before boss fights** - Prepare with code hacks
2. **Disable enemies** - Disabled and Stunned are powerful
3. **Time buffs carefully** - Don't activate too early
4. **Chain effects** - Use multiple buffs in sequence

---

## Effect Reference Table

| Effect | Type | Duration | Source | Removable | Notes |
|--------|------|----------|--------|-----------|-------|
| Traffic Masquerade | Buff | 5 turns | Exploit | Expires | Admin can still see you |
| Speed Boost | Buff | 3 enemy turns | Code hack | Expires | 2 free actions per enemy turn |
| Enhanced Vision | Buff | 5 turns | Code hack | Expires | +2 vision, see through walls |
| Exploit Efficiency | Buff | 8 turns | Code hack | Expires | -40% heat cost |
| Virus | Debuff | +3 per hit, max 10 | Enemy | Antivirus | 3 CPU/turn damage |
| Movement Slowed | Debuff | +2 per hit, max 5 | Enemy | Antivirus, Speed Boost | Enemies move twice per action |
| Disabled | Debuff | 5 turns | Denial of Service | Expires | Enemy-only |
| Stunned | Debuff | 3 turns | System Crash | Expires | Enemy-only; you take 30 damage |

---

For exploit details, see **[Exploit Database](Exploit-Database)**
For code hack system, see **[Code Hacks System](Code-Hacks-System)**
For enemy behaviors, see **[Enemy Database](Enemy-Database)**
