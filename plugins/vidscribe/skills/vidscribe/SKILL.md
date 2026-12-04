---
name: vidscribe
description: "Understand a screen recording with speech: what was said at each moment (one fluent word-timed transcript, Hebrew, English or mixed) and what was on screen (frames). Use this skill whenever the user gives or mentions a video file (.mov, .mp4, .webm, .mkv) of a screen, demo, walkthrough, bug repro, tutorial or meeting and wants to know what they or someone said or did in it, notes, timestamps, issues mentioned, captions, or docs written from it, even if they only say 'watch my recording' or write in Hebrew (הקלטה, סרטון, הקלטת מסך). Claude cannot watch video directly; this skill turns it into frames plus timed text locally. Not for audio-only files, editing or compressing video, or recording the screen."
---

# vidscribe

## When to use
The user records the screen while talking and wants you to understand the speech and the screen together. Speech may be Hebrew, English, mixed, with stutters.

## Steps
1. Run: `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/vidscribe.py" <video> --prompt "<names>"`.
   - `--prompt`: only the few names Whisper would misspell (the product, people, odd terms), at most about ten words. Whisper reads it as the speech just before each piece, so during a pause it can recite it as if said; a long list of UI labels was recited ten times in one 8.5 min recording. vidscribe drops text that is mostly the prompt or loops, but a short prompt gives it less to recite.
   - Hebrew model: `--he-model turbo` (default) or `--he-model large` (ivrit-ai full large-v3, 3.1 GB). On a real 17.5 min mixed recording they were about even: large spelled English terms better ("Object Selection Tool"), turbo some Hebrew words. Use large when the user asks for it or turbo's text has many wrong English terms; if its file is missing, the error prints the download command (ask the user first). `$VIDSCRIBE_HE_MODEL` sets the default.
   - Add `--step 3` for more frames. Repeats the models hear are kept by default; add `--no-keep-stutters` only if the user wants clean text.
   - If it says ffmpeg or whisper-cli is missing: ask the user, then run `brew install ffmpeg whisper-cpp`.
   - If it says a model is missing: ask the user (about 4.7 GB for both default models), then run the download command the error prints, or download into `${VIDSCRIBE_MODELS:-$HOME/Library/Application Support/vidscribe/models}` (Linux: `~/.local/share/vidscribe/models`; the error message prints the exact path):
     `curl -L -o ivrit-turbo.bin https://huggingface.co/ivrit-ai/whisper-large-v3-turbo-ggml/resolve/main/ggml-model.bin` and
     `curl -L -o large-v3.bin https://huggingface.co/ggerganov/whisper.cpp/resolve/main/ggml-large-v3.bin`.
   - Feelings, tone, mood or emotion asked about: add `--emotion`. If it says the emotion layer is missing, ask the user, then run `pip install torch torchaudio funasr modelscope` (the model, about 1.9 GB, downloads on first run into `<models folder>/emotion`).
2. Read `<video name>_vidscribe/transcript.md` first. It is what was said, as one text: for each speech piece the better-scoring of the two models' texts, joined into paragraphs with a start time each. Mixed speech is mostly already right here: the Hebrew model keeps English words inside a Hebrew sentence ("ננסה למשוך את ה-caption bar"). `(?)` marks a piece the model was unsure of.
3. Read `<video name>_vidscribe/bundle.md` and, for each time window, the frame file it names (paths are relative to the bundle folder). It has both models' texts per window, used to fix words, and the screen, used to fix names.
   Each model is forced to its language, so on speech in the other language it *translates*: [EN] turns Hebrew speech into English, [HE] turns English speech into Hebrew. That is why the two texts can't be merged word by word, and why a fluent text in the wrong language is not what was said; use the other text only to recover a single word or name the marked text got wrong.
   A line `dropped [EN]: ...` means that model invented text there (recited the --prompt, looped, wrote a stock video sign-off such as "see you in the next one", or was the only one to hear words and was unsure). Treat the moment as a pause unless the other text has real words; the invented words are kept in `transcript.json` under `dropped`.
4. Fix the words: names and UI labels against what the frame shows (the screen is the best source for these), English words written in Hebrew letters as the English word (ווטרמרק = watermark, אנדו = undo), and a `(?)` piece against the other text and the screen. Mark every guess that stays with `(?)`; never fill a gap silently.
5. When the user wants a transcript, give one fluent text in the languages as spoken (Hebrew sentences with their English words in English), a time per paragraph, the fixes above applied. Never two parallel texts: the second one is mostly a translation and doubles the reading.
6. Keep stutters and repeats when the user asked for them. Whisper smooths most repeated words away (one real 8.5 min recording kept a single "what what"), so the text under-reports stutters; fillers such as "אה..." usually survive. Say so when the user asks about stutters, and point at long gaps between word times as likely spots. A repeat may survive in only one of the two texts: check both. Exact times per word are in `transcript.json` (tokens with t0, t1, p).
7. Answer the user's task, quoting times as mm:ss.

## Tone (only with --emotion)
Each window with speech gets a line `tone: <label> (<score>)` from a speech-emotion model (emotion2vec+ large; labels angry, disgusted, fearful, happy, neutral, sad, surprised, other, unknown). `transcript.json` has the top 3 per piece.
- Treat tone as a hint with a score, never a fact. Low scores (under about 0.5) mean unsure.
- Combine it with the words: judge the sentiment of the text yourself, then say where tone and words disagree (for example calm voice, angry words) and mark it as worth a look.
- Tone models are weaker on subtle emotion and were trained mostly on acted speech. Hebrew accuracy is not validated. Say so when the answer depends on it.
- A tone is for a whole speech piece (2 to 30 s), so one window can show a piece that began earlier.
