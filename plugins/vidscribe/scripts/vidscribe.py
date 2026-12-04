#!/usr/bin/env python3
"""vidscribe: screen video -> frames + word-timed transcripts (one model per language you speak) for Claude Code.
Python 3 stdlib only (the optional --emotion layer needs funasr + torch, imported only then). Needs ffmpeg and whisper.cpp (whisper-cli). See README.md."""
import argparse
import json
import math
import os
import re
import shutil
import subprocess
import sys

# Stock lines Whisper writes over silence or noise: it learned from online videos whose subtitles end this way.
HALLUCINATIONS = re.compile(r"(thank(s| you) (so much )?for watching|subscribe|subtitles? by|amara\.org|enjoyed (the|this) video"
                            r"|see you (in the|next)|next video|תודה שצפיתם|כתוביות)", re.I)
# English text below this score where the Hebrew model heard nothing was invented over a pause in two real recordings
# (8.5 and 17.5 min): "to make it easier for you to use." -2.17, "I'm going to go ahead and make a new one." -1.15;
# real English there scored -0.84 and -0.34.
LONE_FLOOR = -1.0


def die(msg):
    sys.exit("vidscribe: " + msg)


def run(cmd, **kw):
    try:
        return subprocess.run(cmd, capture_output=True, text=True, **kw)
    except FileNotFoundError:
        die(f"program not found: {cmd[0]}. Install it (see README.md).")


def avg_lp(d):
    """Port of avg_lp in our call code (stt.py): duration-weighted mean avg_logprob of segments (-9 when none).
    whisper-cli JSON has no avg_logprob per segment, so parse_whisper uses the mean log(p) of the real tokens."""
    segs = d.get("segments") or []
    if not segs:
        return -9.0
    w = [max(0.01, float(s.get("end", 0)) - float(s.get("start", 0))) for s in segs]
    return sum(float(s.get("avg_logprob", -9)) * k for s, k in zip(segs, w, strict=True)) / sum(w)


def is_loop(text):
    """Port of is_loop in our call code (stt.py): 8+ words with under 35% distinct words is a repetition loop."""
    w = re.findall(r"\w+", text or "")
    return len(w) >= 8 and len(set(w)) / len(w) < 0.35


SAME_MARGIN = 0.02


# Letters of languages not written in Latin script. Lets the picker tell speech in such a language with English terms
# in it from another model's translation of that speech (see code_switched).
SCRIPTS = {"he": "\u05d0-\u05ea", "yi": "\u05d0-\u05ea", "ar": "\u0621-\u064a", "fa": "\u0621-\u06cc",
           "ur": "\u0621-\u06d2", "ru": "\u0400-\u04ff", "uk": "\u0400-\u04ff", "bg": "\u0400-\u04ff",
           "sr": "\u0400-\u04ff", "el": "\u0370-\u03ff", "hi": "\u0900-\u097f", "th": "\u0e00-\u0e7f",
           "ko": "\uac00-\ud7a3", "ja": "\u3040-\u30ff\u4e00-\u9fff", "zh": "\u4e00-\u9fff"}


def code_switched(text, lang):
    """2+ words in `lang`'s own script and 1+ Latin word: speech in that language with English terms, which only that
    language's model writes as said (a model forced to another language translates it). A real 17.5 min Hebrew
    recording had five such pieces marked EN by score: "Control או command או שיפט" lost to "Control or Command or Shift"."""
    t = text or ""
    return (lang in SCRIPTS and len(re.findall(f"[{SCRIPTS[lang]}]{{2,}}", t)) >= 2
            and bool(re.search(r"[A-Za-z]{2,}", t)))


def pick(cands, order, margin=SAME_MARGIN):
    """Mark one text per piece. cands = {lang: parsed}; order = the user's languages, first = preferred on a near tie.
    Each model is forced to its language, so on speech in another language it translates (the ivrit model turned
    "Now I am opening the export tab" into Hebrew). A translation scores worse than a transcript, so the best score
    (mean token log(p) of whisper-cli) wins, and the first language in `order` within `margin` of it wins a near tie;
    upstream's 0.3 margin plus "Hebrew letters win" marked Hebrew translations of English speech. Speech mixing a
    non-Latin-script language with English words wins whatever the score when no other text has that script, i.e.
    the others translated it (`code_switched`). A looped or empty text never wins (`screen` empties invented text
    first, so a pause marks another model's filler such as "אה..."). Returns (lang, why)."""
    sc = {lg: avg_lp(cands[lg]) for lg in order}
    note = "logprob " + " ".join(f"{lg} {sc[lg]:.2f}" for lg in order)
    good = [lg for lg in order if (cands[lg].get("text") or "").strip() and not is_loop(cands[lg].get("text"))]
    if not good:
        return order[0], note + " (no speech)"
    if len(good) < len(order):
        note += f" ({', '.join(lg for lg in order if lg not in good)} looped or empty)"
    for lg in good:
        others = [cands[o].get("text") or "" for o in good if o != lg]
        if code_switched(cands[lg].get("text"), lg) and not any(re.search(f"[{SCRIPTS[lg]}]", t) for t in others):
            return lg, note + f" ({lg} mixes its words with English ones)"
    best = max(sc[lg] for lg in good)
    return next(lg for lg in good if sc[lg] >= best - margin), note


def prompt_echo(text, prompt):
    """True when 4+ words and at least 80% of them are the --prompt's own words. Whisper reads the prompt as the speech
    just before the piece, so on a pause it can recite it: a real 8.5 min recording got "In the card, bars, edge,
    overlay, layer" (the prompt's last five terms) six times, each marked as the better text."""
    if not prompt or not text:
        return False
    vocab = set(re.findall(r"\w+", prompt.lower()))
    w = re.findall(r"\w+", text.lower())
    return len(w) >= 4 and sum(x in vocab for x in w) / len(w) >= 0.8


def screen(parsed, prompt):
    """Empty a model's text and tokens when it only recited the prompt or looped, so neither the picker nor the
    bundle treats it as speech. Returns (parsed, dropped) where dropped is {'text', 'why'} or None; the caller keeps
    it in transcript.json so nothing is lost silently."""
    t = parsed.get("text") or ""
    why = ("repeated the --prompt" if prompt_echo(t, prompt) else "looped" if is_loop(t)
           else "a stock video sign-off Whisper invents" if HALLUCINATIONS.search(t) else None)
    if not why:
        return parsed, None
    return {**parsed, "text": "", "tokens": []}, {"text": t, "why": why}


def lone_unsure(c, others):
    """Empty a text from the generic Whisper model when only it heard words (at least one other model listened and
    heard none) and it is unsure (score under LONE_FLOOR): Whisper fills a pause with tutorial-style filler while a
    fine-tuned model stays silent. A fine-tuned model's lone text is kept: it is real filler such as "אה..." even at
    a low score. Returns (c, dropped) like `screen`."""
    t = c.get("text") or ""
    if not others or not t.strip() or any(re.search(r"\w", o.get("text") or "") for o in others) or avg_lp(c) >= LONE_FLOOR:
        return c, None
    return {**c, "text": "", "tokens": []}, {"text": t, "why": f"only it heard words, unsure ({avg_lp(c):.2f})"}


def clean(text, keep_stutters=True):
    """Hallucination filter (from clean_transcript in our call code). Repeats are collapsed only when keep_stutters is off."""
    t = re.sub(r"\s+", " ", text or "").strip()
    if len(t) < 2 or HALLUCINATIONS.search(t):
        return ""
    if not keep_stutters:
        t = re.sub(r"\b(\S+)(\s+\1\b){2,}", r"\1", t, flags=re.I)
    return t


def make_pieces(silences, duration, lo=2.0, hi=30.0):
    """Cut at the middle of each pause. Every piece is lo..hi seconds: a pause is skipped when it would leave
    a piece shorter than lo; with no usable pause a piece is cut hard at hi. silences = [(start, end)]."""
    cuts = sorted((a + b) / 2 for a, b in silences)
    out, start = [], 0.0
    while duration - start > hi or any(start + lo <= c <= duration - lo for c in cuts):
        c = next((x for x in cuts if start + lo <= x <= min(start + hi, duration - lo)), None)
        if c is None:
            if duration - start <= hi:
                break
            c = start + hi
        out.append((start, c))
        start = c
    if out and duration - start < lo:
        out[-1] = (out[-1][0], duration)
    else:
        out.append((start, duration))
    return [(round(a, 3), round(b, 3)) for a, b in out]


def parse_whisper(j, offset=0.0):
    """whisper-cli -ojf JSON -> {'text', 'segments': [{start,end,avg_logprob,text}], 'tokens': [...]} with absolute times."""
    segs, toks, texts = [], [], []
    for s in j.get("transcription", []):
        o = s.get("offsets", {})
        lps = []
        for t in s.get("tokens", []):
            tx = t.get("text", "")
            if tx.startswith("[_"):
                continue
            lps.append(math.log(max(float(t.get("p", 1e-9)), 1e-9)))
            to = t.get("offsets", {})
            toks.append({"t0": round(offset + to.get("from", 0) / 1000, 3), "t1": round(offset + to.get("to", 0) / 1000, 3), "text": tx, "p": round(float(t.get("p", 0)), 3)})
        texts.append(s.get("text", ""))
        segs.append({"start": o.get("from", 0) / 1000, "end": o.get("to", 0) / 1000, "avg_logprob": sum(lps) / len(lps) if lps else -9, "text": s.get("text", "")})
    return {"text": "".join(texts).strip(), "segments": segs, "tokens": toks}


def find_whisper(given):
    for n in ([given] if given else ["whisper-cli", "whisper-cpp"]):
        p = shutil.which(n)
        if p:
            return p
    die("whisper.cpp not found (looked for whisper-cli, whisper-cpp). Run: brew install whisper.cpp")


def detect_silences(wav, noise_db, min_s):
    r = run(["ffmpeg", "-hide_banner", "-i", wav, "-af", f"silencedetect=noise={noise_db}dB:d={min_s}", "-f", "null", "-"])
    starts = [float(x) for x in re.findall(r"silence_start: ([\d.]+)", r.stderr)]
    ends = [float(x) for x in re.findall(r"silence_end: ([\d.]+)", r.stderr)]
    return list(zip(starts, ends, strict=False))


def duration_of(wav):
    r = run(["ffmpeg", "-hide_banner", "-i", wav])
    m = re.search(r"Duration: (\d+):(\d+):([\d.]+)", r.stderr)
    if not m:
        die("cannot read audio duration")
    return int(m[1]) * 3600 + int(m[2]) * 60 + float(m[3])


def transcribe(wb, model, lang, wav, prefix, prompt=None, cpu=False):
    cmd = [wb, "-m", model, "-l", lang, "-f", wav, "-ojf", "-of", prefix, "-nf", "-sns", "-nth", "0.6", "-np"] + (["-ng"] if cpu else [])  # --cpu: whisper.cpp -ng (no GPU/Metal)
    if prompt:
        cmd += ["--prompt", prompt]
    r = run(cmd)
    if r.returncode or not os.path.exists(prefix + ".json"):
        die(f"whisper failed ({lang}): {(r.stderr or '')[-300:]}")
    return read_whisper_json(prefix + ".json")


def read_whisper_json(path):
    """whisper-cli -ojf can write a raw newline inside a "text" string (seen on a Hebrew piece of a real 8.5 min
    recording, 2026-12-04), which json.load refuses by default; strict=False accepts control characters in strings."""
    with open(path, encoding="utf-8") as f:
        return json.load(f, strict=False)


def mmss(s):
    return f"{int(s // 60):02d}:{int(s % 60):02d}"


def window_text(p, model, a, b, keep=True):
    """Only the whole words of piece p (model) that start in [a, b) (word time = first token); falls back to the full text without tokens."""
    full = p["text"][model]
    toks = p.get("tokens", {}).get(model)
    if not full or not toks:
        return full
    words = []  # whole words: a token starting with a space starts a new word; others join the previous one
    for t in toks:
        if words and not t["text"].startswith(" "):
            words[-1][1] += t["text"]
        else:
            words.append([t["t0"], t["text"].strip()])
    return clean(" ".join(w for t0, w in words if a <= t0 < b and w), keep)


EMO_INSTALL = "pip install torch torchaudio funasr modelscope"
EMO_MODEL = "iic/emotion2vec_plus_large"


def tone_from_result(res):
    """FunASR emotion2vec+ result ([{'labels': ['生气/angry', ...], 'scores': [...]}]) -> {label, score, top3}. Labels are 'chinese/english'; keep the English part."""
    r = res[0] if isinstance(res, list) else res
    pairs = sorted(((str(lab).split("/")[-1], float(s)) for lab, s in zip(r["labels"], r["scores"], strict=True)), key=lambda x: -x[1])
    top = [{"label": lab, "score": round(s, 3)} for lab, s in pairs[:3]]
    return {"label": top[0]["label"], "score": top[0]["score"], "top3": top}


def load_emotion(models_dir, model=EMO_MODEL, cpu=False):
    """Heavy import happens here only. Returns f(wav_path) -> tone dict. Model files are kept in <models_dir>/emotion (ModelScope cache redirected there)."""
    cache = os.path.join(models_dir, "emotion")
    os.makedirs(cache, exist_ok=True)
    os.environ.setdefault("MODELSCOPE_CACHE", cache)
    try:
        from funasr import AutoModel
    except ImportError:
        die(f"--emotion needs the optional emotion layer. Run: {EMO_INSTALL}")
    m = AutoModel(model=model, disable_update=True, **({"device": "cpu"} if cpu else {}))
    return lambda wav: tone_from_result(m.generate(wav, granularity="utterance", extract_embedding=False))


def build_bundle(pieces, frames, step, duration, keep=True):
    """Markdown: per time window of `step` seconds: frame, then only the words spoken in that window
    (chosen text marked by model, then the other model's text). The full piece text stays in transcript.json."""
    L = ["# Screen video bundle", "", "Frames and word-timed transcripts of the same speech, one per language model.",
         "[XX] = the text marked for this piece, from the model for language XX; 'other [YY]' = another model's text,",
         "usually a translation when the speech was not in YY. Fix single words and names from it and the screen. Mark guesses.", ""]
    for i, fr in enumerate(frames):
        a, b = i * step, min((i + 1) * step, duration)
        L.append(f"## [{mmss(a)}-{mmss(b)}] frame: {fr}")
        n = 0
        for p in pieces:
            if not (p["start"] < b and p["end"] > a):
                continue
            ch = p["chosen"]
            tc = window_text(p, ch, a, b, keep)
            to = {o: window_text(p, o, a, b, keep) for o in p["text"] if o != ch}
            if not tc and not any(to.values()):
                continue
            n += 1
            L.append(f"- [{ch.upper()}] {tc or '(no speech)'}")
            for o, t in to.items():
                L.append(f"  - other [{o.upper()}]: {t or '(empty)'}")
            if p.get("tone"):
                L.append(f"  - tone: {p['tone']['label']} ({p['tone']['score']:.2f})")
            for k, d in sorted(p.get("dropped", {}).items()):
                L.append(f"  - dropped [{k.upper()}]: {d['why']}, not speech")
        if not n:
            L.append("- (no speech)")
        L.append("")
    return "\n".join(L)


UNSURE = -1.0


def build_transcript(pieces, gap=1.5, longest=40.0):
    """One fluent text to read: only the marked text of each piece, pieces joined into paragraphs (a new one after a
    pause of `gap` s or `longest` s of speech), each led by its start time. A piece whose marked text scored under
    UNSURE ends with (?). The other model's text stays in bundle.md and transcript.json."""
    L = ["# Transcript", "",
         "The marked text of each piece, joined. Speech mixing languages is usually written as said, English words kept;",
         "(?) = the model was unsure. Check doubtful words against bundle.md (the other texts and the frames).", ""]
    para, t0, last = [], None, None
    for p in pieces:
        # whisper-cli puts bidi marks and a stray leading "." or "," on right-to-left pieces (Hebrew, Arabic)
        t = re.sub(r"^[\s.,]+", "", re.sub(r"[\u200e\u200f\u202a-\u202e\u2066-\u2069]", "", p["text"][p["chosen"]]))
        if not t:
            continue
        if p.get("score", 0) < UNSURE:
            t += " (?)"
        if para and (p["start"] - last > gap or p["start"] - t0 > longest):
            L += [f"[{mmss(t0)}] " + " ".join(para), ""]
            para = []
        if not para:
            t0 = p["start"]
        para.append(t)
        last = p["end"]
    if para:
        L += [f"[{mmss(t0)}] " + " ".join(para), ""]
    return "\n".join(L)


def app_dir():
    """Lasting, findable place (never a cache folder the system may clear): the OS app-data folder."""
    if sys.platform == "darwin":
        return os.path.expanduser("~/Library/Application Support/vidscribe")
    return os.path.join(os.environ.get("XDG_DATA_HOME") or os.path.expanduser("~/.local/share"), "vidscribe")


def default_models_dir():
    return os.environ.get("VIDSCRIBE_MODELS") or os.path.join(app_dir(), "models")


def config_path():
    return os.environ.get("VIDSCRIBE_CONFIG") or os.path.join(app_dir(), "config.json")


# One model file per language. A language with a fine-tuned model uses it (variants by name, first = default); every
# other Whisper language uses large-v3 forced to it. "auto" = large-v3 detecting each piece's language, one pass.
GENERIC = ("large-v3.bin", "https://huggingface.co/ggerganov/whisper.cpp/resolve/main/ggml-large-v3.bin")
TUNED = {"he": {  # ivrit-ai fine-tunes of large-v3; both keep English words inside Hebrew speech
    "turbo": ("ivrit-turbo.bin", "https://huggingface.co/ivrit-ai/whisper-large-v3-turbo-ggml/resolve/main/ggml-model.bin"),
    "large": ("ivrit-large.bin", "https://huggingface.co/ivrit-ai/whisper-large-v3-ggml/resolve/main/ggml-model.bin"),
}}


def model_for(lang, variant=None):
    """-> (file name, download URL or None, fine-tuned?). variant: a TUNED name, 'generic', or a file name."""
    if lang in TUNED and variant != "generic":
        v = variant or next(iter(TUNED[lang]))
        if v in TUNED[lang]:
            return TUNED[lang][v] + (True,)
    if variant and variant != "generic" and (lang not in TUNED or variant not in TUNED[lang]):
        return (variant, None, False)
    return GENERIC + (False,)


def read_config():
    try:
        with open(config_path(), encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return {}


def write_config(cfg):
    os.makedirs(os.path.dirname(config_path()), exist_ok=True)
    with open(config_path(), "w", encoding="utf-8") as f:
        json.dump(cfg, f, indent=1)


def parse_langs(text):
    """'he, en' -> ['he', 'en']. Whisper codes (2-3 letters) or 'auto' alone; a wrong code fails here, not mid-run."""
    langs = [x.strip().lower() for x in text.split(",") if x.strip()]
    if not langs or any(not re.fullmatch(r"[a-z]{2,3}|auto", x) for x in langs) or ("auto" in langs and len(langs) > 1):
        die(f"bad languages {text!r}: give Whisper codes separated by commas (he,en or es) or 'auto' alone")
    return langs


def parse_models(items):
    """['he=large'] -> {'he': 'large'}."""
    out = {}
    for it in items or []:
        lang, _, v = it.partition("=")
        if not lang or not v:
            die(f"bad --model {it!r}: use <language>=<variant or file>, e.g. he=large")
        out[lang.strip().lower()] = v.strip()
    return out


NO_LANGS = ("no languages set. Ask the user which languages are spoken in their recordings, then run: "
            "vidscribe.py --set-languages <codes> (Whisper codes, e.g. he,en or es; 'auto' detects any language per piece)")


def show_config(models_dir):
    cfg = read_config()
    langs = cfg.get("languages")
    print(f"config: {config_path()}")
    print(f"languages: {', '.join(langs) if langs else '(not set)'}")
    for lg in langs or []:
        f, url, tuned = model_for("en" if lg == "auto" else lg, cfg.get("models", {}).get(lg))
        path = os.path.join(models_dir, f)
        state = "ok" if os.path.isfile(path) else f"missing: curl -L -o '{path}' {url}" if url else f"missing: {path}"
        print(f"  {lg}: {f} ({'fine-tuned' if tuned else 'generic Whisper large-v3'}) {state}")
    print("fine-tuned variants: " + "; ".join(f"{lg}: {', '.join(v)}" for lg, v in TUNED.items()))


def build_parser():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("video", nargs="?")
    ap.add_argument("--step", type=float, default=5.0, help="seconds between frames")
    ap.add_argument("--keep-stutters", action=argparse.BooleanOptionalAction, default=True, help="do not collapse repeated words (default on)")
    ap.add_argument("--models-dir", default=default_models_dir(), help="folder with the model files (default: $VIDSCRIBE_MODELS, else a lasting app-data folder: macOS ~/Library/Application Support/vidscribe/models, Linux ~/.local/share/vidscribe/models)")
    ap.add_argument("--cpu", action="store_true", help="CPU only: no GPU/Metal for whisper.cpp (-ng) or the emotion model")
    ap.add_argument("--langs", help="languages for this run only, e.g. he,en (default: the saved setting)")
    ap.add_argument("--model", action="append", metavar="LANG=VARIANT", help="model for a language for this run only, e.g. he=large (repeatable)")
    ap.add_argument("--set-languages", metavar="CODES", help="save the languages spoken in your recordings (e.g. he,en) and exit")
    ap.add_argument("--set-model", action="append", metavar="LANG=VARIANT", help="save the model for a language (e.g. he=large, he=turbo, he=generic) and exit")
    ap.add_argument("--show-config", action="store_true", help="print the saved languages, their models and what is missing, and exit")
    ap.add_argument("--whisper-bin")
    ap.add_argument("--out", help="output folder (default: <video name>_vidscribe next to the video)")
    ap.add_argument("--prompt", help="product names and terms, helps spelling")
    ap.add_argument("--emotion", action="store_true", help="optional: speech-emotion model (emotion2vec+ large) on each piece; adds a tone line per window. Needs: " + EMO_INSTALL)
    ap.add_argument("--margin", type=float, default=SAME_MARGIN, help="the first language is marked when its score is within this of the best")
    return ap


def configure(a):
    """--set-languages / --set-model / --show-config. Returns True when one ran (then main exits)."""
    if not (a.set_languages or a.set_model or a.show_config):
        return False
    cfg = read_config()
    if a.set_languages:
        cfg["languages"] = parse_langs(a.set_languages)
    if a.set_model:
        cfg.setdefault("models", {}).update(parse_models(a.set_model))
    if a.set_languages or a.set_model:
        write_config(cfg)
    show_config(a.models_dir)
    return True


def main(argv=None):
    a = build_parser().parse_args(argv)
    if configure(a):
        return
    cfg = read_config()
    langs = parse_langs(a.langs) if a.langs else cfg.get("languages")
    if not langs:
        die(NO_LANGS)
    if not a.video or not os.path.isfile(a.video):
        die(f"video not found: {a.video}")
    variants = {**cfg.get("models", {}), **parse_models(a.model)}
    models = {}
    for lg in langs:
        f, url, tuned = model_for("en" if lg == "auto" else lg, variants.get(lg))
        path = os.path.join(a.models_dir, f)
        if not os.path.isfile(path):
            die(f"model file missing for {lg}: {path}." + (f" Download: curl -L -o '{path}' {url}" if url else " See README.md."))
        models[lg] = (path, tuned)
    if not shutil.which("ffmpeg"):
        die("ffmpeg not found. Run: brew install ffmpeg")
    wb = find_whisper(a.whisper_bin)
    emo = load_emotion(a.models_dir, cpu=a.cpu) if a.emotion else None
    out = a.out or os.path.splitext(a.video)[0] + "_vidscribe"
    os.makedirs(os.path.join(out, "pieces"), exist_ok=True)
    os.makedirs(os.path.join(out, "frames"), exist_ok=True)
    wav = os.path.join(out, "audio.wav")
    r = run(["ffmpeg", "-y", "-i", a.video, "-vn", "-ar", "16000", "-ac", "1", "-c:a", "pcm_s16le", wav])
    if r.returncode:
        die("ffmpeg audio step failed: " + r.stderr[-300:])
    dur = duration_of(wav)
    pcs = make_pieces(detect_silences(wav, -35, 0.5), dur)
    pieces = []
    for i, (s, e) in enumerate(pcs):
        pw = os.path.join(out, "pieces", f"p{i:04d}.wav")
        run(["ffmpeg", "-y", "-ss", str(s), "-t", str(e - s), "-i", wav, "-c:a", "pcm_s16le", pw])
        cands, dropped, tuned = {}, {}, {}
        for lg in langs:
            j = transcribe(wb, models[lg][0], lg, pw, f"{pw[:-4]}_{lg}", a.prompt, a.cpu)
            key = ((j.get("result") or {}).get("language") or "auto") if lg == "auto" else lg  # auto: the detected language
            cands[key], d = screen(parse_whisper(j, s), a.prompt)
            tuned[key] = models[lg][1]
            if d:
                dropped[key] = d
        for k in cands:
            if k not in dropped and not tuned[k]:
                cands[k], d = lone_unsure(cands[k], [c for o, c in cands.items() if o != k])
                if d:
                    dropped[k] = d
        order = list(cands)
        ch, why = pick(cands, order, a.margin)
        pieces.append({"start": s, "end": e, "chosen": ch, "why": why, "score": round(avg_lp(cands[ch]), 3),
                       "text": {k: clean(c["text"], a.keep_stutters) for k, c in cands.items()},
                       "tokens": {k: c["tokens"] for k, c in cands.items()}})
        if dropped:
            pieces[-1]["dropped"] = dropped
        if emo and any(pieces[-1]["text"].values()):
            pieces[-1]["tone"] = emo(pw)
        print(f"piece {i + 1}/{len(pcs)} {mmss(s)}-{mmss(e)} -> {ch}", file=sys.stderr)
    r = run(["ffmpeg", "-y", "-i", a.video, "-vf", f"fps=1/{a.step},scale=1280:-2", "-q:v", "3", os.path.join(out, "frames", "f_%04d.jpg")])
    if r.returncode:
        die("ffmpeg frames step failed: " + r.stderr[-300:])
    frames = sorted(os.path.join("frames", f) for f in os.listdir(os.path.join(out, "frames")) if f.endswith(".jpg"))
    with open(os.path.join(out, "bundle.md"), "w", encoding="utf-8") as f:
        f.write(build_bundle(pieces, frames, a.step, dur, a.keep_stutters))
    with open(os.path.join(out, "transcript.md"), "w", encoding="utf-8") as f:
        f.write(build_transcript(pieces))
    with open(os.path.join(out, "transcript.json"), "w", encoding="utf-8") as f:
        json.dump({"video": os.path.basename(a.video), "duration": dur, "step": a.step, "languages": langs,
                   "keep_stutters": a.keep_stutters, "pieces": pieces}, f, ensure_ascii=False, indent=1)
    print(f"done: {os.path.join(out, 'transcript.md')} (read first) and {os.path.join(out, 'bundle.md')}")


if __name__ == "__main__":
    main()
