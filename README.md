# Barrage Battalion

A one-thumb 3D lane shooter for iPhone. Start with a single soldier, grow an army through number gates, blast open barrels for heavier weapons, and hold off zombie hordes on the way to a giant boss.

<p align="center">
<a href="https://raw.githubusercontent.com/anishathalye/assets/master/barrage-battalion/gameplay.mp4">
<img src="https://raw.githubusercontent.com/anishathalye/assets/master/barrage-battalion/gameplay.gif" width="240" alt="Barrage Battalion gameplay preview">
</a>
<br>
<a href="https://raw.githubusercontent.com/anishathalye/assets/master/barrage-battalion/gameplay.mp4">Full gameplay video (MP4)</a>
</p>

> This is a demo game built with Grok 5 Beta from a single prompt, with all of the iteration done autonomously in a Grok Build [project](https://cursor.com/blog/projects).

## Install on your iPhone

You'll need a Mac with Xcode 16 or later and an iPhone on iOS 17 or later. A free Apple Account is all it takes.

1. Open Xcode once to finish its setup and install the iOS platform. Then sign in with your Apple Account under **Xcode > Settings > Accounts** (called **Apple Accounts** in newer versions).
2. Connect your iPhone with a cable, unlock it, and tap **Trust**.
3. On the iPhone, turn on **Settings > Privacy & Security > Developer Mode** and restart. If you don't see the switch, open Xcode's device window once with the phone connected.
4. Clone the repo and run the install script:

   ```sh
   git clone https://github.com/anishathalye/barrage-battalion.git
   cd barrage-battalion
   scripts/install.sh
   ```

5. The first time, iOS may block the app. On the iPhone, open **Settings > General > VPN & Device Management**, choose your developer profile, and tap **Trust**. Then open **Barrage** from your Home Screen.

The script finds your team and phone and saves your signing settings in `Config/Local.xcconfig`, which git ignores. Apps signed with a free account expire after seven days. Run `scripts/install.sh` again to renew, and your progress will still be there.

### Install from Xcode

Prefer Xcode? Clone the repo, then run this to set up signing and open `BarrageBattalion.xcodeproj`:

```sh
scripts/install.sh --xcode
```

Pick your iPhone as the destination and press **Run**.

### Try it in the Simulator

No iPhone or Apple Account needed. From the cloned repo, run:

```sh
scripts/install.sh --simulator
```

<details>
<summary>Signing, updates, and troubleshooting</summary>

The script finds Xcode on its own. To choose a specific copy, set `DEVELOPER_DIR=/path/to/Xcode.app/Contents/Developer`. If a build fails, the full log is in `build/install.log`.

**Signing.** Pass `--team ID`, `--device UDID`, or `--bundle-id ID` to `scripts/install.sh` to override what it picks, or see `--help` for every option. You can also write `Config/Local.xcconfig` yourself:

```
DEVELOPMENT_TEAM = ABCDE12345
PRODUCT_BUNDLE_IDENTIFIER = com.yourname.barragebattalion
```

If you choose a team and bundle identifier in Xcode under **Signing & Capabilities**, Xcode writes them into the project file. Run `scripts/install.sh --xcode` to move them into `Config/Local.xcconfig` and restore the committed project, even if Xcode converted `project.pbxproj` to `project.xcproj`.

**Updating.** Run `git pull`, then install again. If local changes in `BarrageBattalion.xcodeproj` block the pull, run this, then `scripts/install.sh --xcode` to set up signing again:

```sh
git stash && git pull
```

</details>

## How to play

Drag left or right anywhere on the screen. Your squad runs and fires on its own, so steering is also aiming. Enemies straight ahead of the squad's center take extra damage. When the squad straddles several targets side by side, each soldier fires at the one in its own lane.

- **Gates** change your squad size. Blue gates add or multiply soldiers and red gates take them away. Gates with rising chevrons gain value when you shoot them. A gate marked with a question mark hides a gamble.
- **Barrels and tire stacks** hold weapons, troops, or damage and fire-rate boosts. The number on the front is their remaining health. Running into an unbroken one costs soldiers.
- **Linked barrels** are joined by a gold line marked OR. Break one and the other is lost.
- **Bomb barrels and bloaters** explode and clear the crowd around them.
- **Mortar strikes** mark a red lane a moment before the shells land.
- **Bosses** mark red lanes before they attack. Escape a lane aimed at you for a short damage boost, and destroy the boss's weapon arm to stop its signature attack.
- **Stagger and enrage.** Hits on the body do reduced damage. Keep hitting the moving weak point to fill the stagger meter: a staggered boss drops its attack and takes 50% more damage for 2.5 seconds. A timer counts down to enrage, after which the boss attacks faster and grinds the squad down. The first three Operations keep gentler bosses that become exposed instead.

### Regions

| Region | What changes on the road |
| --- | --- |
| Harbor Span | A suspension bridge in daylight. Open road and mortar fire. |
| Dustline Interstate | A desert highway. Wrecks split the road into lanes. |
| Frostpine Pass | An icy mountain bridge. Gates slide, and giant tires and snowballs roll downhill. |
| Blackout Expressway | A city highway in a power cut. Shoot flares to light the road. |
| Quarantine Dam | The crest of a sealed dam. Blast doors open and close lanes, and fire vents burn soldiers and zombies alike. |

### Operations

Twenty handcrafted Operations, four per region, each teach one system in about two minutes. Most hand you a fixed kit, and a few put you in command of a particular commander before you have unlocked it.

Each Operation awards up to three stars: one for clearing it, one for reaching its par score, and one for meeting its objective, such as lighting every flare or losing few soldiers to hazards. Clearing an Operation opens the next in its chapter. A new chapter opens once you clear the first Operation of the chapter before it, or clear a stage in that region during a run.

### The Long Haul

The Long Haul is a run of six stages across three acts, about fifteen minutes in all. It crosses Harbor Span, takes either the desert or the mountain pass, and ends against Patient Zero in the blacked-out city or on the dam. Your soldiers, weapons, and upgrades carry over from one stage to the next.

<details>
<summary>Commanders, weapons, perks, enemies, and bosses</summary>

#### Commanders

| Commander | How it plays |
| --- | --- |
| Captain | Standard rules and a random starting perk |
| Quartermaster | Cheaper barrels, both halves of a linked pair, more contraband, and weaker gates |
| Ranger | At most 30 soldiers in a narrow formation. Extra recruits add damage, and shots pierce. |
| Marshal | Starts with a support unit and commands stronger ones, while soldiers hit softer. Opens once you reach the second act. |
| Gambler | Many gates hide a gamble that usually pays double. Starts with contraband and gets a stronger boost from dodging. Opens after winning five gambles. |
| Sapper | Starts with a grenade launcher, lays mines ahead of the squad, and makes bigger explosions, while soldiers hit softer. Opens after breaking 400 barrels. |

#### Building a squad

- **Choice gates** offer weapons, attachments, and perks. The squad slows down as it approaches, and cards at the bottom of the screen describe each option. Steer into the one you want.
- **Weapons.** There are ten: the rifle, minigun, rocket launcher, a short-range shotgun, a grenade launcher that lobs bouncing shells, a tesla gun whose lightning chains through crowds, an anti-materiel rifle that pierces whole lines, a flamethrower, a disc launcher whose blades carom off the rails, and a seeker pod that hunts elites and special enemies. Switching weapons keeps your weapon levels.
- **Attachments** change what your shots do: Incendiary, Cryo, Shock, Ricochet, Split Shot, High Impact, Corrosive, and Concussive. You can hold three; a fourth replaces the oldest.
- **Reactions** reward combinations. Heavy hits shatter chilled enemies, shock detonates burning ones, and fire melts down corroded ones. Cards mark options that complete a combo.
- **Perks.** There are 66, such as airstrikes after every dodge, a decoy that draws the horde aside, and a replaced weapon that keeps firing from your flanks.
- **Contraband** adds 14 more perks that pair a large bonus with a drawback, both shown before you choose.
- **Prototype weapons** assemble from the second act onward when you hold the right weapon, attachment, and perk. There are ten, and the badge under your weapon shows your progress.
- **Support units** are scarce. One or two caches hide on the map each run, and the fork shows which route holds one. The eight units are Sgt. Volt, the Bulldog Tank, a heavy gunner, a medic, a jeep that rams barricades, a stomping mech, an engineer who plates the squad and lays mines, and a spotter drone.
- **Sacrifice gates** trade part of your squad for a lasting boost.
- **Reinforcements.** A badly thinned squad finds one cheap barrel of troops per stage.

#### On the road

- **Special enemies.** Riot zombies block shots with a shield, saboteurs drain gates, spitters lob acid at a marked lane, chargers stampede down a lane, and screamers speed up the crowd around them. Leapers pounce over the front ranks, burrowers erupt from under the road, menders heal the crowd, and carriers release sprinters.
- **Elites** are armored, split into a pack when killed, regenerate unless burned or corroded, or explode.
- **Hazards.** Wrecks, spike strips, barricades, rolling tires and snowballs, blast doors, fire vents, ambushes, and egg pods that hatch unless destroyed. Amplifier gates strengthen shots that pass through them.
- **Bosses.** Nine bosses: the Foreman; the Wrecker; the Dredger, which floods half the road; the Hijacker, which rewrites gates as penalties; the Bruisers, twins that revive each other; the Plowman, which shoves avalanches down the lanes; the Warden, which sets lanes ablaze; the Broodmother, which lays egg pods; and Patient Zero, which blacks out the road until you light a flare. Champion bosses press harder and add an attack.
- **Route forks** follow each boss. After claiming your spoils, choose between two routes. Each card previews the route's boss, special enemies, and rewards. Elite routes bring tougher enemies, ambushes, and often a champion, and pay 50% more score plus bonus spoils.

</details>

### Endless and Boss Rush

- **Endless** opens after you clear two stages in one run. It cycles through all five regions for up to 40 legs, with a fork after each. From the third leg the road partly follows the strength your squad brings, and from the sixth it presses harder and offers fewer recruits every leg. Your best score counts however the run ends.
- **Boss Rush** opens after you defeat a champion. Fight all nine bosses back to back as champions, picking upgrades between fights.

### Feats and replay

Your first run follows a fixed road. After you win it, or lose twice, every run draws its own seed.

<details>
<summary>Feats, threat levels, mutators, and the daily run</summary>

- **Feats.** There are 97, some earned in one outing and some over time. 43 of them unlock 47 items: commanders, weapons, attachments, perks, support units, modes, and mutators. Nothing raises your stats permanently. Operations lend you locked gear to try.
- **Roads.** Each stage is assembled when it starts from a library of 116 handcrafted pieces. Each run draws four special enemies, four weapons, and 30 perks, and each fork draws from four to eight routes.
- **Twists** change one rule for the whole run, such as rolling barrels or dark roads. The menu shows the twist waiting in your next run.
- **Threat levels** open after your first win. There are twenty, each adds a rule on top of the ones below it, and winning at your highest level opens the next. Rules include ambushes, a toll on every choice, hidden forks, and champion bosses. Every level adds 10% to your score.
- **Mutators.** The Mutate button opens twenty optional rules, such as blacked-out roads, doubled damage and losses, or no support units. Each adds 10–40% to your score.
- **Daily run.** After your first win, everyone gets the same road, twist, and commander on the same date, at threat level 3 and with the full roster. Your best score for the day is saved on the device.
- **Field manual.** The book button on the menu lists feats and what they unlock, prototype recipes, every perk, enemy, and boss, and your best clear with each commander.
- **Report.** After a run, the Report tab shows the costliest moment, damage by source, losses by cause, and the route you took.

</details>

### Saving

Choose **Save & Exit** from the pause menu, or leave the app, and the game keeps your place. **Resume** on the main menu picks it up again. Starting something else gives up the saved game but keeps the feat progress earned in it.

Restarting from the pause menu replays the same seed. Retrying from the results screen draws a new one, except in the daily run.

## Development

| Path | Contents |
| --- | --- |
| `Sources/SimCore` | Deterministic fixed-tick simulation, road director, and autoplay bots |
| `Sources/Autoplay` | Headless balance harness |
| `Content/content.json` | Rules, regions, weapons, enemies, bosses, commanders, attachments, perks, support units, threat levels, twists, mutators, feats, road pieces, Operations, and modes |
| `App/Sources` | Metal renderer, effects, audio, haptics, and SwiftUI menus |
| `App/Resources` | Shaders and generated models, audio, and textures |
| `assets/audio` | Source samples for the audio build |
| `tools` | Scripts that generate the content and assets |

The simulation knows nothing about rendering. The app reads its state and turns its events into effects, sound, and haptics.

<details>
<summary>Tests and balance</summary>

```sh
swift test -c release
swift run -c release autoplay --op op-frost1 --runs 16 --check
swift run -c release autoplay --stage 2 --bots expert --prefs troops,weapons --trace
swift run -c release autoplay --run --commander ranger --region frost --fav cryo,impact --runs 30 --check
swift run -c release autoplay --run --threat 6 --twist 3 --bots average,expert --layouts --runs 40
swift run -c release autoplay --mode endless --limit 20 --bots average,expert --brief
```

`autoplay` plays every Operation with bots of different skill (`idle`, `random`, `novice`, `average`, `expert`) and build preference (`balanced`, `troops`, `weapons`). It reports win rate, run length, squad size, boss fight length, losses by cause, score, and seconds per reward. `--op ID` picks one Operation, `--from N` starts at a stage number, and `--stats` adds the counters that objectives and feats read. `--check` fails if the expert bot wins less than 90% of runs or the idle bot wins at all.

`--run` plays the full six-stage run and reports squad size and damage at each stage against the plan, fight lengths, reactions, results by weapon and boss, and how often each pick was taken. `--commander ID` picks the commander and `--brief` leaves out the pick table. `--route` forces the left (0) or right (1) route at every fork, and `--fav` makes bots prefer the listed items. `--region ID` makes bots take that region at forks. `--mutators a,b` turns on mutators, `--locked` plays with only the starting roster, and `--feats` reports how often each feat is earned. `--mode endless` and `--mode rush` play the other modes, and `--limit N` stops after N stages. With `--run --check`, the expert bot must win at least 60% of runs.

`--stage N` for a stage partway through the run starts with the build a bot carried that far. `--threat N` sets the threat level, `--twist N` forces one twist (0 for none), `--seed N` sets the first seed (1 is the fixed first run), and `--layouts` adds the win rate of each route.

The run's content lives in `tools/content_run.py` and `tools/content_mastery.py`: the roster, the library of road pieces, each route's skeleton of slots, threat levels, mutators, feats, and modes. `Sources/SimCore/Director.swift` fills the slots from the seed and prices everything from the squad the plan expects at that point. Operations live in `tools/content_ops.py`, with their measured difficulty, par scores, and objective targets in `tools/ops_cal.json`.

</details>

<details>
<summary>Regenerating content and assets</summary>

Generated files are committed, so these are only needed after editing a script in `tools/`.

```sh
python3 tools/build_content.py              # Content/content.json
blender -b --python tools/build_models.py   # App/Resources/models.bin
blender -b --python tools/models_mastery.py # App/Resources/models_mastery.bin
python3 tools/build_audio.py                # App/Resources/audio.bin and *_music*.m4a (needs numpy and ffmpeg)
python3 tools/build_textures.py             # App/Resources/textures.bin (needs numpy, ffmpeg, and curl)
swift tools/build_icon.swift                # app icon
scripts/generate-project.sh                 # Xcode project, after adding source files (needs xcodegen)
```

</details>

<details>
<summary>Debug launch options</summary>

```sh
xcrun simctl launch booted com.example.barragebattalion -stage 1 -bot expert -skip 30 -fps
```

If `Config/Local.xcconfig` sets a bundle identifier, use that one in place of `com.example.barragebattalion`.

`-stage N` starts a stage directly, `-bot SKILL` lets a bot play, `-skip SECONDS` fast-forwards, `-speed X` scales game speed, `-fps` logs frame rate, and `-unlock` opens every stage, commander, and threat level.

`-stage 4` starts the run. `-route 0|1` and `-fav id,id` steer the bot's choices, `-kit id,id` starts with the listed weapon, attachments, perks, or support units, or a given number of soldiers, and `-events` logs choices and pickups. `-seed N`, `-threat N`, `-twist N`, and `-daily` set up a particular run. `-commander ID` picks a commander, `-manual` opens the field manual, and `-results` plays the run out and shows its results. `-stage 5` to `-stage 36` start partway through the run with the build a bot carried that far: 9–12 and 17–20 are in the desert, 13–16 and 21–24 in the mountains, 25–28 and 33–34 in the city, and 29–32 and 35–36 on the dam.

`-op ID` starts an Operation, such as `op-frost1`. `-mode endless|rush` picks a mode and `-mutators a,b` turns on mutators. `-show ops` and `-show mutators` open those menus. `-pilot SKILL` lets a bot play whatever you deploy from the menu and records its feats. `-cleared N` marks the first N Operations cleared and `-feats a,b` grants feats, both without saving.

</details>

## Assets

The models are original and generated by scripts in this repository. Sound, music, surface textures, and skies are built from CC0 recordings and photographs. See [ASSETS.md](ASSETS.md) for sources and licenses.
