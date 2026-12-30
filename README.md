# Barrage Battalion

A one-thumb 3D lane shooter for iPhone. Start with a single soldier, grow an army through number gates, blast open barrels for heavier weapons, and hold off zombie hordes on the way to a giant boss.

## How to play

Drag left or right anywhere on the screen. Your squad runs and fires on its own, so steering is also aiming.

- **Gates** change your squad size. Blue gates add or multiply soldiers and red gates take them away. Gates with rising chevrons gain value when you shoot them.
- **Barrels and tire stacks** hold weapons, troops, or damage and fire-rate boosts. The number on the front is their remaining health. Running into an unbroken one costs soldiers.
- **Linked barrels** are joined by a gold line marked OR. Break one and the other is lost.
- **Bomb barrels and bloaters** explode and clear the crowd around them.
- **Bosses** mark red lanes before they slam. Escape a lane aimed at you for a short damage boost. Destroy the crane arm to stop the slams.

There are three stages on the Harbor Span bridge: Toll Plaza, Midspan, and North Tower. Clearing one unlocks the next. Each run is graded against a par score, and your best score is saved on the device.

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

```sh
scripts/install.sh --xcode
```

This creates `BarrageBattalion.xcodeproj` and opens it. Select the **BarrageBattalion** target, and under **Signing & Capabilities** choose your team and enter a unique bundle identifier. Then pick your iPhone as the destination and press Run.

Git ignores that project, so signing changes made in Xcode stay out of tracked files and `git pull` keeps working. Run the same command after pulling to pick up project changes. Each run moves the team and bundle identifier you chose into `Config/Local.xcconfig` and resets the rest of the project from the template in `Config/XcodeProject`.

## Run in the Simulator

```sh
scripts/install.sh --simulator
```

## Development

| Path | Contents |
| --- | --- |
| `Sources/SimCore` | Deterministic fixed-tick simulation and autoplay bots |
| `Sources/Autoplay` | Headless balance harness |
| `Content/content.json` | Rules, weapons, enemies, bosses, and stage layouts |
| `App/Sources` | Metal renderer, effects, audio, haptics, and SwiftUI menus |
| `App/Resources` | Shaders and generated models and audio |
| `tools` | Scripts that generate the content and assets |

The simulation knows nothing about rendering. The app reads its state and turns its events into effects, sound, and haptics.

### Tests and balance

```sh
swift test -c release
swift run -c release autoplay --runs 16 --check
swift run -c release autoplay --stage 2 --bots expert --prefs troops,weapons --trace
```

`autoplay` plays every stage with bots of different skill (`idle`, `random`, `novice`, `average`, `expert`) and build preference (`balanced`, `troops`, `weapons`). It reports win rate, run length, squad size, boss fight length, losses by cause, score, and seconds per reward. `--check` fails if the expert bot wins less than 90% of runs or the idle bot wins at all.

### Regenerating content and assets

Generated files are committed, so these are only needed after editing a script in `tools/`.

```sh
python3 tools/build_content.py              # Content/content.json
blender -b --python tools/build_models.py   # App/Resources/models.bin
python3 tools/build_audio.py                # App/Resources/audio.bin (needs numpy)
swift tools/build_icon.swift                # app icon
scripts/generate-project.sh                 # Xcode project template, after adding source files (needs xcodegen)
```

### Debug launch options

```sh
xcrun simctl launch booted com.example.barragebattalion -stage 1 -bot expert -skip 30 -fps
```

`-stage N` starts a stage directly, `-bot SKILL` lets a bot play, `-skip SECONDS` fast-forwards, `-speed X` scales game speed, `-fps` logs frame rate, and `-unlock` opens every stage.

## Assets

All models, sounds, music, and artwork are original and generated by the scripts in this repository. See [ASSETS.md](ASSETS.md).
