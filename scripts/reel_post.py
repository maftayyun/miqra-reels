#!/usr/bin/env python3
"""Turn one queued Miqra post (single IMAGE or CAROUSEL) into a vertical reel and
save it as an AdaptlyPost DRAFT for every connected platform.

- Audio: the recitation of the post's own ayah (Mustafa Ismail, everyayah.com).
  If the ayah can't be read from the caption or the audio can't be fetched,
  a bird-sound bed from audio/ is used instead, and summary.json says so.
- Captions: each platform reuses the source post's own caption for that platform.
  A platform the source post didn't target gets the source's long caption, or the
  short Threads/X form for platforms with a short limit.
- Never publishes or schedules. The source post is only read, never changed.

Needs ADAPTLYPOST_API_KEY in the environment (a GitHub secret).
"""
import argparse, datetime, json, math, os, pathlib, re, subprocess, sys, urllib.request

API = "https://post.adaptlypost.com/post/api/v1"
ROOT = pathlib.Path(__file__).resolve().parent.parent
WORK = ROOT / "work"
RECITER = os.environ.get("RECITER", "Mustafa_Ismail_48kbps")
EVERYAYAH = "https://everyayah.com/data"

ACC = {  # connected AdaptlyPost accounts; override with env if they change
    "TIKTOK": os.environ.get("TIKTOK_ACCOUNT", "cmv3dc5vm01mz01pl68dqtypz"),
    "YOUTUBE": os.environ.get("YOUTUBE_ACCOUNT", "cmvump12n009c01phwmlka9xs"),
    "INSTAGRAM": os.environ.get("INSTAGRAM_ACCOUNT", "cmw10c891003001p8d538i4dh"),
    "FACEBOOK": os.environ.get("FACEBOOK_PAGE", "1399152906609939"),
    "THREADS": os.environ.get("THREADS_ACCOUNT", "cmv3d3m9901my01pluz7tan37"),
    "TWITTER": os.environ.get("TWITTER_ACCOUNT", "cmv3dg5oc01n201plrlglxozm"),
    "LINKEDIN": os.environ.get("LINKEDIN_ACCOUNT", "cmv3dhsmf01n401plhtuh6c36"),
    "PINTEREST": os.environ.get("PINTEREST_ACCOUNT", "cmv3fj2qz01ng01plyqouvzcp"),
}
PINTEREST_BOARD = os.environ.get("PINTEREST_BOARD", "1148277304932846170")
SITE = "https://miqrawajiz.org/"
LIMIT = {"TWITTER": 280, "THREADS": 500, "PINTEREST": 500, "TIKTOK": 2200,
         "INSTAGRAM": 2200, "LINKEDIN": 3000, "YOUTUBE": 5000, "FACEBOOK": 60000}
SHORT = {"TWITTER", "THREADS", "PINTEREST"}

SURAHS = ("الفاتحة البقرة آل_عمران النساء المائدة الأنعام الأعراف الأنفال التوبة يونس هود "
          "يوسف الرعد إبراهيم الحجر النحل الإسراء الكهف مريم طه الأنبياء الحج المؤمنون النور "
          "الفرقان الشعراء النمل القصص العنكبوت الروم لقمان السجدة الأحزاب سبأ فاطر يس الصافات "
          "ص الزمر غافر فصلت الشورى الزخرف الدخان الجاثية الأحقاف محمد الفتح الحجرات ق الذاريات "
          "الطور النجم القمر الرحمن الواقعة الحديد المجادلة الحشر الممتحنة الصف الجمعة المنافقون "
          "التغابن الطلاق التحريم الملك القلم الحاقة المعارج نوح الجن المزمل المدثر القيامة الإنسان "
          "المرسلات النبأ النازعات عبس التكوير الانفطار المطففين الانشقاق البروج الطارق الأعلى "
          "الغاشية الفجر البلد الشمس الليل الضحى الشرح التين العلق القدر البينة الزلزلة العاديات "
          "القارعة التكاثر العصر الهمزة الفيل قريش الماعون الكوثر الكافرون النصر المسد الإخلاص "
          "الفلق الناس").split()

def norm(s):
    s = re.sub(r"[ً-ٰٟۖ-ۭـ]", "", s)
    return s.replace("_", " ").translate(str.maketrans("أإآٱ", "اااا")).strip()

SURAH_NO = {norm(n): i for i, n in enumerate(SURAHS, 1)}
DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "01234567890123456789")

def find_ayah(text):
    """(surah_no, first_ayah, last_ayah, surah_name) from the caption, or None."""
    for m in re.finditer(r"\[([^\]:]+):\s*([٠-٩0-9]+)(?:\s*[-–]\s*([٠-٩0-9]+))?\s*\]", text):
        if norm(m.group(1)) in SURAH_NO:
            a = int(m.group(2).translate(DIGITS)); b = int((m.group(3) or m.group(2)).translate(DIGITS))
            return SURAH_NO[norm(m.group(1))], a, b, m.group(1).strip()
    m = re.search(r"سورة\s+(\S+(?:\s+\S+)?)\s+(?:الآية\s+|الاية\s+)?([٠-٩0-9]+)", text)
    if m:
        for name in (m.group(1), m.group(1).split()[0]):
            if norm(name) in SURAH_NO:
                a = int(m.group(2).translate(DIGITS))
                return SURAH_NO[norm(name)], a, a, name
    return None

def call(method, path, body=None):
    req = urllib.request.Request(API + path, method=method,
        data=None if body is None else json.dumps(body).encode(),
        headers={"Authorization": f"Bearer {os.environ['ADAPTLYPOST_API_KEY']}",
                 "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=120) as r:
        data = json.loads(r.read() or b"{}")
    return data.get("data", data.get("result", data)) if isinstance(data, dict) else data

def download(url, dest):
    req = urllib.request.Request(url, headers={"User-Agent": "miqra-reels"})
    with urllib.request.urlopen(req, timeout=120) as r, open(dest, "wb") as f:
        f.write(r.read())

def duration(path):
    return float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries",
        "format=duration", "-of", "csv=p=0", str(path)], text=True).strip())

def ff(*args):
    subprocess.run(["ffmpeg", "-v", "error", "-y", *map(str, args)], check=True)

# ---------- audio ----------
GAP = 1.2  # silence between repeats of the recitation
XF = 0.8   # cross-fade between slides

def recitation(surah, a, b):
    """One block: ayahs a..b back to back, then GAP seconds of silence."""
    files = []
    for n in range(a, b + 1):
        dest = WORK / f"ayah_{surah:03d}{n:03d}.mp3"
        download(f"{EVERYAYAH}/{RECITER}/{surah:03d}{n:03d}.mp3", dest)
        files.append(dest)
    ins = sum((["-i", f] for f in files), [])
    chains = "".join(f"[{i}:a]aresample=48000,aformat=channel_layouts=stereo,apad=pad_dur=0.3[x{i}];"
                     for i in range(len(files)))
    cat = "".join(f"[x{i}]" for i in range(len(files)))
    block = WORK / "block.wav"
    ff(*ins, "-filter_complex", f"{chains}{cat}concat=n={len(files)}:v=0:a=1,apad=pad_dur={GAP}[o]",
       "-map", "[o]", block)
    return block

HOLD = 9.0       # seconds each card stays fully on screen, enough to read it calmly
HOLD_LAST = 6.0  # the closing card (logo and link line) needs less
MAX_LEN = 90.0   # keep reels within 90 s (Facebook and Instagram reels)

def holds_for(n_slides):
    """How long each slide is shown, before the cross-fades are taken off."""
    h = [HOLD + XF] * n_slides
    if n_slides > 2:
        h[-1] = HOLD_LAST + XF
    total = sum(h) - XF * (n_slides - 1)
    if total > MAX_LEN and n_slides > 1:  # shorten evenly, never below 7 s a card
        cut = (total - MAX_LEN) / n_slides
        h = [max(7.0 + XF, x - cut) for x in h]
    return h

def plan(n_slides, block_len):
    """Total length, how many times the recitation plays, and each slide's time.
    The length follows the cards (reading time), not the recitation."""
    h = holds_for(n_slides)
    total = sum(h) - XF * (n_slides - 1)
    reps = 1 if block_len <= 0 else min(3, max(1, math.ceil(total / block_len)))
    return total, reps, h

def build_audio(src, reps, total, bird, bed=None):
    """bird=True: the bird sound alone. Otherwise the recitation, played reps times,
    over a quiet bird bed (bed) that runs the whole reel, so no part is silent."""
    out = WORK / "audio.wav"
    if bird:
        ff("-stream_loop", "-1", "-i", src, "-af",
           f"atrim=0:{total:.2f},volume=0.5,afade=t=in:d=1.5,afade=t=out:st={total-2:.2f}:d=2",
           "-ar", "48000", "-ac", "2", out)
    elif bed:
        ff("-stream_loop", str(reps - 1), "-i", src, "-stream_loop", "-1", "-i", bed, "-filter_complex",
           f"[0:a]loudnorm=I=-14:TP=-1.5:LRA=11,apad,atrim=0:{total:.2f}[r];"
           f"[1:a]atrim=0:{total:.2f},volume=0.12,aresample=48000,aformat=channel_layouts=stereo[b];"
           f"[r][b]amix=inputs=2:duration=first:normalize=0,"
           f"afade=t=in:d=0.15,afade=t=out:st={total-1.5:.2f}:d=1.5[o]",
           "-map", "[o]", "-ar", "48000", "-ac", "2", out)
    else:
        ff("-stream_loop", str(reps - 1), "-i", src, "-af",
           f"loudnorm=I=-14:TP=-1.5:LRA=11,apad,atrim=0:{total:.2f},afade=t=in:d=0.15,afade=t=out:st={total-0.6:.2f}:d=0.6",
           "-ar", "48000", "-ac", "2", out)
    return out

# ---------- video ----------

def render(out, audio, total, imgs, holds):
    n = len(imgs)
    ins, chains = [], []
    for k, im in enumerate(imgs):
        per = holds[k]
        ins += ["-loop", "1", "-t", f"{per:.3f}", "-i", im]
        chains.append(
            f"[{k}:v]split[a{k}][b{k}];"
            f"[a{k}]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,"
            f"boxblur=30:2,eq=brightness=-0.12[bg{k}];"
            f"[b{k}]scale=1000:1760:force_original_aspect_ratio=decrease[fg{k}];"
            f"[bg{k}][fg{k}]overlay=(W-w)/2:(H-h)/2,"
            f"zoompan=z='min(1+0.0005*on,1.035)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)'"
            f":d={int(per * 30)}:s=1080x1920:fps=30,format=yuv420p,setsar=1[s{k}]")
    fc, last, off = ";".join(chains), "s0", 0.0
    for k in range(1, n):
        off += holds[k - 1] - XF
        fc += f";[{last}][s{k}]xfade=transition=fade:duration={XF}:offset={off:.2f}[x{k}]"
        last = f"x{k}"
    ff(*ins, "-i", audio, "-filter_complex", fc, "-map", f"[{last}]", "-map", f"{n}:a",
       "-t", f"{total:.2f}", "-c:v", "libx264", "-preset", "medium", "-crf", "20",
       "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart", out)

# ---------- captions ----------
REF = re.compile(r"(\?ref=|utm_source=)(tiktok|facebook|instagram|youtube|threads|twitter|x|linkedin|pinterest)\b")

def retag(text, platform):
    return REF.sub(lambda m: m.group(1) + platform.lower(), text)

def short_form(long_text):
    """The queue's own Threads/X form: header, the ayah, then the link line."""
    paras = [p for p in long_text.split("\n\n") if p.strip()]
    return "\n\n".join(paras[:2] + ["التفسير كاملًا في مِقْرأ. الرابط في الحساب.\n#مقرأ #الجامع_الوجيز"])

def fit(text, limit):
    if len(text) <= limit:
        return text
    paras = text.split("\n\n")
    while len(paras) > 3 and len("\n\n".join(paras)) > limit:
        del paras[2]  # drop the tafsir body first, keep the header and the closing lines
    text = "\n\n".join(paras)
    return text if len(text) <= limit else text[: limit - 1].rstrip() + "…"

def captions(post, targets):
    own = {p["platform"]: (p.get("tiktokCaption") or p.get("text") or "") for p in post.get("platforms", [])}
    long_src = next((own[k] for k in ("FACEBOOK", "INSTAGRAM", "TIKTOK", "LINKEDIN") if own.get(k)), post["text"])
    short_src = next((own[k] for k in ("THREADS", "TWITTER") if own.get(k)), None)
    out = {}
    for t in targets:
        if own.get(t):
            text, from_ = own[t], "own"
        elif t in SHORT and len(retag(long_src, t)) <= LIMIT[t]:  # already short (TikTok-style)
            text, from_ = retag(long_src, t), "long"
        elif t == "PINTEREST":  # the pin carries its own link, so no "link in profile" line
            paras = [x for x in long_src.split("\n\n") if x.strip()]
            text, from_ = "\n\n".join(paras[:2] + ["التفسير كاملًا في مِقْرأ.\n#مقرأ #الجامع_الوجيز"]), "short"
        elif t in SHORT:
            text, from_ = (short_src or short_form(long_src)), "short"
        else:
            text, from_ = retag(long_src, t), "long"
        out[t] = {"text": fit(text, LIMIT[t]), "from": from_}
    return out

AR = str.maketrans("0123456789", "٠١٢٣٤٥٦٧٨٩")
NO_LINK = {"FACEBOOK", "INSTAGRAM", "THREADS", "TWITTER"}   # playbook: «الرابط في الحساب.»
WITH_LINK = {"YOUTUBE", "LINKEDIN"}                        # playbook: link in the caption

def test_captions(post, ref, targets):
    """Video-test captions that follow the playbook: TikTok keeps its own caption;
    every other platform gets the opening sentence in Arabic-Indic digits and at
    most two hashtags. YouTube and LinkedIn carry the ?ref link; Facebook, Instagram,
    Threads and X say the link is in the profile; Pinterest carries no link at all,
    because Pinterest blocked the site link as possible spam on 16 Dec 2026."""
    own = {p["platform"]: (p.get("tiktokCaption") or p.get("text") or "") for p in post.get("platforms", [])}
    src = own.get("TIKTOK") or post["text"]
    first = src.split("\n")[0]
    sentence = re.split(r"\s*اقرأ", first)[0].strip().translate(AR)
    if not sentence.endswith("."):
        sentence += "."
    tags = "#الجامع_الوجيز"
    if ref:
        tags = f"#سورة_{ref[3].replace(' ', '_')} " + tags
    out = {}
    for t in targets:
        if t == "TIKTOK":
            text, from_ = src, "own"
        elif t in WITH_LINK:
            text, from_ = f"{sentence}\nاقرأ التفسير كاملاً مجاناً: {SITE}?ref={t.lower()}\n{tags}", "test"
        elif t in NO_LINK:
            text, from_ = f"{sentence}\nالتفسير كاملاً في مِقْرأ. الرابط في الحساب.\n{tags}", "test"
        else:  # PINTEREST
            text, from_ = f"{sentence}\nالتفسير كاملاً في مِقْرأ.\n{tags}", "test"
        out[t] = {"text": fit(text, LIMIT[t]), "from": from_}
    return out

# ---------- main ----------
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("post_id")
    ap.add_argument("--platforms", default="all", help="comma list, or all")
    ap.add_argument("--audio", default="recitation", choices=["recitation", "birds"])
    ap.add_argument("--bird", default="")
    ap.add_argument("--draft", default="true")
    ap.add_argument("--captions", default="source", choices=["source", "test"],
                    help="test = video-test captions that follow the playbook")
    ap.add_argument("--planned-at", default="",
                    help="ISO time stored as the draft's planned date (nothing is scheduled)")
    a = ap.parse_args()
    WORK.mkdir(exist_ok=True)

    post = call("GET", f"/social-posts/{a.post_id}")
    if post.get("contentType") not in ("IMAGE", "CAROUSEL"):
        sys.exit(f"Post {a.post_id} is {post.get('contentType')}, not an image or carousel")
    slides = []
    for i, url in enumerate(post["mediaUrls"], 1):
        dest = WORK / f"slide_{i:02d}{pathlib.Path(url).suffix or '.jpg'}"
        download(url, dest); slides.append(str(dest))

    ref = find_ayah(post["text"]) or next(
        (r for p in post.get("platforms", []) for r in [find_ayah(p.get("text") or "")] if r), None)
    audio_kind, note = "birds", ""
    if a.audio == "recitation" and ref:
        try:
            block = recitation(*ref[:3]); audio_kind = "recitation"
        except Exception as e:  # recitation unreachable: fall back to birds
            note = f"recitation failed: {e}"
    elif a.audio == "recitation":
        note = "no ayah reference found in the caption"
    if audio_kind == "recitation":
        total, reps, holds = plan(len(slides), duration(block))
        birds = sorted((ROOT / "audio").glob("*.mp3"))
        bed = next((b for b in birds if b.stem == a.bird), None) or \
            birds[datetime.date.today().toordinal() % len(birds)]
        audio = build_audio(block, reps, total, bird=False, bed=bed)
    else:
        birds = sorted((ROOT / "audio").glob("*.mp3"))
        bird = next((b for b in birds if b.stem == a.bird), None) or \
            birds[datetime.date.today().toordinal() % len(birds)]
        total, reps, holds = plan(len(slides), 0)
        audio = build_audio(bird, 1, total, bird=True); audio_kind = f"birds:{bird.stem}"

    out = WORK / f"reel_{a.post_id}.mp4"
    render(out, audio, total, slides, holds)
    ff("-i", out, "-vf", "fps=1/3,scale=216:-1,tile=8x2", "-frames:v", "1", WORK / "sheet.jpg")

    targets = list(ACC) if a.platforms == "all" else [p.strip().upper() for p in a.platforms.split(",")]
    caps = test_captions(post, ref, targets) if a.captions == "test" else captions(post, targets)
    title = (f"تفسير سورة {ref[3]} {ref[1]}" + (f"-{ref[2]}" if ref[2] != ref[1] else "")
             + " | الجامع الوجيز") if ref else post["text"].splitlines()[0]
    if a.captions == "test":
        title = title.translate(AR)
    summary = {"post": a.post_id, "type": post["contentType"], "slides": len(slides),
               "ayah": ref[:3] if ref else None, "audio": audio_kind, "repeats": reps,
               "length": round(duration(out), 1), "note": note, "title": title[:100],
               "captions": caps, "source_scheduledAt": post.get("scheduledAt"),
               "source_platforms": [p["platform"] for p in post.get("platforms", [])],
               "planned_at": a.planned_at or None}
    (WORK / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1))
    print(json.dumps({k: v for k, v in summary.items() if k != "captions"}, ensure_ascii=False))

    if a.draft.lower() != "true":
        return
    up = call("POST", "/upload-urls", {"files": [{"fileName": out.name, "mimeType": "video/mp4"}]})
    u = (up.get("urls") or up)[0] if isinstance(up, dict) else up[0]
    req = urllib.request.Request(u["uploadUrl"], data=out.read_bytes(), method="PUT",
                                 headers={"Content-Type": "video/mp4"})
    urllib.request.urlopen(req, timeout=600).read()

    ids = {"TIKTOK": "tiktokConnectionIds", "YOUTUBE": "youtubeConnectionIds",
           "INSTAGRAM": "instagramConnectionIds", "FACEBOOK": "pageIds",
           "THREADS": "threadsConnectionIds", "TWITTER": "twitterConnectionIds",
           "LINKEDIN": "linkedinConnectionIds", "PINTEREST": "pinterestConnectionIds"}
    body = {"contentType": "VIDEO", "saveAsDraft": True, "timezone": "Asia/Amman",
            "text": caps.get("FACEBOOK", next(iter(caps.values())))["text"],
            "mediaUrls": [u["publicUrl"]], "platforms": targets, "thumbnailTimestampMs": 1000,
            "platformTexts": [{"platform": t, "text": c["text"]} for t, c in caps.items()]}
    if a.planned_at:  # with saveAsDraft this is only the draft's planned date
        body["scheduledAt"] = a.planned_at
    for t in targets:
        body[ids[t]] = [ACC[t]]
    if "TIKTOK" in targets:
        body["tiktokConfigs"] = [{"connectionId": ACC["TIKTOK"], "privacyLevel": "PUBLIC_TO_EVERYONE",
            "caption": caps["TIKTOK"]["text"], "allowComments": True, "allowDuet": False,
            "allowStitch": False, "autoAddMusic": False}]
    if "YOUTUBE" in targets:
        body["youtubeConfigs"] = [{"connectionId": ACC["YOUTUBE"], "postType": "SHORTS",
            "videoTitle": title[:100], "privacyStatus": "public"}]
    if "INSTAGRAM" in targets:
        body["instagramConfigs"] = [{"connectionId": ACC["INSTAGRAM"], "postType": "REEL"}]
    if "FACEBOOK" in targets:
        body["facebookConfigs"] = [{"pageId": ACC["FACEBOOK"], "postType": "REEL",
                                    "videoTitle": title[:255]}]
    if "PINTEREST" in targets:
        pin = {"connectionId": ACC["PINTEREST"], "boardId": PINTEREST_BOARD, "title": title[:100]}
        if a.captions != "test":  # the video test sends no link to Pinterest (spam block, 16 Dec)
            pin["link"] = SITE + "?ref=pinterest"
        body["pinterestConfigs"] = [pin]
    draft = call("POST", "/social-posts", body)
    summary["draft"] = draft.get("postId") or draft.get("id")
    (WORK / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1))
    print(f"draft={summary['draft']}")

if __name__ == "__main__":
    main()
