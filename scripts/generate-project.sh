#!/bin/bash
# Regenerates BarrageBattalion.xcodeproj from project.yml. Needs XcodeGen.
set -euo pipefail
cd "$(dirname "$0")/.."

PROJECT=BarrageBattalion.xcodeproj
# Keep any signing choice made in Xcode, which xcodegen would otherwise discard.
for f in "$PROJECT/project.pbxproj" "$PROJECT/project.xcproj"; do
    if [ -f "$f" ] && grep -Eq '(DEVELOPMENT_TEAM|PRODUCT_BUNDLE_IDENTIFIER|DevelopmentTeam|team-id)(\[[^]]*\])*"?[[:space:]]*[=:][[:space:]]*"?[A-Za-z0-9]' "$f"; then
        echo "error: $f has signing settings. Run scripts/install.sh --xcode first to save them." >&2
        exit 1
    fi
done
rm -f "$PROJECT/project.xcproj"
xcodegen generate -q
