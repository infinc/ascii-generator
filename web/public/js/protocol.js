// chat_functions.py: receive_messages の移植。
// ここでの分岐は Python 版とワイヤ互換を保つための仕様なので、勝手に変えないこと。

import * as ui from "./ui.js";
import { splitMessage, frameBytes, MAX_FRAME_BYTES, PREFIX as CHUNK_PREFIX, Reassembler } from "./chunk.js";

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
// 送信バッファがこれ以上溜まっている間は次のチャンクを送らない
const MAX_BUFFERED = 1024 * 1024;

function splitOnce(text, sep) {
    const i = text.indexOf(sep);
    if (i === -1) return [text];
    return [text.slice(0, i), text.slice(i + sep.length)];
}

export function sendPayload(ctx, message) {
    if (!ctx.ws || ctx.ws.readyState !== WebSocket.OPEN) {
        ui.logError("接続されていません。");
        return false;
    }
    ctx.ws.send(JSON.stringify({ to: ctx.roomId, id: ctx.fullId, message }));
    return true;
}

/**
 * splitMessage の結果を順に送る。全部送れたら "sent"、途中で止まったら "failed"。
 * 受信の確認 (ACK) は無いので、"sent" は相手が受け取ったことまでは意味しない。
 * onProgress(sent, total) は1フレーム送るごとに呼ぶ。
 */
export async function sendFrames(ctx, frames, onProgress = null) {
    const total = frames.length;
    const ws = ctx.ws;
    for (let i = 0; i < total; i++) {
        const payload = { to: ctx.roomId, id: ctx.fullId, message: frames[i] };
        // 分割の計算がどうであれ、上限を超えるフレームは送らない
        if (frameBytes(payload) > MAX_FRAME_BYTES) {
            ui.logError(`送信を中止しました (${i + 1}/${total}): データが上限を超えています。`);
            return "failed";
        }
        // 途中で再接続されたら、新しい接続には続きを送らない (受信側は別転送として扱えない)
        if (!ws || ctx.ws !== ws || ws.readyState !== WebSocket.OPEN) {
            if (total > 1) ui.logError(`送信に失敗しました (${i + 1}/${total} で中断)。接続が切れました。`);
            else ui.logError("接続されていません。");
            return "failed";
        }
        try {
            ws.send(JSON.stringify(payload));
        } catch (_) {
            ui.logError(`送信に失敗しました (${i + 1}/${total} で中断)。`);
            return "failed";
        }
        if (onProgress) onProgress(i + 1, total);
        if (i < total - 1) {
            await sleep(100);
            while (ws.readyState === WebSocket.OPEN && ws.bufferedAmount > MAX_BUFFERED) await sleep(100);
        }
    }
    return "sent";
}

/** 必要なら分割してメッセージを送る。"sent" か "failed" を返す。 */
export async function sendChunked(ctx, message, onProgress = null) {
    let frames;
    try {
        frames = splitMessage(message, ctx.roomId, ctx.fullId);
    } catch (e) {
        ui.logError(`${e.message}。送信を中止しました。`);
        return "failed";
    }
    return await sendFrames(ctx, frames, onProgress);
}

/** 接続ごとに作り直す受信側の組み立て器。受信状況は1行を書き換えて見せる */
export function newReassembler() {
    const lines = new Map();
    return new Reassembler({
        onStart: (sender, total) => {
            lines.set(sender, ui.logLiveLine(`[System]${sender} から大きなデータを受信しています (0/${total})`, "system"));
        },
        onProgress: (sender, got, total) => {
            const update = lines.get(sender);
            if (update) update(`[System]${sender} から大きなデータを受信しています (${got}/${total})`);
        },
        onDrop: (sender, reason) => {
            lines.delete(sender);
            ui.logSystem(`${sender} からの分割データを破棄しました (${reason})`);
        },
    });
}

export function handleIncoming(ctx, raw) {
    let data;
    try {
        data = JSON.parse(raw);
    } catch (_) {
        return;
    }

    if (data.auth === "OK") {
        ui.logSystem("認証が成功しました");
        return;
    }
    if (data.error || data.ERR) {
        ui.logError(String(data.error || data.ERR));
        return;
    }

    if (ctx.reassembler) ctx.reassembler.sweep();
    let msg = data.message;
    if (!msg) return;

    const sender = data.id != null ? data.id : "unknown";
    if (sender === ctx.fullId) return;

    if (msg.startsWith(CHUNK_PREFIX)) {
        if (!ctx.reassembler) return;
        msg = ctx.reassembler.feed(sender, msg);
        if (msg == null) return;
        ui.logSystem(`${sender} からのデータを受信しました`);
    }

    if (msg.startsWith("/user ")) {
        const targetUser = msg.slice("/user ".length).trim();
        if (targetUser === ctx.myName || targetUser === ctx.absoluteId || targetUser === ctx.fullId) {
            sendPayload(ctx, `/opfounduser ${sender}`);
        }
        return;
    }

    if (msg.startsWith("/opfounduser ")) {
        const requester = msg.slice("/opfounduser ".length).trim();
        if (ctx.fullId === requester) {
            ui.logSystem(`${sender} は現在オンラインです`);
        }
        return;
    }

    if (msg.trim() === "/opwho") {
        sendPayload(ctx, `/opwhohere ${sender}`);
        return;
    }

    if (msg.startsWith("/opwhohere ")) {
        const requester = msg.slice("/opwhohere ".length).trim();
        if (ctx.fullId === requester && ctx.whoReplies) {
            ctx.whoReplies.add(sender);
        }
        return;
    }

    if (msg.startsWith("/opsyncsave\n")) {
        ctx.save = splitOnce(msg, "\n")[1];
        // Python 版は無言で上書きするが、Web では何が起きたか分かるように出す
        ui.logSystem(`${sender} がファイルを共有しました (${ui.formatBytes(new Blob([ctx.save]).size)})。/show で表示できます`);
        return;
    }

    if (msg.startsWith("/opfiledm ")) {
        const parts = splitOnce(msg, "\n");
        const targetUser = parts[0].replaceAll("/opfiledm ", "").trim();
        if (targetUser === ctx.myName || targetUser === ctx.absoluteId || targetUser === ctx.fullId) {
            const content = parts.length > 1 ? parts[1] : "";
            ctx.save = content;
            ui.logLine(`[${sender} (最新のファイル)]:`, "system");
            ui.logArt(content);
        }
        return;
    }

    ui.logMessage(sender, msg);

    // 誰かが /show を投げてきて、自分がファイルを持っていれば送り返す
    if (msg.trim() === "/show" && ctx.save != null) {
        // 分割送信は時間がかかるので待たない (受信処理は止めない)
        sendChunked(ctx, `/opfiledm ${sender}\n${ctx.save}`);
    }
}
