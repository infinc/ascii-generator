import { ansiToCanvas, hasAnsi, stripAnsiEscapes } from "./ansi.js";
import { stripCharsId } from "./ascii.js";

const el = {};
let stagedFile = null;
let scrollPinned = true;

export function initUi() {
    for (const id of [
        "join-screen", "chat-screen", "join-form", "join-name", "join-room", "join-pass",
        "join-error", "join-button", "log", "input-row", "msg-input", "send-button",
        "status-route", "status-room", "status-id", "staged", "staged-name", "staged-clear",
        "file-picker", "busy", "drop-overlay", "reconnect-button",
    ]) {
        el[id] = document.getElementById(id);
    }

    el.log.addEventListener("scroll", () => {
        const gap = el.log.scrollHeight - el.log.scrollTop - el.log.clientHeight;
        scrollPinned = gap < 40;
    });
    el["staged-clear"].addEventListener("click", () => setStagedFile(null));
    return el;
}

function scrollToBottom() {
    if (scrollPinned) el.log.scrollTop = el.log.scrollHeight;
}

function append(node) {
    el.log.appendChild(node);
    scrollToBottom();
}

function lineEl(kind) {
    const div = document.createElement("div");
    div.className = `line ${kind}`;
    return div;
}

export function clearLog() {
    el.log.replaceChildren();
}

export function logLine(text, kind = "plain") {
    const div = lineEl(kind);
    div.textContent = text;
    append(div);
}

/** 後から書き換えられる1行を出す。書き換え用の関数を返す */
export function logLiveLine(text, kind = "plain") {
    const div = lineEl(kind);
    div.textContent = text;
    append(div);
    return (next) => { div.textContent = next; };
}

export function logSystem(text) {
    logLine(`[System]${text}`, "system");
}

export function logHelper(text) {
    logLine(`[Helper]${text}`, "helper");
}

export function logError(text) {
    logLine(`[Helper]エラー: ${text}`, "error");
}


export function logMessage(sender, msg, self = false) {
    const div = lineEl(self ? "msg self" : "msg");
    const who = document.createElement("span");
    who.className = "sender";
    who.textContent = `${sender}: `;
    div.appendChild(who);

    if (msg.includes("\n") || msg.includes("\x1b[")) {
        div.appendChild(document.createElement("br"));
        div.appendChild(artBlock(msg));
    } else {
        const body = document.createElement("span");
        body.textContent = msg;
        div.appendChild(body);
    }
    append(div);
}

/**
 * ART を表示する要素を作る。
 * 色付きは canvas に描く (色ごとの <span> だと数万要素になり、以降の画面更新が非常に重くなる)。
 * 色の無いものは1つのテキストとして置くだけで軽いので、選択やコピーができる <pre> のまま。
 */
export function artBlock(text) {
    if (hasAnsi(text)) {
        const box = document.createElement("div");
        box.className = "art";
        const css = getComputedStyle(document.documentElement);
        const canvas = ansiToCanvas(text, {
            fontFamily: css.getPropertyValue("--mono").trim() || "monospace",
            fontSize: 11,
            fg: css.getPropertyValue("--fg").trim() || "#d6dae0",
        });
        canvas.setAttribute("role", "img");
        canvas.setAttribute("aria-label", "カラーASCII ART");
        canvas.title = "テキストとして保存するには /download raw を使ってください";
        box.appendChild(canvas);
        return box;
    }
    const pre = document.createElement("pre");
    pre.className = "art";
    pre.textContent = stripAnsiEscapes(text);
    return pre;
}

export function logArt(text) {
    // 幅ゼロの識別子は canvas 描画で1列に数えられるので、表示の前に取り除く
    append(artBlock(stripCharsId(text)));
}

export function setRoute(text) {
    el["status-route"].textContent = text;
}

export function setRoomInfo(roomName, absoluteId, userName) {
    el["status-room"].textContent = `部屋: ${roomName}`;
    el["status-id"].textContent = `${userName} / ID: ${absoluteId}`;
}

export function showChatScreen() {
    el["join-screen"].hidden = true;
    el["chat-screen"].hidden = false;
    el["msg-input"].focus();
}

export function showJoinScreen() {
    el["chat-screen"].hidden = true;
    el["join-screen"].hidden = false;
    el["join-button"].disabled = false;
}

export function setJoinError(text) {
    el["join-error"].textContent = text || "";
    el["join-error"].hidden = !text;
}

/** 送信中は入力を止め、進捗を出す */
export function setBusy(text) {
    if (text) {
        el.busy.textContent = text;
        el.busy.hidden = false;
        el["msg-input"].disabled = true;
        el["send-button"].disabled = true;
    } else {
        el.busy.hidden = true;
        el["msg-input"].disabled = false;
        el["send-button"].disabled = false;
        el["msg-input"].focus();
    }
}

export function setDisconnected(on) {
    el["reconnect-button"].hidden = !on;
    el["msg-input"].disabled = on;
    el["send-button"].disabled = on;
}

export function setStagedFile(file) {
    stagedFile = file;
    if (file) {
        el.staged.hidden = false;
        el["staged-name"].textContent = `${file.name} (${formatBytes(file.size)})`;
    } else {
        el.staged.hidden = true;
        el["staged-name"].textContent = "";
    }
}

export function getStagedFile() {
    return stagedFile;
}

export function formatBytes(n) {
    if (n < 1024) return `${n} B`;
    if (n < 1024 * 1024) return `${(n / 1024).toFixed(1)} KB`;
    return `${(n / 1024 / 1024).toFixed(2)} MB`;
}

export function openFilePicker(accept) {
    return new Promise((resolve) => {
        const input = el["file-picker"];
        input.value = "";
        input.accept = accept || "";
        let settled = false;
        const done = (f) => {
            if (settled) return;
            settled = true;
            input.onchange = null;
            resolve(f);
        };
        input.onchange = () => done(input.files[0] || null);
        window.addEventListener("focus", () => setTimeout(() => done(input.files[0] || null), 300), { once: true });
        input.click();
    });
}

export function downloadBlob(blob, filename) {
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = filename;
    document.body.appendChild(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 10000);
}

export const dom = el;
