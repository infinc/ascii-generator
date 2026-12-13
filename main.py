import argparse
import math
import mimetypes
import os
import ble_chat
import chat_functions
import functions
from functions import cv2
from functions import sys


def parse_cli_args(argv):
    parser = argparse.ArgumentParser(prog="main.py")
    parser.add_argument("path", nargs="?", default=None, help="変換する画像のパス(省略するとFinderまたはexplorerから選択)")
    mode_group = parser.add_mutually_exclusive_group(required=True)
    mode_group.add_argument("--color", action="store_true", help="カラーASCII ARTを生成")
    mode_group.add_argument("--gray", action="store_true", help="白黒ASCII ARTを生成")
    parser.add_argument("--factor", type=float, default=0.55, help="補正係数(デフォルト=0.55、指定なし=0.55)")
    parser.add_argument("--width", type=int, default=None, help="出力の横幅(指定なし=画像の横幅)")
    parser.add_argument("--save", action="store_true", help="生成したASCII ARTをgenerated-art.txtとして保存(指定なし=保存しない)")
    parser.add_argument("--reversal", action="store_true", help="明暗を反転して生成")
    parser.add_argument("--edge", action="store_true", help="生成したASCII ARTに輪郭線を追加")
    parser.add_argument("--html", action="store_true", help="生成したASCII ARTをgenerated-art.htmlとして保存")
    parser.add_argument("--clipboard", action="store_true", help="生成したASCII ARTをクリップボードにコピー")
    parser.add_argument("--border", action="store_true", help="生成したASCII ARTの周りを枠線で囲む")
    return parser.parse_args(argv)


def cli_options(args):
    """CLI の引数を、対話入力のオプションと同じ set にする。"""
    return {name for name in ("save", "reversal", "edge", "html", "clipboard", "border") if getattr(args, name)}


def run_cli(argv):
    args = parse_cli_args(argv)

    if args.path is None:
        args.path = functions.choose_file_gui(".jpg .jpeg .png .webp .heic")
        if args.path == "":
            print("ファイルが選択されませんでした")
            sys.exit(1)

    if not functions.is_image_path(args.path):
        print("エラー: 未対応のファイル、または拡張子の可能性があります。")
        sys.exit(1)

    img = functions.read_image(args.path)
    if img is None:
        print(f"エラー: {args.path} を読み込めませんでした。パスを確認してください。")
        sys.exit(1)

    if args.width is not None and args.width <= 0:
        print("エラー: --widthは1以上の整数で指定してください。")
        sys.exit(1)

    opts = cli_options(args)
    try:
        orig_height, orig_width = img.shape[:2]
        width = args.width if args.width is not None else orig_width
        new_height = math.ceil(orig_height * (width / orig_width) * args.factor)
        result = functions.generate_art(img, width, new_height, functions.ASCII_CHARS_NORMAL, args.color,
                                        reversal="reversal" in opts, edge="edge" in opts,
                                        border="border" in opts)
    except Exception as e:
        print(f"エラー: {e}")
        sys.exit(1)

    print(result)
    functions.output_art(result, opts)


# メニュー1・2 で入力できるオプション
IMAGE_OPTIONS = ("save", "clipboard", "edge", "html", "reversal", "border")
# メニュー3 で入力できるオプション (保存先は play / save で別に聞く)
GIF_OPTIONS = ("edge", "reversal", "border")


def image_menu(color):
    """メニュー1 (白黒) と 2 (カラー)。"""
    path = functions.gain_path(".jpg .jpeg .png .webp .heic", "sample.jpg")
    if not functions.is_image_path(path):
        print("エラー: 未対応のファイル、または拡張子の可能性があります。")
        print("生成中止")
        sys.exit()
    img = functions.read_image(path)
    if img is None:
        print(f"エラー: {path} を読み込めませんでした。パスを確認してください。")
        print("生成中止")
        sys.exit()
    height, width = img.shape[:2]
    print("この画像の比率は(横:縦)" + str(width) + ":" + str(height))
    width, height = functions.change_size_function(width, height)
    chars = functions.select_chars()
    opts = functions.read_options(IMAGE_OPTIONS, "save clipboard edge")
    functions.image_to_ascii(img, width, height, chars, color, opts)
    print("生成成功")


if len(sys.argv) > 1:
    run_cli(sys.argv[1:])
else:
    # ビルド版をFinderからダブルクリックするとカレントディレクトリがホームになるので、
    # 実行ファイルのあるフォルダに移動して、そこに保存されるようにする
    if getattr(sys, "frozen", False):
        os.chdir(os.path.dirname(sys.executable))

    match functions.user_choice():
        case 1:
            image_menu(color=False)

        case 2:
            image_menu(color=True)

        case 3:
            path = functions.gain_path(".gif", "")
            mime_type, _ = mimetypes.guess_type(path)
            if mime_type and (mime_type.startswith('video') or 'gif' in mime_type):
                cap = cv2.VideoCapture(path)
                if not cap.isOpened():
                    print("gif画像を読み込めません")
                    print("生成中止")
                    sys.exit()

                width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
                height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
                fps = cap.get(cv2.CAP_PROP_FPS)
                print("この画像の比率は(横:縦)" + str(width) + ": " + str(height))
                print("FPS(フレームレート): " + str(int(fps)))
                width, height = functions.change_size_function(width, height)
                try:
                    skip_frames = int(input("何フレームスキップしますか?(normal=1 or 2): "))
                    if skip_frames < 1:
                        print("エラー: 1以上の整数を入力してください。0は指定できません。")
                        print("生成中止")
                        sys.exit()
                except ValueError:
                    print("エラー: 数字を入力してください")
                    print("生成中止")
                    sys.exit()
                sleep_time = (1.0 / fps) * skip_frames if fps > 0 else 0.05

                mode = input("1: 白黒 / 2: カラー を選択: ").strip()
                if mode not in ("1", "2"):
                    print("エラー: 1、又は2を選択してください")
                    print("デフォルトで1を選択します")
                    mode = "1"
                chars = functions.select_chars()

                action = input("動画を再生しますか？それとも保存しますか？[play:save]: ").strip().lower()
                if action not in ("play", "save"):
                    print("エラー: play、又はsaveを入力してください")
                    print("生成中止")
                    sys.exit()
                opts = functions.read_options(GIF_OPTIONS, "edge reversal")

                if action == "play":
                    functions.play_gif_ascii(cap, width, height, chars, mode == "2", opts,
                                             sleep_time, skip_frames)
                else:
                    if functions.save_ascii_gif(cap, width, height, chars, mode == "2", opts,
                                                sleep_time * 1000, skip_frames) is None:
                        print("生成中止")
                        sys.exit()
                print("生成成功")
            else:
                print("エラー: 未対応のファイル、または拡張子の可能性があります。")
                sys.exit()

        case 4:
            path = functions.gain_path(".txt", "grayASCII.txt")
            mime_type, _ = mimetypes.guess_type(path)
            if mime_type == 'text/plain':
                try:
                    with open(path, 'r', encoding='utf-8') as f:
                        detected = functions.detect_chars(f.read())
                except (OSError, UnicodeDecodeError):
                    detected = None
                if detected is not None:
                    print(f"識別子から {functions.chars_name(detected)} を検出しました")
                    functions.ascii_to_image(path, detected)
                    sys.exit()
                functions.ascii_chars_list()
                print("画像に変換するには、生成に使用された文字の種類を選ぶ必要があります")
                choose = input("文字を選んでください: ")
                if choose == "1":
                    selected_chars = functions.ASCII_CHARS_NORMAL
                elif choose == "2":
                    selected_chars = functions.ASCII_CHARS_BLOCK
                elif choose == "3":
                    selected_chars = functions.ASCII_CHARS_IMPACT
                else:
                    print("エラー: 1、2、又は3を選んでください。")
                    print("生成中止")
                    sys.exit()
                functions.ascii_to_image(path, selected_chars)

            else:
                print("エラー: 未対応のファイル、または拡張子の可能性があります。")
                sys.exit()

        case 5:
            chat_functions.start()

        case 6:
            ble_chat.start()

        case 7:
            raw = input("カメラ番号を入力(省略時=0): ").strip()
            try:
                camera_index = int(raw) if raw else 0
            except ValueError:
                print("エラー: 数字を入力してください")
                print("生成中止")
                sys.exit()
            cap = cv2.VideoCapture(camera_index)
            if not cap.isOpened():
                print("エラー: カメラを開けません(macOSでは実行元アプリのカメラ利用許可を確認してください)")
                print("生成中止")
                sys.exit()

            width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
            height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
            if width <= 0 or height <= 0:
                width, height = 640, 480
            print("この映像の比率は(横:縦)" + str(width) + ": " + str(height))
            width, height = functions.change_size_function(width, height)
            width, height = functions.fit_to_terminal(width, height)
            print(f"表示サイズ(横:縦) {width}: {height}")

            mode = input("1: 白黒 / 2: カラー を選択: ").strip()
            if mode not in ("1", "2"):
                print("エラー: 1、又は2を選択してください")
                print("デフォルトで1を選択します")
                mode = "1"
            mirror = input("左右反転しますか?[y/n](省略時=y): ").strip().lower() != "n"
            chars = functions.select_chars()
            functions.camera_to_ascii(cap, width, height, chars, color=(mode == "2"), mirror=mirror)

        case _:
            print("エラー: 1、2、3、4、5、6、又は7を選んでください")
            print("中止")
            sys.exit()
