#!/bin/bash
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
export JAVA_HOME="${JAVA_HOME:-/Library/Java/JavaVirtualMachines/jdk-17.jdk/Contents/Home}"
export ANDROID_HOME="${ANDROID_HOME:-/opt/homebrew/share/android-commandlinetools}"
export ANDROID_SDK_ROOT="$ANDROID_HOME"
export PATH="$JAVA_HOME/bin:$ANDROID_HOME/platform-tools:$PATH"

if [ ! -d "$ANDROID_HOME/platforms" ]; then
  echo "Android SDK not found at $ANDROID_HOME"
  exit 1
fi

ANDROID_DIR="$ROOT/android"
if [ ! -d "$ANDROID_DIR" ]; then
  echo "android/ missing. Run: npm run prebuild:android"
  exit 1
fi

printf 'sdk.dir=%s\n' "$ANDROID_HOME" > "$ANDROID_DIR/local.properties"

# 每次打包自动递增 versionCode 与 patch 版本号，确保 Android 覆盖安装识别为「更新」而非「重装」
VERSION_INFO="$(node -e '
const fs = require("fs");
const path = require("path");
const root = process.argv[1];
const gradlePath = path.join(root, "android", "app", "build.gradle");
const appJsonPath = path.join(root, "app.json");

let gradle = fs.readFileSync(gradlePath, "utf8");
const codeMatch = gradle.match(/versionCode\s+(\d+)/);
const nameMatch = gradle.match(/versionName\s+"(\d+)\.(\d+)\.(\d+)"/);
if (!codeMatch || !nameMatch) {
  console.error("Failed to parse versionCode/versionName in build.gradle");
  process.exit(1);
}
const nextCode = Number(codeMatch[1]) + 1;
const nextName = `${nameMatch[1]}.${nameMatch[2]}.${Number(nameMatch[3]) + 1}`;
gradle = gradle
  .replace(/versionCode\s+\d+/, `versionCode ${nextCode}`)
  .replace(/versionName\s+"[^"]+"/, `versionName "${nextName}"`);
fs.writeFileSync(gradlePath, gradle);

const appJson = JSON.parse(fs.readFileSync(appJsonPath, "utf8"));
appJson.expo.version = nextName;
fs.writeFileSync(appJsonPath, JSON.stringify(appJson, null, 2) + "\n");

process.stdout.write(`${nextName} ${nextCode}`);
' "$ROOT")"
read -r NEXT_VER NEXT_CODE <<< "$VERSION_INFO"
echo "Bumped version to v${NEXT_VER} (versionCode ${NEXT_CODE})"

rm -rf "$ANDROID_DIR/app/.cxx" "$ANDROID_DIR/app/build/intermediates/cxx"
cd "$ANDROID_DIR"
./gradlew assembleRelease --no-daemon -PreactNativeArchitectures=arm64-v8a

APK_SRC="$ANDROID_DIR/app/build/outputs/apk/release/app-release.apk"
APK_DST="$ROOT/书架-v${NEXT_VER}-b${NEXT_CODE}-$(date +%Y%m%d%H%M%S).apk"
if [ ! -f "$APK_SRC" ]; then
  echo "APK not found: $APK_SRC"
  exit 1
fi
cp -f "$APK_SRC" "$APK_DST"
ls -lh "$APK_DST"
echo "APK ready: $APK_DST"
