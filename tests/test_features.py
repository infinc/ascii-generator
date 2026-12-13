"""反転・輪郭線・HTML・クリップボード・オプション入力・/who のテスト。

実行: venv/bin/python -m unittest discover tests
"""
import asyncio
import os
import pathlib
import sys
import tempfile
import unittest
from unittest import mock

import cv2
import numpy as np

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import chat_functions  # noqa: E402
import functions  # noqa: E402

SAMPLE = str(ROOT / "sample.jpg")


def gradient(h=6, w=20):
    row = np.linspace(0, 255, w).astype(np.uint8)
    gray = np.tile(row, (h, 1))
    return gray, np.dstack([gray, gray, gray])


def decode(text):
    """ascii_to_image で画像に戻し、グレースケールで返す。"""
    with tempfile.TemporaryDirectory() as d:
        cwd = os.getcwd()
        os.chdir(d)
        try:
            with open("art.txt", "w", encoding="utf-8") as f:
                f.write(text)
            with mock.patch("builtins.print"):
                functions.ascii_to_image("art.txt")
            return cv2.imread("Generated-photos.png", cv2.IMREAD_GRAYSCALE)
        finally:
            os.chdir(cwd)


class RenderArtTest(unittest.TestCase):
    def test_matches_existing_generators(self):
        gray, rgb = gradient()
        h, w = gray.shape
        for chars in functions.CHARS_BY_NAME.values():
            self.assertEqual(functions.render_art(chars, gray),
                             functions.gray_generator(chars, gray.flatten().astype(int), w))
            self.assertEqual(functions.render_art(chars, gray, rgb),
                             functions.rgb_generator(chars, rgb.reshape(-1, 3).astype(int),
                                                     gray.flatten().astype(int), w))

    def test_reversal_swaps_ends(self):
        black = np.zeros((1, 3), dtype=np.uint8)
        chars = functions.ASCII_CHARS_NORMAL
        self.assertEqual(functions.render_art(chars, black), "   ")
        self.assertEqual(functions.render_art(chars, black, reversal=True), "@@@")

    def test_reversal_keeps_color(self):
        gray = np.zeros((1, 2), dtype=np.uint8)
        rgb = np.array([[[255, 0, 0], [255, 0, 0]]], dtype=np.uint8)
        out = functions.render_art(functions.ASCII_CHARS_NORMAL, gray, rgb, reversal=True)
        self.assertEqual(out, "\033[38;5;196m@\033[38;5;196m@\033[0m\n")

    def test_edge_draws_lines(self):
        # 左半分が黒・右半分が白の画像は、境目に縦の輪郭ができる
        gray = np.zeros((10, 20), dtype=np.uint8)
        gray[:, 10:] = 255
        art = functions.render_art(functions.ASCII_CHARS_NORMAL, gray, edge=True)
        self.assertIn("|", art)
        self.assertNotIn("/", art)
        # 横の境目なら -
        art = functions.render_art(functions.ASCII_CHARS_NORMAL, gray.T.copy(), edge=True)
        self.assertIn("-", art)
        # 線を引いても形 (行数・各行の長さ) は変わらない
        lines = art.split("\n")
        self.assertEqual(len(lines), 20)
        self.assertTrue(all(len(line) == 10 for line in lines))

    def test_edge_on_flat_image_changes_nothing(self):
        flat = np.full((5, 5), 128, dtype=np.uint8)
        chars = functions.ASCII_CHARS_IMPACT
        self.assertEqual(functions.render_art(chars, flat, edge=True), functions.render_art(chars, flat))


class ReversalIdTest(unittest.TestCase):
    def test_old_two_char_id_still_reads(self):
        old = functions.CHARS_ID_MARKER + "‌" + "abc"
        self.assertEqual(functions.detect_chars(old), functions.ASCII_CHARS_BLOCK)
        self.assertFalse(functions.detect_reversal(old))
        self.assertEqual(functions.strip_chars_id(old), "abc")

    def test_reversed_art_decodes_like_normal_art(self):
        img = cv2.imread(SAMPLE)
        for color in (False, True):
            with self.subTest(color=color):
                normal = decode(functions.generate_art(img, 60, 40, functions.ASCII_CHARS_IMPACT, color))
                reversed_ = decode(functions.generate_art(img, 60, 40, functions.ASCII_CHARS_IMPACT, color,
                                                          reversal=True))
                # 白黒なら完全一致、カラーは空白の扱いが違うので平均の差が小さいこと
                diff = np.abs(normal.astype(int) - reversed_.astype(int)).mean()
                self.assertLess(diff, 3 if not color else 40)

    def test_without_flag_reversed_art_looks_inverted(self):
        img = cv2.imread(SAMPLE)
        normal = decode(functions.generate_art(img, 60, 40, functions.ASCII_CHARS_IMPACT, False))
        tagged = functions.generate_art(img, 60, 40, functions.ASCII_CHARS_IMPACT, False, reversal=True)
        flagless = decode(functions.embed_chars_id(tagged, functions.ASCII_CHARS_IMPACT, False))
        self.assertGreater(np.abs(normal.astype(int) - flagless.astype(int)).mean(), 50)


class BorderTest(unittest.TestCase):
    def test_gray_frame(self):
        self.assertEqual(functions.add_border("ab\ncd"), "/--\\\n|ab|\n|cd|\n\\--/")

    def test_pads_short_lines(self):
        self.assertEqual(functions.add_border("abc\nd"), "/---\\\n|abc|\n|d  |\n\\---/")

    def test_color_frame_ignores_escapes(self):
        art = "\033[38;5;196m#\033[38;5;46m#\033[0m\n"
        self.assertEqual(functions.add_border(art), "/--\\\n|" + art[:-1] + "|\n\\--/\n")

    def test_strip_border_is_inverse(self):
        for art in ("ab\ncd", "\033[38;5;196m#\033[0m\n\033[38;5;46m@\033[0m"):
            lines = functions.add_border(art).split("\n")
            if lines[-1] == "":
                lines.pop()
            expected = [line for line in art.split("\n") if line]
            self.assertEqual(functions.strip_border(lines), expected)

    def test_decode_ignores_border(self):
        img = cv2.imread(SAMPLE)
        for color in (False, True):
            with self.subTest(color=color):
                plain = decode(functions.generate_art(img, 40, 30, functions.ASCII_CHARS_BLOCK, color))
                framed_art = functions.generate_art(img, 40, 30, functions.ASCII_CHARS_BLOCK, color, border=True)
                self.assertTrue(functions.detect_border(framed_art))
                self.assertTrue(np.array_equal(plain, decode(framed_art)))

    def test_border_with_reversal_flags(self):
        art = functions.embed_chars_id("x", functions.ASCII_CHARS_IMPACT, reversal=True, border=True)
        self.assertTrue(functions.detect_reversal(art))
        self.assertTrue(functions.detect_border(art))
        art = functions.embed_chars_id("x", functions.ASCII_CHARS_IMPACT, border=True)
        self.assertFalse(functions.detect_reversal(art))
        self.assertTrue(functions.detect_border(art))
        self.assertEqual(functions.strip_chars_id(art), "x")

    def test_html_keeps_frame(self):
        out = functions.ascii_to_html(functions.generate_art(
            cv2.imread(SAMPLE), 10, 5, functions.ASCII_CHARS_NORMAL, True, border=True))
        self.assertIn("<pre>/----------\\", out)

    def test_option_is_offered(self):
        self.assertIn("border", functions.OPTION_HELP)


class HtmlTest(unittest.TestCase):
    def test_escape_and_color(self):
        art = functions.embed_chars_id("<&>\n\033[38;5;196m#\033[38;5;196m#\033[0m\n",
                                       functions.ASCII_CHARS_IMPACT)
        out = functions.ascii_to_html(art)
        self.assertIn("&lt;&amp;&gt;", out)
        # 同じ色が続く部分は1つの span にまとめる
        self.assertIn('<span style="color:#ff0000">##</span>', out)
        self.assertNotIn("\x1b", out)
        self.assertNotIn(functions.CHARS_ID_MARKER, out)


class OptionsTest(unittest.TestCase):
    def test_parse(self):
        opts, unknown = functions.parse_options("SAVE edge  foo html foo", ("save", "edge", "html"))
        self.assertEqual(opts, {"save", "edge", "html"})
        self.assertEqual(unknown, ["foo"])
        self.assertEqual(functions.parse_options("", ("save",)), (set(), []))

    def test_gif_options_reject_save(self):
        opts, unknown = functions.parse_options("save edge", ("edge", "reversal"))
        self.assertEqual(opts, {"edge"})
        self.assertEqual(unknown, ["save"])

    def test_output_art_writes_files(self):
        with tempfile.TemporaryDirectory() as d:
            cwd = os.getcwd()
            os.chdir(d)
            try:
                with mock.patch("builtins.print"), \
                        mock.patch.object(functions, "copy_to_clipboard", return_value=True) as clip:
                    functions.output_art("art", {"save", "html", "clipboard"})
                with open("generated-art.txt", encoding="utf-8") as f:
                    self.assertEqual(f.read(), "art")
                self.assertTrue(os.path.exists("generated-art.html"))
                clip.assert_called_once_with("art")
            finally:
                os.chdir(cwd)

    def test_clipboard_sends_utf8(self):
        with mock.patch.object(functions.shutil, "which", return_value="/usr/bin/x"), \
                mock.patch.object(functions.subprocess, "run",
                                  return_value=mock.Mock(returncode=0)) as run:
            self.assertTrue(functions.copy_to_clipboard("░▒"))
        self.assertEqual(run.call_args.kwargs["input"], "░▒".encode("utf-8"))

    def test_clipboard_without_tool(self):
        with mock.patch.object(functions.shutil, "which", return_value=None):
            self.assertFalse(functions.copy_to_clipboard("x"))


class CliTest(unittest.TestCase):
    """main.py は読み込むとメニューが始まるので、別プロセスで実行して確かめる。"""

    def test_flags_write_outputs(self):
        import subprocess
        with tempfile.TemporaryDirectory() as d:
            proc = subprocess.run(
                [sys.executable, str(ROOT / "main.py"), "--color", "--width", "40",
                 "--reversal", "--edge", "--html", "--save", "--border", SAMPLE],
                cwd=d, capture_output=True, text=True, encoding="utf-8", timeout=60)
            self.assertEqual(proc.returncode, 0, proc.stderr)
            with open(os.path.join(d, "generated-art.txt"), encoding="utf-8") as f:
                art = f.read()
            self.assertEqual(functions.detect_chars(art), functions.ASCII_CHARS_NORMAL)
            self.assertTrue(functions.detect_reversal(art))
            self.assertTrue(functions.detect_border(art))
            self.assertEqual(functions.strip_chars_id(art).split("\n")[0], "/" + "-" * 40 + "\\")
            self.assertIn("\033[38;5;", art)
            self.assertTrue(os.path.exists(os.path.join(d, "generated-art.html")))


class FakeTransport:
    supports_user_lookup = True

    def __init__(self):
        self.sent = []

    async def send(self, payload):
        self.sent.append(payload)


class WhoTest(unittest.TestCase):
    def test_collects_replies(self):
        transport = FakeTransport()
        shown = []

        async def run():
            task = asyncio.create_task(chat_functions.collect_who(transport, "room", "[me]a", wait=0.05))
            await asyncio.sleep(0.01)
            chat_functions._who_replies.add("[x]b")
            await task

        with mock.patch.object(chat_functions, "show_incoming", lambda t, *a: shown.append(t)), \
                mock.patch("builtins.print"):
            asyncio.run(run())
        self.assertEqual(transport.sent[0]["message"], "/opwho")
        self.assertIn("[System]現在の参加者 (2人):", shown)
        self.assertTrue(any("[x]b" in s for s in shown))
        self.assertIsNone(chat_functions._who_replies)


if __name__ == "__main__":
    unittest.main()
