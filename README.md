# ASCII ART GENERATOR
画像とアスキーアートの変換に特化したツールです。加えて、パブリックなWebSocketサービスである`achex`を使用してチャットすることもできます。

webサイトはこちら -> **https://chat.infinc.net**

---

## 使用例

元画像 `sample.jpg`

<img width="189" height="252" alt="Image" src="https://github.com/user-attachments/assets/a900b6e8-18e2-4451-a744-b1c53ced8c92" />

`sample.jpg`を補正係数0.55、横幅100で白黒アスキーアートに変換した`grayASCII.txt`のスクリーンショット

<img width="304.5" height="410" alt="Image" src="https://github.com/user-attachments/assets/07ee0e2d-b1b7-4059-88e0-8d6552315b37" />

`sample.jpg`を補正係数0.55、横幅100でカラーアスキーアートに変換し、その後画像に再変換した画像 `colorConvert.png`

<img width="100" height="134" alt="Image" src="https://github.com/user-attachments/assets/c9cedeb7-227e-4fba-9ead-95a638362cbb" />

通常の対話での生成例

<img width="400" height="250" alt="sample" src="https://github.com/user-attachments/assets/cedd4598-7e18-4538-aa7d-208fdac707cc" />

コマンドライン引数を用いた生成例

<img width="400" height="250" alt="commandline" src="https://github.com/user-attachments/assets/3f66be7a-5532-4436-8d6b-3d1beeecbd0b" />

achexを用いたチャットの画面

<img width="400" height="250" alt="chat" src="https://github.com/user-attachments/assets/9bf8803f-9c76-4d78-87ea-4b7b7f47c38e" />

---

## 利用方法

プログラムを起動する手順をご説明します。

1. python 3.10以降をダウンロードします。
2. venv仮想環境を作成します。
```bash
python -m venv venv 
```
3. 仮想環境をactivateします。
```bash
source venv/bin/activate #Mac, Linux
venv\Scripts\activate.bat #cmd.exe
```
4. requirements.txtを使用して必要なパッケージをインストールします。
```bash
pip install -r requirements.txt
```
5. main.pyを起動します。
```bash
python main.py
```

(追記) venv仮想環境を終了するにはdeactivateを実行します。
```bash
deactivate
```

---

## 各項目の概要
### 1. 画像から白黒のASCII ARTを生成
- 画像ファイル（JPG, JPEG, PNG, WEBP, HEIC）を読み込み、白黒のアスキーアートを生成・表示します。
- パス・サイズ・文字の濃淡（文字セット）は今まで通り1つずつ聞かれます。そのあと、残りの設定を**オプションとして1行でまとめて**入力します（何も付けない場合は空白のままEnter）。

```
他にオプションをつける場合は入力してください。(必要ない場合は空白でEnter)
例: save clipboard edge
save ... 生成したASCII ARTをgenerated-art.txtとして保存
clipboard ... 生成したASCII ARTをクリップボードに保存
edge ... 生成したASCII ARTに輪郭線を追加
html ... 生成したASCII ARTをHTMLとして保存
reversal ... 明暗を反転して生成
border ... 生成したASCII ARTの周りを枠線で囲む
選択:
```

| オプション | 内容 |
| --- | --- |
| `save` | `generated-art.txt` として保存します（以前の「.txtとしてASCII ARTを保存しますか?[y:n]」の代わり） |
| `clipboard` | クリップボードにコピーします。カラーは色のエスケープシーケンスごとコピーされるので、ターミナルや `.txt` に貼れば色付きのまま使えます |
| `edge` | 輪郭を検出し、輪郭の向きに合わせて `-` `\|` `/` `\` の線を描き足します |
| `html` | 色を保ったまま `generated-art.html` として保存します。ブラウザで開くとターミナルと同じ見た目で表示されます |
| `reversal` | 明暗を反転します。白い背景のターミナルや印刷向けです。カラーの場合も色はそのままで、文字の濃さだけが反転します |
| `border` | 生成したASCII ARTの周りを `\|` `-` `/` `\` の枠線で囲みます。表示・`save`・`html`・`clipboard` のすべてに枠線が付きます（枠線には色を付けません） |

- 知らないオプションは「使えないオプションのため無視します」と表示して読み飛ばします。
- クリップボードは macOS では `pbcopy`、Windows では PowerShell の `Set-Clipboard`、Linux では `wl-copy` / `xclip` / `xsel` を使います（追加のインストールは不要ですが、Linux ではどれか1つが必要です）。

### 2. 画像からカラーのASCII ARTを生成
- 画像ファイル（JPG, JPEG, PNG, WEBP, HEIC）をカラーのアスキーアートに変換します。
- RGBで色を表現し、色の付いたアスキーアートを表示できます。テキストファイルとしても保存でき、保存したファイルは文字を判別できませんが、画像に再変換できます。
- オプションの入力は1番と同じです。

### 3. gif画像をASCII ARTに変換し、再生または保存
- GIF動画ファイルを読み込み、アスキーアートとしてターミナルで再生するか、アニメGIFとして保存します。
- パス → サイズ → スキップするフレーム数 → 白黒/カラー → 文字セット → `play` / `save` → オプション（`edge` `reversal` `border`）の順に入力します。`border` を付けると、再生中の各フレームと保存したGIFの各フレームが枠線で囲まれます。
- `play` … ターミナル上でループ再生します。停止するには `Ctrl + C` を押します。
- `save` … GIFを最初から最後まで1周変換し、各フレームのアスキーアートを**文字の形が見える画像**として描いたアニメGIF（`generated-art.gif`）を保存します。黒い背景に、白黒は白、カラーは元の色で文字を描きます。フォントは Menlo（macOS）、Consolas（Windows）、DejaVu Sans Mono（Linux）の順に探します。
- 「スキップするフレーム数」で指定した枚数ごとに、実際にはフレームを1枚だけ使います（2なら1枚おき）。表示間隔もその分長くするので、再生速度は元のGIFと同じまま、描画の量が減ります。

### 4. ASCII ARTをpng画像に変換
- アスキーアートのテキストファイル（`.txt`）を読み込み、カラーのPNG画像（`Generated-photos.png`）として復元します。
- 生成時に使用された文字セット（Normal, Block, Impact）に合わせて復元します。

### 5. Achexを使用してチャット
- WebSocketを利用したチャットルームに参加し、他のユーザーとメッセージやファイルをやり取りできます。
- 自分の名前、ルーム名、ルームのパスワードを設定して入室します。
- 最初に参加する人はルーム名とパスワードを何にしてもかまいませんが、ほかの人がその部屋に参加するときは、同じルーム名とパスワードを入力してください。
- チャット中に `/generate` コマンドで即座にアスキーアートを生成・共有したり、`/file` コマンドでテキストファイルを送信したり、`/download` で相手が共有したファイルを保存したりできます。
- `/clear` と入力すると画面がスクロールし、それまでの表示を流して綺麗にできます。流れるのは自分の画面だけで、他の参加者には影響しません。
- 利用できるコマンドの一覧はチャット内で `/cmd` と入力すると確認できます。

### 6. BLEを使用してチャット（インターネット不要）
- Bluetooth Low Energy だけで近くの端末とチャットします。インターネットにもサーバーにも一切接続しません。
- 5番と同じように名前・ルーム名・パスワードを入力したあと、`make` / `join` / `leave` を選びます。
  - `make` … この端末が部屋のホストになります（Bluetooth の Peripheral としてアドバタイズし、5番の Achex サーバーの役割を肩代わりします）
  - `join` … 既にある部屋を探して参加します（Central として接続します）
  - `leave` … 何もせずに終了します
- **ルーム名とパスワードが両方一致した相手としか繋がりません。** この2つから Service UUID を導出しているため、値が違うホストはそもそも検索候補に上がりません。接続後にも HMAC で確認します。
- パスワードを間違えた場合は「認証に失敗」ではなく **「部屋が見つかりませんでした」** になります（探している UUID 自体が変わるため）。
- 同時に参加できるのは**ホストを除いて4人まで**です。Bluetooth コントローラが同時に受けられる接続数に限りがあるため、5人目は「部屋が満員です」と断ります。
- 届く距離はおおよそ **5〜15m** です。壁を挟むと大きく短くなります。
- **`/file` `/show` `/download` `/generate` は使えません。** BLE は1回に送れるデータ量が非常に小さく（20〜182バイト）、ASCII ART の転送には向かないためです。入力すると「BLEでは未対応です」と表示され、`/cmd` の一覧にも出ません。使えるのは通常の発言と `/user` `/who` `/cmd` `/help` `/clear` `/exit` です。
- 切断された場合の扱いは5番と同じで、`connect` と入力すると同じIDのまま再接続できます。

> [!IMPORTANT]
> **macOS では実行元のアプリに Bluetooth の利用許可が必要です。**
> macOS は、Info.plist に `NSBluetoothAlwaysUsageDescription` を持たないアプリが Bluetooth に触れると、**許可ダイアログを出さずにプロセスを強制終了**します（クラッシュログに `TCC_CRASHING_DUE_TO_PRIVACY_VIOLATION` と記録されます）。
> PyCharm はこのキーを持っているので、**PyCharm から実行すれば動作します**（初回に許可ダイアログが出ます）。
> 一方 **Terminal.app はこのキーを持たないため、`python main.py` を直接実行すると6番で強制終了します**。この場合は PyCharm から実行してください。

### 7. Webカメラの映像をリアルタイムでASCII ARTに変換
- Webカメラの映像をその場でアスキーアートに変換し、ターミナル上に流し続けます。
- カメラ番号（省略時は0）、サイズ、白黒/カラー、左右反転（省略時はする）、文字セットを選ぶと開始します。停止するには `Ctrl + C` を押します。
- 表示がターミナルからはみ出すと描画が崩れるため、ターミナルに収まる大きさまで自動で縮小します。
- カラーは描画が重いので、横幅を小さめ（60〜100程度）にするのがおすすめです。

> [!NOTE]
> **macOS では実行元のアプリにカメラの利用許可が必要です。** 6番の Bluetooth と同じく、PyCharm やターミナルなど実行元のアプリに許可がないとカメラを開けません（または真っ黒な映像になります）。「システム設定 > プライバシーとセキュリティ > カメラ」を確認してください。

---

<img width="523" height="535" alt="image" src="https://github.com/user-attachments/assets/b029acef-9d88-4822-ad5f-a1f4c9b1d752" />

## 技術的な仕組み・工夫した点

### 輝度から文字へのマッピング

グレースケール化した各ピクセルの明るさ (0〜255) を、薄い順に並べた文字セットのどれかに割り当てています ([`functions.py`](functions.py) の `gray_generator`)。

```python
ascii_str = "".join([chars[pixel * num_chars // 256] for pixel in pixels])
```

255ではなく **256で割っている**のがポイントです。`pixel * num_chars // 256` にすると、0〜255 の256段階が文字数で均等に分割され、`pixel = 255` のときだけ添字がはみ出すことへの例外処理が要らなくなります。文字セットの長さが 5文字でも 70文字でも、同じ1行で正しく割り当てられます。

### 3種類の文字セット

同じ画像でも、使う文字によって仕上がりが変わります。用途に合わせて3つ用意しました。

| セット | 文字 | 特徴 |
| --- | --- | --- |
| Normal | `` .:-=+*#%@`` (10段階) | 汎用。階調と読みやすさのバランスが良い |
| Block | `` ░▒▓█`` (5段階) | 塗りつぶし文字なので、離れて見たときに写真らしく見える |
| Impact | `` .'`^",:;Il!i…`` (70段階) | 階調が細かく、大きいサイズで細部が出る |

### 縦横比の補正 (補正係数 0.55)

ターミナルの文字は**正方形ではなく縦長**です。そのため画像の縦横比のまま1ピクセル=1文字に変換すると、出力されたアスキーアートは縦に間延びして見えます。

そこで高さにだけ補正係数を掛けています ([`functions.py`](functions.py) の `change_size_function`)。

```python
new_height = math.ceil(height * (new_width / width) * factor)  # factor = 0.55
```

0.55 は「文字の横幅 : 高さ ≒ 1 : 1.8」に相当する値で、多くの等幅フォントで見た目が元画像に近くなります。フォントによって最適値が変わるため、対話入力でもコマンドライン引数 (`--factor`) でも変更できるようにしてあります。

### カラー出力 (ANSI エスケープシーケンス)

カラー変換では文字の前に色指定のエスケープシーケンスを差し込んでいます ([`functions.py`](functions.py) の `rgb_generator`)。

```python
colored_char = f"\033[38;5;{color_code}m{char}"
```

色番号は RGB から 256色パレット (6×6×6 のカラーキューブ) へ落とし込んで求めます ([`functions.py`](functions.py) の `rgb_to_256`)。

```python
r_idx = round(r / 255 * 5)   # 0〜5 の6段階に量子化
g_idx = round(g / 255 * 5)
b_idx = round(b / 255 * 5)
return 16 + (36 * r_idx) + (6 * g_idx) + b_idx
```

各色を6段階に落とし、`16 + 36r + 6g + b` で 16〜231 の番号に変換しています (例: 純粋な赤 `(255, 0, 0)` は `196` 番)。24bitのトゥルーカラー (`\033[38;2;R;G;B`) より色数は少なくなりますが、**256色は対応しているターミナルが多く、古い環境や Windows のコンソールでも同じ見た目になります**。行末には `\033[0m` を入れて色をリセットし、色が次の行へ漏れないようにしています。

### ASCII ART → PNG の逆変換

「画像 → アスキーアート」の逆にあたる「アスキーアート → 画像」の変換を行うのが [`functions.py`](functions.py) の `ascii_to_image` です。テキストファイルを読み込み、**1文字を1ピクセル**として画像を組み立て直します。

難しいのは、カラーのアスキーアートには文字と色情報 (エスケープシーケンス) が混ざっている点です。単純に1文字ずつ読むと `\033[38;5;196m` の `3` や `8` まで絵の一部として扱ってしまいます。そこで、**正規表現の分割にキャプチャグループを使い、区切り文字自体も結果に残す**ようにしました。

```python
parts = re.split(r'(\x1b\[[0-9;]*m)', line)
```

こうすると1行が「文字の塊」と「エスケープシーケンス」に交互に分かれるので、あとは現在の色を保持しながら左から処理するだけで済みます。

- **エスケープシーケンスの塊** → 色を解析して現在の色を更新する
  - `38;5;N` … 256色。`N - 16` を `36 / 6 / 1` で割り戻して RGB に復元する (`rgb_to_256` の逆算)
  - `38;2;R;G;B` … トゥルーカラー。そのまま RGB として読む
  - `0` … 色のリセット。以降は白黒として扱う
- **文字の塊** → 1文字ずつピクセルに変換する
  - 文字セットの並び順から明るさを逆算する (`char_to_gray`)
  - 色が付いていればその色を、白黒ならグレー値を書き込む
  - 空白文字と最も暗い文字は、色が付いていても黒に落とす (背景が滲まないようにするため)

```python
char_to_gray = {char: int((i / (num_chars - 1)) * 255) for i, char in enumerate(chars)}
```

さらに2点、実際に動かして分かった落とし穴に対応しています。

1. OpenCV は BGR 順なので、解析した `(r, g, b)` をそのまま入れると赤と青が入れ替わります。そのため `(b, g, r)` の順で格納しています。
2. 生成時に高さへ 0.55 を掛けているため、そのまま画像化すると横に潰れます。最後に `height / 0.55` へ引き伸ばして、元の縦横比に戻しています。

```python
restored_height = int(new_height / 0.55)
img_array = cv2.resize(img_array, (new_width, restored_height), interpolation=cv2.INTER_LINEAR)
```

生成時に1文字へ丸めた情報は戻らないため、これは完全な復元ではなく「アスキーアートの見た目をそのまま画像にしたもの」です。それでも、色付きのアスキーアートを受け取った相手が、チャット中に `/download png` と打つだけで画像として保存できます。

### 文字セットの識別子 (幅ゼロの文字)

逆変換では、生成に使った文字セットが分からないと明るさを正しく戻せません。たとえば block で作ったアートを normal で戻すと、`░▒▓█` はどれも normal に含まれない文字なので、全部が黒になります。以前はメニュー4で毎回選ばせ、`/download png` は normal に決め打ちしていました。

そこで、メニュー1・2、CLI、`/generate`（Python版・Web版とも）で作るアートの先頭に、**使った文字セットを表す識別子**を埋め込んでいます ([`functions.py`](functions.py) の `embed_chars_id` / `detect_chars` / `detect_reversal`、Web版は [`ascii.js`](web/public/js/ascii.js) に同じものを移植)。識別子は2〜4文字で、どれも表示幅がゼロの Unicode 文字です。

| 位置 | 文字 | 意味 |
| --- | --- | --- |
| 1文字目 | `U+2063` (INVISIBLE SEPARATOR) | 識別子の目印 |
| 2文字目 | `U+200B` / `U+200C` / `U+200D` | normal / block / impact |
| 3文字目 (任意) | `U+2060` (WORD JOINER) | `reversal` で明暗を反転して生成した |
| 最後 (任意) | `U+2062` (INVISIBLE TIMES) | `border` で周りを枠線で囲んだ (反転していなければ3文字目に来ます) |

反転したアートをそのまま戻すと、明るい所と暗い所が逆の画像になってしまいます。反転の印があれば、メニュー4と `/download png` は明るさを反転し直してから画像にします。同じように、枠線の印があれば上下の行と各行の左右1文字（枠線）を取り除いてから画像にするので、枠線が絵に混ざりません（Web版の `/download png` も同じです）。3文字目以降がない以前の識別子もそのまま読めます。`edge` の輪郭線には印を付けていません（戻した画像に線が濃淡として少し残るだけで、絵は崩れないためです）。

```python
CHARS_ID_MARKER = "⁣"
_CHARS_ID_CHAR = {"normal": "​", "block": "‌", "impact": "‍"}
```

この方法にしたのは次の理由からです。

- 幅ゼロの文字はターミナルに表示されず列もずれないので、アートの見た目が変わりません。
- ただの UTF-8 文字なので送信と保存で消えず、チャットの分割送信もそのまま通ります。`/download raw` は ANSI エスケープシーケンスしか消さないので、保存した `.txt` にも残り、あとからメニュー4で読めます。ANSI のエスケープシーケンスに情報を入れる方法では、`raw` で保存した時点で消えてしまいます。
- 識別子がなければ、メニュー4は今まで通り文字を選ばせ、`/download png` は normal で戻すので、古いファイルとも共存できます。以前のバージョンの Web版で生成したアートも同じ扱いになります。

`ascii_to_image` は、横幅を測る前に識別子を取り除きます。取り除かないと、幅ゼロの文字も1文字として数えられ、画像が1列ずれてしまいます。

### チャットのルームID設計

Achex には「部屋」という機能がなく、**宛先IDを指定してメッセージを送る**仕組みしかありません。そこで、部屋名とパスワードをつないで SHA-256 でハッシュ化し、**その結果そのものを宛先ID として使っています** ([`chat_functions.py`](chat_functions.py) の `connect_and_run`)。

```python
secret_key = f"{room_name}::{room_password}"
real_room_id = hashlib.sha256(secret_key.encode()).hexdigest()
```

これによって、サーバー側に部屋の管理機能が無くても次の性質が得られます。

- 同じ部屋名とパスワードを知っている人だけが、同じ宛先IDに行き着きます。部屋名だけ知られても、パスワードが違えば別のIDになるので合流できません。
- パスワードそのものはネットワークに流れません。送信されるのはハッシュ値だけです。
- 部屋を作る操作が要りません。最初の人が好きな部屋名とパスワードを決めれば、その時点で部屋が存在することになります。

ただしハッシュ値は**通信の秘匿には関与しない**（宛先を隠す仕組みではない）ので、後述の「WebSocket`Achex`に関する注意点」に書いたとおり、機密情報は送らないでください。

また、同じ部屋に入れた参加者同士は信頼できる相手とみなされます。`/opsyncsave` などで共有バッファを上書きできるため、**部屋に入れた人は全員、最新の共有ファイルを差し替えられます**。

参加者のIDは `secrets.choice` で作る5文字+5文字のランダムな文字列です ([`chat_functions.py`](chat_functions.py) の `generate_absolute_id`)。同じユーザーネームの人が複数いても区別でき、**接続が切れて `connect` で再接続したときも同じIDを引き継ぐ**ので、他の参加者からは同じ人物として見えます。

### Web版の変換処理

Web版 (`web/`) は Python版のサーバーを介さず、**変換処理をブラウザ上で実装し直しています**。同じ部屋で会話するために、次の処理を JavaScript 側でも一致させる必要がありました。

- ルームIDの SHA-256 (`crypto.subtle.digest`): 1バイトでも違うと別の部屋になってしまう
- 参加者IDのランダム生成: `secrets.choice` と同じく偏りが出ないよう、棄却サンプリングで実装
- グレースケール化とリサイズ: cv2 が使えないため自前で実装し、`INTER_LINEAR_EXACT` とビット単位で一致することを確認

結果として、同じ画像・同じ設定なら Python版とWeb版で**ほぼ同一のアスキーアート**が得られます (差異の詳細は「[生成結果の差](#生成結果の差)」を参照)。

---

## コマンドライン引数を用いた生成
このプログラムはコマンドライン引数による生成に対応しています。なお、`python main.py`だけで起動すれば、従来通り対話型の生成も使用できます。

コマンドライン引数で行えるのは、白黒又はカラーのASCII ARTの生成だけです。画像への変換やGIFの再生、Websocketでのチャットは`python main.py`から行ってください。
```bash
python main.py [-h] (--color | --gray) [--factor FACTOR] [--width WIDTH] [--save] [--reversal] [--edge] [--html] [--clipboard] [--border] path
```

**【必須の値】**

path &nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;変換する画像のパス (JPG, JPEG, PNG, WEBP, HEIC)<br>

**【どちらかが必要な値】**

--color&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;カラーASCII ARTを生成<br>
--gray&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;白黒ASCII ARTを生成<br>

**【オプションの値】**

  -h, --help&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;ヘルプを表示します<br>
  --factor FACTOR&nbsp;&nbsp;&nbsp;&nbsp;補正係数(デフォルト=0.55、指定なし=0.55)<br>
  --width WIDTH&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;出力の横幅(指定なし=画像の横幅)<br>
  --save&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;生成したASCII ARTをgenerated-art.txtとして保存(指定なし=保存しない)<br>
  --reversal&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;明暗を反転して生成<br>
  --edge&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;輪郭線を追加<br>
  --html&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;generated-art.html として保存<br>
  --clipboard&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;クリップボードにコピー<br>
  --border&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;周りを枠線で囲む

CLI で作ったアートにも文字セット (normal) の識別子が入ります。

---

## コマンド一覧

チャット中（`python main.py` のメニュー5 / Web版）で使えるコマンドです。チャット中に `/cmd` と入力しても表示されます。

| コマンド | 説明 |
| --- | --- |
| `/cmd` | 全てのコマンドを表示します |
| `/help` | ヘルプを表示します |
| `/file <file>` | ファイルを送信します（テキストベースのファイルのみ。file を省略すると Finderまたはexplorerから選択） |
| `/show` | 最新のファイルの中身を表示します |
| `/download <raw または png>` | 最新のファイルを .txt または .png として保存します |
| `/generate <path> <gray または color> <width> <factor> <normal / block / impact>` | すぐに ASCII ART を生成します（path を省略すると Finderまたはexplorerから選択、文字を省略すると normal） |
| `/clear` | 画面の表示を消して綺麗にします（自分の画面のみ） |
| `/user <名前>` | 指定したユーザーがオンラインか確認します |
| `/who` | 部屋にいる参加者を一覧表示します（2秒間返事を待って表示します） |
| `/exit` | チャットから退出します |

`<factor>` を省略した場合は 0.55 になります。メニュー1・2と `/generate` で作ったアートの先頭には、使った文字の種類（と明暗の反転・枠線の有無）を表す見えない識別子（幅ゼロの文字2〜4つ）が入ります。Web版の `/generate` も同じ識別子を入れ、Web版の `/download png` もこれを読みます。メニュー4と `/download png` はこれを読んで、自動で正しい文字の種類で画像に戻します（識別子がない場合、メニュー4は文字を選ばせ、`/download png` は normal で戻します）。Web版ではファイルパスが使えないため、`/generate` と `/file` の指定方法だけが変わります（詳細は「[使えるコマンド](#使えるコマンド)」を参照）。

`/who` は部屋に `/opwho` を送り、受け取った参加者がそれぞれ返事をする仕組みです（Python版・Web版・メニュー6のBLEで使えます）。**この機能が入る前のバージョンのクライアントは返事をしないので一覧に出ず、画面に `/opwho` という発言が表示されます。** 入退室の通知（「が参加しました」「が退出しました」）は以前からあるものをそのまま使っています。

**メニュー6（BLE）では `/file` `/show` `/download` `/generate` は使えません。** BLE は1回に送れるデータ量が20〜182バイトしかなく、ASCII ART の転送に向かないためです。これらを入力すると `[System]/file はBLEでは未対応です` と表示され、`/cmd` の一覧からも省かれます。残りの `/cmd` `/help` `/user` `/clear` `/exit` と通常の発言は5番と同じように使えます。

---

## WebSocket`Achex`に関する注意点

チャット機能（メニュー5）ではパブリックなWebSocketサービスである **`achex`** (`wss://cloud.achex.ca/chat`) を利用しています。

- 匿名性とセキュリティ: このサービスを利用した通信やデータの秘匿性・匿名性は高くありません。
  **パスワード付きのルームであっても、第三者に傍受されるリスクや、データがサーバー側を経由する可能性があるため、機密情報、個人情報、パスワードなどのプライベートな情報は絶対に送信しないようご注意ください**。
- ASCII ARTやfileの送信: Achexは1回に64KB（65,536バイト）を超えるデータを受け取ると接続を切ります。そのため `/file` や `/generate` で共有するデータ（と `/show` への応答）が大きいときは、**自動で複数に分割して送信し、受信側で組み立て直します**。1回に共有できるのは**5MBまで**です。
  - 送信中は進捗を表示します。途中で接続が切れた場合は送信を中止し、共有は完了しません（受信側に残った途中までのデータは60秒後に破棄されます）。受信の確認（ACK）は行っていないため、「送信完了」は相手が受け取り終えたことまでは意味しません。
  - 分割は `/opchunk <ID> <番号> <総数>` という形式のメッセージで行います。**この機能が入る前のバージョンのクライアントでは、分割されたデータがそのままチャットに表示されてしまう**ので、同じ部屋の参加者は新しいバージョンを使ってください（48KB未満のデータは従来どおり1回で送るので、古いバージョンとも互換です）。
  - 普通のチャットの発言は分割しません（60KBを超える発言は送信せずに警告します）。
- 通信の暗号化: 接続は `wss://` (TLS) で、**サーバー証明書のチェーンとホスト名の検証は有効**にしています。ただし Achex のサーバーは前方秘匿性のある鍵交換 (ECDHE/DHE) に対応しておらず、RSA鍵交換の `AES256-GCM-SHA384` しか受け付けません。そのため Python 版ではこの暗号スイートを明示的に許可しています。**前方秘匿性が無い**ため、サーバーの秘密鍵が将来漏洩した場合、記録された過去の通信が復号され得ます。
  また、Achex は `Origin` ヘッダの無い WebSocket ハンドシェイクを拒否するため、`Origin` だけは付けて接続しています (ブラウザを装う `User-Agent` は不要だったので送っていません)。
- 接続が切れた場合: チャット中に接続が切れると `[System]接続が切れました` と表示されます。そのまま **`connect` と入力すると、切断前と同じID・同じ部屋のまま再接続**できます (`python main.py` からやり直す必要はありません)。

---

## ブラウザからチャットに参加するWeb版

### https://chat.infinc.net

**上のURLを開くだけで、インストールも設定も無しにチャットに参加できます。** Pythonもvenvも不要で、PCでもスマートフォンでも、ブラウザさえあれば利用できます。

これは Python版のチャット機能(メニュー5)をそのままWebサイトにしたもので、Cloudflare Workers 上で公開されています。ソースは `web/` にあります。

### 参加する手順

1. ブラウザで **https://chat.infinc.net** を開きます。
2. 「使用するユーザーネーム」「参加する部屋のID」「参加する部屋のパスワード」を入力し、**参加する** を押します。(パスワードを空欄にした場合は `password` になります)
3. あとはメッセージを入力して送信するだけです。`/cmd` と入力するとコマンド一覧が表示されます。

最初に参加する人は部屋IDとパスワードを自由に決めて構いません。同じ部屋で話すには、参加者全員が同じ部屋IDとパスワードを入力してください。

### Python版との混在チャット

**`python main.py` のメニュー5で入った部屋と、https://chat.infinc.net で入った部屋は同じものです。** 部屋IDとパスワードを合わせれば、ターミナルのユーザーとブラウザのユーザーが同じ部屋で会話でき、ASCII ARTやファイルのやり取りもそのまま行えます。

### 使えるコマンド

`/generate` `/user` など、Python版と同じコマンドが使えます。`/clear` はそれまでのチャットの表示を消して画面を綺麗にするコマンドで、消えるのは自分の画面だけです (他の参加者には影響しません)。

ただしブラウザにはファイルパスが無いため、ファイルを扱うコマンドの指定方法だけが変わります。それ以外のコマンドと通信内容はPython版と同じです。

| | Python版 | Web版 |
|---|---|---|
| `/generate` | `/generate <path> <[gray/color]> <width> <factor> <[normal/block/impact]>` (path 省略時は Finderまたはexplorerから選択) | `/generate <[gray/color]> <width> <factor> <[normal/block/impact]>` (path を廃止) |
| `/file` | `/file <path>` (path 省略時は Finderまたはexplorerから選択) | `/file` (引数なし) |

画像とテキストファイルは、**画面にドラッグ&ドロップ**しておくか、コマンド実行時に開くファイル選択ダイアログから指定します。`/download` はブラウザのダウンロードとして保存されます。

### 生成結果の差

Web版はcv2を使えないため、グレースケール化とリサイズをブラウザ上で実装し直しています。リサイズはcv2の `INTER_LINEAR_EXACT` とビット単位で一致することを確認済みですが、Python版が使う既定の `INTER_LINEAR` は OpenCV の旧実装で、最大1階調ずれます。

その結果、**同じ画像・同じ設定でもASCII ARTの 0.3〜0.8% 程度の文字が1段階だけ変わります**(実測: `sample.jpg` を横幅100・補正0.55で 7473文字中56文字)。見た目では区別できません。

### 注意点

- 接続はブラウザから `wss://cloud.achex.ca/chat` へ直接行います。繋がらない場合のみ、Worker経由のリレー(`/ws`)へ自動的に切り替わります。画面右上に、どちらで繋がっているかを表示します。
- Python版と同様、48KBを超えるファイルやASCII ARTは自動で分割して送ります（上限5MB、形式はPython版と共通なので相互に送受信できます）。普通の発言は分割せず、60KBを超える場合は送信せずに警告を出します。
- カラーのASCII ARTは、画面が重くならないよう画像 (canvas) として表示します。そのため文字を選択してコピーすることはできません。テキストとして欲しいときは `/download raw` を使ってください（白黒のARTやテキストファイルは今までどおり選択できます）。
- ブラウザは非アクティブなタブのタイマーを遅くするため、ファイル送信中に別タブへ移ると完了が遅れます(内容と順序は保たれます)。送信中は進捗を表示し、入力欄を一時的に無効にします。
- アイドル対策として30秒ごとに `{"ping":1}` を送ります。Achexはこれを無視するだけで他の参加者には届きません。10分間の無通信でも切断されないことは確認済みですが、経路上の機器による切断に備えて送っています。切断された場合は自動で再接続し、失敗が続いたときは再接続ボタンを出します。
- 匿名性は低いままです。**チャットの内容は第三者に傍受される可能性があるため、機密情報や個人情報は送らないでください。**

---

## 必要モジュール (`requirements.txt`)
- `numpy v2.5.5` <span style="color: gray;">(数値計算を素早く行うために使用します[BSD-3-Clause])</span>
- `opencv-python v5.1.0.95` <span style="color: gray;">(画像や動画の処理、解析に使用します[Apache-2.0])</span>
- `websockets v17.4` <span style="color: gray;">(チャットするために使用します[BSD-3-Clause])</span>
- `pillow_heif v1.8.1` <span style="color: gray;">(HEICの読み込みに使用します[BSD-3-Clause])</span>
- `pillow v12.3.0` <span style="color: gray;">(メニュー3でアニメGIFを保存するときに使用します。pillow_heif と一緒に入りますが、直接使うので明記しています[MIT-CMU])</span>
- `certifi v2026.11.20` <span style="color: gray;">(TLS証明書の検証に使用します[Mozilla Public License 2.0])</span>
- `bleak v3.0.2` <span style="color: gray;">(メニュー6のBLEチャットで、部屋を探して接続する側に使用します[MIT])</span>
- `bless v0.3.0` <span style="color: gray;">(メニュー6のBLEチャットで、部屋を開いて待ち受ける側に使用します[MIT])</span>

`bleak` は `3.x` にしています。`bless v0.3.0` は `bleak` のバックエンド内部に依存しており、`bleak 3.x` ではその内部構造が変わっているため動作が保証されません（`bless v0.3.0` は 2025-12-23 公開で、当時の `bleak` 最新は `2.0.0` なので、安定した動作にするには `bless 2.x` の使用をおすすめします）。
`bleak` と `bless` は**メニュー6を選んだときにだけ読み込まれる**ので、これらを入れていなくてもメニュー1〜5は問題なく動作します。

`requirements.txt`に記載されているので、次のコマンドを打つとすぐにダウンロードできます。
```bash
pip install -r requirements.txt
```

**[2026/11/21] Python 3.15.2 の環境での動作を確認済み**

**[2026/11/21] Bleak v3.1.0 の動作は未確認**

---

## テスト (Python / Web / iOS の互換性)

Python・Web・iOS の 3 実装は同じルームに入れる前提なので、ルーム ID・BLE の識別子・変換結果が一致している必要があります。
`tests/vectors.json` に共通の入出力例を置き、各実装がこの値と同じ結果を返すかを確かめます。
`tests/vectors.json` の `chunks` には、Achex の分割送信で Python 版と Web 版がそれぞれ作ったチャンク列を入れてあり、互いの分割データを組み立てられるかも確かめます。

```bash
python -m unittest discover tests
```

```bash
node --test web/tests/*.test.mjs
```

```bash
ios/BLEChat/Tests/run.sh
```

## ライセンス

このリポジトリのコードは [MIT License](LICENSE) です。

`sample.jpg` は作者本人が撮影した写真です。これを変換して生成した `grayASCII.txt`・`colorConvert.png`、および README 内のスクリーンショットも同様に作者本人の著作物です。これらの画像もコードと同じく MIT License の条件で自由にご利用いただけます。

ただし `web/public/vendor/libheif/` は libheif (LGPL-3.0) の再配布物であり、**MIT License の対象外**です。改変は行っていません。詳細は [web/public/vendor/libheif/README.md](web/public/vendor/libheif/README.md) を参照してください。
