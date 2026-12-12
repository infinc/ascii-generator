import math
import mimetypes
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
_CHARS_ID_RE = re.compile(CHARS_ID_MARKER + "[​‌‍]?")


def chars_name(chars):
    for name, value in CHARS_BY_NAME.items():
        if value == chars:
            return name
    return None


def embed_chars_id(art, chars):
    """アートの先頭に、使った CHARS の識別子を付ける。"""
    name = chars_name(chars)
    if name is None:
        return art
    return CHARS_ID_MARKER + _CHARS_ID_CHAR[name] + strip_chars_id(art)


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
    print("3: gif画像から白黒のASCII ARTに変換し再生します")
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


def save_ascii_art(result):
    opinion = input(".txtとしてASCII ARTを保存しますか?[y:n]: ")
    if opinion == "y" or opinion == "Y":
        with open("generated-art.txt", "w", encoding="utf-8") as f:
            f.write(result)
            print(f"{os.path.abspath('generated-art.txt')} として保存しました")
            sys.exit()
    else:
        return


def image_to_ascii_gray(gray, width, height):
    resized_image = cv2.resize(gray, (width, height))

    pixels = resized_image.flatten().astype(int)

    chars = select_chars()
    result = embed_chars_id(gray_generator(chars, pixels, width), chars)
    print(result)
    save_ascii_art(result)


def image_to_ascii_rgb(gray, rgb, width, height):
    resized_rgb = cv2.resize(rgb, (width, height))
    resized_gray = cv2.resize(gray, (width, height))

    pixels_rgb = resized_rgb.reshape(-1, 3).astype(int)
    pixels_gray = resized_gray.flatten().astype(int)

    chars = select_chars()
    result = embed_chars_id(rgb_generator(chars, pixels_rgb, pixels_gray, width), chars)
    print(result)
    save_ascii_art(result)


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


def gif_to_ascii_gray(width, height, cap, sleep_time):
    selected_chars = select_chars()

    print("\n--- 3秒後に開始します。Ctrl + Cで中止します ---")
    time.sleep(3)
    os.system('cls' if os.name == 'nt' else 'clear')

    try:
        while True:
            ret, frame = cap.read()

            if not ret:
                cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
                continue

            gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            resized_gray = cv2.resize(gray, (width, height))
            pixels = resized_gray.flatten().astype(int)

            ascii_image = gray_generator(selected_chars, pixels, width)

            sys.stdout.write('\033[H')
            sys.stdout.write(ascii_image)
            sys.stdout.flush()
            time.sleep(sleep_time)

    except KeyboardInterrupt:
        sys.stdout.write(f"\033[{height + 2}H")
        print("\n\nfinished")
    finally:
        cap.release()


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


def frame_to_ascii(frame, width, height, chars, color):
    gray = cv2.resize(cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY), (width, height))
    pixels_gray = gray.flatten().astype(int)
    if not color:
        return gray_generator(chars, pixels_gray, width)
    rgb = cv2.resize(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB), (width, height))
    pixels_rgb = rgb.reshape(-1, 3).astype(int)
    return rgb_generator(chars, pixels_rgb, pixels_gray, width)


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
    lines = strip_chars_id(text).split('\n')
    if lines and lines[-1] == "":
        lines.pop()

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
    img_array = np.zeros((new_height, new_width, 3), dtype=np.uint8)

    for y, line in enumerate(lines):
        parts = re.split(r'(\x1b\[[0-9;]*m)', line)
        current_color = None
        x = 0

        for part in parts:
            if not part:
                continue

            if part.startswith('\x1b['):
                m = re.match(r'\x1b\[([0-9;]+)m', part)
                if m:
                    codes = m.group(1).split(';')
                    if len(codes) >= 3 and codes[0] == '38':
                        if codes[1] == '5' and len(codes) == 3:
                            code = int(codes[2])
                            if code >= 16:
                                code -= 16
                                r = int(((code // 36) / 5) * 255)
                                g = int((((code % 36) // 6) / 5) * 255)
                                b = int(((code % 6) / 5) * 255)
                                current_color = (b, g, r)
                        elif codes[1] == '2' and len(codes) == 5:
                            r, g, b = int(codes[2]), int(codes[3]), int(codes[4])
                            current_color = (b, g, r)
                    elif codes[0] == '0':
                        current_color = None
            else:
                for char in part:
                    if x < new_width:
                        gray_val = char_to_gray.get(char, 0)
                        if current_color is None:
                            img_array[y, x] = (gray_val, gray_val, gray_val)
                        else:
                            if char == ' ' or gray_val == 0:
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
