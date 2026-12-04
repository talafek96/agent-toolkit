---
name: vidscribe
description: "Understand a screen recording with speech: what was said at each moment (one fluent word-timed transcript, in any language or a mix of languages, such as Hebrew with English terms) and what was on screen (frames). Use this skill whenever the user gives or mentions a video file (.mov, .mp4, .webm, .mkv) of a screen, demo, walkthrough, bug repro, tutorial or meeting and wants to know what they or someone said or did in it, notes, timestamps, issues mentioned, captions, or docs written from it, even if they only say 'watch my recording' or write in another language (הקלטה, סרטון, grabación, Aufnahme). Also use it when the user wants to change which languages their recordings are transcribed in. Claude cannot watch video directly; this skill turns it into frames plus timed text locally. Not for audio-only files, editing or compressing video, or recording the screen."
---

# vidscribe

## When to use
The user records the screen while talking and wants you to understand the speech and the screen together. Speech may be in one language or switch between several, with stutters.

## Languages (set once per computer, editable)
vidscribe runs one model per language the user speaks and marks the best text of each speech piece, so it must know those languages. They are saved in a config file next to the models, shared by every project on the computer.
- Check: `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/vidscribe.py" --show-config`. It prints the saved languages, the model each uses, and any missing model with its download command.
- **Not set yet** (or the run says "no languages set"): ask the user which languages are spoken in their recordings, including languages they mix in (product terms in English count as English only if whole sentences are spoken in it). Suggest what the conversation shows, e.g. "Hebrew and English?". Then save: `--set-languages he,en` (Whisper codes; order = preference on a near tie, so put the main language first).
- **Change**: when the user says "add Spanish", "I only speak English now" or similar, save the full new list with `--set-languages`, and confirm what is saved.
- **Which setting**: list exactly the languages spoken. Each one adds a full pass over the audio, so two languages take about twice as long as one. A language outside the list is translated, not transcribed: a Spanish clip run as Hebrew + English had 21% wrong words, 4% with Spanish listed. `auto` lets Whisper detect each piece's language in one pass; use it only when the languages are unknown or too many to list: on a real 17.5 min Hebrew/English recording it took 22 of 211 short pieces for other languages (Korean, Polish, Arabic...) and wrote nonsense there.
- **Models**: Hebrew uses ivrit-ai's fine-tuned model (`turbo` by default; `--set-model he=large` for the full one, 3.1 GB, which spelled English terms better and some Hebrew words worse on a real recording). Every other language uses Whisper large-v3 (3.1 GB, one file for all of them). For one run only: `--langs <codes>` and `--model he=large`.

## Steps
1. Run: `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/vidscribe.py" <video> --prompt "<names>"`.
   - `--prompt`: only the few names Whisper would misspell (the product, people, odd terms), at most about ten words. Whisper reads it as the speech just before each piece, so during a pause it can recite it as if said; a long list of UI labels was recited ten times in one 8.5 min recording. vidscribe drops text that is mostly the prompt or loops, but a short prompt gives it less to recite.
   - Add `--step 3` for more frames. Repeats the models hear are kept by default; add `--no-keep-stutters` only if the user wants clean text.
   - If it says ffmpeg or whisper-cli is missing: ask the user, then run `brew install ffmpeg whisper-cpp`.
   - If it says a model is missing: tell the user its size (1.6 GB for Hebrew turbo, 3.1 GB for the others), ask, then run the download command the error prints. Models are kept once per computer, never per project.
   - Feelings, tone, mood or emotion asked about: add `--emotion`. If it says the emotion layer is missing, ask the user, then run `pip install torch torchaudio funasr modelscope` (the model, about 1.9 GB, downloads on first run into `<models folder>/emotion`).
2. Read `<video name>_vidscribe/transcript.md` first. It is what was said, as one text: for each speech piece the best-scoring model's text, joined into paragraphs with a start time each. Mixed speech is mostly right here already: a model for a language keeps English terms inside that language's sentences ("ננסה למשוך את ה-caption bar"). `(?)` marks a piece the model was unsure of.
3. Read `<video name>_vidscribe/bundle.md` and, for each time window, the frame file it names (paths are relative to the bundle folder). It has every model's text per window, used to fix words, and the screen, used to fix names.
   Each model is forced to its language, so on speech in another language it *translates* it. That is why the texts can't be merged word by word, and why a fluent text in the wrong language is not what was said; use another text only to recover a single word or name the marked text got wrong.
   A line `dropped [XX]: ...` means that model invented text there (recited the --prompt, looped, wrote a stock video sign-off such as "see you in the next one", or was the only one to hear words and was unsure). Treat the moment as a pause unless another text has real words; the invented words are kept in `transcript.json` under `dropped`.
4. Fix the words: names and UI labels against what the frame shows (the screen is the best source for these: "פיל דחור סלייד מוד" was "Fills the slide mode", the label on screen), English words written in another script as the English word (ווטרמרק = watermark), and a `(?)` piece against the other texts and the screen. Mark every guess that stays with `(?)`; never fill a gap silently.
5. When the user wants a transcript, give one fluent text in the languages as spoken (sentences keep their English words in English), a time per paragraph, the fixes above applied. Never parallel texts: the others are mostly translations and multiply the reading.
6. Keep stutters and repeats when the user asked for them. Whisper smooths most repeated words away (one real 8.5 min recording kept a single "what what"), so the text under-reports stutters; fillers such as "אה..." or "um" usually survive. Say so when the user asks about stutters, and point at long gaps between word times as likely spots. A repeat may survive in only one of the texts: check them all. Exact times per word are in `transcript.json` (tokens with t0, t1, p).
7. Answer the user's task, quoting times as mm:ss.

## Tone (only with --emotion)
Each window with speech gets a line `tone: <label> (<score>)` from a speech-emotion model (emotion2vec+ large; labels angry, disgusted, fearful, happy, neutral, sad, surprised, other, unknown). `transcript.json` has the top 3 per piece.
- Treat tone as a hint with a score, never a fact. Low scores (under about 0.5) mean unsure.
- Combine it with the words: judge the sentiment of the text yourself, then say where tone and words disagree (for example calm voice, angry words) and mark it as worth a look.
- Tone models are weaker on subtle emotion and were trained mostly on acted speech. Accuracy outside English is not validated. Say so when the answer depends on it.
- A tone is for a whole speech piece (2 to 30 s), so one window can show a piece that began earlier.
