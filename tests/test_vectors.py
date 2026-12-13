"""tests/vectors.json と Python 実装を照合する。

Web 版 (web/tests/vectors.test.mjs) と iOS 版 (ios/BLEChat/Tests/run.sh) も
同じ vectors.json を読むので、3 実装の出力が一致していることを保証できる。

実行: venv/bin/python -m unittest discover tests
"""
import hashlib
import json
import pathlib
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import ble_link  # noqa: E402
import functions  # noqa: E402

VECTORS = json.loads((ROOT / "tests" / "vectors.json").read_text(encoding="utf-8"))


class RoomTest(unittest.TestCase):
    def test_room_id_matches_chat_functions(self):
        # chat_functions.connect_and_run と同じ導出
        for v in VECTORS["rooms"]:
            got = hashlib.sha256(f"{v['name']}::{v['password']}".encode()).hexdigest()
            self.assertEqual(got, v["room_id_hex"], v["name"])

    def test_ble_link(self):
        for v in VECTORS["rooms"]:
            n, p = v["name"], v["password"]
            self.assertEqual(ble_link.room_id_hex(n, p), v["room_id_hex"])
            self.assertEqual(ble_link.service_uuid(n, p), v["service_uuid"])
            self.assertEqual(ble_link.advert_name(n, p), v["advert_name"])

    def test_seal_roundtrip(self):
        for v in VECTORS["seal"]:
            secret = ble_link.room_secret(v["name"], v["password"])
            sealed = ble_link.seal(v["body"].encode(), secret)
            self.assertEqual(sealed.hex(), v["sealed_hex"])
            self.assertEqual(ble_link.unseal(sealed, secret), v["body"].encode())


class ConvertTest(unittest.TestCase):
    def test_rgb_to_256(self):
        for v in VECTORS["rgb_to_256"]:
            self.assertEqual(functions.rgb_to_256(*v["rgb"]), v["code"], v["rgb"])

    def test_gray_generator(self):
        for v in VECTORS["gray_generator"]:
            got = functions.gray_generator(v["chars"], v["pixels"], v["width"])
            self.assertEqual(got, v["output"], v["chars"])

    def test_rgb_generator(self):
        for v in VECTORS["rgb_generator"]:
            rgb = [tuple(c) for c in v["rgb"]]
            got = functions.rgb_generator(v["chars"], rgb, v["gray"], v["width"])
            self.assertEqual(got, v["output"])

    def test_chars_id(self):
        for v in VECTORS["chars_id"]:
            chars = functions.CHARS_BY_NAME[v["chars_name"]]
            self.assertEqual(functions.embed_chars_id(v["art"], chars, v["reversal"], v["border"]), v["tagged"])
            self.assertEqual(functions.detect_chars(v["tagged"]), chars)
            self.assertEqual(functions.detect_reversal(v["tagged"]), v["reversal"])
            self.assertEqual(functions.detect_border(v["tagged"]), v["border"])
            self.assertEqual(functions.strip_chars_id(v["tagged"]), v["art"])


if __name__ == "__main__":
    unittest.main()
