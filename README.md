# Barrage Battalion

A one-thumb 3D lane shooter for iPhone. Start with a single soldier, grow an army through number gates, blast open barrels for heavier weapons, and hold off zombie hordes on the way to a giant boss.

## How to play

Drag left or right anywhere on the screen. Your squad runs and fires on its own, so steering is also aiming. Enemies straight ahead of the squad's center take extra damage. When the squad straddles several targets side by side, each soldier fires at the one in its own lane.

- **Gates** change your squad size. Blue gates add or multiply soldiers and red gates take them away. Gates with rising chevrons gain value when you shoot them.
- **Barrels and tire stacks** hold weapons, troops, or damage and fire-rate boosts. The number on the front is their remaining health. Running into an unbroken one costs soldiers.
- **Linked barrels** are joined by a gold line marked OR. Break one and the other is lost.
- **Bomb barrels and bloaters** explode and clear the crowd around them.
- **Mortar strikes** mark a red lane a moment before the shells land.
- **Bosses** mark red lanes before they slam. Escape a lane aimed at you for a short damage boost. Aim at the moving weak point for extra damage, and destroy the boss's weapon arm to stop the slams. If a fight runs long, the boss becomes exposed and takes growing damage.

There are three standalone stages on the Harbor Span bridge: Toll Plaza, Midspan, and North Tower. Clearing one unlocks the next. Each stage is graded against a par score, and your best score is saved on the device.

### Harbor Breakout

Harbor Breakout is a three-stage run. Your soldiers, weapons, and upgrades carry over from one stage to the next.

- **Choice gates** offer attachments and perks. The squad slows down as it approaches, and cards at the bottom of the screen describe each option. Steer into the one you want.
- **Attachments** change what your shots do: Incendiary, Cryo, Shock, Ricochet, Split Shot, and High Impact. You can hold three; a fourth replaces the oldest.
- **Reactions** reward combinations. Heavy hits shatter chilled enemies, and shock detonates burning ones. Cards mark options that complete a combo.
- **Perks** are twenty rule changes, such as turning your first red gate blue or raising fire rate during a kill streak.
- **Support units** join through a choice gate or wait in cages. Break a cage open to free Sgt. Volt, whose arc cannon shocks crowds, or the Bulldog Tank, which leads the charge and soaks up bites.
- **Sacrifice gates** trade part of your squad for a lasting boost.
- **Route forks** follow each boss. After claiming your spoils, choose between a safer route and an elite route that pays double score. Each fork draws from four routes.

#### Replay

Your first run follows a fixed road. After you win it, or lose twice, every run draws its own seed.

- **Layouts.** Each of the nine run stages has eight or nine layouts, and bosses start at different points in their attack patterns.
- **Twists** change one rule for the whole run, such as bigger explosions or a fourth attachment slot. The menu shows the twist waiting in your next run.
- **Threat levels** open after your first win. There are ten, each adds a rule on top of the ones below it, and winning at your highest level opens the next. Every level adds 10% to your score.
- **Daily run.** Everyone gets the same road and twist on the same date, at threat level 3. Your best score for the day is saved on the device.

Restarting from the pause menu replays the same seed. Retrying from the results screen draws a new one, except in the daily run.

## Install on your iPhone

You need a Mac with Xcode 15 or later and an iPhone on iOS 17 or later. A free Apple Account is enough.

1. In Xcode, open **Settings > Accounts** and sign in with your Apple Account.
2. Connect the iPhone with a cable, unlock it, and tap **Trust**.
3. On the iPhone, turn on **Settings > Privacy & Security > Developer Mode** and restart. If the switch is missing, open Xcode's device window once with the phone connected.
4. Clone this repository and run:

   ```sh
   scripts/install.sh
   ```

5. The first time, iOS may block the app. On the iPhone, open **Settings > General > VPN & Device Management**, choose your developer profile, and tap **Trust**.

The script finds your team and phone, picks a unique bundle identifier, and saves both in `Config/Local.xcconfig`, which git ignores. Pass `--team ID`, `--device UDID`, or `--bundle-id ID` to choose them yourself.

If `xcode-select` points at the Command Line Tools, the script finds an installed Xcode in `/Applications` or `~/Applications` and uses it without changing your system setting. To pick a specific Xcode, set `DEVELOPER_DIR=/path/to/Xcode.app/Contents/Developer`.

Apps signed with a free account expire after seven days. Run `scripts/install.sh` again to renew; your saved scores stay.

### Installing from Xcode

Open `BarrageBattalion.xcodeproj`, pick your iPhone as the destination, and press Run. `git pull` updates the project along with the rest of the code.

To set up signing without editing the project, open it once this way:

```sh
scripts/install.sh --xcode
```

This saves your team and a unique bundle identifier in `Config/Local.xcconfig`, which the project reads automatically.

You can also choose a team and bundle identifier in Xcode under **Signing & Capabilities**. Xcode writes those into the project file. Before your next `git pull`, run `scripts/install.sh --xcode`. It moves both settings into `Config/Local.xcconfig` and restores the committed project, including when Xcode has converted `project.pbxproj` to `project.xcproj`.

If `git pull` refuses to run because of local changes in `BarrageBattalion.xcodeproj`, run this and then pull again:

```sh
git stash && git pull
```

Afterward, `scripts/install.sh --xcode` sets up signing again. If a converted `project.xcproj` is left beside the restored `project.pbxproj`, the same command removes it.

## Run in the Simulator

```sh
scripts/install.sh --simulator
```

## Development

| Path | Contents |
| --- | --- |
| `Sources/SimCore` | Deterministic fixed-tick simulation and autoplay bots |
| `Sources/Autoplay` | Headless balance harness |
| `Content/content.json` | Rules, weapons, enemies, bosses, attachments, perks, support units, threat levels, twists, and stage layouts |
| `App/Sources` | Metal renderer, effects, audio, haptics, and SwiftUI menus |
| `App/Resources` | Shaders and generated models, audio, and textures |
| `assets/audio` | Source samples for the audio build |
| `tools` | Scripts that generate the content and assets |

The simulation knows nothing about rendering. The app reads its state and turns its events into effects, sound, and haptics.

### Tests and balance

```sh
swift test -c release
swift run -c release autoplay --runs 16 --check
swift run -c release autoplay --stage 2 --bots expert --prefs troops,weapons --trace
swift run -c release autoplay --run --route 1 --fav cryo,impact --runs 16 --check
swift run -c release autoplay --run --threat 6 --twist 3 --bots average,expert --layouts --runs 40
```

`autoplay` plays every stage with bots of different skill (`idle`, `random`, `novice`, `average`, `expert`) and build preference (`balanced`, `troops`, `weapons`). It reports win rate, run length, squad size, boss fight length, losses by cause, score, and seconds per reward. `--check` fails if the expert bot wins less than 90% of runs or the idle bot wins at all.

`--run` plays the full three-stage run and reports squad size and damage at each stage, fight lengths, reactions, and how often each pick was taken. `--route` forces the left (0) or right (1) route at every fork, and `--fav` makes bots prefer the listed items. With `--run --check`, the expert bot must win at least 80% of runs.

`--threat N` sets the threat level, `--twist N` forces one twist (0 for none), `--seed N` sets the first seed (1 is the fixed first run), and `--layouts` adds the win rate of each stage layout.

The alternative layouts are generated by `tools/build_content.py`. Each route has a skeleton of slots and its own menu of fights, gates, and loot in `SPECS`.

### Regenerating content and assets

Generated files are committed, so these are only needed after editing a script in `tools/`.

```sh
python3 tools/build_content.py              # Content/content.json
blender -b --python tools/build_models.py   # App/Resources/models.bin
python3 tools/build_audio.py                # App/Resources/audio.bin (needs numpy and ffmpeg)
python3 tools/build_textures.py             # App/Resources/textures.bin (needs numpy, ffmpeg, and curl)
swift tools/build_icon.swift                # app icon
scripts/generate-project.sh                 # Xcode project, after adding source files (needs xcodegen)
```

### Debug launch options

```sh
xcrun simctl launch booted com.example.barragebattalion -stage 1 -bot expert -skip 30 -fps
```

`-stage N` starts a stage directly, `-bot SKILL` lets a bot play, `-skip SECONDS` fast-forwards, `-speed X` scales game speed, `-fps` logs frame rate, and `-unlock` opens every stage and threat level.

`-stage 4` starts the run. `-route 0|1` and `-fav id,id` steer the bot's choices, `-kit id,id` starts with the listed attachments, perks, or support units, and `-events` logs choices and pickups. `-seed N`, `-threat N`, `-twist N`, and `-daily` set up a particular run.

## Assets

The models are original and generated by scripts in this repository. Sound, music, surface textures, and skies are built from CC0 recordings and photographs. See [ASSETS.md](ASSETS.md) for sources and licenses.
