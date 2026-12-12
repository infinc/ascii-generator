"""CHARS の識別子 (embed_chars_id / detect_chars) と /generate の文字指定のテスト。

実行: venv/bin/python -m unittest discover tests
"""
import asyncio
import os
import pathlib
import sys
import tempfile
import unittest
from unittest import mock

import numpy as np

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import chat_functions  # noqa: E402
import functions  # noqa: E402

SAMPLE = str(ROOT / "sample.jpg")


def gradient_pixels(h=6, w=20):
    row = np.linspace(0, 255, w).astype(int)
    gray = np.tile(row, (h, 1))
    rgb = np.stack([gray, gray, gray], axis=-1)
    return gray.flatten(), rgb.reshape(-1, 3), w


class EmbedDetectTest(unittest.TestCase):
    def test_round_trip_gray_and_color(self):
        pixels, pixels_rgb, w = gradient_pixels()
        for chars in functions.CHARS_BY_NAME.values():
            for art in (functions.gray_generator(chars, pixels, w),
                        functions.rgb_generator(chars, pixels_rgb, pixels, w)):
                tagged = functions.embed_chars_id(art, chars)
                self.assertEqual(functions.detect_chars(tagged), chars)
                self.assertEqual(functions.strip_chars_id(tagged), art)

    def test_no_marker(self):
        self.assertIsNone(functions.detect_chars("abc\ndef"))

    def test_embed_twice_keeps_one_marker(self):
        art = functions.embed_chars_id("xyz", functions.ASCII_CHARS_BLOCK)
        art = functions.embed_chars_id(art, functions.ASCII_CHARS_IMPACT)
        self.assertEqual(art.count(functions.CHARS_ID_MARKER), 1)
        self.assertEqual(functions.detect_chars(art), functions.ASCII_CHARS_IMPACT)


class AsciiToImageTest(unittest.TestCase):
    def _decode(self, text, chars=None):
        with tempfile.TemporaryDirectory() as d:
            cwd = os.getcwd()
            os.chdir(d)
            try:
                with open("art.txt", "w", encoding="utf-8") as f:
                    f.write(text)
                with mock.patch("builtins.print"):
                    functions.ascii_to_image("art.txt", chars)
                import cv2
                return cv2.imread("Generated-photos.png")
            finally:
                os.chdir(cwd)

    def test_marker_selects_chars_and_keeps_width(self):
        pixels, _, w = gradient_pixels()
        chars = functions.ASCII_CHARS_IMPACT
        art = functions.gray_generator(chars, pixels, w)
        tagged = self._decode(functions.embed_chars_id(art, chars))
        explicit = self._decode(art, chars)
        self.assertEqual(tagged.shape, explicit.shape)
        self.assertEqual(tagged.shape[1], w)
        self.assertTrue(np.array_equal(tagged, explicit))

    def test_marker_wins_over_argument(self):
        pixels, _, w = gradient_pixels()
        chars = functions.ASCII_CHARS_BLOCK
        art = functions.embed_chars_id(functions.gray_generator(chars, pixels, w), chars)
        self.assertTrue(np.array_equal(self._decode(art, functions.ASCII_CHARS_NORMAL),
                                       self._decode(art, chars)))


class InstantGenerateTest(unittest.TestCase):
    def _run(self, msg):
        sent = []

        async def fake_uploaded(content, *args):
            sent.append(content)

        with mock.patch.object(chat_functions, "uploaded", fake_uploaded), \
                mock.patch("builtins.print"):
            asyncio.run(chat_functions.instant_generate(msg, "me", "id", "room", None))
        return sent

    def test_chars_selection(self):
        cases = {
            f"/generate {SAMPLE} gray 40 block": functions.ASCII_CHARS_BLOCK,
            f"/generate {SAMPLE} gray 40 0.5 impact": functions.ASCII_CHARS_IMPACT,
            f"/generate {SAMPLE} color 40 IMPACT": functions.ASCII_CHARS_IMPACT,
            f"/generate {SAMPLE} gray 40": functions.ASCII_CHARS_NORMAL,
            f"/generate {SAMPLE} color 40 0.5": functions.ASCII_CHARS_NORMAL,
        }
        for msg, chars in cases.items():
            with self.subTest(msg=msg):
                sent = self._run(msg)
                self.assertEqual(len(sent), 1)
                self.assertEqual(functions.detect_chars(sent[0]), chars)

    def test_bad_args_send_nothing(self):
        self.assertEqual(self._run(f"/generate {SAMPLE} gray"), [])


if __name__ == "__main__":
    unittest.main()
