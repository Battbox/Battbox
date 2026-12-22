#!/usr/bin/env bash
# Drives the app on an Android TV emulator the way a remote would and checks
# that it starts, shows the TV layout, moves focus, plays a channel and comes
# back. Run by .github/workflows/build-apk.yml; expects LibnanTV-test.apk
# (built to load the page from this checkout at http://10.0.2.2:8080).
set -u
PKG=tv.libnan.app
mkdir -p shots
fail=0
note() { echo "::notice::$*"; }
bad()  { echo "::error::$*"; fail=1; }
key()  { adb shell input keyevent "$1"; sleep "${2:-1}"; }
shot() { adb exec-out screencap -p > "shots/$1.png" 2>/dev/null || true; }
lines() { adb logcat -d -s LibnanTV:I 2>/dev/null | grep -F "LTV:" || true; }
wait_for_line() {   # wait_for_line <text> <seconds>
  for _ in $(seq 1 "$2"); do
    if lines | grep -qF "$1"; then return 0; fi
    sleep 1
  done
  return 1
}

# serve this checkout to the emulator (the emulator reaches the runner at 10.0.2.2)
python3 -m http.server 8080 --bind 0.0.0.0 >/dev/null 2>&1 &
SERVER=$!
trap 'kill $SERVER 2>/dev/null || true' EXIT

adb shell getprop ro.build.version.release | sed 's/^/Android version: /'
adb shell dumpsys package com.google.android.webview 2>/dev/null | grep -m1 versionName | sed 's/^ */WebView /' || true
adb shell wm size || true
adb shell wm density || true

adb install -r LibnanTV-test.apk || { bad "APK did not install"; exit 1; }
adb logcat -c
adb shell am start -W -n "$PKG/.MainActivity" || bad "activity did not start"

if wait_for_line "ready channels=" 90; then
  note "page loaded: $(lines | grep -F 'ready channels=' | tail -1 | sed 's/.*LTV: //')"
else
  bad "the page never reported ready"
fi
lines | grep -F "ready channels=" | grep -qF "tv=true" || bad "TV layout was not switched on"
lines | grep -F "ready channels=" | grep -qF "app=true" || bad "page did not recognise the app"
# the page reports where its first channel tile really is; a screen that is laid out
# for the remote but collapsed or covered (older browser engines) fails here
check_layout() {   # check_layout <screen> <seconds> <what to say>
  if wait_for_line "layout $1 " "$2"; then
    l=$(lines | grep -F "layout $1 " | tail -1 | sed 's/.*LTV: //')
    note "$3: $l"
    echo "$l" | grep -qF "onscreen=true" || bad "$3: the channel tiles are not visible ($l)"
  else
    bad "$3: no layout report from the page"
  fi
}
check_layout home 20 "home screen"
sleep 3
shot 01-home

# remote: move around the home screen
key KEYCODE_DPAD_RIGHT; key KEYCODE_DPAD_RIGHT; key KEYCODE_DPAD_DOWN 2
shot 02-focus
lines | grep -qF "key ArrowDown" || bad "D-pad presses did not reach the page"

# OK plays the focused channel
key KEYCODE_DPAD_CENTER 1
if wait_for_line "playing " 75; then
  note "playback: $(lines | grep -F 'LTV: playing' | tail -1 | sed 's/.*LTV: //')"
else
  bad "no channel started playing within 75s ($(lines | grep -F 'LTV: error' | tail -1 | sed 's/.*LTV: //'))"
fi
sleep 6
shot 03-player

# Up = next channel
before=$(lines | grep -cF "LTV: playing")
key KEYCODE_DPAD_UP 1
started=0
for _ in $(seq 1 60); do
  if [ "$(lines | grep -cF 'LTV: playing')" -gt "$before" ]; then started=1; break; fi
  sleep 1
done
if [ "$started" = 1 ]; then
  note "channel up: $(lines | grep -F 'LTV: playing' | tail -1 | sed 's/.*LTV: //')"
else
  echo "::warning::the next channel did not start within 60s (may just be a dead stream)"
fi
sleep 4
shot 04-channel-up

# Back closes the player, the app stays open
key KEYCODE_BACK 3
lines | grep -qF "back -> " || lines | grep -qF "closed -> " || bad "Back did not close the player"
shot 05-back
adb shell pidof "$PKG" >/dev/null || bad "the app is no longer running after Back"

# Channels tab + grid
key KEYCODE_DPAD_UP; key KEYCODE_DPAD_UP; key KEYCODE_DPAD_UP; key KEYCODE_DPAD_UP; key KEYCODE_DPAD_UP
key KEYCODE_DPAD_RIGHT; key KEYCODE_DPAD_CENTER 2
check_layout ch 15 "channels screen"
key KEYCODE_DPAD_DOWN; key KEYCODE_DPAD_DOWN 2
shot 06-channels

if adb logcat -d | grep -E "FATAL EXCEPTION|E AndroidRuntime.*$PKG" | head -5 | grep -q .; then
  bad "the app crashed"; adb logcat -d | grep -A12 "FATAL EXCEPTION" | head -40
fi

echo "---- page log ----"; adb logcat -d -s LibnanTV:I | grep -F "LTV:" | sed 's/.*LTV: /  /' | tail -40

# The APK that is actually published (release build, loads the live site): it must
# install over the test build, start, and still be running a little later.
if [ -f LibnanTV.apk ]; then
  adb logcat -c
  if adb install -r LibnanTV.apk; then
    adb shell am start -W -n "$PKG/.MainActivity" >/dev/null || bad "the published APK did not start"
    sleep 25
    if adb shell pidof "$PKG" >/dev/null; then note "published APK: installs over the test build, starts and stays running"
    else bad "the published APK is not running 25s after starting"; fi
    if adb logcat -d | grep -E "FATAL EXCEPTION" | head -3 | grep -q .; then
      bad "the published APK crashed"; adb logcat -d | grep -A12 "FATAL EXCEPTION" | head -40
    fi
    shot 07-published-app
  else
    bad "the published APK did not install over the test build"
  fi
fi

# Small copies of the screenshots go into the job log so they can be read back
# without downloading artifacts.
if command -v convert >/dev/null 2>&1; then
  for f in shots/*.png; do
    [ -s "$f" ] || continue
    convert "$f" -resize 960x540 -quality 62 "${f%.png}.jpg" 2>/dev/null || continue
    echo "SHOT-BEGIN $(basename "${f%.png}")"
    base64 -w 100 "${f%.png}.jpg"
    echo "SHOT-END"
  done
fi
exit $fail
