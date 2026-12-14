#!/bin/sh
# Run an ExtendScript (.jsx) file inside the running Photoshop on macOS and print
# what the script's last expression evaluates to.
#   run.sh script.jsx            run it
#   run.sh --which               print the Photoshop app it would use
# PHOTOSHOP_APP=/Applications/.../Adobe\ Photoshop\ 2026.app overrides the search.
set -e
find_app() {
  if [ -n "$PHOTOSHOP_APP" ]; then echo "$PHOTOSHOP_APP"; return; fi
  # newest "Adobe Photoshop <year>" install wins
  ls -d /Applications/Adobe\ Photoshop*/Adobe\ Photoshop*.app 2>/dev/null | sort | tail -1
}
APP=$(find_app)
if [ -z "$APP" ]; then echo "run.sh: no Adobe Photoshop app found in /Applications (set PHOTOSHOP_APP)" >&2; exit 2; fi
if [ "$1" = "--which" ]; then echo "$APP"; exit 0; fi
[ -f "$1" ] || { echo "usage: run.sh <script.jsx>" >&2; exit 2; }
JSX=$(cd "$(dirname "$1")" && pwd)/$(basename "$1")
# CFURL warnings from osascript are noise; keep real errors and the exit status.
set +e
run_it() { osascript -e "tell application \"$APP\"" -e "do javascript (read POSIX file \"$JSX\" as «class utf8»)" -e 'end tell' 2>&1; }
probe() { osascript -e "tell application \"$APP\"" -e 'do javascript "app.documents.length"' -e 'end tell' 2>&1; }
# Photoshop in the background sometimes refuses every command ("... is not currently available") with no
# dialog open; bringing it to the front fixes it. Check that with a harmless probe BEFORE running the script,
# and never re-run the script itself: a script that failed halfway has already changed the document, and a
# second run duplicates its layers.
if probe | grep -q 'is not currently available'; then
  osascript -e "tell application \"$APP\" to activate" >/dev/null 2>&1
fi
OUT=$(run_it); RC=$?
printf '%s\n' "$OUT" | grep -v 'CFURLGetFSRef was passed a URL which has no scheme'
exit $RC
