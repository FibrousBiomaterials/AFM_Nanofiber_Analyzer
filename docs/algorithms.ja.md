# 解析アルゴリズム

このページでは、前処理の 4<!--n:count--> つの段階がそれぞれ実際に何をしているのか、そして
各手順がソースコードのどこにあるのかを説明する。論文の図に載せる数値について
「なぜこの値になるのか」を自分で説明しなければならない人のために書いている。
ソフトウェアが利用者の代わりに何を決めているのか、なぜそう決めたのか、それを
変えるにはどのパラメータを変えればよいのかを示す。

このページでいう**前処理**とは、AFM の高さ画像から繊維を取り出し、キンク（繊維の
鋭い折れ）を判定するまでの処理である。繊維の長さや高さを数える**計測**は、前処理の
結果を使って別に行う（§5）。

関数ごとの技術資料（API リファレンス。`docs/api.rst` から Sphinx で作る）は関数を個別に説明する。このページは、
関数どうしがどうつながって全体として何をしているのかを説明する。

同梱のスキャンや合成データで各段階が実際にどう動いたか、いくつかの既定値を
どの結果を見て決めたかは、[個別データでの評価](validation.ja.md) にまとめてある。
このページでは、ある手順を置いた理由やその限界を説明するのに要るときだけ、
そうした結果を短く述べ、その出どころ（評価の該当する節か、結果を示す図）を添える。

## コード参照の読み方

この節は、このページをソースコードと照らし合わせて読む人のためのものである。
コードを読まない人は、次の「全体を通じた表記規則」まで飛ばしてよい。

コードは**シンボル名**（関数名やクラス名）で指し、行番号では指さない。行番号は、
関係のない編集が 1<!--n:count--> 回入っただけでずれてしまうからである。たとえば
`Segmenter._binaryzation` は `afm_nanofiber_analyzer/segmenter.py` の中にある同じ名前のメソッド（クラスに
属する関数）を、`bg_calibrator.BG_METHOD_NAMES` はファイルに直接書かれた定数を指す。このページに
出てくるシンボルは、テストを実行するたびに `tests/test_algorithm_docs.py` が
ソースコードと突き合わせる。名前が変わったり消えたりするとテストが失敗するので、
間違った記述が誰にも気付かれずに残ることはない。

それぞれの処理は、**その計算を行うコードと一緒に**示す。コードブロックの先頭には、
そのコードがどこから来たかを示す見出し行（ヘッダ）がある。

```text
# source: afm_nanofiber_analyzer/segmenter.py::Segmenter._binaryzation
```

ヘッダには、コードのあるファイルと、関数・メソッド（`Class.method` の形）・
モジュール定数の名前が書いてある。同じファイルのシンボルをカンマで区切って
複数並べることもある。`...` だけの行は途中を省いた印である。コメント・空行・
メソッドの字下げも省いている。ループの途中から引いたコード片では、ループの中の処理だと
分かるよう、関数の本体から数えた字下げを残すことがある。コード片の中に `#` で始まる行が
あれば、それはソースのコメントではなく、この文書がその下のコードに付けた説明である。
説明の行はコードとは照合されない。各コード片は、ヘッダに書いたシンボルの実際の
コードと 1<!--n:count--> 行ずつ突き合わされる（`scripts/doc_excerpts.py` が行い、
`tests/test_algorithm_docs.py` と pre-commit フック（コミットの直前に自動で走る検査）が
それを実行する）。英語版と
日本語版は同じコードを引用しなければならない。こうして、このページに載せた
コードが実際に動くコードと食い違ったまま残ることはない。

同じテストは、逆に、コードだけが変わって文書が古いまま残るずれも検査する。
アルゴリズムのファイル（4<!--n:count--> つの段階と、中心線を置く `afm_nanofiber_analyzer/centerline.py`）について、
コメントと説明文（docstring）を除いたコードから、内容が変われば必ず変わる短い
識別値（ハッシュ）を作って記録している。コードの計算内容が変わると、記録を更新する
までテストが通らない。テストが確かめるのは、コードが記録と一致することだけで、
このページが読み直されたかどうかまでは確かめられない。記録を更新する前にこの
ページの該当する節を読み直して直すことは、開発の規則（`AGENTS.md`）で求めている。

## 全体を通じた表記規則

| 量 | 単位 | 備考 |
|---|---|---|
| 高さ | ナノメートル (nm) | 読み込み時に nm へ変換する。nm で指定する高さのしきい値（`global_threshold`（§2.1）、`low_threshold`（§2.5）、`bp_height`（§3.3）など）は、**背景補正をした後**の画像での値で、基板の高さが 0<!--n:definition--> nm であることを前提にしている。nm ではなく、繊維の高さに対する比で決める条件もある（§3.4、§3.6）。 |
| 面内の距離 | 各段階の中では画素 (px)、計測の結果では nm または µm | 各段階の設定と計算は、わざと画素を単位にしている。サンプリング間隔（nm/px）で長さを nm に直すのは、計測のときである（§5）。例外は 2<!--n:count--> つある。見落とした繊維を拾い直す処理（リッジ回収、§2.6。既定では使わない）は、設定値を nm で指定する。中心線の配置とキンクの判定（§4.2・§4.3）は、X と Y のサンプリング間隔の比で Y 座標を伸ばしてから向きや距離を計算するが、長さは X 方向の画素の数で表したままにする（§4.2 の「実空間の幾何」）。 |
| 角度 | パラメータファイルでは度、キンク検出の内部ではラジアン | パラメータファイルの角度（`kinkangle_deg`）は度で書き、`pipeline.build_stages` が `KinkDetector` を作るときにラジアンに直す。 |
| 配列の添字（コードを読む人向け） | `image[row, column]`、つまり `[y, x]` | いくつかの補助関数は `np.where` の結果をそのまま返す。その場合、最初の配列が行の添字である。 |

**解析に使う画像は、元のスキャンより縦横とも 1<!--n:definition--> 画素小さく、画素の番号が 1<!--n:definition--> つずつ
ずれる。**

- **どうなるか**: 背景補正（§1）には 3<!--n:count--> つの方式（`trendfill`・`tophat`・`spline1d`）があり、
  どれも元のスキャンの最初の行と最初の列を切り落とした画像（コードでは `original[1:, 1:]`）
  から背景を引く。後の段階はすべてこの画像を使うので、解析結果の画素 $(r, c)$ は、元の
  スキャンの画素 $(r+1, c+1)$ にあたる。
- **なぜか**: `trendfill` と `spline1d` は、繊維の画素を隣り合う画素の高さの差から見つける
  （§1.3）。差は「右（下）の画素 − 左（上）の画素」として求め、右（下）の画素の位置に置く
  ので、差が無いのは最初の行と列だけになる。`tophat` も、後の段階が同じ大きさの画像を
  受け取れるように、同じ形に切りそろえる。
- **何に影響するか**: バンドル（解析結果をまとめて保存する `.b2z` ファイル。後の
  「パラメータ」を参照）に保存される点の座標（キンクの位置など）は、この切りそろえた画像の
  座標である。繊維の計測結果の CSV には画素の座標は出力されない。長さの計算では、
  サンプリング間隔（nm/px）を元のスキャンの各軸の画素数（バンドルの画像の各軸の画素数 + 1<!--n:definition-->）
  から求めるので、1<!--n:definition--> 行と 1<!--n:definition--> 列を切り落としたことは長さに影響しない（`measure.measure_bundle`）。

**パラメータ**

以下に出てくる利用者が設定できる値は、すべて `pipeline.ProcParams` の項目である。
その値は、各バンドル（解析結果をまとめた `.b2z` ファイル）の隣に
`<input_stem>_param.json` として保存される（`<input_stem>` は入力ファイルの名前から
拡張子を除いたもの）。同じ値は、どの設定で解析したかの記録として、バンドルの中にも
書き込まれる（§4.5）。利用者が変えられる設定はこれですべてだが、解析を再現するには
ソフトウェアのバージョンも必要である（§6）。スケルトン（§3）の端の釣り針形の曲がりを切り取る
処理（フック切除、§3.6）の角度のような内部の定数は、`ProcParams` の項目ではなく、
バージョンによって決まるからである。

このページで「既定値」と書いた値は `ProcParams` の既定値であり、GUI（画面からの
操作）と CLI（コマンドからの操作）はこの値から始まる。プログラムから各段階の
クラスを直接使う場合だけ、一部の既定値が違う（たとえば `BGCalibrator` の
`noise_detect_factor` は 2<!--c:afm_nanofiber_analyzer/bg_calibrator.py::BGCalibrator.__init__(noise_detect_factor)-->、`Segmenter` の `h_length` は 12<!--c:afm_nanofiber_analyzer/segmenter.py::Segmenter.__init__(h_length)-->）。`ProcParams` を
`pipeline.build_stages` に渡して作れば、このページの既定値になる。通常の利用には関係しない。

## 処理の全体の流れ

前処理は、次の 4<!--n:count--> つの段階からなる。

1. **背景補正**（§1）: 試料の傾きやスキャナのたわみを引き、基板の高さを 0<!--n:definition--> nm に
   そろえる。
2. **二値化**（§2）: 各画素を繊維かそれ以外かに分け、繊維の画素に印を付けた
   白黒の画像を作る。この画像を**マスク**と呼ぶ。
3. **細線化**（§3）: マスクの繊維を、幅 1<!--n:definition--> 画素の線にする。この線を**スケルトン**と
   呼ぶ。
4. **キンク検出**（§4）: 繊維が一か所で鋭く折れているところ（**キンク**）を見つける。

```mermaid
---
config:
  flowchart:
    wrappingWidth: 600
---
flowchart TD
    txt["生の AFM テキスト / CSV"] -->|"afm_io.load_afm_text()"| orig
    gwy["Gwyddion .gwy"] -->|"gwy_io.load_gwy_image()"| orig
    orig["高さ配列 (nm)<br>ProcessedImage.original_image"]
    orig --> bg["段階 1: 背景補正（§1）— BGCalibrator<br>出力: calibrated_image（高さ nm、基板が 0）"]
    bg --> seg["段階 2: 二値化（§2）— Segmenter<br>出力: binarized_image（白黒の繊維マスク）"]
    seg --> sk["段階 3: 細線化（§3）— Skeletonizer<br>出力: skeleton_image（1 px 幅のスケルトン）と ep / bp"]
    sk --> kd["段階 4: キンク検出（§4）— KinkDetector<br>出力: スケルトンのつながった部分ごとのキンクの位置と角度<br>（中心線の上で判定。§4.2）"]
    kd --> save[".b2z バンドル + _param.json"]
```

矢印は処理の順番である。各段階の「出力:」の名前は、その段階が結果を書き込む `ProcessedImage` の属性である。
`original_image` は読み込んだ高さ画像、`calibrated_image` は背景補正後の高さ画像、
`binarized_image` はマスク、`skeleton_image` はスケルトンである。以下の各節の
「入力」「出力」も、この名前で書く。`detection_image` は図には無いが、背景補正が
`calibrated_image` と一緒に書き、二値化と細線化が高さを読む画像である（§1.4 の「結果の保存」）。`ep` は端点（線の端）、`bp` は分岐点（線が
枝分かれする点）の地図である（§3.8）。

![同梱スキャンの一部で各段階が書き出すもの](images/pipeline_overview.ja.png)

図 1<!--n:label-->: 同梱の tunicate スキャン（`testdata/TunicateACTOCCNF.txt`）の一部を既定の設定で
解析し、各段階が書き出したもの。各パネルの題の名前より後の行は、その段階のクラスと、それが書き出す
`ProcessedImage` の属性である（a は解析に使う範囲。e の中心線は `centerline.place_centerline` が置き、
繊維の xtrack と ytrack に入る）。GUI01 と同じく、高さは afmhot の色で、マスクと
スケルトンは白黒で描く。a: 生の高さ。上で述べたとおり最初の行と列を除いて
ある。基板は傾いている。b: 背景補正（§1）後の高さ。c: マスク（§2、繊維の画素が白）。
d: スケルトン（§3、白）と、その端点（橙）と分岐点（緑）。e: スケルトンの上に重ねた
各繊維の中心線（§4.2、紫）と、その上で判定したキンク（§4.3、赤い丸）。f: d と e の
破線の四角を拡大したもの。
中心線はスケルトンの画素の段々をなぞらず、交差点の手前で途切れる。交差点では §4.1
がスケルトンを切り離すからである。（作図: `scripts/make_doc_figures.py`。既定の解析が
書き出すバンドルから描く。）

この順番どおりに実行するのが `pipeline.process_file` である。GUI01（前処理を行う
画面）でも `cli.py process`（コマンドラインから前処理を行う命令）でも、同じ処理が
同じ順に実行されるので、2<!--n:count--> つの入口で結果が食い違うことはない。

各段階は、前の段階が書いた結果を読む。それが無ければ、原因が分かりやすいように、
その段階の入口ではっきりとエラーにする（たとえば `Segmenter.__call__`）。

---

## 1. 背景補正

**コード:** `afm_nanofiber_analyzer/bg_calibrator.py` — `BGCalibrator.__call__` が
`_call_trendfill` / `_call_tophat` / `_call_spline1d` へ振り分ける。
**入力:** `original_image`。**出力:** `calibrated_image`、`detection_image`。

背景の見積もり方は 3<!--n:count--> 通り（`trendfill`・`tophat`・`spline1d`）あり、パラメータ `bg_method`
で選ぶ（既定は `trendfill`）。`BGCalibrator.__call__` 自身は、選ばれた方式の処理へ
振り分けるだけである。

```python
# source: afm_nanofiber_analyzer/bg_calibrator.py::BGCalibrator.__call__
# bg_method で選ばれた方式の処理を呼ぶ
if self.bg_method == 'tophat':
    # §1.5
    self._call_tophat(image)
elif self.bg_method == 'spline1d':
    # §1.6
    self._call_spline1d(image)
else:
    # 既定の方式（§1.4）
    self._call_trendfill(image)
```

### 1.1 なぜ背景補正が必要なのか

生の AFM スキャンには、試料の傾きや、スキャナのせいで画像全体が皿のように
たわんだ形が重なっていることがある。

一方、背景補正の後に行う二値化や細線化は、高さのしきい値を**基板から何 nm 高いか**
で決めている（二値化の `global_threshold` と `low_threshold`、細線化の `bp_height`
など）。たとえば二値化（§2.1）は、高さが `global_threshold` を超える画素を繊維の
候補にする。こうしたしきい値が画像のどこでも同じ意味を持つのは、基板の高さが
どこでも 0<!--n:definition--> nm のときだけである。傾いたままの画像では、同じしきい値が、基板の
高い場所では低すぎ、低い場所では高すぎることになる。

そこで背景補正は、画像から傾きやたわみ（背景）を見積もって引き、基板をどこでも
0<!--n:definition--> nm にそろえる。この段階の作りは、すべてこの目的から決まっている。見積もりが
傾きやたわみを再現しきれないと、残ったずれがそのまま補正後の高さのずれになり、
二値化や細線化のしきい値の判定に紛れ込む。

### 1.2 3 方式に共通する流れ

背景の見積もり方は方式ごとに違うので、§1.4〜§1.6 で方式ごとに説明する。ただし、
見積もりの前後の流れは 3<!--n:count--> 方式で同じである。

1. 背景とする画素にトレンドを当てはめ、画像から引く。
2. 残りの画像から、方式ごとのやり方で背景を見積もる。
3. 見積もった背景にトレンドを足し戻す。これが背景になる。`trendfill` と `spline1d` は、
   その前に見積もりを X 方向になめらかにする。`tophat` はなめらかにしない（§1.5）。
4. 元の画像から背景を引き（`tophat` はさらに画像全体の中央値を引く。§1.5）、
   `BGCalibrator._store` で保存する。

`trendfill` と `spline1d` は、この流れの前に、同じコードで背景補正マスクを作り（§1.3）、
マスクの外の画素だけにトレンドを当てはめる。`tophat` はマスクを作らず、
全部の画素に当てはめる（§1.5）。この節では流れの考え方だけを説明する。トレンドの
当てはめと保存のコードは、既定の方式 `trendfill` が実行する順に §1.4 の中で示し、
§1.5 と §1.6 はそこを参照する。

**トレンドを引いて戻す**

トレンドとは、画像全体のゆるやかな傾きやたわみを表す、なめらかな曲面のことである。
足し戻した背景（トレンドを含む）を最後に元の画像から引くので、傾きやたわみも
結局は取り除かれる。いったん引くのは、背景の見積もりが傾きにじゃまされないように
するためである。見積もり方は方式ごとに違い、`trendfill` は繊維の部分をまわりの背景の
値で埋め（穴埋め、§1.4）、`tophat` は繊維より大きな円盤で画像を下からなぞり
（オープニング、§1.5）、`spline1d` は行ごとまたは列ごとに、その行（列）の背景の点をもとに
繊維の部分を埋める（§1.6）。傾きがじゃまになる理由は、それぞれの節で説明する。当てはめは
`BGCalibrator._fit_trend_surface` が行う（§1.4 手順 3<!--n:label-->）。

**Savitzky–Golay フィルタによる平滑化**

Savitzky–Golay フィルタ（Savitzky と Golay、1964<!--n:citation-->、*Anal. Chem.* 36<!--n:citation-->(8<!--n:citation-->), 1627–1639<!--n:citation-->。
`scipy.signal.savgol_filter`）は、少しずつずらした小さな窓の中で多項式を当てはめて、
データをなめらかにするフィルタである。`trendfill` と `spline1d` は、見積もった背景を
このフィルタでなめらかにする。`tophat` はなめらかにしない（§1.5）。窓の幅は `savgol_window`（既定 31<!--c:afm_nanofiber_analyzer/pipeline.py::ProcParams.savgol_window--> 画素。1024<!--n:example--> 画素四方の画像なら、
横幅のおよそ 3<!--x:31 / 1024 * 100--> %）、窓の中で当てはめる多項式の次数は `savgol_polyorder`（既定 1<!--c:afm_nanofiber_analyzer/pipeline.py::ProcParams.savgol_polyorder-->、
つまり直線）である。かけるのは X 方向（行に沿った方向）だけで、行と行の間（Y 方向）は
ならさない。コードでは、`signal.savgol_filter` を、画像の最後の軸（行に沿った方向）に
かかる既定の向きのまま呼んでいる。

X 方向だけにかけるのは、走査ライン（行）ごとの高さの水準を背景に残すためである。
走査中のドリフトなどで、行ごとに高さが少しずつずれることがある（§1.3 の「X と Y を
別々に当てはめる」理由を参照）。行の中だけでならせば、そのずれは行ごとの背景の
水準としてそのまま残り、背景を引くときに一緒に消える。行と行の間までならすと、
隣の行の水準が混ざってずれが背景に残らず、補正後の画像に横縞として出てしまう
（両方向にならした場合との比較は [個別データでの評価](validation.ja.md) §1.6）。

### 1.3 背景補正マスク — `trendfill` と `spline1d` に共通

`trendfill`（§1.4）と `spline1d`（§1.6）は、背景を見積もる前に、まず繊維の画素を見つけて
印を付け、それを背景の候補から外す。この印の画像を**背景補正マスク**と呼ぶ。§2 の
二値化で作るマスクとは別のもので、背景を見積もるためだけに使う（コードでは `fiber_mask`）。
`tophat`（§1.5）はこのマスクを作らない。

マスクは 2<!--n:count--> つの手順で作る。手順 1<!--n:label--> で繊維の画素を見つけ、手順 2<!--n:label--> でその印を掃除して
太らせる。2<!--n:count--> つの方式は、同じ関数を同じ順に呼んでマスクを作る。手順 1<!--n:label--> は
`_detect_fiber_mask`、手順 2<!--n:label--> は `_bg_generate` の最初の部分である。`_bg_generate` は
続けて `trendfill` の穴埋め（§1.4 の手順 3<!--n:label-->）まで行う。`spline1d` はそのうち、マスクの
画素を値なしにした画像 `bg_only` だけを使い、穴は自分のやり方で埋め直す（§1.6）。
2<!--n:count--> つの方式の呼び出し方は、§1.4 と §1.6 の最初のコード片にある。

#### 手順 1 — 高さの差の分布から繊維の画素を見つける

`BGCalibrator._detect_fiber_mask` が、4<!--n:count--> つの補助関数を順に呼ぶ。そのうち `_bg_fit` と
`_extract_fiber` は、中でさらに別の関数（`_noise_range` と `_lined_up_marks`）を呼ぶ。

```python
# source: afm_nanofiber_analyzer/bg_calibrator.py::BGCalibrator._detect_fiber_mask
# 隣り合う画素の高さの差（横と縦）
self.dif_x, self.dif_y = self._difXY(original)
# 差のヒストグラムの山に、ガウス関数＋直線を当てはめる
self.histx, self.histy, self.outx, self.outy = self._bg_fit(self.dif_x, self.dif_y)
# 山の幅を基準に、差を上り・平ら・下りの三値の地図にする
self.tri_difx, self.tri_dify = self._dif_sep(self.dif_x, self.dif_y, self.outx, self.outy)
# 地図を行ごと・列ごとに読み、繊維を横切る並びに印を付ける
self.tri_difx_fill, self.tri_dify_fill = self._extract_fiber(self.tri_difx, self.tri_dify)
```

各関数がすることと、その結果が入る変数、図 2<!--n:label--> でそれを描いたパネルを、呼ばれる順に
次の表にまとめる。変数は X（行方向、名前に `x` が付く）と Y（列方向、`y` が付く）の対で、
両方を同じコードで作る。図 2<!--n:label--> は X の側を描き、Y の側を描くのは f だけである（g は両方を合わせたもの）。

| 関数 | すること | 結果の変数 | 図 2<!--n:label--> |
|---|---|---|---|
| `_difXY` | 隣り合う画素の高さの差を取る | `dif_x`、`dif_y` | b の横軸 |
| `_bg_fit`（中で `_noise_range`） | 差のヒストグラムを作り、その山にガウス関数＋直線を当てはめる | `histx`、`histy`、`outx`、`outy` | b |
| `_dif_sep` | 差を上り・平ら・下りの 3<!--n:definition--> 値にする | `tri_difx`、`tri_dify` | c の下段、d |
| `_extract_fiber`（中で `_lined_up_marks`） | 3<!--n:definition--> 値を行ごと・列ごとに読み、繊維を横切る並びに印を付ける | `tri_difx_fill`、`tri_dify_fill` | c の上段、e、f |
| `_bg_generate` の最初（手順 2<!--n:label-->） | X と Y の印を合わせる | `raw_mask` | g |

![背景補正マスクの最初の手順が繊維の画素に印を付ける様子](images/bg_gradient_marks.ja.png)

図 2<!--n:label-->: 傾きと雑音のある合成の高さ画像で手順 1<!--n:label--> を行ったもの。画像には繊維、
行に沿った細い繊維、粒子がある。各パネルの題の 2<!--n:count--> 行目は描いた変数で、→ の左は
それを作る関数である。画像のパネル（a、d〜g）と c は、生の画像の最初の行と列を
除いた解析画像（表記規則）の画素で描く。a: 高さ。破線は c で読む行で、d と e の灰色の破線も
同じ行である。
b: 行方向の差 $\Delta_x$ のヒストグラムと、それに当てはめたガウス関数＋直線。点線は
$\mu \pm \kappa\sigma$（`threshold_factor`、既定 2.0<!--c:afm_nanofiber_analyzer/pipeline.py::ProcParams.threshold_factor-->）で、その外側の差は +1<!--n:label-->（橙、上り）と
−1<!--n:label-->（青、下り）になる。c: その行に沿った高さ（上）と 3<!--n:definition--> 値（下）。紫は繊維の上で
パターン 1<!--n:label--> が採用した区間、ピンクは粒子の上の、長さが `noise_detect_factor`
（既定 10<!--c:afm_nanofiber_analyzer/pipeline.py::ProcParams.noise_detect_factor--> 画素）以下のパターン 2<!--n:label--> の区間で、これは捨てる。d: 行方向の 3<!--n:definition--> 値の
地図。繊維の両側の斜面のほかに、雑音でもところどころの画素が ±1<!--n:label--> になる。
e、f: 行ごとの走査と列ごとの走査でついた印。紫はパターンが採用した印、緑は並んで
いるために残す短いパターン 2<!--n:label--> の印（`_lined_up_marks`）、ピンクは捨てる短い印で
ある。行は細い繊維に沿って走るので、この繊維には印を付けない。列が、並んでいる
ために残す短い印で、この繊維に印を付ける。g: e と f の和集合で、手順 2<!--n:label--> の最初に
`_bg_generate` が作る `raw_mask` にあたる。（作図: `scripts/make_doc_figures.py`。実際の
`BGCalibrator` で描き、これらの記述を確かめる。）

以下、表の順に説明する。

**`_difXY` — 隣り合う画素の高さの差（図 2<!--n:label--> b の横軸）**

`_difXY` は、横方向と縦方向それぞれについて、隣り合う画素の高さの差
（1<!--n:definition--> 次差分）$\Delta_x$、$\Delta_y$ を取る。差が大きいところは段差（エッジ）であり、
この試料では繊維の側面にあたる。

```python
# source: afm_nanofiber_analyzer/bg_calibrator.py::BGCalibrator._difXY
# 横方向の差：右の画素の高さから左の画素の高さを引く
dif_x = image[:, 1:] - image[:, 0:-1]
# 縦方向の差：下の画素の高さから上の画素の高さを引く
dif_y = image[1:, :] - image[0:-1, :]
return dif_x, dif_y
```

**`_bg_fit` — 差のヒストグラムへの当てはめ（図 2<!--n:label--> b）**

`_bg_fit` は、差分画像ごとに、高さの差の値がどのくらいの頻度で現れるかを 150<!--c:afm_nanofiber_analyzer/bg_calibrator.py::BGCalibrator._bg_fit(bin_n)--> 区間の
ヒストグラムにする。画像の大部分は平らな基板なので、隣り合う画素の差はほとんどが
ノイズ程度の小さな値になり、ゼロ付近に高い山を作る。一方、繊維の斜面をまたぐ
ところでは差が大きくなるので、山から離れた両側の裾に少しだけ現れる。この山に、
当てはめ用のライブラリ `lmfit` で**ガウス関数＋直線**（山の下に敷く傾いた土台）を
当てはめ、山の中心と幅を求める。山の
形が分かれば、それを基準に「基板のノイズにしては大きすぎる差」を見分けられる
（次の `_dif_sep`）。

```python
# source: afm_nanofiber_analyzer/bg_calibrator.py::BGCalibrator._bg_fit
# 横方向の差のヒストグラム。範囲はノイズの範囲だけ
# np.histogram は、範囲を bin_n 個の区間に分けて値を数え、各区間の個数（histx[0]）と区間の境目（histx[1]）を返す
histx = np.histogram(np.ravel(dif_x), bins=bin_n,
                     range=BGCalibrator._noise_range(dif_x))
...
# 各区間の中心の値
h_arrayx = (histx[1][1:] + histx[1][:-1]) / 2
...
# 当てはめるモデル：ガウス関数（山）＋直線（山の下の土台）。どちらも lmfit のモデルで、+ で足すと、二つの和を当てはめるモデルになる
bg = PolynomialModel(prefix='bg_', degree=1)
pV1 = GaussianModel(prefix='pv1_')
model = pV1 + bg
# 初期値：土台は平らで高さなし、山の中心は差の中央値、幅は四分位範囲から
pars_x = model.make_params()
pars_x['bg_c0'].set(0)
pars_x['bg_c1'].set(0)
pars_x['pv1_amplitude'].set(dif_x.size / 10)
pars_x['pv1_center'].set(np.median(dif_x))
pars_x['pv1_sigma'].set((np.percentile(dif_x, 75) - np.percentile(dif_x, 25)) / 1.349)
# ヒストグラムに当てはめる。lmfit の Model.fit は、既定では非線形最小二乗法（leastsq）で、パラメータを初期値から動かして当てはめる
outx = model.fit(histx[0], pars_x, x=h_arrayx)
```

コードの pv1_amplitude は、ガウス関数の山の面積である（`lmfit.models.GaussianModel` の
amplitude は、山の高さではなく面積を表す）。`dif_x.size / 10` は当てはめを始める値で、
当てはめの中で動く。

ガウス関数の中心と幅の初期値には、高さの差の中央値と、外れ値に強い幅の目安
（四分位範囲を 1.349<!--n:literal in the quoted code--> で割った値）を使う。正規分布では四分位範囲が標準偏差の
1.349<!--n:literal in the quoted code--> 倍になるので、こう割ると標準偏差の目安になる。Y の当てはめは、同じコードを `dif_y`
に対して実行する。

ヒストグラムは、高さの差の全範囲にはわたらせない。全範囲にすると区間の幅がノイズ
ではなく画像中の最大の段差（粒子の縁やフィードバックの乱れ）で決まり、山が
わずかな区間に収まってしまう。そうなると当てはめた幅と、そこから取るすべての
しきい値が、最も極端な画素の組に左右される。そこで `BGCalibrator._noise_range` は、
中央値 ± 8<!--c:afm_nanofiber_analyzer/bg_calibrator.py::_NOISE_RANGE_SIGMAS--> 個分の頑健な標準偏差（中央絶対偏差の 1.4826<!--n:literal in the quoted code--> 倍。段差にも繊維にも
動かされない）の範囲を取る。これで 150<!--c:afm_nanofiber_analyzer/bg_calibrator.py::BGCalibrator._bg_fit(bin_n)--> 区間のそれぞれの幅は標準偏差の約 0.11<!--x:2 * 8 / 150--> 倍になり、
山全体が範囲に収まる。範囲外の差は当てはめから外れるだけで、次の手順は引き続き
すべての画素を分類する。上の `_bg_fit` のコード片の最初で、ヒストグラムの範囲
（`range=`）に渡しているのがこの関数である。

```python
# source: afm_nanofiber_analyzer/bg_calibrator.py::BGCalibrator._noise_range
values = np.ravel(dif)
# 差の中央値
center = float(np.median(values))
# 頑健な標準偏差：中央絶対偏差に 1.4826 を掛けて標準偏差に直す。正規分布では
# 中央絶対偏差は四分位範囲の半分なので、四分位範囲を割る定数の半分で割るのと同じ換算
scale = 1.4826 * float(np.median(np.abs(values - center)))
# ばらつきが測れなければ、範囲を決めない（全範囲を使う）
if not np.isfinite(scale) or scale <= 0.0:
    return None
# 中央値の両側に、頑健な標準偏差の定数倍の範囲
half = _NOISE_RANGE_SIGMAS * scale
return center - half, center + half
```

X と Y を別々に当てはめるのは、2<!--n:count--> つの方向でノイズの性質が違うからである。
AFM は、探針を 1<!--n:count--> 本の走査ラインに沿って往復させて（高速走査軸）1<!--n:count--> 行ずつ測り、
その走査ラインを 1<!--n:count--> 本ずつ送って（低速走査軸）画像を作る。画像では通常、行の
方向（X）が高速走査軸、列の方向（Y）が低速走査軸である。Y 方向に隣り合う画素は
走査ライン 1<!--n:count--> 本分の時間をおいて測られるので、その高さの差には、走査中のドリフトに
よる走査ラインごとの高さのずれが加わる。

**`_dif_sep` — 上り・平ら・下りの 3<!--n:definition--> 値の地図（図 2<!--n:label--> の c の下段と d）**

`_dif_sep` は、当てはめで得た山の中心 $\mu$ と幅 $\sigma$ を使って、各差分画像を
**3<!--n:definition--> 値の地図**に変える。

$$
\text{tri} = \begin{cases}
+1 & \Delta > \mu + \kappa\sigma \\
0 & \text{それ以外} \\
-1 & \Delta < \mu - \kappa\sigma
\end{cases}
$$

ここで $\kappa$ は `threshold_factor`（既定 2.0<!--c:afm_nanofiber_analyzer/pipeline.py::ProcParams.threshold_factor-->）である。つまり $\pm 1$ は「この段差は
基板のノイズにしては大きすぎる」という意味である。その境目は決まった nm の値
ではなく、画像ごとのノイズの幅から決まる。$\Delta$ は右（下）の画素の高さから
左（上）の画素の高さを引いた差なので、$+1$ は左から右（上から下）へ読み進めたときに
高さが上がる段差、$-1$ は下がる段差である。以下ではそれぞれ「上り」「下り」と呼ぶ。

Y の地図も、Y の当てはめ結果から同じやり方で作る。

```python
# source: afm_nanofiber_analyzer/bg_calibrator.py::BGCalibrator._dif_sep
# 式の μ − κσ と μ + κσ
outx_min = outx.best_values['pv1_center'] - self.threshold_factor * outx.best_values['pv1_sigma']
outx_max = outx.best_values['pv1_center'] + self.threshold_factor * outx.best_values['pv1_sigma']
...
# 下の境目より小さい差は下り、上の境目より大きい差は上り、それ以外は平ら
tri_difx = np.where(dif_x < outx_min, -1, 0) + np.where(dif_x > outx_max, 1, 0)
```

**`_extract_fiber` — 繊維を横切る並びに印を付ける（図 2<!--n:label--> の c の上段、e、f）**

次に `_extract_fiber` が、3<!--n:definition--> 値の地図を行ごと（X 用）と列ごと（Y 用）に
端から順に読んでいく。同じ値が続く区間ごとにまとめ、繊維を横切ったときに
現れる 2<!--n:count--> 種類の並び方を探す。探すのは尾根（周りより高い山）の並びなので
（`_extract_fiber` のコメントの ridge）、どちらの並びも上り（+1<!--n:label-->）から始まり、谷（−1<!--n:label--> から
+1<!--n:label--> への並び）は探さない。各行・各列を端から端まで読む。ただし、区間が 3<!--n:literal in _extract_fiber--> つより
少ない行（列）は、どちらの並びも当たりえないので調べない。また、どちらの並びも後ろにもう 1<!--n:count--> つ区間があるときだけ探すので、
下りの区間が行（列）の端で終わる並びには、その地図の印が付かない。

- **パターン 1<!--n:label--> — `[+1, 0, -1]`**: 繊維の片側の斜面を上り、てっぺんで平らになり、
  反対側の斜面を下る並び。平らな区間の長さが `fiber_detect_factor`（既定 10<!--c:afm_nanofiber_analyzer/pipeline.py::ProcParams.fiber_detect_factor--> 画素）より
  短いときに繊維とみなす。つまり、てっぺんが繊維と言えるくらい狭い場合である。
- **パターン 2<!--n:label--> — `[+1, -1]`**: てっぺんの平らな部分が見えないほど尖った山。
  上りと下りを合わせた長さが `noise_detect_factor`（既定 10<!--c:afm_nanofiber_analyzer/pipeline.py::ProcParams.noise_detect_factor--> 画素）を超えるときに
  繊維とみなす。この条件によって、その長さが既定で 10<!--c:afm_nanofiber_analyzer/pipeline.py::ProcParams.noise_detect_factor--> 画素以下の短い段差は
  ノイズとして捨てられる。それより短くても、同じ走査方向のほかの印とつながって
  `noise_detect_factor` より長い物体をなす印は繊維とみなす（コードの後で説明する）。

パターン 1<!--n:label--> には、パターン 2<!--n:label--> のような長さの下限が無いので、ノイズによる小さな段差にも
反応する。そうしてできる小さな印は、手順 2<!--n:label--> で、面積の小さなかたまりとして取り除く。
逆に、てっぺんの平らな区間が `fiber_detect_factor` 画素以上あるもの（てっぺんの広い
太い繊維や、上の平らな大きな粒）は、どちらのパターンにも当たらないので印が付かず、
背景の候補に残る。するとその高さは背景の見積もりに入り、背景を引いたときに一緒に
引かれて、補正後の高さが低く出る。なお `fiber_detect_factor` と `noise_detect_factor` は、名前に factor と
あるが、どちらも画素で数えた長さである。

見つかった並びのうち、上りの区間の始まりから下りの区間の終わりまでの画素に繊維の
印を付ける。ただし、下りの区間の最後の 1<!--n:definition--> 画素には付けない（コードでは、印を付ける
範囲がパターン 1<!--n:label--> で `arg_arr[vi + 3] - 1`、パターン 2<!--n:label--> で `arg_arr[vi + 2] - 1` の手前で
終わる）。差は右（下）の画素の位置に置くので、下りの区間の最後の画素は、下りきった
後の、もう繊維の外にある画素だからである。X と Y の結果は、次の手順で合わせる（どちらかで
印が付けば繊維とする。図 2<!--n:label--> の g）。

横 1<!--n:count--> 行の例を下の図に示す（0<!--n:example--> でない差は、どれもノイズの幅を超えるものとする）。
上の棒は各画素の高さで、矢印は隣り合う画素の高さの差である。差は矢印の先の、右の画素の
位置に置く。3<!--n:definition--> 値の行は +1<!--n:label--> を橙、−1<!--n:label--> を青で塗り、印の付いた画素を紫で塗る。

![繊維を横切る行の高さ、差、上り・平ら・下りの分類と、そこに付く印](images/bg_row_example.ja.png)

上り（画素 2〜3<!--n:example-->）・平ら（画素 4<!--n:example-->）・下り（画素 5〜6<!--n:example-->）がパターン 1<!--n:label--> に当たり、
画素 2〜5<!--n:example--> に印が付く。下りの最後の画素 6<!--n:example--> は高さ 0<!--n:example--> で、印に含めない。

Y の走査は、行と列を入れ替えただけの同じコードである。

```python
# source: afm_nanofiber_analyzer/bg_calibrator.py::BGCalibrator._extract_fiber
# 繊維の印の地図と、長さが足りない短い印の地図
tri_difx_fill = np.zeros(tri_difx.shape)
short_x = np.zeros(tri_difx.shape, dtype=bool)
# 行を一本ずつ読む
for j in range(tri_difx.shape[0]):
    row = tri_difx[j, :]
    # 値が変わる位置で、行を同じ値の区間に分ける
    change_pos = np.where(np.diff(row) != 0)[0]
    # l_arr：各区間の値（上り・平ら・下り）
    l_arr = np.empty(len(change_pos) + 1, dtype=row.dtype)
    l_arr[0] = row[0]
    l_arr[1:] = row[change_pos + 1]
    # arg_arr：各区間の始まる位置
    arg_arr = np.empty(len(change_pos) + 1, dtype=np.intp)
    arg_arr[0] = 0
    arg_arr[1:] = change_pos + 1
    n = len(l_arr)
    # 区間が三つより少ない行は、どちらのパターンも当たらないので、調べずに飛ばす
    if n < 3:
        continue
    # パターン一：上り・平ら・下りと続く区間
    mask1 = (l_arr[:-3] == 1) & (l_arr[1:-2] == 0) & (l_arr[2:-1] == -1)
    # 平らな区間が fiber_detect_factor より短いものだけを採る
    gap1_ok = (arg_arr[2:-1] - arg_arr[1:-2]) < self.fiber_detect_factor
    # 上りの始まりから下りの終わりの手前までに印を付ける
    for vi in np.where(mask1 & gap1_ok)[0]:
        tri_difx_fill[j, arg_arr[vi]:arg_arr[vi + 3] - 1] = 1
    # パターン二：上りのすぐ後に下りが続く区間
    mask2 = (l_arr[:-2] == 1) & (l_arr[1:-1] == -1)
    # 上りと下りを合わせた長さが noise_detect_factor を超えるものだけを採る
    gap2_ok = (arg_arr[2:] - arg_arr[:-2]) > self.noise_detect_factor
    for vi in np.where(mask2 & gap2_ok)[0]:
        tri_difx_fill[j, arg_arr[vi]:arg_arr[vi + 2] - 1] = 1
    # 短いものは、いったん短い印の地図に入れる
    for vi in np.where(mask2 & ~gap2_ok)[0]:
        short_x[j, arg_arr[vi]:arg_arr[vi + 2] - 1] = True
# 省略：Y の地図を列ごとに読む、同じ処理
...
# 短い印のうち、ほかの印と並んで長い物体をなすものを繊維の印に加える
tri_difx_fill[self._lined_up_marks(tri_difx_fill, short_x)] = 1
tri_dify_fill[self._lined_up_marks(tri_dify_fill, short_y)] = 1
```

パターン 2<!--n:label--> の長さの判定は尾根を走査ラインに沿って測るので、それが尾根の幅になるのは、
尾根が走査ラインを直角に横切るときだけである。もう一方の軸に沿って走る
`noise_detect_factor` 画素より細い繊維は、どの走査ラインにも直角に横切られる。その
てっぺんが 2<!--n:count--> 画素の間ではなく画素の上に来ると、上りと下りの間に平らな区間ができず、
パターン 1<!--n:label--> にも当たらない。長さの判定だけでは繊維全体に印が付かず、その高さが背景と
一緒に差し引かれてしまう。軸から数度だけ傾いた繊維も、てっぺんが画素の中心の上を
通る区間ごとに同じ条件にあたる。そこで `_lined_up_marks` は、1<!--n:count--> 本の走査ラインの中での
印の長さではなく、短い印がなす物体の大きさを測る。短い印は、同じ走査方向のほかの印と
合わせた、斜め隣も含めてつながった（8<!--n:literal in the quoted code--> 連結の）かたまりの最大フェレ径（かたまりの中で最も離れた 2<!--n:count--> 点を結ぶ線分の長さ、`segmenter._max_extent_px`）が
`noise_detect_factor` を超えるときに残す。細い繊維の印は繊維に沿って続くので、向きに
よらず残る（図 2<!--n:label--> の f の緑）。ノイズの段差が残すような孤立した短い印は、同じ長さで引き続き捨てられる。
軸に沿う繊維がどうなるかは[個別データでの評価](validation.ja.md) §1.12 にある。

```python
# source: afm_nanofiber_analyzer/bg_calibrator.py::BGCalibrator._lined_up_marks
keep = np.zeros(short.shape, dtype=bool)
if not short.any():
    return keep
# 採った印と短い印を合わせて、斜めの隣も含めたかたまりに分ける
union = ((fill > 0) | short).astype(np.uint8)
# connectedComponentsWithStats は、つながった画素に番号を付け、番号の数（背景にも番号が一つ付き、数に入る）、画素ごとの番号、番号ごとの表（囲む長方形の左端・上端・幅・高さと画素数）、重心を返す
n_cc, labels, stats, _centroids = cv2.connectedComponentsWithStats(union, connectivity=8)
limit = self.noise_detect_factor
accepted = np.zeros(n_cc, dtype=bool)
# 短い印を含むかたまりだけを調べる
for k in np.unique(labels[short]):
    # かたまりを囲む長方形の幅と高さ
    w = stats[k, cv2.CC_STAT_WIDTH]
    h = stats[k, cv2.CC_STAT_HEIGHT]
    # 辺が上限より長ければ、最大フェレ径も長いので残す
    if max(w, h) > limit:
        accepted[k] = True
    # 対角線だけが上限より長いときは、最大フェレ径を測って決める
    elif np.hypot(w, h) > limit:
        x0 = stats[k, cv2.CC_STAT_LEFT]
        y0 = stats[k, cv2.CC_STAT_TOP]
        accepted[k] = _max_extent_px(labels[y0:y0 + h, x0:x0 + w] == k) > limit
# 残すかたまりに属する短い印の画素
keep[short] = accepted[labels[short]]
return keep
```

ほとんどのかたまりは、最大フェレ径を測るまでもなく囲む長方形で決まる。対角線が上限より
長くない長方形には、それより長い最大フェレ径はありえないので、そのかたまりは捨てる。
背景補正のコードは、二値化の直線性フィルタ（§2.3）と同じこの関数を `segmenter` から
読み込んで使う。そのためコード片では接頭辞が付かない。

#### 手順 2 — 背景補正マスクの手直し：小さなかたまりの削除とマスクの膨張

`_bg_generate` は、マスクを使う前に 2<!--n:count--> つの手直しをする。面積の小さなかたまりを
マスクから消し、残ったマスクを外側へ太らせる（膨張）。`trendfill` も `spline1d` も
`_bg_generate` を呼ぶので（§1.3 の冒頭）、この手直しは 2<!--n:count--> つの方式に共通である。

![背景補正マスクから小さなかたまりを消して膨張させる様子](images/bg_mask_cleanup.ja.png)

図 3<!--n:label-->: 傾きと雑音のある合成の高さ画像で手順 2<!--n:label--> を行ったもの。画像には、斜めに横切る
まっすぐな繊維が 2<!--n:count--> 本ある。実際の `BGCalibrator` に、既定の設定、小さなかたまりを消さない
設定（`min_mask_component_area` = 1<!--n:example-->）、膨張しない設定（`mask_dilation` = 0<!--n:example-->）の 3<!--n:count--> 通りで
通した。各パネルの題の 2<!--n:count--> 行目は描いた変数で、→ の左はそれを作る関数である（`_bg_generate` は下のコード片、`_bg_calibrate` は §1.4 を参照）。
a: 高さ。b〜e は、この高さに半透明の水色でマスクを重ねたもの。b: 手順 1<!--n:label--> の印
（図 2<!--n:label--> の g の `raw_mask` にあたる）。繊維のほかに、ノイズの上の小さな印が画面全体に散らばる。
c: 面積が `min_mask_component_area` より小さいかたまりを消したもの。コードは `raw_mask` を
`keep[cc_labels]` で上書きする。ノイズの印でも、面積がそれ以上のものは残る。d: 消さずに膨張させたマスク。小さな印の 1<!--n:count--> つずつが四角い穴に広がる。
e: 消してから膨張させたマスク（既定）。c に残った印は、膨張で同じように広がる。d と e は、
calibrator が背景の候補から外した穴そのものである。f: 補正後の高さの、消さない場合と既定の
場合の差。差は行の方向に延びた四角い形で、画面全体に散らばる。g、h: 膨張させずに補正した高さと、
膨張させて補正した高さ（既定）。i: g と h の緑の行に沿った補正後の高さ。膨張させないと、右の
繊維の両脇が背景より低くなり、頂も低くなる。（作図: `scripts/make_doc_figures.py`。実際の
`BGCalibrator` で描き、d と e が calibrator の穴と一致すること、f の差が画像の 4<!--n:count--> つの区画の
どれにもあることを確かめる。）

**小さなかたまりの削除**

斜め隣も含めてつながった（8<!--n:literal in the quoted code--> 連結の）かたまりのうち、面積が
`min_mask_component_area`（既定 10<!--c:afm_nanofiber_analyzer/pipeline.py::ProcParams.min_mask_component_area--> 画素）より小さいものをマスクから消す。ねらいは、
手順 1<!--n:label--> のパターンがノイズに反応して付けた小さな印（誤検出）を取り除くことである（図 3<!--n:label--> の b と c）。
これをしないと、次の膨張で 1<!--n:count--> つの誤検出が一辺 $2d+1$ 画素の正方形に広がる（$d$ は次に説明する
膨張の幅 `mask_dilation`）。マスクの部分は背景の候補から外され、`trendfill` では §1.4 の手順 3<!--n:label--> で
まわりの背景の値で埋められる（以下ではこの部分を「穴」と呼ぶ）。そのため、消さずに膨張させると、
広がった穴の部分で作り直した背景が変わり、補正後の高さも変わる。その差は行の方向に延びた四角い
形で、画面全体に散らばる（図 3<!--n:label--> の d と f）。

面積で誤検出を見分けられる理由は次のとおりである。手順 1<!--n:label--> のパターン（+1<!--n:label--> → 0<!--n:label--> → −1<!--n:label--> と +1<!--n:label--> → −1<!--n:label--> の並び）は、
数画素ほどの大きさのノイズにも反応しうる。ノイズの多い画像や広い範囲を撮った画像では、
そうした小さな印が画面全体にびっしり散らばる。

この小さな印は、ほとんどがパターン 1<!--n:label--> から来る。1<!--n:count--> 行の中で印が付く長さを比べると分かる。

- パターン 1<!--n:label--> の印は、最短で 2<!--x:1 + 1 + 1 - 1--> 画素である（上り・平ら・下りが 1<!--n:definition--> 画素ずつで、
  最後の 1<!--n:definition--> 画素は印に含めない）。
- 長さの判定で採ったパターン 2<!--n:label--> の印は、1<!--n:count--> 行だけで `noise_detect_factor`（既定
  10<!--c:afm_nanofiber_analyzer/pipeline.py::ProcParams.noise_detect_factor-->）画素以上つながる。そのため面積がすでに
  `min_mask_component_area`（既定 10<!--c:afm_nanofiber_analyzer/pipeline.py::ProcParams.min_mask_component_area--> 画素）以上になり、消されない。
- それより短いパターン 2<!--n:label--> の印は、`noise_detect_factor` より長い物体の一部としてだけ残る。
  ただし、その物体が細く斜めに続くと、面積が `min_mask_component_area` より小さくなりうる。

この例外を除けば、既定の値どうしでは、面積が `min_mask_component_area` より小さな
かたまりはパターン 1<!--n:label--> から来る。なお、2<!--n:count--> つの既定値はどちらも 10<!--c:afm_nanofiber_analyzer/pipeline.py::ProcParams.min_mask_component_area--> だが、別々の
パラメータである。`noise_detect_factor` を小さくすると、パターン 2<!--n:label--> も小さなかたまりを作る。
`BGCalibrator` をプログラムから直接作るときの既定値は 2<!--c:afm_nanofiber_analyzer/bg_calibrator.py::BGCalibrator.__init__(noise_detect_factor)--> なので、この場合にあたる。

**マスクの膨張**

マスクを `mask_dilation` px（既定 3<!--c:afm_nanofiber_analyzer/pipeline.py::ProcParams.mask_dilation-->）だけ外側へ太らせる。
繊維の「肩」（斜面のすそ）の画素は `_extract_fiber` では拾いきれず、まだ繊維の
高さが少し残っている。これを背景の候補に残すと背景の推定が持ち上がり、
繊維の両脇を引きすぎて、暗い縁取り（ハロー）ができる（図 3<!--n:label--> の g〜i）。

小さなかたまりを消すのは、膨張が有効（`mask_dilation` > 0<!--n:literal in the quoted code-->）で、しかも
`min_mask_component_area` が 1<!--n:literal in the quoted code--> より大きいときだけである。膨張しないなら誤検出が
広がらないので、この掃除はしない。コードの `tri_difx_fill[1:, :]` と
`tri_dify_fill[:, 1:]` は、X と Y の地図を合わせる前に、どちらも最初の行と列を切り落とした
画像（表記規則を参照）と同じマス目にそろえるためのものである。X の地図は、差を右の
画素の位置に置くので、列はすでにそろっているが、行は元の画像のままなので最初の行を
落とす。Y の地図はその逆で、最初の列を落とす。

```python
# source: afm_nanofiber_analyzer/bg_calibrator.py::BGCalibrator._bg_generate
# X と Y の印を同じマス目にそろえて合わせる（どちらかで印が付けば繊維。上の図の b）
raw_mask = (np.abs(tri_difx_fill[1:, :]) + np.abs(tri_dify_fill[:, 1:])) > 0
# 膨張するときだけ、小さなかたまりを消す
if self.mask_dilation > 0 and self.min_mask_component_area > 1:
    # connectedComponentsWithStats は、つながった画素に番号を付け、番号の数（背景にも番号が一つ付き、数に入る）、画素ごとの番号、番号ごとの表（囲む長方形の左端・上端・幅・高さと画素数）、重心を返す
    n_cc, cc_labels, cc_stats, _cc_centroids = cv2.connectedComponentsWithStats(
        raw_mask.astype(np.uint8), connectivity=8,
    )
    # 背景を除き、面積が min_mask_component_area 以上のかたまりを残す（上の図の c）
    keep = np.zeros(n_cc, dtype=bool)
    if n_cc > 1:
        keep[1:] = cc_stats[1:, cv2.CC_STAT_AREA] >= self.min_mask_component_area
    raw_mask = keep[cc_labels]
# 膨張：四方に mask_dilation 画素ずつ広がる正方形の窓で太らせる（上の図の e。小さなかたまりを消さなければ d）
if self.mask_dilation > 0:
    kernel = np.ones(
        (self.mask_dilation * 2 + 1, self.mask_dilation * 2 + 1),
        dtype=np.uint8,
    )
    # dilate は、窓の中に一つでも繊維の画素があれば、窓の中心の画素を繊維にする
    fiber_mask = cv2.dilate(raw_mask.astype(np.uint8), kernel).astype(bool)
else:
    fiber_mask = raw_mask
```

マスクそのものを、呼び出し側が与えることもできる。`BGCalibrator.calibrate_with_mask`
は、与えたマスクで同じ補正を実行する。このときも、手順 1<!--n:label--> の検出と上の掃除・膨張は
いつもどおり行うが、できたマスクは使わず、この時点で与えたマスクに置き換える。与えた
マスクには掃除も膨張もかけず、そのまま使う。その後の処理（`trendfill` は §1.4 の手順 3<!--n:label-->、
`spline1d` は §1.6 の穴埋め）は変わらない。バンドル編集ツール
（`guis/GUI06_Bundle_Editor.py`）は、手で直したマスクで補正をやり直すためにこれを使う。
解析そのものがマスクを与えることはない。

```python
# source: afm_nanofiber_analyzer/bg_calibrator.py::BGCalibrator._bg_generate
# マスクが与えられていれば、検出したマスクの代わりにそれを使う
if self._given_fiber_mask is not None:
    fiber_mask = self._given_fiber_mask
```

### 1.4 `trendfill` — 既定の方式

名前のとおり、トレンド (trend) を引いてから穴を埋める (fill) 方式である。古い
名前 `inpaint` が書かれたパラメータファイルも、`bg_calibrator.BG_METHOD_ALIASES`
が今の名前に読み替えるので、そのまま使える。

この方式は、§1.3 の手順 1<!--n:label--> と手順 2<!--n:label--> で背景補正マスクを作り、手順 3<!--n:label--> で穴を埋めて背景を作り、
元の画像から引く。`_call_trendfill` は、次のように処理を呼び出す。コード片の中のコメントは、
その行がどの手順にあたるかを示す。

```python
# source: afm_nanofiber_analyzer/bg_calibrator.py::BGCalibrator._call_trendfill
# 手順 1（§1.3）：繊維の画素を見つける
self._detect_fiber_mask(image.original_image)
# 手順 2（§1.3）と手順 3 の前半：マスクを掃除して太らせ、穴を埋めて背景を作る
self.bg_only, self.bg_sm = self._bg_generate(image.original_image, self.tri_difx_fill, self.tri_dify_fill)
# 省略：どの方式を実行したかが分かるよう、ほかの方式の途中結果を None にしておく
...
# 手順 3 の最後：元の画像から背景を引く
calibrated_image = self._bg_calibrate(image.original_image, self.bg_sm)
# 保存する（この節の最後の「結果の保存」）
self._store(image, calibrated_image)
```

#### 手順 3 — 穴を埋めて背景を作り、元の画像から引く

穴は、**いちばん近い背景の画素**（同じ行の中に限らず、上下の行も含めて、画像の平面上で
いちばん近い画素）の値で埋める（いちばん近い画素を探すのには
`scipy.ndimage.distance_transform_edt` を使う）。背景の画素にとっていちばん近い背景の
画素は自分自身なので、背景の画素の値は変わらない。

この埋め方では、穴の中は近くの背景の値をそのまま写した平らな面になり、傾きを
再現できない。そこで、埋める前に、背景の画素だけに当てはめたトレンド（§1.2。
当てはめ方は下の「トレンドの当てはめ」）を画像から引いておく。

埋め終わった面を Savitzky–Golay フィルタで X 方向になめらかにし（§1.2）、トレンドを
足し戻す。これが背景になり、`_bg_calibrate` が元の画像から背景を引く。

![trendfill が繊維の穴を埋める様子](images/trendfill_fill.ja.png)

図 4<!--n:label-->: 傾いてたわんだ合成の高さ画像に、Y 方向にまっすぐな繊維 2<!--n:count--> 本を置いて、
手順 3<!--n:label--> を行ったもの。背景補正マスクは検出させずに与えた。合成のノイズの中で検出が何を
拾うかに図が左右されないようにするためで、穴埋め・平滑化・引き算は下のコードと
同じである。図の 1<!--n:count--> 行が 1<!--n:count--> つの工程で、左がその画像、右はその画像を緑の破線の行に沿って
読んだもので、同じ緑で描いてある。灰色は比べるために重ねた、それより前の画像である。
水色の線の間が背景補正マスク（穴）で、線はマスクの左右の縁である（上下の縁は画像の外に
ある）。グラフでも穴を同じ水色で塗ってある。左の画像の題の最後の行は描いた変数で、→ の左はそれを作る
関数である（下のコード片を参照）。d は、コードが変数に入れずに使う式の値である。(a) 元の高さ。(b) トレンド。背景の画素だけに
当てはめた 2<!--n:definition--> 次曲面である。(c) 元の高さ − トレンドの穴を、いちばん近い背景の画素の値で
埋めたもの。左半分は左の縁の値、右半分は右の縁の値になる。(d) c を §1.2 の
Savitzky–Golay フィルタで行ごとになめらかにしたもの。窓は 31<!--c:afm_nanofiber_analyzer/pipeline.py::ProcParams.savgol_window--> 画素で、画素ごとのノイズと
穴の中の段差がならされる。(e) d にトレンドを戻したものが背景。(f) 元の高さ − 背景。
c と d は、ほかの画像より狭い色の目盛りで描いてある。（作図:
`scripts/make_doc_figures.py`。与えたマスクで方式を実行する
`BGCalibrator.calibrate_with_mask` を使う。）

`_bg_generate` は、§1.3 の手順 2<!--n:label--> で作った背景補正マスク `fiber_mask` を反転して、背景の
画素を True とする `valid_mask` を作り、トレンドの当てはめに渡す。

```python
# source: afm_nanofiber_analyzer/bg_calibrator.py::BGCalibrator._bg_generate
# 最初の行と列を切り落とした画像（表記規則）。上の図の a
crop = original[1:, 1:]
# 背景の画素だけの画像（穴は値なし）
bg_only = np.where(~fiber_mask, crop, float('nan'))
# 背景補正マスクを反転する。背景の画素が True
valid_mask = ~fiber_mask
# 背景の画素がまったく無ければ、背景を全面ゼロにする
if not valid_mask.any():
    return bg_only, np.zeros_like(crop, dtype=np.float64)
# 背景の画素だけにトレンドを当てはめる（下の「トレンドの当てはめ」）。上の図の b
bg_trend = self._fit_trend_surface(crop, valid_mask)
```

**トレンドの当てはめ**

`_fit_trend_surface` が当てはめるのは、平面ではなく**2<!--n:definition--> 次曲面**である。実際の
スキャンは傾いているだけでなく、皿のようにたわんでいることがあるからである
（§1.1）。2<!--n:definition--> 次の項を作る前に座標を $[-1, 1]$ の範囲に直す（理由は下のコードの
コメントにある）。背景の画素の並び方が偏っていると（たとえば
全部の点が 1<!--n:count--> 行に並んでいると）、曲面は一通りに決まらない。それでも、使っている
計算（`numpy.linalg.lstsq`）は何も言わずに答えを返してしまう。そこで、曲面が一通りに
決まるかをはっきり調べ、決まらなければ 2<!--n:definition--> 次曲面 → 平面 → 背景の平均の
高さ、の順に簡単なものへ切り替える。

座標を $x_n, y_n \in [-1, 1]$ に直すと、当てはめる曲面は

$$
T(x, y) = a\,x_n^2 + b\,y_n^2 + c\,x_n y_n + d\,x_n + e\,y_n + g
$$

であり、`valid_mask` が True の画素、つまり背景の画素だけを使って、最小二乗法で係数を
求める。`trendfill` では、上のコードのとおり背景補正マスクの外の画素である。`tophat` は
全部の画素を（§1.5）、`spline1d` は背景補正マスクの外の画素を（§1.6）、`valid_mask` として渡す。

```python
# source: afm_nanofiber_analyzer/bg_calibrator.py::BGCalibrator._fit_trend_surface
h, w = image.shape
# 次の y_grid から y_n までで、二次曲面の式 T(x, y) の x と y、つまり各画素の位置を作る。高さは image に入っているので、位置を同じ形の配列で用意する。
# まず、各画素の行番号（y_grid）と列番号（x_grid）を入れる。x_grid[i, j] が画素 image[i, j] の x 座標
y_grid, x_grid = np.mgrid[0:h, 0:w]
# 座標の目盛りを付け替え、最初の画素が -1、最後の画素が 1 になるようにする（x、y それぞれ）。これが式の x_n と y_n。
# 目盛りを変えても当てはまる曲面は同じで、変わるのは係数の値だけ。
# 画素番号のまま使うと、x_grid は最大 w - 1、x_grid * x_grid はその二乗まで大きくなり、すべて 1 の定数項 ones とけたが大きく離れる。
# 大きさのかけ離れた列が下の design に並ぶと lstsq の答えが丸め誤差の影響を受けやすくなるので、どの項も 1 前後にそろえる
x_n = x_grid / max(w - 1, 1) * 2.0 - 1.0
y_n = y_grid / max(h - 1, 1) * 2.0 - 1.0
# 式の定数項 g に掛かる項。全部の画素で 1
ones = np.ones_like(x_n)
# 当てはめに使うのは背景の画素の高さだけ。式の T をこの z に合わせる
z = image[valid_mask]
# まず二次曲面（式の六つの項）、だめなら平面の項で試す
for terms in (
    # 二次曲面の項。式の係数 a、b、c、d、e、g が、この順に掛かる
    (x_n * x_n, y_n * y_n, x_n * y_n, x_n, y_n, ones),
    # 平面の項。式から x_n と y_n の二次の項を除いたもの
    (x_n, y_n, ones),
):
    # 表 design を作る。各行が背景の画素一つ、各列が式の項一つで、その画素での項の値が入る
    design = np.column_stack([t[valid_mask] for t in terms])
    # 最小二乗法で係数を求める。design に係数を掛けたものが背景の高さ z に最もよく合う（差の二乗の和が最小になる）係数である。coef には terms と同じ順に係数が入る（二次曲面なら a、b、c、d、e、g）
    coef, _residuals, rank, _singular = np.linalg.lstsq(design, z, rcond=None)
    # 係数が一通りに決まったときだけ、その曲面を返す
    if rank == design.shape[1]:
        # 係数と項を掛けて足したものが式の T。terms は画像全体の配列なので、背景の画素だけで決めた曲面を、繊維の画素も含む全部の画素で計算する
        return sum(c * t for c, t in zip(coef, terms))
# どちらも決まらなければ、背景の平均の高さの平らな面を返す
return np.full(image.shape, float(np.mean(z)), dtype=np.float64)
```

`_bg_generate` は、このトレンドを引いた画像の穴を埋め、なめらかにしてからトレンドを戻す。

```python
# source: afm_nanofiber_analyzer/bg_calibrator.py::BGCalibrator._bg_generate
# トレンドを引く
detrended = crop - bg_trend
# 各画素について、いちばん近い背景の画素の位置。distance_transform_edt は、True の画素（穴）ごとに、いちばん近い False の画素（背景）の位置を返す。背景の画素では自分自身の位置になる
nearest_idx = distance_transform_edt(
    fiber_mask, return_distances=False, return_indices=True,
)
# 穴を、その画素の値で埋める。上の図の c
bg_int = detrended[tuple(nearest_idx)]
# X 方向になめらかにし（§1.2。上の図の d）、トレンドを戻したものが背景（上の図の e）
# savgol_filter（Savitzky–Golay フィルタ）は、各行に沿って savgol_window 画素の窓ごとに savgol_polyorder 次の多項式を最小二乗で当てはめ、窓の中心の値をその多項式の値に置き換える
bg_sm = signal.savgol_filter(
    bg_int, self.savgol_window, self.savgol_polyorder,
) + bg_trend
return bg_only, bg_sm
```

```python
# source: afm_nanofiber_analyzer/bg_calibrator.py::BGCalibrator._bg_calibrate
# 最初の行と列を切り落とした元の画像から、背景を引く。上の図の f
height_bgcalib = original[1:, 1:] - bg_sm
return height_bgcalib
```

#### 結果の保存 — 最後の中央値フィルタ（任意）

どの方式でも、背景を引いた後の画像に
3<!--n:literal in the quoted code-->×3<!--n:literal in the quoted code--> の中央値フィルタをかけることができる。`apply_median`（既定は無効）で有効に
する。有効にすると、点状に残ったノイズは減るが、いちばん鋭い高さの特徴も鈍る。
行または列に沿って走る尾根では、頂上を中心とする 3<!--n:literal in the quoted code-->×3<!--n:literal in the quoted code--> の窓の中央値は 1<!--n:count--> 画素脇の
高さになる（9<!--n:count--> 個の標本のうち頂上にあるのは 3<!--n:count--> 個だけである）。そのため細い繊維の
頂上は低く出て、その量は繊維の向きによって変わる。そこで、フィルタをかけた画像は
二値化（§2）と細線化（§3）が読む `detection_image` だけにし、中心線とすべての
高さを読む、保存用の `calibrated_image` には決してかけない。どの方式も最後に
`BGCalibrator._store` を呼ぶ。

```python
# source: afm_nanofiber_analyzer/bg_calibrator.py::BGCalibrator._store
# 保存用の高さには、中央値フィルタをかけない
image.calibrated_image = calibrated_image
# 二値化と細線化が読む高さ。apply_median が有効なときだけ中央値フィルタをかける
# medianBlur は、各画素を、その画素を中心とする 3×3 の窓の値の中央値に置き換える
image.detection_image = (
    cv2.medianBlur(np.asarray(calibrated_image, dtype=np.float32), ksize=3)
    if self.apply_median else calibrated_image
)
```

### 1.5 `tophat` — 高速・マスク不要

`_call_tophat` は、直径 `tophat_se_size`（既定 25<!--c:afm_nanofiber_analyzer/pipeline.py::ProcParams.tophat_se_size--> px）の円盤（コードでは
`cv2.MORPH_ELLIPSE`）を使った**オープニング**（opening）で背景を見積もる。

オープニングは、次の 2<!--n:count--> つの操作を続けて行う処理である。細い出っ張りだけを消し、
それ以外は元のまま残す。ここでの「収縮」「膨張」は高さの値に対する操作で、§1.3 の
白黒のマスクの膨張とは対象が違う。

1. **最小値フィルタ（収縮）**: 各画素を、その周りの円盤の中でいちばん低い値に
   置き換える。円盤より細い山は、周りの低い値に置き換わって消える。太い山は、
   縁が削られて細くなるだけで残る。
2. **最大値フィルタ（膨張）**: 各画素を、その周りの円盤の中でいちばん高い値に
   置き換える。削られた太い山の縁が元に戻る。上の 1<!--n:label-->. で消えた細い山は、もう無い
   ので戻らない。

`_call_tophat` は、トレンドを引いた画像にこの 2<!--n:count--> つの操作をかけ、トレンドを戻したものを
背景とする。他の 2<!--n:count--> 方式と違い、背景をなめらかにしない（§1.2）。オープニングの形が
見積もりそのものであり、これを X 方向になめらかにすると、オープニングが背景に残す円盤より
太い構造の縁がぼけ、引いた後に縁の内側に山、外側に谷が残るからである。その工程を順に
描いたのが図 5<!--n:label--> である。

![tophat の各工程を画像と断面で見る](images/tophat_steps.ja.png)

図 5<!--n:label-->: 傾きとたわみのある合成の高さ画像（細い繊維、円盤に近い太さの繊維、円盤より
太い丸い凝集体。ノイズ入り）に、`bg_method='tophat'` の実際の `BGCalibrator` をかけたときの各工程。
2<!--n:count--> 本の繊維は同じ高さの同じ形（ガウス形）で、太さだけが違う。左は画像、右は緑の破線の行に沿った
グラフで、灰色は比べる前の工程である。各パネルの題の最後の行は、`_call_tophat` の中でそれに
あたるものである（下のコード片）。(a) 元の高さ。(b) 繊維も含めた全部の画素に当てはめたトレンド。
(c) 元の高さからトレンドを引いたもの。トレンドは繊維と凝集体も含めて当てはめたので、基板は場所に
よって 0<!--n:definition--> nm より少し低い。画像の水色の円は、d と e で当てる円盤を画像と同じ縮尺で描いたもの
である。細い繊維の上の円は繊維より広く、横の基板まで届く。円盤に近い太さの繊維の上の円は、基板まで
届かずに繊維の裾に乗る。凝集体の中の円は、全体が凝集体に乗る。グラフの水色の線は、円と同じ
位置と幅で、円盤を下から当てたときにそこで背景として引かれる高さ（オープニングの値）を示す。(d) c の最小値フィルタ。細い繊維は
消えて基板の高さになる。円盤に近い太さの繊維は上の部分が削られて低い山になり、凝集体は縁が削られて
細くなる。(e) d の最大値フィルタ。これがオープニングである。凝集体の縁は元に戻るが、d で削られた
繊維の部分は戻らない。円盤に近い太さの繊維は、下の部分だけがオープニングに入る。(f) e に
トレンドを戻した背景。(g) 元の高さから背景と画像全体の中央値を引いたもの。細い繊維はほぼ元の
高さで残る。円盤に近い太さの繊維は、オープニングに入った下の部分のぶん低くなって残る。凝集体は
縁も含めてほぼ消える。（作図: `scripts/make_doc_figures.py`。最小値フィルタの後に最大値フィルタを
かけたものがコードのオープニングに一致すること、各工程がコードの保存した背景と補正後の画像を
与えること、題に書いた各工程の結果、3<!--n:count--> つの円の位置を確かめる。）

この方式では、繊維が「円盤より細い山」（図 5<!--n:label--> の細い繊維）にあたる。オープニングを
かけると繊維だけが消えて基板が残るので、それを背景とする。そのため円盤は、画像の中でいちばん太い
繊維より大きくしなければならない。これが守るべき条件で、典型的な繊維の幅の
2〜3<!--n:rule of thumb from the tophat_se_size docstring--> 倍が、その条件を満たす大きさの目安である。円盤より太い繊維は消えずに背景に残り、背景と一緒に引かれて
しまう。太さが円盤に近い繊維でも、下の部分が背景に入り、そのぶん低く出る（図 5<!--n:label--> の円盤に近い太さの
繊維）。元の画像からオープニングの結果を引いた残り `original - opening` は、画像処理で
white top-hat と呼ばれる操作にあたる。

この方式は背景補正マスクを作らないので、トレンドの曲面も繊維を含めた全部の画素に
当てはめる（`_fit_trend_surface` に、全部の画素が True の `valid_mask` を渡す。当てはめ方は
§1.4 手順 3<!--n:label-->）。トレンドを引いた画像にオープニングをかけ、その後でトレンドを戻す。
繊維はトレンドの曲面を上へ偏らせるが、どこでも同じだけの上がり分は、オープニングを
そのまま通るので、結果を変えない。結果に残るのは、偏りの
場所による違いだけである（`_call_tophat` のコメント）。

```python
# source: afm_nanofiber_analyzer/bg_calibrator.py::BGCalibrator._call_tophat
# 直径 tophat_se_size の円盤。getStructuringElement に MORPH_ELLIPSE を渡すと、その大きさの正方形に内接する円盤の形の窓になる（円周付近のどの画素を含めるかは OpenCV の描き方で決まる）
se = cv2.getStructuringElement(
    cv2.MORPH_ELLIPSE,
    (self.tophat_se_size, self.tophat_se_size),
)
# 繊維も含めた全部の画素にトレンドを当てはめる（§1.4 手順 3）。上の図の b
bg_trend = self._fit_trend_surface(
    original, np.ones(original.shape, dtype=bool),
)
# トレンドを引いた画像にオープニングをかける（下の一つ目のポイント）。上の図の c〜e
# morphologyEx の MORPH_OPEN がオープニング：各画素を窓の中の最小値にし、その結果の各画素を窓の中の最大値にする
opened_detrended = cv2.morphologyEx(
    (original - bg_trend).astype(np.float32), cv2.MORPH_OPEN, se,
).astype(np.float64)
# トレンドを戻したオープニングが、なめらかにせずにそのまま背景になる。上の図の f。下の図の b は、元の高さからこれを引いたもの
self.bg_open = opened_detrended + bg_trend
# 同じ配列を、他の方式が背景に付ける名前でも持つ
self.bg_sm = self.bg_open
# 最初の行と列を切り落として（表記規則）、元の画像から背景を引く
calibrated_image = original[1:, 1:] - self.bg_sm[1:, 1:]
# 画像全体の中央値を引く（下の二つ目のポイント）。ここまでが、上の図の g
calibrated_image -= np.median(calibrated_image)
```

欠かせないポイントが 2<!--n:count--> つある。

**先に傾き（トレンド）を引いてからオープニングをかける。** 画像の端から円盤の
半径までの帯では、円盤が画像の外にはみ出し、外側の値を使えない。最小値フィルタは
画像の中に残った部分だけから最小値を取り、その結果は最大値フィルタでも元に戻らない。
平らな画像なら、外側の値も内側と同じなので、使えなくても結果は変わらない。
傾いた画像では外側の値が内側と違うので、オープニングの結果が平面からずれ、上り側の
縁に沿って帯が残る（[個別データでの評価](validation.ja.md) §1.4）。先に傾きを引いておけば、
このずれの元になる傾き自体が無くなる（図 6<!--n:label-->）。

![傾いた画像をそのままオープニングする](images/tophat_tilt.ja.png)

図 6<!--n:label-->: 細い繊維 2<!--n:count--> 本がある傾いた合成画像を、そのままオープニングした場合（a）と、
`_call_tophat` のように先にトレンドを引いた場合（b）。どちらも、オープニングを元の高さから
引いたもの（b で引いたオープニングは、コードの `bg_open` で、`_call_tophat` が引く背景である）。a と b の題の
最後の行は、`_call_tophat` との対応である。傾きは説明のため
大きくしてある。(c) a の破線の行の、繊維のまわりの断面。坂の上では、平らな円盤は
下側の端が当たって止まるので、繊維から離れた所ではオープニングは坂に沿う。繊維の
下では、円盤は繊維に支えられて真下の基板より高い位置で止まる。そのため背景が
そこで持ち上がり、繊維が低く出る。(d) 同じ行の上り側の縁。円盤の中心は画像の外に
出られないので、縁でいちばん高い円盤は中心が縁にあり、外側の半分が画像の外に
はみ出す。その高さは縁から半径だけ内側の坂の高さで、坂とのすき間が帯になる。
(e) この行で、引いた後に残る高さ。そのままオープニングすると繊維が低くなり、縁に
向かって帯が立ち上がる。先にトレンドを引けば、どちらも出ない。（作図:
`scripts/make_doc_figures.py`。c と d の円盤は、`_call_tophat` と同じ構造要素での
OpenCV の収縮の値の高さに描く。）

**最後に中央値を引いて高さをそろえ直す。** オープニングは、凹凸の「下側の縁」を
なぞるような見積もりになる。ノイズのある基板では、ノイズの谷の底に張り付いて
しまう。そのため背景を引いた後の基板の高さは、ノイズの谷の深さの分だけプラス側に
浮く。画像全体の中央値を引いてこれを 0<!--n:definition--> nm に戻し、`global_threshold`、
`low_threshold`、`bp_height` が、他の 2<!--n:count--> 方式（背景をなめらかにして作るので、
ノイズの真ん中を通る）と同じ意味になるようにする。繊維が画像のおよそ半分より少ない
面積しか覆っていなければ、中央値は繊維に引っぱられず基板の高さを表す。

### 1.6 `spline1d` — ラインノイズの目立つ測定データ向きの方式

`_call_spline1d` は、§1.3 の背景補正マスク（`trendfill` と同じもの）を使う。そのうえで、穴（繊維で隠れた画素）を、
画像の行または列 1<!--n:count--> 本ごとに、次数 `spline1d_degree`（既定 2<!--c:afm_nanofiber_analyzer/pipeline.py::ProcParams.spline1d_degree-->）の
1<!--n:definition--> 次元 B スプラインで埋める（直線で埋める場合は後で述べる）。`spline1d_axis` が既定の `'x'` なら
行ごとに、同じ行の左右にある背景の値から埋め、`'y'` なら列ごとに、同じ列の上下にある背景の値から
埋める。以下、「行（列）」は、`'x'` なら行、`'y'` なら列のことである。スプラインで埋めるとき、
その曲線は、点を必ず通るのではなく、点の近くをなめらかに通る曲線（平滑化スプライン）である。コードは pandas の `interpolate(method='spline')` を
呼び、pandas はこれを `scipy.interpolate.UnivariateSpline` で計算する。そのとき平滑化の
強さ `s` を指定しないので、scipy の既定値（点の数）が使われ、曲線は点からずれうる。
この既定値は、ずれの二乗平均の平方根が 1<!--n:definition--> nm 以下という条件にあたるので、節点が入るかどうかは、
高さを nm で測ったときのずれの大きさで決まる。同梱の 3<!--n:count--> 枚のスキャンでは、どの行にも内側の節点が
置かれず、穴埋めは、行ごとに 2<!--c:afm_nanofiber_analyzer/pipeline.py::ProcParams.spline1d_degree--> 次式を最小二乗法で当てはめたものになった
（[個別データでの評価](validation.ja.md) §1.13）。
埋めるのは穴の画素だけで、この段階では背景の画素の値は変えない。行（列）どうしは互いに影響しない。
各行（列）の穴は、その行（列）自身の値だけから埋めるので、埋めた背景はその行（列）独自の高さの水準を保つ。
高速走査軸（探針が走査ラインに沿って往復する方向）が X、つまり行の方向である普通の撮り方では、
画像の行 1<!--n:count--> 本が走査ライン 1<!--n:count--> 本にあたる。このとき `'x'` で保たれる水準は、走査ラインごとの高さのずれ
（走査中のドリフトなどが作る横縞）である。このずれは背景に含まれるので、背景を
引くと横縞も一緒に消える。どちらの向きを選んでも、後の Savitzky–Golay による
平滑化は X 方向（行に沿った方向）にしかかからない。そのため `'y'` を選ぶと、列ごとに
保った高さの水準は、この平滑化で、横に `savgol_window` 画素の範囲にある列どうしで
ならされる。テスト入力では、`'y'` は横縞を消さず、かえって画像全体に横帯を作った
（[個別データでの評価](validation.ja.md) §1.5）。横縞のある入力を 90<!--n:definition--> 度回して縦縞にした画像でも、
`'y'` は走査ラインのずれを消さなかった（同 §1.5）。

`trendfill` と同じく、穴を埋める前に、背景の画素だけに当てはめたトレンドを画像
から引いておき、Savitzky–Golay フィルタでならした**後で**足し戻す。トレンドを
引いておくのは、穴埋めが試料の傾きやたわみを再現しなくて済むようにするためである。
ならした後で足し戻すのは、既定の次数 1<!--c:afm_nanofiber_analyzer/pipeline.py::ProcParams.savgol_polyorder--> のこのフィルタが、X 方向の 2<!--n:definition--> 次の曲がりを
再現しないからである。トレンドを足し戻してからならすと、背景が、トレンドの X 方向の
曲がりに比例する量だけずれる。ずれは、行の内側ではどこも同じ値で、行の両端の窓の中
では位置によって変わる。テスト入力でのその大きさは、[個別データでの評価](validation.ja.md) §1.7 にある。

既定の向きは `'x'` である（2<!--n:count--> つの向きをテスト入力で比べた結果は、
[個別データでの評価](validation.ja.md) §1.5 にある）。行（列）の中の、繊維で隠れていない値（有効サンプル）が
`spline1d_degree` + 1<!--n:literal in the quoted code--> 個より少ないとき、または次数が 2<!--n:literal in the quoted code--> より小さいときは、
スプラインの代わりに直線で埋める。この直線は、穴の両側でいちばん近い有効サンプルどうしを結ぶもので、
点を通り、ならさない。したがって次数 1<!--n:parameter value named in the text--> を選ぶと、どの行（列）もこの直線で埋まり、平滑化スプラインは
使われない。

行（列）の両端では、わざと**形を外へ延ばさない（外挿しない）**。各行（列）の最初と
最後の有効サンプルより外側には、片側にしか背景のデータが無い。
`_spline1d_fill` は、両端の区間を**その行（列）自身の、端にいちばん近い背景の
値の平均**で一定に埋める。平均する値の数（`end_window`）には `savgol_window`
（既定 31<!--c:afm_nanofiber_analyzer/pipeline.py::ProcParams.savgol_window-->）を使う。`spline1d_axis` が既定の `'x'` なら各行の左端と右端の外側を、
`'y'` なら各列の上端と下端の外側を、この平均で埋める。たくさんの値を
平均するのは、その高さに画素ごとのノイズを持ち込まないためである。有効サンプルが
2<!--n:literal in the quoted code--> 点より少ない行（列）だけは埋めずに残し、その画素は 2<!--n:definition--> 次元でいちばん近い
背景の画素の値で埋める。

この工程を順に描き、同じ穴を `trendfill` で埋めた場合と比べたのが図 7<!--n:label--> である。

![spline1d の各工程と、trendfill が同じ穴を埋める様子](images/spline1d_fill.ja.png)

図 7<!--n:label-->: 合成の高さ画像に `_call_spline1d` の工程を行い、同じ画像に `trendfill` を
かけたものと比べた。画像は傾いていて、走査ラインごとに高さがずれ（画像の行 1<!--n:count--> 本が走査ライン
1<!--n:count--> 本）、Y 方向にまっすぐな繊維と、どの行でも左端まで続く凝集体がある。背景補正マスクは、
図 4<!--n:label--> と同じく検出させずに与えた。穴埋め・平滑化・引き算は下のコードと同じである。
両方式に同じマスクを与えたので、トレンドは共通で、違いは穴埋めだけである。図の a〜f の行は
1<!--n:count--> 行が 1<!--n:count--> つの工程で、左がその画像、右はその画像を緑の破線の行に沿って読んだもので、
同じ緑で描いてある。灰色は比べるために重ねた、それより前の画像である。水色の線は背景補正
マスク（穴）の縁で、グラフでも穴を同じ水色で塗ってある。左の画像の題の最後の行は描いた変数で、
→ の左はそれを作る関数である（`_call_trendfill` と `_bg_generate` は §1.4、`_call_spline1d` は
下のコード片）。(a) 元の高さ。(b) トレンド。背景の画素だけに当てはめた 2<!--n:definition--> 次曲面である。
(c) 元の高さ − トレンドの穴を、`_spline1d_fill` でその行自身の値から埋めたもの。走査ライン
ごとのずれの横縞は、背景と同じように埋めた穴の中も通る。破線の行はトレンドより低い。その行の
中の穴はこの行の平滑化スプラインで、左端の区間はこの行の端にいちばん近い背景の値
31<!--c:afm_nanofiber_analyzer/pipeline.py::ProcParams.savgol_window--> 個の平均で埋まり、どちらもこの行の高さの水準にとどまる。(d) c を §1.2 の
Savitzky–Golay フィルタで X 方向になめらかにしたもの。窓は 31<!--c:afm_nanofiber_analyzer/pipeline.py::ProcParams.savgol_window--> 画素で、横縞は残る。
(e) d にトレンドを戻したものが背景。(f) 元の高さ − 背景。横縞は背景と一緒に引かれ、繊維と
凝集体が残る。(g)・(h) `spline1d` と `trendfill` の、元の高さ − 背景。f と同じ色の目盛りで横に
並べてある。凝集体の上では、`spline1d` は横縞を残さず、`trendfill` は行ごとに横縞を残す。(i) 緑の
破線の行でトレンドを引いたものと、各方式の穴の埋め方。`spline1d` は端の区間を c で述べた平均で
埋め、`trendfill` はその大部分を別の行の縁の画素の値で埋める。(j) g と h の紫の破線の列（どの行でも
凝集体の下）で、
各方式がそこに作った背景（トレンドを引いた値）を走査ラインごとに並べ、正しい背景と比べたもの。
正しい背景は、作った画像なので分かる。`spline1d` は正しい背景に行ごとに沿い、`trendfill` は
外れる。画像の c と d は、ほかの画像より狭い色の目盛りで描いてある。（作図:
`scripts/make_doc_figures.py`。これらの工程が、コードの保存した背景と補正後の画像を与える
ことを確かめる。与えたマスクで方式を実行する `BGCalibrator.calibrate_with_mask` を使う。）

```python
# source: afm_nanofiber_analyzer/bg_calibrator.py::BGCalibrator._call_spline1d
# trendfill と同じ背景補正マスクを作る（§1.3 の手順 1 と手順 2）
self._detect_fiber_mask(original)
# ここで作られる背景は捨て、どこが背景の画素かだけを使う
self.bg_only, _ = self._bg_generate(original, self.tri_difx_fill, self.tri_dify_fill)
# 省略：他の方式の途中結果を消す
...
# 最初の行と列を切り落とした画像（表記規則）。上の図の a
crop = original[1:, 1:]
# bg_only で値のある画素、つまり背景補正マスクの外の画素が背景の画素
valid_mask = ~np.isnan(self.bg_only)
# 省略：背景の画素が無ければ、トレンドも背景も全面ゼロにする
...
# 背景の画素だけに当てはめたトレンド（§1.4 手順 3。上の図の b）を引き、繊維の画素は値なしにする。上の図の c の緑の線
bg_trend = self._fit_trend_surface(crop, valid_mask)
detrended = np.where(valid_mask, crop - bg_trend, float('nan'))
# 行（列）ごとにスプラインで穴を埋め、両端は一定の高さで埋める（下の関数）。上の図の c
bg_int = self._spline1d_fill(
    detrended, axis=self.spline1d_axis, order=self.spline1d_degree,
    end_window=self.savgol_window,
)
# それでも埋まらない画素は、二次元でいちばん近い背景の画素の値で埋める
unfilled = np.isnan(bg_int)
if unfilled.any():
    nearest_idx = distance_transform_edt(
        ~valid_mask, return_distances=False, return_indices=True,
    )
    # トレンドを引いた値（detrended と同じ値）。繊維の画素の 0.0 は仮の値で、いちばん近い画素は必ず背景の画素なので使われない
    nearest = np.where(valid_mask, crop - bg_trend, 0.0)[tuple(nearest_idx)]
    bg_int = np.where(unfilled, nearest, bg_int)
# 省略：平滑化する前の背景（トレンドを戻したもの）を途中結果として残す
...
# X 方向になめらかにし（§1.2。上の図の d）、そのあとでトレンドを戻したものが背景（上の図の e）
# savgol_filter（Savitzky–Golay フィルタ）は、各行に沿って savgol_window 画素の窓ごとに savgol_polyorder 次の多項式を最小二乗で当てはめ、窓の中心の値をその多項式の値に置き換える
self.bg_sm = signal.savgol_filter(
    bg_int, self.savgol_window, self.savgol_polyorder,
) + bg_trend
# 元の画像から背景を引く（表記規則）。上の図の f
calibrated_image = original[1:, 1:] - self.bg_sm
```

`_spline1d_fill` は、行（列）1<!--n:count--> 本ごとに次のように埋める。コードの `line` が、その 1<!--n:count--> 本の値である。

```python
# source: afm_nanofiber_analyzer/bg_calibrator.py::BGCalibrator._spline1d_fill
# 行（列）を一本ずつ埋める（work の各列が一本。'x' のときは転置してある）
for c in range(work.shape[1]):
    line = work[:, c]
    # 有効サンプル（値のある画素）と、その数
    valid = ~np.isnan(line)
    n_valid = int(valid.sum())
    # 有効サンプルが少なすぎる行（列）は埋めずに残す
    if n_valid < 2:
        continue
    s = pd.Series(line)
    # 値なしの画素だけを、平滑化スプライン（有効サンプルが足りて次数も十分なとき）か直線で埋める。値のある画素（背景）はそのまま。両端の外側に pandas が入れた値は、下で置き換える
    if n_valid >= order + 1 and order >= 2:
        filled = s.interpolate(method='spline', order=order,
                               limit_direction='both')
    else:
        filled = s.interpolate(method='linear', limit_direction='both')
    filled = filled.to_numpy(copy=True)
    # 最初と最後の有効サンプルの位置。np.flatnonzero は、valid が真の位置の番号を小さい順に並べる
    valid_pos = np.flatnonzero(valid)
    first, last = valid_pos[0], valid_pos[-1]
    # 両端の外側を、端にいちばん近い背景の値を平均した一定の高さで置き換える（外挿しない）
    k = max(1, min(end_window, n_valid))
    filled[:first] = np.mean(line[valid_pos[:k]])
    filled[last + 1:] = np.mean(line[valid_pos[-k:]])
```

### 1.7 方式の選び方

| `bg_method` | 使う場面 | 行う処理 |
|---|---|---|
| `trendfill`（既定） | ふつうはこれを使う。繊維を背景の候補から外すので、繊維そのものを削ってしまわない。 | 高さの差の分布への当てはめ（`lmfit`）で背景補正マスクを作り、トレンドの当てはめ、穴埋め、平滑化を行う。 |
| `tophat` | `trendfill` の背景補正マスク作りがうまく働かないとき。たとえば補正後の画像で、繊維の両脇に暗い縁取りができる（マスクが繊維の肩を拾いきれていない。§1.3 手順 2<!--n:label-->）、ノイズの誤検出がマスクに残り、補正後の高さが行の方向に延びた四角い形で変わる（§1.3 手順 2<!--n:label-->）とき。走査ラインどうしの高さの段差は `trendfill` ほど取り除かないので、生の走査の横縞が残る（[個別データでの評価](validation.ja.md) §1.11）。背景がオープニングなので、周りの行より高く円盤より細い走査ラインの帯は、繊維と同じく背景に入らず、背景を引いた後に残る（§1.5）。 | 背景補正マスクは作らず、トレンドの当てはめとオープニングだけを行う。 |
| `spline1d` | ラインノイズ（走査中のドリフトやフィードバックの不調で生じる、走査ラインごとの高さのずれ）が目立つスキャン。 | `trendfill` のマスク作りと `_bg_generate` をすべて実行したうえで、行（または列）ごとの 1<!--n:definition--> 次元スプラインによる穴埋めを加える。 |

もう使えない方式（`spline2d`）を選んだパラメータファイルを読み込むと、
`bg_calibrator.BG_METHOD_REMOVED` がその方式の名前を挙げて知らせ、実行を止める。
残っている別の方式に勝手に読み替えることはしない。別の方式に置き換えると、
保存してある `_param.json` で再現できるはずの数値が変わってしまうからである。

---

## 2. 二値化

**コード:** `afm_nanofiber_analyzer/segmenter.py` — `Segmenter.__call__`。
**入力:** `detection_image`（無ければ `calibrated_image`。§1.4 の「結果の保存」）。**出力:** `binarized_image`。

この段階は、背景補正後の高さ画像の各画素を、繊維かそれ以外かに分ける。結果は、
繊維の画素に印を付けた白黒の画像（マスク）である。まず高さのしきい値で印を付け
（§2.1）、そこから繊維でないものを順に取り除いていく（§2.2〜§2.5）。必要なら
見落とした繊維を拾い直し（§2.6）、最後に小さな隙間を埋める（§2.7）。

この段階は、フィルタを順につないだものである。パラメータを調整するときに途中の
結果をそれぞれ確かめられるよう、フィルタごとに別の関数になっていて、各フィルタの
結果は `Segmenter` の属性に残る（下のコード片で `self.` に続く名前）。ただし最後の結果は、
次の段階に渡す `ProcessedImage` の属性に入る。

`Segmenter.__call__` は、これらを次の順につないでいる。読む高さはすべて
`detection_image`（任意の中央値フィルタをかけた後の補正済み高さ、§1.4 の「結果の保存」）から取る。
これが無いときは `calibrated_image` を使う。コードでは、この高さを `heights` と呼ぶ。

コード片の中のコメントは、各行がどの手順にあたり、どの節で説明しているかを示す。

```python
# source: afm_nanofiber_analyzer/segmenter.py::Segmenter.__call__
# 読む高さ（heights）：中央値フィルタ後の高さ。無ければ補正済みの高さ
heights = getattr(image, "detection_image", None)
if heights is None:
    heights = image.calibrated_image
# 手順 1：高さのしきい値で印を付ける（§2.1）。高さを読む
self.binary_image = self._binaryzation(
    heights, self.global_threshold, self.wsize_localbin
)
# 手順 2：小さすぎるかたまりを消す（§2.2）
self.no_small_binary_image = self._remove_small_fragments(self.binary_image, self.area_min)
# 手順 3：線のような形でないかたまりを消す（§2.3）
self.no_linear_binary_image = self._remove_nonlinear_objects(
    self.no_small_binary_image, self.h_length, self.h_sratio
)
# 手順 4（任意）：細い橋でつながった破片を切り離す（§2.4）
if self.apply_no_connecting:
    self.no_connecting_binary_image = self._remove_connecting_fragments(
        self.no_linear_binary_image
    )
else:
    # 行わないときは、手順 3 の結果をそのまま次へ渡す
    self.no_connecting_binary_image = self.no_linear_binary_image
# 手順 5：低すぎるかたまりを消す（§2.5）。高さを読む
self.no_low_binary_image = self.remove_low_component(
    heights, self.no_connecting_binary_image
)
# 手順 6（任意）：見落とした繊維を拾い直す（§2.6）。高さを読む
# 返すのは拾い直した画素だけで、行わないときはすべて偽
self.ridge_recovered_image = self._recover_missed_ridges(
    heights, self.no_low_binary_image, nm_per_px, pixel_aspect,
)
# 手順 6 の画素を手順 5 のマスクに足す（| は画素ごとの論理和）
recovered_union = self.no_low_binary_image | self.ridge_recovered_image
# 手順 7：クロージングで小さな隙間を埋める（§2.7）
# 変数名に反して、これがこの段階の最終結果で、次の段階に渡る
# closing はクロージング：膨張してから収縮する。窓を指定していないので、中心と上下左右の隣だけの十字形の窓を使う
no_small_binary_image4 = closing(recovered_union).astype(bool)
image.binarized_image = no_small_binary_image4
```

高さ（`heights`）を読むのは手順 1<!--n:label-->・5<!--n:label-->・6<!--n:label--> だけで、ほかの手順は前の手順のマスクだけを
受け取る。最後の**クロージング**は、マスクを太らせ（膨張）、その結果をすぐに同じだけ
細らせる（収縮）処理である。これで、繊維の中や繊維の間の細い隙間と小さな穴が埋まる
（仕組みは §2.7 の図 15<!--n:label-->）。

`nm_per_px`（X のサンプリング間隔）は、呼び出し側が走査範囲と補正済み画像の列数から
求めて渡す。呼び出し側は、`pipeline.process_file` と、GUI06 で二値化をやり直すときの
`BundleEditor.compute` である。`pixel_aspect`（画素の縦横比）も走査範囲から求める。
2<!--n:count--> つの値を読むのはリッジ回収（§2.6）だけである。走査範囲が分からなければ
`nm_per_px` は `None` になり、リッジ回収は行わない。

### 2.1 2 つのしきい値の両方を超える画素を残す

`_binaryzation` は、**2<!--n:count--> つのしきい値の両方**を超えた画素だけを繊維とする。

$$
\text{mask} = (h > t_{\text{global}}) \;\wedge\; (h > t_{\text{local}}(x,y))
$$

式の記号は、コードの次のものにあたる。

| 式 | コード | 意味 |
|---|---|---|
| $h$ | `image` | 画素の高さ（nm）。`Segmenter.__call__` が渡す `heights` |
| $t_{\text{global}}$ | `global_threshold` | 全体のしきい値（nm）。画像全体で 1<!--n:count--> つの値 |
| $t_{\text{local}}(x,y)$ | `threshold_local(image, wsize_localbin)` | 局所のしきい値（nm）。画素ごとに違う値 |
| $\wedge$ | `&` | 画素ごとの論理積。両方が真の画素だけが真になる |

コードは、この式を 3<!--n:count--> つに分けて計算する。

**全体のしきい値。** `global_threshold`（既定 0.3<!--c:afm_nanofiber_analyzer/pipeline.py::ProcParams.global_threshold--> nm）は、基板から測った高さそのもので
ある。背景補正が欠かせないのは、この値のためである。

```python
# source: afm_nanofiber_analyzer/segmenter.py::Segmenter._binaryzation
# 全体の判定：高さが全体のしきい値を超える画素が真
binary_global = image > global_threshold
```

**局所のしきい値。** `skimage.filters.threshold_local` は既定の引数のまま呼んでいるので、
局所のしきい値は、その画素のまわりの高さをガウス関数で重み付けした平均であり、
場所ごとに変わる。`wsize_localbin`（既定 17<!--c:afm_nanofiber_analyzer/pipeline.py::ProcParams.wsize_localbin--> px）は、このガウス関数の標準偏差 $\sigma$ を
決める値で、$w$ を `wsize_localbin` として $\sigma = (w - 1)/6$、既定では 2.67<!--x:(17 - 1) / 6--> px である。
重みは、scikit-image のガウスフィルタの既定に従って中心から $4\sigma$ のところで打ち切られ、
既定では中心から 11<!--x:floor(4 * (17 - 1) / 6 + 0.5)--> px まで、つまり 23<!--x:2 * floor(4 * (17 - 1) / 6 + 0.5) + 1--> px 四方に付く。重み付き平均をとる範囲は、
`wsize_localbin` の 17<!--c:afm_nanofiber_analyzer/pipeline.py::ProcParams.wsize_localbin--> px 四方ではない。画素の高さはこの平均とそのまま比べ、上乗せはしない
（オフセット 0<!--n:library default (skimage.filters.threshold_local offset)-->）。

```python
# source: afm_nanofiber_analyzer/segmenter.py::Segmenter._binaryzation
# 局所のしきい値：まわりの高さのガウス重み付き平均（画素ごとに違う値）
local_threshold = threshold_local(image, wsize_localbin)
# 局所の判定：高さがその平均を超える画素が真
binary_local = image > local_threshold
```

**両方。** 最後に 2<!--n:count--> つの判定の論理積をとり、両方を満たす画素だけを繊維とする。

```python
# source: afm_nanofiber_analyzer/segmenter.py::Segmenter._binaryzation
# 両方の判定が真の画素だけを繊維とする（& は画素ごとの論理積）
binary_final = binary_global & binary_local
return binary_final
```

局所のしきい値だけでは、何もない場所（周りにノイズしかない場所）でノイズを繊維として
拾ってしまう。また、全体のしきい値だけでは、近くを並んで走る 2<!--n:count--> 本の繊維がつながって
1<!--n:count--> つのかたまりになる。そこで、局所のしきい値と全体のしきい値の両方を満たす画素だけを
残すことで、ノイズを取り除き、近くを並んで走る繊維を分ける。残るのは、基板からの高さが
全体のしきい値を超え、しかも周りの重み付き平均より高い画素である。

全体のしきい値だけで近くの繊維がつながるのは、マスクが繊維の斜面の下まで広がるから
である。2<!--n:count--> 本の繊維は斜面どうしでつながり、スケルトンがその間を通ってしまう。また、
斜面に触れた背景の凹凸が繊維のマスクにつながり、スケルトンに横枝を残す。局所の
しきい値は、この斜面を削る。繊維の断面は山の形をしているので、斜面の下のほうの画素は、
てっぺんも含む窓の重み付き平均より低くなり、局所のしきい値で落とされる。こうして
マスクは各繊維の断面の上のほうに絞られ、近くの 2<!--n:count--> 本の繊維も、背景の凹凸も切り離される。
同梱のスキャンのマスクがこれでどれだけ変わるかは、[個別データでの評価](validation.ja.md) §2.4
にある。

![全体と局所の高さの判定と、その両方](images/binarize_thresholds.ja.png)

図 8<!--n:label-->: `_binaryzation` の 2<!--n:count--> つの判定を、背景補正後の合成の高さ画像に当てた
もの。画像には近くを並んで走る 2<!--n:count--> 本の繊維、1<!--n:count--> 本の繊維、ノイズのある何もない基板が
ある。各パネルの題の最後の行は、`Segmenter._binaryzation` の中でそのパネルを作るコード（呼ぶ関数と、
結果を入れる変数。a は入力の画像）である。a: 高さ。カラーバーの青い破線が全体のしきい値 `global_threshold` で、緑の破線は b で読む行。b: その
行に沿った高さ、全体のしきい値 `global_threshold`（既定 0.3<!--c:afm_nanofiber_analyzer/pipeline.py::ProcParams.global_threshold--> nm、青い破線）と局所のしきい値（紫）。下の帯は、
それぞれを超える画素と、両方を超える画素（水色）を示す。c〜e は、それぞれの判定を超える
画素を白い背景に塗ったもの。c: 全体の判定だけでは、近くの 2<!--n:count--> 本が斜面どうしでつながって
1<!--n:count--> つのかたまりになる。d: 局所の判定だけでは、何もない基板の一面にノイズの印が付く。
e: 両方の判定、つまりこの処理のマスク。近くの 2<!--n:count--> 本は分かれ、何もない基板は空のまま
で、1<!--n:count--> 本の繊維のマスクはどの行でも c より細い。（作図: `scripts/make_doc_figures.py`。
2<!--n:count--> つの判定の AND を `Segmenter._binaryzation` と比べ、これらの結果を確かめる。）

### 2.2 面積フィルタ

`_remove_small_fragments` は、斜め隣も含めてつながった（8<!--n:literal in the quoted code--> 連結の）かたまりの
うち、面積が `area_min`（既定 100<!--c:afm_nanofiber_analyzer/pipeline.py::ProcParams.area_min--> 画素）以下のものを消す。続けて 3<!--n:literal in the quoted code-->×3<!--n:literal in the quoted code--> の
中央値フィルタをかける。これで、ぽつんと孤立した画素が消え、かたまりの縁の
ギザギザがならされる。

まず、かたまりに分けて小さいものを消す。

```python
# source: afm_nanofiber_analyzer/segmenter.py::Segmenter._remove_small_fragments
out_binary_image = binary_image.copy()
# 印の付いた画素をかたまりに分け、かたまりごとに番号（ラベル）を付ける
# label_image は画素ごとのラベル、stats はラベルごとの表（囲む長方形の左端・上端・幅・高さと画素数）、n_labels はラベルの数（背景にもラベルが一つ付き、数に入る）
# 最後の引数 8 は、斜めの隣もつながりとみなす指定
n_labels, label_image, stats, centers = cv2.connectedComponentsWithStats(
    np.uint8(out_binary_image), 8
)
# 各ラベルの画素数（面積）
areas = stats[:, cv2.CC_STAT_AREA]
# 面積が area_min 以下のラベル
small_labels = np.where(areas <= area_min)[0]
# それらのラベルに属する画素を偽（繊維でない）にする。np.isin は、画素のラベルが small_labels のどれかなら真
mask_remove = np.isin(label_image, small_labels)
out_binary_image[mask_remove] = 0
```

かたまりは 8<!--n:literal in the quoted code--> 連結で分ける（`cv2.connectedComponentsWithStats` の最後の引数）。ラベル 0<!--n:library convention (cv2 background label)--> は、
印の無い画素全体（背景）を表す。このコードは背景のラベルも除いていないので、
背景の画素数が `area_min` 以下のとき（画像のほとんどに印が付いているとき）は、
背景も消す対象に入る。しかし背景の画素はもともと偽なので、結果は変わらない。

続けて中央値フィルタをかけ、真偽値に戻す。

```python
# source: afm_nanofiber_analyzer/segmenter.py::Segmenter._remove_small_fragments
# 中央値フィルタ（各画素を、その画素を中心とする 3×3 の窓の値の中央値に置き換える）。真偽値を数値にしてからかける
out_binary_image = cv2.medianBlur(out_binary_image.astype(np.float32), ksize=3)
# 真偽値に戻す
return out_binary_image.astype(bool)
```

`cv2.medianBlur(..., ksize=3)` は、3<!--n:literal in the quoted code-->×3<!--n:literal in the quoted code--> の窓の中央値を、窓の中心の画素の値にする。
マスクは真と偽の 2<!--n:count--> 値だけなので、画像の縁でない画素では、窓の 9<!--x:3 * 3--> 画素のうち 5<!--x:(3 * 3 + 1) / 2--> 画素
以上が繊維なら繊維、そうでなければ繊維でない、という多数決になる。

![面積フィルタがノイズの点を消し、マスクの縁をならす様子](images/binarize_area_filter.ja.png)

図 9<!--n:label-->: 合成の高さ画像（交差する繊維 2<!--n:count--> 本、標準偏差 0.12<!--n:example--> nm のノイズ、高さ
0.7<!--n:example--> nm の小さな粒）に、既定の設定の §2.1 の二値化と、既定の `area_min` =
100<!--c:afm_nanofiber_analyzer/pipeline.py::ProcParams.area_min--> 画素の `_remove_small_fragments` をかけたもの。各パネルの題の最後の行は、その処理をするコード（関数、その中で呼ぶ関数、結果を入れる変数）である。a: 高さ。b: §2.1 のマスク（灰色）。繊維の
ほかに、小さな点が多数のかたまりとして散らばり、繊維の縁はギザギザである。c: 面積が
`area_min` 以下のかたまりが消える（マゼンタ）。交差する繊維は 1<!--n:count--> つの大きなかたまり
なので残る。d: 続く 3<!--n:literal in the quoted code-->×3<!--n:literal in the quoted code--> の中央値フィルタで、縁の出っ張りが消え（マゼンタ）、
へこみが埋まる（青）。e: d の四角の部分の、中央値をかける前のマスク。画素は、その画素を
中心とする窓の 9<!--n:example--> 画素のうち 5<!--n:example--> 画素以上が繊維なら繊維に、4<!--n:example--> 画素以下なら背景になる。
図には、埋まる画素と消える画素の窓を 1<!--n:count--> つずつ示した。結果は枠で描いたので、窓の中の
繊維の画素を数えられる。（作図: `scripts/make_doc_figures.py`。実際の
`Segmenter._binaryzation` と `Segmenter._remove_small_fragments` で描き、出力が
3<!--n:literal in the quoted code-->×3<!--n:literal in the quoted code--> の中央値と一致することと、図に書いた数と結果を確かめる。）

### 2.3 直線性フィルタ

`_remove_nonlinear_objects` は、かたまりが「線」のような形かどうかを調べる。
繊維は線のような形をしているが、汚れの粒や、探針のせいで画像に現れる実在しない
形（アーティファクト）はそうではない。

- 面積が 1000<!--n:literal in the quoted code--> 画素以上のかたまりは、この検査をせずに残す。役割は処理時間を省く
  ことである。大きなかたまりを切り出して Hough 変換にかけると時間がかかる。テスト
  入力では、大きなかたまりを検査しても消えるものは無く、検査を省いても結果は
  変わらなかった（[個別データでの評価](validation.ja.md) §2.6）。ただし、大きな汚れの
  かたまりのような、線の形をしていない大きなものも、検査されずに残る。
- 最大フェレ径が `h_length`（既定 20<!--c:afm_nanofiber_analyzer/pipeline.py::ProcParams.h_length--> px）より短いかたまりは消す。必要な長さの
  線が入りようがないからである。最大フェレ径（`_max_extent_px`）は、かたまりの中で
  最も離れた 2<!--n:count--> 点を結ぶ線分の長さで、ここではかたまりの画素の角どうしの最長の距離として
  測る。名前に「径」が付くが、繊維の太さではない。かたまりを囲む長方形（バウンディング
  ボックス）の辺を使わないのは、長方形が縦横の向きにそろっているためである。斜めに
  置かれたかたまりでは、長方形の辺はかたまりより最大 $\sqrt{2}$ 倍短くなり、同じ形でも
  角度によって通ったり落ちたりする。
- それ以外のかたまりは、次のように調べる。
  - **輪郭**：囲む長方形の周りに 1<!--n:literal in the quoted code--> 画素の余白を付けて Canny 法（画像の縁を
    取り出す方法。Canny、1986<!--n:citation-->、*IEEE Trans. Pattern Anal. Mach. Intell.* 8<!--n:citation-->(6<!--n:citation-->), 679–698<!--n:citation-->）で
    輪郭を取り出す。
  - **直線を探す**：Hough 変換で直線を探す。Hough 変換は、直線を
    「原点から直線までの距離」と「直線の法線（原点から直線へ下ろした垂線）の角度」の 2<!--n:count--> つの値で表し（Duda と Hart の
    表し方。1972<!--n:citation-->、*Comm. ACM* 15<!--n:citation-->, 11–15<!--n:citation-->）、考えられる
    直線ごとに、その上に乗る輪郭の点の数を数える方法である。以下、この数を「乗る画素数」と
    呼ぶ（Hough 変換の文献では「投票数」と呼ぶ）。乗る画素数が多い直線（Hough ピーク）ほど、
    輪郭のうち多くの点がその直線に乗っている。`h_length` より長い直線を拾い（乗る画素数を
    長さとして読む方法は下で説明し、互いに近すぎる直線の扱いは、下の min_distance と
    min_angle の説明で述べる）、その乗る画素数を合計する。
  - **点数と判定**：直線らしさの点数は

    $$
    s_{\text{ratio}} = \frac{\sum \text{Hough ピークに乗る画素数}}{\sum \text{輪郭の画素数}}
    $$

    である。輪郭が長い直線に沿うほど大きくなる。ただし割合ではない。輪郭の点
    1<!--n:count--> つは、傾きや位置が少しずつ違う何本もの直線に乗るので、乗る画素数の合計は
    輪郭の画素数を超えることがあり、$s_{\text{ratio}} > 1$ にもなりうる。
    $s_{\text{ratio}}$ が `h_sratio`（既定 0.5<!--c:afm_nanofiber_analyzer/pipeline.py::ProcParams.h_sratio-->）より小さいかたまりを消す（コードには
    「画素数が 1000<!--n:literal in the quoted code--> より少ない」という条件も書いてあるが、1<!--n:label--> つ目の項目で 1000<!--n:literal in the quoted code--> 画素以上は
    すでに除いてあるので、結果は変わらない）。

![直線らしさのフィルタが使う量](images/binarize_linearity_terms.ja.png)

図 10<!--n:label-->: 直線らしさのフィルタが使う量を、合成の緩やかに曲がった断片で示したもの。
各パネルの題の最後の行は、`Segmenter._remove_nonlinear_objects` の中でその量を求めるコード
（呼ぶ関数と、結果を入れる変数）である。a: 最大フェレ径。b: 輪郭。c: Hough 変換が試す直線の例と、それぞれに乗る輪郭の
画素の数。d: 採用した直線のうち乗る画素数が最も多い 1<!--n:count--> 本と、それに乗る輪郭の画素（橙）。e: 採用した直線すべてと s_ratio。s_ratio の分母に足す `_DENOM_EPS` は、輪郭が無いときに 0<!--n:example--> で割らないための小さな数である。h_length と h_sratio は
設定値で、既定はそれぞれ 20<!--c:afm_nanofiber_analyzer/pipeline.py::ProcParams.h_length--> px と 0.5<!--c:afm_nanofiber_analyzer/pipeline.py::ProcParams.h_sratio--> である。（作図:
`scripts/make_doc_figures.py`。c の乗る画素数は `skimage.transform.hough_line` の集計から読み、d の橙の
画素の数が集計の値と一致することと、s_ratio が
`Segmenter._remove_nonlinear_objects` がこの断片に記録する点数と一致することを確かめる。）

![六つのかたまりの最大フェレ径と Hough の点数](images/binarize_linearity.ja.png)

図 11<!--n:label-->: 直線らしさのフィルタを、6<!--n:count--> つの合成のかたまりに既定の `h_length` = 20<!--c:afm_nanofiber_analyzer/pipeline.py::ProcParams.h_length--> px、
`h_sratio` = 0.5<!--c:afm_nanofiber_analyzer/pipeline.py::ProcParams.h_sratio--> で当てたもの。上段は最大フェレ径の検査、中段と下段は点数の検査の例である。d は図 10<!--n:label--> の断片である。
色の意味は図の下に、判定は各パネルの左上に、判定のもとになった値はパネルの下に示した。
各段の見出しの最後の行は、`Segmenter._remove_nonlinear_objects` の中でその検査をするコード
（呼ぶ関数と、結果を入れる変数）である。凡例の「：」の後は、その要素を求めるコード、値の
括弧の中は、その値を入れる変数である。囲む長方形は、かたまりを切り出すのに使い、長さの
検査には使わない。輪郭（青）は、1<!--n:count--> 画素の余白を付けた切り出しに `skimage.feature.canny` を当てたもの。
（作図: `scripts/make_doc_figures.py`。6<!--n:count--> つのかたまりを `Segmenter._remove_nonlinear_objects`
に通し、各判定と各点数と、下段が点数の高い順に並ぶことを確かめる。）

以下、`_remove_nonlinear_objects` のコードを処理の順に示す。ラベル 0<!--n:library convention (cv2 background label)--> は背景なので、
ラベル 1<!--n:library convention (cv2 labels after the background)--> から調べる。画素数が 1000<!--n:literal in the quoted code--> 以上のかたまりは、検査せずに残す
（上の 1<!--n:label--> つ目の項目）。

```python
# source: afm_nanofiber_analyzer/segmenter.py::Segmenter._remove_nonlinear_objects
out_binary_image = binary_image.copy()
# かたまりに分ける（§2.2 と同じ）
n_labels, label_image, stats, centers = cv2.connectedComponentsWithStats(
    np.uint8(out_binary_image), 8
)
# 背景を除き、かたまりを一つずつ調べる
for i in range(1, n_labels):
    # 囲む長方形の左端の列・上端の行・幅・高さと、かたまりの画素数
    left, top, width, height, area = stats[i]
    # 大きいかたまりは検査せずに残す（上の最初の項目）
    if area >= 1000:
        continue
```

輪郭は、囲む長方形の中のマスク全体からではなく、調べているかたまり自身の画素
だけから取り出す。囲む長方形は縦横の向きにそろって
いるので、斜めに走る繊維だと長方形は大きくすかすかになり、近くの別のものが
入り込みやすい。マスク全体を切り出すと、それらの輪郭まで $s_{\text{ratio}}$ の
分子と分母の両方に入り、そのかたまりが残るかどうかが「たまたま近くに何が
あったか」で決まってしまう。

```python
# source: afm_nanofiber_analyzer/segmenter.py::Segmenter._remove_nonlinear_objects
    # 囲む長方形を切り出し、そのうちこのかたまりの画素だけを真にする
    target = label_image[
        top : top + height, left : left + width
    ] == i
```

最大フェレ径は、かたまりの画素の角を囲む凸包（すべての点を囲む、いちばん小さい凸多角形）の
頂点どうしの最長の距離である。
列 $x$・行 $y$ の画素は、$x$ から $x+1$、$y$ から $y+1$ までの正方形を占めるので、
`dx` と `dy` をそれぞれ 0<!--n:literal in the quoted code--> と 1<!--n:literal in the quoted code--> にすると、各画素の 4<!--n:count--> つの角になる。最も離れた
2<!--n:count--> 点は必ず凸包の頂点にあるので、頂点どうしだけを比べればよい。

```python
# source: afm_nanofiber_analyzer/segmenter.py::_max_extent_px
# かたまりの画素の行と列
ys, xs = np.nonzero(mask)
# 各画素の四隅の座標（列、行）
corners = np.concatenate(
    [np.column_stack((xs + dx, ys + dy)) for dx in (0, 1) for dy in (0, 1)]
).astype(np.float32)
# すべての角を囲む凸包（すべての点を内側に含む最小の凸多角形）の頂点
hull = cv2.convexHull(corners).reshape(-1, 2).astype(float)
# 頂点のすべての組の、座標の差
gaps = hull[:, None, :] - hull[None, :, :]
# その距離の最大値が、最大フェレ径
return float(np.sqrt((gaps ** 2).sum(axis=-1)).max())
```

`_remove_nonlinear_objects` に戻り、この値で最初の判定をする。

```python
# source: afm_nanofiber_analyzer/segmenter.py::Segmenter._remove_nonlinear_objects
    # 最大フェレ径が h_length より短ければ、Hough の判定をせずに消す（上の二つ目の項目）
    if _max_extent_px(target) < h_length:
        out_binary_image[label_image == i] = 0
        continue
```

切り出しの周りには、空の画素 1<!--n:literal in the quoted code--> 画素分の余白を付ける。
`skimage.feature.canny` は画像のいちばん外側の画素を輪郭にしないので、余白が無いと、
かたまりの縁のうち長方形の辺に重なる部分が輪郭として数えられない。縦か横にまっすぐ
走る帯では、両側の長い縁がどちらもそこに重なる。余白が無ければ長い直線が 1<!--n:count--> 本も
見つからず、まっすぐなのに消されてしまう。

```python
# source: afm_nanofiber_analyzer/segmenter.py::Segmenter._remove_nonlinear_objects
    # 空の余白を付けてから輪郭を取り出す。sigma の指定は、取り出す前にガウス関数でぼかさないため
    # canny（Canny 法）は、勾配の大きさが勾配の向きで極大になる画素を輪郭の候補とし、low_threshold で候補をつながりに分けて、勾配の大きさが high_threshold 以上の画素を含むつながりだけを真にする
    target_edge = canny(
        np.pad(target, 1), sigma=0, low_threshold=0, high_threshold=1
    )
```

`skimage.feature.canny` の引数 low_threshold と high_threshold は、勾配の大きさに当てる
2<!--n:count--> つのしきい値（縁をつなぐヒステリシスのしきい値）である。

決まった長さの直線が何画素に乗るかは、角度で変わる。行や列に沿うデジタル直線は、長さ 1<!--n:definition--> 画素ごとに 1<!--n:definition--> 画素を持つ。
45<!--n:definition--> 度の直線は、長さ $\sqrt{2}$ の斜めの 1<!--n:definition--> 歩ごとに 1<!--n:definition--> 画素を持つ。一般に、角度 $\theta$、
長さ $L$ の直線は $L \max(|\cos\theta|, |\sin\theta|)$ 画素を持つ
（`skimage.transform.hough_line` が返す角度は直線の法線の角度だが、この係数は同じ
になる）。そこで、

$$
\text{乗る画素数} > h_{\text{length}} \max(|\cos\theta|, |\sin\theta|)
$$

を満たす直線を拾う。乗る画素数を長さに直した値が、角度によらず `h_length` を超える直線
である。`skimage.transform.hough_line_peaks` には、このしきい値のうち最も小さい
$h_{\text{length}} / \sqrt{2}$（45<!--n:definition--> 度の直線）を渡し、返ってきたピークを 1<!--n:count--> 本ずつ、
その角度で判定する。乗る画素数を `h_length` そのものと比べると、斜めの直線には、軸に
沿う直線より最大 $\sqrt{2}$ 倍の長さを求めることになる。まっすぐな棒の判定が、それでも
角度にどれだけ左右されるかは、[個別データでの評価](validation.ja.md) §2.5 で測っている。

```python
# source: afm_nanofiber_analyzer/segmenter.py::Segmenter._remove_nonlinear_objects
    # hough_line（Hough 変換）は、輪郭の各画素を、その画素を通るすべての直線について 1 つずつ数える。直線は、法線の角度と原点からの距離で表す
    # 各直線に乗る画素数の表 h と、その目盛り（法線の角度 theta、原点からの距離 d）
    h, theta, d = hough_line(target_edge)
    # 表からピークを選び、乗る画素数と角度を受け取る。threshold は、角度ごとのしきい値のうち最も小さいもの
    # min_distance と min_angle は、選ぶピークどうしが、距離と角度の目盛りでそれぞれ少なくともいくつ離れているか
    accums, angles, _ = hough_line_peaks(
        h, theta, d,
        min_distance=max(1, linegap),
        min_angle=1,
        threshold=h_length / np.sqrt(2),
    )
    # 式の max(|cos θ|, |sin θ|)
    pixels_per_length = np.maximum(np.abs(np.cos(angles)), np.abs(np.sin(angles)))
    # 上の不等式を満たすピークだけが真
    long_enough = accums > h_length * pixels_per_length
```

なお、`h_length` はこの関数の中で 2<!--n:count--> 回、どちらも画素で測った長さとして使われる。
かたまりの最大フェレ径の下限と、Hough の直線が超えなければならない長さである。後者の
比較は厳密で、乗る画素数がその角度でのしきい値と等しい直線は拾わない。
`skimage.transform.hough_line_peaks` も、自分の `threshold` 引数を同じように扱う。

コードの `linegap` は、この関数の引数で、既定は 1<!--c:afm_nanofiber_analyzer/segmenter.py::Segmenter._remove_nonlinear_objects(linegap)--> である（`Segmenter.__call__` はこの引数を
渡さないので、いつも既定値が使われる）。`skimage.transform.hough_line_peaks` の引数
min_distance と min_angle は、直線どうしを別のピークとして区別する近さを、原点からの
距離の目盛りと角度の目盛りで表したものである。まず、距離で ±min_distance 目盛り、
かつ角度で ±min_angle 目盛りの範囲の中で乗る画素数がいちばん多い直線だけが候補になる。
候補は乗る画素数の多い順に拾われ、1<!--n:count--> つ拾うたびに、そのまわりの同じ範囲にある候補は、
もう拾われなくなる。ここではどちらも 1<!--n:literal in the quoted code--> 目盛りで、目盛りは距離が 1<!--n:library default (skimage.transform.hough_line grid)--> px、角度が
1<!--n:library default (skimage.transform.hough_line grid)-->° である（`skimage.transform.hough_line` の既定）。つまり、位置が 1<!--n:library default (skimage.transform.hough_line grid)--> px 以内、かつ傾きが
1<!--n:library default (skimage.transform.hough_line grid)-->° 以内しか違わない直線どうしからは、多くとも 1<!--n:count--> 本しか拾われない。
どちらか一方が 2<!--x:1 + 1--> 目盛り以上違えば、位置や傾きがわずかに違うだけの直線も
別々のピークとして拾われうる。$s_{\text{ratio}} > 1$ になりうるのは、このためでもある。

最後に点数 $s_{\text{ratio}}$ を計算し、`h_sratio` より小さければかたまりを消す。

```python
# source: afm_nanofiber_analyzer/segmenter.py::Segmenter._remove_nonlinear_objects
    # 式の分子：不等式を満たしたピークに乗る画素数の合計
    total_length = float(np.sum(accums[long_enough]))
    # 式の分母は輪郭の画素数。足す定数は、輪郭が無いときに割り算が失敗しないためのごく小さな値
    s_ratio = total_length / (np.sum(target_edge) + _DENOM_EPS)
    # 各かたまりの点数を順に記録する
    self.h_sratio_list.append(s_ratio)
    # 点数が h_sratio に届かなければ消す（上の三つ目の項目）
    if s_ratio < h_sratio and np.sum(target) < 1000:
        out_binary_image[label_image == i] = 0
```

条件の `np.sum(target)` はかたまりの画素数で、この条件が結果を変えないことは、上の
3<!--n:label--> つ目の項目に書いた。

曲がった繊維片や折れた繊維片は、輪郭が長い直線に乗らないので点数が下がり、面積が
1000<!--n:literal in the quoted code--> 画素より小さければ消されうる。テスト入力でこのフィルタが実際に消したもの
（本物の繊維片を含む）は、[個別データでの評価](validation.ja.md) §2.5 にある。短い繊維片を
数える解析では、この性質に注意してほしい。

### 2.4 細い橋でつながった破片を切り離す（既定では無効）

`_remove_connecting_fragments` は、マスクを一回り縮め（収縮。上下左右に 1<!--n:definition--> 画素ずつ
削る）、面積が
`area_min_connecting`（既定 3<!--c:afm_nanofiber_analyzer/pipeline.py::ProcParams.area_min_connecting--> 画素）以下のかたまりを消し、膨張で元の太さに
戻してからクロージング（§2.7）をかける。ねらいは、幅 1<!--n:intent--> 画素の細い橋でつながった破片を
切り離すことである。これが実行されるのは `apply_no_connecting` が有効なときだけで、
既定では**無効**である。最後のクロージングが破片をふたたびつなぐのは、橋を消した後の
破片の間が、十字形の窓の入らないほど狭い（§2.7）ときだけである。

![細い橋でつながったかたまりが分かれる様子](images/binarize_connecting.ja.png)

図 12<!--n:label-->: 合成のマスクに、`apply_no_connecting` を有効にした
`_remove_connecting_fragments` をかけたもの。上（a・b）が結果、下（c〜e）がその手順である。各パネルの題の最後の行は、その処理をするコード（関数、その中で呼ぶ関数、結果を入れる変数）である。
a: 幅 1<!--n:example--> 画素の橋でつながった 2<!--n:count--> つの破片。橋の途中に小さなかたまりがあり、全体で
1<!--n:count--> つのかたまりである。b: 処理の後、マスクは 2<!--n:count--> つのかたまりに分かれる。c〜e では、灰色が
その手順に入るマスク、マゼンタの枠がその手順で消えた画素、青が増えた画素である。c: 収縮は、
背景に接する画素を 1<!--n:count--> 枚削る。幅 1<!--n:example--> 画素の橋はここで消える。d: 収縮の後に残った、
面積が `area_min_connecting` = 3<!--c:afm_nanofiber_analyzer/pipeline.py::ProcParams.area_min_connecting--> 画素以下のかたまり（橋の途中のかたまりの残り）を
消す。e: 膨張で、残ったかたまりを同じ窓で太らせる。橋は破片に接する 1<!--n:count--> 画素ずつしか
戻らず、破片の角の画素も戻らない。続くクロージング（§2.7）は、ここでは何も変えない。
（作図: `scripts/make_doc_figures.py`。手順の間のマスクを描くため同じ呼び出しを
くり返し、その結果が実際の `Segmenter._remove_connecting_fragments` の出力と一致する
ことを確かめる。）

収縮と膨張の窓は、画素とその上下左右の 4<!--n:count--> 画素からなる十字形である
（`scipy.ndimage.generate_binary_structure` の 2<!--n:literal in the quoted code--> 次元・1<!--n:literal in the quoted code--> 連結）。

```python
# source: afm_nanofiber_analyzer/segmenter.py::_CROSS_FOOTPRINT
# generate_binary_structure は、つながりを表す窓を作る。第一引数が次元の数で、第二引数の値で、中心と上下左右の隣だけの三×三の十字形になる
_CROSS_FOOTPRINT = generate_binary_structure(2, 1)
```

収縮（`scipy.ndimage.binary_erosion`）では画像の外の画素を繊維とみなす（`border_value=1`
の指定）。そのため、画像の縁に触れたかたまりは、縁の側からは削られず、実際に背景と
接する側だけが削られる。膨張（`scipy.ndimage.binary_dilation`）では、画像の外の画素を
繊維でないとみなす（この関数の既定）。

```python
# source: afm_nanofiber_analyzer/segmenter.py::Segmenter._remove_connecting_fragments
out_binary_image = binary_image.copy()
# 収縮：十字形の窓で一回り削る（窓の中がすべて繊維である画素だけを残す）。画像の外は繊維とみなす
out_binary_image = binary_erosion(
    out_binary_image, structure=_CROSS_FOOTPRINT, border_value=1
)
# かたまりに分ける（§2.2 と同じ）
n_labels, label_image, stats, centers = cv2.connectedComponentsWithStats(
    np.uint8(out_binary_image), 8
)
for i in range(1, n_labels):
    # 最後の値が、かたまりの画素数
    *_, area = stats[i]
    # 画素数が area_min_connecting 以下のかたまりを消す
    if area <= self.area_min_connecting:
        out_binary_image[label_image == i] = 0
# 膨張：同じ窓で元の太さに戻す（窓の中に一つでも繊維の画素があれば繊維にする）。画像の外は繊維でないとみなす
out_binary_image = binary_dilation(out_binary_image, structure=_CROSS_FOOTPRINT)
# クロージング（§2.7 と同じ）
out_binary_image = closing(out_binary_image).astype(bool)
return out_binary_image
```

### 2.5 高さフィルタ

`remove_low_component` は、背景補正後の画像で見たときに、**いちばん高い点**の
高さが `low_threshold`（既定 1.8<!--c:afm_nanofiber_analyzer/pipeline.py::ProcParams.low_threshold--> nm）に届かないかたまりを消す。かたまりは、
どれか一つの画素でも `low_threshold` に届けば残る。つまりこの判定が見るのは、
かたまりの最も高い点がどれだけ高いかであり、かたまりに沿った高さではない。
そのため、しきい値に届く繊維や粒子と同じかたまりに含まれる低い筋は、その繊維や
粒子と一緒に残る。一方、どこでも `low_threshold` に
届かないかたまりは、形によらず消える。同梱スキャンでこのフィルタが何を消すかは
[個別データでの評価](validation.ja.md) §2.7 に記した。

![高さフィルタが残すかたまりと消すかたまり](images/binarize_height_filter.ja.png)

図 13<!--n:label-->: 合成の高さ画像に、既定の `low_threshold` = 1.8<!--c:afm_nanofiber_analyzer/pipeline.py::ProcParams.low_threshold--> nm の
`remove_low_component` をかけたもの。画像には、繊維に沿って頂上の高さが上下する繊維
2<!--n:count--> 本と、低く広いかたまりがある。この図のマスクは、低い繊維やかたまりも入るよう、高さが
0.5<!--n:example--> nm を超える画素として作った（実際の二値化は §2.1 のしきい値で行う）。各パネルの題の最後の行は、その処理をするコード（関数、その中で呼ぶ関数、結果を入れる変数）である。
a: 背景補正後の高さ。カラーバーの黒い破線が `low_threshold` である。b: 結果。フィルタ後の
マスクを、GUI01 がマスクを表示するのと同じ白黒（白が繊維）で示す。灰色の破線は消えた
かたまりの輪郭である。残るのは繊維 1<!--n:label--> だけで、繊維 2<!--n:label--> と低いかたまりは消える。c: マスクの
かたまり（かたまりごとに 1<!--n:count--> 色）と、各かたまりのいちばん高い画素（黒の丸）。d: 2<!--n:count--> 本の
繊維の、繊維に沿った頂上の高さ（各列で、かたまりのいちばん高い画素の高さ）と
`low_threshold`（破線）。繊維 1<!--n:label--> の頂上はところどころ `low_threshold` を下回るが、
いちばん高い画素が届くので、下回る所も含めて丸ごと残る。繊維 2<!--n:label--> はどこも届かず、
消える。（作図: `scripts/make_doc_figures.py`。実際の
`Segmenter.remove_low_component` で描き、いちばん高い画素がしきい値に届くかたまりだけが
残ること、繊維 1<!--n:label--> の頂上がしきい値を下回る画素も残ることを確かめる。）

式で書くと、かたまり $C$ を残す条件は

$$
\max_{p \in C} h(p) \ge t_{\text{low}}
$$

である。$h$ は高さ（コードの `height_image`。`Segmenter.__call__` が渡す `heights`）、
$t_{\text{low}}$ は `low_threshold` である。

```python
# source: afm_nanofiber_analyzer/segmenter.py::Segmenter.remove_low_component
out_binary_image = binary_image.copy()
# かたまりに分ける（§2.2 と同じ）
n_labels, label_image, data, centers = cv2.connectedComponentsWithStats(
    np.uint8(out_binary_image), 8
)
# ラベルが背景しかなければ、かたまりが無いので、そのまま返す
if n_labels <= 1:
    return out_binary_image
# 背景を除いたすべてのラベル
labels = np.arange(1, n_labels)
# ラベルごとの高さの最大値（式の左辺）
max_heights = ndi_maximum(height_image, labels=label_image, index=labels)
# 最大値が low_threshold に届かないラベル
low_labels = labels[np.asarray(max_heights) < self.low_threshold]
# そのラベルの画素を偽にする。np.isin は、画素のラベルが low_labels のどれかなら真
if low_labels.size > 0:
    out_binary_image[np.isin(label_image, low_labels)] = 0
return out_binary_image
```

`ndi_maximum(...)` は `scipy.ndimage.maximum` である。比較は `<` なので、最大値がちょうど
`low_threshold` のかたまりは残る。

### 2.6 見落とした繊維を拾い直す（リッジ回収。既定では無効）

`_recover_missed_ridges` は、ここまでのしきい値処理が丸ごと見落とした繊維を
拾うための、2<!--n:count--> 回目の探索である。リッジとは、尾根のように細長く盛り上がった
構造のことで、ここでは繊維を指す。`ridge_recovery` が有効（既定では無効）で、しかも
サンプリング間隔（nm/px）が分かっているときだけ実行する。設定値が実際の
長さ（nm）で書かれているからである。サンプリング間隔（nm/px）は、スキャンの大きさが入力
ファイルなどに記録されているときに分かる。

1. **Frangi** フィルタ（血管のような細長い構造を強調するフィルタ。Frangi ら、1998<!--n:citation-->、
   MICCAI, *Lect. Notes Comput. Sci.* 1496<!--n:citation-->, 130–137<!--n:citation-->）を、複数の
   スケール（見る構造の太さの目安）でかける。スケールは、`ridge_min_width_nm` から
   `ridge_max_width_nm` までを画素に換算した範囲を、等比で 5<!--n:literal in the quoted code--> 通りに分けたもので
   ある。実際の長さで指定するので、1<!--n:count--> つの設定値が、どのサンプリング間隔（nm/px）のスキャンでも
   同じ大きさの構造を指す。
2. フィルタの出力を**ヒステリシス**（高いしきい値を超えた部分と、そこから
   低いしきい値の上でつながった部分を残す方法。Canny、1986<!--n:citation-->）で二値化する。高いしきい値は
   大津法（ヒストグラムを 2<!--n:count--> つのグループに分けたとき、2<!--n:count--> つが最もはっきり分かれる
   位置をしきい値にする方法。Otsu、1979<!--n:citation-->、*IEEE Trans. Syst. Man Cybern.* 9<!--n:citation-->(1<!--n:citation-->), 62–66<!--n:citation-->）、
   低いしきい値は三角法（ヒストグラムの山の頂上と
   分布の端を直線で結び、その直線からヒストグラムがいちばん離れる位置をしきい値に
   する方法。Zack ら、1977<!--n:citation-->、*J. Histochem. Cytochem.* 25<!--n:citation-->(7<!--n:citation-->), 741–753<!--n:citation-->）で決める。コードでは `skimage.filters.threshold_otsu` と
   `skimage.filters.threshold_triangle` を使う。
3. すでに繊維とされた画素を**先に**除いてから、残りをつながったかたまりに分ける。
   こうすれば、すでに見つかった繊維に一点だけ触れている長い繊維も拾える。逆に、
   すでにある繊維にまったく触れていないかたまりだけを拾うやり方では、そうした
   繊維は丸ごと捨てられてしまう。しかも長い繊維ほど触れやすい。
4. 残ったかたまりのうち、スケルトンの長さにサンプリング間隔（nm/px）を掛けた値が
   `ridge_min_length_nm`（既定 100<!--c:afm_nanofiber_analyzer/pipeline.py::ProcParams.ridge_min_length_nm--> nm）以上のものだけを採る。この既定値は経験的に
   選んだもので、それを裏付ける評価はない。長さは次のように測る。
   - **スケルトン**: 各かたまりは、二値マスクと同じく `skimage.morphology.thin` で細線化する
     （§3.1）。その範囲は、囲む長方形に 1<!--n:definition--> 画素の空の余白を付けたものである。
   - **測る経路**: 長さ（`_skeleton_path_length_px`）は、そのスケルトンを通る最も長い経路に
     沿って測る。経路は、8<!--n:definition--> 連結の画素上の 2<!--n:count--> 回の最短経路探索で求める（任意の画素から
     最も遠い画素へ、そこからさらに最も遠い画素へ）。そのため、幅のある領域を細線化すると
     端の近くに生え、本数がリッジの向きで変わる横枝は数えない。
   - **経路に沿った長さ**: Vossepoel と Smeulders（1982<!--n:citation-->、*Comput. Graph. Image Process.* 20<!--n:citation-->(4<!--n:citation-->),
     347–364<!--n:citation-->）の推定で求める。この推定は、一歩の数に加えて、向きの変わる所（角）の数も
     数える。縦横の一歩を 0.980<!--c:afm_nanofiber_analyzer/segmenter.py::_LENGTH_WEIGHT_ORTHOGONAL-->、斜めの一歩を 1.406<!--c:afm_nanofiber_analyzer/segmenter.py::_LENGTH_WEIGHT_DIAGONAL--> と数え、一つ前と向きの違う一歩
     ごとに 0.091<!--c:afm_nanofiber_analyzer/segmenter.py::_LENGTH_WEIGHT_CORNER|-v--> を引く。この引き算が、軸と対角の間の向きの直線が作る階段を補正する。
     画素の数で数えると、斜めの区間はおよそ $\sqrt{2}$ 分の 1<!--n:definition--> に短く読まれるが、この長さでは
     そうならない。ただし、画素から求めるどの推定も、全方向をまったく同じ長さには読めない。

Frangi フィルタは等方的で、1<!--n:count--> つのスケールはどの向きでも同じ画素数の幅である。その
ため X と Y のサンプリング間隔（nm/px）が違う走査では、X に沿う繊維と Y に沿う繊維とで探す実寸の幅が
変わり、スケルトンに沿った一歩の長さも X と Y とで変わる。そこで画素の縦横比（Y のサンプリング間隔（nm/px） ÷ X の
サンプリング間隔（nm/px）、`bundle_schema.pixel_aspect`）が 1<!--n:definition--> でないときは、まず高さと採用済みの
マスクを Y 方向に描き直して、X 画素と同じ大きさの正方画素に載せる
（`segmenter._to_square_pixels`。高さは線形補間、マスクは最も近い行）。上の 4<!--n:count--> つの
手順はすべてそこで行い、回収したマスクを走査の行へ戻してから
（`segmenter._from_square_pixels`）、採用済みの画素を除く。正方画素では何も描き直さない。

Frangi フィルタのスケールの範囲の既定は、`ridge_min_width_nm` = 3.0<!--c:afm_nanofiber_analyzer/pipeline.py::ProcParams.ridge_min_width_nm--> nm、
`ridge_max_width_nm` = 20.0<!--c:afm_nanofiber_analyzer/pipeline.py::ProcParams.ridge_max_width_nm--> nm である。

既定で無効にしているのは、古いパラメータファイルで解析し直したときに数値が
変わらないようにするためである。パラメータファイルに無い項目は、読み込むときに
`ProcParams` の既定値で補われる（`pipeline.merge_params_dict`）。この機能が加わる前に
書かれたファイルには `ridge_recovery` の項目が無いので、既定を有効にすると、
そのファイルを書いたときには無かった処理が加わってしまう。有効にすると、この
段階の処理時間の大半を Frangi フィルタが占める。

![しきい値で抜けた薄い繊維をリッジ回収が拾い直す様子](images/binarize_ridge_recovery.ja.png)

図 14<!--n:label-->: 合成の高さ画像（サンプリング間隔 2<!--n:example--> nm/px、標準偏差 0.08<!--n:example--> nm のノイズ）に、
`ridge_recovery` を有効にした実際の `Segmenter` をかけたもの。高さ 2.2<!--n:example--> nm の繊維の下に、
既定の `low_threshold` より低い高さ 1.5<!--n:example--> nm の繊維が 3<!--n:count--> 本ある。b と c の題の終わりの行は、その処理をするメソッドと、結果を入れる変数である。b の手順 1<!--n:label-->〜4<!--n:label--> それぞれの
コード（呼ぶ関数と、結果を入れる変数）は凡例の下に書いた。a: 高さ。
カラーバーの黒い破線が `low_threshold` で、薄い繊維はそれより低い。b: 手順 1<!--n:label-->〜4<!--n:label-->。
§2.5 までのマスク（水色。高い繊維しか入らない）の外に、手順 1<!--n:label-->〜3<!--n:label--> の候補が残る。
採用済みの画素を先に除くので、高い繊維に触れていた右の繊維の候補も、別のかたまりとして
残る。手順 4<!--n:label--> では、薄い繊維ごとのスケルトン（黒）の長さを `ridge_min_length_nm` =
100<!--c:afm_nanofiber_analyzer/pipeline.py::ProcParams.ridge_min_length_nm--> nm と比べ、長い 2<!--n:count--> 本を拾い（緑）、短い 1<!--n:count--> 本は拾わない（青）。高い繊維の縁に
残った小さなかけら（紫）も短く、拾わない。c: 結果。二値化の最後のマスク（§2.7 の
クロージング後の `binarized_image`）を、GUI01 がマスクを表示するのと同じ白黒（白が繊維）で
示す。高い繊維と、長い薄い繊維 2<!--n:count--> 本が入る。灰色の破線は、入らなかった短い候補の
輪郭である。（作図: `scripts/make_doc_figures.py`。各手順を同じ呼び出しでくり返し、
拾い直した画素が実際の `Segmenter` の結果と一致すること、その最後のマスクに §2.5 までの
マスクと拾い直した繊維が入り、短い候補がまったく入らないことを確かめる。）

以下、コードを上の手順の順に示す。

**準備。** `_to_square_pixels` の最後の引数は、1<!--n:literal in the quoted code--> なら行の間の線形補間（高さ用）、
0<!--n:literal in the quoted code--> なら最も近い行（マスク用）である。

```python
# source: afm_nanofiber_analyzer/segmenter.py::Segmenter._recover_missed_ridges
# すべて偽のマスク。何も回収しないときに返す
empty = np.zeros_like(binary_image, dtype=bool)
# 回収しないとき：ridge_recovery が偽か、サンプリング間隔が無いか正でない
if not self.ridge_recovery or not nm_per_px or nm_per_px <= 0:
    return empty
# 走査の行数と、採用済みのマスク。最後に走査の行へ戻すときに使う
rows = np.asarray(binary_image).shape[0]
original_binary = np.asarray(binary_image, dtype=bool)
# 画素が正方形でなければ、高さとマスクを正方画素に描き直す
resampled = float(pixel_aspect) != 1.0
if resampled:
    calibrated_image = _to_square_pixels(
        np.asarray(calibrated_image, dtype=np.float64), pixel_aspect, 1)
    binary_image = _to_square_pixels(original_binary, pixel_aspect, 0)
```

**手順 1<!--n:label-->（Frangi フィルタ）。** コードは、設定値を画素に換算したスケールの範囲に
制限を設けている。最小のスケールは 0.6<!--n:literal in the quoted code--> px 以上、最大のスケールは最小の
スケールの 1.5<!--n:literal in the quoted code--> 倍以上にする。その範囲を、両端を含む等比の 5<!--n:literal in the quoted code--> つの値に分ける。

```python
# source: afm_nanofiber_analyzer/segmenter.py::Segmenter._recover_missed_ridges
# 設定値を画素に換算したスケールの範囲（下限と、上限の下限に対する比に制限を付ける）
lo = max(0.6, self.ridge_min_width_nm / nm_per_px)
hi = max(lo * 1.5, self.ridge_max_width_nm / nm_per_px)
# 範囲の両端を含む、等比のスケール
sigmas = np.geomspace(lo, hi, 5)
# 周りより明るい（高い）尾根を探す。出力の NaN と無限大は有限の値に置き換える
# frangi（Frangi フィルタ）は、sigmas の各スケールでぼかした高さの二階微分（ヘッセ行列の固有値）から細長い尾根らしさを画素ごとに求め、スケールのうち最も大きい値を返す
response = np.nan_to_num(
    frangi(calibrated_image, sigmas=sigmas, black_ridges=False)
)
# 出力がどこも正でなければ、何も回収しない
if not np.any(response > 0):
    return empty
```

**手順 2<!--n:label-->（ヒステリシス）。** 三角法のしきい値が大津法のしきい値と同じか、それより
大きくなったときは、低いしきい値を高いしきい値の 0.3<!--n:literal in the quoted code--> 倍に置き換える。
手順 1<!--n:label--> の 0.6<!--n:literal in the quoted code--> px と 1.5<!--n:literal in the quoted code--> 倍、およびこの 0.3<!--n:literal in the quoted code--> 倍は、実装のときに決めた値で、
測って選んだものではない。

```python
# source: afm_nanofiber_analyzer/segmenter.py::Segmenter._recover_missed_ridges
try:
    # 大津法の高いしきい値と、三角法の低いしきい値
    # 大津法は、値を二つの組に分けたとき組の間の分散が最も大きくなる値、三角法は、ヒストグラムの山の頂上と分布の端を結ぶ直線からヒストグラムがいちばん離れる値を返す
    high = threshold_otsu(response)
    low = threshold_triangle(response)
except ValueError:
    # しきい値を決められなければ、何も回収しない
    return empty
# 低いしきい値が高いしきい値に届いてしまったら、高いしきい値の一定の割合に置き換える
if not low < high:
    low = high * 0.3
# low を超える画素のつながりのうち、high を超える画素を含むものを真にする
candidate = apply_hysteresis_threshold(response, low, high)
```

**手順 3<!--n:label-->（採用済みの画素を除く）。** `~` は否定なので、`~binary_image.astype(bool)` は
まだ繊維とされていない画素である。

```python
# source: afm_nanofiber_analyzer/segmenter.py::Segmenter._recover_missed_ridges
# 候補のうち、まだ繊維とされていない画素
outside = candidate & ~binary_image.astype(bool)
if not outside.any():
    return empty
# かたまりに分ける（§2.2 と同じ）
n_labels, labels, boxes, _ = cv2.connectedComponentsWithStats(
    outside.astype(np.uint8), connectivity=8)
```

**手順 4<!--n:label-->（長さで選ぶ）。** 切り出しに付ける空の余白は 1<!--n:literal in the quoted code--> 画素で、細線化には
`skimage.morphology.thin` を使う。

```python
# source: afm_nanofiber_analyzer/segmenter.py::Segmenter._recover_missed_ridges
keep = []
for label in range(1, n_labels):
    # かたまりを囲む長方形の左端の列・上端の行・幅・高さ
    x, y, w, h = boxes[label, :4]
    # 長方形の中のこのかたまりの画素に、空の余白を付ける
    component = np.pad(labels[y:y + h, x:x + w] == label, 1)
    # thin は、かたまりを外側から一層ずつ削って、幅一画素の線にする（§3.2）
    # 細線化したスケルトンの長さを nm に直し、ridge_min_length_nm 以上なら残す
    if _skeleton_path_length_px(thin(component)) * nm_per_px >= self.ridge_min_length_nm:
        keep.append(label)
if not keep:
    return empty
# keep のどれかの番号の画素を真にする（np.isin は、画素の番号が keep のどれかなら真）
recovered = np.isin(labels, keep)
# 画素を描き直していたときは、走査の行へ戻し、採用済みの画素を除く
if resampled:
    recovered = _from_square_pixels(recovered, rows, pixel_aspect) & ~original_binary
return recovered
```

手順 4<!--n:label--> の長さ `_skeleton_path_length_px` は、3<!--n:count--> つの部分からなる。

まず、スケルトンを 8<!--n:literal in the quoted code--> 連結のつながりに分け（`ndi_label(...)`、つまり
`scipy.ndimage.label` に 3<!--n:literal in the quoted code-->×3<!--n:literal in the quoted code--> の `structure` を渡す）、つながりごとにグラフを作る。スケルトンの画素が節点で、隣り合う画素を辺で
結ぶ。各画素から右・下・右下・左下の 4<!--n:literal in the quoted code--> 方向だけを調べ、見つけた辺を両向きに
入れる（`np.concatenate([r, c])` と `np.concatenate([c, r])`）ので、8<!--n:literal in the quoted code--> 方向の隣がすべて
結ばれる。辺の重みは `np.hypot(dy, dx)`、つまり縦横の隣なら 1<!--n:definition-->、斜めの隣なら $\sqrt{2}$ である。
画素が 1<!--n:count--> つしかないつながりは飛ばす。

```python
# source: afm_nanofiber_analyzer/segmenter.py::_skeleton_path_length_px
s = np.asarray(skeleton, dtype=bool)
# 斜めの隣も含めて（3×3 がすべて真の structure）、つながった部分に分ける。ndi_label は、画素ごとの番号と部分の数を返す
labels, n_pieces = ndi_label(s, structure=np.ones((3, 3), dtype=bool))
longest = 0.0
for piece in range(1, n_pieces + 1):
    ys, xs = np.nonzero(labels == piece)
    # 画素が一つしかない部分は飛ばす
    if ys.size < 2:
        continue
    # 画素ごとの節点の番号（この部分の画素でなければ負）
    index = np.full(s.shape, -1, dtype=np.int64)
    index[ys, xs] = np.arange(ys.size)
    rows, cols, weights = [], [], []
    # 右・下・右下・左下の隣が同じ部分の画素なら、辺で結ぶ
    for dy, dx in ((0, 1), (1, 0), (1, 1), (1, -1)):
        y2, x2 = ys + dy, xs + dx
        inside = (y2 < s.shape[0]) & (x2 >= 0) & (x2 < s.shape[1])
        j = np.full(ys.size, -1, dtype=np.int64)
        j[inside] = index[y2[inside], x2[inside]]
        joined = j >= 0
        rows.append(np.nonzero(joined)[0]); cols.append(j[joined])
        # 辺の重みは、隣の画素までの距離
        weights.append(np.full(int(joined.sum()), float(np.hypot(dy, dx))))
    r, c, w = np.concatenate(rows), np.concatenate(cols), np.concatenate(weights)
    # 辺を両向きに入れたグラフ。csr_matrix は疎行列（値のある要素だけを記録する行列）で、i 行 j 列の値が、節点 i と節点 j を結ぶ辺の重みになる
    graph = csr_matrix((np.concatenate([w, w]), (np.concatenate([r, c]), np.concatenate([c, r]))),
                       shape=(ys.size, ys.size))
```

次に、最も長い経路を 2<!--n:count--> 回の最短経路探索（`scipy.sparse.csgraph.dijkstra`）で求める。
1<!--n:label--> 回目は節点 0<!--n:literal in the quoted code--> から探索し、最も遠い節点を `start` とする。2<!--n:label--> 回目は `start` から
探索し、最も遠い節点から、`previous`（各節点の 1<!--n:count--> つ手前の節点）をたどって `start` まで
戻る。たどった節点の列が経路 `path` である。辺の重みは、この経路を選ぶためだけに使う。

```python
# source: afm_nanofiber_analyzer/segmenter.py::_skeleton_path_length_px
    # dijkstra（ダイクストラ法）は、指定した節点から各節点までの、辺の重みの和が最小になる経路の長さを返す
    # 一回目の探索：最初の節点から最も遠い節点
    start = int(np.argmax(dijkstra(graph, indices=0)))
    # 二回目の探索：start からの距離と、各節点の一つ手前の節点（return_predecessors を付けると、最短経路で一つ手前の節点も返す）
    distance, previous = dijkstra(graph, indices=start, return_predecessors=True)
    # 最も遠い節点から start までたどる
    node = int(np.argmax(distance))
    path = [node]
    while node != start:
        node = int(previous[node])
        path.append(node)
```

最後に、経路に沿った長さを、手順 4<!--n:label--> に書いた重みで数える。

$$
L = w_{\text{o}} \, n_{\text{o}} + w_{\text{d}} \, n_{\text{d}} + w_{\text{c}} \, n_{\text{c}}
$$

`steps` は経路の隣り合う画素の座標の差（1<!--n:count--> 歩ずつの行と列の動き）で、行と列の
両方が動く一歩（`np.abs(steps).sum(axis=1) == 2`）が斜めの一歩である。$n_{\text{o}}$ は縦横の一歩の数
（`int((~diagonal).sum())`）、$n_{\text{d}}$ は斜めの一歩の数（`int(diagonal.sum())`）、
$n_{\text{c}}$ は一つ前と向きの違う一歩の数（`turns`）である。重みは
$w_{\text{o}}$ が `_LENGTH_WEIGHT_ORTHOGONAL`、$w_{\text{d}}$ が `_LENGTH_WEIGHT_DIAGONAL`、
$w_{\text{c}}$ が `_LENGTH_WEIGHT_CORNER` で、$w_{\text{c}}$ は負の値なので、向きが変わるたびに
長さが減る。つながりが複数あるときは、最も長いつながりの長さを返す。

```python
# source: afm_nanofiber_analyzer/segmenter.py::_skeleton_path_length_px
    # 経路の一歩ずつの、行と列の動き
    steps = np.diff(np.column_stack([ys[path], xs[path]]), axis=0)
    # 行と列の両方が動く一歩が、斜めの一歩
    diagonal = np.abs(steps).sum(axis=1) == 2
    # 一つ前と向きが違う一歩の数
    turns = int(np.any(steps[1:] != steps[:-1], axis=1).sum())
    # 式の L
    length = (_LENGTH_WEIGHT_ORTHOGONAL * int((~diagonal).sum())
              + _LENGTH_WEIGHT_DIAGONAL * int(diagonal.sum())
              + _LENGTH_WEIGHT_CORNER * turns)
    # つながった部分が複数あれば、最も長いものの長さを返す
    longest = max(longest, length)
return longest
```

### 2.7 クロージングで隙間を埋める

最後にマスクへクロージング（closing）をかける。クロージングは、最大値フィルタ（膨張）を
かけ、その結果に最小値フィルタ（収縮）をかける処理で、§1.5 のオープニングと順番が
逆である。使うのは `skimage.morphology.closing`
で、窓の形はこの関数の既定の 3<!--n:library default (skimage closing footprint)-->×3<!--n:library default (skimage closing footprint)--> 画素の十字形（画素とその上下左右）である。

膨張は、窓の中に繊維の画素が 1<!--n:count--> つでもあれば、その画素を繊維にする。収縮は、窓の
中がすべて繊維のときだけ、その画素を繊維のまま残す。そのため、膨張で太った外側の縁は、
外に背景があるので収縮で削られ、元に戻る。一方、膨張でふさがった画素のうち、上下左右
もすべて繊維になったものは、収縮で削られずに残る（図 15<!--n:label--> の a〜c）。結果として、
画像の内側で背景のまま残るのは、十字形の窓をまるごと背景の中に置ける場所である。窓が
入らないほど細い隙間や小さな穴は、繊維になる。

ただし、膨張でふさがった画素がすべて残るわけではない。繊維を横切る細い割れ目は内側が
埋まるが、割れ目が繊維の縁に開く所では、外の背景と合わせて窓が入るので、小さな欠けが
残る（図 15<!--n:label--> の b の上の窓）。太さ 1<!--n:example--> 画素の線に開いた 1<!--n:example--> 画素の切れ目は、膨張で
いったんふさがるが、収縮でまた開く（図 15<!--n:label--> の d〜f）。

画像の縁では、`skimage.morphology.closing` は画像の外を、縁で鏡に映した画像として読む
（この関数の既定 `mode="reflect"`）。鏡に映して広げた画像で考えれば、上の規則は縁でも
そのまま成り立つ。そのため、繊維と縁の間に背景の画素が 1<!--n:definition--> 列しかないときは、その列が、
繊維と鏡に映った繊維の間の細い隙間になって埋まり、繊維は縁まで伸びる。埋まらないのは、
その列の両端の画素だけである（割れ目の口と同じ）。間に背景が 2<!--n:definition--> 列以上あれば、縁では
何も変わらない。

![クロージングで隙間が埋まる仕組み](images/binarize_closing.ja.png)

図 15<!--n:label-->: クロージングを、合成のマスク 2<!--n:count--> つにかけたもの。上の段は、太さ 5<!--n:example--> 画素の帯に、
幅 1<!--n:example--> 画素の割れ目と 1<!--n:example--> 画素の穴があるマスク、下の段は、太さ 1<!--n:example--> 画素の線に
1<!--n:example--> 画素の切れ目があるマスクである。各パネルの題の最後の行は、§2.7 のコードとの対応である。a・d は
`Segmenter.__call__` の recovered_union にあたり、b・e は `skimage.morphology.closing` の中の前半（膨張）、
c・f はその結果の binarized_image である。a・d: 元のマスクと、膨張の窓の例。割れ目や切れ目の
画素は、窓に繊維があるので繊維になる。b・e: 膨張の後（橙は膨張で増えた画素）と、収縮の
窓の例。窓がすべて繊維なら残り（緑の窓）、窓に背景があれば消える（マゼンタの窓）。
c・f: 収縮の後、つまりクロージングの結果。割れ目の内側と穴は埋まり（青）、割れ目の
両端の口と線の切れ目は開いたまま残る。（作図: `scripts/make_doc_figures.py`。
`skimage.morphology.closing` の結果が膨張と収縮を続けてかけた結果と一致し、図に書いた
結果がすべて成り立つことを確かめる。）

```python
# source: afm_nanofiber_analyzer/segmenter.py::Segmenter.__call__
# §2.5 までのマスクと、§2.6 で拾い直した画素の論理和
recovered_union = self.no_low_binary_image | self.ridge_recovered_image
# クロージングをかけた結果が、この段階の最終結果で、次の段階に渡る
# closing はクロージング：膨張してから収縮する。窓を指定していないので、中心と上下左右の隣だけの十字形の窓を使う
no_small_binary_image4 = closing(recovered_union).astype(bool)
image.binarized_image = no_small_binary_image4
```

リッジ回収（§2.6）は、わざとクロージングの「前」に行う。回収した線が、すでにある
かたまりのすぐ隣で終わっていることがある。その線が別の短い繊維として残らず、
クロージングで隣のかたまりとつながるようにするためである。

---

## 3. 細線化

**コード:** `afm_nanofiber_analyzer/skeletonizer.py`（端点・分岐点の判定などの補助関数は `afm_nanofiber_analyzer/imp_tools.py`）。
**入力:** `binarized_image`、`detection_image`（無ければ `calibrated_image`。§1.4 の「結果の保存」）。
**出力:** `skeleton_image`（スケルトン）、`ep`（端点の地図）、`bp`（分岐点の地図。端点と分岐点を
どう判定するかは §3.8）、
およびスケルトンをつながったかたまりに分けた結果（`label_image` は各画素がどのかたまりに
属すかの番号、`nLabels` はかたまりの数（背景を含む）、`data` はかたまりごとの囲む長方形と
画素数。`cv2.connectedComponentsWithStats` の出力）。

この段階の目標は、繊維 1<!--n:count--> 本につき幅 1<!--n:definition--> 画素の線（スケルトン）を得ることである。
難しいのは、細線化はマスクの形に忠実に従うのに、そのマスクには欠陥があること
である。マスクの中に開いた穴（マスクに囲まれた背景の部分）、幅のばらつき、繊維の
先端の低い裾などである。こうした欠陥は、
どれもスケルトンの上では枝分かれや輪になって現れる。キンク検出の段階（§4.1）では、
スケルトンを分岐点のところで切ってから、線を 1<!--n:count--> 本ずつたどる。そのため、欠陥から
生まれた分岐点があると、単にノイズが増えるだけではすまず、**本物の繊維が
いくつもの断片に切られてしまう**。この段階の処理の大半は、
そうした切断を引き起こす欠陥を取り除くためのものである。

`Skeletonizer.__call__` は次の処理を順に実行する。二値化と同じく、高さは
`detection_image` から読む（§1.4 の「結果の保存」）。

```python
# source: afm_nanofiber_analyzer/skeletonizer.py::Skeletonizer.__call__
# 高さは detection_image から読む（§1.4 の「結果の保存」）
heights = getattr(image, "detection_image", None)
if heights is None:
    heights = image.calibrated_image
# §3.1：画像の端で繊維を切らずに細線化する（細線化の仕組みは §3.2）
init_skeleton_image = thin_ignoring_image_border(image.binarized_image)
# 省略：画像の大きさと最初のスケルトンを属性に残す（get_close_eps は、最初のスケルトンをこの属性から読む）
...
# §3.3：分岐点を高さで分け、低い分岐点の近くの端点から伸びる短い枝を刈る
self.set_low_bp_coor(heights, init_skeleton_image, self.bp_height)
self.get_close_eps()
nobranch_image = self.prune_branches(init_skeleton_image)
# 省略：途中の結果を残す
...
# §3.3 の最後：刈った跡を幅一画素に整えるため、もう一度細線化する
# skeletonize は、thin と別の規則でかたまりを幅一画素の線にする（違いは §3.3）
nobranch_skeleton_image = skeletonize(nobranch_image).astype(np.uint8)
# 省略：途中の結果を残す
...
# §3.4：偽物の輪をつぶす
cleaned_skeleton_image = collapse_skeleton_loops(
    nobranch_skeleton_image, self.max_loop_area, heights
)
# §3.5：短いとげを刈る
cleaned_skeleton_image = prune_short_spurs(
    cleaned_skeleton_image, self.spur_length
)
# §3.6：線の端のフックを切り取る
cleaned_skeleton_image = prune_terminal_hooks(
    cleaned_skeleton_image, heights
)
# §3.5 をもう一度：フックを切って短くなった枝を刈る（理由は §3.6 の最後）
cleaned_skeleton_image = prune_short_spurs(
    cleaned_skeleton_image, self.spur_length
)
# 省略：途中の結果を残す
...
# §3.7：小さなかたまりと輪を取り除く
nosmall_skeleton_image = self.remove_small_and_ring(cleaned_skeleton_image)
# 省略：途中の結果を残し、最後のスケルトンをつながったかたまりに分ける
...
# 最後のスケルトンを保存する
image.skeleton_image = nosmall_skeleton_image
# 省略：かたまりに分けた結果を保存する
...
# §3.8：端点と分岐点の地図を作る
image.ep = imp_tools.endPoints(nosmall_skeleton_image)
image.bp = imp_tools.branchedPoints(nosmall_skeleton_image)
```

以下の節は、このコードの順番に沿って説明する。コメントは、各行を説明している節を示す。
§3.3・§3.4・§3.6 の抜粋は、高さを `calibrated_image` という名前で読む。これは受け取る関数の
引数の名前で、中身は、ここで渡す `heights`（`detection_image`。無ければ `calibrated_image`）である。

### 3.1 最初の細線化 — 画像の端で繊維を切らない

最初のスケルトンは `thin_ignoring_image_border` が作る。処理の順番は次のとおりである。

1. 拡張する幅 `pad`（`DEFAULT_BORDER_PAD` = 12<!--c:afm_nanofiber_analyzer/skeletonizer.py::DEFAULT_BORDER_PAD--> px。利用者が変えるパラメータではなく、固定の
   値）が 0<!--n:literal in the quoted code--> 以下なら、マスクをそのまま細線化して、その結果を返して終わる。
2. 画像のいちばん外側の画素の値を、外へ `pad` 画素分くり返して並べて画像を拡張する
   （`np.pad` の `mode='edge'`）。これを細線化してから拡張した部分を切り落とし、
   その結果を `padded` とする。
3. `padded` でスケルトンが消えたかたまりを探す。それらのかたまりだけを拡張せずに
   そのまま細線化してその結果を `plain` とし、それらのかたまりだけ `plain` の結果に
   戻す。それ以外は `padded` の結果を使う。細線化は各画素を 3<!--n:definition-->×3<!--n:definition--> の近傍から
   判定する。かたまりの画素の近傍に入るのは、同じかたまりの画素と背景だけで、ほかの
   かたまりの画素は入らない（入れば 8<!--n:definition--> 連結で同じかたまりになる）。そのため、これらの
   かたまりには、マスク全体を拡張せずに細線化したときと同じ線が得られる。

**なぜ画像を拡張するのか。** `skimage.morphology.thin` は画像の外を背景とみなす
（§3.2）。そのため、画像の端で切れている繊維を「そこで終わっている繊維」として
細線化する。細線化の線はかたまりの真ん中を通るので、終わっている先端では、線は
先端の形に合わせて曲がる。斜めに切られた先端なら、線は角のほうへ曲がる（図 16<!--n:label--> の
`plain`）。実際には繊維は画像の外へ続いているので、この曲がりは本物の折れでは
ない。画像の外側に端の画素の値をくり返して並べ、繊維が外へ続いているように
すれば、線は曲がらずに画像の端まで届く（図 16<!--n:label--> の `padded`）。

![画像を斜めに横切る繊維の細線化](images/thin_border_oblique.ja.png)

図 16<!--n:label-->: 画像全体を斜めに横切り、上端と下端から外へ出る繊維の合成高さ画像（画像
全体を表示。青線が画像の端）。左から、高さとマスクの縁、
拡張せずに細線化した結果（`plain`）、拡張して細線化した結果（`padded`）。緑線は
マスクの縁、赤はスケルトンである。この図のマスクは、説明のため高さが半分を超える
画素として作った（実際の二値化は §2 のしきい値で行う）。`plain` では線の両端が切り口の
角へ曲がる（上端では左の角、下端では右の角）。`padded` では、どちらの端でも尾根の
上をまっすぐ画像の端まで届く。（作図: `scripts/make_doc_figures.py`。実際の
`thin_ignoring_image_border` と同じ計算で描く。）

**拡張すると起きる副作用**

画像の端に沿って横たわる細い繊維（図 17<!--n:label--> の a の左）は、
拡張すると端の画素がくり返されて、外側へ太くなる。細線化の線は太くなったかたまりの
真ん中を通るので、元の画像の外（拡張した部分）に出てしまう（b）。拡張した
部分を切り落とすと、この線は消える（c）。

**元に戻す処理の役目**

最後の処理は、このように線が消えたかたまりだけを、拡張せずに
細線化した結果（`plain`）に戻す（d）。画像全体を戻さずかたまりごとに戻すのは、
端を横切る繊維では拡張した結果（`padded`）を使い続けるためである。こうして、端を
横切る繊維の線は曲がらず、端に沿った繊維の線も消えない。

**戻さない場合**

端に沿ったかたまりでも、拡張しても線が消えないほど太いものは、元には戻さない。
このとき線の形は拡張しなかった場合と変わり、その違いは、画像の端から拡張した幅
より奥まで及ぶこともありうる。同梱のスキャンでは、拡張した幅より奥のスケルトンは、
拡張してもしなくても同じだった（[個別データでの評価](validation.ja.md) §3.1）。

![画像の端に沿った繊維と端を横切る繊維の細線化](images/thin_border_along_edge.ja.png)

図 17<!--n:label-->: 画像の上端に沿って横たわる細い繊維（左）と、上端を横切る繊維（右）の合成高さ
画像。上端付近だけを表示している。4<!--n:count--> 枚とも画像の端（青線）の高さをそろえてある。
各パネルの題の名前より後の行は、`thin_ignoring_image_border` の中でそのパネルを作るコードと
変数である（b と c は手順 2<!--n:label-->、d は手順 3<!--n:label-->）。
a（元の画像）は拡張する前の画像。b（拡張した画像を細線化）は、
拡張した画像を、拡張した上の部分ごと、切り落とす前の状態で細線化したもので、破線が
元の画像の端である。拡張した部分が一様な灰色の長方形に見えるのは、元の画像の
いちばん上の行（沿った繊維の上側の斜面にあたり、高さは中くらい）の値を、そのまま
上へくり返したからである（図では、高さ画像もマスクと同じように拡張して描いている）。
沿った繊維の線は拡張した部分の中に出ている。横切る繊維の線は、
拡張した部分の先端では、ふつうの細線化と同じように少し縮む。c（拡張部分を
切り落とした結果）は拡張した部分を切り落とした結果（`padded`）で、沿った繊維の線が消えて
いる。d（元に戻した後）は `thin_ignoring_image_border` が返す結果で、沿った繊維
だけが `plain` に戻り、横切る繊維は `padded` の曲がらない線のままである。緑線は
マスクの縁、赤はスケルトン。マスクは図 16<!--n:label--> と同じく、説明のため高さが半分を超える
画素として作った。

```python
# source: afm_nanofiber_analyzer/skeletonizer.py::thin_ignoring_image_border
# マスクを、繊維か背景かだけの白黒にする
mask = (np.asarray(binary_image) > 0).astype(np.uint8)
# 手順 1：拡張する幅が無ければ、そのまま細線化して終わる
# thin は、かたまりを外側から一層ずつ削って、幅一画素の線にする（§3.2）
if pad <= 0:
    return thin(mask).astype(np.uint8)
# 手順 2：端の画素の値を外へくり返して並べ、細線化してから拡張した部分を切り落とす
extended = np.pad(mask, pad, mode='edge')
padded = thin(extended).astype(np.uint8)[pad:-pad, pad:-pad]
# 手順 3：マスクのかたまりごとに、padded に残ったスケルトンの画素を数える
# connectedComponents は、斜めの隣も含めてつながった画素に番号を付け、番号の数（背景にも番号が一つ付き、数に入る）と画素ごとの番号を返す
# np.bincount は番号ごとに個数を数える。minlength を渡すと、一つも無い番号も個数零として並べる
n_labels, labels = cv2.connectedComponents(mask)
padded_counts = np.bincount(labels[padded > 0], minlength=n_labels)
# 一画素も残らなかったかたまり（背景の番号は除く）
lost = np.nonzero(padded_counts == 0)[0]
lost = lost[lost != 0]
# それらのかたまりだけを拡張せずに細線化し、その結果に戻す。np.isin は、画素の番号が lost のどれかなら真
if lost.size:
    in_lost = np.isin(labels, lost)
    plain = thin(np.where(in_lost, mask, 0).astype(np.uint8)).astype(np.uint8)
    padded = np.where(in_lost, plain, padded).astype(np.uint8)
return padded
```

### 3.2 細線化の仕組み

細線化は、二値化したマスクを**外側から 1<!--n:definition--> 画素分の皮を順にはがしていき**、
それ以上はがせなくなったところで止める。こうして幅 1<!--n:definition--> 画素の線ができる。
細線化が見るのは、各画素が繊維か背景かだけである。高さはまったく見ない。

`skimage.morphology.thin` は、Guo と Hall の並列細線化（1989<!--n:citation-->、*Comm. ACM*
32<!--n:citation-->(3<!--n:citation-->), 359–373<!--n:citation-->）を実装したものである。繊維の画素 $P$ を消すかどうかは、
周りの 8<!--n:definition--> 個の画素 $x_1, \dots, x_8$ で決める。番号は右（東）から反時計回りに
付ける。$x_i$ は、その画素が繊維なら 1<!--n:definition-->、背景なら 0<!--n:definition--> である。

![画素 P の周りの画素の番号と方角](images/thin_neighbours.ja.png)

次の 3<!--n:count--> つの条件をすべて満たすとき、$P$ を消す（番号は一周するので $x_9 = x_1$）。

**G1 — $P$ を消しても、つながり方が変わらない。**

$$
X_H(P) = \sum_{k=1}^{4} b_k = 1, \qquad
b_k = \begin{cases}
1 & x_{2k-1} = 0 \text{ かつ } (x_{2k} = 1 \text{ または } x_{2k+1} = 1) \\
0 & \text{それ以外}
\end{cases}
$$

$X_H$ は、周りの画素の中で、繊維の画素がいくつのかたまりに分かれているかを
数える。かたまりがちょうど 1<!--n:count--> つなら、$P$ が無くても周りの画素どうしはつながった
ままである。だから $P$ を消しても、かたまりが割れることはなく、穴の数も
変わらない。上下左右の 4<!--n:definition--> 画素に背景が 1<!--n:count--> つも無い画素は $X_H = 0$ となり、
消されない。つまり消えるのは、外側に面した画素だけである。

**G2 — $P$ は線の端でも、切り込みの底でもない。**

$$
2 \le \min(N_1, N_2) \le 3, \qquad
N_1 = \sum_{k=1}^{4} (x_{2k-1} \lor x_{2k}), \qquad
N_2 = \sum_{k=1}^{4} (x_{2k} \lor x_{2k+1})
$$

$N_1$ と $N_2$ は、周りの 8<!--n:definition--> 画素を隣り合う 2<!--n:count--> 画素ずつの 4<!--n:count--> 組に分け、繊維の画素を
含む組がいくつあるかを数えたものである。$N_1$ は（東・北東）（北・北西）（西・南西）
（南・南東）の組で、$N_2$ は組の区切りを 1<!--n:count--> 画素ずらした（北東・北）（北西・西）
（南西・南）（南東・東）の組で数える。おおまかには、$P$ の周りで繊維が占めている
向きの数である。
線の端の画素は隣の画素が 1<!--n:count--> つしかないので $\min(N_1, N_2) = 1$ となり、消されない。
いったん幅 1<!--n:definition--> 画素になった線がそれ以上短くならないのは、このためである。
上限のほうは、周りの 8<!--n:definition--> 画素のうち背景が上下左右のどれか 1<!--n:count--> 画素だけ、という画素
（たとえば、マスクの縁から内側へ幅 1<!--n:definition--> 画素の背景の溝が入り込んでいるとき、溝の
行き止まりのすぐ先にある繊維の画素）を
消さずに残す。

**G3 — $P$ が、今はがしている側にある。** 1<!--n:count--> 回の反復は 2<!--n:count--> 回の小さなステップ
（サブ反復）からなる。1<!--n:label--> つ目のサブ反復では
$\bigl((x_2 \lor x_3 \lor \lnot x_8) \land x_1\bigr) = 0$ を、2<!--n:label--> つ目では
$\bigl((x_6 \lor x_7 \lor \lnot x_4) \land x_5\bigr) = 0$ を求める。つまり、括弧の中の式
全体が偽になることを求める。塗りつぶした長方形で
試すと、1<!--n:label--> つ目は上の端の行と右の端の列を、2<!--n:label--> つ目は左の端の列と下の端の行を
消す。

各サブ反復では、すべての画素を、そのサブ反復を始めた時点の画像で判定する。
つまり、消す画素を先に全部決めてから一度に消す（並列に消す）。2<!--n:count--> つのサブ反復を
交互に繰り返し、1<!--n:count--> 回の反復で何も消えなくなったら終わる。判定には、周りの画素の
並び方 256<!--x:2 ** 8--> 通りのそれぞれについて「消す／消さない」をあらかじめ書いた一覧表を
使う。画像の外は背景として扱う。そのため、スキャンの範囲の外へ続いている
繊維も、画像の端で終わっているものとしてはがされる（§3.1 はこれを避けるために
画像を拡張する）。

![細線化の前半で消える画素と、残る画素が残る理由](images/thin_conditions.ja.png)

図 18<!--n:label-->: 合成のマスクに `skimage.morphology.thin` の細線化を 1<!--n:count--> 回分かけたときの、
各画素の判定。1<!--n:count--> 回分は前半と後半（§3.2 のサブ反復 2<!--n:count--> 回）に分かれる。各パネルの題の最後の行は、その処理をするコード（関数、その中で呼ぶ関数、結果を入れる変数）である。
a: 判定の流れ。どの繊維画素 P も、周りの 3<!--n:definition-->×3<!--n:definition--> 画素から 3<!--n:count--> つの問いに順に答え、
すべて「はい」なら消え、どこかで「いいえ」ならそこで残る。問い 1<!--n:label-->〜3<!--n:label--> は §3.2 の条件
G1〜G3 にあたる。前半と後半は、それぞれ片側の縁だけを削る。両側を同時に削ると、幅
2<!--n:example--> 画素の線は丸ごと消えてしまうからである。b: 前半。画素の色は、その画素が最初に
「いいえ」と答えた問いを示す。マゼンタは消える画素、橙は問い 1<!--n:label-->、紫は問い 2<!--n:label-->、青緑は
問い 3<!--n:label--> で残る画素である。灰青は上下左右に背景のない内側の画素で、$X_H = 0$ なので
問い 1<!--n:label--> で残る。上の縁と右の縁が消え、左の縁と下の縁は問い 3<!--n:label--> で残る。幅 1<!--n:example--> 画素の
線の途中は問い 1<!--n:label--> で、線の端と切り込みの底は問い 2<!--n:label--> で残る。c〜g: b で枠を付けた
画素 P と、周りの 3<!--n:definition-->×3<!--n:definition--> 画素（灰色が繊維）の拡大。c: 上の縁は 3<!--n:count--> つの問い
すべてに「はい」と答えて消える。d: 線の途中は、周りの繊維が左右の 2<!--n:count--> か所に分かれて
いて（$X_H = 2$）、消すと線が切れる。e: 線の端は、周りの繊維が 1<!--n:count--> 画素だけで
（$\min(N_1, N_2) = 1$）、消すと線が短くなる。f: 切り込みの底は、周りの 8<!--n:count--> 画素中
7<!--n:count--> 画素が繊維で（$\min(N_1, N_2) = 4$）、消すと切り込みが深くなる。g: 下の縁は問い
1<!--n:label--> と 2<!--n:label--> には「はい」だが、前半で削る側の縁ではない（問い 3<!--n:label-->）。h: b で消えた
画素（マゼンタの枠）を除いた後の後半。b で問い 3<!--n:label--> によって残った左の縁と下の縁が、
ここで消える。i: 最終結果。変化がなくなるまで細線化をくり返したもので、このマスクでは
2<!--n:count--> 回分で止まる。残る線（黒。灰色はマスク）は、つながった 1<!--n:count--> 本の幅 1<!--n:example--> 画素の線である。
線の端は残り、線は帯の真ん中の行を通って、切り込みの横だけ 1<!--n:example--> 画素下にずれる。
（作図: `scripts/make_doc_figures.py`。式で求めた判定が 256<!--x:2 ** 8--> 通りすべての
近傍で `skimage.morphology.thin` の一覧表と一致すること、前半と後半のそれぞれで式が消す画素が
一覧表の消す画素と同じであること、前半と後半の結果が反復 1<!--n:count--> 回で止めた
`skimage.morphology.thin` と同じになること、拡大した例と縁の消え方が図の文のとおりで
あること、両側を同時に削ると幅 2<!--n:example--> 画素の線が消えること、最終結果が i の文のとおりで
あることを確かめる。）

幅 5<!--n:example--> 画素の帯に、1<!--n:example--> 画素の穴と、上の辺から 2<!--n:example--> 画素突き出た出っ張りを付けたマスク
に `skimage.morphology.thin` をかけると、図 19<!--n:label--> のようにはがれていく。

![穴と出っ張りのある帯の細線化](images/thin_example.ja.png)

図 19<!--n:label-->: 合成のマスクに `skimage.morphology.thin` をかけ、反復 1<!--n:count--> 回ごとに止めて
描いたもの。薄い灰色が元のマスク、青が残っている画素、マゼンタの枠が
その反復ではがれた画素である。a は元のマスク。b と c では、反復のたびに帯の上下の縁と
両端から 1<!--n:count--> 層ずつはがれる。出っ張りの先端と、穴の上下左右の画素は一度もはがれない。
d では、反復 3<!--n:label--> が穴の右下に残っていた 1<!--n:count--> 画素をはがし、反復 4<!--n:label--> では何も消えないので、
これがスケルトンである。d の文は、下の箇条書きの 4<!--n:count--> つの性質と、それを手当てする節を
示す。（作図: `scripts/make_doc_figures.py`。）

この例には、細線化の 4<!--n:count--> つの性質が表れている。この段階のこの後の処理は、どれも
この性質への手当てである。

- **線は真ん中を通る。** 両側から 1<!--n:definition--> 枚ずつ皮をはがすので、線は両側のマスクの
  縁のちょうど中間、つまり幅 5<!--n:example--> 画素の帯の真ん中の行に残る。このページで
  「中心軸」と書くときは、この線（マスクの両側の縁の中間を通る線）のことである。
  §4.2 で高さから決める「中心線」とは別のものである。
  厳密な中軸変換（`skimage.morphology.medial_axis`。ここでは使っていない）とは
  同じではない。
- **つながり方（位相）はそのまま保たれる。** マスクの 1<!--n:count--> つのかたまりは 1<!--n:count--> つの
  かたまりのまま残る。穴は、それを囲む閉じた輪になる（穴の周りのひし形）。§3.4 が
  この輪をつぶす。
- **出っ張りはすべて線として残る。** 出っ張りも両側からはがされて真ん中で止まるので、
  繊維の本体と同じように線が残り、分岐点から突き出た短い線になる。上の辺の
  出っ張りから線が出ているのがそれである。§3.3 と §3.5 がこれを刈り取る。
- **幅のある端は縮むが、幅 1<!--n:definition--> 画素になった線の端は縮まない。** 帯は、先端が幅 1<!--n:definition--> 画素になるまで両端から
  短くなり、そこから先は G2 のおかげで残る。先端に低く広い裾があると、線は
  その裾の中へ向かって細線化される（§3.6）。

高さを使う処理は、すべて細線化の後に加えている。§3.3 の枝刈り、§3.4 のループの
高さチェック、§3.6 のフック切除、そして §4.2 の中心線である。

### 3.3 分岐点の高さで決める枝刈り

ここでは、枝を刈るかどうかを分岐点の高さで決める。高さを使う掃除はほかにも
§3.4 のループの高さチェックと §3.6 のフック切除があるが、分岐点を高さで分ける
のはここだけである。

`set_low_bp_coor` は、背景補正後の高さを `bp_height`（既定 10<!--c:afm_nanofiber_analyzer/pipeline.py::ProcParams.bp_height--> nm）と比べて、
スケルトンの分岐点を**低い**ものと**高い**ものに分ける。§3.3〜§3.5 では、端点から
分岐点までの線を**枝**と呼ぶ。後で説明する探索で
枝が刈られるのは、低い分岐点にたどり着いたか、行き止まりになったときだけである。
高い分岐点に接した枝は残る。

高さで分けるのは、交差につながる枝を残すためである。2<!--n:count--> 本の繊維が交差する場所では
一方が他方の上に乗り、高さが足し合わされるので、そこの分岐点はどちらの繊維よりも
高くなる。したがって、この区別が働くかどうかは繊維の高さによる。繊維が `bp_height`
よりずっと低いと、交差も含めてすべての分岐点が「低い」になり、区別は何もしない。
また、§3.5 のとげ刈りは、長さ `spur_length`（既定 12<!--c:afm_nanofiber_analyzer/pipeline.py::ProcParams.spur_length--> px）以下のとげを、高さに関係なく
刈る。この処理が調べる枝も長さ `branch_length`（既定 12<!--c:afm_nanofiber_analyzer/pipeline.py::ProcParams.branch_length--> px）以下なので、高い分岐点に
接していてここで残った枝も、§3.5 で刈られうる。同梱の 3<!--n:count--> 枚のスキャンでは、既定の設定の
もとで、すべての分岐点を「低い」として扱っても最終的なスケルトンは変わらない。つまり、
高さによる区別は結果に表れていない（[個別データでの評価](validation.ja.md) §3.2）。

既定の設定で最終的なスケルトンを変えているのは、低い分岐点の近くの短い枝を刈ることの
ほうである。この処理を外すと、繊維の端から先の、繊維より低い所へ線が延びたり、端が
釣り針形に曲がったり、分岐点から短い枝が残ったりする。この処理が刈る枝の多くは §3.5 の
とげ刈りが刈り直すので、外したときに変わる画素は多くない（評価 §3.2。§3.5 のとげ刈りを
止めると、この処理の有無で差が大きくなる）。

```python
# source: afm_nanofiber_analyzer/skeletonizer.py::Skeletonizer.set_low_bp_coor
# 最初のスケルトンの分岐点
all_bps = imp_tools.branchedPoints(init_skeleton_image)
# bp_height より低い分岐点と、それ以上の分岐点
low_bp_coor = np.where(all_bps & (calibrated_image < bp_height))
high_bp_coor = np.where(all_bps & (calibrated_image >= bp_height))
```

`get_close_eps` は、低い分岐点から `branch_length` px（既定 12<!--c:afm_nanofiber_analyzer/pipeline.py::ProcParams.branch_length-->）以内にある
端点を探す。短い偽物の枝でありうるのは、そうした端点から伸びる枝だけだから
である。

「以内」の範囲は、低い分岐点それぞれを中心とする、一辺およそ $2k$ 画素の正方形
（上下左右およそ $k$ 画素以内。$k$ = `branch_length`）である。コードでは、低い分岐点の
印に `scipy.ndimage.maximum_filter`（一辺 $2k$ 画素の正方形の中でいちばん大きい値を
取るフィルタ）をかけて作る。

```python
# source: afm_nanofiber_analyzer/skeletonizer.py::Skeletonizer.get_close_eps
# 最初のスケルトンの端点
all_eps_image = imp_tools.endPoints(self._init_skeleton_image)
# 低い分岐点の印
_low_bps_image = np.zeros_like(self._init_skeleton_image, dtype=np.uint8)
_low_bps_image[self._coor_low_bps] = 1
# 印を、一辺が branch_length の二倍の正方形に広げる
# maximum_filter は、各画素を、周りの一辺 size の正方形の中の最大値にする（画像の外は cval の値とみなす）
k = self.branch_length
dilated_low_bps = maximum_filter(
    _low_bps_image.astype(float), size=2 * k, mode='constant', cval=0, origin=0
)
# その範囲に入る端点だけを、探索の出発点にする
close_eps = all_eps_image & (dilated_low_bps > 0).astype(np.uint8)
self._coor_close_eps = np.where(close_eps)
```

`track_branches` は、それぞれの端点からスケルトンを最大 `branch_length` 歩だけたどる。
低い分岐点にたどり着いたとき、または分岐点に着く前に行き止まりになったとき
（ぽつんと離れた短い切れ端）は、その枝を**刈る**。高い分岐点に接したときと、
歩数の上限まで歩ききったときは、短くて低い枝だと確かめられないので**残す**。

![分岐点の高さで決める枝刈り](images/skeleton_branch_pruning.ja.png)

図 20<!--n:label-->: 高さ 6<!--n:example--> nm の繊維 2<!--n:count--> 本が交差し、横の繊維から高さ 2<!--n:example--> nm の低い尾根が短く
伸び、その近くに短い切れ端がある合成の高さ画像（一部を拡大。灰色が高さ、青がスケルトン）。
各パネルの題の終わりの行は、`Skeletonizer` の中でその処理をするメソッドと、結果を入れる変数である。
交差では高さが足されるので、そこの分岐点は `bp_height`（既定 10<!--c:afm_nanofiber_analyzer/pipeline.py::ProcParams.bp_height--> nm）より高い。a: 分岐点を
高さで分けた結果。オレンジが低い分岐点、緑が高い分岐点で、オレンジの破線の四角が、低い
分岐点のまわりで端点を探す範囲である。b: 範囲の中の端点からの探索（矢印）と、その終わり方。
低い尾根の端点からの探索は低い分岐点に着き、切れ端の探索は分岐点に着く前に行き止まりに
なるので、どちらの枝も刈る（マゼンタ）。交差の先に短く残った繊維の端点からの探索は高い
分岐点に触れるので、その枝は残す。c: 刈った枝を引き、`skimage.morphology.skeletonize` で
細線化し直した結果。マゼンタの枠が刈った画素である。低い尾根の根もとでは、横の繊維の線が
数画素だけすぐ上の行を通っている。この形は最初の細線化（§3.1）でできたもので、刈る前から
同じである。（作図: `scripts/make_doc_figures.py`。既定の設定の実際の `Skeletonizer` で描く。）

行き止まりかどうかも、分岐点に接しているかも、今いる画素の周りの 3<!--n:definition-->×3<!--n:definition--> 画素で
調べる。そこに、まだ通っていないスケルトンの画素が 1<!--n:count--> つも無ければ（画像の外の画素は
調べない）、行き止まりである。

```python
# source: afm_nanofiber_analyzer/skeletonizer.py::Skeletonizer.track_branches
# 今いる画素の周りの三×三画素に、mask の画素があるか
def touches(mask: np.ndarray, row: int, col: int) -> bool:
    return bool(mask[max(0, row - 1): row + 2, max(0, col - 1): col + 2].any())
# 出発点は get_close_eps が選んだ端点（x が行番号、y が列番号）
starts_x, starts_y = self._coor_close_eps
bl = self.branch_length
for start_x, start_y in zip(starts_x, starts_y):
    # 画像の端の近くにある端点は調べない
    if not (bl <= start_x <= height - bl and bl <= start_y <= width - bl):
        continue
    x, y = int(start_x), int(start_y)
    xtrack = [x]
    ytrack = [y]
    # もう通った画素の記録は、端点ごとに別々に持つ
    visited = {(x, y)}
    # 最大 branch_length 歩たどる
    for _ in range(bl):
        # まだ通っていない、隣のスケルトンの画素
        next_pixels = [
            (x + dx, y + dy)
            for dx in (-1, 0, 1) for dy in (-1, 0, 1)
            if (dx, dy) != (0, 0)
            and 0 <= x + dx < height and 0 <= y + dy < width
            and skeleton[x + dx, y + dy]
            and (x + dx, y + dy) not in visited
        ]
        # 行き止まり：刈る
        if not next_pixels:
            branches_coor_x += xtrack
            branches_coor_y += ytrack
            break
        # 低い分岐点に接した：刈る
        if touches(image_low_bps, x, y):
            branches_coor_x += xtrack
            branches_coor_y += ytrack
            break
        # 高い分岐点に接した：残す
        if touches(image_high_bps, x, y):
            break
        # 次の画素へ進む（候補が複数あれば、最初のもの）
        x, y = next_pixels[0]
        visited.add((x, y))
        xtrack.append(x)
        ytrack.append(y)
```

「もう通った画素」の記録は端点ごとに別々に持つ。そのため、どの端点から調べても
結果は同じである。

画像の端の近くにある端点は調べない。調べないのは、上端と左端からは `branch_length` 本、
下端と右端からは `branch_length` − 1<!--n:offset in a count derived from the condition--> 本の行や列の中にある端点である
（行についてのコードの条件 `bl <= start_x <= height - bl` による。列も同じ形の条件で決まる）。端の近くで終わる枝は、画像の
外へ抜けていく繊維であることがあり、それを刈るべき短い枝と取り違えないためである。

`prune_branches` は、刈ると決めた枝の画素をスケルトンから引く。

```python
# source: afm_nanofiber_analyzer/skeletonizer.py::Skeletonizer.prune_branches
# track_branches が刈ると決めた画素の地図
branches_image = self.calc_branches_image(init_skeleton_image)
# それをスケルトンから引く
return init_skeleton_image - branches_image
```

枝を刈った後のスケルトンは、`Skeletonizer.__call__` が `skimage.morphology.skeletonize` で
もう一度細線化し、刈った跡を幅 1<!--n:definition--> 画素に整える。`skimage.morphology.skeletonize` は、
2<!--n:definition--> 次元の画像では既定で、Zhang と Suen の細線化（1984<!--n:citation-->、*Comm. ACM* 27<!--n:citation-->(3<!--n:citation-->), 236–239<!--n:citation-->）を
もとに scikit-image が一覧表で実装したものである。画素を消す規則は、論文の条件と同じではない。手を加えた場所以外もすでに幅 1<!--n:definition--> 画素
だが、まったく変わらないとは限らない。`skimage.morphology.thin` が残した画素のうち、
線の角に付いていて、取り除いても線のつながりが変わらない画素を、
`skimage.morphology.skeletonize` は消すことがあるからである。そのため、刈った場所から
離れたところでも、そうした画素が消えることがある。§3.4 でも同じ使い方をする。ただし、太いマスクに
かけると `skimage.morphology.thin` と結果が違うことがあるので、最初のスケルトンは
必ず `skimage.morphology.thin` で作る（§3.1）。

### 3.4 偽物の輪（ループ）をつぶす

二値マスクに穴があると、つながり方を保つ細線化（§3.2）は、穴を囲む二重の経路を
残し、その輪の上に分岐点を作る。後の処理はスケルトンを分岐点で切り、切れた断片を
1<!--n:count--> 本ずつ別の繊維としてたどる（§4.1）。そのため、穴のある 1<!--n:count--> 本の繊維は、輪の手前、輪の
両側の 2<!--n:count--> 本の経路、輪の先に分かれる。1<!--n:count--> 本の繊維が何本もの短い繊維として数えられ、輪の
区間の長さは二度数えられる（図 21<!--n:label-->）。これを避けるため、`collapse_skeleton_loops` は、
こうしてスケルトンに**ぐるりと囲まれた**背景の領域を探し、塗りつぶす。

![輪があると繊維がいくつにも分かれる](images/skeleton_loop_split.ja.png)

図 21<!--n:label-->: `testdata/NDTOC250306.000.txt` の、繊維 1<!--n:count--> 本の部分。既定の
設定で背景補正と二値化をし、そのマスクを実際の `Skeletonizer` で細線化した。上の段の左の
2<!--n:count--> 枚は、背景補正後の高さと二値化のマスクを、何も重ねずに描いたものである。マスクには
繊維の中に穴があり、高さ画像では、その場所は周りの繊維より低いくぼみには見えない。
a: `max_loop_area` = 0<!--n:example--> にして輪を残すと、スケルトン（青）は穴を囲む二重の経路になり、
輪の両端に分岐点（黒枠）が 2<!--n:count--> つできる。b: a のスケルトンを §4.1 と同じく
`imp_tools.remove_bp` と `imp_tools.remove_Lcorner` で分岐点のところで切り、`imp_tools.tracking`
でたどると、この範囲では別々の繊維 4<!--n:count--> 本になる（1<!--n:count--> 色が 1<!--n:count--> 本。マゼンタはこのとき消えた
画素）。輪の両側の 2<!--n:count--> 本は、同じ繊維の同じ区間である。c: 既定の設定では輪がつぶされ、この
範囲では分岐点の無い 1<!--n:count--> 本の線、繊維 1<!--n:count--> 本になる。a〜c は灰色の高さの上に描き、緑の線は
マスクの縁である。（作図: `scripts/make_doc_figures.py`。）

スケルトンは斜めも含めて（8<!--n:definition--> 連結で）つながっているので、背景のほうは上下左右
だけで（4<!--n:literal in the quoted code--> 連結で）つながったかたまりに分ける。背景も斜めでつながるとすると、
スケルトンが斜めに 1<!--n:count--> 歩進むところで、線の内側と外側の背景が角で触れてつながって
しまい、輪の内側を外側と区別できないからである。こうして分けたかたまりのうち、
囲む長方形が画像の端に触れていないものが、本当の穴である。面積が `max_loop_area`
（既定 100<!--c:afm_nanofiber_analyzer/pipeline.py::ProcParams.max_loop_area--> 画素）以下の穴を塗りつぶしてから細線化し直し、二重の経路を
1<!--n:count--> 本の線に戻す。ここで細線化し直す線は、§3.3 の最後にすでに
`skimage.morphology.skeletonize` を通っていて、この細線化で消せる画素はもう残っていない。そのため、
塗りつぶした場所から離れたスケルトンの画素は、同じ位置に残る。キンクや端点の
ように画素の位置で決まる点も、そうした場所では変わらない。

![背景を上下左右だけでつなぐ理由](images/skeleton_loop_connectivity.ja.png)

図 22<!--n:label-->: 斜めの段だけでできたひし形の輪（青）のまわりの背景を、2<!--n:count--> 通りに分けたもの。
a: 上下左右だけでつなぐと（4<!--n:definition--> 連結。`collapse_skeleton_loops` の分け方）、輪の内側
（水色）は外側（灰色）と別のかたまりになる。b: 斜めもつなぐと（8<!--n:definition--> 連結）、黒い枠の
2<!--n:count--> 画素のように、内側の画素と外側の画素が、2<!--n:count--> つのスケルトンの画素の間で角どうし触れる
所を通って、内側と外側が 1<!--n:count--> つのかたまりになる。（作図: `scripts/make_doc_figures.py`。
`collapse_skeleton_loops` と同じ OpenCV のラベル付けで、つなぎ方だけを変えて描く。）

この処理で、間の隙間が背景に近い高さまで下がる別々の繊維 2<!--n:count--> 本がくっついて
しまわないように、**高さのチェック**を入れている。マスクの穴は、基板の高さの画素だけでできるとは限らない。基板から
十分高くても、局所のしきい値（§2.1）で周りの重み付き平均より低かった画素は
マスクから落ちるので、繊維の本体の中や交差の中にも穴ができる。そうしたループの
アーティファクトは、囲まれた内側も高いままである（同梱のスキャンでの値は
[個別データでの評価](validation.ja.md) §3.3）。そこで、内側の高さの中央値が、周りの
尾根（スケルトン）の高さの中央値の `DEFAULT_LOOP_HEIGHT_RATIO` = 0.3<!--c:afm_nanofiber_analyzer/skeletonizer.py::DEFAULT_LOOP_HEIGHT_RATIO--> 倍以上の
ときだけ塗りつぶす。間違って塗りつぶすと 2<!--n:count--> 本がくっつき、その間の溝の真ん中に、
実在しない経路ができてしまう。

ただし、このチェックが止めるのは、内側が背景に近い高さの囲みだけである。別々の
繊維 2<!--n:count--> 本が 2<!--n:count--> か所で触れて細長い隙間を囲む場合、塗りつぶしの対象になるほど小さな
隙間では、2<!--n:count--> 本の斜面が重なるので内側も高く、このチェックでは止まらない。合成画像で
そうした隙間を作ると、対象になった隙間はすべて塗りつぶされ、2<!--n:count--> 本は 1<!--n:count--> 本の線に
まとめられた。隙間がもっと広いと囲みが `max_loop_area` を超え、2<!--n:count--> 本のまま残った
（[個別データでの評価](validation.ja.md) §3.4）。同梱のスキャンにそうした隙間があるかどうかは、同 §3.3 に記した。

![つぶされる輪と残る輪](images/skeleton_loop_collapse.ja.png)

図 23<!--n:label-->: `collapse_skeleton_loops` に渡すスケルトン（上の段）と、その結果（下の段）。合成の
高さ画像 3<!--n:count--> つを、既定の設定の `Skeletonizer` に通した。緑はマスクの縁、青はスケルトン、
水色は調べる対象になった囲み（`max_loop_area` = 100<!--c:afm_nanofiber_analyzer/pipeline.py::ProcParams.max_loop_area--> 画素以下で、画像の端に触れない
もの）、黄はその比較に使うまわりの尾根（`ring`）である。枠の中に、比べる 2<!--n:count--> つの中央値と
その比を示す。A: 1<!--n:count--> 本の太い繊維のマスクに、局所のしきい値で落ちた画素の代わりに穴を
開けたもの。穴は繊維の頂上に開けてあり、スケルトンはその両脇の斜面を回るので、まわりの
尾根の高さの中央値は、内側より低い。内側は高いままなので塗りつぶされ、二重の経路は 1<!--n:count--> 本の線に戻る。B: 細い繊維
（断面の標準偏差 0.8<!--n:example--> 画素）2<!--n:count--> 本が 2<!--n:count--> か所で交差して囲む領域。内側は背景に近く、比が
`DEFAULT_LOOP_HEIGHT_RATIO` = 0.3<!--c:afm_nanofiber_analyzer/skeletonizer.py::DEFAULT_LOOP_HEIGHT_RATIO--> より小さいので塗りつぶさない。C: 2<!--n:count--> 本の繊維が分かれて
また合わさり、間に細い隙間を囲むもの。2<!--n:count--> 本の斜面が重なるので内側も高く、比が
0.3<!--c:afm_nanofiber_analyzer/skeletonizer.py::DEFAULT_LOOP_HEIGHT_RATIO--> 以上になって塗りつぶされ、2<!--n:count--> 本は隙間の中を通る 1<!--n:count--> 本の線にまとめられる。上で述べた
とおり、高さのチェックはこの場合を止めない。（作図: `scripts/make_doc_figures.py`。）

コードでは、周りの尾根（`ring`）を、穴を 5<!--n:literal in the quoted code-->×5<!--n:literal in the quoted code--> で膨らませた範囲に入るスケルトンの
画素とする。比べる 2<!--n:count--> つの高さは、どちらも中央値である。

```python
# source: afm_nanofiber_analyzer/skeletonizer.py::collapse_skeleton_loops
# スケルトンでない画素を、上下左右だけでつながったかたまりに分ける
# connectedComponentsWithStats は、つながった画素に番号を付け、番号の数（値が零の画素、ここではスケルトンにも番号が一つ付き、数に入る）、画素ごとの番号、番号ごとの表（囲む長方形の左端・上端・幅・高さと画素数）、重心を返す
inv = (skel == 0).astype(np.uint8)
n_labels, labels, stats, _ = cv2.connectedComponentsWithStats(
    inv, connectivity=4
)
height, width = skel.shape
fill_labels = []
for i in range(1, n_labels):
    # 囲む長方形と面積
    x, y, cw, ch, area = stats[i]
    # 面積が max_loop_area を超えるもの、長方形が画像の端に触れるものは、調べない
    if not (area <= max_loop_area and x > 0 and y > 0
            and x + cw < width and y + ch < height):
        continue
    # 高さのチェック
    if calibrated_image is not None:
        # 穴の周りの小さな範囲を切り出す
        x0, y0 = max(0, x - 2), max(0, y - 2)
        x1, y1 = min(width, x + cw + 2), min(height, y + ch + 2)
        hole_local = labels[y0:y1, x0:x1] == i
        # 周りの尾根：穴を膨らませた範囲に入るスケルトンの画素。dilate は、5×5 の窓の中に穴の画素が一つでもあれば真にする
        dilated = cv2.dilate(
            hole_local.astype(np.uint8), np.ones((5, 5), np.uint8)
        )
        ring = (dilated > 0) & ~hole_local & (skel[y0:y1, x0:x1] > 0)
        cal_local = calibrated_image[y0:y1, x0:x1]
        if ring.any():
            # 内側の高さの中央値と、周りの尾根の高さの中央値
            interior_h = float(np.median(cal_local[hole_local]))
            ridge_h = float(np.median(cal_local[ring]))
            # 内側が尾根の高さの min_height_ratio 倍より低ければ、塗りつぶさない
            if interior_h < min_height_ratio * ridge_h:
                continue
    fill_labels.append(i)
if not fill_labels:
    return skel
# 選んだ穴を塗りつぶし、細線化し直して、二重の経路を一本の線に戻す
# np.isin で選んだ番号の画素を真にし、skeletonize で細線化する（§3.3）
filled = (skel > 0) | np.isin(labels, fill_labels)
return skeletonize(filled).astype(np.uint8)
```

コードの `min_height_ratio` は `collapse_skeleton_loops` の引数で、既定は
`DEFAULT_LOOP_HEIGHT_RATIO` である。`Skeletonizer.__call__` はこの引数を渡さないので、
いつもこの既定値が使われる。

### 3.5 短いとげ（スパー）を刈る

`prune_short_spurs` は、片方が行き止まりの端点で、もう片方が分岐点につながって
いる、長さ `spur_length`（既定 12<!--c:afm_nanofiber_analyzer/pipeline.py::ProcParams.spur_length--> px）以下の短いとげ（スパー）を取り除く。

§3.3 と違って高さを使わず、**形（長さ）だけで判断する**。ここが肝心な点である。
繊維の本体から生えたとげの根もとの分岐点は、繊維の上にあるので繊維とほぼ同じ高さに
ある。§3.3 のとおり、分岐点の高さで交差と見分けられるかどうかは繊維の高さによるので、
1<!--n:count--> つの高さのしきい値で、どの画像でもとげと交差を見分けられるとは限らない。しかし
長さの上限なら、繊維の高さによらず見分けられる。本物の繊維の枝が
そこまで短いことはめったにないからである（ただし、12<!--c:afm_nanofiber_analyzer/pipeline.py::ProcParams.spur_length--> px が何 nm にあたるかは
サンプリング間隔（nm/px）で変わる。§5）。

届く範囲に分岐点が無い、ぽつんと離れた短い切れ端は、ここでは扱わない。そうした
切れ端は、§3.3 の条件に当たれば刈られ、面積が `min_area` より小さければ §3.7 で
取り除かれる。

端点が画像の端から `border_margin` = 2<!--c:afm_nanofiber_analyzer/skeletonizer.py::prune_short_spurs(border_margin)--> px 以内にある枝は、決して刈らない。§3.3 と
同じく、端で終わる枝は、画像の外へ続く繊維であることがあるからである。たとえば、
2<!--n:count--> 本の繊維が画像の端のすぐ手前で触れ合うと、そこに本物の合流点ができ、端までの
短い枝が残る。この枝を刈ると合流点が無くなり、残った 2<!--n:count--> 本の線が 1<!--n:count--> 本の線として
つながってしまう。

端からの幅は、§3.3 の `branch_length`（既定 12<!--c:afm_nanofiber_analyzer/pipeline.py::ProcParams.branch_length--> px）より狭い。この幅が狭いほど、端の
すぐそばの短いとげも刈られ、広いほど、端へ向かう短い枝が残る。2<!--n:count--> つの幅は別々に決めた
値で、違う値であることに根拠は無い。互いの幅にそろえて比べても、テスト入力で変わったのは、端に沿った
帯の中の数十画素以下であった（[個別データでの評価](validation.ja.md) §3.5）。

端点からたどっていき、次のどれかで止まる。

- **合流点に着いた**: たどってきた枝を刈る（合流点そのものは残す）。合流点とは、
  分岐点のうち、今もスケルトン上の隣の画素を 3<!--n:literal in the quoted code--> つ以上持つものである
  （`_junction_degree`）。下で説明するように、この処理は画像全体を何回も繰り返し調べる。
  分岐点の地図は 1<!--n:count--> 回の繰り返しの最初に作るので、同じ回の中で隣のとげを刈ると、
  隣の画素が 2<!--n:count--> つに減った分岐点が地図に残る。そのため、そのつど数え直す。
- **合流点でない場所で道が 2<!--n:count--> つ以上に分かれた、または行き止まりになった**: 刈らない。
- **`spur_length` を超えて歩いた**: 刈らない。

![短いとげを刈る](images/skeleton_spur_pruning.ja.png)

図 24<!--n:label-->: 画像全体を横切る繊維に 3<!--n:count--> 本の枝が付いた合成のマスク（灰色）と、その
細線化（青）。枠が画像の端である。a: 端点から合流点へ向かう探索。左の短いとげは
`spur_length`（既定 12<!--c:afm_nanofiber_analyzer/pipeline.py::ProcParams.spur_length--> px）以下で合流点に着くので刈る（マゼンタ）。中央の枝は
`spur_length` を超えても合流点に着かないので残す。右下の枝は、端点が画像の端から
`border_margin` = 2<!--c:afm_nanofiber_analyzer/skeletonizer.py::prune_short_spurs(border_margin)--> px 以内にあるので、たどらずに残す（横の繊維の左右の端点も同じ）。
b: `prune_short_spurs` の結果。マゼンタの枠が刈った画素である。この処理は高さを使わない
ので、高さ画像ではなくマスクを示す。（作図: `scripts/make_doc_figures.py`。実際の
`thin_ignoring_image_border` と `prune_short_spurs` で描く。）

とげが 1<!--n:count--> 本も取り除かれなくなるまで、画像全体についてこれを繰り返す。

```python
# source: afm_nanofiber_analyzer/skeletonizer.py::prune_short_spurs
# 刈るとげが無くなるまで、画像全体をくり返し調べる
while True:
    # 分岐点の地図は、各回の最初に作る
    bp = imp_tools.branchedPoints(skel).astype(bool)
    if not bp.any():
        return skel
    ep_mask = imp_tools.endPoints(skel).astype(bool) & (skel > 0)
    removed = False
    for sy, sx in zip(*np.where(ep_mask)):
        # 画像の端から border_margin 以内の端点は調べない
        if (sy < border_margin or sx < border_margin
                or sy >= height - border_margin
                or sx >= width - border_margin):
            continue
        path = [(int(sy), int(sx))]
        cy, cx = int(sy), int(sx)
        # max_length（spur_length）を超えて歩いたら止まる（刈らない）
        while len(path) <= max_length:
            candidates = []
            hit_junction = False
            for dy in (-1, 0, 1):
                for dx in (-1, 0, 1):
                    if dy == 0 and dx == 0:
                        continue
                    ny, nx = cy + dy, cx + dx
                    if not (0 <= ny < height and 0 <= nx < width):
                        continue
                    # スケルトンでない画素と、もう通った画素は見ない
                    if not skel[ny, nx] or (ny, nx) in path:
                        continue
                    # 隣の画素を今も三つ以上持つ分岐点なら、合流点に着いた
                    if bp[ny, nx] and _junction_degree(skel, ny, nx) >= 3:
                        hit_junction = True
                    else:
                        candidates.append((ny, nx))
            # 合流点に着いた：たどってきた枝を刈る（合流点は残す）
            if hit_junction:
                for py, px in path:
                    skel[py, px] = 0
                removed = True
                break
            # 道が分かれたか、行き止まりになった：刈らない
            if len(candidates) != 1:
                break
            cy, cx = candidates[0]
            path.append((cy, cx))
    # この回に一本も刈らなければ終わる
    if not removed:
        return skel
```

### 3.6 線の端の釣り針形の曲がり（フック）を切り取る

`prune_terminal_hooks` は、§3.3〜§3.5 の 3<!--n:count--> つの処理（枝刈り・ループつぶし・とげ刈り）の
どれでも見つけられない欠陥を扱う。二値化で、繊維の先端にある低く広がった「裾」までマスクに入ってしまうと、
細線化はその中心軸を裾のほうへたどり、裾の縁に沿って回り込む。その結果、
**分岐点の無い釣り針のような曲がり（フック）**が線の端に残る。枝刈りには分岐点が、
とげの除去には合流点が、ループつぶしには閉じた穴が必要だが、フックはそのどれも
持たない。

![繊維の先端の裾がつくるフックと、その切除](images/terminal_hook.ja.png)

図 25<!--n:label-->: 先端の右斜め上に、低く広がった裾（ぼんやりした丸い山）がある繊維の合成高さ画像（画像全体を表示。青線が画像の
端）。左から、高さとマスクの縁、細線化した結果、
`prune_terminal_hooks` をかけた結果。緑線はマスクの縁、赤はスケルトンである。この図の
マスクは、裾まで含むように低い高さで切って作った（実際の二値化は §2 のしきい値で
行う）。細線化の線は、先端で裾の中へ曲がり込む。`prune_terminal_hooks` は、その
曲がり込んだ部分のうち、高さが本体の高さの半分より低い画素だけを取り除く。右の図で
線の端に斜めに 1<!--n:count--> 画素残っているのは、繊維の先端の高い部分にある画素で、高さが本体の
半分を超えるので切り取りがそこで止まった。（作図:
`scripts/make_doc_figures.py`。実際の `thin_ignoring_image_border` と
`prune_terminal_hooks` で描く。）

フックは、端点の近くで線の向きが折り返していることで見つける。端から
`DEFAULT_HOOK_LENGTH` = 12<!--c:afm_nanofiber_analyzer/skeletonizer.py::DEFAULT_HOOK_LENGTH--> px 以内で、線が折り返す点（折り返し点）の内角が
`DEFAULT_HOOK_APEX_ANGLE_DEG` = 120<!--c:afm_nanofiber_analyzer/skeletonizer.py::DEFAULT_HOOK_APEX_ANGLE_DEG--> 度より小さくなる場合である（この内角の測り方は、この節の
後半で説明する）。切り取るのは、背景補正後の
高さが、隣に続く繊維本体の高さの中央値の `DEFAULT_HOOK_HEIGHT_RATIO` = 0.5<!--c:afm_nanofiber_analyzer/skeletonizer.py::DEFAULT_HOOK_HEIGHT_RATIO--> 倍より
低くなっている画素だけである。したがって、折れ曲がっていても高さが本体のこの
割合以上ある端は切られない。

この 120<!--c:afm_nanofiber_analyzer/skeletonizer.py::DEFAULT_HOOK_APEX_ANGLE_DEG--> 度は、画素の点どうしを結んだベクトルのなす角である（測り方はこの節の
後半で説明する）。一方、キンクの判定（§4.3）は、中心線の向きの変わり方（超過回転）が
180<!--n:definition--> 度 − `kinkangle_deg` 以上かどうかで決まる（`kinkangle_deg` の既定値は 150<!--c:afm_nanofiber_analyzer/pipeline.py::ProcParams.kinkangle_deg--> 度なので、
既定では 30<!--c:afm_nanofiber_analyzer/pipeline.py::ProcParams.kinkangle_deg|180 - v--> 度以上）。測り方が違うので、2<!--n:count--> つの
角度を大小で直接比べることはできない。ただ、内角が 120<!--c:afm_nanofiber_analyzer/skeletonizer.py::DEFAULT_HOOK_APEX_ANGLE_DEG--> 度より小さく折り返すなら、
向きは 60<!--x:180 - 120--> 度より大きく変わるので、キンクと判定されうる鋭さではある。それでもこの
処理が本物のキンクを消さないのは、どこまで切るかを角度ではなく高さで決めているから
である。切り取るのは、端点から続いていて本体の高さの半分より低い画素だけで、半分
以上の高さの画素に当たったところで止まる。そのため、端の近くで鋭く折れていても、
折れから端点までの部分が繊維本体の高さを保っていれば、その部分は残る。

また、折り返し点が見つからない端は調べるだけで何も切らない。切り取る量も、
見つかったいちばん奥の折り返し点までに限られる。そのため、まっすぐなまま
薄れていく端が短くされることはない。

マスクが裾を含んでいる以上、フックはそのマスクの中心軸としては正しく、白黒の
形だけでは見分けられない。見分けるには高さの情報が要る。そこでこの処理は、
「繊維をたどる線は高さの尾根の上になければならない」という考えで、尾根から外れて
低くなった画素だけを切り取る。

![フックの折り返し点の見つけ方と、切り取る範囲](images/skeleton_hook_apex.ja.png)

図 26<!--n:label-->: `prune_terminal_hooks` が図 25<!--n:label--> のフックを切り取る手順。各パネルの題の最後の行は、`prune_terminal_hooks` の中でそのパネルの値を
作るコードであり、図の量にあたる変数と定数の名前は凡例の下に書いた。a: 端点からたどった道
（図 25<!--n:label--> の先端を拡大。灰色が高さ、青がスケルトン）。折り返し点（黒の枠）での内角は、
6<!--c:afm_nanofiber_analyzer/skeletonizer.py::_HOOK_DIRECTION_WINDOW--> 歩先の点へ向かうベクトルと、端点へ戻るベクトルのなす角である。緑の枠が本体の
画素、マゼンタの枠が取り除いた画素である。b: 各歩 $j$ での内角。内角が
120<!--c:afm_nanofiber_analyzer/skeletonizer.py::DEFAULT_HOOK_APEX_ANGLE_DEG--> 度より小さい歩のうち、いちばん奥のものが折り返し点になる。c: 道の各画素の
高さ。本体の画素の高さの中央値の半分を上限とし、端点から順に、上限より低いあいだだけ
画素を取り除く（マゼンタ）。切り取りは、高さが上限を超える最初の画素で止まる。（作図:
`scripts/make_doc_figures.py`。取り除く画素が、実際の `prune_terminal_hooks` が取り除く画素と
一致することを確かめる。）

コードでは、各端点から線を最大 30<!--x:12 + 6 + 12--> px たどる（`_walk_from_endpoint`）。内訳は、
折り返し点を探す端から 12<!--c:afm_nanofiber_analyzer/skeletonizer.py::DEFAULT_HOOK_LENGTH--> px、その点の 6<!--c:afm_nanofiber_analyzer/skeletonizer.py::_HOOK_DIRECTION_WINDOW--> 歩先の向きを見る分、本体の高さを
測る 12<!--c:afm_nanofiber_analyzer/skeletonizer.py::_HOOK_BODY_WINDOW--> 画素である。たどった
経路の $j$ 番目の点（$j \le 12$）での折り返しの角度は、6<!--c:afm_nanofiber_analyzer/skeletonizer.py::_HOOK_DIRECTION_WINDOW--> 歩先の点（$j + 6$）へ向かう
ベクトルと、端点へ戻るベクトルとのなす角である。この角度が 120<!--c:afm_nanofiber_analyzer/skeletonizer.py::DEFAULT_HOOK_APEX_ANGLE_DEG--> 度より小さく
なる $j$ のうち、いちばん奥のものを折り返し点とする。本体の高さは、折り返し点より先の
12<!--c:afm_nanofiber_analyzer/skeletonizer.py::_HOOK_BODY_WINDOW--> 画素の高さの中央値である（4<!--n:literal in the quoted code--> 画素以上必要）。端点から順に、高さがその半分
より低いあいだだけ画素を取り除く。ただし折り返し点とそれより先は取り除かない。

```python
# source: afm_nanofiber_analyzer/skeletonizer.py::DEFAULT_HOOK_LENGTH, DEFAULT_HOOK_APEX_ANGLE_DEG, DEFAULT_HOOK_HEIGHT_RATIO, _HOOK_DIRECTION_WINDOW, _HOOK_BODY_WINDOW
DEFAULT_HOOK_LENGTH = 12
DEFAULT_HOOK_APEX_ANGLE_DEG = 120.0
DEFAULT_HOOK_HEIGHT_RATIO = 0.5
_HOOK_DIRECTION_WINDOW = 6
_HOOK_BODY_WINDOW = 12
```

```python
# source: afm_nanofiber_analyzer/skeletonizer.py::prune_terminal_hooks
# 端点の地図と、たどる長さの上限（折り返し点を探す長さ、向きを見る歩数、本体の画素数の和）
ep_mask = imp_tools.endPoints(skel).astype(bool) & (skel > 0)
walk_cap = max_hook_length + _HOOK_DIRECTION_WINDOW + _HOOK_BODY_WINDOW
# 端点を一つずつ調べる
for sy, sx in zip(*np.where(ep_mask)):
    # 省略：画像の端の近くの端点と、前の切り取りで消えた端点は飛ばす
    ...
    # 端点から一本道を最大 walk_cap 画素たどる
    path = _walk_from_endpoint(skel, int(sy), int(sx), walk_cap)
    n = len(path)
    py = np.array([p[0] for p in path], dtype=float)
    px = np.array([p[1] for p in path], dtype=float)
    # 折り返し点を探す：端から max_hook_length 以内で、内角が上限より小さい点のうち、いちばん奥のもの
    apex = -1
    for j in range(1, min(max_hook_length, n - _HOOK_DIRECTION_WINDOW - 1) + 1):
        # 本体へ向かうベクトル（_HOOK_DIRECTION_WINDOW 歩先の点へ）
        body_y = py[j + _HOOK_DIRECTION_WINDOW] - py[j]
        body_x = px[j + _HOOK_DIRECTION_WINDOW] - px[j]
        # 端点へ戻るベクトル
        end_y = py[0] - py[j]
        end_x = px[0] - px[j]
        norm_body = float(np.hypot(body_y, body_x))
        norm_end = float(np.hypot(end_y, end_x))
        if norm_body == 0.0 or norm_end == 0.0:
            continue
        # 二つのベクトルのなす角（内角）
        cos_apex = (body_y * end_y + body_x * end_x) / (norm_body * norm_end)
        angle = float(np.degrees(np.arccos(np.clip(cos_apex, -1.0, 1.0))))
        if angle < max_apex_angle_deg:
            apex = j
    # 折り返し点が無い端は切らない
    if apex < 0:
        continue
    # 本体の画素：折り返し点より先の画素
    body_px = path[apex + 1: apex + 1 + _HOOK_BODY_WINDOW]
    # 本体の画素が少なすぎれば切らない
    if len(body_px) < 4:
        continue
    # 本体の高さ：それらの画素の高さの中央値
    body_median = float(np.median(
        [calibrated_image[p] for p in body_px]
    ))
    # 切る高さの上限：本体の高さの max_height_ratio 倍
    threshold = max_height_ratio * body_median
    # 本体の高さが正でなければ切らない
    if threshold <= 0.0:
        continue
    # 端点から順に、上限より低い画素を数える（折り返し点の手前まで）
    run = 0
    while run < apex and calibrated_image[path[run]] < threshold:
        run += 1
    # それらの画素を取り除く
    for i in range(run):
        skel[path[i]] = 0
```

コードの `max_hook_length`・`max_apex_angle_deg`・`max_height_ratio` は `prune_terminal_hooks` の
引数で、既定はそれぞれ `DEFAULT_HOOK_LENGTH`・`DEFAULT_HOOK_APEX_ANGLE_DEG`・
`DEFAULT_HOOK_HEIGHT_RATIO` である。`Skeletonizer.__call__` はこれらの引数を渡さないので、
いつもこの既定値が使われる。

フックを切り取ると、そのフックで終わる枝が短くなる。その枝が合流点に届いていて、
長さが `spur_length` 以下になった場合、それは §3.5 の時点でその長さだったなら
§3.5 が刈っていたとげである。そこで `Skeletonizer.__call__` は、この処理の後に
`prune_short_spurs` をもう一度実行する。

### 3.7 小さなかたまりと輪を取り除く

`remove_small_and_ring` は、`min_area`（既定 10<!--c:afm_nanofiber_analyzer/pipeline.py::ProcParams.min_area--> 画素）より小さいかたまりと、
**端点を 1<!--n:count--> つも持たない**かたまりを取り除く。端点の無いかたまりは閉じた輪であり、
端から端へたどる繊維の追跡ではたどれない。そのため、本当に輪の形をした繊維も
ここで取り除かれる。網目の 1<!--n:count--> つの目を囲んで閉じた、何本もの繊維の区間も、スケルトンの
ほかの部分が 1<!--n:count--> つもつながっていなければ、同じように取り除かれる。テスト用のスキャンで
取り除かれた輪は [個別データでの評価](validation.ja.md) §3.7 にある。

![小さなかたまりと輪を取り除く](images/skeleton_small_and_ring.ja.png)

図 27<!--n:label-->: 細線化した合成のかたまり 4<!--n:count--> つ（a）と、`remove_small_and_ring` の結果（b）。
オレンジの枠が端点（`imp_tools.endPoints`）、マゼンタの枠が取り除いた画素である。左下の
切れ端は `min_area`（既定 10<!--c:afm_nanofiber_analyzer/pipeline.py::ProcParams.min_area--> 画素）より小さいので、中央の閉じた輪は端点を 1<!--n:count--> つも
持たないので取り除かれる。右の輪は、輪の部分は閉じていても尾の先に端点があるので残る。
尾は `spur_length` より長いので、この処理の前に走る §3.5 の短い枝の刈り込みでは残る。
上の直線は、端点があり、画素数も `min_area` 以上なので残る。
（作図: `scripts/make_doc_figures.py`。実際の `thin_ignoring_image_border` と
`Skeletonizer.remove_small_and_ring` で描き、マスクを高さとして与えた `Skeletonizer`
全体が同じスケルトンを残すことを確かめる。）

```python
# source: afm_nanofiber_analyzer/skeletonizer.py::Skeletonizer.remove_small_and_ring
returned_image = np.copy(skeleton_image)
# スケルトンをつながったかたまりに分ける
# connectedComponentsWithStats は、斜めの隣も含めてつながった画素に番号を付け（既定）、番号の数（背景にも番号が一つ付き、数に入る）、画素ごとの番号、番号ごとの表（囲む長方形の左端・上端・幅・高さと画素数）、重心を返す
nLabels, label_Images, data, center = cv2.connectedComponentsWithStats(returned_image)
# 端点を一つも持たないかたまり（閉じた輪）。背景を除くすべての番号から、端点のある番号を除いた残り
ep = imp_tools.endPoints(returned_image)
ring_frac_label = np.setdiff1d(np.arange(1, nLabels), label_Images[ep > 0])
# 画素数が min_area より少ないかたまり
areas = np.array([data[i][4] for i in range(1, nLabels)])
small_labels = np.nonzero(areas < self.min_area)[0] + 1
# どちらかに当たるかたまりを取り除く。二つの番号の一覧を重複を除いて合わせ、np.isin は、画素の番号がその一覧のどれかなら真
remove_labels = np.union1d(small_labels, ring_frac_label)
if remove_labels.size > 0:
    returned_image[np.isin(label_Images, remove_labels)] = 0
return returned_image
```

### 3.8 端点と分岐点を見つける

`imp_tools.endPoints` と `imp_tools.branchedPoints` は、スケルトンの各画素の周りの
3<!--n:definition-->×3<!--n:definition--> 画素を、端点や分岐点の並び方のひな形と照らし合わせて分類する。できた `ep`（端点）と `bp`（分岐点）の地図は
バンドルに保存され、後の追跡や、`measure.isolated_fiber_flags` の孤立判定（その
繊維が交差や画像の端で切れずに、全長を測れているかの判定。繊維を 1<!--n:count--> 本ずつ計測して確かめる画面 GUI04 が使う）が使う。

ひな形は 3<!--n:definition-->×3<!--n:definition--> の表で、中央が調べる画素である。表の 1<!--n:definition--> はスケルトンの画素、0<!--n:definition--> は
背景でなければならないマス、2<!--n:definition--> はどちらでもよいマスを表す（`_to_cv2_hitmiss_kernel` が
OpenCV の形に直す）。

- **端点**: 中央の画素につながる画素が、一方の側にしか無い形である。真下にあり
  （その両斜めはあってもなくてもよい）、ほかは背景という形、斜め下に 1<!--n:count--> つだけある形、
  およびそれらを 90<!--n:definition--> 度ずつ回した形と、周りに 1<!--n:count--> つも画素の無い孤立した画素。
- **分岐点**: 線が 3<!--n:count--> 方向以上に分かれる形と、画素が 2<!--n:definition-->×2<!--n:definition--> に固まった形である。Y 字形と T 字形（それぞれ縦横の
  向きと斜めの向きを 90<!--n:definition--> 度ずつ回したもの）、十字形（縦横と斜め）、および 2<!--n:definition-->×2<!--n:definition--> の
  正方形のかたまり。

![端点と分岐点のひな形](images/skeleton_point_patterns.ja.png)

図 28<!--n:label-->: 上: `imp_tools.endPoints` と `imp_tools.branchedPoints` が照らし合わせる 3<!--n:definition-->×3<!--n:definition--> のひな形。下のコードの表の名前を
付けた。青が 1<!--n:definition-->（スケルトンの画素）、白が 0<!--n:definition-->（背景）、斜線が 2<!--n:definition-->（どちらでもよい）、
太枠が調べる画素である。「×4<!--n:count-->」の付いたひな形は、90<!--n:definition--> 度ずつ回した 4<!--n:count--> つの向きを
すべて使う。diagonal_tbranch は、右上から左下へまっすぐ通る斜めの線に、左上へ直角に
枝が出た形で、T 字を斜めに傾けたものである。下: 細線化した合成のスケルトンに `imp_tools.endPoints`（オレンジ）と
`imp_tools.branchedPoints`（緑）を当てはめた結果。左の交差は 1<!--n:count--> つの十字形にならず、
少しずれた 2<!--n:count--> つの分岐点として見つかる。（作図: `scripts/make_doc_figures.py`。ひな形は、
`_build_end_patterns` と `_build_branch_patterns` が作るカーネルから読み戻して描く。）

```python
# source: afm_nanofiber_analyzer/imp_tools.py::_build_branch_patterns, _build_end_patterns
# 分岐点のひな形：十字形（縦横と斜め）
vh_xbranch = np.array([[0, 1, 0], [1, 1, 1], [0, 1, 0]])
diagonal_xbranch = np.array([[1, 0, 1], [0, 1, 0], [1, 0, 1]])
# Y 字形（縦横と斜め）
vh_ybranch = np.array([[1, 0, 1], [0, 1, 0], [2, 1, 2]])
diagonal_ybranch = np.array([[0, 1, 2], [1, 1, 2], [2, 2, 1]])
# T 字形（縦横と斜め）
vh_tbranch = np.array([[0, 0, 0], [1, 1, 1], [0, 1, 0]])
diagonal_tbranch = np.array([[1, 0, 1], [0, 1, 0], [1, 0, 0]])
# 正方形のかたまり
square_branch = np.array([[2, 2, 2], [1, 1, 2], [1, 1, 2]])
patterns = []
# Y 字形と T 字形は、九十度ずつ回した四つの向きをすべて使う
for rot_time in range(4):
    for branch_pattern in [vh_ybranch, diagonal_ybranch, vh_tbranch, diagonal_tbranch]:
        patterns.append(_to_cv2_hitmiss_kernel(np.rot90(branch_pattern, k=rot_time)))
# 十字形と正方形は、回さずに使う
for branch_pattern in [vh_xbranch, diagonal_xbranch, square_branch]:
    patterns.append(_to_cv2_hitmiss_kernel(branch_pattern))
return patterns
...
# 端点のひな形：真下に続く形、斜め下に続く形、孤立した画素
endpoint1 = np.array([[0, 0, 0], [0, 1, 0], [2, 1, 2]])
endpoint2 = np.array([[0, 0, 0], [0, 1, 0], [0, 0, 1]])
endpoint_single = np.array([[0, 0, 0], [0, 1, 0], [0, 0, 0]])
patterns = []
# 孤立した画素のほかは、四つの向きをすべて使う
for rot_time in range(4):
    for end_pattern in [endpoint1, endpoint2]:
        patterns.append(_to_cv2_hitmiss_kernel(np.rot90(end_pattern, k=rot_time)))
patterns.append(_to_cv2_hitmiss_kernel(endpoint_single))
return patterns
```

下で説明する `_hitmiss_table` の表は、上のひな形を画素ごとに当てはめた結果を、近傍の
並びごとに前もって求めておくものである。表の各要素は、その並びに `cv2.morphologyEx` が返す値そのものなので、結果は
ひな形を直接当てたときと同じになる。

画素が一致するかどうかはその 3<!--n:definition-->×3<!--n:definition--> の近傍だけで決まり、近傍の並び方は
512<!--x:2 ** 9--> 通りある。そこで `_hitmiss_table` は、512<!--x:2 ** 9--> 通りの並びを、それぞれ幅 4<!--n:literal in the quoted code--> 列の枠に入れて横に並べ、
パターンと一度だけ照らし合わせて、どの並びが一致するかを表にする。各画素の近傍には、
画像と `_NEIGHBOURHOOD_WEIGHTS`（マス $(r, c)$ に重み $2^{3r+c}$ を与える）との相関で
番号を付け、画素はその番号で表から答えを読む。番号を付ける前に、スケルトンの外側を
背景の画素 1<!--n:literal in the quoted code--> つ分で囲む。そのため、画像の縁にある画素は、スキャンが
そこで終わっているものとして分類される。

```python
# source: afm_nanofiber_analyzer/imp_tools.py::_hitmiss_table, _NEIGHBOURHOOD_WEIGHTS, _hitmiss_union, branchedPoints, endPoints
# _hitmiss_table：近傍のすべての並びを、それぞれ三×三のマスに描く
codes = np.arange(512)
# 並びの番号を二進数にし、各ビットを三×三のマスに一つずつ置く（下の _NEIGHBOURHOOD_WEIGHTS と同じ番号の付け方。抜粋の後の段落）
tiles = ((codes[:, None] >> np.arange(9)) & 1).astype(np.uint8).reshape(512, 3, 3)
# 各並びを枠に入れて横に並べ、左に背景を一列足す（各並びが入る位置は、抜粋の後の段落）
cells = np.zeros((5, 512, 4), dtype=np.uint8)
cells[1:4, :, :3] = tiles.transpose(1, 0, 2)
canvas = np.pad(cells.reshape(5, 512 * 4), ((0, 0), (1, 0)))
# ひな形と一度だけ照らし合わせる。morphologyEx の MORPH_HITMISS はヒット・オア・ミス変換で、三×三の近傍が、ひな形の「どちらでもよい」所を除いて一致する画素を真にする
hits = np.zeros_like(canvas)
for p in patterns:
    hits |= cv2.morphologyEx(canvas, cv2.MORPH_HITMISS, p)
# 各並びの中央の画素の結果が、表になる。ひな形は三×三なので、中央に置くとその並びだけを覆い、枠の背景は結果に入らない
return (hits[2, 2::4] > 0).astype(np.uint8)
...
# 近傍の各マスに付ける重み
_NEIGHBOURHOOD_WEIGHTS = (1 << np.arange(9)).reshape(3, 3).astype(np.float32)
...
# _hitmiss_union：スケルトンの外側を背景の画素で囲む（画像の縁ではスキャンが終わっているとみなす）
padded = np.pad(skel, pad_width=1, mode='constant', constant_values=0).astype(np.uint8)
foreground = (padded != 0).astype(np.float32)
# 各画素の近傍に番号を付ける。近傍の各画素の値に、同じ位置の重みを掛けて足す（-1 は、出力を入力と同じ型にする指定）
codes = cv2.filter2D(foreground, -1, _NEIGHBOURHOOD_WEIGHTS)[1:-1, 1:-1]
# その番号で表から結果を読む（np.ascontiguousarray は配列をメモリ上に連続して並べ直すだけで、値は変えない）
return np.ascontiguousarray(table[codes.astype(np.uint16)])
...
# branchedPoints：分岐点のひな形で分類する
return _hitmiss_union(skel, _BRANCH_PATTERNS)
...
# endPoints：端点のひな形で分類する
return _hitmiss_union(skel, _END_PATTERNS)
```

`_hitmiss_table` は、番号 $i$ の並びのマス $(r, c)$ に、$i$ を二進数で書いたときのビット $3r+c$ を
置く。これは `_NEIGHBOURHOOD_WEIGHTS` の重み $2^{3r+c}$ と同じ番号の付け方なので、表の $i$ 番目が、
番号 $i$ の近傍の答えになる。各並びは、高さ 5<!--n:literal in the quoted code--> 行・幅 4<!--n:literal in the quoted code--> 列の枠の、行 $1$〜$3$・列 $0$〜$2$ に入る
（行と列は $0$ から数える）。枠を横に並べ、左に背景を 1<!--n:literal in the quoted code--> 列足すので、並び $i$ は行 $1$〜$3$・
列 $4i+1$〜$4i+3$ を占め、その中央は行 $2$・列 $4i+2$ にある。`hits[2, 2::4]` は、この中央を読む。

---

## 4. キンク検出

**コード:** `afm_nanofiber_analyzer/kink_detector.py` — `KinkDetector.__call__` と
`KinkDetector.kinks_on_line`。判定は、`afm_nanofiber_analyzer/centerline.py` が置く中心線（§4.2）の
上で行う。
**入力:** `skeleton_image`、`calibrated_image`、`bp`。**出力:** 繊維ごとのキンクの
位置と角度、端のそばで判定しなかった折れ（次の段落で定義する）の位置（§4.4）、およびそれらを画像全体で
1<!--n:count--> つにまとめた一覧。

キンクとは、繊維が**一か所で鋭く折れているところ**であり、なだらかな曲がりとは
区別する。この章では、繊維の中心線やスケルトンが向きを変えているところを**折れ**と
呼ぶ。キンクは、折れのうち §4.3 の規則で認められたものである。ただし、規則に届いても
判定しない折れもある（§4.4）。見つけるには、何を「鋭い」とみなすかを決めなければならない。見落と
しやすいが、どれくらいの大きさの目で見るか（尺度）も決めなければならない。
画素の細かさで見れば鋭い折れでも、繊維の太さくらいの目で見ればなだらかな曲がり
かもしれないからである。ここでは、画像に写った繊維の幅を尺度にする。探針で
撮ると繊維は実際より太く写るので、この幅を**見かけの幅** $W$ と呼ぶ（測り方は
§4.2）。$W$ よりずっと近い 2<!--n:count--> つの折れは画像の上で見分けられないので、$W$ を
物差しにする（理由は §4.3 の「尺度とノイズ床」）。

`KinkDetector.__call__` は、追跡したかたまりごとに中心線を置き、その上でキンクを
判定する。中心線の各点はスケルトンの点と 1<!--n:count--> 対 1<!--n:count--> に対応する（§4.2）ので、キンクは、
対応するスケルトンの画素の位置として保存する。

```python
# source: afm_nanofiber_analyzer/kink_detector.py::KinkDetector.__call__
# §4.1：分岐点の周りを消し、L 字の角を取って、枝分かれの無い線のかたまりに分ける
no_bp_skel = imp_tools.remove_bp(image.skeleton_image)
no_Lcorner_skel = imp_tools.remove_Lcorner(no_bp_skel)
# connectedComponentsWithStats は、斜めの隣も含めてつながった画素に番号を付け（既定）、番号の数（背景にも番号が一つ付き、数に入る）、画素ごとの番号、番号ごとの表（囲む長方形の左端・上端・幅・高さと画素数）、重心を返す
nLabels, label_image, data, center = cv2.connectedComponentsWithStats(no_Lcorner_skel)
# 分岐点の地図（中心線は、分岐点のそばでは位置を測らない。§4.2）
branch_points = getattr(image, "bp", None)
if branch_points is None:
    branch_points = imp_tools.branchedPoints(image.skeleton_image)
# 省略：結果を集める一覧を用意する
...
# かたまりを一つずつ処理する
for label in range(1, nLabels):
    # かたまりを囲む長方形だけを切り出す
    x, y, w, h, area = data[label]
    sub_label = label_image[y:y+h, x:x+w]
    target_image = (sub_label == label).astype(np.uint8)
    try:
        # §4.1：一方の端点からもう一方まで、画素を並び順どおりにたどる
        _xtrack_local, _ytrack_local = imp_tools.tracking(target_image)
# 省略：端点がちょうど二つでないかたまりは、ログに書いて飛ばす
...
    # 切り出した範囲の座標を、画像の座標に戻す
    _xtrack = _xtrack_local + x
    _ytrack = _ytrack_local + y
    # §4.2：中心線を置く
    placed = place_centerline(
        image.calibrated_image, _xtrack, _ytrack, branch_points,
        method=self.centerline_method, aspect=pixel_aspect,
    )
# 省略：見かけの幅と、それが測れたかどうかを記録する
...
    # §4.3 と §4.4：中心線の上でキンクと、判定しない折れを決める
    judged = self.judge_line(
        placed.x, placed.y, placed.width_px, pixel_aspect)
# 省略：かたまりごとの結果を記録する
...
    # 画像全体の一覧に加える。位置は、中心線の点に対応するスケルトンの画素で書く
    all_kink_coordinate_x.extend(_xtrack[kink_indices])
    all_kink_coordinate_y.extend(_ytrack[kink_indices])
    all_kink_angles.extend(list(kink_angles))
    all_kink_excess.extend(list(judged.kink_excess))
    unjudged_point_x.extend(_xtrack[unjudged_indices])
    unjudged_point_y.extend(_ytrack[unjudged_indices])
```

### 4.1 たどれる線（トラック）を用意する

`imp_tools.remove_bp` は、各分岐点を中心とする一辺 $(2r+1)$ の正方形（$r$ =
`remove_size` = 1<!--c:afm_nanofiber_analyzer/imp_tools.py::remove_bp(remove_size)-->）の画素を消す。こうして交差のところでスケルトンを切り、残った
かたまりがどれも枝分かれの無い 1<!--n:count--> 本の線になるようにする。面積が `min_area` = 10<!--c:afm_nanofiber_analyzer/imp_tools.py::remove_bp(min_area)--> 画素
より小さいかたまりは捨てる（§3.7 のパラメータ `min_area` とは別の、固定の値）。

続いて `imp_tools.remove_Lcorner` が、L 字の角の画素（上と左のように、直角を
なす 2<!--n:count--> 方向の隣にだけ線が続く画素）を取り除き、L 字を斜めの段差にする（下のひな形では、
1<!--n:definition--> のマスはスケルトン、0<!--n:definition--> のマスは背景でなければならない）。L 字の角の画素の前後にある
2<!--n:count--> つの画素は、角を通らなくても斜めにつながっているので、角の画素は線をたどるのに
要らない。これを除いて、次の追跡が 1<!--n:count--> 本の線を 1<!--n:count--> 画素ずつたどれるようにする。

つながったかたまりごとに、`imp_tools.tracking` が一方の端点からもう一方の端点まで
歩き、画素の位置を**並び順どおりに**返す。出発点は、画像を左上から行ごとに読んだ
ときに先に来る端点である。こうして端から順に並べた、繊維 1<!--n:count--> 本分のスケルトンの
画素の列を、以下では**トラック**と呼ぶ。端点がちょうど 2<!--n:literal in the quoted code--> 個ではないかたまりは
たどれないので、画像全体の処理は止めずに、ログに書いてそのかたまりだけ飛ばす。
飛ばしたかたまりは、キンク判定からも計測からも外れる。

```python
# source: afm_nanofiber_analyzer/imp_tools.py::remove_bp
# 各分岐点を中心とする正方形の画素を消す
bp = branchedPoints(imgcopy)
bp_coor = np.where(bp)
# np.where の順なので、bp_x が行、bp_y が列
for bp_x, bp_y in zip(bp_coor[0], bp_coor[1]):
    imgcopy[
    max(int(bp_x) - remove_size, 0): bp_x + remove_size + 1,
    max(int(bp_y) - remove_size, 0): bp_y + remove_size + 1,
    ] = 0
# 面積が min_area より小さいかたまりを捨てる。connectedComponents でかたまりに番号を付け（斜めの隣もつながりとみなす）、np.bincount で番号ごとの画素数を数える
if min_area != 0:
    tmp_nlabels, tmp_label_image = cv2.connectedComponents(np.uint8(imgcopy))
    sizes = np.bincount(tmp_label_image.ravel())
    small_mask = sizes < min_area
    small_mask[0] = False
    imgcopy[small_mask[tmp_label_image]] = 0
```

```python
# source: afm_nanofiber_analyzer/imp_tools.py::remove_Lcorner
# L 字の角のひな形（上と左に続く形。省略した三つは、上と右、左と下、右と下に続く形）
corner = np.array([[0, 1, 0],
                   [1, 1, 0],
                   [0, 0, 0]])
...
# 四つのひな形のどれかに当たる画素を、角として印を付ける。morphologyEx の MORPH_HITMISS は、三×三の近傍がひな形と一致する画素を真にする
for corner_pattern in [corner, corner2, corner3, corner4]:
    h = cv2.morphologyEx(src, cv2.MORPH_HITMISS, _to_cv2_hitmiss_kernel(corner_pattern))
    hits += np.where(h > 0, 1, 0).astype(np.uint8)
# 角の画素を取り除く
Lremoved_img = imgcopy - hits
```

```python
# source: afm_nanofiber_analyzer/imp_tools.py::tracking
# 端点がちょうど二つでなければ、たどれない
ep = endPoints(imgcopy)
ep_y, ep_x = np.where(ep)
if len(ep_y) != 2:
    raise ValueError(
        "tracking requires exactly 2 endpoints; "
        f"detected {len(ep_y)} endpoint(s)"
    )
# 省略：画像を左上から行ごとに読んで先に来る端点を出発点、もう一方を終点にする
...
# 一画素ずつ進む
for i in range(np.sum(imgcopy)):
    # 今いる画素を消してから、周りの三×三画素に残っている画素を探す
    imgcopy[y, x] = 0
    window = imgcopy[y - 1: y + 2, x - 1: x + 2]
    direction_y, direction_x = np.where(window != 0)
    # 残っていなければ止まる
    if len(direction_y) == 0:
        break
    # 見つかった最初の画素へ進み、記録する
    dy = int(direction_y[0]) - 1
    dx = int(direction_x[0]) - 1
    y += dy
    x += dx
    xtrack.append(x)
    ytrack.append(y)
    # 終点に着いたら止まる
    if x == ep_x_end and y == ep_y_end:
        break
```

![たどれる線を用意する三つの処理](images/track_preparation.ja.png)

図 29<!--n:label-->: 既定の設定で解析した同梱の NDTOC スキャン（`testdata/NDTOC250306.000.txt`）の、画像の
右端の一部に、§4.1 の 3<!--n:count--> つの処理をかけたもの。灰色が背景補正後の高さ、青がスケルトンで
ある。a: `imp_tools.remove_bp` が、分岐点（黒の枠）を中心とする 3<!--n:definition-->×3<!--n:definition--> の正方形（黒の破線）の
画素を消す（マゼンタの枠）。分岐点の右に残る短い切れ端は、`min_area` =
10<!--c:afm_nanofiber_analyzer/imp_tools.py::remove_bp(min_area)--> 画素より小さいので捨てる（オレンジの枠）。b: `imp_tools.remove_Lcorner` が L 字の角の
画素（緑の枠。隣の画素が上と左にだけある）を取り除く。その前後の画素は、斜めにつながった
まま残る。c: `imp_tools.tracking` が、残ったかたまりごとに、画像を左上から行ごとに読んで
先に来る端点（黒丸）から、もう一方の端点（白い四角）までたどる。数字は始点からたどった
画素の数で、黒の破線の枠が a と b の範囲である。（作図: `scripts/make_doc_figures.py`。
3<!--n:count--> つの処理がどれも働く場所を探して描き、各トラックが本文の述べる端点から始まることを
確かめる。）

`remove_bp` が分岐点の周りを消してから追跡するので、キンク検出にも、同じ追跡の
経路を使う高さの読み取りにも、分岐点のすぐ近くの画素は入らない。これはねらい
どおりである。交差しているところの高さは、どれか 1<!--n:count--> 本の繊維だけのものではない
からである。

### 4.2 繊維の中心線を高さの断面から決める

**コード:** `afm_nanofiber_analyzer/centerline.py` — `centerline.place_centerline`。

追跡したスケルトンは、どの画素が 1<!--n:count--> 本の繊維に属し、どんな順に並ぶかを決める。
しかし、繊維が*どこを*通っているかを表すものとしては正確ではない。スケルトンは
二値化したマスクの中心軸なので、マスクの両側の縁のちょうど中間を通る。隣の繊維、
分岐のところの裾、背景のでこぼこのどれかがマスクを片側だけ広げると、軸もそれに
つられて動く。さらに、斜め隣も含めてつながった画素の列（8<!--n:definition--> 連結の画素の鎖）なので、
階段のようなギザギザも加わる。その結果、マスクがたまたま広がっただけの
まっすぐな繊維に、折れが現れてしまう。

そこでキンクは、スケルトンの画素ではなく、繊維の高さの上に置いた**中心線**で
判定する。どの画素が 1<!--n:count--> 本の繊維に属すかは引き続きスケルトンが決め、中心線は、
その各点をどこに置くかだけを決める。

#### 中心線の置き方

既定の方式（下の「別の中心線を選ぶ」で述べるように、`centerline_method` でほかの方式も
選べる）では、スケルトンの各点を、次の 5<!--n:count--> つの手順で繊維の高さの上へ動かす。

この節では、繊維を横切る向きにとった高さの断面を山の形とみて、そのいちばん高いところを**頂上**、
山の両側の低いところを**ふもと**と呼ぶ。頂上は、幅を測る手順 1<!--n:label--> でも、位置を決める
手順 3<!--n:label--> でも、同じ上り方で選ぶ。ふもとの高さの取り方は 2<!--n:count--> つの手順で違う（それぞれの手順で
説明する）。

1. `centerline.measure_apparent_width` が、繊維の見かけの幅 $W$ を測る。$W$ は繊維ごとに
   1<!--n:count--> つの値で、この後の手順の長さはすべて $W$ の何倍かで決める。そのため、スキャンの
   大きさが違っても同じ意味になる。

   **ある範囲で $W$ を読む**（`_width_in_range`）。トラックの点 $i$ ごとに、トラックに直角な
   方向（法線）に沿って、点からの距離 $s$ での高さ $h_i(s)$ を、$-R \le s \le R$ の範囲で
   0.25<!--c:afm_nanofiber_analyzer/centerline.py::_WIDTH_STEP_PX--> px おきに読む。これを点 $i$ の**断面**、$R$ を片側の**範囲**と呼ぶ。最初の範囲は
   12<!--c:afm_nanofiber_analyzer/centerline.py::_WIDTH_SEARCH_PX--> px である。トラックの向きは、その点の前後 3<!--c:afm_nanofiber_analyzer/centerline.py::_WIDTH_TANGENT_HALF--> 点目どうしを結んだ向きである
   （`_unit_tangents`）。この向きはスケルトントラックだけから決まり、$W$ を使わないので、
   $W$ を使う手順 2<!--n:label--> より先に求められる。各断面から、次の値を求める。

   - ふもと $b_i$: $h_i$ の値を低い順に並べて、下から 10<!--n:literal percentile in centerline._width_in_range--> % の位置にある値
   - 頂上 $t_i$: $s = 0$ から坂を上って最初に着く極大での高さ（`_climb_to_maximum`。
     手順 3<!--n:label--> と同じ上り方）
   - 半値 $\ell_i = b_i + (t_i - b_i)/2$
   - 幅 $w_i = s_i^{+} - s_i^{-}$: $s = 0$ から左右へ、$h_i(s) \ge \ell_i$ が途切れずに続く区間の
     両端の位置を $s_i^{-}$、$s_i^{+}$ とする

   頂上を断面のいちばん高い値にしないのは、範囲の中の別の場所にある、測っている繊維より
   高い繊維に、半値を決めさせないためである。測っている繊維が自身の極大を持っていれば、
   坂を上るのはそこで止まる。測っている繊維が、高い繊維の斜面の肩にすぎないほど低いときは、
   高い繊維の頂上まで上る。また、間の断面が半値より下がらないほど高い繊維が近くにあると、
   区間は両方にまたがって広がる。

   次の断面は使わない。

   - $h_i(0) < \ell_i$ の断面: トラックの点が、繊維の上ではなく斜面にある。
   - 区間が左右どちらかの範囲の端（$s = \pm R$）に届く断面: 半値まで下がらなかったので、
     測ったのは幅ではなく範囲である。

   範囲 $R$ での見かけの幅 $W(R)$ は、使った断面の $w_i$ の中央値である。使える断面が
   トラックの点の半数に満たないときは、$W$ を測れなかったとする（下の「中心線と一緒に
   返すもの」）。同時に、使った断面のうち、区間が頂上を 1<!--n:count--> つしか含まないものの割合
   $p(R)$ を数える。区間の中でいちばん高い点から区間の両端へ向かって歩き、それまでに
   通った最も低い点から、頂上の高さ $t_i - b_i$ の 0.1<!--c:afm_nanofiber_analyzer/centerline.py::_WIDTH_SECOND_CREST_FRAC--> 倍を超えて上がる所が無ければ、
   頂上は 1<!--n:count--> つとする。$p(R)$ は、下の読み直しで使う。

   ```python
   # source: afm_nanofiber_analyzer/centerline.py::_width_in_range
   # 法線と、断面を読む位置 s（search が本文の片側の範囲 R）
   tx, ty = _unit_tangents(x, y, _WIDTH_TANGENT_HALF)
   nx, ny = -ty, tx
   offsets = np.arange(-search, search + 1e-9, _WIDTH_STEP_PX)
   # 断面の高さ h_i(s)（行が点 i、列が位置 s）。y は呼び出し側で aspect 倍してあり、高さ画像は画素の行で読むので、Y だけ aspect で割って戻す
   profiles = _bilinear(
       np.asarray(height, dtype=np.float64),
       (y[:, None] + ny[:, None] * offsets[None, :]) / float(aspect),
       x[:, None] + nx[:, None] * offsets[None, :],
   )
   # 頂上：中央から坂を上って最初に着く極大（else は古い形式のバンドルを読むときだけ）
   centre = offsets.size // 2
   if peak == WIDTH_PEAK_NEAREST:
       top = profiles[np.arange(x.size),
                      _climb_to_maximum(profiles, centre, symmetric_section)]
   else:
       top = profiles.max(axis=1)
   # ふもとと半値
   base = np.percentile(profiles, 10.0, axis=1)
   level = base + 0.5 * (top - base)
   above = profiles >= level[:, None]
   # 中央から左右へ、半値以上が途切れずに続く区間の両端と、その幅
   left_of_centre = above[:, :centre][:, ::-1]
   right_of_centre = above[:, centre + 1:]
   lo = centre - np.where(left_of_centre.all(axis=1), left_of_centre.shape[1],
                          np.argmin(left_of_centre, axis=1))
   hi = centre + np.where(right_of_centre.all(axis=1), right_of_centre.shape[1],
                          np.argmin(right_of_centre, axis=1))
   widths = offsets[hi] - offsets[lo]
   # 範囲の端に届いた区間と、斜面の上にある点の断面は使わない
   usable = (lo > 0) & (hi < offsets.size - 1)
   if peak == WIDTH_PEAK_NEAREST:
       usable &= above[:, centre]
   # 使える断面が半数に満たなければ、幅は測れない
   if usable.sum() < max(1, x.size // 2):
       return None, 0.0
   # 頂上が一つかどうか：区間でいちばん高い点から両端へ歩き、通った最も低い点からの上がりを測る
   rows = np.flatnonzero(usable)
   run_profiles = profiles[rows]
   cols = np.arange(offsets.size)[None, :]
   in_run = (cols >= lo[rows, None]) & (cols <= hi[rows, None])
   peak_at = np.argmax(np.where(in_run, run_profiles, -np.inf), axis=1)[:, None]
   tol = _WIDTH_SECOND_CREST_FRAC * (top[rows] - base[rows])
   rightward = in_run & (cols >= peak_at)
   leftward = in_run & (cols <= peak_at)
   low_right = np.minimum.accumulate(
       np.where(rightward, run_profiles, np.inf), axis=1)
   low_left = np.minimum.accumulate(
       np.where(leftward, run_profiles, np.inf)[:, ::-1], axis=1)[:, ::-1]
   rise_right = np.max(np.where(rightward, run_profiles - low_right, -np.inf),
                       axis=1)
   rise_left = np.max(np.where(leftward, run_profiles - low_left, -np.inf),
                      axis=1)
   single = int(np.count_nonzero((rise_right <= tol) & (rise_left <= tol)))
   single_frac = single / float(usable.sum())
   # 見かけの幅：使った断面の幅の中央値（細すぎる値には下限を与える）
   width = float(np.median(widths[usable]))
   if not np.isfinite(width) or width <= 0.0:
       return None, single_frac
   return max(width, _MIN_WIDTH_PX), single_frac
   ```

   **範囲を広げて読み直す**（`measure_apparent_width`）。ふもと $b_i$ は断面の下から
   10<!--n:literal percentile in centerline._width_in_range--> % の値なので、範囲が繊維の外まで十分に届いているときだけ背景の上に来る。
   そうでないと、細かい画素で撮った場合のように多くの画素にまたがる繊維では、ふもとが
   自身の裾に来て、幅が細く読まれる。そこで、範囲 $R$ が 1.25<!--c:afm_nanofiber_analyzer/centerline.py::_WIDTH_RANGE_MIN_WIDTHS--> $W$ より短い間は、
   $R$ を 2<!--c:afm_nanofiber_analyzer/centerline.py::_WIDTH_RANGE_WIDTHS--> $W$ に広げて読み直す（$R$ は 96<!--c:afm_nanofiber_analyzer/centerline.py::_WIDTH_SEARCH_MAX_PX--> px を超えない）。ここでの $W$ は、最後に採用した
   $W$ である。広げるとふもとが下がるので、読み直した $W$ は前より大きくなることがあり、
   そのときは広げた範囲でもまだ足りないことがある。そのため、読み直すたびに、この条件を
   もう一度調べる。

   ただし範囲を広げると、ふもとが下がるのにつれて半値も下がる。すると、隣の繊維との間の
   谷が半値より下がらなくなり、区間が隣の繊維まで広がることがある。そうした区間は頂上を
   2<!--n:count--> つ含む。そこで、読み直した結果は $p(R)$ が半分以上のときだけ採用する。半分に満たなければ、
   読み直しをやめ、最後に採用した $W$ を使う。

   ```python
   # source: afm_nanofiber_analyzer/centerline.py::measure_apparent_width
   # Y の座標を aspect 倍し、X と同じ画素の大きさで測る（下の「実空間の幾何」）
   y = np.asarray(ytrack, dtype=np.float64) * float(aspect)
   ...
   # 最初の範囲 R
   search = _WIDTH_SEARCH_PX
   width, _single = _width_in_range(height, x, y, aspect, peak, search,
                                    symmetric_section)
   # 範囲が上限に達するか、最後に採用した幅に対して足りれば止める
   while (adaptive_range and width is not None and search < _WIDTH_SEARCH_MAX_PX
          and search < _WIDTH_RANGE_MIN_WIDTHS * width):
       # 範囲を、最後に採用した幅の何倍かに広げる（上限まで）
       search = min(_WIDTH_SEARCH_MAX_PX,
                    max(_WIDTH_RANGE_WIDTHS * width, search + _WIDTH_STEP_PX))
       wider, single = _width_in_range(height, x, y, aspect, peak, search,
                                       symmetric_section)
       # 頂上が一つの断面が半分に満たなければ、読み直した結果を捨てて止める
       if wider is None or single < 0.5:
           break
       # 採用したときだけ幅を更新する
       width = wider
   ```
2. トラックを、標準偏差 $W/4$ のガウス関数でなめらかにし、これを**基準線**とする（図 30<!--n:label--> の a の破線）。点 $i$ の
   基準線の位置を $\mathbf{f}_i$ と書く。標準偏差は点の数に直して $(W/4)/\Delta$ である
   （$\Delta$ は、トラックの隣り合う点どうしの距離の平均）。なめらかにする前に、トラックの
   両端を端の向きにまっすぐ延ばしておく（`_smooth_extrapolated`）。端の値をくり返して
   延ばすと、端がトラックに沿って内側へ引き込まれるからである。
   基準線の各点は、その点の横方向の位置を測るときの原点になる。基準線の向きに直角な
   単位ベクトル $\mathbf{n}_i$ が、測る方向（繊維に直角な方向、法線方向）である。
   なめらかにした位置をそのまま中心線にはしない。そうすると本物の角まで丸まってしまう
   からである。中心線の位置は、次の手順で高さから測った横方向のずれ（オフセット）
   $y_i$ で決まる。

   ```python
   # source: afm_nanofiber_analyzer/centerline.py::_refine
   # Y の座標を aspect 倍する（以下、a が aspect）
   a = float(aspect)
   y = y * a
   width = float(width_px)
   # 点どうしの距離の平均
   mean_step = max(float(np.hypot(np.diff(x), np.diff(y)).mean()), 1e-9)
   # ならす幅（W の何倍か）は、幅の広い方式とそれ以外で違う
   wide = method == HALF_MAX_05W_CENTERLINE
   frame_widths = _WIDE_SMOOTH_WIDTHS if wide else _FRAME_SIGMA_WIDTHS
   offset_widths = _WIDE_SMOOTH_WIDTHS if wide else _OFFSET_SMOOTH_WIDTHS
   # 基準線：両端を延ばしたトラックをガウス関数でならす
   sigma = frame_widths * width / mean_step
   fx = _smooth_extrapolated(x, sigma)
   fy = _smooth_extrapolated(y, sigma)
   # 法線：基準線の向きに直角な単位ベクトル
   tx = np.gradient(fx)
   ty = np.gradient(fy)
   norm = np.hypot(tx, ty)
   norm[norm == 0.0] = 1.0
   nx, ny = -ty / norm, tx / norm
   ```

3. `centerline.refine_centerline`（計算するのは `_refine`）が、各点 $i$ で、基準線の点から
   法線に沿って距離 $s$ の高さ $h_i(s)$ を、$-2.25\,W \le s \le 2.25\,W$ の範囲で
   （$2.25\,W$ は、手順 4<!--n:label--> で頂上が近いかを見る $0.75\,W$（`_CREST_REACH_WIDTHS`）と、下でふもとと
   半値を探す $1.5\,W$（`_HALF_MAX_REACH_WIDTHS`）の和である）
   0.25<!--c:afm_nanofiber_analyzer/centerline.py::_WIDTH_STEP_PX--> px おきに読む。$s$ の位置は $s = 0$ から両側へ同じ間隔で並べ、左右で鏡に
   映したように同じ位置で読む。繊維を逆向きに追跡すると法線が反転して各断面が
   左右反転するため、両側を違う位置で読むと、中心線と、そこから読む曲率とキンクが、
   繊維をたまたまどちら向きに追跡したかで動いてしまうからである。各断面から、次の
   値を求める。

   - 頂上の位置 $k_i$: $s = 0$ から坂を上って最初に着く極大（`_climb_to_maximum`。手順 1<!--n:label--> と
     同じ上り方）。断面が $s = 0$ の両側で上り坂のときは、近いほうの極大へ、同じ近さなら
     高いほうへ上る。読んだ範囲でいちばん高い点を選ぶわけではないので、もっと高い
     隣の繊維に中心線を横取りされることはない。頂上の高さを $t_i = h_i(k_i)$ とする。
   - ふもと $b_i$: 頂上から左右それぞれ $1.5\,W$ 以内の最低値のうち、低いほう
   - 半値 $\ell_i = b_i + (t_i - b_i)/2$
   - オフセット $y_i = (x_i^{-} + x_i^{+})/2$: 頂上から左右へ $1.5\,W$ 以内で、断面が頂上から
     見て初めて半値を下回る所を $x_i^{-}$、$x_i^{+}$ とする。どちらも、半値をはさむ
     隣り合う 2<!--n:count--> つの標本の間を直線で補間して求める。

   つまり点は、**断面の高さが半値まで下がる 2<!--n:count--> つの位置の真ん中**に置く（図 30<!--n:label--> の b）。

   ![断面の上に中心線を置く様子](images/centerline_placement.ja.png)

   図 30<!--n:label-->: 近くに高い繊維がある繊維の合成の高さ画像で、手順 2〜5<!--n:label--> を行ったもの。
   各パネルの題の最後の行は、その量を作るコード（b〜d は `_refine` の中）である。灰色の帯と点線の範囲を
   決める定数は、凡例と点線の横に書いた。
   スケルトントラックは解析で求めたものではなく、作図のために作った。2<!--n:count--> 本が近づく所で、
   繊維の頂上の線を高い繊維の側へずらしてある。マスクがその側に広がると、スケルトンは
   そのように動く。a: スケルトン
   トラック（青の画素）、手順 2<!--n:label--> の基準線（破線）、手順 5<!--n:label--> で置いた中心線（`centerline.place_centerline`
   が返すもの。紫）。黄色の線は b と c に描く断面である。b: 手順 3<!--n:label-->。基準線の法線に沿った断面。基準線の点
   から最初の頂上（橙）へ登り、断面の先にある高い繊維の頂上へは登らない。ふもとは頂上
   から $1.5\,W$ 以内（灰色の帯）の最低値のうち低いほうで、点は 2<!--n:count--> つの半値の交点の
   中点（紫のひし形）に置く。c: 手順 4<!--n:label--> で使わない断面の例。2<!--n:count--> 本がさらに近づいた所では、高い繊維の側で、頂上から
   $1.5\,W$ 以内に断面が半値まで下がらないので、この断面は使わない（手順 4<!--n:label-->）。d: 手順 4<!--n:label--> の平滑化。使った
   各断面で測ったオフセット（点）と、Whittaker 平滑化の後のオフセット（紫）。中心線は
   後者で置く。灰色の範囲は使わない断面で、オフセットは補間される。上下の点線は、
   オフセットを切り詰める $\pm 0.75\,W$ である。（作図:
   `scripts/make_doc_figures.py`。断面を繰り返し、それが `centerline.place_centerline` の
   返す中心線を与えることを確かめる。）

   ```python
   # source: afm_nanofiber_analyzer/centerline.py::_climb_to_maximum
   # 隣の標本との差から、右へ上る・左へ上る、どこで上りが止まるかを求める
   n, ns = prof.shape
   dif = np.diff(prof, axis=1)
   k = np.full(n, c)
   rises_right = dif[:, c] > 0
   rises_left = dif[:, c - 1] < 0
   stop_right = dif[:, c:] <= 0
   right_end = np.minimum(
       np.where(stop_right.any(1), stop_right.argmax(1), stop_right.shape[1]) + c, ns - 1)
   stop_left = dif[:, :c][:, ::-1] >= 0
   left_end = c - np.where(stop_left.any(1), stop_left.argmax(1), c)
   # 古い形式のバンドルを読むときだけ：両側が上り坂なら右へ上る
   if not symmetric:
       k = np.where(rises_right, right_end, k)
       return np.where(~rises_right & rises_left, left_end, k)
   # 両側が上り坂なら、近いほう、同じ近さなら高いほうへ上る
   rows = np.arange(n)
   right_steps = right_end - c
   left_steps = c - left_end
   right_wins = (right_steps < left_steps) | (
       (right_steps == left_steps) & (prof[rows, right_end] > prof[rows, left_end]))
   left_wins = (left_steps < right_steps) | (
       (right_steps == left_steps) & (prof[rows, left_end] > prof[rows, right_end]))
   k = np.where(rises_right & (~rises_left | right_wins), right_end, k)
   return np.where(rises_left & (~rises_right | left_wins), left_end, k)
   ```

   ```python
   # source: afm_nanofiber_analyzer/centerline.py::_refine
   # reach は、頂上が基準線の点の近くにあるとみなす範囲（手順 4 の判定と手順 5 の切り詰めに使う）。half_reach は、頂上から左右にふもとと半値を探す範囲。断面はその和の範囲で読む
   reach = _CREST_REACH_WIDTHS * width
   half_reach = _HALF_MAX_REACH_WIDTHS * width
   # 位置 s を基準線の点から両側へ同じ間隔で並べる（else は古い形式のバンドルを読むときだけ）
   if symmetric_section:
       half_grid = np.arange(0.0, reach + half_reach + 1e-9, _WIDTH_STEP_PX)
       s = np.concatenate((-half_grid[:0:-1], half_grid))
   else:
       s = np.arange(-(reach + half_reach), reach + half_reach + 1e-9, _WIDTH_STEP_PX)
   ns = s.size
   # 断面の高さ h_i(s)。高さ画像は画素の行で読むので、Y を a で割って戻す
   prof = _bilinear(img, (fy[:, None] + ny[:, None] * s[None, :]) / a,
                    fx[:, None] + nx[:, None] * s[None, :])
   rows = np.arange(n)
   col = np.arange(ns)[None, :]
   # 頂上
   c = int(np.argmin(np.abs(s)))
   k = _climb_to_maximum(prof, c, symmetric_section)
   peak = prof[rows, k]
   # 手順 4 の判定：頂上が基準線の点の近くにあるか
   within_reach = np.abs(s[k]) < reach - 0.5 * _WIDTH_STEP_PX
   # ふもとと半値：頂上から左右に決まった範囲の中で求める
   window = np.abs(s[None, :] - s[k][:, None]) <= half_reach
   left = window & (col < k[:, None])
   right = window & (col > k[:, None])
   left_min = np.where(left, prof, np.inf).min(1)
   right_min = np.where(right, prof, np.inf).min(1)
   left_min = np.where(np.isfinite(left_min), left_min, peak)
   right_min = np.where(np.isfinite(right_min), right_min, peak)
   base = np.minimum(left_min, right_min)
   amplitude = peak - base
   level = base + 0.5 * amplitude
   # 頂上から見て、左右それぞれで初めて半値を下回る標本
   below = prof < level[:, None]
   li = np.where(left & below, col, -1).max(1)
   ri = np.where(right & below, col, ns).min(1)
   # 手順 4 の判定：頂上が近くにあり、両側で半値まで下がり、山の高さがある断面
   resolved = within_reach & (li >= 0) & (ri < ns) & (amplitude > 0)
   # オフセット：半値を下回る所を標本の間で直線補間し、その真ん中をとる
   offset = s[k].astype(np.float64)
   r = np.nonzero(resolved)[0]
   if r.size:
       jl = li[r]
       pl0 = prof[r, jl]
       pl1 = prof[r, jl + 1]
       xl = s[jl] + (level[r] - pl0) / np.where(pl1 != pl0, pl1 - pl0, 1.0) * _WIDTH_STEP_PX
       jr = ri[r]
       pr0 = prof[r, jr - 1]
       pr1 = prof[r, jr]
       xr = s[jr - 1] + (pr0 - level[r]) / np.where(pr0 != pr1, pr0 - pr1, 1.0) * _WIDTH_STEP_PX
       offset[r] = 0.5 * (xl + xr)
   ```

4. この 1<!--n:count--> 本の繊維の位置を決められない断面には「信頼できない」と印を付け、その
   オフセットは測らずに、周りの信頼できる点から補間する。次の断面がこれにあたる（図 30<!--n:label--> の c は、4<!--n:label--> つ目の条件にあたる断面）。
   - 分岐点から $W$ 以内の断面
   - 半値の幅 $x_i^{+} - x_i^{-}$ が $1.5\,W$ を超える断面（繊維が 2<!--n:count--> 本並んでいる）
   - 基準線の点が、見つけた山の半値の範囲の外にある断面（$x_i^{-} \le 0 \le x_i^{+}$ でない。
     見つけた山が、この繊維ではなく別の繊維のもの）
   - 頂上から $1.5\,W$ 以内に、半値まで下がる位置が左右のどちらか一方でも見つからない断面
   - 坂を上って見つけた頂上が、基準線の点から $0.75\,W$ の範囲（`_CREST_REACH_WIDTHS`）の
     中に無い断面（離れた頂上は別の物体のもの。境目は $0.75\,W$ から、断面を読む間隔
     0.25<!--c:afm_nanofiber_analyzer/centerline.py::_WIDTH_STEP_PX--> px の半分だけ内側にとる）
   - 山の高さ（頂上とふもとの差）$t_i - b_i$ が 0<!--n:analytic (no hill)--> の断面と、山の高さが中央値の
     0.25<!--c:afm_nanofiber_analyzer/centerline.py::_MIN_CREST_AMPLITUDE_FRAC--> 倍に届かない断面（信号が弱すぎる）。この中央値は、2<!--n:label-->〜5<!--n:label--> つ目の条件の
     どれにも当たらず、山の高さが 0<!--n:analytic (no hill)--> でない断面で取る（分岐点の近くの断面も含む）

   各点のオフセットは、Whittaker 平滑化（Whittaker、1922<!--n:citation-->、*Proc. Edinburgh Math. Soc.*
   41<!--n:citation-->, 63–75<!--n:citation-->。Eilers、2003<!--n:citation-->、*Anal. Chem.* 75<!--n:citation-->(14<!--n:citation-->), 3631–3636<!--n:citation-->）で、トラックに沿って
   なめらかにつなぐ。これは、
   測ったオフセット $y_i$ から、ならしたオフセット $z_i$ が離れることと、$z_i$ が隣り合う
   点どうしで変わることの両方を小さくする計算である。

   $$
   \min_{z} \; \sum_i w_i\,(z_i - y_i)^2 + \lambda \sum_i (z_{i+1} - z_i)^2
   $$

   重み $w_i$ は、信頼できる点で 1<!--n:definition-->、信頼できない点で 0<!--n:definition--> であり、すべての点を一度に
   計算する（`_whittaker_first_order`）。そのため、信頼できない点のオフセットは、
   両側の信頼できる点からなめらかにつながる値になる（これが補間にあたる。図 30<!--n:label--> の d）。信頼
   できる点のオフセットも、少しならされる。$\lambda$ が大きいほど強くならし、
   $\lambda = (W/4 \div \text{点の間隔})^2$ とする（点の間隔は、トラックの隣り合う点どうしの距離の
   平均。$W/4$ を点の数に直した値の 2<!--n:definition--> 乗である）。

   ```python
   # source: afm_nanofiber_analyzer/centerline.py::_refine
   # 基準線の点が半値の範囲の内側にあり、半値の幅が広すぎない断面だけを残す
   owns = (xl <= 0.0) & (xr >= 0.0)
   narrow = (xr - xl) <= _MAX_SECTION_WIDTHS * width
   resolved[r[~(owns & narrow)]] = False
   # 山の高さが、決められた断面での中央値に比べて低すぎる断面も外す
   typical = float(np.median(amplitude[resolved])) if resolved.any() else float(np.median(amplitude))
   weight = (resolved & (amplitude >= _MIN_CREST_AMPLITUDE_FRAC * typical)).astype(np.float64)
   ...
   # 分岐点の近くの断面も外す
   if branch_points is not None:
       mask = np.asarray(branch_points)
       radius = _JUNCTION_WIDTHS * width
       x0 = max(int(np.floor(x.min() - radius)), 0)
       x1 = min(int(np.ceil(x.max() + radius)) + 1, mask.shape[1])
       y0 = max(int(np.floor((y.min() - radius) / a)), 0)
       y1 = min(int(np.ceil((y.max() + radius) / a)) + 1, mask.shape[0])
       by, bx = np.nonzero(mask[y0:y1, x0:x1])
       if bx.size:
           d2 = ((x[:, None] - (bx + x0)[None, :]) ** 2
                 + (y[:, None] - (by + y0)[None, :] * a) ** 2).min(1)
           weight[d2 < radius * radius] = 0.0
   # オフセットをならしてつなぎ、手順 5 のために切り詰める
   lam = (offset_widths * width / mean_step) ** 2
   lateral = np.clip(_whittaker_first_order(offset, weight, lam), -reach, reach)
   reliable = weight > 0.0
   ```

   上の抜粋の `...` で省いたのは、ほかの方式の中心線を選んだときだけ働くコードである
   （下の「別の中心線を選ぶ」）。

   ```python
   # source: afm_nanofiber_analyzer/centerline.py::_whittaker_first_order
   n = target.size
   if n == 1:
       return target.astype(np.float64).copy()
   # 上の式を最小にする z は、三重対角の連立一次方程式の解になる
   main = weight + 1e-6 + lam * np.concatenate([[1.0], np.full(n - 2, 2.0), [1.0]])
   off = np.full(n - 1, -lam)
   return _solve_tridiagonal(off, main, off, weight * target)
   ```

   上の式を $z_i$ で微分して 0<!--n:definition--> とおくと、各点 $i$ について

   $$
   (w_i + \lambda d_i)\,z_i - \lambda z_{i-1} - \lambda z_{i+1} = w_i\,y_i
   $$

   が得られる。$d_i$ は点 $i$ の隣の点の数で、両端の点で 1<!--n:definition-->、それ以外で 2<!--n:definition--> である
   （両端の点では、無い側の項も無い）。コードの `main` が左辺の $z_i$ の係数（`weight` が $w_i$、
   `lam` の項が $\lambda d_i$）、`off` が隣の点の係数 $-\lambda$、右辺の `weight * target` が
   $w_i y_i$（`target` が測ったオフセット $y_i$）である。`main` にはさらに `1e-6` を足す
   （次の段落）。`_solve_tridiagonal` には、対角のすぐ下、対角、対角のすぐ上、右辺の順に渡す。

   `main` に足してある小さな定数 `1e-6` があるので、重みが全部零のとき（どの点も信頼できない
   とき）にも、解が一つに決まる。この定数が無いと、そのとき上の式は
   $\lambda \sum_i (z_{i+1} - z_i)^2$ だけになり、すべての $z_i$ に同じ数を足しても値が
   変わらないので、解が一つに決まらない。定数があれば、このときの解はすべての $z_i$ が零の
   ものになり（右辺の `weight * target` が零のため）、中心線は基準線の位置のまま置かれる。

5. 中心線の各点を、基準線の点から法線方向にそのオフセットだけ動かした位置
   $\mathbf{f}_i + z_i\,\mathbf{n}_i$ に置く（図 30<!--n:label--> の a の紫）。オフセットは $\pm 0.75\,W$ を超えないように切り詰める
   （上の抜粋の `np.clip`）。ただし、画像のいちばん外側の画素の中心より外には出さない。スキャンの範囲の
   外へ続く繊維では、手順 2〜4<!--n:label--> が最後の点を画像の縁の外（高さを測っていない
   位置）へ運んでしまうことがあるからである。

   ```python
   # source: afm_nanofiber_analyzer/centerline.py::_refine
   # 基準線の点から法線方向に、ならしたオフセットだけ動かす
   line_x = fx + nx * lateral
   line_y = fy + ny * lateral
   ...
   # 画像のいちばん外側の画素の中心より外へは出さない
   line_x = np.clip(line_x, 0.0, img.shape[1] - 1.0)
   line_y = np.clip(line_y / a, 0.0, img.shape[0] - 1.0)
   ```

上の手順 1〜5<!--n:label--> は、次の関数がまとめて呼ぶ。キンク検出も GUI04 も、
同じ関数で中心線を作る。

```python
# source: afm_nanofiber_analyzer/centerline.py::place_centerline
# 手順 1：見かけの幅 W を測る
width, measured = measure_apparent_width(
    height, x, y, return_measured=True, aspect=aspect, peak=width_peak,
    adaptive_range=width_adaptive, symmetric_section=symmetric_section)
# 手順 2 以降：W を尺度に、選ばれた方式で各点を置き、信頼できる点に印を付け、頂上の高さを読む
lx, ly, reliable, crest = _refine(
    height, x, y, width, branch_points, method, aspect, symmetric_section)
return CenterlineResult(lx, ly, float(width), bool(measured), reliable, crest)
```

`width_peak`・`width_adaptive`・`symmetric_section` は、見かけの幅 $W$ と断面を、どの形式の
バンドルの読み方で読むかを選ぶ引数である。前処理の `KinkDetector.__call__` はこれらを
渡さず、既定値（現在の形式の読み方）を使う。バンドルを開く側は、キンクを判定したときの
読み方を渡す（下の、バンドルの形式の段落）。

**実空間の幾何。** 上の手順と §4.3 のキンク規則は、向き・法線・距離を計算する。
X と Y のサンプリング間隔（nm/px）が違う走査でこれを画素座標のまま行うと、試料ではなく画素の
格子の角度が出てしまう。そこで、Y のサンプリング間隔（nm/px） ÷ X のサンプリング間隔（nm/px）である `aspect`
（`bundle_schema.pixel_aspect`。記録された走査範囲と保存配列の形状から求める）で
すべての Y 座標を拡大してから幾何を計算し、高さ画像は画素の行に戻して読む。
このとき長さは $W$ も含めて X 画素単位になり、中心線は画素座標で返す。走査範囲が
記録されていない走査は正方画素として扱う。コードでは、`measure_apparent_width` と `_refine` の
最初で Y 座標に `aspect` を掛け（`_refine` ではこれを `a` と呼ぶ）、画素の行で並んだ配列
（高さ画像と分岐点の地図）を読むときと、中心線を返すときにだけ、`aspect` で割って画素の行に戻す。

```python
# source: afm_nanofiber_analyzer/bundle_schema.py::pixel_aspect
# 走査範囲が記録されていなければ、正方画素として扱う
if not scan_size_um:
    return 1.0
# Y のサンプリング間隔 ÷ X のサンプリング間隔
rows, cols = int(stored_shape[0]), int(stored_shape[1])
return (pixel_size_nm(scan_size_um[1], rows)
        / pixel_size_nm(scan_size_um[0], cols))
```

できあがった中心線は、スケルトンの点 1<!--n:count--> つにつき、ちょうど 1<!--n:count--> つの点を持つ。
そのため、中心線の上で判定したキンクを、バンドルにはスケルトンの画素として保存
できる。また、描画と計測はすべて中心線を使い、除外や連結（GUI04 で、繊維を
手で計測から外したり、交差で切れた断片をつないだりする操作）の対象は、スケルトンの
画素の座標で記録する。

前処理（GUI01 と `cli.py process`）は、キンクを判定するときにこの関数で中心線を
作る。`fiber_tracking_image.FiberTrackingImage` は、バンドルを開くときに同じ関数で
中心線を作り直す。だから、画面に出るキンクと、それが載っている中心線は、同じ
1<!--n:count--> つの計算から来ている。

バンドルには形式のバージョンが記録されており、形式によって、キンクを判定した
線が違う。バンドルを開くときにどの線の上に繊維を組み立て直すかは、この
形式で決まる（`bundle_schema.centerline_from_meta`）。どのリリースがどの形式でバンドルを
書くかは、`CHANGELOG.md` にある。下の表の「スケルトントラック」は、§4.1 で追跡した
スケルトンの画素の列のことである。形式 1.2<!--n:bundle format version--> 以降では、解析に
使った中心線の種類がバンドルに記録されている（`bundle_schema.CENTERLINE_KEY`）。
形式 1.3<!--n:bundle format version--> からは中心線とキンクを実空間の幾何で計算し、読み取り側は
記録された走査範囲の縦横比で中心線を組み立て直す
（`bundle_schema.pixel_aspect_from_meta`）。それより古いバンドルは、判定されたときの
画素座標の幾何で組み立て直す。形式 1.4<!--n:bundle format version--> からは、手順 1<!--n:label--> の見かけの幅 $W$ を
各断面で坂を上って最初に着く頂上から読む。読み取り側は、形式 1.1<!--n:bundle format version-->〜1.3<!--n:bundle format version--> のバンドルを、
判定したときと同じく各断面のいちばん高い値との中間で読んだ $W$ で組み立て直す
（`bundle_schema.width_peak_from_meta`）。形式 1.5<!--n:bundle format version--> からは、手順 1<!--n:label--> の $W$ を、繊維に合わせて
広げる範囲で読む。読み取り側は、それより古いバンドルを、判定したときと同じく固定の
±12<!--c:afm_nanofiber_analyzer/centerline.py::_WIDTH_SEARCH_PX--> px の範囲で読んだ $W$ で組み立て直す（`bundle_schema.width_range_adaptive_from_meta`）。
形式 1.7<!--n:bundle format version--> からは、手順 1<!--n:label--> と 3<!--n:label--> の断面を、
繊維のどちらの側も優先せずに読んで上る。読み取り側は、それより古いバンドルを、判定
したときと同じく、両側が上り坂のときは法線の決まった一方の側へ上り、手順 3<!--n:label--> の断面を
範囲の一端から読む規則で組み立て直す（`bundle_schema.symmetric_section_from_meta`）。
形式 1.6<!--n:bundle format version--> と 1.8<!--n:bundle format version--> で変わったのは、キンクのしきい値に届かなかった折れを
保存するかどうかで、中心線の作り方は変わらない。現在の形式は 1.8<!--n:bundle format version--> である
（`bundle_schema.BUNDLE_FORMAT_VERSION`）。

| バンドルの形式 | キンクを判定した線 | 組み立て直すときに使う線 |
|---|---|---|
| 1.7<!--n:bundle format version-->〜1.8<!--n:bundle format version--> | 記録された種類の中心線（実空間の幾何、$W$ は坂を上って最初に着く頂上から、広げる範囲で読む。断面はどちらの側も優先せずに読む） | 同じ中心線、同じ $W$ |
| 1.5<!--n:bundle format version-->〜1.6<!--n:bundle format version--> | 記録された種類の中心線（実空間の幾何、$W$ は坂を上って最初に着く頂上から、広げる範囲で読む） | 同じ中心線、同じ $W$ |
| 1.4<!--n:bundle format version--> | 記録された種類の中心線（実空間の幾何、$W$ は坂を上って最初に着く頂上から） | 同じ中心線、同じ $W$ |
| 1.3<!--n:bundle format version--> | 記録された種類の中心線（実空間の幾何、$W$ は各断面のいちばん高い値から） | 同じ中心線、同じ $W$ |
| 1.2<!--n:bundle format version--> | 記録された種類の中心線（画素座標の幾何） | 同じ中心線（画素座標の幾何） |
| 1.1<!--n:bundle format version--> | 既定の中心線（半値の中点） | 既定の中心線 |
| 1.0<!--n:bundle format version--> | スケルトントラック | 再解析されるまでスケルトントラック |

#### 中心線と一緒に返すもの

`centerline.place_centerline` は、中心線と一緒に、その上で計算する数値を左右する
3<!--n:count--> つの情報を、`centerline.CenterlineResult` として返す。

- **$W$ と、それが実際に測った値かどうか**: キンク判定の規則の長さは、すべて
  $W$ の何倍かで決まるので、$W$ がそのまま、その繊維のキンクを判定したときの
  物差しになる。$W$ には繊維そのものの幅だけでなく、探針による広がりも含まれる。
  半値まで下がる区間を測れた断面が、トラックの点の半分に満たないとき、または測った $W$ が
  ゼロか有限の値でないときは、代わりに
  `centerline.FALLBACK_WIDTH_PX`（8<!--c:afm_nanofiber_analyzer/centerline.py::FALLBACK_WIDTH_PX--> px）を使う。代わりの値は繊維の幅をもとにした値では
  なく、ただの画素数なので、代わりの値を使ったことを隠さずに知らせる。各繊維は
  自分の $W$（`Fiber.width_px`、`Fiber.width_measured`）を GUI04 の繊維の一覧と CSV に
  渡す。バンドルには、画像全体での $W$ の中央値と、代わりの値を使ったかたまりの数を
  記録する（`bundle_schema.APPARENT_WIDTH_KEY`）。

  2<!--c:afm_nanofiber_analyzer/centerline.py::_MIN_WIDTH_PX--> px（`centerline._MIN_WIDTH_PX`）より細く測られた繊維には、代わりに 2<!--c:afm_nanofiber_analyzer/centerline.py::_MIN_WIDTH_PX--> px を
  与える。理由は 2<!--n:count--> つある。代わりの値に置き換えると、自身の幅の数倍の尺度でキンクを
  判定してしまう。測った $W$ のままでは、キンク規則の折れの区間（§4.3）が画素の階段の
  一段ほどの大きさまで縮み、階段や画素のノイズが折れとして読まれる。
- **どの点の位置を実際に決められたか**: 手順 4<!--n:label--> で補間した点は、基準線を、
  両側の信頼できる点から補間したオフセットだけ動かした位置にある（トラックの端で最後の
  信頼できる点より先は、その点のオフセットを保つ）。補間するのは
  オフセットだけで、基準線はスケルトントラックを $W/4$ でなめらかにしたものなので
  トラックの折れを残している。そのため、補間した区間で見つかるキンクや曲率は、
  高さではなくスケルトンの形を表す。各点が信頼できたかどうかの印
  （`Fiber.line_reliable`）を持ち、信頼できた点の割合が、一覧と CSV に出る。
- **頂上の高さ**: 各点での繊維の高さには、中心線の位置で画像から補間した値では
  なく、**断面の頂上の高さ**（`CenterlineResult.crest`）を使う。中心線は半値の
  真ん中にあるので、左右が非対称な断面では、頂上の真上ではなく横にずれ、そこで
  読んだ高さは頂上より低い。頂上の高さは、断面を細かい間隔で読んだ値（周りの 4<!--n:count--> 画素の
  値から、間の位置の値を縦横に直線で補って求める双線形補間の値）のうち、手順 3<!--n:label--> の
  頂上、つまり基準線の点から坂を上って最初に着いた極大の値である。読んだ範囲全体の
  最大値とは限らない。
  断面を決められなかった点では、補間した
  点から $W/4$ 以内でいちばん高い値を使う。どちらの点でも、中心線の位置で読んだ高さの
  ほうが高ければそちらを使うので、頂上の高さが中心線上の高さを下回ることは無い。
  中心線の位置で読むと繊維がどれだけ低く出るかは、[個別データでの評価](validation.ja.md)
  §4.10 にある。`Fiber.height`、高さプロファイル、
  すべての高さの統計は、この頂上の高さを使う。

#### 別の中心線を選ぶ

標準偏差 $W/4$ でなめらかにする半値の中点は既定の方式だが、`centerline_method`
（GUI01 の Kinkdetector グループ、`cli.py process --centerline`）で、
`centerline.CENTERLINE_METHODS` にある 8<!--c:afm_nanofiber_analyzer/centerline.py::len(CENTERLINE_METHODS)--> 種類の中心線から 1<!--n:count--> つを選べる。
既定の方式は、合成データと同梱スキャンでの比較を見て、経験的に選んだもので
ある（[個別データでの評価](validation.ja.md) §4.2、§4.3）。ほかの方式も選べるのは、
利用者が自分の画像でこの選び方を確かめられるようにするためである。

どの中心線も、どの画素が 1<!--n:count--> 本の繊維に属すかについてはスケルトンの判断をそのまま
使い、スケルトンの点 1<!--n:count--> つにつき 1<!--n:count--> つの点を返す。断面の読み方（頂上へ上ることと、
半値の高さで信頼できるかを判定すること）は共通で（`"quarter_max"` と `"centroid"` は
判定を 1<!--n:count--> つ加える。下を参照）、主に違うのは各点を置く位置である。

それぞれのコードは [GUI04 のファイバー計測](gui04_measurements.ja.md) §2.8 に
引用している。次の表は、それぞれの中心線が点をどこに置くかをまとめたものである
（「なめらかにする幅」は、基準線とスケルトンではガウス関数の標準偏差、オフセット
では手順 4<!--n:label--> の $\lambda$ を決める幅である）。

| `centerline_method` | 各点を置く位置 |
|---|---|
| `"half_max_025w"`（既定） | 半値の中点。基準線とオフセットをなめらかにする幅は $W/4$ |
| `"half_max_05w"` | 同じく半値の中点。なめらかにする幅は $W/2$ |
| `"skeleton_pixels"` | スケルトンの画素そのもの |
| `"smoothed_skeleton_05w"`、`"smoothed_skeleton_1w"` | スケルトンを長さ方向になめらかにしたもの。なめらかにする幅は、`_05w` が $W/2$、`_1w` が $W$ |
| `"quarter_max"` | 高さが 1/4 になる 2<!--n:count--> 点の中点 |
| `"centroid"` | ふもとより上の高さで重みを付けた重心 |
| `"crest"` | 断面の頂上の位置（放物線を当てて、断面に沿って値を読んだ点と点の間まで求める） |

置く位置のほかに、次の違いがある。

- `"half_max_05w"` は、基準線とオフセットをなめらかにする幅が $W/2$ である。
- `"quarter_max"` と `"centroid"` は、自分が読む高さまで断面が下がる位置が、頂上から
  $1.5\,W$ 以内に左右のどちらか一方でも見つからない断面を、信頼できない点として補間する。
  そのため、信頼できる点と、それにつれて頂上の高さ（信頼できない点では近くの
  いちばん高い値を使う）が、既定の方式と違うことがある。

断面の形が向きによって違う（異方的な）繊維は、ねじれるにつれて、断面のいちばん
高い部分を左右交互に向ける。ねじれたセルロースナノファイバーは AFM で観察されている。
ただし Usov らが示した像（同論文の図 2<!--n:citation-->）は、この文書が扱う高さ像ではなく振幅像であり、
振幅像でねじれが見えるのは、断面に明確な角がある場合だけである（Usov ら、2015<!--n:citation-->、*Nat. Commun.* 6<!--n:citation-->,
7564<!--n:citation-->）。そのため、頂上の位置（`"crest"`）を中心線にすると、
繊維の軸から左右に揺れる。既定の方式が頂上ではなく半値の中点を使うのは、この
ためである（[個別データでの評価](validation.ja.md) §4.2）。探針が太いと、この左右の揺れ
（ねじれにつれて断面の高い部分が左右に移ること）は
画像そのものに含まれてしまい、高さから読み取るどの中心線でも取り除けない。

キンク判定の規則とその長さ（W の何倍か）は、どの中心線でも同じである。その
ため、既定の方式より横方向のノイズが大きい中心線は、それだけで折れを多く
報告する。長さ・高さ・キンクはすべて中心線の選び方で変わるので、違う中心線で
得た結果どうしを比べることはできない。

### 4.3 各折れを超過回転で判定する

**コード:** `KinkDetector.judge_line`（`KinkDetector.kinks_on_line` は、同じ判定の結果のうち、
キンクの番号・角度・判定しなかった折れの番号の 3<!--n:count--> つをタプルで返す）。

この節では、中心線が向きを変えているところを**折れ**と呼ぶ。折れはキンクの候補で
あり、下の規則で認められた折れだけを**キンク**と呼ぶ。

#### 超過回転規則

キンクは、繊維が短い距離のうちに向きを大きく変えている所である。ゆるやかに曲がっている
だけの所はキンクではない。この規則は、繊維の向きが中心線（§4.2）に沿ってどう変わるかを
読み、その変化のうち、繊維のゆるやかな曲がりでは説明できない分を測る。以下の長さは
すべて、§4.2 でその繊維について測った見かけの幅 $W$ を単位にする。

**中心線に沿って向きを読む**

中心線の上の各位置で、繊維が進んでいく方向を角度で表したものを、その位置の**向き**
$\theta(s)$ と呼ぶ。$s$ は、中心線の端から中心線に沿って測った長さ（弧長）である。繊維が
まっすぐな所では向きは変わらず、ゆるやかに曲がる所では少しずつ変わり、キンクでは短い
距離のうちに大きく変わる。2<!--n:count--> つの位置の向きの差を、そのあいだの**回転**と呼ぶ。

向きは次のように求める（`kink_detector._heading_profile`）。中心線の上に、弧長で
0.5<!--c:afm_nanofiber_analyzer/kink_detector.py::_HEADING_STEP_PX--> px ごとに点を取り直し、各点から次の点へ進む方向を並べる。それを標準偏差 $W/4$ の
ガウス関数でなめらかにする。$W/4$ より短い中心線の揺れは、繊維の形ではないからである。

**一点で角度を測ると、丸まった角を見落とす**

角を測るいちばん素直な方法は、中心線の各点で、前後の隣の点とを結ぶ 2<!--n:count--> 本の線分がなす
角度を見ることである。角が一点で折れていれば、この角度は角をそのまま表す。しかし画像の
上では、角は一点で折れていない。AFM の探針（試料の表面をなぞる針）は、角を両側に見かけの
幅の半分ほどずつ丸める（キンクとして保存する角度を測るとき、腕を折れから $W$ の半分だけ
離すのはこのためである。後の「キンクとして保存する角度」を参照）。そのため角の回転は、中心線の上で幅 $W$ ほどの長さに広がる。中心線の点はスケルトンの
画素ごとに 1<!--n:count--> つあり、隣の点までは画素 1<!--n:count--> つ分ほどしかないので、隣の点との線分の角度は、
広がった回転のうち一部しか表さない。

同梱スキャンの実際の繊維の角でも、中心線はなめらかで、まっすぐな所では隣の点との線分の角度は
小さい。角でもこの角度は、回転を前後の何点かで分け合うのでしきい値に届かない（図 31<!--n:label--> の b の青）。

![実際の繊維の角で、隣の点との角度と折れの区間での回転を比べる](images/kink_point_angles.ja.png)

図 31<!--n:label-->: 既定の設定で解析した同梱の tunicate スキャン
（`testdata/TunicateACTOCCNF.txt`）の繊維 1<!--n:count--> 本の角。図 35<!--n:label--> と同じ繊維である。a: 角の
まわりの背景補正後の高さ（灰色）と、中心線の点（黄）。緑は、角に置いた折れの区間
（$p \pm c$）である。青は、角から $W$ 以内で隣の点との線分の角度がいちばん大きい点と、その
両隣の点を結んだ線分である。b: 中心線に沿った各点での、隣の点との線分がなす角度（青）と、
折れの区間での回転 $|T(p)|$（紫）。点線はしきい値、緑の帯は a と同じ折れの区間、両端の
灰色の帯は端から $1.5\,W$ 以内で、折れを判定しない範囲（§4.4）である。題の最後の行は、その量を作るコードで
ある。$|T(p)|$ は `KinkDetector.judge_line` が求める回転で、隣の点との線分がなす角度は判定に使わない
（この図のためだけに計算した）。

**長めの部分の両端で測ると、ゆるやかな曲がりまで拾う**

丸まった角を丸ごととらえるには、ある程度長い部分をとり、その両端で向きを比べればよい。規則は、
位置 $p$ を中心とする長さ $2c$（$c = 0.75\,W$）の部分を**折れの区間**とし、その両端の向きの差
$T(p) = \theta(p + c) - \theta(p - c)$ を、折れの区間での回転とする。探針は角の回転を中心線の上で
約 $W$ に広げるので、長さが $1.5\,W$ あれば、角の中心の位置が多少ずれても丸まった角を丸ごと
含む。図 31<!--n:label--> の b のとおり、こうして読む回転は角でしきい値を超え、まっすぐな所ではほぼ
0<!--n:analytic (a straight line does not turn)--> にとどまる。

ところがこの回転は、角が無くても、繊維が曲がっていれば生じる。半径 $R$ で曲がる部分では、
折れの区間の両端で向きが $2c/R$ ラジアン違う。半径 $3\,W$ のゆるいカーブでも 29<!--x:degrees(2 * 0.75 / 3)--> 度になり、
それより少しきついカーブでは、角が一つも無いのに、カーブ上のどの位置でも既定のしきい値
30<!--c:afm_nanofiber_analyzer/pipeline.py::ProcParams.kinkangle_deg|180 - v--> 度を超えてしまう。曲がっている所にある角も、カーブの分が上乗せされて、実際より大きく
読まれる。

**曲がりの分を、すぐ外側から見積もって差し引く**

角とゆるやかな曲がりには、見分けられる違いがある。角による回転は折れの区間の中だけで
起きるが、ゆるやかな曲がりは折れの区間の外側でも同じように続いている。そこで規則は、
折れの区間のすぐ外側の前と後ろに、長さ $f = W$ の部分（**前後の区間**）をとり、そこで繊維が
長さあたりどれだけ回っているか（**回転率**）を測る。繊維が折れの区間の中でもその回転率で
回り続けたとすれば、折れの区間での回転は「回転率 × $2c$」になるはずである。実際の回転から
これを引いた残りを、**超過回転** $E$ と呼ぶ。超過回転は、繊維のゆるやかな曲がりでは説明
できない、折れの区間の中だけで起きた回転である。式で書くと次のとおりである。

$$
T(p) = \theta(p + c) - \theta(p - c), \qquad c = 0.75\,W
$$

$$
r_{\text{L}} = \frac{\theta(p - c) - \theta(p - c - f)}{f}, \qquad
r_{\text{R}} = \frac{\theta(p + c + f) - \theta(p + c)}{f}, \qquad f = W
$$

$$
E(p) = |T(p)| - 2c \, \max\bigl(0,\ \min(\operatorname{sgn} T(p)\, r_{\text{L}},\ \operatorname{sgn} T(p)\, r_{\text{R}})\bigr)
$$

$r_{\text{L}}$ と $r_{\text{R}}$ は、前と後ろの区間の回転率である。差し引く回転率の選び方には、次の
2<!--n:count--> つの決まりがある。

- **小さいほうの回転率を使う**: 前と後ろの回転率のうち、小さいほうだけを差し引く。曲線が
  終わる所にある角では、片側は曲がっていてもう片側はまっすぐだが、それでも角だからである。
  まっすぐな側の回転率は 0<!--n:analytic (a straight line does not turn)--> なので、この角の回転はすべて残る。
- **逆向きに回る側があれば何も差し引かない**: 回転率に $T$ の符号 $\operatorname{sgn} T(p)$ を掛けて、
  折れの区間と同じ向きに回っている側だけを数える。どちらかの側が逆向きに回っていれば、
  何も差し引かない（下の「前後の区間の曲がり方が一様でない場合」を参照）。

**前後の区間の回転率が等しい場合**

前後の区間が同じ回転率で曲がるときは、その回転率を差し引く。まっすぐな部分にはさまれた角では
前後の区間が回らないので何も差し引かず、$E = T$ になる。カーブの途中の角ではカーブの分だけが
差し引かれる。一定の回転率で曲がる部分では回転をすべて差し引き、$E$ はほぼ 0<!--n:analytic (an arc turns at one rate)--> になる（図 32<!--n:label-->）。

図 32<!--n:label-->〜34<!--n:label--> の上段は繊維（幅 $W$ の灰色の帯）とその中心線で、折れの区間を緑で塗り、前後の区間を
斜線で示してある。折れの区間の前の端をピンク、後ろの端をオレンジの短い棒で示し、ピンクの破線は
前の端での中心線の接線、オレンジの破線は後ろの端での中心線の接線（両側へ延ばしてある）で、この
二本がなす角が $T$ である。黒の一点鎖線は、前の端から前後の区間の回転率のうち小さいほうのまま
曲がり続けたと仮定した中心線で、その終わりでの接線（黒の点線）とオレンジの破線がなす角が $E$ で
ある。青の × は、検出器がキンクと判定した位置である。下段は同じ線に沿った向きのグラフで、色と
斜線は上段と同じものを表す。直線は向きが一定なので、上段の接線は下段では同じ見た目の水平線
（その点での向きの高さ）になり、$T$ と $E$ はそれらの線の高さの差として、折れの区間の前の端と
後ろの端に矢印で示してある。

![三本の線の形と向き、回転 T と超過回転 E](images/kink_heading.ja.png)

図 32<!--n:label-->: 合成した 3<!--n:count--> 本の中心線（画像を通さず、線を検出器に直接渡した。見かけの幅 $W$ は
8<!--n:example--> px）。1<!--n:label--> 列目: まっすぐな部分にはさまれた角。前後の区間は回らないので何も差し引かず、
$E = T$ になる。2<!--n:label--> 列目: 半径 $4\,W$ で曲がっている所にある角。前後の区間も同じ向きに回るので
その分を差し引き、$E$ は $T$ より小さくなるが、しきい値には届く。3<!--n:label--> 列目: 一定の回転率で曲がる
部分（半径 $2\,W$。両端では曲がり方を徐々に変えてある）。$T$ はしきい値を超えるが、前後の区間も
同じ回転率で回るので回転をすべて差し引き、$E$ はほぼ 0<!--n:analytic (an arc turns at one rate)--> になる。図の下の説明文の
最後の段落は、図の量とコードとの対応である。（作図: `scripts/make_doc_figures.py`。$E$ の式が `KinkDetector.judge_line` と同じで
あることと、各線で見つかるキンクの数を、その出力と照合して確かめる。）

**前後の区間の回転率が異なる場合**

前後の区間が同じ側へ異なる回転率で曲がるときは、どちらの回転率でも中心線が曲がり続けたと
仮定できるが、規則は小さいほうの回転率を選び、その分だけを差し引く。片方がまっすぐなら小さいほうは
0<!--n:analytic (a straight line does not turn)--> で、曲線が終わる所の角のように、何も差し引かない（図 33<!--n:label-->）。

![異なる回転率で曲がる前後の区間にはさまれた角](images/kink_flank_rates.ja.png)

図 33<!--n:label-->: 40<!--n:example--> 度の角がある合成の中心線 2<!--n:count--> 本（画像を通さず、線を検出器に直接渡した。見かけの幅
$W$ は 8<!--n:example--> px）。左と中央: 角の前を半径 $3\,W$、後ろを半径 $8\,W$ で、どちらも同じ側へ曲がる同じ線。左は
規則が使わない大きいほうの前の区間の回転率で、中央は規則が使う小さいほうの後ろの区間の回転率で、
中心線を仮定した。右: 角の前を半径 $3\,W$ で曲がり、後ろはまっすぐに進む。後ろの区間の回転率を使う列
（中央と右）では、仮定した中心線を後ろの端から戻る向きに延ばし、その接線と前の端での接線がなす角を $E$
とした。どちらの端から延ばしても $E$ は同じである。折れの区間は角そのものの位置に置いてあり、検出器が
報告するキンク（×）はそれより少し手前にある。ほかの色と線の意味は図 32<!--n:label--> と同じ。図に書いた前後の区間の
回転と差し引く角度は `scripts/make_doc_figures.py` が計算し、各線で検出器が見つけるキンクの数を
`KinkDetector.judge_line` の出力と照合して確かめる。

**前後の区間の曲がり方が一様でない場合**

前後の区間の中に別の角があると、その角の回転は、区間全体で一様に曲がっているかのように読まれる。
区間の回転率は、区間の両端の向きの差を長さ $f$ で割った平均で、区間の中のどこで曲がったかを区別
しないからである。このとき規則が何を差し引くかは、もう一方の区間による。

- **もう一方の区間がまっすぐか、逆側へ曲がる**: 折れの区間と同じ向きに数えた 2<!--n:count--> つの回転率のうち
  小さいほうは 0<!--n:analytic (a straight line does not turn)--> 以下になり、何も差し引かれず、曲線が終わる所の角と同じように、角の
  回転はすべて残る（図 33<!--n:label--> の右の列）。
- **前後の区間の両方に同じ側へ折れる角がある**: どちらの回転率も大きくなり、小さいほうが繊維の
  ゆるやかな曲がりであるかのように差し引かれる。こうした隣の角が近くにある角は、しきい値を
  下回ることがある（図 34<!--n:label-->）。

本ソフトウェアの著者 2<!--n:count--> 人が、検出器の出力を見ずに互いに独立に付けたキンクの印
（[個別データでの評価](validation.ja.md) §4.19）で、2<!--n:count--> 人とも明瞭なキンクとした角のうち、前後の区間の両方が
同じ側へ曲がるものは 5<!--m:kink_neighbour_flanks.both_same--> か所で、規則はそのうち 4<!--m:kink_neighbour_flanks.both_same_found--> か所を見つける
（[個別データでの評価](validation.ja.md) §4.20）。

![前後の区間の中に隣の角がある角](images/kink_neighbour_corners.ja.png)

図 34<!--n:label-->: 左に 60<!--n:example--> 度ずつ折れる角が 3<!--n:count--> つ 1.25<!--n:example--> W 間隔で並び、隣の角が前後の区間それぞれの中央に入って、
前後の区間の両方に同じ側へ折れる角がある合成の中心線（画像を通さず、線を検出器に直接渡した。見かけの幅
$W$ は 8<!--n:example--> px）。折れの区間は真ん中の角に置いてある。色と線の意味は図 32<!--n:label--> と同じ。図に書いた
前後の区間の回転と差し引く角度は `scripts/make_doc_figures.py` が計算し、各線で検出器が見つける
キンクの数を `KinkDetector.judge_line` の出力と照合して確かめる。両隣の角（×）はキンクと
判定される。どちらも外側の区間がまっすぐなので、小さいほうの回転率がほぼ 0<!--n:approximate zero, no measured value--> になり、ほとんど
何も差し引かれないからである。キンクにならないのは真ん中の角だけである。

**繊維の形を何も仮定しない**

超過回転は、折れの区間を、そのすぐ外側で測ったその繊維自身の回転とだけ比べる。繊維が
どんな形かは仮定していない。折れの区間と前後の区間で向きが一定の割合で変わっていれば、
繊維がほかの所でどう曲がっていても、超過回転はちょうど 0<!--n:analytic (T equals 2c times the flank rate)--> になる。規則が読む長さ
（$2c + 2f$、幅 3.5<!--x:2 * 0.75 + 2 * 1--> 本分）のあいだで回転率があまり変わらなければ、超過回転は小さいままで
ある。一方、まっすぐな腕にはさまれた角は、回転をすべて残す。なめらかにする幅、折れの区間、
前後の区間はどれも $W$ の倍数なので、サンプリング間隔（nm/px）が違っても、どの繊維もその繊維の幅を
単位にして同じように読まれる。

**しきい値を超えた折れをキンクとする**

しきい値は、折れの内角で表す。内角は折れの内側の角度で、まっすぐなら 180<!--n:definition--> 度、
鋭く折れるほど小さい。内角 $\phi_{\text{max}}$ の折れは、向きを $180^\circ - \phi_{\text{max}}$
だけ変える。そこで折れは

$$
E \ge 180^\circ - \phi_{\text{max}}
$$

のときキンクと判定する。$\phi_{\text{max}}$ は `kinkangle_deg`（既定
150<!--c:afm_nanofiber_analyzer/pipeline.py::ProcParams.kinkangle_deg--> 度）なので、既定では超過回転が 30<!--c:afm_nanofiber_analyzer/pipeline.py::ProcParams.kinkangle_deg|180 - v--> 度以上必要である。`pipeline.build_stages` が、
検出器に渡す前にラジアンに直す。形式 1.0<!--n:bundle format version--> のバンドルに使う折れ線規則（§4.6）も、同じ
`kinkangle_deg` を内角のしきい値として読む。キンクとして*保存する*角度は、これとは別に、
折れの両側の腕の向きから測る（後の「キンクとして保存する角度」を参照）。

**実際の繊維で、検出器が行う順に見る**

検出器（`KinkDetector.judge_line`）は次の順に処理する。同梱スキャンの繊維 1<!--n:count--> 本でたどったものを
図 35<!--n:label--> に示す。

![同梱スキャンの繊維一本にキンク規則を当てはめる](images/kink_real_fiber.ja.png)

図 35<!--n:label-->: 既定の設定で解析した同梱の tunicate スキャン
（`testdata/TunicateACTOCCNF.txt`）の繊維 1<!--n:count--> 本。各パネルの題の最後の行は、その量を作るコードである。

- **中心線と幅を受け取る**（a、b）: §4.2 で置いた中心線と、同じ断面から測った見かけの幅
  $W$ を使う。折れの区間は幅 1.5<!--c:afm_nanofiber_analyzer/kink_detector.py::_CORE_WIDTHS|2 * v--> 本分、前後の区間はそれぞれ幅 1<!--n:count--> 本分の長さになる。
- **向きを求める**（c）: 角で向きは下がるが、段にはならない。探針が角を丸め、なめらかに
  する処理がさらに広げるからである。腕の上でも、向きは数度ほど揺れる。
- **候補の位置を選ぶ**（d）: 検出器は、角がどこにあるかを知らない。曲率 $|d\theta/ds|$（向きが
  長さあたりに変わる速さ）が極大になる位置と、$|T|$ が極大になる位置を候補にする。ただし
  後者は、超過回転が同じ以上の、曲率の極大の候補が 0.75<!--c:afm_nanofiber_analyzer/kink_detector.py::_SUPPRESS_WIDTHS--> $W$ 以内にある所では採らない
  （後の「候補の探し方」）。d はどの位置でも $|T|$ と $E$ を描いているが、検出器が判定するのは
  候補の位置だけである。
- **候補ごとに回転と超過回転を計算する**（b、c）: この繊維の角では、前後の区間のうち前の
  区間（c の左の青い帯）が、折れの区間での回転とはわずかに逆向きに回っているので、何も差し引かず、c の破線は水平で、$E = T$ になる。$|T|$ か
  $E$ が一定の探索の下限に届かない候補は捨て、0.75<!--c:afm_nanofiber_analyzer/kink_detector.py::_SUPPRESS_WIDTHS--> $W$ より近い候補どうしは超過回転の
  大きいほうだけを残す（どちらも後で述べる）。
- **しきい値と比べる**（d）: $E$ がしきい値に届いた候補をキンクとする。ただし端から
  1.5<!--c:afm_nanofiber_analyzer/kink_detector.py::END_MARGIN_WIDTHS--> $W$ 以内の折れは判定しない（§4.4。d の灰色）。この繊維でしきい値に届くのは角だけで、
  ほかの位置の $|T|$ はしきい値よりずっと小さい。

コードでは、`_heading_profile` が点の取り直し・向きの計算・なめらかにする処理を
行い、`excess_profile` が任意の位置で $T$ と $E$ を計算する。端の近くでは前後の
区間が切れて短くなるが、割る長さは $f$ のままである。そのぶん前後の区間の
回転率は小さく見積もられ、差し引く量も小さくなる。前後の区間を打ち切る位置は中心線の端
そのものではなく、向きを求めた最初と最後の点（後の「腕のなす角の計算のしかた」の
$s_0$ と $s_1$）である。向きは、中心線の上に 0.5<!--c:afm_nanofiber_analyzer/kink_detector.py::_HEADING_STEP_PX--> px おきに取った点の隣どうしを
結ぶ向きで、その中点に置く。そのため最初の点は始まりの端から 0.25<!--x:0.5 / 2--> px、最後の点は
終わりの端から 0.25〜0.75<!--x:[0.5 / 2, 0.5 * 1.5]--> px 内側にある。この端からの距離を $\delta$ とする
（$0.25 \le \delta < 0.75$ px）。
折れの中心から前後の区間の外側の端までの
距離は $c + f = 1.75\,W$ で、端から $1.5\,W$ 以内の折れは判定しない（§4.4）。そのため、判定する
折れのうちこの影響を受けるのは、端から $1.5\,W$〜$1.75\,W + \delta$ にあるものだけである。
前後の区間が切れる長さは最大 $0.25\,W + \delta$ で、切れた区間の回転率は、その長さの
$f$（$= W$）に対する割合だけ小さく見積もられる。その割合は最大で
$(0.25\,W + \delta)/W = 1/4 + \delta/W$ で、$W$ が $\delta$ より十分大きければおよそ $1/4$ である。
差し引く量が小さくなれば $E$ はそのぶん大きくなるので、この範囲の折れは、端から離れた
同じ形の折れよりキンクと判定されやすくなることがある。

折れは、しきい値ではなく、超過回転の固定の**探索の下限** $F$ まで探す。$F$ は
`_SEARCH_FLOOR_DEG` = 10<!--c:afm_nanofiber_analyzer/kink_detector.py::_SEARCH_FLOOR_DEG--> 度で、しきい値の超過回転のほうが低ければそちらである
（`search`）。位置 $p$ を折れとして残すのは、次の
条件をすべて満たすときだけである。

- 両端から $c$ 以上離れている。これより端に近いと、折れの区間が中心線からはみ出して
  $T$ を計算できない（§4.4 の $1.5\,W$ は、計算できた折れのうち、どこまでを
  判定するかの範囲である）。
- $|T(p)|$ が $F$ 以上である。$E$ は $|T|$ を超えないので、この条件は次の
  条件から自動的に満たされる。それでも挙げるのは、コードがこの条件も調べて
  いるからである。`excess_at` は $T$ と $E$ を一緒に計算したあと、$E$ より先に $|T|$ を
  $F$ と比べる。また、後の「候補の探し方」で説明する $|T|$ そのものの極大は、
  $F$ 以上のものだけを候補にするので、そこではこの条件が、$E$ を計算する前に
  候補を絞る。
- $E(p)$ が $F$ 以上である。

残した折れのうち、$E(p)$ がしきい値とノイズ床（後の「尺度とノイズ床」で説明する。
既定ではノイズ床を使わず、0<!--c:afm_nanofiber_analyzer/kink_detector.py::NOISE_SIGMAS--> である）の両方以上のものを**キンク**とする。
残りは捨てる。それでも探す深さには意味がある。$F$ は後の「候補の探し方」の曲率の
下限も決めるため、$F$ が低いほど候補が増え、しきい値を超える折れをどの候補が
代表するかがそれによって変わりうる。

しきい値は、ラジアンで表した $\pi - \phi_{\text{max}}$（`turn_threshold`）である。

```python
# source: afm_nanofiber_analyzer/kink_detector.py::_CORE_WIDTHS, _FLANK_WIDTHS, _HEADING_SIGMA_WIDTHS
# 折れの区間の半分の長さ c（W の何倍か）
_CORE_WIDTHS = 0.75
# 前後の区間の長さ f（W の何倍か）
_FLANK_WIDTHS = 1.0
# 向きをならすガウス関数の標準偏差（W の何倍か）
_HEADING_SIGMA_WIDTHS = 0.25
```

```python
# source: afm_nanofiber_analyzer/kink_detector.py::_heading_profile
# 同じ位置に重なった点を除く
seg = np.hypot(np.diff(x), np.diff(y))
keep = np.concatenate([[True], seg > 1e-9])
# 残した各点が、元の中心線の何番目の点か
orig = np.nonzero(keep)[0]
x, y = x[keep], y[keep]
if x.size < 2:
    return None
# 各点までの弧長
s = np.concatenate([[0.0], np.cumsum(np.hypot(np.diff(x), np.diff(y)))])
length = float(s[-1])
# 弧長で等間隔に点を取り直す
su = np.arange(0.0, length + 1e-9, _HEADING_STEP_PX)
if su.size < 2:
    return None
# np.interp は、弧長 s の点の座標を直線で結び、弧長 su での値を読む
xu = np.interp(su, s, x)
yu = np.interp(su, s, y)
# 隣どうしの点を結ぶ向き（一周したところで値が跳ばないようにつなぐ）
theta = np.unwrap(np.arctan2(np.diff(yu), np.diff(xu)))
# その向きの位置は、隣どうしの点の中間
sm = su[:-1] + 0.5 * _HEADING_STEP_PX
# 向きをガウス関数でならす
heading = _smooth_extrapolated(
    theta, _HEADING_SIGMA_WIDTHS * width / _HEADING_STEP_PX,
)
return orig, s, length, sm, heading
```

```python
# source: afm_nanofiber_analyzer/kink_detector.py::KinkDetector.judge_line
width = float(width_px)
# 折れの区間の半分の長さ c と、前後の区間の長さ f
c = _CORE_WIDTHS * width
f = _FLANK_WIDTHS * width
# 弧長で取り直した点での、ならした向き
profile = _heading_profile(x, y, width)
# 省略：向きが求められなければ何も判定しない
...
# 各点の弧長 s と元の番号 orig、中心線の長さ、向きを置いた位置 sm と、そこでのならした向き heading。本文の位置 s にあたるのは sm
orig, s, length, sm, heading = profile
# 省略：短すぎる中心線では何も判定しない。橋渡し部（§4.4）の弧長の範囲を求める
...
# 超過回転で表したしきい値と、探索の下限 F
turn_threshold = max(np.pi - float(self.threshold_angle_from_decomposed_indices), 0.0)
search = min(np.radians(_SEARCH_FLOOR_DEG), turn_threshold)
# 曲率と、候補に採る曲率の下限。np.gradient は向きを弧長で微分する（両端以外では、前後の点の差を間隔の二倍で割る）
curvature = np.abs(np.gradient(heading, _HEADING_STEP_PX))
curvature_floor = _CURVATURE_FLOOR_FRAC * search / (2.0 * c)
# この距離より近い候補どうしは、一つの折れとみなす
radius = _SUPPRESS_WIDTHS * width
# 位置 p での、折れの区間の回転 T と超過回転 E
def excess_profile(p: NDArray) -> Tuple[NDArray, NDArray]:
    # 折れの区間の回転 T。np.interp は、sm の位置の向きを直線で結び、指定した位置での値を読む（sm の範囲の外では端の値）
    core = np.interp(p + c, sm, heading) - np.interp(p - c, sm, heading)
    sense = np.sign(core)
    # 前後の区間の回転率（中心線の端で短くなった区間も f で割る）
    left = (np.interp(p - c, sm, heading)
            - np.interp(np.maximum(sm[0], p - c - f), sm, heading)) / f
    right = (np.interp(np.minimum(sm[-1], p + c + f), sm, heading)
             - np.interp(p + c, sm, heading)) / f
    # 折れと同じ向きに数えた二つの回転率のうち、小さいほう（負なら零）
    background = np.maximum(0.0, np.minimum(sense * left, sense * right))
    # E は、|T| から、その率で折れの区間の長さだけ曲がった分を引いたもの
    return core, np.abs(core) - 2.0 * c * background
# 両端から c 以上離れた位置
grid = sm[(sm >= c) & (sm <= length - c)]
# 省略：ノイズ床を求める（既定では使わない）
...
# キンクとする水準：しきい値とノイズ床の大きいほう
kink_level = max(turn_threshold, floor)
# 位置 p の超過回転。折れとして残す条件を満たさなければ None
def excess_at(p: float) -> Optional[float]:
    # 両端から c 以上離れていること
    if p < c or p > length - c:
        return None
    core, excess = excess_profile(np.array([p]))
    # |T| が F 以上であること
    if abs(float(core[0])) < search:
        return None
    excess = float(excess[0])
    # E が F 以上であること
    return excess if excess >= search else None
```

```python
# source: afm_nanofiber_analyzer/kink_detector.py::_SEARCH_FLOOR_DEG
# 探索の下限 F（度）
_SEARCH_FLOOR_DEG = 10.0
```

コードの `self.threshold_angle_from_decomposed_indices` は、`kinkangle_deg` をラジアンに直した値で
ある（`pipeline.build_stages` が渡す）。名前は §4.6 の折れ線の規則の引数と同じだが、
ここでは超過回転のしきい値 180<!--n:definition--> 度 − `kinkangle_deg`（`turn_threshold`）を作るのに使う。
`_smooth_extrapolated` は、向きの列をガウス関数でならす前に、列の両端の先を直線で
延ばしておく補助関数である。端の値をそのままくり返して延ばすと、ならしたときに端の
値が内側の値に引っぱられるが、直線で延ばせば、まっすぐな端はならしても変わらない。
`_SUPPRESS_WIDTHS`（$0.75\,W$）は、次の
「候補の探し方」で、2<!--n:count--> つの候補を同じ折れとみなす距離である。

#### 候補の探し方

$E$ は、候補の位置でだけ計算する。候補は 2<!--n:count--> 種類ある。

- **曲率がまわりより大きくなる点（曲率の極大）**: 曲率とは、向きが長さあたりに
  変わる速さ $|d\theta/ds|$ のことである。曲率の極大のうち、下限以上のものを候補に
  する。下限は、探索の下限ちょうどの折れが折れの区間全体で持つ平均の曲率の半分、つまり
  $0.5 \times F / (2c)$ である
  （`_CURVATURE_FLOOR_FRAC` = 0.5<!--c:afm_nanofiber_analyzer/kink_detector.py::_CURVATURE_FLOOR_FRAC-->）。
- **$|T|$ そのものの極大**: ただし、$0.75\,W$ 以内に、上の曲率の極大から採った
  候補のうち超過回転が同じかそれより大きいものが無い場所だけに加える。ノイズで曲率の山が 2<!--n:count--> つに割れてしまった角や、
  回転がそのまま曲線へ続いていく角では、真ん中に曲率の極大が 1<!--n:count--> つも無いから
  である。両端から $c$ 以上離れた点（`grid`）の上で探す。
  締め出すのは、より強い曲率の極大の候補だけである。近くに採った候補があれば
  何でも締め出すとすると、低い探索の下限が採る、角のそばの弱い曲率の極大が、角
  そのものの $|T|$ の極大を締め出し、折れをその弱い位置で判定させてしまう。そうなると、
  どの位置が角を代表するかが $F$ によって変わる。

$0.75\,W$ より近い候補どうしは、1<!--n:count--> つの折れとみなす。候補を超過回転の大きい
順に処理するので、そうした組の中では超過回転がいちばん大きいものが残る。

```python
# source: afm_nanofiber_analyzer/kink_detector.py::KinkDetector.judge_line
# 候補その一：曲率の極大のうち、曲率の下限以上のもの
fine: List[Tuple[float, float]] = []
for i in range(1, curvature.size - 1):
    if (curvature[i] >= curvature[i - 1] and curvature[i] > curvature[i + 1]
            and curvature[i] >= curvature_floor):
        excess = excess_at(float(sm[i]))
        if excess is not None:
            fine.append((excess, float(sm[i])))
# 候補その二：|T| の極大。ただし、超過回転が同じ以上の曲率の極大の候補が近くにある所は除く
coarse: List[Tuple[float, float]] = []
if grid.size >= 3:
    # 両端から c 以上離れた各位置での |T|
    window_turn = np.abs(np.interp(grid + c, sm, heading)
                         - np.interp(grid - c, sm, heading))
    for i in range(1, grid.size - 1):
        if (window_turn[i] >= window_turn[i - 1]
                and window_turn[i] > window_turn[i + 1]
                and window_turn[i] >= search):
            p = float(grid[i])
            excess = excess_at(p)
            if excess is not None and all(
                    abs(p - q) > radius or e < excess for e, q in fine):
                coarse.append((excess, p))
# 超過回転の大きい順に見て、残した候補のどれからも radius より遠いものだけを残す
kept: List[Tuple[float, float]] = []
for excess, p in sorted(fine + coarse, key=lambda t: -t[0]):
    if all(abs(p - q) > radius for _, q in kept):
        kept.append((excess, p))
```

#### キンクとして保存する角度

キンクかどうかを決めるのは角度ではなく $E$ なので、保存された角度が
`kinkangle_deg` 以下になるとは限らない。

バンドルにキンクの角度として保存する値（`ka`）は、180<!--n:definition--> 度から超過回転を引いた値では
ない。折れの両側にのびる 2<!--n:count--> 本の部分（この節では**腕**と呼ぶ）がなす内角である（`KinkDetector.judge_line`）。各腕の向きは、折れの位置から $W$ の
半分だけ離れたところ（探針が折れを丸めてしまう範囲の外側）から、$W$ 1<!--c:afm_nanofiber_analyzer/kink_detector.py::_ARM_LENGTH_WIDTHS--> 個分の長さの
区間で平均した向きである。区間は次の折れの手前で打ち切る。こうして、近くにある
次の折れ（たとえば、2<!--n:count--> つの折れが向きを戻し合って段差をつくるときの 2<!--n:label--> つ目の折れ）
の曲がりが、腕の向きに入り込まないようにする（図 36<!--n:label-->）。判定に使った超過回転も、
角度の隣に保存する（§4.5）。

![段差をつくる一対の折れと、最初の折れの腕](images/kink_arms.ja.png)

図 36<!--n:label-->: それぞれ 45<!--n:example--> 度曲がる 2<!--n:count--> つの折れが段差をつくる、合成の中心線（画像を通さず、
線を検出器に直接渡した。見かけの幅 $W$ は 8<!--n:example--> px、折れの間隔は $1.375\,W$）。
青が 1<!--n:label--> つ目の折れの左の腕、橙が右の腕で、右の腕は 2<!--n:label--> つ目の折れの手前
（$p_{\text{next}} - g$）で打ち切ってある。点線は、打ち切らなかった場合の右の腕である。
打ち切らないと、腕の向きに 2<!--n:label--> つ目の折れの曲がりが入り込み、角度は描いた角より
大きく（浅く）読まれる。図の上に、描いた角の内角、保存された角度、打ち切らなかった
場合の角度を示す。（作図: `scripts/make_doc_figures.py`。腕から読んだ角度を、
`KinkDetector.judge_line` が保存する角度と照合して確かめる。）

**腕のなす角の計算のしかた**

中心線の上で、弧長の位置 $p$ にある折れを考える。$g = 0.5\,W$（`_ARM_GAP_WIDTHS`）、$a = 1.0\,W$
（`_ARM_LENGTH_WIDTHS`）とすると、2<!--n:count--> 本の腕は次の弧長の区間である。

$$
A_{\text{L}} = \bigl[\max(s_0,\ p - g - a,\ p_{\text{prev}} + g),\ p - g\bigr],
\qquad
A_{\text{R}} = \bigl[p + g,\ \min(s_1,\ p + g + a,\ p_{\text{next}} - g)\bigr]
$$

ここで、

- $s_0$ と $s_1$ は、向きを求めた最初の点と最後の点の位置である（始まりの端から
  0.25<!--x:0.5 / 2--> px、終わりの端から 0.25〜0.75<!--x:[0.5 / 2, 0.5 * 1.5]--> px 内側）。
- $p_{\text{prev}}$ と $p_{\text{next}}$ は、候補を 1<!--n:count--> つにまとめた後に残った折れのうち、
  超過回転がキンクの水準に届いたもの（端のそばで判定しなかったものも含む）で、前後で
  いちばん近いものである。無ければ、その項は使わない。キンクの水準に届かない
  折れは腕を区切らない。

各腕の向き $\bar\theta$ は、区間の中に等間隔に取った 16<!--n:literal in the quoted code--> 点で、なめらかにした後の
向きを読み、平均したものである。内角は

$$
\phi = \max\bigl(0,\ \pi - |\bar\theta_{\text{R}} - \bar\theta_{\text{L}}|\bigr)
$$

である。どちらかの区間が $0.25\,W$（`_ARM_MIN_WIDTHS`）より短いとき、つまり
2<!--n:count--> つの折れが近すぎて間に腕が取れないときは、代わりに $\phi = \pi - E$ を保存
する。そのため `ka` には、腕から読んだ角度と、$\pi - E$ の角度の 2<!--n:count--> 種類が混ざる。
どちらで求めたかを示す印は保存されない。ただし、各キンクの超過回転 $E$ も `ke` として
一緒に保存されるので、`ka` が $\pi - $`ke` と一致するかどうかで確かめられる。
角度は最後に $[10^{-6},\ \pi - 10^{-6}]$ rad の範囲に収め、ラジアンのまま `ka` に
書き込む。折れの位置は、弧長で $p$ にいちばん近い中心線の点とし、キンクの位置
（`kp`）には、その点に対応するスケルトンの画素を書く。2<!--n:count--> つの折れが同じ点に
重なったときは、超過回転の大きいほうを残す。

両腕の向きの差には、折れ自体の回転に加えて、両腕の中心の間での繊維自体の回転も
含まれる。腕が打ち切られなければ両腕の中心は $2\,W$ 離れており、後者は差し引かれない。
そのため、折れの前後で半径 $R$ で曲がる繊維では、繊維が折れと同じ向きに曲がるとき
$\phi$ は折れでの接線のなす角よりおよそ $2W/R$ rad 鋭くなり、逆向きに曲がるときは同じだけ
鈍くなる（計測は[個別データでの評価](validation.ja.md) §4.5）。

`measure.compute_fiber_stats` は角度を度に直し（`FiberStats.kink_angles_deg`）、
繊維ごとの値を書き出す CSV にはこの値が入る。1<!--n:count--> 本の繊維に沿ったキンクはそれぞれ
別の欠陥であり、1<!--n:count--> つの性質を繰り返し測ったものではないので、その角度から繊維ごとの
値は作らない。GUI03（多くの画像の繊維の値を集めて、グループどうしで比べる画面）は、
キンクの角度を比べない。

```python
# source: afm_nanofiber_analyzer/kink_detector.py::_ARM_GAP_WIDTHS, _ARM_LENGTH_WIDTHS, _ARM_MIN_WIDTHS
# 折れと腕の間の隙間 g（W の何倍か）
_ARM_GAP_WIDTHS = 0.5
# 腕の長さ a（W の何倍か）
_ARM_LENGTH_WIDTHS = 1.0
# 腕の最短の長さ（W の何倍か）
_ARM_MIN_WIDTHS = 0.25
```

```python
# source: afm_nanofiber_analyzer/kink_detector.py::_arm_interior_angle
# 隙間 g と腕の長さ a
gap = _ARM_GAP_WIDTHS * width
arm = _ARM_LENGTH_WIDTHS * width
# 左の腕：向きを求めた最初の点と、前の折れから g の所で打ち切る
left_lo = max(float(sm[0]), p - gap - arm)
if prev_bend is not None:
    left_lo = max(left_lo, prev_bend + gap)
left_hi = p - gap
# 右の腕：向きを求めた最後の点と、次の折れの g 手前で打ち切る
right_lo = p + gap
right_hi = min(float(sm[-1]), p + gap + arm)
if next_bend is not None:
    right_hi = min(right_hi, next_bend - gap)
# どちらかの腕が短すぎれば、角度は求めない
shortest = _ARM_MIN_WIDTHS * width
if left_hi - left_lo < shortest or right_hi - right_lo < shortest:
    return float("nan")
# 腕の向き：区間の中に等間隔に取った点で読んだ向きの平均
def mean_heading(lo: float, hi: float) -> float:
    return float(np.mean(np.interp(np.linspace(lo, hi, 16), sm, heading)))
# 内角 φ
turn = abs(mean_heading(right_lo, right_hi) - mean_heading(left_lo, left_hi))
return max(np.pi - turn, 0.0)
```

```python
# source: afm_nanofiber_analyzer/kink_detector.py::KinkDetector.judge_line
# §4.4：判定しない、両端のそばの範囲
margin = END_MARGIN_WIDTHS * width
# 腕を区切る折れ：残した折れのうち、キンクの水準に届いたものすべて
positions = sorted(q for e, q in kept if e >= kink_level)
# 省略：結果の一覧を用意する
...
for excess, p in kept:
    # 弧長で p にいちばん近い中心線の点
    index = int(orig[int(np.argmin(np.abs(s - p)))])
    # 二つの折れが同じ点に重なったら、先に来た（超過回転の大きい）ほうを残す
    if index in taken:
        continue
    taken.add(index)
    # キンクの水準に届かない折れは、どこにも残さない
    if excess < kink_level:
        continue
    # §4.4：端のそばの折れは判定しない
    if not margin <= p <= length - margin:
        unjudged.append((index, UNJUDGED_NEAR_END))
    # §4.4：折れの区間が橋渡し部にかかる折れは、判定すると選ばれていなければ判定しない
    elif not judge_bridges and any(
            a <= p + c and b >= p - c for a, b in bridges):
        unjudged.append((index, UNJUDGED_AT_BRIDGE))
    else:
        # それ以外はキンク：前後でいちばん近い、腕を区切る折れまでで腕を取り、内角を角度にする
        before = [q for q in positions if q < p]
        after = [q for q in positions if q > p]
        angle = _arm_interior_angle(
            sm, heading, p, width,
            max(before) if before else None,
            min(after) if after else None,
        )
        # 腕が取れなければ、π − E を角度にする
        if not np.isfinite(angle):
            angle = np.pi - excess
        kinks.append((index, angle, excess))
# 中心線の点の順に並べる
kinks.sort()
unjudged.sort()
# 角度を、零と π からわずかに内側の範囲に収める
def columns(bends):
    indices = np.array([k for k, _, _ in bends], dtype=np.intp)
    angles = np.clip(
        np.array([a for _, a, _ in bends], dtype=np.float64),
        _MIN_INTERIOR_ANGLE, np.pi - _MIN_INTERIOR_ANGLE,
    )
    return indices, angles, np.array([e for _, _, e in bends], dtype=np.float64)
kink_indices, kink_angles, kink_excess = columns(kinks)
```

キンクの水準に届かない折れは、どこにも残さず、判定しなかった折れとしても報告しない。

```python
# source: afm_nanofiber_analyzer/measure.py::compute_fiber_stats
# 角度をラジアンから度に直す
angles = tuple(float(np.degrees(a)) for a in f.kink_angles)
```

#### 尺度とノイズ床

規則の長さはすべて $W$ の何倍かで決まる。$W$ は、画像で見分けられる
細かさの限界（分解能）でもある。探針はどの繊維もおよそ $W$ の幅に広げて写すので、
繊維そのものがどれほど鋭く折れていても、角は中心線の上でおよそ $W$ の長さに
広がる。それよりずっと近い 2<!--n:count--> つの折れは、見分けられない。したがって、$W$ が
十分な画素数で写っている限り、同じ繊維を別のサンプリング間隔（nm/px）で撮っても、同じ
物差しで判定することになる。探針についてはこれが成り立たない。$W$ には探針による
広がりも含まれる（§4.2）ため、同じ繊維でも先端の鈍い探針で撮れば $W$ が大きくなり、
規則のどの長さも繊維のより長い区間にわたる。そのため、別の探針で撮った走査どうしの
キンクの結果は、サンプリング間隔（nm/px）が同じでも同じ物差しで判定されてはいない。ただし、それぞれの長さを $W$ の何倍に
するかは理論から一つに決まるものではない。**目視基準**（同梱のスキャンの高さ画像に、
AI コーディングエージェントがはっきりしたキンクの印を付けた参照データ）で確かめた、
経験的な値である（[個別データでの評価](validation.ja.md) §4.4）。

$W$ ではなく画素の数で決まっているのは、次のものである。

- $W$ を測る手順の中の長さ: 幅を測るときに最初に断面を読む範囲（トラックから
  ±12<!--c:afm_nanofiber_analyzer/centerline.py::_WIDTH_SEARCH_PX--> px）と、その範囲を広げるときの上限（±96<!--c:afm_nanofiber_analyzer/centerline.py::_WIDTH_SEARCH_MAX_PX--> px。上限までの間でどこまで広げるかは
  $W$ で決まる。§4.2 の手順 1<!--n:label-->）、$W$ を測れなかったときの代わりの値 `centerline.FALLBACK_WIDTH_PX`
  （8<!--c:afm_nanofiber_analyzer/centerline.py::FALLBACK_WIDTH_PX--> px）など
- 点を取る間隔: 断面は 0.25<!--c:afm_nanofiber_analyzer/centerline.py::_WIDTH_STEP_PX--> px、向きは 0.5<!--c:afm_nanofiber_analyzer/kink_detector.py::_HEADING_STEP_PX--> px

`kink_decompose_px` は、この規則では使わない。使うのは形式 1.0<!--n:bundle format version--> のバンドルの
折れ線規則だけである（§4.6）。

**中心線ごとのノイズ床（既定では無効）**

ノイズ床とは、ノイズだけでも出てしまう
大きさの目安のことである。中心線ごとにこれを決める仕組みも用意してある
（`NOISE_SIGMAS`、`KinkJudgement.noise_excess`）。中心線全体で超過回転がどれくらい
ばらつくかを、中央絶対偏差（中央値からのずれの絶対値の中央値）の 1.4826<!--n:literal in KinkDetector.judge_line; MAD to Gaussian standard deviation--> 倍
（ばらつきが正規分布なら、その標準偏差にあたる）として求め、折れの超過回転が
そのばらつきの `NOISE_SIGMAS` 倍を超えることを求めるものである。既定では**無効**である（`NOISE_SIGMAS` = 0<!--c:afm_nanofiber_analyzer/kink_detector.py::NOISE_SIGMAS-->）。
無効にした理由は [個別データでの評価](validation.ja.md) §4.7 にある。

### 4.4 端のそばの折れは判定せずに示す

超過回転がしきい値に届いた折れでも、中心線の端から $1.5\,W$ 以内に中心があるものは、
**判定しない**（キンクとして数えない）。理由は 2<!--n:count--> つある。

- 端から $1.5\,W$ 以内では、キンクとして保存する角度の、端の側の腕（折れの
  0.5<!--c:afm_nanofiber_analyzer/kink_detector.py::_ARM_GAP_WIDTHS--> $W$ 先から 1.0<!--c:afm_nanofiber_analyzer/kink_detector.py::_ARM_LENGTH_WIDTHS--> $W$ の区間。§4.3 の「キンクとして保存する角度」）が、中心線の
  端で切られて短くなる。
- トラックの端には、繊維の本当の端のほかに、§4.1 の `imp_tools.remove_bp` が交差の
  ところで切った切り口もある。切り口では、中心線が分岐のところの裾につられて
  曲がることがある。

この $1.5\,W$ という範囲は、経験的に選んだ値である
（[個別データでの評価](validation.ja.md) §4.9）。

こうした折れも、捨てずに残しておく。`KinkDetector.kinks_on_line` はこれを別にして
返し、バンドルにも別に保存する（`up`）。各繊維には `Fiber.unjudged_indices` として
渡る。GUI04 はこれを灰色の中が空いた丸で描く。こうして、「しきい値に届いたが、端に
近いので判定しなかった」ものと、「しきい値に届かなかった」もの（保存しない）を
区別できる。キンクの数・密度・角度は、
GUI04 の一覧でも CSV でも、判定したキンクだけから求め、判定しなかった折れは入れない。
判定しなかった折れの数は、キンクとは別に、GUI04 の一覧の `unjudged` 列と CSV の
`unjudged_count` 列に出す。

GUI04 では、繊維を連結したときと、高さによる絞り込みをしたときに、組み立て直した
繊維に同じ規則をもう一度かける。高さによる絞り込みとは、高さの範囲を指定し、
その範囲に入る部分だけを繊維から取り出す機能である
（`fiber_connector.filter_fibers_by_height`）。連結した繊維が切り口をつなげば、その
折れはもう端のそばではなくなり、判定される。反対に、高さによる絞り込みは繊維を
切るので、新しくできた端のそばの折れは判定されなくなる。

連結した繊維には橋渡し部もある。連結処理が断片の間の隙間に引く直線で、そこでは
繊維を観測していない（`afm_nanofiber_analyzer/fiber_connector.py`）。その角は画像で見えたものではなく連結に
よって生じるので、折れの区間が橋渡し部にかかる折れを判定するかはユーザーが選び、連結と一緒に
保存する（`ConnectParams.judge_bridge_kinks`。既定はオン）。オフのとき、そうした
折れは理由 `UNJUDGED_AT_BRIDGE` の判定しない折れとして返る。判定しなかった各折れの理由は
`KinkJudgement.unjudged_reasons` にある。橋渡し部で判定しなかった折れ（上のコード片の `bridges` の判定）は、GUI04 がマゼンタの中が空いた菱形で描く。バンドルを書く
解析は断片を連結しないので、バンドルがこうした折れを持つことはない。橋渡し部が
あるのは、断片をつないで組み立てた繊維だけである。どの断片をどの順につなぐか（連結プラン）は、
GUI04 の自動連結や手動連結で決まり、GUI04 はそれをもとに繊維を組み立てる。保存すると連結プランは
`<stem>_connect.json` に記録され、GUI03 と `afm_nanofiber_analyzer/measure.py` は、この記録から
同じ繊維を、探索をやり直さずに組み立て直す（`measure.curate_fibers`）。橋渡し部の折れを判定するか
どうかによらず、橋渡し部は
キンク密度の分母の長さから除く（[GUI04 のファイバー計測](gui04_measurements.ja.md) §3.9）。

### 4.5 キンクのしきい値も結果と一緒にバンドルに保存する

キンクのパラメータは、解析時の設定としてバンドルの中に書き込まれ（`params`）、
後で `bundle_schema.kink_params_from_meta` がそれを読み出す（`afm_nanofiber_analyzer.measure` がバンドルを
開くときに読み、`fiber_tracking_image.FiberTrackingImage` に渡す）。バンドルを開いた後で
キンクを計算し直すときは、このうち `kinkangle_deg` を必ず使う。バンドルに入っていない
トラック（交差をまたいで連結した
繊維や、高さによる絞り込みで切り出した繊維の一部）でキンクを計算し直す
ときは、保存してあるキンクの点を生んだのと同じ規則を使わなければならないから
である。その規則を、保存したキンクと一緒に持ち運べる場所は、バンドルしかない。
`kink_decompose_px` も読み出すが、使うのは形式 1.0<!--n:bundle format version--> のバンドルのときだけである
（§4.6）。

キンクのパラメータを `_param.json`（バンドルの隣に置くファイル）から読まないのは、わざとで
ある。このファイルは解析の*入力*であり、解析の後でも書き換えられる。そこから
読むと、解析をやり直していないのに、ファイルを書き換えただけで連結した繊維の
キンクが変わってしまう。

バンドルは、各キンクの角度 `ka` の隣に、判定に使った超過回転（`ke`、
`KinkJudgement.kink_excess`）も保存する。角度は折れの形を表し、超過回転は規則が
実際に試した量を表す。両方あれば、規則を実行し直さなくても、各キンクがしきい値
をどれだけ超えていたかを確かめられる。

### 4.6 古い形式（1.0）のバンドルで使う折れ線の規則

形式 1.0<!--n:bundle format version--> のバンドルのキンクは、スケルトントラックの上で、折れ線規則によって
判定されている。`KinkDetector._binary_decompose_simple` が、**Douglas–Peucker** 法
（Douglas と Peucker、1973<!--n:citation-->、*Cartographica* 10<!--n:citation-->(2<!--n:citation-->), 112–122<!--n:citation-->）の
考え方でトラックを折れ線に単純化する。弦（折れ線の辺）から
`kink_decompose_px`（既定 3.0<!--c:afm_nanofiber_analyzer/pipeline.py::ProcParams.kink_decompose_px--> px）以上離れたトラックの点があれば、そこに頂点を
加える。`KinkDetector._detect_kink_from_decomposed_indices` は、頂点のうち、内角
$\phi$ が `kinkangle_deg` 以下で、しかも直線から曲がっている分 $\pi - \phi$ が、頂点の
位置の誤差から来る角度の誤差より大きいものを残す。

$$
\pi - \phi > \frac{2d}{\min(A_{\text{prev}},\, A_{\text{next}})}
$$

ここで $d$ は `kink_decompose_px`、$A_{\text{prev}}$ と $A_{\text{next}}$ は頂点の前後の辺
（ここでの腕）の長さである。単純化は頂点の位置を $d$ の精度でしか決めないので、
頂点が $d$ ずれると、長さ $A$ の腕は約 $d/A$ ラジアン傾く。腕は頂点の両側に
1<!--n:count--> 本ずつあるので、内角は約 $2d/A$ 動く。式の右辺はこの誤差である。

図 37<!--n:label--> と図 38<!--n:label--> は、合成のスケルトントラックにこの規則を当てはめたものである。図 37<!--n:label--> は
単純化の手順を頂点 1<!--n:count--> つごとに、図 38<!--n:label--> は内側の各頂点での判定を示す。

![スケルトントラックを折れ線に単純化する手順](images/polyline_steps.ja.png)

図 37<!--n:label-->: 一方の端の短い折れ返し、直線、半径 18<!--n:example--> px の円弧、直線、角、直線からなる経路に
沿った帯を細線化し、§4.1 の手順でたどった合成のスケルトントラック（灰色の画素）を、
`KinkDetector._binary_decompose_simple` が折れ線にする手順。番号は、トラックの中での画素の
順番（0<!--n:definition--> から数える）である。各パネルは頂点を 1<!--n:count--> つ加える手順で、太い青線が調べた弦、
橙の点がその弦からいちばん遠い画素、橙の線が弦までの距離である。最後のパネルは、どの弦でも
いちばん遠い画素が `kink_decompose_px`（3<!--c:afm_nanofiber_analyzer/pipeline.py::ProcParams.kink_decompose_px--> px）未満になった折れ線で、橙の文字は各弦で
いちばん遠い画素までの距離である。（作図: `scripts/make_doc_figures.py`。図の手順を、関数が
返す頂点と照合して確かめる。）

![折れ線の内側の各頂点での判定](images/polyline_angles.ja.png)

図 38<!--n:label-->: 図 37<!--n:label--> の折れ線の内側の各頂点での判定
（`KinkDetector._detect_kink_from_decomposed_indices`）。弧は各頂点の内角 $\phi$ を示し、右に
各頂点の $\phi$、$180^\circ - \phi$、$2d/A$ と判定を並べる。$A$ は頂点の前後の辺（腕）のうち
短いほうの長さ $\min(A_{\text{prev}},\, A_{\text{next}})$ である。キンクとした頂点を赤で示す。
円弧の上には頂点が 2<!--n:count--> つでき、1<!--n:count--> つはキンクとされ、もう 1<!--n:count--> つは $\phi$ が `kinkangle_deg`
より大きいので落ちる。端の短い折れ返しの頂点は、$\phi$ は `kinkangle_deg` 以下だが、
短いほうの腕が短いために $180^\circ - \phi$ が $2d/A$ を超えず、落ちる。（作図:
`scripts/make_doc_figures.py`。判定を `KinkDetector.kinks_and_decomposed_from_track` の結果と
照合し、ここに述べることが成り立たなくなれば図は作れない。）

この規則は、画素の許容誤差のほかに物差しを持たない。そのため、なめらかな円弧も
頂点で区切って、キンクとして報告することがある。また、スケルトンの上で判定する
ので、画素の鎖の階段状のギザギザや、幅の広いところでの線のふらつきといった、
繊維そのものには無い折れも報告することがある。形式 1.0<!--n:bundle format version--> のバンドルは、解析し
直すまでスケルトントラックと保存済みのキンクをそのまま使い
（`bundle_schema.centerline_from_meta`）、その中でつなぎ直した繊維もこの規則で
判定する（`KinkDetector.kinks_and_decomposed_from_track`）。こうして、1<!--n:count--> 枚の画像の
中に 2<!--n:count--> つの規則のキンクが混ざることはない。

`KinkDetector._binary_decompose_simple` が折れ線を作り、
`KinkDetector._detect_kink_from_decomposed_indices` が内側の各頂点を判定する。

```python
# source: afm_nanofiber_analyzer/kink_detector.py::KinkDetector._binary_decompose_simple
# 折れ線は両端の点から始まる
decomposed_indices = [0, n_pts - 1]
updated = True
# 頂点が加わらなくなるまでくり返す
while updated:
    updated = False
    # 隣り合う頂点を結ぶ弦ごとに
    for n, (i, j) in enumerate(zip(decomposed_indices[:-1], decomposed_indices[1:])):
        # 間にトラックの点が無い弦は調べない
        if j - i < 2:
            continue
        ax = cx[i]; ay = cy[i]
        bx = cx[j]; by = cy[j]
        abx = bx - ax
        aby = by - ay
        # 弦の長さ
        length_ab = (abx * abx + aby * aby) ** 0.5
        if length_ab == 0.0:
            continue
        # 弦の間にあるトラックの点の、弦を通る直線からの距離
        xs = cx[i + 1:j]
        ys = cy[i + 1:j]
        dist = np.abs(abx * (ys - ay) - aby * (xs - ax)) / length_ab
        # いちばん遠い点
        k = int(dist.argmax())
        farthest_distance = dist[k]
        if farthest_distance == 0:
            continue
        # threshold_distance（kink_decompose_px）以上離れていれば、そこに頂点を加え、最初の弦から調べ直す
        elif farthest_distance >= threshold_distance:
            added_indices = [k + i + 1]
            decomposed_indices = decomposed_indices[:n + 1] + added_indices + decomposed_indices[n + 1:]
            updated = True
            break
```

```python
# source: afm_nanofiber_analyzer/kink_detector.py::KinkDetector._detect_kink_from_decomposed_indices
# 内側の各頂点から、前の頂点と次の頂点へ向かうベクトル
v1x = cx[prev_idx] - cx[mid_idx]
v1y = cy[prev_idx] - cy[mid_idx]
v2x = cx[next_idx] - cx[mid_idx]
v2y = cy[next_idx] - cy[mid_idx]
# 二つのベクトルのなす角が、頂点の内角 φ
dot = v1x * v2x + v1y * v2y
norm1 = np.sqrt(v1x ** 2 + v1y ** 2)
norm2 = np.sqrt(v2x ** 2 + v2y ** 2)
angles = np.arccos(dot / (norm1 * norm2))
# 内角が threshold_angle（kinkangle_deg）以下のもの
mask = angles <= threshold_angle
# 短いほうの腕の長さ A
arm = np.minimum(norm1, norm2)
# 頂点の位置の誤差から来る角度の誤差（式の右辺）。np.errstate で、arm が零の所での割り算の警告を止める（そこは np.where で無限大にする）
with np.errstate(divide="ignore", invalid="ignore"):
    angular_error = np.where(arm > 0.0,
                             2.0 * self.threshold_distance / arm,
                             np.inf)
# 直線から曲がっている分 π − φ が、その誤差より大きいものを残す
mask &= (np.pi - angles) > angular_error
return mid_idx[mask], angles[mask]
```

---

## 5. 前処理では行わないこと（計測は別の場所で行う）

ここまでの処理が作るのは、画像（背景補正後の高さ、マスク、スケルトン）と点の
一覧（端点、分岐点、キンク）である。そこから数値を計算する作業は別の場所で行う。
この役割分担をはっきりさせてあるので、画像を解析し直さなくても計測だけを
やり直せる。

- **繊維ごとの計測**（繊維に沿った長さ、高さの統計、まっすぐさ、曲率、キンクの密度）は
  `afm_nanofiber_analyzer/measure.py` にあり、GUI03、GUI04、`cli.py measure` が同じものを使う。どの
  繊維も §4.2 の中心線に沿って測る（形式 1.0<!--n:bundle format version--> のバンドルでは、§4.2 の表の
  とおりスケルトントラックに沿って測る）。中心線は、バンドルを開くときに
  `fiber_tracking_image.FiberTrackingImage` が、保存してあるスケルトンと高さから
  作り直す。次の 2<!--n:count--> つの決まりは、§4.1 の切り方と §4.4 の判定範囲に合わせたもので
  ある。
  - **高さの統計**: §4.2 の頂上の高さについて取り、繊維の本当の端ではなく切り口で
    ある端では、最後の $W$ の分を除く（`measure.height_sample_mask`）。
    §4.1 が消すのは分岐点の周りの 3<!--c:afm_nanofiber_analyzer/imp_tools.py::remove_bp(remove_size)|2 * v + 1-->×3<!--c:afm_nanofiber_analyzer/imp_tools.py::remove_bp(remove_size)|2 * v + 1--> 画素だけだが、
    交差での相手繊維の裾はその先まで広がるため、切り口の近くの標本は一部が相手の
    繊維の高さである。テスト入力では、切り口の高さは繊維自身の高さより持ち上がり、
    幅ひとつ分ほどのうちに戻った（[個別データでの評価](validation.ja.md) §4.11）。中央値は
    その影響をほとんど受けないが、最大値は交差の高さを拾ってしまう。
    交差で切れた断片をつなぐ処理（GUI04 の連結）が、断片と断片の間を埋めるために
    補間した高さも、画像から測った値ではないので除く。
  - **キンクの密度**（`measure.fiber_kink_density`）: **判定した**長さ、つまり繊維に
    沿った長さから両端の $1.5\,W$ ずつを引いた長さで割る。§4.4 のとおり、それより
    端に近い折れは判定しないからである。繊維全体の長さで割ると、判定していない
    両端の分だけ値が小さく出て、繊維が短いほどそのずれは大きくなる。連結した
    繊維の橋渡し部も、繊維を観測していないので、この長さから除く（§4.4）。
- 交差で切れた**断片をつなぎ直す処理**は `afm_nanofiber_analyzer/fiber_connector.py` にある。つなぐ
  相手を探すのは GUI04 だけで、ほかのところは、その探索で記録した連結の情報を
  そのまま使う。
- **手で除外する処理**は `afm_nanofiber_analyzer/fiber_selection.py` にある。
- **サンプリング間隔（nm/px）**を使うのは計測のときだけで、ここまでの各段階は画素を単位に
  している（例外はリッジ回収。冒頭の「全体を通じた表記規則」の表と §2.6）。だからこそ、スキャンの大きさが
  記録されていてもいなくても、各段階のパラメータは同じ意味を持つ。その裏返しとして、
  同じパラメータファイルでも、スキャンの大きさによって実際の長さは変わる。たとえば
  とげの長さの上限 12<!--c:afm_nanofiber_analyzer/pipeline.py::ProcParams.spur_length--> px は、1<!--n:count--> 辺 1024<!--n:example--> 画素で撮った場合、走査範囲が 2<!--n:example--> µm なら
  約 23<!--x:12 * 2000 / 1024--> nm、10<!--n:example--> µm なら約 117<!--x:12 * 10000 / 1024--> nm にあたる。バンドルには、解析に使った
  設定（`bundle_schema.PARAMS_KEY`）とスキャンの大きさ（`bundle_schema.SPATIAL_CALIBRATION_KEY`）が記録されるので、画素で
  決めた各設定が何 nm にあたったかは、そこから計算できる。走査範囲の違う画像どうしを
  比べるときは、2<!--n:count--> つのバンドルの各段階の設定が、実際の長さとして同じだったかどうかを
  これで確かめられる。なお、中心線の配置とキンクの判定に使う X と Y のサンプリング間隔（nm/px）の
  比（同じ表）は、走査範囲が記録されていなければ 1<!--n:definition--> とみなす。そのため、X と Y の
  サンプリング間隔（nm/px）が違う走査では、走査範囲が記録されているかどうかで中心線とキンクが変わりうる。

## 6. 結果を再現する

このソフトウェアが出す数値を再現するには、元の測定データと、次の 3<!--n:count--> つの記録が要る。

| 記録 | 記録する内容 |
|---|---|
| `<input_stem>_param.json` | 解析に使ったすべての `ProcParams` の項目。解析をやり直すときに読み込む入力で、項目の名前は変えないことにしているので、古いファイルも読み込める。解析の後でも書き換えられるので、解析に使った値の記録としては、バンドルの中の値を見る（§4.5）。 |
| `<input_stem>.b2z` | 各段階の出力（画像と点の一覧）、バンドルの形式のバージョン、キンクを判定した中心線（形式 1.2<!--n:bundle format version--> から）、スキャンの大きさとその出どころ、一部の走査ラインだけを解析した場合はその範囲（GUI01 の走査ライン範囲、または `cli.py process --rows` で指定する）、および解析に使ったパラメータ。元の測定データのファイル名と SHA-256 ハッシュ、その読み込み方も記録されるので、再解析に使うファイルが同じものかを確かめられる。 |
| ソフトウェアのバージョン | バンドルに記録される。数値が変わる変更は `CHANGELOG.md` にはっきり書かれる。 |

Python と依存ライブラリのバージョンはバンドルに記録されない。テストが通ることを
確かめた組み合わせは `requirements.lock.txt` に固定してある。

解析の出力を変える変更は、再現性を壊す変更として扱う。プログラムの使い方が
変わるかどうかに関係なく、その変更が入ったバージョンの `CHANGELOG.md` にはっきり書く。
