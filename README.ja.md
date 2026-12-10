# AFM Nanofiber Analyzer

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)
[![Python](https://img.shields.io/badge/python-3.11%2B-blue)](https://www.python.org/)
[![tests](https://github.com/FibrousBiomaterials/AFM_Nanofiber_Analyzer/actions/workflows/test.yml/badge.svg)](https://github.com/FibrousBiomaterials/AFM_Nanofiber_Analyzer/actions/workflows/test.yml)

![AFM Nanofiber Analyzer の概要図](assets/afm_symbol.png)

AFM Nanofiber Analyzer は、原子間力顕微鏡 (AFM) の高さ画像を前処理し、
ナノファイバー形態を確認するための tkinter ベースのデスクトップツールです。
プラグインランチャー、前処理パイプライン、プロファイル解析、ヒストグラム比較、
パイプライン出力バンドルを確認するファイバー追跡ビューア、およびその解析結果を
手で修正するエディタを提供します。

本ツールは、材料科学・高分子分野の研究者、とりわけセルロースをはじめとする
ナノファイバーを扱う研究者を主な対象とし、多数の AFM スキャンから一貫した
再現性のある形態計測値（長さ、高さ、端点数・キンク数、キンク角）を得ることを
目的としています。汎用の走査型プローブ顕微鏡ソフトウェアは画像レベルの可視化や
平坦化には適していますが、本ワークフローが対象とするファイバー中心のスケルトン
追跡、キンク検出、ナノファイバー試料グループ間の高さの統計比較は提供しません。AFM Nanofiber Analyzer は、
文書化された再現可能なパイプラインと安定したデータ形式でその隙間を埋めます。

## 査読者の方へ

このリポジトリには、査読に必要な量を超える文書があります。ソフトウェアの査読で
確かめる項目は次の場所にあります。

- **論文:** [paper.md](paper.md)。参考文献は [paper.bib](paper.bib) にあり、AI
  利用の開示も paper.md に含まれます。
- **インストール:** [インストールと使い方](#インストールと使い方)。
- **使用例:** ノートブック
  [docs/manual/notebooks/quickstart.ja.ipynb](docs/manual/notebooks/quickstart.ja.ipynb)
  と、利用者向けマニュアル [docs/manual/overview.ja.md](docs/manual/overview.ja.md)。
- **機能:** [GUI ツール](#gui-ツール) と、コマンドラインを含む
  [解析パイプライン](#解析パイプライン)。
- **自動テスト:** [テストの実行](#テストの実行)。
- **コミュニティの指針:** [CONTRIBUTING.md](CONTRIBUTING.md) と
  [問い合わせとサポート](#問い合わせとサポート)。

アルゴリズムを説明する文書
（[docs/algorithms.ja.md](docs/algorithms.ja.md)、
[docs/gui04_measurements.ja.md](docs/gui04_measurements.ja.md)、
[docs/gui03_statistics.ja.md](docs/gui03_statistics.ja.md)）と、テストデータでの
評価（[docs/validation.ja.md](docs/validation.ja.md)）は、ある数値をそれを計算する
コードと照らして確かめるための参照資料であり、通読する必要はありません。

## デモ

![4 つの GUI プラグイン: (a) Image Preprocessor、(b) Plot Profiler、(c) Fiber Morphology Statistics、(d) Fiber Tracker。](figures/guis.png)

- **(a) Image Preprocessor** は AFM 高さ画像に背景補正、二値化、細線化を適用し、
  元画像・補正後・二値化・細線化の各段階と、検出されたキンク点の重ね描きを
  表示します。
- **(b) Plot Profiler** は高さマップ上に対話的に配置した線分に沿って高さ
  プロファイルを抽出します。
- **(c) Fiber Morphology Statistics** は高さ・輪郭長・直線度・曲率・
  キンク密度の分布を、1 つの試料グループについて示すか、ユーザー定義の試料
  グループ間で比較します。集計は骨格画素単位・ファイバー単位・画像単位で行い、
  グループごとの統計量を表示します。
- **(d) Fiber Tracker** は Fiber Morphology Statistics で図示できるファイバー単位の
  計測量——長さ、高さの中央値・最大値、直線度、曲率、キンク密度——を端点数・
  キンク数と併せて一覧し、各ファイバーの位置を全体像上で示します。

任意の機械学習ツール（GUI07〜GUI10）はここには含まれていません。後述の
「GUI ツール」を参照してください。

## インストールと使い方

補助スクリプトを実行する前に、次のいずれかの Python 環境をインストールしてください。

- Python 3.11 以降: <https://www.python.org/>
- Anaconda または Miniconda:
  <https://www.anaconda.com/download> または
  <https://docs.conda.io/en/latest/miniconda.html>

### 推奨: 専用 venv を使う

リポジトリを clone し、プロジェクトルートへ移動してから、使用 OS に応じた
venv ランチャーを実行します。この方法は、AFM Nanofiber Analyzer の
依存関係を Anaconda などの既存環境から分離できるため推奨です。

```powershell
git clone https://github.com/FibrousBiomaterials/AFM_Nanofiber_Analyzer.git
cd AFM_Nanofiber_Analyzer
```

Windows:

```powershell
.\run_venv.bat
```

macOS または Linux:

```bash
chmod +x run_venv.sh
./run_venv.sh
```

`run_venv` はセットアップと起動を兼ねる冪等ランチャーです。初回実行時に `.venv` を作成し、`pip` を
更新したうえで、プロジェクトを編集可能モード(`pip install -e .`)でインストール
します。これにより依存関係はすべて単一の真実の源である `pyproject.toml` から
解決されます。続けて
`Main.py` を起動し、2 回目以降は完了済みのセットアップを検出して再インストール
せずにその `.venv` から直接起動します。誤操作などで後から `.venv` が壊れた場合は、
次回起動時に自動修復します。インタプリタが失われていればクリーン再構築（壊れた
`.venv` を先に削除）し、セットアップマーカーだけが失われていれば再インストール
します。この判定はファイルの有無だけを見るため、正常時の起動は遅くなりません。
判定をすり抜ける軽微な破損があった場合は、`.venv` フォルダを削除してからランチャー
を再実行すればフル再構築されます。開発者やレビュアーは、ランチャーを使わずに
後述の編集可能インストールのコマンドで同じ環境を再現できます。バージョンを厳密に
固定したい場合は、代わりに `requirements.lock.txt` をインストールしてください
(後述の「依存関係」を参照)。

ランチャーは、GUI00（Format Converter）と `cli.py convert` が使う任意のファイル
形式変換プログラムもインストールします（`pip install -e ".[convert]"`。
`gwyddionpy-converter` パッケージが追加されます）。ビルド済みの変換プログラムは
Windows x86_64、Linux x86_64、macOS 向けにしかなく、それ以外の環境ではこの手順の
失敗を表示したうえで、GUI00 なしでセットアップを完了します。この手順が加わる前の
ランチャーでセットアップした `.venv` では、次回起動時に 1 回だけこの手順を実行します。

### Anaconda または Miniconda

既存の Anaconda `base` 環境から直接起動する方法は推奨しません。
既にインストールされている NumPy、Matplotlib、SciPy、scikit-image などの
バイナリ依存パッケージが、このアプリケーションで必要なバージョンと競合する
可能性があります。

Anaconda または Miniconda を使う場合は、conda ランチャーを使ってください。
`run_venv` と同様に単一の冪等ランチャーで、初回実行時にプロジェクトフォルダ内の
`.conda-env/` へ専用の prefix 環境を作成してパッケージをインストールし、2 回目
以降は `base` を変更せずにその環境からアプリケーションを起動します。`run_venv`
と同様に自動修復し、環境のインタプリタが失われていれば `.conda-env` をクリーン
再構築、セットアップマーカーだけが失われていれば再インストールします。フル再構築
したい場合は `.conda-env` フォルダを削除してから再実行してください。GUI00 用の任意の
変換プログラムも `run_venv` と同じようにインストールします。

Windows:

```powershell
.\run_conda.bat
```

macOS または Linux:

```bash
chmod +x run_conda.sh
./run_conda.sh
```

### ローカライズ

GUI は、メニュー、ボタン、ダイアログ、ステータスメッセージ、ツールチップなどの
操作用 UI 文字列に Python の `gettext` を使います。翻訳カタログは `locale/` に
保存され、言語はランチャーから選択します。選択したカタログのディレクトリ名は
`.lang_preference` に保存され、保存済みの選択がない場合は英語が既定です。

グラフタイトル、軸ラベル、CSV ヘッダー、出力結果ラベル、データキー、単位など、
科学的再現性に関わる文字列は英語固定です。解析出力が言語設定によって変わらない
ようにするためです。

ユーザー向け文字列やプラグイン説明を変更した後に翻訳カタログを更新するには、
次を実行します。

```powershell
python prepare_translate_catalogs.py
```

このスクリプトは gettext メッセージの抽出、`PLUGIN_INFO["description"]` からの
ランチャー説明文の抽出、カタログ更新、obsolete な `#~` エントリの削除、および
`.mo` へのコンパイルを行います。`msgstr` は自動入力しません。古い obsolete
翻訳を参照用に残したい場合は、事前に Git commit またはバックアップを作成して
ください。

翻訳済み `msgstr` では、表示上の折り返し位置を調整する目的だけで、1文の途中に
`\n` を入れないでください。適切な折り返し位置は言語ごとに異なるため、折り返しは
UI 側に任せます。明示的な改行は、UI 上で意味のある段落区切りや改行が必要な場合
だけ使用してください。

`messages.po` を編集した後、配布前に `#, fuzzy` エントリを確認してください。
fuzzy エントリは Babel が近い既存訳を仮流用したものです。`msgid` と `msgstr` の
意味が一致しているか、`{path}`、`%s`、`%d`、`\n` などのプレースホルダーが
保持されているかを確認します。翻訳を確定した後にだけ `#, fuzzy` 行を削除します。
その後、翻訳カタログをコンパイルします。

```powershell
pybabel compile -d locale
```

コンパイル済みの `.mo` ファイルはバージョン管理されており、クローン直後でも
Babel をインストールせずに翻訳が機能します。`.po` を編集したら、再生成した
`.mo` も一緒にコミットしてください。`.mo` が `.po` より古い場合はテスト
スイートが失敗します。

空の `msgstr` が多い場合は、コーディングアシスタントに下訳を作らせられます。
カタログと言語を 1 つ指定し、次のように制約を与えます。

> `locale\<Language>\LC_MESSAGES\messages.po` にある、空の `msgstr ""` に対応する
> msgid の<言語>訳を記入してください。msgid、コメント行、既に入力済みの msgstr、
> ファイル構造、ヘッダー項目、`#~` で始まる obsolete entry は変更しないでください。
> `msgstr ""` の直後に翻訳済みの継続行がある項目は空ではないため、変更しないで
> ください。`#, fuzzy` が付いた項目は、意味、プレースホルダー（`{path}`、`%s`、
> `%d`）、改行を確認し、必要に応じて msgstr を修正したうえで `#, fuzzy` 行を
> 削除してください。プレースホルダーと必要な `\n` は保持し、msgid と同じ情報量で
> 訳してください。表示上の折り返し調整のためだけに `\n` を入れないでください。
> 判断に迷った項目は報告に列挙し、保守・点検担当者が GUI 上で妥当性を確認します。

AI による下訳は配布前に必ず GUI 上で確認し、その後で上記のとおりカタログを
コンパイルしてください。

### ソースから手動セットアップする場合

```powershell
git clone https://github.com/FibrousBiomaterials/AFM_Nanofiber_Analyzer.git
cd AFM_Nanofiber_Analyzer

py -3.12 -m venv .venv
.\.venv\Scripts\activate

python -m pip install -U pip
python -m pip install -r requirements.txt

python Main.py
```

### 開発用 editable インストール (pip)

開発用インストールのために `pyproject.toml` を同梱しています。editable モードで
インストールすると、全実行時依存が宣言どおりに解決され、解析パッケージ
`afm_nanofiber_analyzer` を import できるようになります。`[dev]` を付けると
開発ツール (pytest、pytest-xdist、Babel、ruff) も同時にインストールされます。
ランチャーと CLI はチェックアウトから実行します:

```powershell
python -m pip install -e ".[dev]"

python Main.py                        # ランチャー GUI
python cli.py process data\*.txt      # バッチパイプライン
```

`pip install` がインストールするのは解析パッケージ `afm_nanofiber_analyzer`
だけなので、`-e` を付けないインストールはチェックアウトの外の Python コード、
たとえば Jupyter notebook から使うためのものです
(`from afm_nanofiber_analyzer import bg_calibrator`)。GUI と CLI はインストール
されません。GUI のエンドユーザー向け配布は引き続き後述の PyInstaller バンドルです。
同梱のスキャンを Python から解析・計測する例のノートブックについては
[docs/manual/overview.ja.md](docs/manual/overview.ja.md) で説明しています。

### Windows 用スタンドアロンバンドルをビルドする

再現性のあるバンドルを作るには、テスト検証済みのロックファイルからビルド環境を
用意し、配布バイナリにテストスイート合格時と同じ依存バージョンを埋め込みます。

```powershell
python -m pip install -r requirements.lock.txt
```

ビルドスクリプトを実行する前に PyInstaller をインストールします（PyInstaller は
実行時依存ではなくロックファイルにも記録されません）。

```powershell
python -m pip install pyinstaller
```

```powershell
python build.py
```

ビルドスクリプトは `dist/Main/` に PyInstaller バンドルを生成し、ランチャーに
必要なプラグインとリソースフォルダをコピーします。配布時は `Main.exe` だけでなく、
`dist/Main/` フォルダ全体を配布してください。

バンドルには GUI00 の変換プログラムを含めません。変換プログラムは GPL ライセンスの
プログラムで、独自の第三者ライブラリ一式を伴うため、代わりに pip でインストール
します（「依存関係」を参照）。バンドルでは、環境変数 `GWYDDIONPY_CONVERT` で
`gwyconvert` の実行ファイルを指定しない限り、GUI00 は変換プログラムが見つからないと
表示します。

## 依存関係

- Python 3.11 以降
- Windows を主な対象環境としています

実行時の依存関係は、単一の真実の源である `pyproject.toml` に宣言されています。
`run_venv` / `run_conda` ランチャーと編集可能インストールがこれらを自動で解決
するため、通常は依存パッケージを手動でインストールする必要はありません。
`requirements.txt` は手動セットアップ用に生成された補助的なコピーであり、
`check.py` で再生成できます。PyInstaller はスタンドアロンビルド専用のツールで
あり、配布物をビルドする場合に別途インストールします。

機械学習ツール（ML Model Trainer と ML Model Compare）には、`requirements-ml.txt`
に記載した追加の **任意** パッケージが必要です。古典的なパイプラインはこれらを
一切 import しないため、ML モデルを学習または適用する場合にのみインストールします:

```powershell
python -m pip install -r requirements.txt -r requirements-ml.txt
```

これらのパッケージ（`scikit-learn`、`skl2onnx`、`onnxruntime`、および
`protobuf < 6` の固定）は意図的に `requirements.txt` から除外しており、`check.py`
はこれらを import する ML モジュールを基本依存スキャンから除外します。
`pyproject.toml` の `ml` 追加依存グループとしても利用できます
（`pip install .[ml]`）。

任意依存の `convert`（`gwyddionpy-converter`）は、GUI00 と `cli.py convert` で
Gwyddion のファイル読み込み機能を実行するプログラム `gwyconvert` を提供します。
GPL-2.0-or-later のプログラムで、別プロセスとして実行し、スタンドアロンビルドには
同梱しません。ランチャーがインストールします。それ以外の場合は、ソースを取得した
フォルダで `python -m pip install -e ".[convert]"` を実行してインストールします。

`tkinterdnd2`（MIT）は、Thumbnail Viewer（GUI05）へのファイルやフォルダの
ドロップに使います。Windows・Linux・macOS 用の tkdnd ライブラリを同梱しています。
パッケージまたはこのライブラリを読み込めない場合、GUI05 はドラッグ＆ドロップなしで
開き、「フォルダを追加」「ファイルを追加」のボタンは使えます。ドロップの動作は
Windows でのみ確認しています。

環境を厳密に再現したい場合は、テストで検証済みの全パッケージバージョンを
記録した `requirements.lock.txt` を使用してください:

```powershell
python -m pip install -r requirements.lock.txt
```

lock ファイルのヘッダーには、スナップショットを検証した Python バージョンと
OS が記録されています。同じ環境で使用してください。ほかの対応 Python
バージョンや OS では、pip が互換 wheel を選べるよう `pyproject.toml` または
緩い `requirements.txt` からインストールします。

`check.py` には依存関係の整合性チェックとバージョン固定の機能もあります。
`--verify` と `--pin` については「開発用ユーティリティ」を参照してください。

## GUI ツール

### Format Converter — `guis/GUI00_Format_Converter.py`

本ソフトが読めない形式の AFM ファイルを Gwyddion の `.gwy` ファイルへ変換し、
GUI01 で解析できるようにします。フォルダを選ぶと、その直下のファイルのうち、本ソフトが
既に読める拡張子（`.txt`、`.csv`、`.gwy`）でも書き出す拡張子（`.b2z`、`.json`、
`.npy`）でもないものを、Gwyddion 自身のファイル読み込み機能で同じフォルダの
`<元のファイル名>_converted.gwy` へ変換します（`scan.ssp` は
`scan.ssp_converted.gwy` になります）。接尾辞を付けるのは、同じフォルダにある同じ
スキャンのテキスト出力と区別するためです。装置はテキスト出力にも元ファイルの名前を
付け（`scan.ssp.txt`）、GUI01 はバンドル名を入力のファイル名から最後の拡張子だけを
外して作るため、単に `scan.ssp.gwy` とすると同じ `scan.ssp.b2z` に解析されてしまい
ます。`.gwy` が既にあるファイルは飛ばすため、新しいスキャンを追加した後に同じフォルダを
もう一度変換できます。表には、ファイルごとの結果と、読み込んだ Gwyddion モジュールを
表示します。「GUI01で開く」は、そのフォルダを Image Preprocessor で開き、フォルダ直下の
`.txt` と `.gwy` をすべて一覧に並べます。フォルダを選んでいないとき、または変換の実行中は
押せません。マニュアルのページは
[docs/manual/gui00_format_converter.ja.md](docs/manual/gui00_format_converter.ja.md) です。

### Image Preprocessor — `guis/GUI01_Image_Preprocessor.py`

![Image Preprocessor のウインドウ: ファイル単位のスケールを持つファイル一覧と、元画像・補正後・二値化・細線化の各段階、およびキンク点の重ね描き。](figures/gui01.png)

AFM の `.txt` エクスポートまたは Gwyddion ネイティブ `.gwy` を読み込み、背景
補正、二値化、細線化、キンク関連特徴抽出を行い、`.b2z` バンドルとパラメータ
JSON を保存します。各ファイルは固有の物理走査範囲を持ち（入力から自動充填、
またはファイル表の X/Y セルの直接編集〈表計算ソフトからの貼り付け対応〉、一括
スケール入力欄、CSV マニフェストでファイル単位に設定）、長さ計測を再現できる
ようバンドルへ保存します。

詳しい説明は [docs/manual/gui01_image_preprocessor.ja.md](docs/manual/gui01_image_preprocessor.ja.md#詳細) の「詳細」にあります。

### Plot Profiler — `guis/GUI02_PlotProfiler.py`

![Plot Profiler のウインドウ: AFM 高さマップ上に配置した線分と、その線分から抽出した高さプロファイル。](figures/gui02.png)

生データ、補正済みデータ、またはバンドル化された AFM 高さデータを読み込み、
選択した線分に沿った高さプロファイルを対話的に抽出します。プロファイル距離を
再現可能にするため、スケールは記録値（`.b2z`）、ヘッダ（テキスト/CSV）、または
チャンネル範囲（`.gwy`）の走査範囲で既定化します。プロファイルの各標本は、その点を
含む画素の値（最近傍）をとります。そのためプロファイルの高さは画素値であり、画素の
間を補間した値にはなりません。線幅は奇数の画素数で、標本は線の上に 1 つ、その両側に整数
画素ずつ並びます。線幅が 1 を超えるときは、線を横切る方向の標本を、選んだ
集計（最大・最小・平均）でまとめます。画像の端より外にある標本は、集計から除きます。
マニュアルのページは [docs/manual/gui02_plot_profiler.ja.md](docs/manual/gui02_plot_profiler.ja.md) です。

### Fiber Morphology Statistics — `guis/GUI03_Fiber_Morphology_Statistics.py`

![Fiber Morphology Statistics のウインドウ: 2 つの試料グループの高さ分布と要約統計量、およびグループ一覧の下に表示した、選択中のバンドルの補正後画像。](figures/gui03.png)

ユーザー定義グループごとに、入力群から 1 つの形態パラメータの分布を比較します。
入力は GUI01 が出力する `.b2z` バンドルで、「ファイル追加」からグループへファイル
単位で登録します（ダイアログでは複数のファイルを選べます）。グループは 1 つの試料を
表し、そのバンドルをまとめて集計します。登録したファイルは一覧に並び、ファイル行を
選ぶと、そのバンドルの補正済み高さ像が一覧の下に表示されます。ファイル行を別の
グループへドラッグすると、そのグループへ移せます。Shift や Ctrl で複数の行を選べば
まとめて移せ、右クリックの「グループへ移動」でも同じことができます。結果を出した後で
一覧を変えると、作成し直す必要があることを実行ボタンの横に表示します。チェックを
外さない限り、Fiber Tracker で保存した除外が各バンドルの `_excluded.json` サイドカー
から適用され、グループごとに何本外れたかがログに出ます。「連結を適用」はファイバー
連結について同じことを行います。Fiber Tracker が `_connect.json` サイドカーを書き
出したバンドルは、骨格断片ではなくそこで表示されていた 1 本のフィブリルとして計測され、
各グループで何個のバンドルがその設定を持っていたかがログに出ます。連結設定はバンドル
単位のため、グループを 1 バンドルずつキュレーションできます。この個数表示が、部分的に
しかキュレーションされていないグループを可視化します。

詳しい説明は [docs/manual/gui03_fiber_morphology_statistics.ja.md](docs/manual/gui03_fiber_morphology_statistics.ja.md#詳細) の「詳細」にあります。

### Fiber Tracker — `guis/GUI04_Tracking_fiber.py`

![Fiber Tracker のウインドウ: ファイバーごとの統計量テーブルと、選択したファイバーを強調表示した AFM 全体像。](figures/gui04.png)

`.b2z` バンドルを「ファイルを開く」または GUI01 の「GUI04で開く」で開き、追跡済み
`Fiber` オブジェクトを再構築し、個別ファイバーの確認、図の出力、ファイバー統計量と
高さプロファイルの CSV 出力を行います。一度に開くバンドルは 1 つで、ウインドウタイトルにその名前が
表示されます。

詳しい説明は [docs/manual/gui04_fiber_tracker.ja.md](docs/manual/gui04_fiber_tracker.ja.md#詳細) の「詳細」にあります。

### Thumbnail Viewer — `guis/GUI05_Thumbnail_Viewer.py`

多数の `.b2z` バンドルのバックグラウンド補正済み高さ像（`calibrated`）を
サムネイルとして並べて表示し、その一覧を A4 のシートとして保存します。バンドルは
「フォルダを追加」（GUI01 と同じく、フォルダ直下のバンドル）、
「ファイルを追加」、または一覧へのファイルやフォルダのドロップで追加します。既に
一覧にあるバンドルは飛ばし、ドロップされた `.b2z` 以外のファイルは無視します。
読めないファイルは、他の読み込みを止めずに、理由とともにページの下に並びます。
このウィンドウはバンドルに何も書き込まず、ファイルも削除しません。
「削除」「全て削除」は、タイルをウィンドウから外すだけです。

詳しい説明は [docs/manual/gui05_thumbnail_viewer.ja.md](docs/manual/gui05_thumbnail_viewer.ja.md#詳細) の「詳細」にあります。

### Bundle Editor — `guis/GUI06_Bundle_Editor.py`

解析のアルゴリズムが誤った箇所を、人が目で見て手で直すためのツールです。GUI01 が
書き出した `.b2z` バンドルを 1 つ開き、解析の各段階の結果をレイヤーとして重ねて
表示します。リッジマスク、二値化画像、細線化画像、キンクを編集でき、編集した結果を
入力にして解析の段階を再実行でき、その結果を、人が変更したことを記録した別の
バンドルとして保存します。解析が書き出したバンドルには上書きしません。

詳しい説明は [docs/manual/gui06_bundle_editor.ja.md](docs/manual/gui06_bundle_editor.ja.md#詳細) の「詳細」にあります。

### 機械学習ツール（任意・実験的）

ML Model Trainer と ML Model Compare は **任意・実験的** な追加機能です。古典的な
前処理パイプライン（GUI01〜GUI04 と `cli.py`）は機械学習依存なしで動作し、
ML ツールは二値化を学習可能な画素分類ステップとして、背景補正をマスク分類
または背景面回帰のステップとして検討するもので、完全にオプトインです。

#### ML Model Trainer — `guis/GUI07_ML_Model_Trainer.py`

`.b2z` バンドルから画素単位の教師データを構築し、決定木モデルを交差検証して、
拡張子がタスクを表すモデルファイル（`.afmb` / `.afmm` / `.afms`）としてエクス
ポートします。タスクは二値化・背景の繊維候補マスク・背景面回帰の 3 つから選択
できます。背景系の 2 タスクは背景補正の代替方式で、比較できるよう併存させて
います。いずれも生の高さ画像を読むため、対象バンドルには任意キー `original`
（`save_original` 指定時に書かれる）か、バンドルの隣にある生の入力ファイルが
必要です。任意・実験的な機械学習ワークフローの一部で、機械学習依存（「依存関係」
を参照）は学習実行時のみ読み込まれます。

#### ML Model Compare — `guis/GUI08_ML_Model_Compare.py`

学習済みのモデルを `.b2z` バンドルへ適用し、古典的な結果と 2x3 のパネル図で
比較します。左列が入力と差分、中列が各側の素の段出力、右列が各側の統合後の
結果です。二値化モデルと背景マスクモデルは両段で Dice によりマスク同士を、
背景面モデルはパイプラインが差し引いた背景面と nm 単位で採点し、両者の補正後
画像を並べて表示します。モデルを前処理パイプラインへ組み込む前に、統合する
価値があるかを判断するために使います。

#### ML Connect Annotator — `guis/GUI09_ML_Connect_Annotator.py`

`.b2z` バンドル内のファイバー連結候補を検分し、どの断片端が同一フィブリルに
属するかを記録します。候補をクリックすると判定が切り替わり、提示に無い連結を
追加でき、判断はバンドルの隣の `<stem>_connect_labels.json` sidecar へ保存され
ます。バンドル自体は変更しません。画素モデルと異なり、このラベルはパイプライン
から蒸留できません（どの断片が 1 本のフィブリルを成すかを知る規則がパイプライン
に無いためです）。したがって、この人手による検分が連結モデルを学習させます。

#### ML Mask Annotator — `guis/GUI10_ML_Mask_Annotator.py`

ML Model Trainer がそのまま学習に使うことになるパイプラインのマスクを、二値化
タスクまたは背景の繊維候補タスクについて修正します。マスク単独または高さ画像
への重ね描きの上で、画素を繊維または背景に塗り、3 面プレビューでパイプラインの
マスクと結果を見比べ、バンドルの隣の `<stem>_mask_labels.b2z` sidecar へ保存
します。バンドル自体は変更しません。保存されるのはパイプラインのマスクと最終的
に食い違った画素だけであり、修正した画素と、たまたまパイプラインが正解していた
画素とを区別できます。パイプラインだけから蒸留したモデルはそれを模倣できても
上回れません。学習側でラベルの出所に `expert_corrected` を選ぶことが、この上限
を外します。

## 対応入力フォーマット

`afm_nanofiber_analyzer/afm_io.py` はテキスト/CSV 形式の高さデータを読み込み、ヘッダ行数・
列数・区切り文字・エンコーディング（UTF-8、cp932/Shift-JIS、保険として latin-1）
を自動判定するため、読み込み設定は不要です。次の 2 レイアウトを認識します
（多列形式の区切り文字はカンマ・空白/タブを自動判定）。

| レイアウト | 代表的な出力元 | 説明 |
|---|---|---|
| 多列形式 | 島津 SPM-9600 | カンマ区切りの値が並び、1 行 = 1 スキャンライン。非正方形スキャンにも対応。 |
| 多列形式 | Gwyddion「Export Text」 | 空白/タブ区切りの行列。`# Width` / `# Height` / `# Value units` のローカライズ済みコメントヘッダ付き。下記参照。 |
| 1 列形式 | Bruker NanoScope | テキストヘッダ行（例: `Height(nm)`）の後に 1 行 1 値が続く。値の総数が平方数である必要があり、`(s, s)` に reshape される。 |

高さ配列は nm 単位で返されます。認識可能な値単位ヘッダがないファイルは、値が
すでに nm であるとみなします。対応する長さ単位を宣言した Gwyddion Export Text
は nm へ換算します。島津の `[DATA Unit(...)]` の行と、Bruker の `Height(nm)` の
ような 1 列形式の見出しも同じように読み、長さでない単位を宣言するファイル
（例: `deg` の位相チャンネル）は拒否します。長さの単位は、メートル、ミリメートル、
マイクロメートル（`um` と `micron` も）、ナノメートル、ピコメートル、オングストロームを、
記号でも綴りでも、大文字と小文字を問わず読みます。ほかの接頭辞は読まないため、
`MM` はミリメートルです。物理スキャンサイズは入力に記録があれば、島津の
`SizeX` / `SizeY`、Gwyddion の `# Width` / `# Height`、またはネイティブ
`.gwy` チャンネルの範囲から読み取り、バンドルへ空間較正として保存します。
スキャンサイズが記録されていない入力（ヘッダを持たない Bruker NanoScope
エクスポート等）は、代わりに GUI／CLI から与えます。

代表入力は `testdata/` に同梱されています。`TunicateACTOCCNF.txt` と
`_20250318-164122_T.ssp .txt`（多列形式）、`NDTOC250306.000.txt`
（Bruker 1 列形式）、`_20250318-164122_T.ssp_gwyddion_ja.txt` と
`_20250318-164122_T.ssp_gwyddion_en.txt`（Gwyddion Export Text）、
`_20250318-164122_T.ssp.gwy`（ネイティブ `.gwy`）です。

これらのサンプル AFM データセットは、本プロジェクトの著者らが実験で取得し、
再現可能な入力例として収録しています。著者らは、これらのデータセットを
再配布する権限を有することを確認しています。

### Gwyddion 経由でのその他機種の対応

上記レイアウトに該当しない機種（Asylum Research、JPK、Park Systems、Nanonis、
Olympus など）のファイルは、100 以上のネイティブ形式を読める無償の SPM ツール
[Gwyddion](http://gwyddion.net/) を介して対応します。方法は 3 通りあります。

**ネイティブ `.gwy` ファイル（推奨）。** Gwyddion 自身の `.gwy` ファイルは、手動の
変換工程なしに直接読み込めます。GUI01（フォルダ一括）、GUI02（Plot Profiler）、
`cli.py process` で、テキストスキャンと同じように `.gwy` を選ぶだけです。`.gwy`
コンテナは複数チャンネル（地形・位相・振幅など）を持ちますが、地形/高さチャンネルを
自動選択し、id またはタイトルで上書きもできます。GUI02 で開いた複数チャンネルの
ファイルではドロップダウンが現れ、`cli.py process` は `--channel <id|名前>` を受け付けます。
長さ単位を持つチャンネルは SI 単位から nm へ換算し、走査サイズはチャンネルの範囲から、
チャンネルの横方向の単位で読み取ります。長さ単位のチャンネルが無いファイルは、
`--channel` でチャンネルを指定しない限り、自動選択が落ちた先のチャンネルを解析せず、
GUI01、GUI02、`cli.py process` が拒否します。長さ以外のチャンネルを明示選択した場合、値は元単位のまま通るため、
高さ nm を前提とするワークフローや表示には適しません。`.gwy` の読み込みには軽量で
純 Python の `gwyfile` パッケージ（宣言済み依存）が必要ですが、遅延 import のため
テキスト専用のワークフローでは読み込まれません。

**`.gwy` への一括変換（GUI00 または `cli.py convert`）。** 各社のファイルは、Gwyddion
を開かずに `.gwy` へ変換できます。GUI00（Format Converter）と `cli.py convert` は、
任意依存 `convert` の `gwyconvert` プログラムを通じて Gwyddion のファイル読み込み機能を
実行します。このパッケージには必要な Gwyddion のライブラリが含まれています。変換した
`.gwy` は上記のとおり読み込めます。

```powershell
python cli.py convert raw_scans\
```

`convert` はフォルダまたはファイルを受け取り、`.txt`、`.csv`、`.gwy`、`.b2z`、
`.json`、`.npy` 以外のファイルを同じ場所の `<元のファイル名>_converted.gwy` へ
変換します。
`.gwy` が既にある入力は飛ばし、変換できなかったファイルが 1 件でもあれば 0 以外の
終了コードを返します。

**Export Text（`.txt`）。** あるいは Gwyddion でファイルを開き、**File > Save As** で
**「Export Text」**（プレーンテキストのデータ行列）を選ぶと、本ローダーはその `.txt`
を読み込みます。Gwyddion は行列を SI 単位（メートル）で、走査サイズと値の単位を記録
した小さなコメントヘッダ付きで出力し、本ローダーは両方を自動正規化します（高さを nm、
サイズを µm へ）。ヘッダのキー語は Gwyddion の UI 言語で書かれますが、英語
（`# Width`/`# Height`/`# Value units`）と日本語（`# 幅`/`# 高さ`/`# 値の単位`）の
両方を認識します（翻訳語ではなく値の構造で判定するため）。スキャンサイズを保持する
ため、エクスポート時は情報ヘッダを有効のままにしてください。無効の場合は GUI／CLI で
設定します。Bruker の `.spm` バイナリも同様に NanoScope からテキスト出力すれば、
上記の 1 列形式で読み込めます。

背景補正器（`afm_nanofiber_analyzer/bg_calibrator.py` の `BGCalibrator`）はラインスキャン AFM
一般の背景補正を実装しており、両フォーマットに適用されます。本手法は島津
SPM-9600 のスキャンを対象に開発され、歴史的に `BG_Calibrator_shimadzu` と
命名されていました。従来の import パスとクラス名は互換シム経由で引き続き
利用できます。

## 解析パイプライン

![AFM 高さ入力、GUI01 の前処理ステージ、`.b2z` バンドル、および後段の GUI 解析からなる共有ワークフロー。](figures/pipeline.png)

テキスト / CSV 出力は `afm_io.load_afm_text()` が、ネイティブな Gwyddion ファイルは
`gwy_io.load_gwy_image()` が読み込みます。いずれも GUI01 と `cli.py` が共有する
コードパスである `afm_nanofiber_analyzer.pipeline.process_file` に渡され、`BGCalibrator`、`Segmenter`、
`Skeletonizer`、`KinkDetector` をこの順に適用したうえで、入力 1 件につき圧縮
TreeStore バンドル `<input_stem>.b2z` と `<input_stem>_param.json` を 1 つずつ
書き出します。Plot Profiler（GUI02）、Fiber Morphology Statistics（GUI03）、
Fiber Tracker（GUI04）、Thumbnail Viewer（GUI05）はこれらのバンドルを読み込みます。
Bundle Editor（GUI06）はバンドルを 1 つ開き、手で修正したコピーを保存します。
上記のツールは、そのコピーも同じように読み込みます。

前処理パラメータは生成される `<input_stem>_param.json` に保存されます。
背景補正、二値化、細線化、キンク検出の設定が含まれ、背景補正方式、しきい値、
枝刈り長、キンク角度しきい値などを記録します。

### コマンドラインでのバッチ処理

同じパイプラインを GUI なしで `cli.py` から実行できます。`cli.py` は GUI01 と
同一のコードパスである `afm_nanofiber_analyzer.pipeline.process_file` を呼び出すため、同じ入力と
設定に対して CLI と GUI の解析配列・パラメータは一致します。`created_utc` など
実行ごとの来歴情報は当然異なります。スクリプトによるバッチ実行と再現可能な解析に
利用できます。

```powershell
# 既定の解析パラメータを編集可能な JSON テンプレートとして出力する。
python cli.py show-params > my_param.json

# 既定またはカスタマイズしたパラメータでファイルを処理する。
python cli.py process testdata\TunicateACTOCCNF.txt
python cli.py process scan.txt --params my_param.json --output-dir results --overwrite
```

`process` は入力 1 件につき `.b2z` バンドルと `_param.json` を 1 つずつ書き出し
ます。出力先は `--output-dir` を指定しない限り入力ファイルと同じ場所です。
出力が既に存在する入力は、`--overwrite` を付けない限りスキップされます。
`--save-original` を付けると、元の高さ画像が `original` キーとしてバンドルに
同梱されます。`--strict` を付けると、`--params` ファイル内の未知キーは無視
されずエラーになります。typo したキーが黙って既定値にフォールバックする事故を
防げます。`--format` は入力テキストのレイアウト（`multi-column` /
`single-column`）を明示指定します。自動判定がヘッダ内の数値ブロックに固定
されてしまう場合の回避手段で、確定したレイアウトは常にバンドルのメタデータ
（`input_format`）へ監査用に記録されます。`--scale-um` は物理スキャンサイズ
（X／幅、µm）をバンドルへ記録し、装置ヘッダから読み取った値を上書きします。
`--scale-y-um` で異なる Y（高さ）サイズを与えない限り両軸へ適用されます
（矩形スキャン対応）。省略時はヘッダのスキャンサイズがあればそれを使い、無ければ
スキャンサイズは保存されません。スキャンサイズはファイル単位で扱われるため、
異なるサイズのスキャンが混在するフォルダでも、バッチ共通の 1 値に頼らず正しく
処理できます。

### バンドルの検証

`.b2z` 契約（必須キー、配列形状、マスク値、キンク角の単位、形式バージョン）は
`afm_nanofiber_analyzer/bundle_schema.py` がコードとして定義しています。パイプラインは保存前に
全バンドルを検証し、計測層は読み込み時に検証します。`validate` は同じ検査を
任意のタイミングで実行します:

```powershell
python cli.py validate results\*.b2z
```

各バンドルは `OK`（形式バージョン、画素数（縦 × 横）、キンク数、来歴の有無を併記）
または `INVALID`（具体的な契約違反を列挙）として報告されます。いずれかの
バンドルが不適合のとき終了コードが非ゼロになるため、スクリプト化された
ワークフローのガードとして使えます。

### 背景推定の良否判定

3 種類の `bg_method` のどれが試料に合うかは事前には自明でないため、
`afm_nanofiber_analyzer/bg_quality.py` が結果を採点します。この指標は、どのスキャンを ML モデルの
学習に使う価値があるかを選別するために存在します。ML タスクの学習対象は古典
パイプラインの出力なので、背景補正が失敗したスキャンは誤ったラベルを供給します。
`bgquality` は手元にあるバンドルについて指標を報告します:

```powershell
python cli.py bgquality results\*.b2z --csv comparison.csv
```

バンドルごとに 3 行が出力されます。7 指標を圧縮した形です。

```text
[1/5] CNF0425_US0_20250428-162857_T.ssp .b2z (trendfill)
    halo = -0.037 nm (asym -0.075, at 12.000 px, wide +0.005)
    stripes = 0.002 / 0.004 nm (row/col)
    mask footprint = +0.124 nm
```

| 表示 | 指標 |
|---|---|
| `halo` | `halo_nm` |
| `asym` | `halo_asymmetry_nm` |
| `at ... px` | `halo_position_px` |
| `wide` | `halo_wide_nm` |
| `stripes` | `row_residual_nm` / `col_residual_nm` |
| `mask footprint` | `mask_footprint_nm` |

`at n/a px` は有意な極値が見つからなかったことを表し、`halo` がちょうど
`+0.000` になるのも同じ理由です（探索は実行され、ハローが無かった）。
`mask footprint` の行は、繊維マスクを作らない `tophat` では省略されます。
`--csv` は同じ 7 指標を丸めずフルネームの列で、1 バンドル 1 行として書き出します。

素の `bgquality` は各バンドルを自身の繊維マスクで採点します。単一実行を見る用途
にはこれが適切です。**同一スキャンに異なる設定を適用したもの同士を比べる場合は、
`--union-mask` か後述の `bgcompare` を使ってください。** そうしないと縞残差が
別々の基板マスク上で計算され、比較になりません。

指標は毎回バンドルから計算し、意図的にバンドルへ保存しません。バンドルが既に
保持する配列とパラメータから厳密に再現できるため、保存しても 1 ファイルあたり
約 1 秒の節約にしかならない一方、古い定義の指標値を読み戻して現行の値と区別
なく比較してしまう余地を生むためです。

測定する欠陥は 3 つです。いずれも他の 2 つが正常を示す状況で実際に発生する
ことが確認されており、それぞれ対処法が異なります。

**繊維の脇のハロー**。繊維近傍で背景推定が誤っていることによります。`halo_nm`
は `global_threshold`（既定 0.3 nm）と比較して読みます。これを超える残留は、
実際の繊維に並走する偽ファイバーとして二値化されます。

| 指標 | 意味 |
|---|---|
| `halo_nm` | 残った高さ（正）または過剰減算（負）。探索して何も見つからなければちょうど `0.0`。 |
| `halo_asymmetry_nm` | 片側が溝、反対側が尾根。この反対称アーティファクトは両側をまとめる統計量では 0 に相殺されるため、専用の数値が必要。 |
| `halo_position_px` | 欠陥がピークを取る繊維からの距離。繊維に密着したハローはマスク境界を、より外側のものは平滑化窓を示唆する。 |
| `halo_wide_nm` | 断面より広いハロー。断面自身の参照レベルごと引きずるため、これが無ければ「ハロー無し」と読まれてしまう。 |

**縞残差**。背景モデルが除去しきれなかったライン間オフセットによります。
`row_residual_nm` と `col_residual_nm` は横縞・縦縞の強さで、これらも
`global_threshold` と比較し、かつ**対で**読みます。比が大きければ縞の向きが
分かり、したがってどの `spline1d_axis` が効くかが決まります。

**マスク足跡**。補正器の繊維マスクを過剰に膨張させ、実在する基板構造まで背景
プールから除外してしまうことによります。モデルがその構造を再現できなくなり、
繊維が背景に対して浮きます。`mask_footprint_nm` は膨張半径に残る段差です。
繊維マスクを作らない `tophat` では未設定になります。

ハロー検出は、スケルトン上の各点で局所繊維方向に垂直な断面を標本化し、
二値化マスクを一切参照しません。繊維に並走するハローはその繊維の二値化成分へ
併合されてしまい、マスクを基準にした測定からは見えなくなるためです。

ハローは、断面の微分から特定した極値——繊維の頂点、そして曲面が下降を止める
転回点——で測ります。経験則で置いた帯を平均する方式は実際の対象と部分的にしか
重ならず、最も重要な大きなハローほど過小評価するためです。高さと併せて繊維から
の距離も報告します。

制約を 1 つ把握しておいてください。繊維に十分近い*正の*ハローは斜面の減衰を
緩やかにするだけで、プロファイルは単調なままとなり、ハローと繊維裾を分離する
特徴が現れません。この場合 `halo_nm` はちょうど `0.0` を返します。これが正直な
答えですが、その系統的なケースは `mask_footprint_nm` と `halo_wide_nm` が
カバーするので、併せて確認してください。同じ距離にある溝は必ずプロファイルを
転回させるため検出されます。

各断面がどこまで届くかは固定画素数ではありません。繊維幅は断面自身から
（ハローの影響を受けないよう半値で）測り、標本化長はその幅とマスク膨張半径に
応じて伸びます。画像が小さすぎてそこまで届かない場合は、標本化していない対象を
報告する代わりに `warnings` へ記載します。

総合スコアは意図的に用意していません。これらを 1 つの数値へまとめるには
物理的根拠のない重みが必要になるからです。個別に読み、1 つの値を絶対的な
誤差量として解釈するのではなく、同一画像上で方式を比較してください。入力が
`bg_method` だけ異なる同一ファイルの実行群である場合は、`--union-mask` を
付けると全入力が同一の画素集合で採点されます。

### 2 つの処理条件の比較

2 つの設定のどちらを採るかは、同じ入力に両方を走らせて比較して決めます。
`bgcompare` はファイル名でバンドルを対にし、両者を同一の画素集合で採点し、
ファイルごとに画像パネルを出力します:

```powershell
python cli.py bgcompare results_trendfill results_spline1d --output-dir compare --csv compare.csv
```

次の 2 つは常に出力され、省略できません。どちらも、省いた結果として誤った
結論が自信をもって述べられる経路だからです。

- **繊維の母集団を分割**します（実繊維と、それより短い断片。境界は
  `--min-fiber-um`、既定 1 µm）。悪い設定は通常、実繊維を劣化させるのではなく
  1 nm 未満の短い誤検出を*追加*するため、全体をまとめた中央値だけが崩れ、実繊維は
  無傷のままになります。同梱スキャンの 1 件では、`mask_dilation` 3 → 12 は
  合算すると高さ −85% の崩壊に見えますが、1 µm 以上の繊維では −1.4% で、偽の
  断片が 160 個増えていただけでした。
- **補正済み・二値化・細線化の各画像**を固定表示レンジで並べて描画します。
  繊維数 2 対 8 という数値は「繊維が失われた」と読めますが、画像を見れば両方の
  繊維が無傷だと分かります。

### コマンドラインでのファイバー計測

GUI04 が表示するファイバー単位の計測値は `measure` で、GUI03 が使う
スケルトン画素高さは `heights` で取得できます。どちらも GUI と同じ解析層
`afm_nanofiber_analyzer.measure` を使います。GUI04 で全件をフィルターなしに出力した CSV は、
同じバンドルとスケールに対する `measure` と同じ writer を使うためバイト単位で
一致します。高さフィルターが有効な GUI04 の出力は、意図どおりフィルター後の
ファイバー部分だけを含みます。

```powershell
# ファイバーごとの統計値（長さ、高さ中央値/最大値、端点数、キンク数）。
# --scale-um は任意です。省略時は各バンドルに記録された走査範囲を使います。
# 走査範囲が記録されていない古いバンドルでは明示的に指定してください。
# サンプリング間隔（nm/px）は軸ごとに解決されるため、矩形スキャンでは --scale-y-um を追加します。
python cli.py measure results\*.b2z
python cli.py measure results\*.b2z --scale-um 2.0
python cli.py measure results --scale-um 2.0 --output-dir stats
python cli.py measure results\*.b2z --scale-um 5.0 --scale-y-um 2.5

# スケルトン画素の高さ値（GUI03 の高さヒストグラムの元データ）。
python cli.py heights results --output heights.csv

# 全ファイバーの高さプロファイル（GUI04 のプロファイル図の元データ）。
# --curated を付けると GUI04 で保存した除外と連結を反映します。
python cli.py profiles results --curated --output profiles.csv
```

`measure` はバンドル 1 件につき `<stem>_fibers.csv` を 1 つ書き出します。列は
`index`、`length_nm`、`height_median_nm`、`height_max_nm`、`ep_count`、
`kink_count`、`kink_angles_deg`（セミコロン区切りの度数値）、`straightness`、
`height_p90_nm`、`apparent_width_nm`、`width_measured`（幅を繊維から読めたとき
1、代替値を使ったとき 0）、`line_reliable_fraction`、`unjudged_count`、
`touches_frame`、`cut_end_count`、`frame_weight`、`unjudged_bridge_count`（折れの区間が連結の
橋渡し部にかかるため判定しなかった折れの数）、`bridge_excluded_nm`（橋渡し部がキンク
密度の分母から除いた長さ）です。`measure` は連結を適用しないので、この 2 列は 0 になり、
値が入るのは GUI04 の出力の連結フィブリルです。各行の末尾には、長さを計測した走査範囲
`scale_x_um`、`scale_y_um`（µm）と `scale_source` が入ります。`scale_source` は、それが
バンドルに記録された走査範囲なら `recorded`、`--scale-um` で別の値を与えたとき、または
バンドルに記録が無く値を入力したとき（`--scale-um`、または GUI04 の入力欄）は `entered` です。
以前の列構成も読み戻せます。`heights` は
バンドルごとの要約を表示し、`--output` を付けると縦持ち形式の CSV
（`bundle`、`height_nm`）を書き出して、外部ツールでの再グループ化・再ビニング
に利用できます。`profiles` は、各ファイバーに沿った点ごとに 1 行の縦持ち CSV を
1 つ書き出します。列は `bundle`、`fiber_index`、`point_index`、`length_nm`
（ファイバーの中心線に沿った始点からの距離）、`height_nm`、`used_in_stats`
（GUI04 のプロファイル図で破線になる所、つまり高さ統計が外す標本で 0）、`kink`
（キンクの点で 1）と、`measure` と同じスケールの 3 列です。GUI04 は同じファイルを、
一覧で選択中のファイバー、一覧の全ファイバー、または個別表示ウインドウで表示中の
ファイバーについて書き出します。`--curated` を付けないと各スケルトン断片が 1 本の
ファイバーになり、付けるとファイバーとその `fiber_index` は高さフィルターなしの
GUI04 のファイバー一覧と同じになります。保存した連結が再解析より前のものである
バンドルは失敗として報告されます。フォルダを引数に渡すと、フォルダ直下の全バンドルに
展開されます。

### テストの実行

テストスイートは pytest を使用し、pytest-xdist による並列実行を前提としています
（`pyproject.toml` に `-n auto` が設定されているため、両パッケージが必要です。
前述の editable `[dev]` インストールでも両方導入されます）。単体テストは小さな
合成入力で実行され、統合テストと厳密回帰テストは同梱の実測スキャンを処理し、
出力を記録済みの基準値と比較します。

```powershell
python -m pip install pytest pytest-xdist
python -m pytest tests/
python -m pytest tests/ -m "not slow"   # 実測スキャンの統合テストをスキップ
```

GUI テストは各プラグインのウィンドウを構築し、さらに GUI01 を一括解析まで駆動
するため、表示装置を必要とします。Windows やデスクトップセッションのある環境では
上記スイートの一部として実行され、ヘッドレス環境では自動的にスキップされます。
CI では Linux 上で仮想フレームバッファを介して実行します。

```bash
xvfb-run -a python -m pytest tests/
```

### 解析アルゴリズムの解説

[`docs/algorithms.ja.md`](docs/algorithms.ja.md) は、前処理 4 段階（背景補正・
二値化・細線化・キンク検出）が実際に何をしているか、各パラメータが何を変える
か、そしてなぜその判断がなされたかを、ソースへの参照付きで説明します。本
ソフトウェアが報告する数値を、再現するだけでなく自分で説明する必要があるとき
に参照してください。英語版は [`docs/algorithms.md`](docs/algorithms.md) です。

[`docs/validation.ja.md`](docs/validation.ja.md) は、同梱スキャンと合成データで
各段が何をしたか、いくつかの既定値をどの結果を見て選んだかをまとめています。
そこの数値はすべて、それを測ったデータについての記述であり、アルゴリズムの
性質ではありません。英語版は [`docs/validation.md`](docs/validation.md) です。

この文書はコードとの一致が機械的に保たれています。
`tests/test_algorithm_docs.py` が、文書の挙げる全シンボルの実在、全解析
パラメータの記載を検証し、さらにアルゴリズム 4 モジュールを指紋化するため、
計算内容が変わると説明を見直すまでテストスイートが失敗します。

[`docs/history.ja.md`](docs/history.ja.md) は、同じ各段階とファイバーの中心線を、
版 1.0.0 からコミット `c43409b` まで追い、各変更が同梱スキャンで何をもたらしたかを
示します。キンク検出は、著者 2 人が手で付けたキンクの印で採点しています。本
ソフトウェアの版によって結果が異なるときに参照してください。図と、記述の裏付けと
なる測定値は `scripts/make_history_figures.py` が作ります。英語版は
[`docs/history.md`](docs/history.md) です。

[`docs/gui03_statistics.ja.md`](docs/gui03_statistics.ja.md) は、GUI03 が報告する
統計、すなわち各集計単位で 1 標本とは何か、要約統計量、輪郭長の枠補正、群間検定を、
それを計算するコードと、従っている既発表の手法の参考文献とともに説明します。
`scripts/check_gui03_docs.py` が、そのコード片をコードと照合します。英語版は
[`docs/gui03_statistics.md`](docs/gui03_statistics.md) です。

### API ドキュメント

`afm_nanofiber_analyzer/` 以下のモジュールは Sphinx でドキュメント化されており、docstring から
API リファレンスが生成されます。上記のアルゴリズム解説と同じサイトに収録され
ます。公開版は `.github/workflows/docs.yml` が `main` からビルドし、
GitHub Pages で配信します。

ローカルでビルドするには、`docs` エクストラをインストールし、**`docs/`
ディレクトリを作業ディレクトリにして** Sphinx を実行します。作業ディレクトリが
重要なのは、日英併記の docstring 中でインラインマークアップを日本語に隣接させる
ことを許可しているのが `docs/docutils.conf` だからです。

```powershell
python -m pip install -e ".[docs]"
cd docs
python -m sphinx -b html . _build/html
```

生成物の入口は `docs/_build/html/index.html` です。

## データ形式

現在の解析出力は、入力ファイルごとに 1 つの `.b2z` バンドルです。
バンドルは `afm_nanofiber_analyzer/blosc2_io.py` が `blosc2.TreeStore` を使って書き込みます。
本プロジェクトのコードなしでもバンドルを読めるよう、以下にレイアウトを
文書化しています。また `cli.py export` で標準形式へ変換できます
（本節末尾を参照）。

GUI01 は次の配列キーを書き込みます。

| キー | shape | 内容 |
|---|---|---|
| `calibrated` | `(H, W)` | 背景補正済み AFM 高さ画像。浮動小数点、単位は nm。 |
| `binarized` | `(H, W)` | ナノファイバー二値マスク（非ゼロ = 繊維）。 |
| `skeletonized` | `(H, W)` | 細線化されたファイバー画像（非ゼロ = 中心線）。 |
| `bp` | `(H, W)` | 骨格上の分岐点マスク（非ゼロ = 分岐点）。 |
| `ep` | `(H, W)` | 骨格上の端点マスク（非ゼロ = 端点）。 |
| `kp` | `(2, N)` | キンク点のピクセル座標。座標規約は下記参照。 |
| `dp` | `(2, M)` | 形式 1.0 のキンク規則がキンクを判定した折れ線の頂点。形式 1.1 以降の規則は線を分解しないため、空（`M` = 0）で書きます。 |
| `ka` | `(N,)` | キンク内角（ラジアン）。`kp` の各列に 1 つ対応。探針が頂点を丸める半幅の外側で折れの両脇に読んだ 2 本の腕のなす角です（`docs/algorithms.ja.md` の §4.3 を参照）。 |
| `ke` | `(N,)` | 各キンクを判定した超過回転（ラジアン）。`kp` の各列に 1 つ対応。折れを中心とする ±0.75 W の区間（折れの区間）での回転のうち、そのすぐ外側の前後の区間での繊維自身の曲率で説明できない分です。形式 1.1 から書きます。 |
| `up` | `(2, K)` | キンク規則が繊維の端から見かけ幅 1.5 本分以内で測ったため判定しなかった折れ。座標規約は下記参照。GUI04 は灰色の中空の円で描き、数には入れません。形式 1.1 から書きます。 |
| `original` | `(H+1, W+1)` | 生の高さ画像（nm）。元データ保存を指定した場合のみ存在。 |

1 つのバンドル内の画像系配列はすべて同じ `(H, W)` を持ちます。背景補正器が
各軸 1 画素分トリミングするため、`H` と `W` は生入力サイズより 1 小さく
なります（`original` が存在する場合はそれより 1 小さい値です）。

座標規約: `kp[0]`・`dp[0]`・`up[0]` が x（列）インデックス、`kp[1]`・`dp[1]`・
`up[1]` が y（行）インデックスです。いずれも `calibrated` 画像上の 0 始まりのピクセル
位置で、例えば `calibrated[kp[1][i], kp[0][i]]` が i 番目のキンクの高さに
なります。

各バンドルはルートメタデータ（blosc2 `vlmeta`）も保持します。

| キー | 内容 |
|---|---|
| `params` | 解析パラメータ辞書。`<input_stem>_param.json` と同一内容。`kinkangle_deg` は読み戻して使用します（後述）。`kink_decompose_px` は形式 1.0 のバンドルでのみ読み戻して使用します。それ以外のフィールドは来歴情報です。 |
| `version` | バンドル形式バージョン（現在は `"1.8"`。キンクのしきい値に届かなかった折れを保存しない。`"1.6"` と `"1.7"` のバンドルにある `wp`・`wa`・`we`・`weak_bend_floor_deg` は無視する。`"1.7"` 以降は断面をトラック点について対称に標本化し、断面の一方の側を優先せずに繊維の頂点へ上るため、中心線と、そこから読む曲率とキンクはすべて、繊維を追跡した向きに依存しない。`"1.6"` 以前のバンドルは一方の側を優先する上り方で置かれており、そのとおりに読む。`"1.6"` 以降のキンク規則は、しきい値ではなく超過回転 10° の固定の下限まで候補の折れを探す。`"1.5"` 以降は見かけ幅 W を、繊維に合わせて広がる断面の範囲で読むため、多くの画素にまたがる繊維も細く測られない。`"1.4"` のバンドルは固定の ±12 px の範囲で判定されており、そのとおりに読む。`"1.4"` 以降は見かけ幅 W を、各断面の基準と、トラック点から坂を上って最初に着く極大、すなわち繊維自身の頂点との中間のレベルで読むため、繊維が自身の極大を持つ限り、隣の高い繊維が W を読むレベルを決めることはない。`"1.1"`〜`"1.3"` のバンドルは断面全体の最大値との中間で判定されており、そのとおりに読む。`"1.3"` 以降は中心線とキンクを走査の実空間の幾何で計算するため、X と Y のサンプリング間隔（nm/px）が違う走査でも角度は試料上のものになる。`"1.2"` のバンドルは画素座標の幾何で計算されており、そのまま画素座標で読む。`"1.1"` のバンドルは半値中点線に沿って、`"1.0"` のバンドルは再解析するまでスケルトントラックに沿って計測する）。 |
| `centerline` | キンクを判定し、ファイバーを計測する中心線。`centerline_method` の値のいずれか。形式 1.2 から必須。読み取り側は必ずこの線でファイバーを組み立て、既知の線を示していない 1.2 以降のバンドルは拒否する。 |
| `software_version` | バンドルを書き出したアプリケーションのリリース。 |
| `input_file` | 処理した入力ファイルのベース名。 |
| `input_sha256` | 入力ファイル内容の SHA-256 ダイジェスト。 |
| `created_utc` | 処理日時（ISO 8601、UTC）。 |
| `input_format` | 入力の解釈方法。テキスト入力は `kind`、`skiprows`、`n_cols`、`encoding`、ネイティブ `.gwy` は `kind="gwy"` と選択チャンネルの id、タイトル、値軸単位を記録。 |
| `spatial_calibration` | 物理スキャンサイズ。`scan_size_x_um`、`scan_size_y_um`、`source`（`input_header` / `manifest` / `manual`）。スキャンサイズが判明している場合のみ存在します。 |
| `apparent_width` | キンク規則が長さを尺度付けした見かけ幅 W。追跡した成分にわたる `median_px`、`component_count`、および成分の断面から幅が得られず固定値を代用した `fallback_count` と `fallback_px`。バンドルのキンクを判定した物理尺度です。 |
| `pixel_lengths_nm` | 2.0.x がスキャンサイズの判明している走査について書いたバンドルにだけあります。画素単位の各設定がその走査で何 nm にあたったかの記録です。このリリースは書かず、読み取り側も使いません。同じ値は `params` と `spatial_calibration` から求まります。 |

来歴キー（`software_version`、`input_file`、`input_sha256`、`created_utc`、
`input_format`、`spatial_calibration`、`apparent_width`、`pixel_lengths_nm`）は
任意です。旧リリースが書いたバンドル
には存在しないため、読み取り側は必須として扱わないでください。
`spatial_calibration` が存在する場合、`measure` と GUI04 はスケールの既定値を
その記録値とするため、ファイバー長がバンドル単体で再現できます。

`params` 内のキンクしきい値は、単なる来歴情報ではなく読み戻して使用します。
GUI04 は、バンドルに含まれないトラックを組み立てるたびにキンク点を再計算します
（断片から再結合したフィブリル、高さフィルターで切り出したサブファイバー）。
それらのファイバーは、キンクをバンドルからそのまま受け取ったファイバーと並べて
表示・計測されます。`kinkangle_deg` をバンドルから取ることで、1 枚の画像の中の
規則が 1 つに保たれます。`kink_decompose_px` はもう解析に影響しません。形式 1.0 の
バンドルは以前の折れ線規則で判定されているため、GUI04 がその中でフィブリルを
組み立て直すときには、記録された値を今も適用します（`docs/algorithms.ja.md` の
§4.6 を参照）。しきい値が記録される前に書かれたバンドルには当該項目が存在せず、
その場合はその実行が使った値へフォールバックします。

GUI01 は解析パラメータとして `<input_stem>_param.json` も書き込みます。
生 AFM 画像は、元の入力ファイルから再読み込みできるため、既定では
バンドル内に複製しません。

### 手で編集したバンドル

Bundle Editor（GUI06）が保存したバンドルは、上記の配列キーと同じ形式バージョンを
持ち、解析が書き出したバンドルには無い次の 3 つが加わります。

| 場所 | キー | 内容 |
|---|---|---|
| メタデータ | `manual_edit` | 保存 1 回につき 1 件の記録を、古い順に並べたリスト。記録には、手で変更した内容を持つ結果（`edited_layers`）、計算の元になるものが変わったあと計算し直していなかった結果（`stale_layers`）、そのセッションで再実行した段階（`rerun_stages`）が入ります。結果の名前は `fiber_mask`、`calibrated`、`binarized`、`skeletonized`、`kinks`、段階の名前は `mask`、`bg`、`binarize`、`skeletonize`、`kink` です。あわせて、編集の元になったバンドル（`source_bundle`、`source_sha256`）、時刻（`edited_utc`）、リリース（`software_version`）、名前が入力された場合は `editor` を記録します。 |
| メタデータ | `kink_arms` | 人が角度を決めたキンクの一覧。各項目は `[kink_x, kink_y, first_x, first_y, second_x, second_y]` で、キンクの画素と、腕の端として選んだ 2 つのスケルトン画素です。これらのキンクでは、`ka` は 2 本の腕のなす角、`ke` は π からそれを引いた値です。それ以外のキンクは、キンク規則が保存した値を保ちます。 |
| 配列 | `fiber_mask` | `(H, W)`、非ゼロ = マスクした画素。背景補正のリッジマスクで、そのバンドルのものだと分かっているときに保存します。セッション中に編集・検出・使用した場合、開いたバンドルがそれを保存していた場合、やり直した背景補正がそのマスクで保存済みの高さを再現した場合です。読み込むのは GUI06 だけです。 |

`manual_edit` があることは、そのバンドルがもはや入力ファイルと `params` だけからは
再現できないことを示します。これらのキーでは形式バージョンを上げません。GUI01 の
バンドルの配列は、キー・形状・単位のいずれも変わらないためです。`cli.py validate` は
編集済みバンドルを受け付け、`cli.py export` は追加分も他のキーと一緒に書き出します。

### バンドルを標準形式へエクスポートする

`.b2z` はプロジェクト固有のコンテナです。解析結果を本プロジェクト外で
利用する場合は、バンドルを標準形式へエクスポートします。

```powershell
python cli.py export results\*.b2z                # バンドルごとに 1 つの .npz
python cli.py export results\*.b2z --format csv   # 配列キーごとに 1 つの CSV
```

どちらの形式でも、バンドルのメタデータを保持する `<stem>_meta.json` が
併せて出力されます。NumPy `.npz` アーカイブは Python、MATLAB、R、Julia の
標準的なツールで読み込めます。

## アーキテクチャ

このアプリケーションは、GUI プラグインと再利用可能な解析モジュールを分離しています。

- `Main.py` は `guis/` 内の GUI プラグインを検出して起動します。
- `guis/` にはユーザーが操作する tkinter ツールが入っています。
- `afm_nanofiber_analyzer/` には AFM 入出力、背景補正、二値化、スケルトン処理、キンク検出、
  ファイバーコンテナ、バンドル入出力、翻訳、共通 UI ヘルパーが入っています。

GUI01 は解析対象の入力ファイルごとに、圧縮された `.b2z` バンドルを 1 つ
出力します。後段の GUI は、このバンドルを直接読み込みます。GUI06 は、手で修正した
バンドルを別名で保存し、GUI01 が書いたバンドルには上書きしません。

## 主なディレクトリ構成

```text
AFM_Nanofiber_Analyzer/
|-- Main.py
|-- cli.py
|-- babel.cfg
|-- build.py
|-- check.py
|-- prepare_translate_catalogs.py
|-- pyproject.toml
|-- requirements.txt
|-- requirements.lock.txt
|-- requirements-ml.txt
|-- run_venv.bat
|-- run_conda.bat
|-- run_venv.sh
|-- run_conda.sh
|-- guis/
|   |-- GUI00_Format_Converter.py
|   |-- GUI01_Image_Preprocessor.py
|   |-- GUI02_PlotProfiler.py
|   |-- GUI03_Fiber_Morphology_Statistics.py
|   |-- GUI04_Tracking_fiber.py
|   |-- GUI05_Thumbnail_Viewer.py
|   |-- GUI06_Bundle_Editor.py
|   |-- GUI07_ML_Model_Trainer.py
|   |-- GUI08_ML_Model_Compare.py
|   |-- GUI09_ML_Connect_Annotator.py
|   |-- GUI10_ML_Mask_Annotator.py
|   `-- __init__.py
|-- afm_nanofiber_analyzer/
|   |-- afm_io.py
|   |-- bg_calibrator.py
|   |-- bg_calibrator_shimadzu.py
|   |-- bg_mask_filter.py
|   |-- blosc2_io.py
|   |-- bundle_edit.py
|   |-- bundle_schema.py
|   |-- fiber.py
|   |-- fiber_tracking_image.py
|   |-- gwy_convert.py
|   |-- gwy_io.py
|   |-- imp_tools.py
|   |-- kink_detector.py
|   |-- measure.py
|   |-- ml_connect_dataset.py
|   |-- ml_connect_features.py
|   |-- ml_connect_labels.py
|   |-- ml_dataset.py
|   |-- ml_features.py
|   |-- ml_mask_labels.py
|   |-- ml_model.py
|   |-- ml_schema.py
|   |-- ml_train.py
|   |-- pipeline.py
|   |-- plugin_launch.py
|   |-- processed_image.py
|   |-- segmenter.py
|   |-- skeletonizer.py
|   |-- translator.py
|   |-- ui_tools.py
|   `-- __init__.py
|-- tests/
|-- locale/
|   |-- English/
|   |   `-- LC_MESSAGES/
|   |-- Japanese/
|   |   `-- LC_MESSAGES/
|   `-- Chinese/
|       `-- LC_MESSAGES/
|-- assets/
|   `-- afm_symbol.png
|-- figures/
|   |-- gui01.png
|   |-- gui02.png
|   |-- gui03.png
|   |-- gui04.png
|   |-- guis.png
|   `-- pipeline.png
|-- README.md
`-- README.ja.md
```

Windows の `.bat` 補助スクリプトは、意図的に ASCII のみにしています。UTF-8 の
バッチファイルに日本語コメントを書くと、`cmd.exe` がシステム既定のコードページで
誤読し、文字化けした断片をコマンドとして実行することがあります。そのため、
日本語の保守メモは `README.ja.md` などの Markdown 文書に残します。

## 主なモジュール

| モジュール | 主な内容 |
|---|---|
| `afm_nanofiber_analyzer/afm_io.py` | ヘッダー、列数、エンコーディングを自動検出する AFM テキスト / CSV ローダー。形式の明示指定とレイアウト整合検証に対応。 |
| `afm_nanofiber_analyzer/bg_calibrator.py` | `trendfill`、`tophat`、`spline1d` 背景補正方式を持つ `BGCalibrator`。（`inpaint` は `trendfill` の旧名で、保存済みパラメータファイルでは引き続き受け付けられる。`spline2d` は 1.0.0 より後に削除された。）`BGCalibrator.calibrate_with_mask` は、検出したマスクの代わりに与えられた繊維マスクで補正をやり直す（GUI06 用）。 |
| `afm_nanofiber_analyzer/bg_calibrator_shimadzu.py` | 従来名 `BG_Calibrator_shimadzu` を import 可能に保つ互換シム。 |
| `afm_nanofiber_analyzer/bg_mask_filter.py` | 背景段の繊維マスク整形処理（微小成分の除去と膨張）を外部で生成したマスクへ適用する。背景マスクモデルの予測を、パイプラインが実際に使う段で古典マスクと比較できるようにする。 |
| `afm_nanofiber_analyzer/blosc2_io.py` | Blosc2 配列保存と `.b2z` TreeStore バンドルの入出力ヘルパー。 |
| `afm_nanofiber_analyzer/bundle_edit.py` | Bundle Editor（GUI06）の、GUI に依存しない状態。バンドルの元データを探してリッジマスクを計算し直す（`load_edit_session`）、マスクとキンクの手での編集（元に戻す機能付き）と、編集した結果を入力にした解析段階の再実行（`BundleEditor`、`KinkEditor`）、`manual_edit` の記録を付けた編集済みバンドルの保存（`save_edited_bundle`）。 |
| `afm_nanofiber_analyzer/bundle_schema.py` | `.b2z` 契約の実行可能スキーマ。必須キー、配列形状、値域、単位、座標規約、形式バージョンを定義し、`validate_bundle` が書き込み時と読み込み時に強制する。 |
| `afm_nanofiber_analyzer/connect_selection.py` | バンドル横の `<stem>_connect.json` に保存するファイバー連結結果。GUI04 が書き出し、`afm_nanofiber_analyzer/measure.py` が適用する。保存するのは、どの断片がどの順序と向きで繋がっているか。断片はアンカー画素で指し、見つけた骨格の指紋を添えるため、再解析されたバンドルは、既に持っていない骨格を記述したプランで計測されるのではなく拒否される。連結が自動か手動かは意図的に記録しない。 |
| `afm_nanofiber_analyzer/fiber.py` | ファイバー形状、高さプロファイル、キンクインデックス、端点インデックスを保持する不変 `Fiber` dataclass。 |
| `afm_nanofiber_analyzer/fiber_connector.py` | 交差・分岐で分断された骨格断片を 1 本のフィブリルへ再結合する。探索（`plan_from_auto_connect`）と構築（`build_connected_fibers`）に分割し、探索が到達した決定を保存して、再探索なしに組み立て直せるようにしている。`connection_candidates` は GUI04 の手動連結を支える。 |
| `afm_nanofiber_analyzer/group_compare.py` | GUI03 用の群間比較。全ペアに Holm 補正を適用した Mann-Whitney U 検定、2 標本 KS 検定、および標本数とともに増大しない効果量として Cliff's delta を提供する。 |
| `afm_nanofiber_analyzer/fiber_selection.py` | バンドル横の `<stem>_excluded.json` に保存する手動ファイバー除外。GUI04 が書き出し、`afm_nanofiber_analyzer/measure.py` が適用する。除外はリストのインデックスではなく除外対象のトラック上のアンカー画素であり、ファイバー連結による採番変更後も意味を保つ。 |
| `afm_nanofiber_analyzer/fiber_tracking_image.py` | GUI04 が GUI01 のバンドル出力からファイバーを再構築・追跡するための `FiberTrackingImage`。 |
| `afm_nanofiber_analyzer/gwy_convert.py` | 本ソフトが読めないファイルを Gwyddion の `gwyconvert`（任意依存 `convert`）で `.gwy` へ変換する処理。GUI00 と `cli.py convert` が共有する。拡張子による対象の選択、`<元のファイル名>_converted.gwy` への出力、既存の出力の省略、長さ単位のチャンネルを持たない結果の除外を行う。 |
| `afm_nanofiber_analyzer/gwy_io.py` | ネイティブな複数チャンネル Gwyddion `.gwy` を遅延読み込みし、チャンネル選択、長さチャンネルの nm 換算、走査範囲抽出を行うローダー。 |
| `afm_nanofiber_analyzer/imp_tools.py` | スケルトン形態処理、端点・分岐点検出、線追跡、経路距離変換のヘルパー。 |
| `afm_nanofiber_analyzer/kink_detector.py` | 追跡されたスケルトン成分からキンク点を検出する `KinkDetector`。 |
| `afm_nanofiber_analyzer/measure.py` | `.b2z` バンドルに対する GUI 非依存のファイバー計測。`measure_bundle`、ファイバーごとの `FiberStats`、`collect_fiber_stats`（複数バンドルにまたがるファイバー単位統計）、`isolated_fiber_flags`（他のファイバーに接していないファイバーの判定）、スケルトン画素高さの収集、および GUI03/GUI04 と `cli.py` が共有する CSV 書き出し。 |
| `afm_nanofiber_analyzer/ml_connect_dataset.py` | バンドルとそのラベル sidecar から断片ペアの教師データセットを構築する。画像単位でグループ化し、標本になるのは判断済みの候補のみ。 |
| `afm_nanofiber_analyzer/ml_connect_features.py` | 候補となる断片端ペアの順序非依存な特徴抽出。隙間に沿って標本化した高さ（古典的な距離・角度ルールが使わない証拠）を含む。 |
| `afm_nanofiber_analyzer/ml_connect_labels.py` | 連結ラベル sidecar の実行可能な契約。判定の語彙、ハッシュによる骨格への結び付け、検証。依存は標準ライブラリと NumPy のみ。 |
| `afm_nanofiber_analyzer/ml_dataset.py` | ML の各タスク（二値化・背景マスク・背景面）向けに `.b2z` バンドルから画素単位の教師データを構築する。画像単位のグループ化、クラス均衡化、生画像と処理済み画像の 1 画素整列を行う。依存は NumPy とパイプラインのみ（scikit-learn 不要）。 |
| `afm_nanofiber_analyzer/ml_features.py` | 画素単位のマルチスケール特徴抽出（平滑化高さ・勾配・ラプラシアン・ヘッセ固有値）と画像ごとのロバスト正規化。ML 前処理ステージで共有する。 |
| `afm_nanofiber_analyzer/ml_mask_labels.py` | マスク修正 sidecar の実行可能な契約。3 値の編集レイヤ、ハッシュによる修正対象画像への結び付けと名前によるベースマスクへの結び付け、検証。完成マスクではなくパイプラインのマスクとの差分を保存するため、人が判断した画素と未検分の画素を区別できる。依存は NumPy と `afm_nanofiber_analyzer/blosc2_io.py` のみ。 |
| `afm_nanofiber_analyzer/ml_model.py` | モデルファイル（拡張子はタスク別）の保存・読み込み・実行。学習済み分類器を ONNX へエクスポートし manifest とともに格納し、ONNX 推論を行う。読み込み時に manifest・ONNX の SHA-256・特徴仕様を検証し、ML ランタイムは遅延 import する。 |
| `afm_nanofiber_analyzer/ml_schema.py` | モデルファイル契約の実行可能スキーマ。アーカイブ構成、manifest キー、タスク／フレームワークの語彙、タスク別の拡張子、`validate_manifest`。依存は標準ライブラリのみ。 |
| `afm_nanofiber_analyzer/ml_train.py` | 決定木モデル（`RandomForest` / `HistGradientBoosting`）の学習とグループ考慮の交差検証。分類器として、背景面では回帰器として動作する。scikit-learn は学習専用の依存。 |
| `afm_nanofiber_analyzer/pipeline.py` | `ProcParams` パラメータスキーマ、ステージ構築、および GUI01 と `cli.py` が共有する GUI 非依存のパイプライン駆動関数 `process_file`。`.b2z` 契約自体は `afm_nanofiber_analyzer/bundle_schema.py` にあります。 |
| `afm_nanofiber_analyzer/plugin_launch.py` | GUI プラグインを `Main.py --run-plugin` 経由で別プロセスとして起動し、必要ならファイルを渡す。多数のファイルは一覧ファイルで渡す。ランチャー、解析結果を GUI02・GUI03・GUI04 で開く GUI01 のボタン、選択したバンドルを GUI02・GUI03・GUI04 で開く GUI05 のボタンが使う。 |
| `afm_nanofiber_analyzer/processed_image.py` | GUI01 の前処理パイプラインで使う `ProcessedImage` コンテナ。 |
| `afm_nanofiber_analyzer/segmenter.py` | 背景補正済み AFM 画像からナノファイバー二値マスクを作成する `Segmenter`。 |
| `afm_nanofiber_analyzer/skeletonizer.py` | 二値マスクを細線化し、枝刈りとスケルトン成分ラベル付けを行う `Skeletonizer`。 |
| `afm_nanofiber_analyzer/translator.py` | gettext の言語選択ヘルパー。 |
| `afm_nanofiber_analyzer/ui_tools.py` | GUI プラグインで共有する tkinter、matplotlib、ログ、ダイアログ、出力ヘルパー。 |

## GUI プラグインを追加する

1. `guis/` の下に Python ファイルを追加します。
2. ファイル上部付近にリテラルな `PLUGIN_INFO` 辞書を定義します。
3. 型付きの `main() -> None` エントリーポイントを定義します。

例:

```python
PLUGIN_INFO = {
    "name": "My Tool",
    "description": "Short launcher-facing description.",
}


class App(tk.Tk):
    ...


def main() -> None:
    app = App()
    app.mainloop()


if __name__ == "__main__":
    main()
```

`Main.py` はプラグインファイルを自動検出します。ランチャーは
`ast.literal_eval()` で `PLUGIN_INFO` を読むため、値はプレーンなリテラルのままに
してください。プラグイン名は英語固定文字列として表示されます。プラグイン説明も
GUI ファイル内ではプレーンなリテラルですが、`Main.py` が AST 解析後に gettext に
通すため、locale カタログで翻訳できます。
`PLUGIN_INFO["description"]` には、ランチャー上の表示折り返しを調整する目的だけで
`\n` を入れないでください。説明文は自然な文章として保持し、折り返しはランチャー
UI 側に任せます。Python ソース上で文字列リテラルを複数行に分けることは、値に
実際の改行が入らない限り問題ありません。

`PLUGIN_INFO["description"]` を変更した場合は、対応する `msgid` を翻訳者が
利用できるように翻訳カタログを更新してください。

`PLUGIN_INFO` には任意の数値キー `order` も定義できます。ランチャーはこの値の
小さい順にボタンを並べ、`order` を持たないプラグインは指定済みのものの後ろに
ファイル名順で並びます。未知の `PLUGIN_INFO` キーは前方互換のため無視されます。
プラグイン契約 — リテラルな `PLUGIN_INFO`、非空の `name` / `description`
文字列、トップレベルの `main()`、`if __name__ == "__main__":` ガード、import
時に GUI を起動しないこと — は `tests/test_plugins.py` が強制するため、契約に
違反したプラグインはランチャー上で静かに劣化する代わりにテストで失敗します。

## 開発用ユーティリティ

- `check.py` は Python import を走査し、`requirements.txt` を書き出します。
  `--verify` はコードの import・`pyproject.toml`・実環境のずれを報告し、
  `--pin` は整合性検査とテストスイートの合格後に
  `requirements.lock.txt` を再生成します。

  ```powershell
  python check.py            # 緩い requirements.txt を再生成
  python check.py --verify   # CI 向け検査: コードの import ⇔ pyproject ⇔ 実環境
  python check.py --pin      # 全検査とテスト合格後に requirements.lock.txt を再固定
  ```

  `--verify` は、コードで import している依存が `pyproject.toml` に宣言されて
  いない場合(およびその逆)、走査された依存が未インストールの場合、`pip check`
  がバージョン矛盾を報告した場合に、非ゼロで終了します。`--pin` は同じ検査に
  加えて pytest スイートを実行し、すべて合格した場合のみ
  `requirements.lock.txt` を書き換えます。これにより lock ファイルは常に
  「テストで実際に検証されたバージョンの組み合わせ」を記録します。
- `build.py` は import 検証、PyInstaller 用材料の収集、`Main.auto.spec` の作成、
  PyInstaller 実行、プロジェクトリソースフォルダのコピーを行います。
- `prepare_translate_catalogs.py` は gettext カタログを更新し、プラグイン説明を
  抽出し、obsolete な翻訳エントリを削除します。

## 既知の制限

- 値の単位を宣言しないテキスト/CSV は nm とみなします。宣言された長さの単位
  （島津の `[DATA Unit(...)]`、Gwyddion の `# Value units`、`Height(nm)` のような
  1 列形式の見出し）は自動換算し、長さでない単位の宣言は拒否します。それ以外の
  単位なしエクスポートは読み込み前に変換してください。
- 1 列形式（Bruker NanoScope）のエクスポートは、データを正方形 `(s, s)` 画像へ
  reshape するため、高さ値の総数が平方数である必要があります。
- 長さ計測には、入力メタデータまたは GUI／CLI から物理スキャンサイズを与える
  必要があります。GUI01 は未設定のままでは処理を開始せず、`cli.py measure` は
  バンドル記録値も `--scale-um` も無い場合に明示的に失敗します。GUI02 と GUI04
  は較正未記録の古い入力では現在の編集可能なスケールを保持するため、値を確認して
  必要なら置き換えてください。
- 背景補正と既定パラメータは島津 SPM-9600 のスキャンを対象に開発・調整されて
  います。他の装置にも対応しますが、良好な二値化・細線化のためにパラメータの
  調整が必要になる場合があります。
- 背景補正の方式は画素数で固定した長さで動くため、繊維が多くの画素にまたがる
  走査では、各繊維の高さの一部を背景として引くことがあります。繊維が通常の約 3 倍の
  画素幅にまたがると、既定の設定では繊維が 1 本も検出されないことがあります。
  GUI01 と `cli.py process` は、解析が各方式を確かめた範囲の限界を外れたとき、
  繊維の起伏の一部が引いた背景に含まれていると測られたとき、繊維の幅を測れなかった
  ときに警告します（上の Image Preprocessor の節を参照）。
- 画素ノイズは、太い繊維の 2 つの計測値を偏らせます。繊維の高さは各断面の頂点、
  つまり頂部付近の標本の最大値なので、ノイズが大きく繊維が太いほど高く出ます。
  高さ 2 nm・幅 24 画素の合成繊維では、ノイズ 0.05 nm で約 0.03 nm、0.2 nm で
  0.18 nm 高く出ました。幅 24 画素と 32 画素の繊維では、0.15 nm のノイズで見かけの
  幅が半分以下に測られ、中心線の配置とキンク規則の尺度も変わります。ノイズが繊維の
  高さに比べて小さい走査は精度よく計測され、繊維の典型的な高さが画素ノイズの 20 倍に
  満たないときは GUI01 と `cli.py process` が警告します。[個別データでの評価](docs/validation.ja.md)
  §4.15〜§4.17 を参照してください。
- キンクとして保存する角度は、中心どうしが見かけ幅の 2 倍離れた 2 本の腕のなす角で、
  その間での繊維自体の回転は差し引いていません。そのため、キンクの前後で曲がって
  いる繊維では、繊維がキンクと同じ向きに曲がると角度は鋭く、逆向きに曲がると鈍く
  出ます。その差はおよそ「見かけ幅の 2 倍 ÷ 曲率半径」（ラジアン）です。見かけ幅
  5.75 px の合成繊維で半径 40 px の円弧の上に置いた角では、17° 鋭く、または 19° 鈍く
  出ました。キンク規則は判定の前に繊維自体の曲がりを差し引くため、折れをキンクと
  判定するかどうかはこの影響を受けません。同梱スキャンでは、全キンクでのこの回転の
  中央値は 0° で、回転が最も大きかったキンクは、なめらかに曲がる繊維の上ではなく、
  交差、かすかな繊維や絡まり、繊維が背景の凹凸に入るところにありました。
  [個別データでの評価](docs/validation.ja.md) §4.5 を参照してください。
- 既定の `low_threshold`（1.8 nm。GUI01 の「高さが低い成分を消すしきい値」）では、
  解析は太い主たるフィブリルを測ります。最大の高さがこれに届かない二値化の成分は
  消され、同梱スキャンではその大部分が、著者が太い繊維から剥離したフィブリルと判断した
  細い筋でした。こうした筋も測るには `low_threshold` を下げてください。そのとき
  加わるのは、二値化の前の段が成分として残した筋だけで、走査線の横筋やグリッチの
  断片も一緒に加わります。これらは GUI04 で除外してください。残る繊維の端につながった
  低い筋はその繊維の一部になり、繊維ごとでなければ除外できません。
  [個別データでの評価](docs/validation.ja.md) §2.7 を参照してください。
- 二値化は一定の画素数より短い成分を取り除くため、解析が残す最短の繊維は、nm で
  見ると粗い走査ほど長くなり、サンプリング間隔（nm/px）の違う走査どうしでは長さの分布の始まる
  長さが揃いません。GUI03 は、1 つのグループにまとめたバンドルの下限が違うとログで
  警告し、ファイバーはすべて残します。下限は
  各バンドルの見かけ幅の中央値で求めるため、中央値より細い繊維は、下限より多少
  長くても失われることがあります。[個別データでの評価](docs/validation.ja.md) §2.8
  を参照してください。
- キンクは各バンドルを解析したときのしきい値で数えるため、`kinkangle_deg` の違う
  バンドルどうしは同じ規則で比べられません。GUI03 はしきい値が違うと警告し、同じ規則で
  比べられるのは、1 つのしきい値で解析し直した後だけです。
- GUI ツールは動作する Tk 環境を必要とし、主に Windows で開発・テストされて
  います。CLI とライブラリはプラットフォーム非依存です。
- `.b2z` バンドルはプロジェクト固有のコンテナです。他の環境で結果を読む場合は
  `cli.py export`（NumPy `.npz` または CSV）を使ってください。

## 問い合わせとサポート

- **バグ報告・機能要望:**
  [issue tracker](https://github.com/FibrousBiomaterials/AFM_Nanofiber_Analyzer/issues)
  に issue を作成してください。
- **質問・使い方の相談:** 相談先は
  [CONTRIBUTING.md](CONTRIBUTING.md#getting-help-and-support) を参照してください。
- 問題を共有する際は、未公開の研究データを公開 issue に添付しないでください。
  読み込みの問題は、ファイル形式の説明だけでも多くの場合は再現できます。

## 引用

研究でこのソフトウェアを使用した場合は、次のように引用してください。

```bibtex
@software{afm_nanofiber_analyzer,
  author    = {Kiyoto, Shingo and Ito, Tomoki and Mayumi, Keita and Kobayashi, Kayoko},
  title     = {AFM Nanofiber Analyzer},
  year      = {2026},
  version   = {2.0.1},
  url       = {https://github.com/FibrousBiomaterials/AFM_Nanofiber_Analyzer}
}
```

### 関連論文

本ツールキットが基づく原型スクリプトは、著者らによる以下の研究で使用されました。
これらは本ツールキットが対象とする AFM ナノファイバー解析の例でもあります。

- Ito, T., Daicho, K., Fujisawa, S., Saito, T., & Kobayashi, K. (2022).
  Atomic-scale dents on cellulose nanofibers: the origin of diverse defects in
  sustainable fibrillar materials. *Nanoscale Horizons*, 7, 1186–1191.
  <https://doi.org/10.1039/D2NH00355D>
- Ito, T., Daicho, K., Fujisawa, S., Saito, T., & Kobayashi, K. (2025).
  Defectless and uniform single-crystallite dispersions of sustainable wood
  nanocellulose with a regulated right-handed twist periodicity.
  *Nano Letters*, 25, 6085–6091.
  <https://doi.org/10.1021/acs.nanolett.4c06483>
- Mayumi, K., Ito, T., Kiyoto, S., Wada, M., & Kobayashi, K. (2026).
  Cross-sectional dimensions of tunicate nanocelluloses: broad size
  distribution and their origins. *Cellulose*, 33, 3903–3914.
  <https://doi.org/10.1007/s10570-026-07059-3>

## 著者

| 名前 | 貢献 |
|---|---|
| Shingo Kiyoto | パッケージング、リリース準備、ドキュメント、機能実装、検証 |
| Tomoki Ito | 中核実装（主担当） |
| Keita Mayumi | 機能実装、検証 |
| Kayoko Kobayashi | 着想、ソフトウェア初期実装 |

中核となる原型コードは Tomoki Ito が実装し、現在のソフトウェアはそれを基盤と
しています。

## ライセンス

このプロジェクトは MIT License の下で公開されています。詳細は [LICENSE](LICENSE) を
参照してください。

概要画像 `assets/afm_symbol.png` は ChatGPT（OpenAI）を使用して生成しました。

## 謝辞

背景補正ワークフローには、Shimadzu SPM-9600 AFM データ向けに開発された手法が
含まれています。関連する AFM 画像処理の取り組みは
<https://github.com/terio0819/Image-processing-of-AFM-image> で公開されています。
