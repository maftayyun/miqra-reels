# miqra-reels

Turns a Miqra fiqh carousel in AdaptlyPost into a vertical reel (1080×1920) with a
low bird-sound bed, and saves it as an AdaptlyPost **draft** for TikTok and YouTube
Shorts. It never publishes or schedules, and it never changes the source post.

- `scripts/make_reel.sh`: the slideshow (whole slide over a blurred copy, slow zoom, soft fades).
- `scripts/run.py`: reads the carousel, renders, uploads, creates the draft.
- `audio/`: the allowed bird sounds.
- Secret needed: `ADAPTLYPOST_API_KEY` (Settings → Secrets and variables → Actions).
- Run: Actions → Make reel → Run workflow, with the carousel's post id.
- A contact sheet of each reel lands on the `previews` branch.

## Reels from queued image posts

`scripts/reel_post.py` (workflow "Make reel from a queued post") takes any queued
IMAGE or CAROUSEL post, rotates its own images, and uses the recitation of that
post's ayah (Mustafa Ismail, everyayah.com) as the sound, with bird sounds as the
fallback. It saves one AdaptlyPost VIDEO draft for every connected platform, each
with the source post's own caption for that platform. Run it with `draft=false`
first to check the preview in `previews/<post id>/` (reel.mp4, sheet.jpg,
summary.json with the captions). It never publishes, schedules or edits the source post.

## Video test, 18-31 Dec 2026

Workflow "Video test reel (daily draft)" runs every morning at 07:17 Amman and makes
tomorrow's reel from that day's TikTok tafsir carousel (`data/video_test.json`). It
saves one VIDEO draft for all 8 accounts, with a planned time near 20:00 Amman
(jittered 3-11 minutes) and captions that follow the playbook (`--captions test`):
TikTok keeps its own caption; YouTube and LinkedIn carry the `?ref=` link;
Facebook, Instagram, Threads and X say the link is in the profile; Pinterest has no
link (Pinterest blocked the site link as possible spam on 16 Dec). A day whose draft
already exists on the `previews` branch is skipped. Run it by hand with a date to
make one day. It never publishes or schedules: the drafts wait for approval.
