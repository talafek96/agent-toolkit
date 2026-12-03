---
name: vidscribe
description: "Understand a screen recording with speech: what was said at each moment (word-timed text, Hebrew, English or mixed) and what was on screen (frames). Use this skill whenever the user gives or mentions a video file (.mov, .mp4, .webm, .mkv) of a screen, demo, walkthrough, bug repro, tutorial or meeting and wants to know what they or someone said or did in it, notes, timestamps, issues mentioned, captions, or docs written from it, even if they only say 'watch my recording' or write in Hebrew (הקלטה, סרטון, הקלטת מסך). Claude cannot watch video directly; this skill turns it into frames plus timed text locally. Not for audio-only files, editing or compressing video, or recording the screen."
---

# vidscribe

## When to use
The user records the screen while talking and wants you to understand the speech and the screen together. Speech may be Hebrew, English, mixed, with stutters.

## Steps
1. Run: `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/vidscribe.py" <video> --prompt "<names>"`.
   - `--prompt`: only the few names Whisper would misspell (the product, people, odd terms), at most about ten words. Whisper reads it as the speech just before each piece, so during a pause it can recite it as if said; a long list of UI labels was recited ten times in one 8.5 min recording. vidscribe drops text that is mostly the prompt or loops, but a short prompt gives it less to recite.
   - Add `--step 3` for more frames. Repeats the models hear are kept by default; add `--no-keep-stutters` only if the user wants clean text.
   - If it says ffmpeg or whisper-cli is missing: ask the user, then run `brew install ffmpeg whisper-cpp`.
   - If it says a model is missing: ask the user (about 4.7 GB), then download into `${VIDSCRIBE_MODELS:-$HOME/Library/Application Support/vidscribe/models}` (Linux: `~/.local/share/vidscribe/models`; the error message prints the exact path):
     `curl -L -o ivrit-turbo.bin https://huggingface.co/ivrit-ai/whisper-large-v3-turbo-ggml/resolve/main/ggml-model.bin` and
     `curl -L -o large-v3.bin https://huggingface.co/ggerganov/whisper.cpp/resolve/main/ggml-large-v3.bin`.
   - Feelings, tone, mood or emotion asked about: add `--emotion`. If it says the emotion layer is missing, ask the user, then run `pip install torch torchaudio funasr modelscope` (the model, about 1.9 GB, downloads on first run into `<models folder>/emotion`).
2. Read `<video name>_vidscribe/bundle.md`.
3. For each time window, Read the frame file it names. The paths are relative to the bundle folder.
4. Each window has two texts of the same speech. [HE] came from the Hebrew model. [EN] came from the English model. The marked one scored better. The other one may still be right for some words.
   Each model is forced to its language, so on speech in the other language it *translates*: [EN] turns Hebrew speech into English, [HE] turns English speech into Hebrew. A fluent text in the wrong language is a translation, not what was said.
   A line `dropped [EN]: repeated the --prompt, not speech` (or `looped`) means that model invented text during a pause; its words are kept in `transcript.json` under `dropped`, but treat the moment as a pause unless the other text has real words.
5. Build the true words: take Hebrew words from the Hebrew text, English and product words from the English text, and check names against the screen. [HE] often writes English words in Hebrew letters (ווטרמרק = watermark, אנדו = undo); write them as the English word.
6. Mark every guess with `(?)`. Never fill a gap silently.
7. Keep stutters and repeats when the user asked for them. Whisper smooths most repeated words away (one real 8.5 min recording kept a single "what what"), so the text under-reports stutters; fillers such as "אה..." usually survive. Say so when the user asks about stutters, and point at long gaps between word times as likely spots. A repeat may survive in only one of the two texts (the Hebrew model drops English repeats such as "the the the"): check both. Exact times per word are in `transcript.json` (tokens with t0, t1, p).
8. Answer the user's task, quoting times as mm:ss.

## Tone (only with --emotion)
Each window with speech gets a line `tone: <label> (<score>)` from a speech-emotion model (emotion2vec+ large; labels angry, disgusted, fearful, happy, neutral, sad, surprised, other, unknown). `transcript.json` has the top 3 per piece.
- Treat tone as a hint with a score, never a fact. Low scores (under about 0.5) mean unsure.
- Combine it with the words: judge the sentiment of the text yourself, then say where tone and words disagree (for example calm voice, angry words) and mark it as worth a look.
- Tone models are weaker on subtle emotion and were trained mostly on acted speech. Hebrew accuracy is not validated. Say so when the answer depends on it.
- A tone is for a whole speech piece (2 to 30 s), so one window can show a piece that began earlier.
