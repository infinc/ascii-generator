"""chunking.py (Achex の分割送信) のテスト。

Web 版 (web/tests/chunk.test.mjs) も同じ tests/vectors.json の "chunks" を読むので、
Python → Web と Web → Python の両方向で組み立てられることを保証できる。

実行: venv/bin/python -m unittest discover tests
"""
import asyncio
import json
import pathlib
import random
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import chat_functions  # noqa: E402
import chat_transport  # noqa: E402
import chunking  # noqa: E402

VECTORS = json.loads((ROOT / "tests" / "vectors.json").read_text(encoding="utf-8"))["chunks"]

ROOM = "r" * 64
FULL_ID = "[abcde-12345]alice"
MB = 1024 * 1024


def split(message, **kw):
    return chunking.split_message(message, ROOM, FULL_ID, **kw)


def assemble(frames, reassembler=None, sender="bob", now=0.0):
    r = reassembler or chunking.Reassembler()
    out = None
    for f in frames:
        got = r.feed(sender, f, now=now)
        if got is not None:
            out = got
    return out


def frame_size(frame):
    return chunking.frame_bytes({"to": ROOM, "id": FULL_ID, "message": frame})


class Drops:
    def __init__(self):
        self.reasons = []

    def __call__(self, sender, reason):
        self.reasons.append((sender, reason))


class VectorTest(unittest.TestCase):
    def test_python_split_matches_vectors(self):
        for v in VECTORS:
            got = chunking.split_message(v["message"], v["room"], v["full_id"],
                                         target_bytes=v["target_bytes"], transfer_id=v["transfer_id"])
            self.assertEqual(got, v["frames_py"], v["name"])

    def test_assemble_both_implementations(self):
        for v in VECTORS:
            for key in ("frames_py", "frames_js"):
                frames = v[key]
                if len(frames) == 1:
                    self.assertEqual(frames[0], v["message"])
                    continue
                self.assertEqual(assemble(frames), v["message"], f"{v['name']} {key}")
                # 順不同でも組み立てられる
                shuffled = frames[:]
                random.Random(1).shuffle(shuffled)
                self.assertEqual(assemble(shuffled), v["message"], f"{v['name']} {key} shuffled")


class SplitTest(unittest.TestCase):
    def test_small_message_is_not_split(self):
        self.assertEqual(split("/opsyncsave\nhello"), ["/opsyncsave\nhello"])

    def test_worst_case_frames_stay_under_limit(self):
        body = 4 * MB
        cases = {
            "ascii": "a" * body,
            "ansi_escape": "\x1b" * body,
            "japanese": "あ" * (body // 3),
            "emoji": "😀" * (body // 4),
            "quotes": '"\\' * (body // 2),
            "ansi_art": "\x1b[38;5;196m@\x1b[0m" * (body // 16),
        }
        for name, s in cases.items():
            msg = "/opsyncsave\n" + s
            frames = split(msg)
            self.assertGreater(len(frames), 1, name)
            for f in frames:
                self.assertLessEqual(frame_size(f), chunking.CHUNK_TARGET_BYTES, name)
                self.assertLess(frame_size(f), chunking.MAX_FRAME_BYTES, name)
            self.assertEqual(assemble(frames), msg, name)

    def test_exactly_5mb_is_allowed_and_more_is_rejected(self):
        msg = "x" * chunking.MAX_TRANSFER_BYTES
        self.assertEqual(assemble(split(msg)), msg)
        with self.assertRaises(chunking.MessageTooLarge):
            split(msg + "x")
        # 上限は文字数ではなく UTF-8 バイト数
        with self.assertRaises(chunking.MessageTooLarge):
            split("あ" * (chunking.MAX_TRANSFER_BYTES // 3 + 1))

    def test_multibyte_on_boundaries(self):
        # 分割位置をずらしながら、日本語・絵文字・ANSI が境界に来ても壊れないこと
        unit = "日本😀\x1b[31m\"\\é"
        for target in range(300, 340):
            msg = "/opsyncsave\n" + unit * 40
            frames = split(msg, target_bytes=target)
            self.assertGreater(len(frames), 1)
            self.assertEqual(assemble(frames), msg, target)

    def test_frame_over_hard_limit_is_never_returned(self):
        with self.assertRaises(chunking.FrameTooLarge):
            split("a" * 2000, target_bytes=400, max_frame=300)

    def test_header_format(self):
        frames = split("a" * 3000, target_bytes=400)
        parsed = [chunking.parse_header(f) for f in frames]
        self.assertTrue(all(parsed))
        self.assertEqual(len({p[0] for p in parsed}), 1)
        self.assertEqual(len(parsed[0][0]), 16)
        self.assertEqual([p[1] for p in parsed], list(range(len(frames))))
        self.assertTrue(frames[0].startswith(f"/opchunk {parsed[0][0]} 0000 {len(frames):04d}\n"))

    def test_transfer_ids_are_random(self):
        ids = {chunking.make_transfer_id() for _ in range(1000)}
        self.assertEqual(len(ids), 1000)
        self.assertTrue(all(len(i) == 16 and i.isalnum() for i in ids))


def make_frames(n_chunks=3, tid=None, size=1000, char="a"):
    """ちょうど n_chunks 個前後に分かれる転送を作る。"""
    tid = tid or chunking.make_transfer_id()
    msg = "/opsyncsave\n" + char * size
    frames = split(msg, target_bytes=frame_size("") + 36 + size // n_chunks + 20, transfer_id=tid)
    return msg, frames


class ReassemblerTest(unittest.TestCase):
    def test_duplicate_index_drops_transfer(self):
        msg, frames = make_frames()
        drops = Drops()
        r = chunking.Reassembler(on_drop=drops)
        self.assertIsNone(assemble([frames[0], frames[1], frames[1]] + frames[2:], r))
        self.assertEqual(len(drops.reasons), 1)
        self.assertEqual(r.pending_count, 0)
        self.assertEqual(r.pending_bytes, 0)

    def test_total_mismatch_drops_transfer(self):
        _, frames = make_frames()
        drops = Drops()
        r = chunking.Reassembler(on_drop=drops)
        r.feed("bob", frames[0], now=0)
        tid, index, total, piece = chunking.parse_header(frames[1])
        bad = f"/opchunk {tid} {index:04d} {total + 1:04d}\n{piece}"
        self.assertIsNone(r.feed("bob", bad, now=0))
        self.assertEqual(len(drops.reasons), 1)
        # 破棄した転送の残りが届いても、新しい転送として扱わない
        for f in frames[1:]:
            self.assertIsNone(r.feed("bob", f, now=0))
        self.assertEqual(r.pending_count, 0)

    def test_completed_transfer_is_not_restarted(self):
        msg, frames = make_frames()
        r = chunking.Reassembler()
        self.assertEqual(assemble(frames, r), msg)
        # 同じ ID のチャンクが再到着しても無視する
        self.assertIsNone(assemble(frames, r))
        self.assertEqual(r.pending_count, 0)
        # 記録の期限が過ぎれば同じ ID も受け付ける
        self.assertEqual(assemble(frames, r, now=chunking.FINISHED_TTL + 1), msg)

    def test_same_id_from_different_senders_does_not_mix(self):
        tid = "SameSameSame1234"
        msg_a, frames_a = make_frames(tid=tid)
        msg_b, frames_b = make_frames(tid=tid, char="b")
        self.assertEqual(len(frames_a), len(frames_b))
        r = chunking.Reassembler()
        results = {}
        for fa, fb in zip(frames_a, frames_b):
            for sender, f in (("alice", fa), ("bob", fb)):
                got = r.feed(sender, f, now=0)
                if got:
                    results[sender] = got
        self.assertEqual(results, {"alice": msg_a, "bob": msg_b})

    def test_eight_concurrent_transfers_and_ninth_is_rejected(self):
        drops = Drops()
        r = chunking.Reassembler(on_drop=drops)
        transfers = [make_frames() for _ in range(9)]
        for _, frames in transfers:
            r.feed("bob", frames[0], now=0)
        self.assertEqual(r.pending_count, 8)
        self.assertEqual(len(drops.reasons), 1)
        for msg, frames in transfers[:8]:
            self.assertEqual(assemble(frames[1:], r), msg)
        self.assertIsNone(assemble(transfers[8][1][1:], r))
        self.assertEqual(r.pending_count, 0)
        self.assertEqual(r.pending_bytes, 0)

    def test_total_pending_bytes_limit(self):
        drops = Drops()
        r = chunking.Reassembler(on_drop=drops)
        big = "/opsyncsave\n" + "a" * (chunking.MAX_TRANSFER_BYTES - 100)
        held = []
        for _ in range(3):
            frames = split(big)
            r.feed("bob", frames[0], now=0)
            held.append(frames)
        # 3転送の大半を溜めると 10MB に届き、どこかで拒否される
        for frames in held:
            for f in frames[1:-1]:
                r.feed("bob", f, now=0)
        self.assertLessEqual(r.pending_bytes, chunking.MAX_PENDING_BYTES)
        self.assertTrue(drops.reasons)
        # 残りの転送を片付けると保持量は 0 に戻る
        r.sweep(now=chunking.INCOMPLETE_TIMEOUT + 1)
        self.assertEqual(r.pending_count, 0)
        self.assertEqual(r.pending_bytes, 0)

    def test_timeout_counts_from_last_chunk(self):
        msg, frames = make_frames(n_chunks=4)
        drops = Drops()
        r = chunking.Reassembler(on_drop=drops)
        t = 0.0
        for f in frames[:-1]:
            r.feed("bob", f, now=t)
            t += 50  # 1回ごとに 50 秒空いても、最後の受信から 60 秒以内なら残る
        self.assertEqual(r.feed("bob", frames[-1], now=t - 50 + 59), msg)

        _, frames = make_frames()
        r.feed("bob", frames[0], now=0)
        r.sweep(now=chunking.INCOMPLETE_TIMEOUT + 0.1)
        self.assertEqual(r.pending_count, 0)
        self.assertEqual(r.pending_bytes, 0)
        self.assertIn("一部が届きませんでした", drops.reasons[-1][1])

    def test_invalid_headers_are_ignored(self):
        r = chunking.Reassembler()
        for bad in [
            "/opchunk short 0000 0002\nx",
            "/opchunk AAAAAAAAAAAAAAAA 0002 0002\nx",   # index >= total
            "/opchunk AAAAAAAAAAAAAAAA 0000 0000\nx",   # total = 0
            "/opchunk AAAAAAAAAAAAAAAA 0000 9999\nx",   # total > MAX_CHUNKS
            "/opchunk AAAAAAAAAAAAAAAA 0 2\nx",         # 桁数違い
            "/opchunk AAAAAAAAAAAAAAAA 0000 0002",      # 改行なし
        ]:
            self.assertIsNone(r.feed("bob", bad, now=0), bad)
        self.assertEqual(r.pending_count, 0)

    def test_nested_chunk_is_rejected(self):
        inner = split("a" * 3000, target_bytes=400)[0]
        outer = split(inner + "b" * 3000, target_bytes=400)
        drops = Drops()
        r = chunking.Reassembler(on_drop=drops)
        self.assertIsNone(assemble(outer, r))
        self.assertEqual(len(drops.reasons), 1)

    def test_oversized_transfer_is_dropped(self):
        # 正規の送信側は作らないが、悪意ある相手が 5MB を超えて送ってきた場合
        piece = "a" * (chunking.MAX_TRANSFER_BYTES // 2 + 1)
        drops = Drops()
        r = chunking.Reassembler(on_drop=drops)
        r.feed("bob", f"/opchunk AAAAAAAAAAAAAAAA 0000 0003\n{piece}", now=0)
        r.feed("bob", f"/opchunk AAAAAAAAAAAAAAAA 0001 0003\n{piece}", now=0)
        self.assertEqual(r.pending_count, 0)
        self.assertEqual(r.pending_bytes, 0)
        self.assertIn("大きすぎ", drops.reasons[-1][1])


class FakeTransport(chat_transport.ChatTransport):
    supports_files = True

    def __init__(self, fail_after=None):
        self.sent = []
        self.fail_after = fail_after

    async def send(self, payload):
        if self.fail_after is not None and len(self.sent) >= self.fail_after:
            raise chat_transport.TransportClosed
        self.sent.append(payload)


class FakeIncoming(FakeTransport):
    """受信ループ用。渡したメッセージを流し終えたら切断する。"""

    def __init__(self, messages):
        super().__init__()
        self._messages = list(messages)

    async def __anext__(self):
        if not self._messages:
            raise chat_transport.TransportClosed
        return self._messages.pop(0)


class SendTest(unittest.TestCase):
    def setUp(self):
        chat_functions.save = None
        chat_functions.reset_disconnected()
        self._show = chat_functions.show_incoming
        chat_functions.show_incoming = lambda *a, **k: None
        self._sleep = asyncio.sleep
        chat_functions.asyncio.sleep = lambda *_: self._sleep(0)

    def tearDown(self):
        chat_functions.show_incoming = self._show
        chat_functions.asyncio.sleep = self._sleep
        chat_functions.save = None
        chat_functions.reset_disconnected()

    def _upload(self, transport, content):
        asyncio.run(chat_functions.uploaded(content, "art", ROOM, FULL_ID, transport, "/file art"))

    def test_large_upload_is_chunked_and_saved(self):
        content = "\x1b[31m@" * 200_000
        t = FakeTransport()
        self._upload(t, content)
        self.assertEqual(chat_functions.save, content)
        sync = [p["message"] for p in t.sent[6:]]
        self.assertGreater(len(sync), 1)
        self.assertTrue(all(chunking.frame_bytes(p) < chunking.MAX_FRAME_BYTES for p in t.sent))
        self.assertEqual(assemble(sync), f"/opsyncsave\n{content}")

    def test_failure_midway_stops_and_keeps_save(self):
        chat_functions.save = "old"
        t = FakeTransport(fail_after=8)  # 案内6件 + チャンク2件で切れる
        self._upload(t, "\x1b[31m@" * 200_000)
        self.assertEqual(len(t.sent), 8)
        self.assertEqual(chat_functions.save, "old")
        self.assertTrue(chat_functions.disconnected)

    def _receive(self, frames, sender="[zzzzz-00000]bob"):
        msgs = [json.dumps({"to": ROOM, "id": sender, "message": f}) for f in frames]
        t = FakeIncoming(msgs)
        asyncio.run(chat_functions.receive_messages(t, "alice", FULL_ID, ROOM, "abcde-12345"))
        return t

    def test_receive_assembles_opsyncsave(self):
        content = "\x1b[31m@" * 200_000
        frames = split(f"/opsyncsave\n{content}")
        self._receive(frames)
        self.assertEqual(chat_functions.save, content)

    def test_reconnect_discards_partial_transfer(self):
        frames = split("/opsyncsave\n" + "\x1b[31m@" * 200_000)
        half = len(frames) // 2
        # 前半を受け取ったところで切断、再接続後に後半が届いても組み立てない
        self._receive(frames[:half])
        chat_functions.reset_disconnected()
        self._receive(frames[half:])
        self.assertIsNone(chat_functions.save)

    def test_too_large_upload_sends_nothing(self):
        t = FakeTransport()
        self._upload(t, "a" * (chunking.MAX_TRANSFER_BYTES + 1))
        self.assertEqual(t.sent, [])
        self.assertIsNone(chat_functions.save)


if __name__ == "__main__":
    unittest.main()
