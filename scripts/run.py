#!/usr/bin/env python3
"""Turn one AdaptlyPost fiqh carousel into a vertical reel and save it as a DRAFT.

Never publishes or schedules. The source post is only read, never changed.
Needs ADAPTLYPOST_API_KEY in the environment (a GitHub secret).
"""
import argparse, datetime, json, os, pathlib, subprocess, sys, urllib.request

API = "https://post.adaptlypost.com/post/api/v1"
KEY = os.environ["ADAPTLYPOST_API_KEY"]
TIKTOK = os.environ.get("TIKTOK_ACCOUNT", "cmv3dc5vm01mz01pl68dqtypz")
YOUTUBE = os.environ.get("YOUTUBE_ACCOUNT", "cmvump12n009c01phwmlka9xs")
ROOT = pathlib.Path(__file__).resolve().parent.parent
WORK = ROOT / "work"

def call(method, path, body=None):
    req = urllib.request.Request(API + path, method=method,
        data=None if body is None else json.dumps(body).encode(),
        headers={"Authorization": f"Bearer {KEY}", "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=120) as r:
        data = json.loads(r.read() or b"{}")
    return data.get("data", data.get("result", data)) if isinstance(data, dict) else data

def download(url, dest):
    with urllib.request.urlopen(url, timeout=120) as r, open(dest, "wb") as f:
        f.write(r.read())

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("post_id")
    ap.add_argument("--bird", default="")
    ap.add_argument("--draft", default="true")
    a = ap.parse_args()
    WORK.mkdir(exist_ok=True)

    post = call("GET", f"/social-posts/{a.post_id}")
    if post.get("contentType") != "CAROUSEL":
        sys.exit(f"Post {a.post_id} is {post.get('contentType')}, not a carousel")
    tiktok = next((p for p in post.get("platforms", []) if p.get("platform") == "TIKTOK"), {})
    caption = tiktok.get("tiktokCaption") or tiktok.get("text") or post["text"]
    slides = []
    for i, url in enumerate(post["mediaUrls"], 1):
        dest = WORK / f"slide_{i:02d}.jpg"; download(url, dest); slides.append(str(dest))

    birds = sorted((ROOT / "audio").glob("*.mp3"))
    bird = next((b for b in birds if b.stem == a.bird), None) or \
        birds[datetime.date.today().toordinal() % len(birds)]
    out = WORK / f"reel_{a.post_id}.mp4"
    length = subprocess.check_output([str(ROOT / "scripts/make_reel.sh"), str(out), str(bird), *slides],
                                     text=True).strip().splitlines()[-1]
    # contact sheet for checking: one frame every 4 s
    subprocess.check_call(["ffmpeg", "-v", "error", "-y", "-i", str(out), "-vf",
        "fps=1/4,scale=216:-1,tile=8x2", "-frames:v", "1", str(WORK / "sheet.jpg")])
    print(f"slides={len(slides)} bird={bird.stem} length={length}s")
    (WORK / "summary.json").write_text(json.dumps(
        {"post": a.post_id, "bird": bird.stem, "length": length, "slides": len(slides)}))

    if a.draft.lower() != "true":
        return
    up = call("POST", "/upload-urls", {"files": [{"fileName": out.name, "mimeType": "video/mp4"}]})
    u = (up.get("urls") or up)[0] if isinstance(up, dict) else up[0]
    req = urllib.request.Request(u["uploadUrl"], data=out.read_bytes(), method="PUT",
                                 headers={"Content-Type": "video/mp4"})
    urllib.request.urlopen(req, timeout=600).read()

    yt_caption = caption.replace("?ref=tiktok", "?ref=youtube")
    title = caption.splitlines()[0][:100]
    draft = call("POST", "/social-posts", {
        "contentType": "VIDEO", "saveAsDraft": True, "timezone": "Asia/Amman",
        "text": caption, "mediaUrls": [u["publicUrl"]],
        "platforms": ["TIKTOK", "YOUTUBE"],
        "tiktokConnectionIds": [TIKTOK], "youtubeConnectionIds": [YOUTUBE],
        "platformTexts": [{"platform": "TIKTOK", "text": caption},
                          {"platform": "YOUTUBE", "text": yt_caption}],
        "tiktokConfigs": [{"connectionId": TIKTOK, "privacyLevel": "PUBLIC_TO_EVERYONE",
                           "caption": caption, "allowComments": True, "allowDuet": False,
                           "allowStitch": False, "autoAddMusic": False}],
        "youtubeConfigs": [{"connectionId": YOUTUBE, "postType": "SHORTS",
                            "videoTitle": title, "privacyStatus": "public"}],
    })
    draft_id = draft.get("postId") or draft.get("id")
    print(f"draft={draft_id}")
    s = json.loads((WORK / "summary.json").read_text()); s["draft"] = draft_id
    (WORK / "summary.json").write_text(json.dumps(s))

if __name__ == "__main__":
    main()
