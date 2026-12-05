// ANSI 256色エスケープを DOM に変換する。
// 受信文字列は第三者由来なので、必ず textContent 経由で組み立てる (innerHTML は使わない)。

const BASE_16 = [
    "#000000", "#800000", "#008000", "#808000", "#000080", "#800080", "#008080", "#c0c0c0",
    "#808080", "#ff0000", "#00ff00", "#ffff00", "#0000ff", "#ff00ff", "#00ffff", "#ffffff",
];
const CUBE_LEVELS = [0, 95, 135, 175, 215, 255];

const hex2 = (n) => n.toString(16).padStart(2, "0");

/** xterm の 256色パレット。画面表示はターミナルの見た目に合わせる。 */
export function xterm256ToHex(code) {
    if (code < 0 || code > 255) return null;
    if (code < 16) return BASE_16[code];
    if (code < 232) {
        const c = code - 16;
        const r = CUBE_LEVELS[Math.floor(c / 36)];
        const g = CUBE_LEVELS[Math.floor((c % 36) / 6)];
        const b = CUBE_LEVELS[c % 6];
        return `#${hex2(r)}${hex2(g)}${hex2(b)}`;
    }
    const v = 8 + (code - 232) * 10;
    return `#${hex2(v)}${hex2(v)}${hex2(v)}`;
}

const ESCAPE_RE = /\x1b\[([0-9;]*)m/g;

/** エスケープの引数から新しい色を返す。色を変えないものは undefined */
function colorFromCodes(params) {
    const codes = params === "" ? ["0"] : params.split(";");
    if (codes[0] === "38" && codes[1] === "5" && codes.length === 3) {
        return xterm256ToHex(parseInt(codes[2], 10));
    }
    if (codes[0] === "38" && codes[1] === "2" && codes.length === 5) {
        const [r, g, b] = codes.slice(2).map((c) => parseInt(c, 10) & 255);
        return `#${hex2(r)}${hex2(g)}${hex2(b)}`;
    }
    if (codes[0] === "0" || codes[0] === "39") return null;
    return undefined;
}

/**
 * ANSI 付きテキストを行ごとの [{text, color}] に分ける。color が null なら既定の色。
 * 同じ色が続く部分は1つにまとめる (カラー ART は1文字ごとに色指定が入るため)。
 * DOM を使わないので Node のテストからも呼べる。
 */
export function parseAnsiLines(text) {
    const lines = [];
    let color = null;
    for (const line of text.split("\n")) {
        const runs = [];
        const push = (s) => {
            if (!s) return;
            const last = runs[runs.length - 1];
            if (last && last.color === color) last.text += s;
            else runs.push({ text: s, color });
        };
        let last = 0;
        ESCAPE_RE.lastIndex = 0;
        let m;
        while ((m = ESCAPE_RE.exec(line))) {
            push(line.slice(last, m.index));
            last = ESCAPE_RE.lastIndex;
            const next = colorFromCodes(m[1]);
            if (next !== undefined) color = next;
        }
        // 対応していない形のエスケープ (\x1b[ の後が m で終わらない等) は文字として残さない
        push(line.slice(last).replace(/\x1b\[[0-9;]*[A-Za-z]?/g, ""));
        lines.push(runs);
    }
    return lines;
}

// 1枚の canvas の上限。iOS Safari は面積が約 16.7M ピクセルを超えると描けないので余裕を見る
const MAX_CANVAS_AREA = 8 * 1024 * 1024;
const MAX_CANVAS_SIDE = 8192;

/**
 * 色付きの ANSI テキストを canvas に描いて返す。
 * 色ごとの <span> を何万個も DOM に置くと、以降の描画のたびにブラウザが
 * 再レイアウト・再描画して画面全体が重くなるため、画像として描く。
 * 大きい ART は縦に複数の canvas へ分けて、ブラウザの上限を超えないようにする。
 */
export function ansiToCanvas(text, { fontFamily = "monospace", fontSize = 11, lineHeight = fontSize, fg = "#d6dae0" } = {}) {
    const lines = parseAnsiLines(text);
    while (lines.length > 1 && lines[lines.length - 1].length === 0) lines.pop();
    const font = `${fontSize}px ${fontFamily}`;

    const measure = document.createElement("canvas").getContext("2d");
    measure.font = font;
    // 全角文字が混ざっても崩れないよう、桁数ではなく実際の幅で並べる
    let maxWidth = 1;
    for (const runs of lines) {
        let w = 0;
        for (const run of runs) {
            run.width = measure.measureText(run.text).width;
            w += run.width;
        }
        maxWidth = Math.max(maxWidth, w);
    }
    maxWidth = Math.ceil(maxWidth);

    let scale = Math.min(window.devicePixelRatio || 1, 2);
    scale = Math.min(scale, MAX_CANVAS_SIDE / maxWidth);
    const pxWidth = Math.max(1, Math.floor(maxWidth * scale));
    const rowsPerTile = Math.max(1, Math.min(
        Math.floor(MAX_CANVAS_AREA / (pxWidth * lineHeight * scale)),
        Math.floor(MAX_CANVAS_SIDE / (lineHeight * scale)),
    ));

    const wrap = document.createElement("div");
    wrap.className = "art-canvas";
    for (let start = 0; start < lines.length; start += rowsPerTile) {
        const tileLines = lines.slice(start, start + rowsPerTile);
        const canvas = document.createElement("canvas");
        canvas.width = pxWidth;
        canvas.height = Math.max(1, Math.ceil(tileLines.length * lineHeight * scale));
        canvas.style.width = `${maxWidth}px`;
        canvas.style.height = `${tileLines.length * lineHeight}px`;
        const g = canvas.getContext("2d");
        g.scale(scale, scale);
        g.font = font;
        g.textBaseline = "middle";
        tileLines.forEach((runs, y) => {
            let x = 0;
            const cy = y * lineHeight + lineHeight / 2;
            for (const run of runs) {
                g.fillStyle = run.color || fg;
                g.fillText(run.text, x, cy);
                x += run.width;
            }
        });
        wrap.appendChild(canvas);
    }
    return wrap;
}

/** 色以外のエスケープ断片を取り除く (色の無いテキストを <pre> に置くとき用) */
export function stripAnsiEscapes(text) {
    return text.replace(/\x1b\[[0-9;]*[A-Za-z]?/g, "");
}

/** 色指定 (\x1b[...m) を含むか */
export function hasAnsi(text) {
    return /\x1b\[[0-9;]*m/.test(text);
}

/**
 * ANSI 付きテキストを DocumentFragment に変換する。
 * 対応: \x1b[38;5;Nm (256色), \x1b[38;2;R;G;Bm (真の色), \x1b[0m / \x1b[m (リセット)。
 * それ以外のエスケープは色を変えずに読み飛ばす。
 */
export function ansiToFragment(text) {
    const frag = document.createDocumentFragment();
    const parts = text.split(/(\x1b\[[0-9;]*m)/);
    let color = null;

    for (const part of parts) {
        if (!part) continue;

        if (part.startsWith("\x1b[")) {
            const m = /^\x1b\[([0-9;]*)m$/.exec(part);
            if (!m) continue;
            const codes = m[1] === "" ? ["0"] : m[1].split(";");
            if (codes[0] === "38" && codes[1] === "5" && codes.length === 3) {
                color = xterm256ToHex(parseInt(codes[2], 10));
            } else if (codes[0] === "38" && codes[1] === "2" && codes.length === 5) {
                const [r, g, b] = codes.slice(2).map((c) => parseInt(c, 10) & 255);
                color = `#${hex2(r)}${hex2(g)}${hex2(b)}`;
            } else if (codes[0] === "0" || codes[0] === "39") {
                color = null;
            }
            continue;
        }

        if (color === null) {
            frag.appendChild(document.createTextNode(part));
        } else {
            const span = document.createElement("span");
            span.style.color = color;
            span.textContent = part;
            frag.appendChild(span);
        }
    }
    return frag;
}
