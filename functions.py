import html
import math
import mimetypes
import shutil
import sys
import cv2
import time
import os
import re
import subprocess
import numpy as np

ASCII_CHARS_BLOCK = " ░▒▓█"
ASCII_CHARS_NORMAL = " .:-=+*#%@"
ASCII_CHARS_IMPACT = " .'`^\",:;Il!i><~+_-?][}{1)(|\\/tfjrxnuvczXYUJCLQ0OZmwqpdbkhao*#MW&8%B@$"

CHARS_BY_NAME = {
    "normal": ASCII_CHARS_NORMAL,
    "block": ASCII_CHARS_BLOCK,
    "impact": ASCII_CHARS_IMPACT,
}

# 生成に使った CHARS の識別子。アートの先頭に「目印 + ID文字」を付ける。
# どちらも幅ゼロの文字なので、表示されるアートの見た目は変わらない。
CHARS_ID_MARKER = "⁣"
_CHARS_ID_CHAR = {
    "normal": "​",
    "block": "‌",
    "impact": "‍",
}
# 3文字目 (任意): 明暗を反転して生成したことを表す。これも幅ゼロ (U+2060 WORD JOINER)。
# 古い2文字の識別子はそのまま読める。
CHARS_ID_REVERSAL = "⁠"
# 4文字目 (任意): 周りを枠線で囲んだことを表す (U+2062 INVISIBLE TIMES、幅ゼロ)。
# 画像に戻すときは、この印があれば枠線を取り除いてから戻す。
CHARS_ID_BORDER = "\u2062"
_CHARS_ID_RE = re.compile(CHARS_ID_MARKER + "[​‌‍]?" + CHARS_ID_REVERSAL + "?" + CHARS_ID_BORDER + "?")

# 枠線の文字。角は / \ を使い、左上・右下が /、右上・左下が \ になる
BORDER_CHARS = {"top_left": "/", "top_right": "\\", "bottom_left": "\\", "bottom_right": "/",
                "horizontal": "-", "vertical": "|"}

# 輪郭線に使う文字。勾配の向き (0〜180度) を4方向に丸めて選ぶ。
EDGE_CHARS = {"vertical": "|", "horizontal": "-", "slash": "/", "backslash": "\\"}


def chars_name(chars):
    for name, value in CHARS_BY_NAME.items():
        if value == chars:
            return name
    return None


def embed_chars_id(art, chars, reversal=False, border=False):
    """アートの先頭に、使った CHARS (と反転・枠線の有無) の識別子を付ける。"""
    name = chars_name(chars)
    if name is None:
        return art
    flags = (CHARS_ID_REVERSAL if reversal else "") + (CHARS_ID_BORDER if border else "")
    return CHARS_ID_MARKER + _CHARS_ID_CHAR[name] + flags + strip_chars_id(art)


def detect_reversal(text):
    """識別子に反転の印があれば True。"""
    i = text.find(CHARS_ID_MARKER)
    return i != -1 and text[i + 2:i + 3] == CHARS_ID_REVERSAL


def detect_border(text):
    """識別子に枠線の印があれば True。印は反転の印の後ろ (無ければ CHARS の ID の直後) にある。"""
    i = text.find(CHARS_ID_MARKER)
    return i != -1 and CHARS_ID_BORDER in text[i + 2:i + 4]


def add_border(art):
    """ASCII ART の周りを / - \\ | の枠線で囲む。カラーの色指定はそのまま残し、枠線は色を付けない。"""
    lines = art.split("\n")
    trailing = lines and lines[-1] == ""  # カラーは最後の行も改行で終わる
    if trailing:
        lines.pop()
    width = max((len(_ANSI_SPLIT_RE.sub("", line)) for line in lines), default=0)
    b = BORDER_CHARS
    out = [b["top_left"] + b["horizontal"] * width + b["top_right"]]
    for line in lines:
        pad = " " * (width - len(_ANSI_SPLIT_RE.sub("", line)))
        out.append(b["vertical"] + line + pad + b["vertical"])
    out.append(b["bottom_left"] + b["horizontal"] * width + b["bottom_right"])
    return "\n".join(out) + ("\n" if trailing else "")


def strip_border(lines):
    """add_border の逆。上下の行と、各行の左右の1文字を取り除く。"""
    if len(lines) < 2:
        return lines
    v = BORDER_CHARS["vertical"]
    return [line[1:-1] if line.startswith(v) and line.endswith(v) else line for line in lines[1:-1]]

def detect_chars(text):
    """識別子から CHARS を返す。識別子がなければ None。"""
    i = text.find(CHARS_ID_MARKER)
    if i == -1 or i + 1 >= len(text):
        return None
    for name, c in _CHARS_ID_CHAR.items():
        if text[i + 1] == c:
            return CHARS_BY_NAME[name]
    return None


def strip_chars_id(text):
    return _CHARS_ID_RE.sub("", text)


def user_choice():
    print("-------アスキーアート---------")
    print("1: 画像から白黒のASCII ARTを生成します")
    print("2: 画像からカラーのASCII ARTを生成します")
    print("3: gif画像をASCII ARTに変換し、再生または保存します")
    print("4: ASCII ARTをpng画像に変換します")
    print("5: Achexを使用してチャットします")
    print("6: BLEを使用してチャットします(インターネット不要)")
    print("7: Webカメラの映像をリアルタイムでASCII ARTに変換します")
    try:
        choice = int(input("選択: "))
        return choice
    except ValueError:
        print("エラー: 数字を入力してください")
        print("中止")
        sys.exit()

def is_image_path(path):
    """MIME または拡張子で画像かどうかを判定する。HEIC/HEIF は MIME が無い環境がある。"""
    mime_type, _ = mimetypes.guess_type(path)
    if mime_type and mime_type.startswith("image"):
        return True
    return os.path.splitext(path)[1].lower() in (".heic", ".heif")


def read_image(path):
    """cv2.imread の代わり。cv2 が対応していない HEIC/HEIF は pillow-heif で読む。"""
    img = cv2.imread(path)
    if img is not None:
        return img

    if os.path.splitext(path)[1].lower() not in (".heic", ".heif"):
        return None

    try:
        import pillow_heif
    except ImportError:
        print("エラー: HEICを読み込むには pillow-heif が必要です。")
        print("pip install -r requirements.txt を実行してください。")
        return None

    try:
        heif = pillow_heif.read_heif(path)
        arr = np.ascontiguousarray(np.asarray(heif))
    except Exception as e:
        print(f"エラー: HEICを読み込めませんでした。({e})")
        return None

    # cv2 と同じ BGR 並びに揃える
    if arr.ndim == 2:
        return cv2.cvtColor(arr, cv2.COLOR_GRAY2BGR)
    if arr.shape[2] == 4:
        return cv2.cvtColor(arr, cv2.COLOR_RGBA2BGR)
    return cv2.cvtColor(arr, cv2.COLOR_RGB2BGR)


def choose_file_gui(extension=None):
    """ファイル選択ダイアログを開き、選ばれたパスを返す。キャンセル時は空文字。
    extension を省略すると、種類を絞らずに全てのファイルを選べる。"""
    exts = [e.lstrip(".") for e in extension.split()] if extension else []

    # macOS は osascript でダイアログを出す。tkinter が無い Python でも動く。
    if sys.platform == "darwin":
        of_type = f' of type {{{", ".join(f'"{e}"' for e in exts)}}}' if exts else ""
        script = (
            f'POSIX path of (choose file with prompt "ファイルを選択"'
            f'{of_type} default location (POSIX file "{os.getcwd()}"))'
        )
        result = subprocess.run(["osascript", "-e", script], capture_output=True, text=True)
        return result.stdout.strip() if result.returncode == 0 else ""

    try:
        import tkinter
        from tkinter import filedialog
    except ImportError:
        print("エラー: この環境ではファイル選択ダイアログを開けません。")
        return ""
    root = tkinter.Tk()
    root.withdraw()
    filetypes = [("対応ファイル", " ".join(f"*.{e}" for e in exts))] if exts else [("全てのファイル", "*")]
    path = filedialog.askopenfilename(filetypes=filetypes, initialdir=os.getcwd())
    root.destroy()
    return path or ""


def gain_path(extension, sample):
    print("例) cat.jpeg")
    print(f"対応している拡張子: {extension}")
    print("何も入力せずEnterを押すと、Finderまたはexplorerからファイルを選択できます")
    if sample != "":
        print("サンプルを使用するには、sと入力してください")
    path = input("パス(変換したい画像): ").strip()
    if path == "":
        path = choose_file_gui(extension)
        if path == "":
            print("ファイルが選択されませんでした")
            print("生成中止")
            sys.exit()
        print(f"選択したファイル: {path}")
    elif path == "s":
        if sample == "":
            print("エラー: サンプルはありません。")
            sys.exit()
        print("サンプルを選択しました")
        path = "./" + sample
    return path


def read_factor():
    """補正係数を入力する。空 Enter ならデフォルト 0.55。"""
    print("補正係数はfloat(小数点を含む数字)である必要があります")
    raw = input("補正係数を入力してください(デフォルト=0.55): ").strip()
    if raw == "":
        return 0.55
    try:
        return float(raw)
    except ValueError:
        print("エラー: 小数点を含む数字を入力してください")
        print("生成中止")
        sys.exit()


def change_size_function(width, height):
    question = input("サイズを変更しますか?[y/n]: ")

    if question == "y" or question == "Y":
        try:
            new_width = math.ceil(int(input("横幅を入力: ")))
        except ValueError:
            print("エラー: 数字を入力してください")
            print("生成中止")
            sys.exit()
        factor = read_factor()
        new_height = math.ceil(height * (new_width / width) * factor)
    elif question == "n" or question == "N":
        factor = read_factor()
        new_width = width
        new_height = math.ceil(height * (new_width / width) * factor)
    else:
        print("エラー: y、又はnを選択してください")
        print("生成中止")
        sys.exit()

    return new_width, new_height


def ascii_chars_list():
    print("1: " + ASCII_CHARS_NORMAL)
    print("2: " + ASCII_CHARS_BLOCK)
    print("3: " + ASCII_CHARS_IMPACT)


def rgb_to_256(r, g, b):
    r_idx = round(r / 255 * 5)
    g_idx = round(g / 255 * 5)
    b_idx = round(b / 255 * 5)

    return 16 + (36 * r_idx) + (6 * g_idx) + b_idx


def gray_generator(chars, pixels, width):
    num_chars = len(chars)
    ascii_str = "".join([chars[pixel * num_chars // 256] for pixel in pixels])
    ascii_image = "\n".join(ascii_str[i:(i + width)] for i in range(0, len(ascii_str), width))
    return ascii_image


def rgb_generator(chars, pixels_rgb, pixels_gray, width):
    num_chars = len(chars)
    gen = []

    for i in range(len(pixels_gray)):
        brightness = pixels_gray[i]
        char = chars[brightness * num_chars // 256]
        r, g, b = pixels_rgb[i]

        color_code = rgb_to_256(r, g, b)
        colored_char = f"\033[38;5;{color_code}m{char}"

        gen.append(colored_char)
        if (i + 1) % width == 0:
            gen.append("\033[0m\n")

    return "".join(gen)


def apply_reversal(gray):
    """明暗を反転する。文字の選択に使う輝度だけを反転し、カラーの色には触れない。"""
    return 255 - gray


def apply_edges(grid, gray):
    """輪郭上の文字を、輪郭の向きに合わせて - | / \\ に置き換える。
    grid: 文字の2次元配列 (gray と同じ形)、gray: リサイズ後のグレースケール (uint8)。"""
    gray = np.ascontiguousarray(gray, dtype=np.uint8)
    edges = cv2.Canny(cv2.GaussianBlur(gray, (3, 3), 0), 50, 150) > 0
    if not edges.any():
        return grid
    gx = cv2.Sobel(gray, cv2.CV_32F, 1, 0, ksize=3)
    gy = cv2.Sobel(gray, cv2.CV_32F, 0, 1, ksize=3)
    # 勾配は輪郭と直角なので、勾配の角度から輪郭の向きを決める (y は下向き)
    angle = (np.degrees(np.arctan2(gy, gx)) + 180.0) % 180.0
    out = grid.copy()
    vertical = (angle < 22.5) | (angle >= 157.5)
    slash = (angle >= 22.5) & (angle < 67.5)
    horizontal = (angle >= 67.5) & (angle < 112.5)
    backslash = (angle >= 112.5) & (angle < 157.5)
    out[edges & vertical] = EDGE_CHARS["vertical"]
    out[edges & slash] = EDGE_CHARS["slash"]
    out[edges & horizontal] = EDGE_CHARS["horizontal"]
    out[edges & backslash] = EDGE_CHARS["backslash"]
    return out


def char_grid(chars, gray, reversal=False, edge=False):
    """リサイズ後のグレースケール画像から、文字の2次元配列を作る。"""
    lum = gray.astype(int)
    if reversal:
        lum = apply_reversal(lum)
    grid = np.array(list(chars), dtype=object)[lum * len(chars) // 256]
    if edge:
        grid = apply_edges(grid, gray)
    return grid


def render_art(chars, gray, rgb=None, reversal=False, edge=False):
    """リサイズ済みの画像を ASCII ART にする。
    rgb を渡すとカラー (rgb_generator と同じ形式)、渡さなければ白黒 (gray_generator と同じ形式)。"""
    grid = char_grid(chars, gray, reversal, edge)
    if rgb is None:
        return "\n".join("".join(row) for row in grid)
    gen = []
    for y, row in enumerate(grid):
        for x, char in enumerate(row):
            r, g, b = (int(v) for v in rgb[y, x])
            gen.append(f"\033[38;5;{rgb_to_256(r, g, b)}m{char}")
        gen.append("\033[0m\n")
    return "".join(gen)


def generate_art(img, width, height, chars, color, reversal=False, edge=False, border=False):
    """BGR の画像から識別子付きの ASCII ART を作る。メニュー1・2と CLI で共通。"""
    art = frame_to_ascii(img, width, height, chars, color, reversal, edge, border)
    return embed_chars_id(art, chars, reversal, border)


def ansi256_to_rgb(code):
    """rgb_to_256 の逆算。16 未満 (基本16色) は None。"""
    if code < 16:
        return None
    code -= 16
    r = int(((code // 36) / 5) * 255)
    g = int((((code % 36) // 6) / 5) * 255)
    b = int(((code % 6) / 5) * 255)
    return r, g, b


_ANSI_SPLIT_RE = re.compile(r'(\x1b\[[0-9;]*m)')
_ANSI_PARAMS_RE = re.compile(r'\x1b\[([0-9;]+)m')


def ansi_runs(line):
    """1行を (色, 文字列) の並びに分ける。色は (r, g, b) か None (色なし)。"""
    runs = []
    current = None
    for part in _ANSI_SPLIT_RE.split(line):
        if not part:
            continue
        if part.startswith('\x1b['):
            m = _ANSI_PARAMS_RE.match(part)
            if not m:
                continue
            codes = m.group(1).split(';')
            if len(codes) >= 3 and codes[0] == '38':
                if codes[1] == '5' and len(codes) == 3:
                    rgb = ansi256_to_rgb(int(codes[2]))
                    if rgb is not None:
                        current = rgb
                elif codes[1] == '2' and len(codes) == 5:
                    current = (int(codes[2]), int(codes[3]), int(codes[4]))
            elif codes[0] == '0':
                current = None
        elif runs and runs[-1][0] == current:
            runs[-1] = (current, runs[-1][1] + part)
        else:
            runs.append((current, part))
    return runs


def ascii_to_html(art):
    """ASCII ART を、色を保ったまま1枚の HTML にする。"""
    lines = strip_chars_id(art).split("\n")
    if lines and lines[-1] == "":
        lines.pop()
    body = []
    for line in lines:
        out = []
        for color, text in ansi_runs(line):
            text = html.escape(text, quote=False)
            if color is None:
                out.append(text)
            else:
                out.append('<span style="color:#%02x%02x%02x">%s</span>' % (*color, text))
        body.append("".join(out))
    return (
        "<!DOCTYPE html>\n<html lang=\"ja\">\n<head>\n<meta charset=\"utf-8\">\n"
        "<title>ASCII ART</title>\n<style>\n"
        "body { margin: 0; background: #000; color: #fff; }\n"
        "pre { margin: 0; padding: 16px; font-family: Menlo, Consolas, \"DejaVu Sans Mono\", monospace;"
        " font-size: 10px; line-height: 1.1; }\n"
        "</style>\n</head>\n<body>\n<pre>" + "\n".join(body) + "</pre>\n</body>\n</html>\n"
    )


def copy_to_clipboard(text):
    """クリップボードにコピーする。成功したら True。"""
    data = text.encode("utf-8")
    if sys.platform == "darwin":
        # pbcopy は LANG が UTF-8 でないと日本語や罫線を文字化けさせる
        env = dict(os.environ, LANG="en_US.UTF-8", LC_CTYPE="UTF-8")
        commands = [(["pbcopy"], env)]
    elif os.name == "nt":
        script = ("[Console]::InputEncoding=[Text.Encoding]::UTF8;"
                  "Set-Clipboard -Value ([Console]::In.ReadToEnd())")
        commands = [(["powershell", "-NoProfile", "-Command", script], None)]
    else:
        commands = [(["wl-copy"], None),
                    (["xclip", "-selection", "clipboard"], None),
                    (["xsel", "--clipboard", "--input"], None)]
    for cmd, env in commands:
        if shutil.which(cmd[0]) is None:
            continue
        try:
            if subprocess.run(cmd, input=data, env=env, timeout=10).returncode == 0:
                return True
        except (OSError, subprocess.SubprocessError):
            continue
    return False


OPTION_HELP = {
    "save": "生成したASCII ARTをgenerated-art.txtとして保存",
    "clipboard": "生成したASCII ARTをクリップボードに保存",
    "edge": "生成したASCII ARTに輪郭線を追加",
    "html": "生成したASCII ARTをHTMLとして保存",
    "reversal": "明暗を反転して生成",
    "border": "生成したASCII ARTの周りを枠線で囲む",
}


def parse_options(raw, allowed):
    """空白区切りのオプションを解釈する。戻り値は (使えるオプションの set, 知らないオプションの list)。"""
    opts, unknown = set(), []
    for token in raw.lower().split():
        if token in allowed:
            opts.add(token)
        elif token not in unknown:
            unknown.append(token)
    return opts, unknown


def read_options(allowed, example):
    """他のオプションを1行で入力させる。allowed は OPTION_HELP のキーの並び。"""
    print("他にオプションをつける場合は入力してください。(必要ない場合は空白でEnter)")
    print(f"例: {example}")
    for name in allowed:
        print(f"{name} ... {OPTION_HELP[name]}")
    opts, unknown = parse_options(input("選択: "), allowed)
    if unknown:
        print(f"エラー: {' '.join(unknown)} は使えないオプションのため無視します")
    return opts


def output_art(result, opts):
    """生成した ASCII ART を、オプションに合わせて保存・コピーする。"""
    if "save" in opts:
        with open("generated-art.txt", "w", encoding="utf-8") as f:
            f.write(result)
        print(f"{os.path.abspath('generated-art.txt')} として保存しました")
    if "html" in opts:
        with open("generated-art.html", "w", encoding="utf-8") as f:
            f.write(ascii_to_html(result))
        print(f"{os.path.abspath('generated-art.html')} として保存しました")
    if "clipboard" in opts:
        if copy_to_clipboard(result):
            print("クリップボードにコピーしました")
        else:
            print("エラー: クリップボードにコピーできませんでした")


def image_to_ascii(img, width, height, chars, color, opts):
    """メニュー1・2: 生成して表示し、オプションに合わせて出力する。"""
    result = generate_art(img, width, height, chars, color, reversal="reversal" in opts,
                          edge="edge" in opts, border="border" in opts)
    print(result)
    output_art(result, opts)


def select_chars():
    ascii_chars_list()
    choose = input("文字を選択: ")
    if choose == "1":
        return ASCII_CHARS_NORMAL
    elif choose == "2":
        return ASCII_CHARS_BLOCK
    elif choose == "3":
        return ASCII_CHARS_IMPACT
    print("エラー: 1、2、又は3を選択してください")
    print("デフォルトで1を選択します")
    return ASCII_CHARS_NORMAL


def read_gif_frame(cap, skip_frames):
    """1フレーム読み、続く skip_frames - 1 フレームを飛ばす。読めなければ None。"""
    ret, frame = cap.read()
    if not ret:
        return None
    for _ in range(skip_frames - 1):
        if not cap.grab():
            break
    return frame


def play_gif_ascii(cap, width, height, chars, color, opts, sleep_time, skip_frames=1):
    """メニュー3の play: ターミナルでループ再生する。Ctrl + C で止める。"""
    reversal, edge, border = "reversal" in opts, "edge" in opts, "border" in opts
    if border:
        height += 2  # 終了時のカーソル位置を枠線の分だけ下げる
    print("\n--- 3秒後に開始します。Ctrl + Cで中止します ---")
    time.sleep(3)
    os.system('cls' if os.name == 'nt' else 'clear')

    sys.stdout.write("\033[?25l")  # カーソルを隠す
    try:
        while True:
            frame = read_gif_frame(cap, skip_frames)
            if frame is None:
                cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
                continue

            sys.stdout.write('\033[H')
            sys.stdout.write(frame_to_ascii(frame, width, height - (2 if border else 0), chars, color,
                                            reversal, edge, border))
            sys.stdout.flush()
            time.sleep(sleep_time)

    except KeyboardInterrupt:
        sys.stdout.write(f"\033[0m\033[{height + 2}H")
        print("\n\nfinished")
    finally:
        sys.stdout.write("\033[0m\033[?25h")  # 色とカーソルを元に戻す
        sys.stdout.flush()
        cap.release()


# 文字を描くフォント。上から順に試し、どれも無ければ Pillow 内蔵のフォントを使う。
_GIF_FONTS = [
    "/System/Library/Fonts/Menlo.ttc",       # macOS
    "C:/Windows/Fonts/consola.ttf",          # Windows (Consolas)
    "DejaVuSansMono.ttf",                    # Linux
    "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
]


def _load_mono_font(size):
    from PIL import ImageFont
    for path in _GIF_FONTS:
        try:
            return ImageFont.truetype(path, size)
        except OSError:
            continue
    return ImageFont.load_default(size=size)


def art_to_image(art, font, cell_w, cell_h):
    """ASCII ART 1枚を、文字の形が見える画像 (黒背景) にする。白黒は白い文字で描く。"""
    from PIL import Image, ImageDraw
    lines = strip_chars_id(art).split("\n")
    if lines and lines[-1] == "":
        lines.pop()
    cols = max((len(_ANSI_SPLIT_RE.sub("", line)) for line in lines), default=0)
    img = Image.new("RGB", (max(1, math.ceil(cols * cell_w)), max(1, len(lines) * cell_h)), (0, 0, 0))
    draw = ImageDraw.Draw(img)
    for y, line in enumerate(lines):
        x = 0
        for color, text in ansi_runs(line):
            # 等幅フォントでも幅が揃わない文字があるので、1文字ずつ升目に置く
            fill = color or (255, 255, 255)
            for char in text:
                if char != " ":
                    draw.text((x * cell_w, y * cell_h), char, font=font, fill=fill)
                x += 1
    return img


def save_ascii_gif(cap, width, height, chars, color, opts, duration_ms, skip_frames=1,
                   path="generated-art.gif", font_size=12):
    """メニュー3の save: GIF を最初から最後まで1周変換し、文字を描いたアニメGIFとして保存する。"""
    try:
        from PIL import Image
    except ImportError:
        print("エラー: GIFを保存するには Pillow が必要です。")
        print("pip install -r requirements.txt を実行してください。")
        return None

    reversal, edge, border = "reversal" in opts, "edge" in opts, "border" in opts
    font = _load_mono_font(font_size)
    cell_w = max(1.0, font.getlength("M"))
    ascent, descent = font.getmetrics()
    cell_h = max(1, ascent + descent)

    total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    expected = math.ceil(total / skip_frames) if total > 0 else 0
    images = []
    try:
        while True:
            frame = read_gif_frame(cap, skip_frames)
            if frame is None:
                break
            art = frame_to_ascii(frame, width, height, chars, color, reversal, edge, border)
            img = art_to_image(art, font, cell_w, cell_h)
            # 文字の縁のぼかしで色数が増えるので、ディザなしで256色に落とす
            images.append(img.quantize(colors=256, dither=Image.Dither.NONE))
            progress = f"{len(images)}/{expected}" if expected else f"{len(images)}"
            sys.stdout.write(f"\r変換中... {progress}")
            sys.stdout.flush()
    finally:
        cap.release()
    print()

    if not images:
        print("エラー: フレームを読み込めませんでした")
        return None

    images[0].save(path, save_all=True, append_images=images[1:],
                   duration=max(20, int(round(duration_ms))), loop=0, disposal=2)
    print(f"{os.path.abspath(path)} として保存しました ({len(images)}フレーム)")
    return path


def fit_to_terminal(width, height):
    # 上書き描画(\033[H)はスクロールが起きると崩れるので、ターミナルに収まる大きさまで縮める
    try:
        size = os.get_terminal_size()
        max_width, max_height = size.columns, size.lines - 1
    except OSError:
        return width, height
    scale = min(1.0, max_width / width, max_height / height)
    if scale < 1.0:
        width = max(1, math.floor(width * scale))
        height = max(1, math.floor(height * scale))
    return width, height


def frame_to_ascii(frame, width, height, chars, color, reversal=False, edge=False, border=False):
    gray = cv2.resize(cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY), (width, height))
    rgb = cv2.resize(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB), (width, height)) if color else None
    art = render_art(chars, gray, rgb, reversal, edge)
    return add_border(art) if border else art


def camera_to_ascii(cap, width, height, chars, color, mirror=True, max_fps=20):
    print("\n--- 3秒後に開始します。Ctrl + Cで中止します ---")
    time.sleep(3)
    os.system('cls' if os.name == 'nt' else 'clear')

    # 起動直後の数フレームは真っ黒なことがあるので捨てる
    for _ in range(5):
        cap.read()

    frame_interval = 1.0 / max_fps
    failures = 0
    sys.stdout.write("\033[?25l")  # カーソルを隠す
    try:
        while True:
            start = time.monotonic()
            ret, frame = cap.read()
            if not ret:
                failures += 1
                if failures >= 10:
                    sys.stdout.write("\033[0m\033[2J\033[H")
                    print("エラー: カメラから映像を取得できません")
                    return
                time.sleep(0.1)
                continue
            failures = 0

            if mirror:
                frame = cv2.flip(frame, 1)

            sys.stdout.write("\033[H")
            sys.stdout.write(frame_to_ascii(frame, width, height, chars, color))
            sys.stdout.flush()

            elapsed = time.monotonic() - start
            if elapsed < frame_interval:
                time.sleep(frame_interval - elapsed)

    except KeyboardInterrupt:
        sys.stdout.write(f"\033[0m\033[{height + 2}H")
        print("\n\nfinished")
    finally:
        sys.stdout.write("\033[0m\033[?25h")  # 色とカーソルを元に戻す
        sys.stdout.flush()
        cap.release()


def ascii_to_image(path, chars=None):
    # chars: 識別子がないときに使う CHARS (None なら normal)
    if not os.path.exists(path):
        print(f"エラー: {path} は存在しません。")
        print("生成中止")
        sys.exit()

    with open(path, 'r', encoding='utf-8') as f:
        text = f.read()

    chars = detect_chars(text) or chars or ASCII_CHARS_NORMAL
    reversal = detect_reversal(text)
    lines = strip_chars_id(text).split('\n')
    if lines and lines[-1] == "":
        lines.pop()
    if detect_border(text):
        # 枠線は絵の一部ではないので、取り除いてから画像にする
        lines = strip_border(lines)

    if not lines:
        return

    def clean_text(text):
        return re.sub(r'\x1b\[[0-9;]*m', '', text)

    new_height = len(lines)
    new_width = max((len(clean_text(line)) for line in lines), default=0)

    if new_width == 0:
        return

    num_chars = len(chars)
    char_to_gray = {
        char: int((i / (num_chars - 1)) * 255) for i, char in enumerate(chars)
    }
    if reversal:
        # 反転して生成したアートは、明るさを元に戻してから画像にする
        char_to_gray = {char: 255 - v for char, v in char_to_gray.items()}
    img_array = np.zeros((new_height, new_width, 3), dtype=np.uint8)

    for y, line in enumerate(lines):
        x = 0
        for color, part in ansi_runs(line):
            # OpenCV は BGR 順
            current_color = None if color is None else (color[2], color[1], color[0])
            for char in part:
                if x < new_width:
                    gray_val = char_to_gray.get(char, 0)
                    if current_color is None:
                        img_array[y, x] = (gray_val, gray_val, gray_val)
                    else:
                        # 空白と最も暗い文字は、色が付いていても黒に落とす
                        if gray_val == 0:
                            img_array[y, x] = (0, 0, 0)
                        else:
                            img_array[y, x] = current_color
                    x += 1
    restored_height = int(new_height / 0.55)
    img_array = cv2.resize(img_array, (new_width, restored_height), interpolation=cv2.INTER_LINEAR)

    cv2.imwrite("Generated-photos.png", img_array)
    print(f"{os.path.abspath('Generated-photos.png')} として保存しました")
    print("この画像の比率は(横:縦)" + str(new_width) + ": " + str(restored_height))


def command_list(caps=None):
    # caps は chat_transport.ChatTransport。渡された場合は、その通信路で
    # 実際に使えるコマンドだけを出す。省略時は全部出す。
    print(f"\r[Helper]コマンドリスト")
    print(f"\r/cmd ... 全てのコマンドを表示します")
    print(f"\r/help ... ヘルプを表示します")
    if caps is None or caps.supports_files:
        print(f"\r/file <file> ... ファイルを送信します(テキストベースのファイルのみ、file省略時=Finderまたはexplorerから選択)")
        print(f"\r/show ... 最新のファイルの中身を表示します")
        print(f"\r/download <[raw/png]> ... 最新のファイルを　.txt(そのまま) もしくは　.png(写真に変換)して保存します")
    if caps is None or caps.supports_generate:
        print(f"\r/generate <path> <[gray/color]> <width> <factor> <[normal/block/impact]> ... すぐにASCII ARTを生成します(path省略時=Finderまたはexplolerから選択、factor省略時=0.55、文字省略時=normal)")
    if caps is None or caps.supports_user_lookup:
        print(f"\r/user <user_nameid> ... 相手がオンラインか確認します")
        print(f"\r/who ... 部屋にいる参加者を一覧表示します")
    print(f"\r/clear ... 画面を綺麗にします")
    print(f"\r/exit ... 会話を終了します")


def clear_screen():
    try:
        lines = os.get_terminal_size().lines
    except OSError:
        lines = 0
    if lines < 5:
        lines = 40
    print("\n" * lines, end="")
    print(f"\r[System]画面をクリアしました")


def help_list():
    print(f"\r[Helper]退出するには/exitと入力してください")
    print(f"\r[Helper]全てのコマンドを出力するには、/cmdと入力してください")
    print(f"\r[Helper]デフォルトの補正係数は0.55です。")
