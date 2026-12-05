"""Achex で大きなメッセージを送るための分割と組み立て。

Achex は 1 フレームが 64KiB を超えると接続を切る。そこで、送るメッセージ
文字列 (例: "/opsyncsave\\n{内容}") が大きいときは次の形の複数メッセージに分ける。

    /opchunk <transferId> <index> <total>\\n<piece>

transferId は英数16文字、index と total は4桁ゼロ埋め。受信側は
(送信者, transferId) ごとに溜め、揃ったら元の文字列に戻して通常の受信処理に流す。
1フレームに収まるメッセージは分割しないので、ワイヤ形式は従来と同じ。

Web 版 (web/public/js/chunk.js) と同じ形式。分割位置は実装ごとに違ってよい
(受信側は index 順に連結するだけ)。
"""

import json
import re
import secrets
import string
import time

# Achex が受け付ける 1 フレームの上限は 64KiB (65536 バイト)。超えると
# close code 1009 "Frame size ... exceeds maximum accepted frame size" で切られる
# (2026-12 に実測。以前 README にあった 500KB ではない)。余裕を見て 60KB を絶対上限にする。
MAX_FRAME_BYTES = 60 * 1024
# 分割の目標。Achex が転送時に足すフィールドなどの分の余裕を残す。
CHUNK_TARGET_BYTES = 48 * 1024

# 1 転送あたりの上限 (メッセージ本文の UTF-8 バイト数)。
# Python の文字数と JS の UTF-16 長はずれるので、両実装とも UTF-8 で数える。
MAX_TRANSFER_BYTES = 5 * 1024 * 1024
# 受信側が同時に溜めておける量の合計
MAX_PENDING_BYTES = 10 * 1024 * 1024
MAX_PENDING = 8
# 最悪ケース (5MB がすべて制御文字で JSON 上 6 倍) でも 640 程度
MAX_CHUNKS = 1024
# 最後のチャンクを受け取ってから、これだけ経っても揃わなければ捨てる
INCOMPLETE_TIMEOUT = 60.0
# 完成・破棄した transferId を覚えておく時間と件数
FINISHED_TTL = 300.0
MAX_FINISHED = 256

PREFIX = "/opchunk "
ID_LEN = 16
_ID_CHARS = string.ascii_letters + string.digits
_HEADER_RE = re.compile(r"/opchunk ([A-Za-z0-9]{16}) (\d{4}) (\d{4})\Z")


class MessageTooLarge(ValueError):
    """分割しても送れない (上限超え)。"""


class FrameTooLarge(ValueError):
    """エンコード後のフレームが MAX_FRAME_BYTES を超えた。送ってはいけない。"""


def make_transfer_id():
    return "".join(secrets.choice(_ID_CHARS) for _ in range(ID_LEN))


def utf8_len(text):
    # json.loads は孤立したサロゲートを含む文字列を返しうるので、例外にしない
    return len(text.encode("utf-8", "surrogatepass"))


def frame_bytes(payload):
    """WebSocketTransport.send と同じ json.dumps で実際に送るバイト数。"""
    return len(json.dumps(payload).encode("utf-8"))


def _payload(room, full_id, message):
    return {"to": room, "id": full_id, "message": message}


def _header(transfer_id, index, total):
    return f"{PREFIX}{transfer_id} {index:04d} {total:04d}\n"


def _json_len(text):
    """文字列を JSON の文字列値にしたときのバイト数 (前後の引用符を除く)。"""
    return len(json.dumps(text)) - 2


def split_message(message, room, full_id, target_bytes=CHUNK_TARGET_BYTES,
                  max_frame=MAX_FRAME_BYTES, transfer_id=None):
    """送るメッセージ文字列のリストを返す。収まるなら [message] のまま。

    各要素はそのまま {"to", "id", "message"} の message に入れて送る。
    返す前に全フレームを実際にエンコードして max_frame 以下であることを確かめる。
    """
    if utf8_len(message) > MAX_TRANSFER_BYTES:
        raise MessageTooLarge("データが大きすぎます")

    if frame_bytes(_payload(room, full_id, message)) <= target_bytes:
        return [message]

    tid = transfer_id or make_transfer_id()
    # ヘッダは桁数固定なので、中身の予算は index によらず一定
    overhead = frame_bytes(_payload(room, full_id, _header(tid, 0, 0)))
    budget = target_bytes - overhead
    if budget < 12:  # BMP 外の1文字 (\\uXXXX\\uXXXX) すら入らない
        raise MessageTooLarge("分割の単位が小さすぎます")

    pieces = []
    pos = 0
    n = len(message)
    while pos < n:
        # 1文字は最低1バイト、最大12バイト。収まる最大の長さを二分探索する。
        lo = 1
        hi = min(budget, n - pos)
        while lo < hi:
            mid = (lo + hi + 1) // 2
            if _json_len(message[pos:pos + mid]) <= budget:
                lo = mid
            else:
                hi = mid - 1
        pieces.append(message[pos:pos + lo])
        pos += lo
        if len(pieces) > MAX_CHUNKS:
            raise MessageTooLarge("分割数が多すぎます")

    total = len(pieces)
    frames = [_header(tid, i, total) + p for i, p in enumerate(pieces)]
    for f in frames:
        if frame_bytes(_payload(room, full_id, f)) > max_frame:
            raise FrameTooLarge("分割後のフレームが上限を超えました")
    return frames


def parse_header(msg):
    """/opchunk メッセージを (transfer_id, index, total, piece) にする。不正なら None。"""
    if not msg.startswith(PREFIX):
        return None
    head, sep, piece = msg.partition("\n")
    if not sep:
        return None
    m = _HEADER_RE.match(head)
    if not m:
        return None
    tid, index, total = m.group(1), int(m.group(2)), int(m.group(3))
    if not (1 <= total <= MAX_CHUNKS) or index >= total:
        return None
    return tid, index, total, piece


class Reassembler:
    """受信したチャンクを組み立てる。接続ごとに作り直す。

    on_start(sender, total)          転送の最初のチャンクを受け取った
    on_progress(sender, got, total)  チャンクを1つ受け取った
    on_drop(sender, reason)          転送を捨てた (1 転送につき1回)
    """

    def __init__(self, on_start=None, on_progress=None, on_drop=None, clock=time.monotonic):
        self._clock = clock
        self._on_start = on_start
        self._on_progress = on_progress
        self._on_drop = on_drop
        # (sender, tid) -> {"total", "chunks": {index: piece}, "bytes", "t"}
        self._pending = {}
        # (sender, tid) -> 記録した時刻。完成・破棄済みで、再到着しても無視するもの
        self._finished = {}
        self.pending_bytes = 0

    @property
    def pending_count(self):
        return len(self._pending)

    def feed(self, sender, msg, now=None):
        """チャンクを1つ受け取る。転送が揃えば元のメッセージを返す。"""
        now = self._clock() if now is None else now
        self.sweep(now)

        parsed = parse_header(msg)
        if parsed is None:
            return None
        tid, index, total, piece = parsed
        key = (sender, tid)
        if key in self._finished:
            return None

        size = utf8_len(piece)
        entry = self._pending.get(key)
        if entry is None:
            if len(self._pending) >= MAX_PENDING:
                return self._reject(key, now, "同時に受信できる数を超えました")
            if self.pending_bytes + size > MAX_PENDING_BYTES:
                return self._reject(key, now, "受信中のデータが多すぎます")
            entry = {"total": total, "chunks": {}, "bytes": 0, "t": now}
            self._pending[key] = entry
            if self._on_start:
                self._on_start(sender, total)
        else:
            if entry["total"] != total:
                return self._drop(key, now, "分割数が食い違いました")
            if index in entry["chunks"]:
                return self._drop(key, now, "同じ部分が重複して届きました")

        if entry["bytes"] + size > MAX_TRANSFER_BYTES:
            return self._drop(key, now, "データが大きすぎます")
        if self.pending_bytes + size > MAX_PENDING_BYTES:
            return self._drop(key, now, "受信中のデータが多すぎます")

        entry["chunks"][index] = piece
        entry["bytes"] += size
        entry["t"] = now
        self.pending_bytes += size
        if self._on_progress:
            self._on_progress(sender, len(entry["chunks"]), total)

        if len(entry["chunks"]) < total:
            return None

        self._release(key, now)
        message = "".join(entry["chunks"][i] for i in range(total))
        if message.startswith(PREFIX):
            if self._on_drop:
                self._on_drop(sender, "入れ子の分割データは受け付けません")
            return None
        return message

    def sweep(self, now=None):
        """揃わないまま時間が経った転送と、古い完成済み記録を捨てる。"""
        now = self._clock() if now is None else now
        for key, entry in list(self._pending.items()):
            if now - entry["t"] > INCOMPLETE_TIMEOUT:
                got, total = len(entry["chunks"]), entry["total"]
                self._drop(key, now, f"一部が届きませんでした ({got}/{total})")
        for key, t in list(self._finished.items()):
            if now - t > FINISHED_TTL:
                del self._finished[key]

    def _release(self, key, now):
        entry = self._pending.pop(key, None)
        if entry is not None:
            self.pending_bytes -= entry["bytes"]
        self._finished[key] = now
        while len(self._finished) > MAX_FINISHED:
            del self._finished[next(iter(self._finished))]

    def _drop(self, key, now, reason):
        self._release(key, now)
        if self._on_drop:
            self._on_drop(key[0], reason)
        return None

    def _reject(self, key, now, reason):
        # 後続のチャンクで同じ転送を何度も拒否しないよう、破棄済みとして覚える
        return self._drop(key, now, reason)
