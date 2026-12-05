// web/public/js/chunk.js (Achex の分割送信) のテスト。
// tests/vectors.json の "chunks" には Python 版と Web 版それぞれが作ったチャンク列が入っており、
// 両方を組み立てられることで Python → Web / Web → Python の互換を保証する。
// 実行: node --test web/tests/*.test.mjs
import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";

import {
    splitMessage, parseHeader, frameBytes, makeTransferId, Reassembler,
    MessageTooLarge, FrameTooLarge,
    MAX_FRAME_BYTES, CHUNK_TARGET_BYTES, MAX_TRANSFER_BYTES, MAX_PENDING_BYTES,
    INCOMPLETE_TIMEOUT, FINISHED_TTL,
} from "../public/js/chunk.js";

const vectors = JSON.parse(
    readFileSync(new URL("../../tests/vectors.json", import.meta.url), "utf8"),
).chunks;

const ROOM = "r".repeat(64);
const FULL_ID = "[abcde-12345]alice";
const MB = 1024 * 1024;

const split = (message, opts) => splitMessage(message, ROOM, FULL_ID, opts);
const frameSize = (f) => frameBytes({ to: ROOM, id: FULL_ID, message: f });

function assemble(frames, r = new Reassembler(), sender = "bob", now = 0) {
    let out = null;
    for (const f of frames) {
        const got = r.feed(sender, f, now);
        if (got != null) out = got;
    }
    return out;
}

function makeFrames({ nChunks = 3, tid = makeTransferId(), size = 1000, char = "a" } = {}) {
    const msg = "/opsyncsave\n" + char.repeat(size);
    const frames = split(msg, { targetBytes: frameSize("") + 36 + Math.floor(size / nChunks) + 20, transferId: tid });
    return { msg, frames };
}

function shuffle(arr, seed = 1) {
    const a = arr.slice();
    let s = seed;
    for (let i = a.length - 1; i > 0; i--) {
        s = (s * 1103515245 + 12345) % 2147483648;
        const j = s % (i + 1);
        [a[i], a[j]] = [a[j], a[i]];
    }
    return a;
}

test("vectors: Web の分割結果が frames_js と一致する", () => {
    for (const v of vectors) {
        const got = splitMessage(v.message, v.room, v.full_id, { targetBytes: v.target_bytes, transferId: v.transfer_id });
        assert.deepEqual(got, v.frames_js, v.name);
    }
});

test("vectors: Python 製・Web 製のどちらも組み立てられる (順不同でも)", () => {
    for (const v of vectors) {
        for (const key of ["frames_py", "frames_js"]) {
            const frames = v[key];
            if (frames.length === 1) {
                assert.equal(frames[0], v.message);
                continue;
            }
            assert.equal(assemble(frames), v.message, `${v.name} ${key}`);
            assert.equal(assemble(shuffle(frames)), v.message, `${v.name} ${key} shuffled`);
        }
    }
});

test("小さいメッセージは分割しない", () => {
    assert.deepEqual(split("/opsyncsave\nhello"), ["/opsyncsave\nhello"]);
});

test("最悪ケースでも全フレームが上限未満", () => {
    const body = 4 * MB;
    const cases = {
        ascii: "a".repeat(body),
        ansi_escape: "\x1b".repeat(body),
        japanese: "あ".repeat(Math.floor(body / 3)),
        emoji: "😀".repeat(Math.floor(body / 4)),
        quotes: '"\\'.repeat(Math.floor(body / 2)),
        ansi_art: "\x1b[38;5;196m@\x1b[0m".repeat(Math.floor(body / 16)),
    };
    for (const [name, s] of Object.entries(cases)) {
        const msg = "/opsyncsave\n" + s;
        const frames = split(msg);
        assert.ok(frames.length > 1, name);
        for (const f of frames) {
            assert.ok(frameSize(f) <= CHUNK_TARGET_BYTES, name);
            assert.ok(frameSize(f) < MAX_FRAME_BYTES, name);
        }
        assert.equal(assemble(frames), msg, name);
    }
});

test("5MB ちょうどは送れて、超えると送信前に拒否", () => {
    const msg = "x".repeat(MAX_TRANSFER_BYTES);
    assert.equal(assemble(split(msg)), msg);
    assert.throws(() => split(msg + "x"), MessageTooLarge);
    assert.throws(() => split("あ".repeat(Math.floor(MAX_TRANSFER_BYTES / 3) + 1)), MessageTooLarge);
});

test("日本語・絵文字・ANSI が境界に来ても壊れない (サロゲートペアを切らない)", () => {
    const unit = "日本😀\x1b[31m\"\\é";
    for (let target = 300; target < 340; target++) {
        const msg = "/opsyncsave\n" + unit.repeat(40);
        const frames = split(msg, { targetBytes: target });
        assert.ok(frames.length > 1);
        for (const f of frames) {
            const { piece } = parseHeader(f);
            const first = piece.charCodeAt(0);
            assert.ok(!(first >= 0xdc00 && first <= 0xdfff), `low surrogate at start (target ${target})`);
        }
        assert.equal(assemble(frames), msg, String(target));
    }
});

test("上限を超えるフレームは返さない", () => {
    assert.throws(() => split("a".repeat(2000), { targetBytes: 400, maxFrame: 300 }), FrameTooLarge);
});

test("ヘッダの形式と transferId", () => {
    const frames = split("a".repeat(3000), { targetBytes: 400 });
    const parsed = frames.map(parseHeader);
    assert.equal(new Set(parsed.map((p) => p.transferId)).size, 1);
    assert.equal(parsed[0].transferId.length, 16);
    assert.deepEqual(parsed.map((p) => p.index), [...Array(frames.length).keys()]);
    const ids = new Set(Array.from({ length: 1000 }, makeTransferId));
    assert.equal(ids.size, 1000);
    for (const id of ids) assert.match(id, /^[A-Za-z0-9]{16}$/);
});

test("同じ index が2回届いたら転送を破棄", () => {
    const { frames } = makeFrames();
    const drops = [];
    const r = new Reassembler({ onDrop: (s, reason) => drops.push(reason) });
    assert.equal(assemble([frames[0], frames[1], frames[1], ...frames.slice(2)], r), null);
    assert.equal(drops.length, 1);
    assert.equal(r.pendingCount, 0);
    assert.equal(r.pendingBytes, 0);
});

test("途中で total が変わったら破棄し、残りも受け付けない", () => {
    const { frames } = makeFrames();
    const drops = [];
    const r = new Reassembler({ onDrop: (s, reason) => drops.push(reason) });
    r.feed("bob", frames[0], 0);
    const { transferId, index, total, piece } = parseHeader(frames[1]);
    const pad = (n) => String(n).padStart(4, "0");
    assert.equal(r.feed("bob", `/opchunk ${transferId} ${pad(index)} ${pad(total + 1)}\n${piece}`, 0), null);
    assert.equal(drops.length, 1);
    for (const f of frames.slice(1)) assert.equal(r.feed("bob", f, 0), null);
    assert.equal(r.pendingCount, 0);
});

test("完成済み ID のチャンクが再到着しても新しい転送にしない", () => {
    const { msg, frames } = makeFrames();
    const r = new Reassembler();
    assert.equal(assemble(frames, r), msg);
    assert.equal(assemble(frames, r), null);
    assert.equal(r.pendingCount, 0);
    assert.equal(assemble(frames, r, "bob", FINISHED_TTL + 1), msg);
});

test("同じ ID でも送信者が違えば混ざらない", () => {
    const tid = "SameSameSame1234";
    const a = makeFrames({ tid });
    const b = makeFrames({ tid, char: "b" });
    assert.equal(a.frames.length, b.frames.length);
    const r = new Reassembler();
    const results = {};
    a.frames.forEach((fa, i) => {
        for (const [sender, f] of [["alice", fa], ["bob", b.frames[i]]]) {
            const got = r.feed(sender, f, 0);
            if (got) results[sender] = got;
        }
    });
    assert.deepEqual(results, { alice: a.msg, bob: b.msg });
});

test("8件同時に進行でき、9件目は拒否", () => {
    const drops = [];
    const r = new Reassembler({ onDrop: (s, reason) => drops.push(reason) });
    const transfers = Array.from({ length: 9 }, () => makeFrames());
    for (const { frames } of transfers) r.feed("bob", frames[0], 0);
    assert.equal(r.pendingCount, 8);
    assert.equal(drops.length, 1);
    for (const { msg, frames } of transfers.slice(0, 8)) assert.equal(assemble(frames.slice(1), r), msg);
    assert.equal(assemble(transfers[8].frames.slice(1), r), null);
    assert.equal(r.pendingCount, 0);
    assert.equal(r.pendingBytes, 0);
});

test("受信中の合計が 10MB を超えない", () => {
    const drops = [];
    const r = new Reassembler({ onDrop: (s, reason) => drops.push(reason) });
    const big = "/opsyncsave\n" + "a".repeat(MAX_TRANSFER_BYTES - 100);
    const held = [];
    for (let i = 0; i < 3; i++) {
        const frames = split(big);
        r.feed("bob", frames[0], 0);
        held.push(frames);
    }
    for (const frames of held) for (const f of frames.slice(1, -1)) r.feed("bob", f, 0);
    assert.ok(r.pendingBytes <= MAX_PENDING_BYTES);
    assert.ok(drops.length > 0);
    r.sweep(INCOMPLETE_TIMEOUT + 1);
    assert.equal(r.pendingCount, 0);
    assert.equal(r.pendingBytes, 0);
});

test("タイムアウトは最後の受信から数える", () => {
    const { msg, frames } = makeFrames({ nChunks: 4 });
    const drops = [];
    const r = new Reassembler({ onDrop: (s, reason) => drops.push(reason) });
    let t = 0;
    for (const f of frames.slice(0, -1)) {
        r.feed("bob", f, t);
        t += 50;
    }
    assert.equal(r.feed("bob", frames.at(-1), t - 50 + 59), msg);

    const other = makeFrames();
    r.feed("bob", other.frames[0], 0);
    r.sweep(INCOMPLETE_TIMEOUT + 0.1);
    assert.equal(r.pendingCount, 0);
    assert.equal(r.pendingBytes, 0);
    assert.match(drops.at(-1), /一部が届きませんでした/);
});

test("不正なヘッダは無視", () => {
    const r = new Reassembler();
    for (const bad of [
        "/opchunk short 0000 0002\nx",
        "/opchunk AAAAAAAAAAAAAAAA 0002 0002\nx",
        "/opchunk AAAAAAAAAAAAAAAA 0000 0000\nx",
        "/opchunk AAAAAAAAAAAAAAAA 0000 9999\nx",
        "/opchunk AAAAAAAAAAAAAAAA 0 2\nx",
        "/opchunk AAAAAAAAAAAAAAAA 0000 0002",
    ]) {
        assert.equal(r.feed("bob", bad, 0), null, bad);
    }
    assert.equal(r.pendingCount, 0);
});

test("入れ子の分割データは破棄", () => {
    const inner = split("a".repeat(3000), { targetBytes: 400 })[0];
    const outer = split(inner + "b".repeat(3000), { targetBytes: 400 });
    const drops = [];
    const r = new Reassembler({ onDrop: (s, reason) => drops.push(reason) });
    assert.equal(assemble(outer, r), null);
    assert.equal(drops.length, 1);
});

test("5MB を超えて送られてきた転送は破棄", () => {
    const piece = "a".repeat(Math.floor(MAX_TRANSFER_BYTES / 2) + 1);
    const drops = [];
    const r = new Reassembler({ onDrop: (s, reason) => drops.push(reason) });
    r.feed("bob", `/opchunk AAAAAAAAAAAAAAAA 0000 0003\n${piece}`, 0);
    r.feed("bob", `/opchunk AAAAAAAAAAAAAAAA 0001 0003\n${piece}`, 0);
    assert.equal(r.pendingCount, 0);
    assert.equal(r.pendingBytes, 0);
    assert.match(drops.at(-1), /大きすぎ/);
});
