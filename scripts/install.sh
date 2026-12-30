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
  -h, --help       Show this help

Signing settings are saved in Config/Local.xcconfig, which git ignores.
EOF
}

die() { echo "error: $*" >&2; exit 1; }

TEAM="${TEAM:-}"; DEVICE="${DEVICE:-}"; BUNDLE_ID="${BUNDLE_ID:-}"; SIM=0
while [ $# -gt 0 ]; do
    case "$1" in
        --team) TEAM="${2:?--team needs a value}"; shift 2 ;;
        --device) DEVICE="${2:?--device needs a value}"; shift 2 ;;
        --bundle-id) BUNDLE_ID="${2:?--bundle-id needs a value}"; shift 2 ;;
        --simulator) SIM=1; shift ;;
        -h|--help) usage; exit 0 ;;
        *) usage >&2; exit 2 ;;
    esac
done

xcodebuild -version >/dev/null 2>&1 || die "Xcode is required. Install it from the App Store and open it once."
APP=BarrageBattalion
mkdir -p build
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT

build() { # destination
    echo "Building $APP (this takes a minute or two)..."
    if ! xcodebuild -project "$APP.xcodeproj" -scheme "$APP" -configuration Release \
        -destination "$1" -derivedDataPath build "${@:2}" build > build/install.log 2>&1; then
        grep -E "error:" build/install.log | sort -u | head -20 >&2 || tail -20 build/install.log >&2
        die "build failed. Full log: build/install.log"
    fi
}

if [ "$SIM" = 1 ]; then
    xcrun simctl list devices available -j > "$TMP/sims.json"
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
    xcrun devicectl list devices --json-output "$TMP/devs.json" >/dev/null 2>&1 || die "could not list devices (Xcode 15 or later is required)."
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
LOCAL=Config/Local.xcconfig
saved() { [ -f "$LOCAL" ] && sed -n "s/^$1 *= *//p" "$LOCAL" | tail -1 || true; }
[ -n "$TEAM" ] || TEAM="$(saved DEVELOPMENT_TEAM)"
[ -n "$BUNDLE_ID" ] || BUNDLE_ID="$(saved PRODUCT_BUNDLE_IDENTIFIER)"

if [ -z "$TEAM" ]; then
    # Teams of the accounts signed in to Xcode.
    TEAMS="$(defaults read com.apple.dt.Xcode IDEProvisioningTeamByIdentifier 2>/dev/null \
        | sed -n 's/.*teamID = "\{0,1\}\([A-Z0-9]\{10\}\)"\{0,1\};.*/\1/p' | sort -u || true)"
    if [ -z "$TEAMS" ]; then
        # Fall back to the organizational unit of an Apple Development certificate.
        TEAMS="$(security find-certificate -a -c "Apple Development" -p 2>/dev/null \
            | awk -v d="$TMP" '/BEGIN CERT/{n++} {print > (d "/c" n ".pem")}' || true
            for c in "$TMP"/c*.pem; do
                [ -f "$c" ] && openssl x509 -in "$c" -noout -subject -nameopt multiline 2>/dev/null \
                    | sed -n 's/.*organizationalUnitName *= *\([A-Z0-9]\{10\}\).*/\1/p'
            done | sort -u || true)"
    fi
    case "$(echo "$TEAMS" | grep -c . || true)" in
        0) die "no development team found. Sign in under Xcode > Settings > Accounts, or pass --team ID." ;;
        1) TEAM="$TEAMS" ;;
        *) die "several development teams found; pick one with --team ID:
$TEAMS" ;;
    esac
fi
[ -n "$BUNDLE_ID" ] || BUNDLE_ID="dev.barragebattalion.t$(echo "$TEAM" | tr 'A-Z' 'a-z')"

cat > "$LOCAL" <<EOF
// Written by scripts/install.sh. Not tracked by git.
DEVELOPMENT_TEAM = $TEAM
PRODUCT_BUNDLE_IDENTIFIER = $BUNDLE_ID
EOF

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
