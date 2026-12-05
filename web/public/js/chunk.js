// chunking.py の移植。Achex で大きなメッセージを送るための分割と組み立て。
//
//   /opchunk <transferId> <index> <total>\n<piece>
//
// transferId は英数16文字、index と total は4桁ゼロ埋め。ワイヤ形式は Python 版と同じ。
// 分割位置は実装ごとに違ってよい (受信側は index 順に連結するだけ)。

// Achex が受け付ける 1 フレームの上限は 64KiB (超えると close code 1009 で切られる)。
// 余裕を見て 60KB を絶対上限にする。これを超えるフレームは絶対に送らない。
export const MAX_FRAME_BYTES = 60 * 1024;
// 分割の目標。Achex が転送時に足すフィールドなどの分の余裕を残す。
export const CHUNK_TARGET_BYTES = 48 * 1024;

// 1 転送あたりの上限 (メッセージ本文の UTF-8 バイト数)
export const MAX_TRANSFER_BYTES = 5 * 1024 * 1024;
export const MAX_PENDING_BYTES = 10 * 1024 * 1024;
export const MAX_PENDING = 8;
export const MAX_CHUNKS = 1024;
// 秒
export const INCOMPLETE_TIMEOUT = 60;
export const FINISHED_TTL = 300;
export const MAX_FINISHED = 256;

export const PREFIX = "/opchunk ";
const ID_LEN = 16;
const ID_CHARS = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789";
const HEADER_RE = /^\/opchunk ([A-Za-z0-9]{16}) (\d{4}) (\d{4})$/;

const encoder = new TextEncoder();

export class MessageTooLarge extends Error {}
export class FrameTooLarge extends Error {}

export function makeTransferId() {
    let out = "";
    while (out.length < ID_LEN) {
        const bytes = crypto.getRandomValues(new Uint8Array(ID_LEN * 2));
        for (const b of bytes) {
            // 偏りが出ないよう 62 の倍数未満だけ使う
            if (b < 248 && out.length < ID_LEN) out += ID_CHARS[b % 62];
        }
    }
    return out;
}

export function utf8Len(text) {
    return encoder.encode(text).length;
}

/** sendPayload と同じ JSON.stringify で実際に送るバイト数 */
export function frameBytes(payload) {
    return utf8Len(JSON.stringify(payload));
}

function payloadOf(room, fullId, message) {
    return { to: room, id: fullId, message };
}

function header(transferId, index, total) {
    const pad = (n) => String(n).padStart(4, "0");
    return `${PREFIX}${transferId} ${pad(index)} ${pad(total)}\n`;
}

/** 文字列を JSON の文字列値にしたときのバイト数 (前後の引用符を除く) */
function jsonLen(text) {
    return utf8Len(JSON.stringify(text)) - 2;
}

function isHighSurrogate(code) {
    return code >= 0xd800 && code <= 0xdbff;
}

function isLowSurrogate(code) {
    return code >= 0xdc00 && code <= 0xdfff;
}

/**
 * 送るメッセージ文字列の配列を返す。収まるなら [message] のまま。
 * 返す前に全フレームを実際にエンコードして maxFrame 以下であることを確かめる。
 */
export function splitMessage(message, room, fullId, {
    targetBytes = CHUNK_TARGET_BYTES,
    maxFrame = MAX_FRAME_BYTES,
    transferId = null,
} = {}) {
    if (utf8Len(message) > MAX_TRANSFER_BYTES) throw new MessageTooLarge("データが大きすぎます");

    if (frameBytes(payloadOf(room, fullId, message)) <= targetBytes) return [message];

    const tid = transferId || makeTransferId();
    // ヘッダは桁数固定なので、中身の予算は index によらず一定
    const overhead = frameBytes(payloadOf(room, fullId, header(tid, 0, 0)));
    const budget = targetBytes - overhead;
    if (budget < 12) throw new MessageTooLarge("分割の単位が小さすぎます");

    const pieces = [];
    let pos = 0;
    const n = message.length;
    while (pos < n) {
        let lo = 1;
        let hi = Math.min(budget, n - pos);
        while (lo < hi) {
            const mid = Math.floor((lo + hi + 1) / 2);
            if (jsonLen(message.slice(pos, pos + mid)) <= budget) lo = mid;
            else hi = mid - 1;
        }
        // サロゲートペアの途中で切らない (切ると相手側で文字が壊れる)
        const end = pos + lo;
        if (lo > 1 && end < n && isHighSurrogate(message.charCodeAt(end - 1)) && isLowSurrogate(message.charCodeAt(end))) {
            lo -= 1;
        }
        pieces.push(message.slice(pos, pos + lo));
        pos += lo;
        if (pieces.length > MAX_CHUNKS) throw new MessageTooLarge("分割数が多すぎます");
    }

    const total = pieces.length;
    const frames = pieces.map((p, i) => header(tid, i, total) + p);
    for (const f of frames) {
        if (frameBytes(payloadOf(room, fullId, f)) > maxFrame) {
            throw new FrameTooLarge("分割後のフレームが上限を超えました");
        }
    }
    return frames;
}

/** /opchunk メッセージを {transferId, index, total, piece} にする。不正なら null */
export function parseHeader(msg) {
    if (!msg.startsWith(PREFIX)) return null;
    const nl = msg.indexOf("\n");
    if (nl === -1) return null;
    const m = HEADER_RE.exec(msg.slice(0, nl));
    if (!m) return null;
    const index = Number(m[2]);
    const total = Number(m[3]);
    if (total < 1 || total > MAX_CHUNKS || index >= total) return null;
    return { transferId: m[1], index, total, piece: msg.slice(nl + 1) };
}

/**
 * 受信したチャンクを組み立てる。接続ごとに作り直す。
 *   onStart(sender, total) / onProgress(sender, got, total) / onDrop(sender, reason)
 */
export class Reassembler {
    constructor({ onStart = null, onProgress = null, onDrop = null, clock = () => Date.now() / 1000 } = {}) {
        this.onStart = onStart;
        this.onProgress = onProgress;
        this.onDrop = onDrop;
        this.clock = clock;
        // key -> {sender, total, chunks: Map(index -> piece), bytes, t}
        this.pending = new Map();
        // key -> 記録した時刻。完成・破棄済みで、再到着しても無視するもの
        this.finished = new Map();
        this.pendingBytes = 0;
    }

    get pendingCount() {
        return this.pending.size;
    }

    /** チャンクを1つ受け取る。転送が揃えば元のメッセージを返す。 */
    feed(sender, msg, now = this.clock()) {
        this.sweep(now);

        const parsed = parseHeader(msg);
        if (!parsed) return null;
        const { transferId, index, total, piece } = parsed;
        // sender に空白が含まれていても衝突しないよう、JSON で鍵を作る
        const key = JSON.stringify([sender, transferId]);
        if (this.finished.has(key)) return null;

        const size = utf8Len(piece);
        let entry = this.pending.get(key);
        if (!entry) {
            if (this.pending.size >= MAX_PENDING) return this.#drop(key, sender, now, "同時に受信できる数を超えました");
            if (this.pendingBytes + size > MAX_PENDING_BYTES) return this.#drop(key, sender, now, "受信中のデータが多すぎます");
            entry = { total, chunks: new Map(), bytes: 0, t: now, sender };
            this.pending.set(key, entry);
            if (this.onStart) this.onStart(sender, total);
        } else {
            if (entry.total !== total) return this.#drop(key, sender, now, "分割数が食い違いました");
            if (entry.chunks.has(index)) return this.#drop(key, sender, now, "同じ部分が重複して届きました");
        }

        if (entry.bytes + size > MAX_TRANSFER_BYTES) return this.#drop(key, sender, now, "データが大きすぎます");
        if (this.pendingBytes + size > MAX_PENDING_BYTES) return this.#drop(key, sender, now, "受信中のデータが多すぎます");

        entry.chunks.set(index, piece);
        entry.bytes += size;
        entry.t = now;
        this.pendingBytes += size;
        if (this.onProgress) this.onProgress(sender, entry.chunks.size, total);

        if (entry.chunks.size < total) return null;

        this.#release(key, now);
        let message = "";
        for (let i = 0; i < total; i++) message += entry.chunks.get(i);
        if (message.startsWith(PREFIX)) {
            if (this.onDrop) this.onDrop(sender, "入れ子の分割データは受け付けません");
            return null;
        }
        return message;
    }

    /** 揃わないまま時間が経った転送と、古い完成済み記録を捨てる */
    sweep(now = this.clock()) {
        for (const [key, entry] of [...this.pending]) {
            if (now - entry.t > INCOMPLETE_TIMEOUT) {
                this.#drop(key, entry.sender, now, `一部が届きませんでした (${entry.chunks.size}/${entry.total})`);
            }
        }
        for (const [key, t] of [...this.finished]) {
            if (now - t > FINISHED_TTL) this.finished.delete(key);
        }
    }

    #release(key, now) {
        const entry = this.pending.get(key);
        if (entry) {
            this.pending.delete(key);
            this.pendingBytes -= entry.bytes;
        }
        this.finished.set(key, now);
        while (this.finished.size > MAX_FINISHED) {
            this.finished.delete(this.finished.keys().next().value);
        }
    }

    #drop(key, sender, now, reason) {
        this.#release(key, now);
        if (this.onDrop) this.onDrop(sender, reason);
        return null;
    }
}
