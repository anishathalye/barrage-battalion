#!/bin/bash
# Regenerates the Xcode project template from project.yml. Needs XcodeGen.
set -euo pipefail
cd "$(dirname "$0")/.."

PROJECT=BarrageBattalion.xcodeproj
TEMPLATE=Config/XcodeProject
# Keep any signing choice made in Xcode, which xcodegen would otherwise discard.
if [ -f "$PROJECT/project.pbxproj" ] && grep -Eq '^[[:space:]]*"?(DEVELOPMENT_TEAM|PRODUCT_BUNDLE_IDENTIFIER|DevelopmentTeam = [A-Z0-9])' "$PROJECT/project.pbxproj"; then
    echo "error: $PROJECT has signing settings. Run scripts/install.sh --xcode first to save them." >&2
    exit 1
fi
xcodegen generate -q
mkdir -p "$TEMPLATE"
cp "$PROJECT/project.pbxproj" "$TEMPLATE/project.pbxproj"
cp "$PROJECT/project.xcworkspace/contents.xcworkspacedata" "$TEMPLATE/contents.xcworkspacedata"
