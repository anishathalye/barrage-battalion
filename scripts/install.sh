#!/bin/bash
# Builds Barrage Battalion and installs it on a connected iPhone or in the Simulator.
set -euo pipefail
cd "$(dirname "$0")/.."

usage() {
    cat <<'EOF'
Usage: scripts/install.sh [options]

Builds the game, installs it on your iPhone and launches it.

  --team ID        Apple development team ID (found automatically when possible)
  --device ID      UDID of the iPhone to use (default: the first connected iPhone)
  --bundle-id ID   Bundle identifier (default: derived from the team ID)
  --simulator      Install in the iOS Simulator instead (no Apple Account needed)
  --xcode          Set up signing and open the project in Xcode instead of building
  --reset-project  Discard local edits to BarrageBattalion.xcodeproj (signing is kept)
  -h, --help       Show this help

The script uses the Xcode chosen by xcode-select, or finds an installed one.
Set DEVELOPER_DIR to choose a specific Xcode.

Signing settings are saved in Config/Local.xcconfig, which git ignores.
If Xcode wrote signing settings into BarrageBattalion.xcodeproj, the script
moves them to that file and restores the committed project.
EOF
}

die() { echo "error: $*" >&2; exit 1; }

TEAM="${TEAM:-}"; DEVICE="${DEVICE:-}"; BUNDLE_ID="${BUNDLE_ID:-}"; SIM=0; OPEN=0; RESET=0
while [ $# -gt 0 ]; do
    case "$1" in
        --team) TEAM="${2:?--team needs a value}"; shift 2 ;;
        --device) DEVICE="${2:?--device needs a value}"; shift 2 ;;
        --bundle-id) BUNDLE_ID="${2:?--bundle-id needs a value}"; shift 2 ;;
        --simulator) SIM=1; shift ;;
        --xcode) OPEN=1; shift ;;
        --reset-project) RESET=1; shift ;;
        -h|--help) usage; exit 0 ;;
        *) usage >&2; exit 2 ;;
    esac
done

# --- Xcode ------------------------------------------------------------------
is_xcode() { [ -n "$1" ] && [ -x "$1/usr/bin/xcodebuild" ]; }

# Installed Xcodes, best first: Xcode.app, then the newest release, then betas.
find_xcodes() {
    {
        for app in /Applications/Xcode*.app /Applications/*/Xcode*.app \
                   "$HOME/Applications/Xcode*.app" "$HOME/Applications/*/Xcode*.app"; do
            [ -d "$app" ] && echo "$app"
        done
        mdfind "kMDItemCFBundleIdentifier == 'com.apple.dt.Xcode'" 2>/dev/null || true
    } | sort -u | while IFS= read -r app; do
        is_xcode "$app/Contents/Developer" || continue
        case "$app" in */.Trash/*) continue ;; esac
        rank=1
        case "$app" in
            /Applications/Xcode.app) rank=0 ;;
            *[Bb]eta*) rank=2 ;;
        esac
        version="$(/usr/libexec/PlistBuddy -c 'Print :CFBundleShortVersionString' "$app/Contents/Info.plist" 2>/dev/null || echo 0)"
        printf '%s\t%s\t%s\n' "$rank" "$version" "$app"
    done | sort -t "$(printf '\t')" -k1,1n -k2,2Vr | cut -f3-
}

select_xcode() {
    local out selected app first_error=""
    if [ -n "${DEVELOPER_DIR:-}" ]; then
        out="$(xcodebuild -version 2>&1)" || die "xcodebuild failed with DEVELOPER_DIR=$DEVELOPER_DIR:
$out"
        return
    fi
    if out="$(xcodebuild -version 2>&1)"; then return; fi
    selected="$(xcode-select -p 2>/dev/null || true)"
    # A selected Xcode that fails has a real problem, such as an unaccepted license.
    if is_xcode "$selected"; then
        die "xcodebuild failed for $selected:
$out"
    fi
    while IFS= read -r app; do
        [ -n "$app" ] || continue
        export DEVELOPER_DIR="$app/Contents/Developer"
        local err
        if err="$(xcodebuild -version 2>&1)"; then
            echo "Using $app"
            return
        fi
        [ -n "$first_error" ] || first_error="xcodebuild failed for $app:
$err"
    done <<EOF
$(find_xcodes)
EOF
    unset DEVELOPER_DIR
    [ -z "$first_error" ] || die "$first_error"
    die "no Xcode installation found in /Applications or ~/Applications.
$out
Install Xcode from the App Store and open it once, or set DEVELOPER_DIR to its location."
}
select_xcode

APP=BarrageBattalion
PROJECT="$APP.xcodeproj"
LOCAL=Config/Local.xcconfig
mkdir -p build
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT

# --- Signing settings and the Xcode project ---------------------------------
saved() { # key
    [ -f "$LOCAL" ] || return 0
    sed -n "s|^[[:space:]]*$1[[:space:]]*=[[:space:]]*||p" "$LOCAL" | sed 's|[[:space:]]*//.*||; s|[[:space:]]*$||' | tail -1
}

# A signing value that Xcode wrote into the project, in either format:
#   project.pbxproj   DEVELOPMENT_TEAM = ABCDE12345;
#   project.xcproj    "DEVELOPMENT_TEAM[config=Debug]": "ABCDE12345",
chosen() { # key
    for f in "$PROJECT/project.pbxproj" "$PROJECT/project.xcproj"; do
        [ -f "$f" ] || continue
        tr ',;{}' '\n\n\n\n' < "$f" \
            | sed -n -E "s/^[[:space:]]*\"?$1(\[[^]]*\])*\"?[[:space:]]*[=:][[:space:]]*\"?([A-Za-z0-9._-]+)\"?[[:space:]]*$/\2/p"
    done | tail -1
}

derived_id() { echo "dev.barragebattalion.t$(echo "$1" | tr 'A-Z' 'a-z')"; }

save_signing() { # team bundle-id
    {
        if [ -f "$LOCAL" ]; then
            grep -v -E '^[[:space:]]*(DEVELOPMENT_TEAM|PRODUCT_BUNDLE_IDENTIFIER)[[:space:]]*=' "$LOCAL" || true
        else
            echo "// Written by scripts/install.sh. Not tracked by git."
        fi
        [ -z "$1" ] || echo "DEVELOPMENT_TEAM = $1"
        [ -z "$2" ] || echo "PRODUCT_BUNDLE_IDENTIFIER = $2"
    } > "$TMP/local"
    cmp -s "$TMP/local" "$LOCAL" || cat "$TMP/local" > "$LOCAL"
}

# Move settings chosen in Xcode into Local.xcconfig, then restore the committed project.
SAVED_TEAM="$(saved DEVELOPMENT_TEAM)"
SAVED_ID="$(saved PRODUCT_BUNDLE_IDENTIFIER)"
CHOSEN_TEAM="$(chosen DEVELOPMENT_TEAM)"
[ -n "$CHOSEN_TEAM" ] || CHOSEN_TEAM="$(chosen DevelopmentTeam)"
[ -n "$CHOSEN_TEAM" ] || CHOSEN_TEAM="$(chosen '[a-z-]*team-id')"
CHOSEN_ID="$(chosen PRODUCT_BUNDLE_IDENTIFIER)"

resolve_signing() { # Fills in TEAM and BUNDLE_ID from what is already known.
    [ -n "$TEAM" ] || TEAM="${CHOSEN_TEAM:-$SAVED_TEAM}"
    [ -n "$BUNDLE_ID" ] || BUNDLE_ID="${CHOSEN_ID:-$SAVED_ID}"
    if [ -n "$TEAM" ] && [ -n "$SAVED_TEAM" ] && [ "$TEAM" != "$SAVED_TEAM" ] \
        && [ "$BUNDLE_ID" = "$(derived_id "$SAVED_TEAM")" ]; then
        BUNDLE_ID=""
    fi
    if [ -n "$TEAM" ] && [ -z "$BUNDLE_ID" ]; then BUNDLE_ID="$(derived_id "$TEAM")"; fi
}
resolve_signing
if [ -n "$CHOSEN_TEAM$CHOSEN_ID" ]; then save_signing "$TEAM" "$BUNDLE_ID"; fi

# Xcode cannot open a project that holds both formats, and edits to the committed
# file block later pulls. Other edits are left alone unless --reset-project is given.
if git ls-files --error-unmatch "$PROJECT/project.pbxproj" >/dev/null 2>&1; then
    if [ -n "$CHOSEN_TEAM$CHOSEN_ID" ] || [ -e "$PROJECT/project.xcproj" ] \
        || [ ! -f "$PROJECT/project.pbxproj" ] || [ "$RESET" = 1 ]; then
        rm -f "$PROJECT/project.xcproj"
        git checkout HEAD -- "$PROJECT" || die "could not restore $PROJECT"
    fi
elif [ ! -f "$PROJECT/project.pbxproj" ] && [ ! -f "$PROJECT/project.xcproj" ]; then
    die "$PROJECT is missing. Run git pull or clone the repository again."
fi

find_teams() {
    # Teams of the accounts signed in to Xcode.
    local teams c
    teams="$(defaults read com.apple.dt.Xcode IDEProvisioningTeamByIdentifier 2>/dev/null \
        | sed -n 's/.*teamID = "\{0,1\}\([A-Z0-9]\{10\}\)"\{0,1\};.*/\1/p' | sort -u || true)"
    if [ -z "$teams" ]; then
        # Fall back to the organizational unit of an Apple Development certificate.
        security find-certificate -a -c "Apple Development" -p 2>/dev/null \
            | awk -v d="$TMP" '/BEGIN CERT/{n++} {print > (d "/c" n ".pem")}' || true
        teams="$(for c in "$TMP"/c*.pem; do
                [ -f "$c" ] && openssl x509 -in "$c" -noout -subject -nameopt multiline 2>/dev/null \
                    | sed -n 's/.*organizationalUnitName *= *\([A-Z0-9]\{10\}\).*/\1/p'
            done | sort -u || true)"
    fi
    echo "$teams"
}

if [ "$OPEN" = 1 ]; then
    if [ -z "$TEAM" ]; then
        TEAMS="$(find_teams)"
        if [ "$(echo "$TEAMS" | grep -c . || true)" = 1 ]; then TEAM="$TEAMS"; resolve_signing; fi
    fi
    if [ -n "$TEAM$BUNDLE_ID" ]; then save_signing "$TEAM" "$BUNDLE_ID"; fi
    DEV="$(xcode-select -p)"
    open -a "${DEV%/Contents/Developer}" "$PROJECT"
    echo "Opened $PROJECT."
    exit 0
fi

build() { # destination
    echo "Building $APP (this takes a minute or two)..."
    if ! xcodebuild -project "$PROJECT" -scheme "$APP" -configuration Release \
        -destination "$1" -derivedDataPath build "${@:2}" build > build/install.log 2>&1; then
        grep -E "error:" build/install.log | sort -u | head -20 >&2 || tail -20 build/install.log >&2
        die "build failed. Full log: build/install.log"
    fi
}

if [ "$SIM" = 1 ]; then
    xcrun simctl list devices available -j > "$TMP/sims.json" 2> "$TMP/err" \
        || die "could not list simulators:
$(cat "$TMP/err")"
    UDID="$(/usr/bin/python3 - "$TMP/sims.json" "${DEVICE}" <<'EOF'
import json, sys
devs = [d for rt, ds in json.load(open(sys.argv[1]))["devices"].items() if "iOS" in rt for d in ds]
want = sys.argv[2]
if want:
    devs = [d for d in devs if want in (d["udid"], d["name"])]
else:
    devs = [d for d in devs if "iPhone" in d.get("deviceTypeIdentifier", d["name"])]
devs.sort(key=lambda d: d["state"] != "Booted")
print(devs[0]["udid"] if devs else "")
EOF
)"
    [ -n "$UDID" ] || die "no iPhone simulator found. Add one in Xcode > Settings > Components."
    xcrun simctl boot "$UDID" 2>/dev/null || true
    DEV="$(xcode-select -p)"
    if [ -d "$DEV/../Applications/DeviceHub.app" ]; then open "$DEV/../Applications/DeviceHub.app"
    elif [ -d "$DEV/Applications/Simulator.app" ]; then open "$DEV/Applications/Simulator.app"; fi
    build "id=$UDID"
    PRODUCT="build/Build/Products/Release-iphonesimulator/$APP.app"
    ID="$(/usr/libexec/PlistBuddy -c 'Print :CFBundleIdentifier' "$PRODUCT/Info.plist")"
    xcrun simctl install "$UDID" "$PRODUCT"
    xcrun simctl terminate "$UDID" "$ID" 2>/dev/null || true
    xcrun simctl launch "$UDID" "$ID" >/dev/null
    echo "Running in the Simulator."
    exit 0
fi

# --- Device -----------------------------------------------------------------
if [ -z "$DEVICE" ]; then
    xcrun devicectl list devices --json-output "$TMP/devs.json" >/dev/null 2> "$TMP/err" \
        || die "could not list devices (Xcode 15 or later is required):
$(cat "$TMP/err")"
    DEVICE="$(/usr/bin/python3 - "$TMP/devs.json" <<'EOF'
import json, sys
found = []
for d in json.load(open(sys.argv[1]))["result"]["devices"]:
    p = d.get("properties") or {}
    hw = p.get("hardware") or d.get("hardwareProperties") or {}
    conn = p.get("connection") or d.get("connectionProperties") or {}
    if hw.get("platform") != "iOS" or hw.get("reality") == "simulated" or conn.get("transportType") == "sameMachine":
        continue
    state = conn.get("state") or conn.get("tunnelState") or ""
    if state == "unavailable":
        continue
    rank = (hw.get("deviceType") != "iPhone", state != "connected")
    found.append((rank, hw.get("udid") or d["identifier"]))
print(sorted(found)[0][1] if found else "")
EOF
)"
    [ -n "$DEVICE" ] || die "no iPhone found. Connect it with a cable, unlock it and tap Trust. Or use --simulator."
fi

# --- Signing ----------------------------------------------------------------
if [ -z "$TEAM" ]; then
    TEAMS="$(find_teams)"
    case "$(echo "$TEAMS" | grep -c . || true)" in
        0) die "no development team found. Sign in under Xcode > Settings > Accounts, or pass --team ID." ;;
        1) TEAM="$TEAMS"; resolve_signing ;;
        *) die "several development teams found; pick one with --team ID:
$TEAMS" ;;
    esac
fi
save_signing "$TEAM" "$BUNDLE_ID"

build "id=$DEVICE" -allowProvisioningUpdates -allowProvisioningDeviceRegistration
PRODUCT="build/Build/Products/Release-iphoneos/$APP.app"
echo "Installing on $DEVICE..."
xcrun devicectl device install app --device "$DEVICE" "$PRODUCT" >/dev/null \
    || die "install failed. Check that the iPhone is unlocked and Developer Mode is on."
if xcrun devicectl device process launch --device "$DEVICE" "$BUNDLE_ID" >/dev/null 2>&1; then
    echo "Running on your iPhone."
else
    echo "Installed. If iOS refuses to open it, trust your developer certificate in"
    echo "Settings > General > VPN & Device Management, then open Barrage from the Home Screen."
fi
