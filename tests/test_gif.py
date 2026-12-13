"""メニュー3の保存 (save_ascii_gif) のテスト。小さな GIF をその場で作って変換する。

実行: venv/bin/python -m unittest discover tests
"""
import os
import pathlib
import sys
import tempfile
import unittest
from unittest import mock

import cv2
import numpy as np
from PIL import Image

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import functions  # noqa: E402


def make_gif(path, frames=6, size=(40, 30)):
    w, h = size
    images = []
    for i in range(frames):
        arr = np.zeros((h, w, 3), dtype=np.uint8)
        x = i * (w // frames)
        arr[:, x:x + w // frames] = (255, 64, 0)
        images.append(Image.fromarray(arr))
    images[0].save(path, save_all=True, append_images=images[1:], duration=100, loop=0)


class SaveAsciiGifTest(unittest.TestCase):
    def _convert(self, color, skip_frames=1, opts=()):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        d = tmp.name
        src = os.path.join(d, "src.gif")
        out = os.path.join(d, "out.gif")
        make_gif(src)
        cap = cv2.VideoCapture(src)
        if not cap.isOpened():
            self.skipTest("この環境の OpenCV は GIF を読めません")
        with mock.patch("builtins.print"), mock.patch.object(functions.sys, "stdout"):
            result = functions.save_ascii_gif(cap, 20, 8, functions.ASCII_CHARS_BLOCK, color, set(opts),
                                              100, skip_frames, path=out)
        self.assertEqual(result, out)
        img = Image.open(out)
        self.addCleanup(img.close)
        return img

    def test_gray_animation(self):
        img = self._convert(False)
        self.assertEqual(img.format, "GIF")
        self.assertEqual(img.n_frames, 6)
        self.assertEqual(img.info.get("loop"), 0)
        # 文字を描いているので、元の 20x8 よりずっと大きい
        self.assertGreater(img.width, 20 * 4)

    def test_color_skip_and_options(self):
        img = self._convert(True, skip_frames=2, opts=("edge", "reversal"))
        self.assertEqual(img.n_frames, 3)
        colors = {c for _, c in img.convert("RGB").getcolors(1 << 16)}
        # 白以外の色 (オレンジ系) で文字が描かれている
        self.assertTrue(any(r > 150 and b < 100 for r, g, b in colors))

    def test_border_adds_two_cells_each_way(self):
        plain = self._convert(False)
        framed = self._convert(False, opts=("border",))
        self.assertEqual(framed.n_frames, plain.n_frames)
        self.assertGreater(framed.width, plain.width)
        self.assertGreater(framed.height, plain.height)

    def test_art_to_image_keeps_grid(self):
        font = functions._load_mono_font(12)
        art = functions.embed_chars_id("ab\ncd", functions.ASCII_CHARS_NORMAL)
        img = functions.art_to_image(art, font, 7.0, 15)
        self.assertEqual(img.size, (14, 30))  # 識別子は升目に数えない


if __name__ == "__main__":
    unittest.main()
