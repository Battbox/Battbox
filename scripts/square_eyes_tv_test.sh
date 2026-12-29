#!/usr/bin/env bash
# Drives the Square Eyes app on an Android TV emulator the way a remote would and
# checks that it starts, plays a channel with sound, moves focus, opens and closes
# the captions box, goes to full screen and back, and stops when you press Home.
# Run by .github/workflows/square-eyes-apk.yml; expects SquareEyes-test.apk (built to
# load the page from this checkout at http://10.0.2.2:8080, with its test notes on).
set -u
PKG=tv.squareeyes.app
mkdir -p shots
fail=0
note() { echo "::notice::$*"; }
bad()  { echo "::error::$*"; fail=1; }
key()  { adb shell input keyevent "$1"; sleep "${2:-1}"; }
shot() { adb exec-out screencap -p > "shots/$1.png" 2>/dev/null || true; }
lines() { adb logcat -d -s SquareEyes:I 2>/dev/null | grep -F "SQE:" || true; }
last() { lines | grep -F "SQE: $1" | tail -1 | sed 's/.*SQE: //'; }
count() { lines | grep -cF "SQE: $1"; }
focus() { last "key " | sed -n 's/.* focus=\(.*\) view=.*/\1/p'; }
wait_for_line() {   # wait_for_line <text> <seconds>
  for _ in $(seq 1 "$2"); do
    if lines | grep -qF "$1"; then return 0; fi
    sleep 1
  done
  return 1
}
wait_for_more() {   # wait_for_more <text> <count before> <seconds>
  for _ in $(seq 1 "$3"); do
    if [ "$(count "$1")" -gt "$2" ]; then return 0; fi
    sleep 1
  done
  return 1
}
# walk the remote to one of the buttons under the picture: reach <button id>
reach() {
  for _ in 1 2 3 4 5 6 7 8; do
    case "$(focus)" in
      kdn|kup|ksnd|kcc|kfull) break;;
      kfav|igo) key KEYCODE_DPAD_DOWN 0.7;;            # the star sits above the buttons
      *) key KEYCODE_DPAD_LEFT 0.7;;
    esac
  done
  order="kdn kup ksnd kcc kfull"
  for _ in 1 2 3 4 5 6; do
    now=$(focus); [ "$now" = "$1" ] && return 0
    a=0; b=0; i=0
    for k in $order; do i=$((i+1)); [ "$k" = "$now" ] && a=$i; [ "$k" = "$1" ] && b=$i; done
    if [ "$a" = 0 ]; then key KEYCODE_DPAD_LEFT 0.7
    elif [ "$a" -lt "$b" ]; then key KEYCODE_DPAD_RIGHT 0.7
    else key KEYCODE_DPAD_LEFT 0.7; fi
  done
  [ "$(focus)" = "$1" ]
}

# serve this checkout to the emulator (the emulator reaches the runner at 10.0.2.2)
python3 -m http.server 8080 --bind 0.0.0.0 >/dev/null 2>&1 &
SERVER=$!
trap 'kill $SERVER 2>/dev/null || true' EXIT

adb shell getprop ro.build.version.release | sed 's/^/Android version: /'
adb shell dumpsys package com.google.android.webview 2>/dev/null | grep -m1 versionName | sed 's/^ */WebView /' || true
adb shell wm size || true
adb shell wm density || true

adb install -r SquareEyes-test.apk || { bad "APK did not install"; exit 1; }
adb logcat -c
adb shell am start -W -n "$PKG/.MainActivity" || bad "activity did not start"

if wait_for_line "ready channels=" 90; then
  note "page loaded: $(last 'ready channels=')"
else
  bad "the page never reported ready"
fi
last "ready channels=" | grep -qF "app=true" || bad "the page did not recognise the app"
last "ready channels=" | grep -qF "tv=true" || bad "the app did not say it is on a TV"

# a channel starts by itself, with sound
if wait_for_line "SQE: playing " 120; then
  note "first channel: $(last 'playing ')"
  last "playing " | grep -qF "muted=false" || bad "the first channel started without sound ($(last 'playing '))"
else
  bad "no channel started playing within 120s ($(last 'time '))"
fi
sleep 6
shot 01-home
t1=$(last "time " | sed -n 's/^time \([0-9.]*\) .*/\1/p'); sleep 11; t2=$(last "time " | sed -n 's/^time \([0-9.]*\) .*/\1/p')
if [ -n "$t1" ] && [ -n "$t2" ] && [ "$(echo "$t2 > $t1" | bc -l)" = 1 ]; then note "the picture keeps moving: $t1 then $t2"
else bad "the picture is not moving ($t1 then $t2; $(last 'time '))"; fi

# remote: the arrows reach the page and move its focus
key KEYCODE_DPAD_DOWN; key KEYCODE_DPAD_DOWN; key KEYCODE_DPAD_RIGHT 1.5
shot 02-focus
lines | grep -qF "key ArrowDown" || bad "the remote's arrows did not reach the page"
[ -n "$(focus)" ] && [ "$(focus)" != "none" ] || bad "the remote did not move the focus ($(last 'key '))"
note "focus after three presses: $(focus)"

# OK on a channel in the list tunes to it
before=$(count "tune ")
for _ in 1 2 3 4 5; do case "$(focus)" in k*|v*|i*|none|"") key KEYCODE_DPAD_RIGHT 0.7;; *) break;; esac; done
key KEYCODE_DPAD_DOWN 0.7; key KEYCODE_DPAD_CENTER 1
if wait_for_more "tune " "$before" 10; then note "OK on a channel: $(last 'tune ')"
else bad "OK on a channel in the list did not tune to it (focus was $(focus))"; fi
before=$(count "playing ")
wait_for_more "playing " "$before" 60 && note "it plays: $(last 'playing ')" || echo "::warning::that channel did not start within 60s (may just be a dead stream)"
sleep 3
shot 03-channel

# the captions box: OK opens it, the arrows stay inside it, Back closes only the box
if reach kcc; then
  key KEYCODE_DPAD_CENTER 1.5
  if wait_for_line "SQE: box open" 5; then note "captions box: $(last 'box open')"; else bad "OK on Captions did not open the box"; fi
  key KEYCODE_DPAD_DOWN 1
  last "key " | grep -qF "box=true" || bad "the arrows did not stay inside the captions box ($(last 'key '))"
  shot 04-captions-box
  key KEYCODE_BACK 2
  wait_for_line "SQE: box closed" 5 || bad "Back did not close the captions box"
  adb shell pidof "$PKG" >/dev/null || bad "Back with the captions box open closed the app"
else
  bad "the remote could not reach the Captions button (focus $(focus))"
fi

# full screen: OK on the button, up changes channel, Back returns to the channels
if reach kfull; then
  key KEYCODE_DPAD_CENTER 2
  wait_for_line "SQE: watch true" 5 || bad "OK on Full screen did not go to full screen"
  sleep 5
  shot 05-full-screen
  before=$(count "tune ")
  key KEYCODE_DPAD_UP 1
  wait_for_more "tune " "$before" 8 && note "up in full screen: $(last 'tune ')" || bad "up in full screen did not change channel"
  sleep 8
  shot 06-full-screen-next
  key KEYCODE_BACK 2
  wait_for_line "SQE: watch false" 5 || bad "Back did not leave full screen"
  adb shell pidof "$PKG" >/dev/null || bad "Back from full screen closed the app"
else
  bad "the remote could not reach the Full screen button (focus $(focus))"
fi

# Home in the middle of a channel: the sound must stop; coming back carries on
key KEYCODE_HOME 6
if wait_for_line "SQE: app pause" 5; then
  sleep 6
  last "time " | grep -qF "paused=true" && note "Home stops the channel" || echo "::warning::could not confirm the channel stopped after Home ($(last 'time '))"
else
  bad "the page was not told the app went to the background"
fi
before=$(count "playing ")
adb shell am start -W -n "$PKG/.MainActivity" >/dev/null || bad "the app did not come back from Home"
wait_for_line "SQE: app resume" 8 || bad "the page was not told the app came back"
ok=0
for _ in $(seq 1 45); do
  if last "time " | grep -qF "paused=false" && [ "$(count 'playing ')" -ge "$before" ]; then ok=1; break; fi
  sleep 1
done
[ "$ok" = 1 ] && note "back from Home: the channel carries on ($(last 'time '))" || bad "after Home and back the channel did not carry on ($(last 'time '))"
sleep 4
shot 07-after-home

lines | grep -F "SQE: error" | head -5 | sed 's/.*SQE: /page error: /' | while read -r l; do echo "::error::$l"; done
lines | grep -qF "SQE: error" && fail=1
if adb logcat -d | grep -E "FATAL EXCEPTION|E AndroidRuntime.*$PKG" | head -5 | grep -q .; then
  bad "the app crashed"; adb logcat -d | grep -A12 "FATAL EXCEPTION" | head -40
fi

echo "---- page log ----"; lines | sed 's/.*SQE: /  /' | grep -v "^  time " | tail -60

# The APK that is actually published (release build, loads the live site): it must
# install over the test build, start, and still be running a little later.
if [ -f SquareEyes.apk ]; then
  adb logcat -c
  if adb install -r SquareEyes.apk; then
    adb shell am start -W -n "$PKG/.MainActivity" >/dev/null || bad "the published APK did not start"
    sleep 30
    if adb shell pidof "$PKG" >/dev/null; then note "published APK: installs over the test build, starts and stays running"
    else bad "the published APK is not running 30s after starting"; fi
    if adb logcat -d | grep -E "FATAL EXCEPTION" | head -3 | grep -q .; then
      bad "the published APK crashed"; adb logcat -d | grep -A12 "FATAL EXCEPTION" | head -40
    fi
    shot 08-published-app
  else
    bad "the published APK did not install over the test build"
  fi
fi

# Small copies of the screenshots go into the job log so they can be read back
# without downloading artifacts.
if command -v convert >/dev/null 2>&1; then
  for f in shots/*.png; do
    [ -s "$f" ] || continue
    convert "$f" -resize 960x540 -quality 60 "${f%.png}.jpg" 2>/dev/null || continue
    echo "SHOT-BEGIN $(basename "${f%.png}")"
    base64 -w 100 "${f%.png}.jpg"
    echo "SHOT-END"
  done
fi
exit $fail
