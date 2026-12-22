#!/usr/bin/env python3
"""Pick the video-test reel to make. Prints shell lines for GITHUB_OUTPUT:
post_id, date and planned_at (or nothing when there is nothing to do).

- With a date (YYYY-MM-DD), makes that day's reel.
- Without one (the daily run), makes tomorrow's reel, Amman time.
- Skips a day whose draft already exists on the previews branch.
- The planned time is 20:00 Amman plus 3-11 minutes, never on :00/:15/:30/:45
  (playbook jitter rule), the same for a given date every time.
"""
import datetime, json, pathlib, random, subprocess, sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
plan = json.loads((ROOT / "data/video_test.json").read_text())
AMMAN = datetime.timezone(datetime.timedelta(hours=3))

day = sys.argv[1] if len(sys.argv) > 1 and sys.argv[1] else \
    (datetime.datetime.now(AMMAN).date() + datetime.timedelta(days=1)).isoformat()
post_id = plan["days"].get(day)
if not post_id:
    print(f"note=no video-test reel for {day}"); sys.exit(0)

try:
    done = json.loads(subprocess.check_output(
        ["git", "show", f"FETCH_HEAD:previews/{post_id}/summary.json"], stderr=subprocess.DEVNULL))
except Exception:
    done = {}
force = len(sys.argv) > 2 and sys.argv[2] == "force"
if done.get("draft") and not force:
    print(f"note=draft {done['draft']} already made for {day}"); sys.exit(0)

rnd = random.Random(day)
minute = rnd.choice([m for m in range(3, 12) if m % 15])
d = datetime.date.fromisoformat(day)
local = datetime.datetime(d.year, d.month, d.day, plan["planned_hour_amman"], minute,
                          rnd.randrange(60), tzinfo=AMMAN)
birds = sorted(f.stem for f in (ROOT / "audio").glob("*.mp3"))
print(f"post_id={post_id}")
print(f"bird={birds[d.toordinal() % len(birds)]}")  # a different bird each day, in a cycle
print(f"date={day}")
print("planned_at=" + local.astimezone(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"))
