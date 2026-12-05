// web/public/js/ansi.js の DOM を使わない部分のテスト。
// 実行: node --test web/tests/ansi.test.mjs
import { test } from "node:test";
import assert from "node:assert/strict";

import { parseAnsiLines, hasAnsi, stripAnsiEscapes } from "../public/js/ansi.js";

test("同じ色が続く部分は1つにまとめる", () => {
    const text = "\x1b[38;5;196m@\x1b[38;5;196m#\x1b[38;5;21m%\x1b[0m.";
    assert.deepEqual(parseAnsiLines(text), [[
        { text: "@#", color: "#ff0000" },
        { text: "%", color: "#0000ff" },
        { text: ".", color: null },
    ]]);
});

test("色は行をまたいで引き継ぐ / truecolor / リセット", () => {
    const text = "\x1b[38;2;0;255;0mA\nB\x1b[mC";
    assert.deepEqual(parseAnsiLines(text), [
        [{ text: "A", color: "#00ff00" }],
        [{ text: "B", color: "#00ff00" }, { text: "C", color: null }],
    ]);
});

test("未対応のエスケープは色を変えず、文字としても残さない", () => {
    assert.deepEqual(parseAnsiLines("\x1b[1mX\x1b[2J"), [[{ text: "X", color: null }]]);
});

test("hasAnsi / stripAnsiEscapes", () => {
    assert.equal(hasAnsi("plain"), false);
    assert.equal(hasAnsi("\x1b[38;5;1m@"), true);
    assert.equal(stripAnsiEscapes("a\x1b[2Jb\x1b[0m"), "ab");
});
