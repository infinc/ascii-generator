// tests/vectors.json と Web 版の実装を照合する。
// 実行: node --test web/tests/*.test.mjs
import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";

import { grayGenerator, rgbGenerator, rgbTo256 } from "../public/js/ascii.js";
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
