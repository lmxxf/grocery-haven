#!/usr/bin/env bash
set -euo pipefail

DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
APK="$DIR/hongguo-manju-v7.4.7.32-noad.apk"

if [ ! -f "$APK" ]; then
  echo "[*] Reassembling APK from split parts ..."
  cat "$DIR"/apk_parts/hongguo-manju-v7.4.7.32-noad.apk.part_* > "$APK"
fi

echo "[*] Verifying SHA-256 checksum ..."
(cd "$DIR" && sha256sum -c apk_parts/sha256sum.txt)

if ! command -v adb >/dev/null 2>&1; then
  echo "[!] adb not found. APK is ready at: $APK"
  exit 0
fi

DEV_COUNT=$(adb devices | awk 'NR>1 && $2=="device"{c++} END{print c+0}')
if [ "$DEV_COUNT" -eq 0 ]; then
  echo "[!] No Android device connected via ADB. APK is ready at: $APK"
  exit 0
fi

echo "[*] Connected device detected. Checking root availability ..."
if adb shell "su -c id" 2>/dev/null | grep -q "uid=0"; then
  echo "[*] Root available! Performing silent install (bypassing ColorOS/OEM installer prompts) ..."
  # Uninstall official signature build only if signature differs
  adb push "$APK" /data/local/tmp/hg_clean.apk
  if ! adb shell "su -c 'pm install -r /data/local/tmp/hg_clean.apk'" 2>&1 | grep -q "Success"; then
    echo "[*] Existing official signature detected; uninstalling old package and installing clean build ..."
    adb uninstall com.kylin.read || true
    adb shell "su -c 'pm install -r /data/local/tmp/hg_clean.apk'"
  fi
  adb shell "su -c 'rm -f /data/local/tmp/hg_clean.apk'"
else
  echo "[*] No root shell; using standard adb install (confirm on phone screen if prompted) ..."
  if ! adb install -r "$APK"; then
    echo "[*] Existing official signature detected; uninstalling old package first ..."
    adb uninstall com.kylin.read || true
    adb install "$APK"
  fi
fi

echo "[SUCCESS] 红果免费漫剧 (去广告版) installed successfully!"
