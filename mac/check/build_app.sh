#!/bin/bash
# build_app.sh <python folder with the packages> <out.app> <build id> [bundle id] [signing identity, default ad-hoc]
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
python_dir="$1"; app="$2"; build="$3"; bundle="${4:-io.github.hevanti.check}"; identity="${5:--}"
rm -rf "$app"
mkdir -p "$app/Contents/MacOS" "$app/Contents/Resources"
cp -R "$python_dir" "$app/Contents/Resources/python"
clang -O2 -arch arm64 -mmacosx-version-min=14.2 "-DBUILD_ID=\"$build\"" "$here/launcher.c" -o "$app/Contents/MacOS/HevantiSpike"
cat > "$app/Contents/Info.plist" <<PLIST
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
  <key>CFBundleIdentifier</key><string>$bundle</string>
  <key>CFBundleName</key><string>Hevanti Spike</string>
  <key>CFBundleExecutable</key><string>HevantiSpike</string>
  <key>CFBundlePackageType</key><string>APPL</string>
  <key>CFBundleShortVersionString</key><string>0.$build</string>
  <key>CFBundleVersion</key><string>$build</string>
  <key>LSMinimumSystemVersion</key><string>14.2</string>
  <key>NSAppTransportSecurity</key><dict><key>NSAllowsLocalNetworking</key><true/></dict>
  <key>NSHighResolutionCapable</key><true/>
  <key>NSAudioCaptureUsageDescription</key><string>כדי לתמלל את ההרצאה שמתנגנת במחשב. המיקרופון לא בשימוש.</string>
  <key>NSScreenCaptureUsageDescription</key><string>כדי לשמור תמונה של כל שקף חדש.</string>
</dict></plist>
PLIST
# Every binary inside first, then the app around them
find "$app/Contents/Resources" -type f \( -name '*.so' -o -name '*.dylib' -o -path '*/python/bin/python3.12' \) -print0 |
  xargs -0 codesign --force --timestamp=none --sign "$identity" 2>/dev/null
codesign --force --timestamp=none --sign "$identity" "$app"
codesign --verify --deep --strict "$app"
