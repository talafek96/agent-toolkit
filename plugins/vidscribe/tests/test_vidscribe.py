#!/usr/bin/env python3
"""Unit tests with fake whisper JSON. No network, no model. Run: python3 test_vidscribe.py"""
import math
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import vidscribe as v


def fake(text, p, dur=3.0):
    toks = [{"text": w, "p": p, "offsets": {"from": i * 300, "to": i * 300 + 250}} for i, w in enumerate(text.split())]
    toks.append({"text": "[_TT_150]", "p": 0.9, "offsets": {"from": 0, "to": 0}})
    return {"transcription": [{"offsets": {"from": 0, "to": int(dur * 1000)}, "text": " " + text, "tokens": toks}]}


class T(unittest.TestCase):
    def test_he_wins(self):
        en, he = v.parse_whisper(fake("shalom hello", 0.3)), v.parse_whisper(fake("שלום עולם", 0.9))
        self.assertEqual(v.pick(en, he)[0], "he")

    def test_en_wins(self):
        en, he = v.parse_whisper(fake("hello world", 0.9)), v.parse_whisper(fake("hello wurld", 0.5))
        self.assertEqual(v.pick(en, he)[0], "en")

    def test_loop_goes_en(self):
        en, he = v.parse_whisper(fake("a b c", 0.2)), v.parse_whisper(fake("כן " * 10, 0.99))
        self.assertEqual(v.pick(en, he)[0], "en")

    def test_real_case_he_slightly_better(self):
        # real run: he -0.05 vs en -0.11 must give HE
        self.assertEqual(v.pick({"segments": [{"start": 0, "end": 3, "avg_logprob": -0.11}], "text": "x"},
                                {"segments": [{"start": 0, "end": 3, "avg_logprob": -0.05}], "text": "שלום"})[0], "he")

    def test_hebrew_translation_of_english_speech_loses(self):
        # real run (M5 Max, English speech): the ivrit model translated it into Hebrew and scored -0.32 vs -0.11;
        # Hebrew letters only in HE must not make it win
        en = {"segments": [{"start": 0, "end": 5, "avg_logprob": -0.11}], "text": "Now I am opening the export tab"}
        he = {"segments": [{"start": 0, "end": 5, "avg_logprob": -0.32}], "text": "עכשיו אני מתחיל את האקספורט"}
        self.assertEqual(v.pick(en, he)[0], "en")

    def test_cli_margin_is_pick_margin(self):
        # upstream bug: --margin defaulted to 0.3 while pick() documented 0.02, so HE won almost every piece
        self.assertEqual(v.build_parser().parse_args(["x.mov"]).margin, v.SAME_MARGIN)

    def test_real_silencedetect(self):
        lines = "silence_start: 3.2765\nsilence_end: 4.832125 | silence_duration: 1.555625"
        sil = [(float(lines.split("silence_start: ")[1].split()[0]), 4.832125)]
        p = v.make_pieces(sil, 8.1)
        self.assertEqual(len(p), 2)
        self.assertAlmostEqual(p[0][1], 4.054, places=2)

    def test_window_only_own_words(self):
        toks = [{"text": " שלום", "t0": 0.0, "t1": 1.0, "p": 1}, {"text": " עולם", "t0": 4.0, "t1": 5.0, "p": 1}]
        pc = {"start": 0, "end": 5, "chosen": "he", "text": {"he": "שלום עולם", "en": ""}, "tokens": {"he": toks, "en": []}}
        self.assertEqual(v.window_text(pc, "he", 0, 2), "שלום")
        self.assertEqual(v.window_text(pc, "he", 4, 6), "עולם")

    def test_word_never_split(self):
        # real case: "ביום" came as tokens " בי" (1.9 s) + "ום" (2.1 s); the 2 s window edge must not split it
        toks = [{"text": " פגישה", "t0": 1.0, "t1": 1.8, "p": 1}, {"text": " בי", "t0": 1.9, "t1": 2.0, "p": 1},
                {"text": "ום", "t0": 2.0, "t1": 2.3, "p": 1}, {"text": " שלישי", "t0": 2.4, "t1": 3.0, "p": 1}, {"text": ".", "t0": 3.0, "t1": 3.1, "p": 1}]
        pc = {"start": 0, "end": 4, "chosen": "he", "text": {"he": "פגישה ביום שלישי.", "en": ""}, "tokens": {"he": toks, "en": []}}
        self.assertEqual(v.window_text(pc, "he", 0, 2), "פגישה ביום")
        self.assertEqual(v.window_text(pc, "he", 2, 4), "שלישי.")

    # the --prompt of a real 8.5 min recording; during pauses the English model recited its tail as speech
    PROMPT = ("PicPrep, Board, Edit, Watermark, Export, Settings, preset, share card, Free Transform, blur, Stepping out, "
              "Bursting out, Nameplate, In front of the card, Who is it for, Apply, Fills the slide, In the card, bars, "
              "edge, overlay, layer")

    def test_prompt_echo_dropped_and_filler_marked(self):
        # real piece at 0:36: HE "אה..." (-1.39), EN the prompt's tail (-0.87) was marked as speech
        en = v.parse_whisper(fake("In the card, bars, edge, overlay, layer", 0.42))
        he = v.parse_whisper(fake("אה...", 0.25))
        en, drop = v.screen(en, self.PROMPT)
        self.assertEqual(drop["why"], "repeated the --prompt")
        self.assertEqual((en["text"], en["tokens"]), ("", []))
        self.assertEqual(v.pick(en, he)[0], "he")

    def test_prompt_echo_keeps_real_speech(self):
        # real English speech from the same recording that uses prompt words; must stay
        for t in ("Blur behind the card", "Share card, I expected it to", "Photo cannot fill the box between the bars",
                  "There is no icon of the person or subject selected"):
            self.assertFalse(v.prompt_echo(t, self.PROMPT), t)
        self.assertFalse(v.prompt_echo("In the card, bars, edge", None))

    def test_english_loop_dropped(self):
        # real piece at 1:12: EN looped "What is it for" while HE heard "כן."
        en = v.parse_whisper(fake("What is it for, " * 6, 0.6))
        he = v.parse_whisper(fake("כן.", 0.2))
        en, drop = v.screen(en, None)
        self.assertEqual(drop["why"], "looped")
        self.assertEqual(v.pick(en, he)[0], "he")

    def test_dropped_shown_in_bundle(self):
        pc = [{"start": 0, "end": 4, "chosen": "he", "text": {"he": "אה...", "en": ""},
               "dropped": {"en": {"text": "In the card, bars, edge, overlay, layer", "why": "repeated the --prompt"}}}]
        self.assertIn("dropped [EN]: repeated the --prompt, not speech", v.build_bundle(pc, ["f1"], 5, 5))

    def test_raw_newline_in_whisper_json(self):
        # real run: whisper-cli wrote a raw newline inside a Hebrew "text" string; the run died in json.load
        import tempfile
        with tempfile.NamedTemporaryFile("w", suffix=".json", encoding="utf-8", delete=False) as f:
            f.write('{"transcription": [{"offsets": {"from": 0, "to": 1000}, "text": " שלום\nעולם", "tokens": []}]}')
        try:
            self.assertEqual(v.parse_whisper(v.read_whisper_json(f.name))["text"], "שלום\nעולם")
        finally:
            os.remove(f.name)

    def test_special_tokens_skipped(self):
        d = v.parse_whisper(fake("a b", 0.5))
        self.assertEqual(len(d["tokens"]), 2)
        self.assertAlmostEqual(v.avg_lp(d), math.log(0.5), places=3)

    def test_stutter(self):
        t = "אני אני אני רוצה"
        self.assertEqual(v.clean(t, True), t)
        self.assertEqual(v.clean(t, False), "אני רוצה")

    def test_hallucination(self):
        self.assertEqual(v.clean("Thanks for watching"), "")

    def test_pieces_merge(self):
        p = v.make_pieces([(1.0, 1.4), (3.0, 3.4), (10.0, 10.4)], 12.0)
        self.assertEqual(p[0][0], 0.0)
        self.assertEqual(p[-1][1], 12.0)
        self.assertTrue(all(b - a >= 2 for a, b in p))
        self.assertEqual([a for a, _ in p[1:]], [b for _, b in p[:-1]])

    def test_pieces_hard_cut(self):
        p = v.make_pieces([], 70.0)
        self.assertTrue(all(b - a <= 30.0 for a, b in p))

    def test_bundle_shape(self):
        pc = [{"start": 0, "end": 4, "chosen": "he", "text": {"he": "שלום", "en": "shalom"}}]
        md = v.build_bundle(pc, ["frames/f_0001.jpg", "frames/f_0002.jpg"], 5, 8)
        self.assertIn("## [00:00-00:05] frame: frames/f_0001.jpg", md)
        self.assertIn("[HE] שלום", md)
        self.assertIn("other [EN]: shalom", md)
        self.assertIn("(no speech)", md)

    def test_tone_from_result(self):
        res = [{"labels": ["生气/angry", "开心/happy", "中立/neutral"], "scores": [0.1, 0.2, 0.7]}]
        t = v.tone_from_result(res)
        self.assertEqual(t["label"], "neutral")
        self.assertEqual([x["label"] for x in t["top3"]], ["neutral", "happy", "angry"])

    def test_tone_in_bundle_per_window(self):
        tone = {"label": "happy", "score": 0.81, "top3": []}
        pc = [{"start": 0, "end": 4, "chosen": "en", "text": {"he": "", "en": "hello"}, "tone": tone},
              {"start": 6, "end": 9, "chosen": "en", "text": {"he": "", "en": "bye"}}]
        md = v.build_bundle(pc, ["f1", "f2"], 5, 10)
        first, second = md.split("## [00:05")
        self.assertIn("tone: happy (0.81)", first)
        self.assertNotIn("tone:", second)

    def test_no_tone_without_flag(self):
        pc = [{"start": 0, "end": 4, "chosen": "en", "text": {"he": "", "en": "hello"}}]
        self.assertNotIn("tone:", v.build_bundle(pc, ["f1"], 5, 5))


if __name__ == "__main__":
    unittest.main()
