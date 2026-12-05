"""functions.frame_to_ascii / fit_to_terminal のテスト。実機のカメラは使わない。

実行: venv/bin/python -m unittest discover tests
"""
import pathlib
import sys
import unittest
from unittest import mock

import numpy as np

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import functions  # noqa: E402


def gradient_frame(h=24, w=32):
    row = np.linspace(0, 255, w, dtype=np.uint8)
    gray = np.tile(row, (h, 1))
    return np.dstack([gray, gray, gray])  # BGR


class FrameToAsciiTest(unittest.TestCase):
    def test_black_and_white(self):
        black = np.zeros((10, 10, 3), dtype=np.uint8)
        white = np.full((10, 10, 3), 255, dtype=np.uint8)
        chars = functions.ASCII_CHARS_NORMAL
        self.assertEqual(functions.frame_to_ascii(black, 4, 2, chars, False), "    \n    ")
        self.assertEqual(functions.frame_to_ascii(white, 4, 2, chars, False), "@@@@\n@@@@")

    def test_gray_matches_gray_generator(self):
        import cv2
        frame = gradient_frame()
        width, height = 16, 6
        chars = functions.ASCII_CHARS_IMPACT
        gray = cv2.resize(cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY), (width, height))
        expected = functions.gray_generator(chars, gray.flatten().astype(int), width)
        self.assertEqual(functions.frame_to_ascii(frame, width, height, chars, False), expected)

    def test_color_output(self):
        width, height = 12, 5
        result = functions.frame_to_ascii(gradient_frame(), width, height, functions.ASCII_CHARS_BLOCK, True)
        self.assertIn("\033[38;5;", result)
        lines = result.split("\n")
        self.assertEqual(lines[-1], "")  # rgb_generator は各行末に改行を付ける
        self.assertEqual(len(lines) - 1, height)


class FitToTerminalTest(unittest.TestCase):
    def test_shrinks_to_terminal(self):
        with mock.patch("functions.os.get_terminal_size", return_value=mock.Mock(columns=80, lines=25)):
            w, h = functions.fit_to_terminal(640, 264)
        self.assertLessEqual(w, 80)
        self.assertLessEqual(h, 24)

    def test_keeps_small_size(self):
        with mock.patch("functions.os.get_terminal_size", return_value=mock.Mock(columns=80, lines=25)):
            self.assertEqual(functions.fit_to_terminal(40, 10), (40, 10))

    def test_no_terminal(self):
        with mock.patch("functions.os.get_terminal_size", side_effect=OSError):
            self.assertEqual(functions.fit_to_terminal(640, 264), (640, 264))


if __name__ == "__main__":
    unittest.main()
