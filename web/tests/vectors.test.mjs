// tests/vectors.json と Web 版の実装を照合する。
// 実行: node --test web/tests/*.test.mjs
import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";

import {
    CHARS_BY_NAME, detectBorder, detectChars, detectReversal, embedCharsId, grayGenerator, rgbGenerator, rgbTo256, stripCharsId,
} from "../public/js/ascii.js";
import { sha256Hex } from "../public/js/achex.js";

const vectors = JSON.parse(
    readFileSync(new URL("../../tests/vectors.json", import.meta.url), "utf8"),
);

test("room ID (main.js と同じ導出)", async () => {
    for (const v of vectors.rooms) {
        assert.equal(await sha256Hex(`${v.name}::${v.password}`), v.room_id_hex, v.name);
    }
});

test("rgbTo256", () => {
    for (const v of vectors.rgb_to_256) {
        assert.equal(rgbTo256(...v.rgb), v.code, String(v.rgb));
    }
});

test("grayGenerator", () => {
    for (const v of vectors.gray_generator) {
        assert.equal(grayGenerator(v.chars, v.pixels, v.width), v.output, v.chars);
    }
});

test("rgbGenerator", () => {
    for (const v of vectors.rgb_generator) {
        // Web 版は [r,g,b,r,g,b,...] のフラット配列を受け取る
        assert.equal(rgbGenerator(v.chars, v.rgb.flat(), v.gray, v.width), v.output);
    }
});

test("文字セットの識別子 (functions.py の embed_chars_id と同じ形式)", () => {
    for (const v of vectors.chars_id) {
        const chars = CHARS_BY_NAME[v.chars_name];
        const label = `${v.chars_name} reversal=${v.reversal} border=${v.border}`;
        assert.equal(embedCharsId(v.art, chars, v.reversal, v.border), v.tagged, label);
        assert.equal(detectBorder(v.tagged), v.border, label);
        assert.equal(detectChars(v.tagged), chars, label);
        assert.equal(detectReversal(v.tagged), v.reversal, label);
        assert.equal(stripCharsId(v.tagged), v.art, label);
    }
    assert.equal(detectChars("abc"), null);
});
