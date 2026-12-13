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
