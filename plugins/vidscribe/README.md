# vidscribe

Fork of [YoraiLeviAIAgentBot/vidscribe](https://github.com/YoraiLeviAIAgentBot/vidscribe) at `b3db104` (MIT, its
licence kept in `LICENSE`). Changed here: the marked text is now the better-scoring one (upstream's `--margin` defaulted
to 0.3 and a "Hebrew letters win" rule marked Hebrew translations of English speech); the skill warns that each model
translates speech in the other language and that a repeat can survive in only one text. 0.4: text a model invents
in a pause is dropped (a recited `--prompt`, a loop). 0.5: one fluent `transcript.md`; stock video sign-offs and
unsure English that only the English model heard are dropped; Hebrew mixed with English words is always marked
(the English model only translates it); a choice of Hebrew model. 0.6: any languages, not only Hebrew and English:
the languages spoken are asked once and saved per computer (`--set-languages`), editable at any time.

A Claude Code plugin. It turns a screen recording with speech in any language, or a mix (such as Hebrew with English terms), into word-timed text plus screen frames, so Claude knows what was said at each moment and what was on screen. It runs locally with whisper.cpp. Nothing is uploaded.

## Install (Claude Code)
```
/plugin marketplace add talafek96/agent-toolkit
/plugin install vidscribe@agent-toolkit
```
Then say: "Use vidscribe on my_recording.mov and tell me what I did." On first use Claude asks before it installs ffmpeg and whisper.cpp (Homebrew) and downloads the two models (about 4.7 GB).

## How it works
- Languages: set once per computer with `python3 scripts/vidscribe.py --set-languages he,en` (Whisper codes; the first
  wins a near tie), shown with `--show-config`, changed by running it again. The skill asks you on first use. Saved in
  `config.json` next to the models (`$VIDSCRIBE_CONFIG` to move it). `--langs` overrides it for one run.
- Speech is cut at pauses. Each piece runs through one model per language, forced to that language. Hebrew uses an
  ivrit-ai fine-tune (`--set-model he=turbo`, the default, 1.6 GB, or `he=large`, 3.1 GB); every other language uses
  Whisper large-v3 (3.1 GB, one file for all). `auto` = one large-v3 pass that detects each piece's language (fallback
  only: it misdetects short pieces).
- The best-scoring text is marked (the first language on a near tie). All texts are kept, with a time for every word.
- `--cpu`: run on CPU only (no GPU/Metal), e.g. when the GPU is busy. Slower.
- One frame every 5 seconds (`--step`). Repeats the models hear are kept (`--no-keep-stutters` to clean them); Whisper itself smooths most stutters away.
- Output: `<video>_vidscribe/transcript.md` (what was said, one fluent text, the marked text of each piece joined into
  timed paragraphs, `(?)` where unsure), `bundle.md` (each frame with both texts of that window), `transcript.json`
  (every word with its time and score, and what was dropped and why), `frames/`.

## Optional: voice tone (`--emotion`)
Adds a line `tone: <label> (<score>)` per speech piece to `bundle.md`, and label, score and top 3 to `transcript.json`. Local, nothing uploaded.
- Install: `pip install torch torchaudio funasr modelscope`. Model: [emotion2vec+ large](https://huggingface.co/emotion2vec/emotion2vec_plus_large) (about 300M parameters, about 1.9 GB download on first use, kept in `<models folder>/emotion`), run through [FunASR](https://github.com/modelscope/FunASR) `AutoModel` on 16 kHz audio. 9 labels: angry, disgusted, fearful, happy, neutral, other, sad, surprised, unknown. Code: [emotion2vec](https://github.com/ddlBoJack/emotion2vec) (MIT; check the model license on the model card).
- Speed and Apple Silicon: measured on Linux CPU: about 1.4 s per 4 s of speech (8 s clip, 2 pieces; the first run also downloads the model). Not yet measured on a Mac. The model card does not mention Apple Silicon; PyTorch runs on the Mac CPU.
- Honesty: tone is a hint. Models like this are weaker on subtle emotion and mostly trained on acted speech. Hebrew accuracy has not been validated; measure it on your own recordings before you trust it.

## Without the plugin
`python3 scripts/vidscribe.py my_recording.mov`. Models folder: `$VIDSCRIBE_MODELS`, else macOS `~/Library/Application Support/vidscribe/models` (Linux `~/.local/share/vidscribe/models`), or `--models-dir`. Downloaded once, kept until you delete it.

## Status
Upstream tested on Linux with a real Hebrew + English clip. Here, on an Apple M5 Max (Metal): a 61 s synthetic
clip (macOS voices, Hebrew, English, mixed and stuttered lines) ran in 20 s; Hebrew and English were near-exact, English
words inside Hebrew came out in Hebrew letters. Real voice, 17.5 min of mixed Hebrew/English: 9.5 min with
the Hebrew `large` model; of 211 pieces, 0.5's rules removed the 7 invented lines and fixed the 5 pieces where an English
translation had been marked over Hebrew speech with English terms. English-only synthetic speech (61 s, three macOS
voices): 1.9% word errors with either Hebrew model; mixed synthetic: 10.9% turbo, 9.4% large (mostly English words
written in Hebrew letters). Other languages (synthetic, 0.6): Spanish + English clip 4.3% with `es,en` or `auto`, 21% when
run as `he,en` (translated, not transcribed); English-only clip 2.6% with `en` alone, about half the time of `he,en`.

Tests: `python3 tests/test_vidscribe.py`. License: MIT.
