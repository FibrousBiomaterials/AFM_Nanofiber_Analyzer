# 個別データでの評価

[解析アルゴリズム](algorithms.ja.md) は、解析の各段が何を計算するかを説明する。
このページは、各段が個別のデータで何をしたかをまとめる。対象は、リポジトリに
同梱したスキャンと、答えが分かるように描いた合成スキャンである。コードの既定値の
いくつかはこれらの結果を見て選んでおり、どれがそうかもこのページに書く。

**このページの数値はすべて、それを測ったデータについての記述であり、
アルゴリズムの性質ではない。** 同梱スキャンは 3<!--m:kink_reference.scans--> 枚で、試料は 2<!--n:count--> 種である。高等植物 TOC と
Bruker NDTOC のスキャンは同じ分散液を測ったもので、後者は Bruker のデータを読めるか
試すために取った。合成スキャンは、決まった繊維と探針の形で描いている。どちらも、
別の試料・別の装置・別の走査サイズで解析がどう振る舞うかは教えない。ここに
示す結果は、確かめる価値のある振る舞いの種類を示すにすぎない。自分の画像で
それが成り立つかは、自分の画像を見て判断する。

## データと数値の管理

| データ | 内容 | コード |
|---|---|---|
| 同梱スキャン | チュニケート CNF（`testdata/TunicateACTOCCNF.txt`）、高等植物 TOC（`testdata/_20250318-164122_T.ssp .txt`）、Bruker NDTOC（`testdata/NDTOC250306.000.txt`）の各スキャン。`testdata/sample_anisotropic.txt` と `testdata/sample_isotropic.txt` の 2<!--n:count--> つの試料はチュニケートのスキャンの切り抜きなので使わない | `scripts/kink_reference_score.py` の `SCANS` |
| 目視基準 | 同梱スキャンの高さ画像に、AI コーディングエージェント（Claude Code）が付けたキンクの印。繊維ごとに高さ画像を拡大した切り出しを見て付けており、画像には検出器の出力を描いていない。ただし一部の繊維については、当時の検出器がどこにキンクを置くかを事前に知っていた。明瞭なキンク 53<!--m:kink_reference.clear_marks--> 件 | `docs/data/ai_kink_marks.csv`。`scripts/kink_reference_score.py` の `load_reference` で読む |
| 人の印 | 同梱スキャンに 2<!--n:count--> 人が、検出器のキンクを描かない画像の上で付けたキンクの印（§4.19）。明瞭な印は 80<!--m:kink_reference_human.all.A.ref--> 件と 122<!--m:kink_reference_human.all.B.ref--> 件 | `docs/data/human_kink_marks.csv`。`scripts/kink_reference_score.py` の `load_human_reference` で読む |
| 合成データ一式 | 中心線とコーナーの位置が既知の合成スキャン。画素 2<!--c:scripts/synthetic_suite.py::NMPX--> nm、見かけ幅 $W$ = 8<!--c:scripts/synthetic_suite.py::W--> px | `scripts/synthetic_suite.py` |
| キンク規則の掃引 | 見かけ幅と画素ノイズを変えて描いた、折れ・直線・円弧・正弦波の合成繊維 | `scripts/kink_rule_sweep.py` |
| 真値ベンチマーク | 同梱スキャンの条件で描いた合成スキャン。高さ・長さ・見かけ幅・キンクが既知の繊維を、各スキャンから取った背景・粒子・グリッチの帯の上に描く（§7） | `scripts/ground_truth_benchmark.py` |

数値はすべて、本文に名前を書いた `scripts/measure_docs.py` の実験が出したもので
あり、表示されない印を持つ。`scripts/check_doc_numbers.py` がその印を
`tests/doc_measurements.json` の記録と照合する。実験が走ったコードの計算内容が
変わり、かつ同梱スキャンの回帰テストのゴールデン（`tests/strict_regression_golden.json`、
`tests/measurement_regression_golden.json`）が実験の後に動いていると、実験をやり直すまで
この検査は通らない。ゴールデンが持つのは同梱スキャンの結果だけなので、合成スキャンや
別の設定での結果だけを動かす変更は、この検査では分からない（AGENTS.md §8.15）。

## 1. 背景補正

[解析アルゴリズム](algorithms.ja.md) §1 を参照。

### 1.1 同梱スキャンの傾きと皿状成分

| スキャン | 平面の傾き（nm/px） | マスクした繊維 1<!--n:count--> 本分の落差（nm） | 皿状成分の山谷（nm） | スケルトン下の高さの中央値（nm） |
|---|---|---|---|---|
| チュニケート CNF | 0.23<!--m:bg_stats.tunicate.plane_slope_nm_per_px--> | 3.8<!--m:bg_stats.tunicate.drop_across_hole_nm--> | 15.2<!--m:bg_stats.tunicate.quadratic_p2p_nm--> | 7.9<!--m:bg_stats.tunicate.skeleton_height_median_nm--> |
| 高等植物 TOC | 0.001<!--m:bg_stats.hplantTOC.plane_slope_nm_per_px--> | 0.01<!--m:bg_stats.hplantTOC.drop_across_hole_nm--> | 1.7<!--m:bg_stats.hplantTOC.quadratic_p2p_nm--> | 1.7<!--m:bg_stats.hplantTOC.skeleton_height_median_nm--> |
| Bruker NDTOC | 0.003<!--m:bg_stats.NDTOC.plane_slope_nm_per_px--> | 0.04<!--m:bg_stats.NDTOC.drop_across_hole_nm--> | 21.9<!--m:bg_stats.NDTOC.quadratic_p2p_nm--> | 2.1<!--m:bg_stats.NDTOC.skeleton_height_median_nm--> |

平面の傾きは生の高さに当てた最小二乗平面の傾き、落差はその傾きに膨張後の繊維
マスクの幅の中央値を掛けたもの、皿状成分は平面を除いた後に当てた 2<!--n:definition--> 次曲面の
2<!--n:definition--> 次の項の山谷、高さは既定のスケルトンの下にある補正後の高さの中央値である
（実験 bg_stats）。チュニケートのスキャンでは、中央値 7.9<!--m:bg_stats.tunicate.skeleton_height_median_nm--> nm の高さしかない
繊維 1<!--n:count--> 本分のマスクを横切る間に、背景が 3.8<!--m:bg_stats.tunicate.drop_across_hole_nm--> nm 落ちる。高等植物と Bruker の
スキャンは平面としては水平だが、Bruker のスキャンは皿状成分だけで 21.9<!--m:bg_stats.NDTOC.quadratic_p2p_nm--> nm に
及ぶ。背景補正のトレンド曲面を平面ではなく 2<!--n:definition--> 次曲面にしたのは、最後のような
スキャンがあるためである。

### 1.2 デトレンドの有無による充填の精度

チュニケートのスキャンの繊維の無い背景に、21<!--m:bg_fill.hole_size_px--> px 四方の穴を 13<!--m:bg_fill.holes--> 個開けて
調べると（実験 bg_fill）、充填値がそこで実際に測られた高さから外れる量は、
デトレンドしない場合は最近傍伝播で 2.4<!--m:bg_fill.none.nearest.fill_error_median_nm--> nm、inpainting で 1.7<!--m:bg_fill.none.inpaint.fill_error_median_nm--> nm、2<!--n:definition--> 次の
トレンドを除いた後はそれぞれ 0.31<!--m:bg_fill.quadratic.nearest.fill_error_median_nm--> nm と 0.25<!--m:bg_fill.quadratic.inpaint.fill_error_median_nm--> nm であった（各穴での最大の外れの、
穴全体での中央値）。これらの穴では、精度を決めていたのは充填法ではなく
デトレンドであり、平面でも 2<!--n:definition--> 次曲面とほぼ同じ結果であった（最近傍の充填で
0.31<!--m:bg_fill.plane.nearest.fill_error_median_nm--> nm と 0.31<!--m:bg_fill.quadratic.nearest.fill_error_median_nm--> nm）。

### 1.3 1.0.0 までの充填方式

デトレンドしない 1.0.0 までの inpainting は、上のチュニケートの穴で本当の背景
から 1.7<!--m:bg_fill.none.inpaint.fill_error_median_nm--> nm 外れた。1.0.0 のリリースの背景補正（タグ `v1.0.0` から実行）を、
0.24<!--m:bg_legacy_halo.slope_nm_per_px--> nm/px の平面の上に高さ 8<!--m:bg_legacy_halo.fiber_height_nm--> nm の繊維を 1<!--n:count--> 本置いた合成走査にかけると
（実験 bg_legacy_halo）、繊維の脇の補正後の背景は −0.76<!--m:bg_legacy_halo.v1_0_0.beside_min_nm-->〜+0.77<!--m:bg_legacy_halo.v1_0_0.beside_max_nm--> nm となり、
二値化しきい値の既定 0.3<!--c:afm_nanofiber_analyzer/pipeline.py::ProcParams.global_threshold--> nm を超えた。現在のコードではそこは
−0.21<!--m:bg_legacy_halo.current.beside_min_nm-->〜+0.18<!--m:bg_legacy_halo.current.beside_max_nm--> nm である。

### 1.4 縁での `tophat`

同梱スキャンで最も急な平面の傾き（0.23<!--m:bg_stats.tunicate.plane_slope_nm_per_px--> nm/px、§1.1）より少し急な 0.24<!--m:tophat_border.slope_nm_per_px--> nm/px の斜面に、
直径 25<!--c:afm_nanofiber_analyzer/pipeline.py::ProcParams.tophat_se_size--> px の要素で生の高さに opening をかけると、上り側の端から 12<!--n:definition--> px
以内に高さ**3.1<!--m:tophat_border.raw.uphill_band_max_nm--> nm** の帯が残る。二値化しきい値 0.3<!--c:afm_nanofiber_analyzer/pipeline.py::ProcParams.global_threshold--> nm を大きく超える
値である。デトレンドした高さに opening をかけると 0.29<!--m:tophat_border.detrended.uphill_band_max_nm--> nm になる
（実験 tophat_border）。

### 1.5 `spline1d` の向き

各テスト入力を、`trendfill` と、`'x'` と `'y'` の 2<!--n:count--> つの向きの `spline1d` で補正した。
ほかはすべて既定値である（実験 spline1d_axis）。背景（3<!--n:count--> つの二値化マスクを合わせた
範囲から 5<!--n:definition--> px より離れた画素）で、行ごとの中央値のばらつき（標準偏差、nm）と、
列ごとの中央値のばらつきを表に示す。前者は横縞があると大きくなり、後者は縦縞が
あると大きくなる。

| 入力 | 行、`trendfill` | 行、`'x'` | 行、`'y'` | 列、`trendfill` | 列、`'x'` | 列、`'y'` |
|---|---|---|---|---|---|---|
| チュニケート CNF | 0.010<!--m:spline1d_axis.tunicate.trendfill.row_median_std_nm--> | 0.007<!--m:spline1d_axis.tunicate.x.row_median_std_nm--> | 0.075<!--m:spline1d_axis.tunicate.y.row_median_std_nm--> | 0.011<!--m:spline1d_axis.tunicate.trendfill.column_median_std_nm--> | 0.017<!--m:spline1d_axis.tunicate.x.column_median_std_nm--> | 0.015<!--m:spline1d_axis.tunicate.y.column_median_std_nm--> |
| 高等植物 TOC | 0.292<!--m:spline1d_axis.hplantTOC.trendfill.row_median_std_nm--> | 0.006<!--m:spline1d_axis.hplantTOC.x.row_median_std_nm--> | 0.313<!--m:spline1d_axis.hplantTOC.y.row_median_std_nm--> | 0.005<!--m:spline1d_axis.hplantTOC.trendfill.column_median_std_nm--> | 0.006<!--m:spline1d_axis.hplantTOC.x.column_median_std_nm--> | 0.009<!--m:spline1d_axis.hplantTOC.y.column_median_std_nm--> |
| Bruker NDTOC | 0.019<!--m:spline1d_axis.NDTOC.trendfill.row_median_std_nm--> | 0.019<!--m:spline1d_axis.NDTOC.x.row_median_std_nm--> | 0.306<!--m:spline1d_axis.NDTOC.y.row_median_std_nm--> | 0.015<!--m:spline1d_axis.NDTOC.trendfill.column_median_std_nm--> | 0.015<!--m:spline1d_axis.NDTOC.x.column_median_std_nm--> | 0.036<!--m:spline1d_axis.NDTOC.y.column_median_std_nm--> |

`'y'` では、行ごとのばらつきがどの入力でも `trendfill` より大きかった。補正後の画像を
描くと、`'y'` では、チュニケート、Bruker、高等植物の入力で、画像全体に明るい横帯と
暗い横帯ができ、高等植物のスキャンの走査線のグリッチも残る。`'x'` では、高等植物の
スキャンでそのグリッチが消え、チュニケートのスキャンで `trendfill` が残す横の
筋も消える。ただし、チュニケートのスキャンでは、縦に近い向きに走る
繊維の右側に、`trendfill` より目に見えて深い暗い縁ができる。この入力では、
`'x'` の列ごとのばらつきが `trendfill` よりはっきり大きく、高等植物と Bruker の
スキャンではほぼ同じである。

縦縞で確かめるため、各テスト入力を 90<!--n:definition--> 度回して（`np.rot90`。走査ラインが列になり、
走査ラインごとのずれが縦縞になる）、同じ比較をした（実験 spline1d_axis_rotated）。
表は、回した入力での列ごとの中央値のばらつきである。

| 入力（回したもの） | 列、`trendfill` | 列、`'x'` | 列、`'y'` |
|---|---|---|---|
| チュニケート CNF | 0.069<!--m:spline1d_axis_rotated.tunicate.trendfill.column_median_std_nm--> | 0.125<!--m:spline1d_axis_rotated.tunicate.x.column_median_std_nm--> | 0.072<!--m:spline1d_axis_rotated.tunicate.y.column_median_std_nm--> |
| 高等植物 TOC | 0.040<!--m:spline1d_axis_rotated.hplantTOC.trendfill.column_median_std_nm--> | 0.074<!--m:spline1d_axis_rotated.hplantTOC.x.column_median_std_nm--> | 0.040<!--m:spline1d_axis_rotated.hplantTOC.y.column_median_std_nm--> |
| Bruker NDTOC | 0.046<!--m:spline1d_axis_rotated.NDTOC.trendfill.column_median_std_nm--> | 0.261<!--m:spline1d_axis_rotated.NDTOC.x.column_median_std_nm--> | 0.047<!--m:spline1d_axis_rotated.NDTOC.y.column_median_std_nm--> |

高等植物のスキャンを除く 2<!--n:count--> つの入力では、回すと、`trendfill` も含めてどの方式でも
ばらつきが大きくなった（最初の表と比べる）。そのため、この表の数値からは `'y'` の
効き目を切り分けられない。描くと、高等植物のスキャンの走査線のグリッチは、回した画像に
`'y'` を使っても明るい縦の帯として残り、回さない画像に `'x'` を使ったときのようには
消えない。この帯は、回した画像では二値化で繊維と判定されるので、ばらつきを測る背景から
外れ、表の値には入っていない。回したチュニケートのスキャンでは、`trendfill` でも `'y'` でも、
画像全体に細い縦縞が残る。回したこれらのテスト入力では、`'y'` は、回さない画像で `'x'` が
消すグリッチを消さなかった。

### 1.6 X 方向だけのならし

各テスト入力を既定の `trendfill` で補正し、背景の Savitzky–Golay 平滑化を、コードの
とおり X 方向だけにかけた場合と、X 方向の後に Y 方向にもかけた場合とで比べた（実験
savgol_axis）。表は、背景（2<!--n:count--> つの二値化マスクを合わせた範囲から 5<!--n:definition--> px より離れた
画素）で、行ごとの中央値のばらつき（標準偏差、nm）を示す。横縞があると大きくなる。

| 入力 | 行、X のみ | 行、X と Y |
|---|---|---|
| チュニケート CNF | 0.010<!--m:savgol_axis.tunicate.x_only.row_median_std_nm--> | 0.069<!--m:savgol_axis.tunicate.x_and_y.row_median_std_nm--> |
| 高等植物 TOC | 0.292<!--m:savgol_axis.hplantTOC.x_only.row_median_std_nm--> | 0.297<!--m:savgol_axis.hplantTOC.x_and_y.row_median_std_nm--> |
| Bruker NDTOC | 0.015<!--m:savgol_axis.NDTOC.x_only.row_median_std_nm--> | 0.046<!--m:savgol_axis.NDTOC.x_and_y.row_median_std_nm--> |
Y 方向にもならすと、どの入力でも行ごとのばらつきが大きくなった。補正後の画像を
描くと、両方向にならした画像では、チュニケートと高等植物のスキャンに、
X 方向だけのときには無い横方向の筋が全体に出る。Bruker のスキャンは、どちらでも
ほとんど同じに見える。

### 1.7 `spline1d` がトレンドを足し戻す順番

`spline1d` は、`trendfill` と同じく、トレンドを Savitzky–Golay 平滑化の後で足し戻す。
各テスト入力を、この順番の `spline1d` と、トレンドを平滑化の前に足し戻すように
変えた `spline1d` で補正した（実験 spline1d_trend_order）。
表は、補正後の高さのいちばん大きい違い（nm）である。

| 入力 | いちばん大きい違い (nm) |
|---|---|
| チュニケート CNF | 0.006<!--m:spline1d_trend_order.tunicate.max_difference_nm--> |
| 高等植物 TOC | 0.000<!--m:spline1d_trend_order.hplantTOC.max_difference_nm--> |
| Bruker NDTOC | 0.000<!--m:spline1d_trend_order.NDTOC.max_difference_nm--> |
平滑化は線形なので、2<!--n:count--> つの順番の違いは、トレンドそのものとそれをならしたものの差
だけになる。どの入力でも、この差は、行の両端からそれぞれ `savgol_window` の半分
（15<!--c:afm_nanofiber_analyzer/pipeline.py::ProcParams.savgol_window|v // 2--> 画素）より内側ではどこも同じ値で、いちばん大きいのは行の両端である。違いは、
二値化のしきい値 0.3<!--c:afm_nanofiber_analyzer/pipeline.py::ProcParams.global_threshold--> nm よりずっと小さい。

### 1.8 繊維が多くの画素にまたがる走査

背景補正の方式が使う長さはすべて画素数である（[解析アルゴリズム](algorithms.ja.md) §1）。
そのため、多くの画素にまたがる繊維は、一部が背景として引かれうる。同梱スキャンの
繊維は少ない画素にしかまたがらないので、これは同梱スキャンでは見えない。そこで、
同梱スキャンから、同じ繊維をより細かい画素で撮った走査を作った（実験
zoomed_background）。各同梱スキャンについて、既定の補正後の画像を標準偏差 1<!--n:value tried--> px の
ガウス関数でぼかしたものを基準の高さとし、既定の解析が引いた背景を背景とする。
基準は元のサンプリング間隔（nm/px）での既定の解析そのものなので、下の「残った高さ」が測るのは、
画素を細かくしたときにそれに比べて失われる高さであり、既定の解析自体の誤差では
ない。この実験は高さの絶対的な精度を測っていない。それは §1.9 で合成繊維について測る。
スケルトン画素を最も多く含む 256<!--c:scripts/measure_docs.py::ZOOM_TILE--> px の切り出し 2<!--n:count--> 枚を
各拡大率で補間して拡大する。撮る範囲は同じまま、画素だけが細かくなる。そこに元の
スキャンと同じ大きさの白色ノイズ（0.027<!--m:zoomed_background.tunicate.noise_nm-->〜0.064<!--m:zoomed_background.NDTOC.noise_nm--> nm）を加え、各方式を既定値で
4<!--n:count--> 段すべてに通す。元のサンプリング間隔（nm/px）での繊維の見かけ幅は 7.6<!--m:zoomed_background.hplantTOC.width_px-->〜8.6<!--m:zoomed_background.NDTOC.width_px--> px なので、
拡大率 $k$ では約 $k$ 倍の画素にまたがる。「残った高さ」は、既定のスケルトンの点で
補正後の高さを基準の高さで割った値の中央値で、ここでは切り出しごとの範囲を示す。

| 拡大率 | trendfill | spline1d | tophat |
|---|---|---|---|
| 1<!--n:value tried--> | 0.97〜1.00<!--m:zoomed_background.trendfill.x1.kept_range--> | 0.99〜1.01<!--m:zoomed_background.spline1d.x1.kept_range--> | 0.91〜0.98<!--m:zoomed_background.tophat.x1.kept_range--> |
| 1.5<!--n:value tried--> | 0.61〜1.00<!--m:zoomed_background.trendfill.x1.5.kept_range--> | 0.89〜1.00<!--m:zoomed_background.spline1d.x1.5.kept_range--> | 0.79〜0.95<!--m:zoomed_background.tophat.x1.5.kept_range--> |
| 2<!--n:value tried--> | 0.32〜1.00<!--m:zoomed_background.trendfill.x2.kept_range--> | 0.63〜1.00<!--m:zoomed_background.spline1d.x2.kept_range--> | 0.61〜0.84<!--m:zoomed_background.tophat.x2.kept_range--> |
| 3<!--n:value tried--> | 0.13〜0.96<!--m:zoomed_background.trendfill.x3.kept_range--> | 0.27〜0.99<!--m:zoomed_background.spline1d.x3.kept_range--> | 0.29〜0.46<!--m:zoomed_background.tophat.x3.kept_range--> |
| 4<!--n:value tried--> | 0.08〜0.18<!--m:zoomed_background.trendfill.x4.kept_range--> | 0.13〜0.93<!--m:zoomed_background.spline1d.x4.kept_range--> | 0.15〜0.25<!--m:zoomed_background.tophat.x4.kept_range--> |

すべての実行で `background_warnings`（`afm_nanofiber_analyzer/pipeline.py`）を確かめ、勧める設定を伴う
警告が出た実行は、その設定で解析し直した。

| 拡大率 | 実行数 | 残った高さ 0.9<!--n:definition--> 未満 | うち警告なし | 警告あり | 警告ありで 0.97<!--n:definition--> 以上残った |
|---|---|---|---|---|---|
| 1<!--n:value tried--> | 18<!--m:zoomed_background.x1.runs--> | 0<!--m:zoomed_background.x1.below_90--> | 0<!--m:zoomed_background.x1.below_90_unwarned--> | 3<!--m:zoomed_background.x1.warned--> | 2<!--m:zoomed_background.x1.warned_above_97--> |
| 1.5<!--n:value tried--> | 18<!--m:zoomed_background.x1.5.runs--> | 7<!--m:zoomed_background.x1.5.below_90--> | 1<!--m:zoomed_background.x1.5.below_90_unwarned--> | 10<!--m:zoomed_background.x1.5.warned--> | 1<!--m:zoomed_background.x1.5.warned_above_97--> |
| 2<!--n:value tried--> | 18<!--m:zoomed_background.x2.runs--> | 12<!--m:zoomed_background.x2.below_90--> | 0<!--m:zoomed_background.x2.below_90_unwarned--> | 13<!--m:zoomed_background.x2.warned--> | 0<!--m:zoomed_background.x2.warned_above_97--> |
| 3<!--n:value tried--> | 18<!--m:zoomed_background.x3.runs--> | 15<!--m:zoomed_background.x3.below_90--> | 3<!--m:zoomed_background.x3.below_90_unwarned--> | 14<!--m:zoomed_background.x3.warned--> | 1<!--m:zoomed_background.x3.warned_above_97--> |
| 4<!--n:value tried--> | 18<!--m:zoomed_background.x4.runs--> | 17<!--m:zoomed_background.x4.below_90--> | 3<!--m:zoomed_background.x4.below_90_unwarned--> | 15<!--m:zoomed_background.x4.warned--> | 0<!--m:zoomed_background.x4.warned_above_97--> |

繊維の幅を測れなかったという警告には、従う設定が無い。警告が出た 55<!--m:zoomed_background.warned--> 回のうち 25<!--m:zoomed_background.warned_without_advice--> 回は
その警告だけだった。それ以外の警告が出た実行を勧めどおりに解析し直すと、高さの
0.51〜1.01<!--m:zoomed_background.followed.kept_range--> が残り、背景の誤差の 95<!--n:definition--> パーセンタイルは最大 0.24<!--m:zoomed_background.followed.bg95_max--> nm で、7<!--m:zoomed_background.followed.still_warned--> 回は再び警告が
出た。最も低い 0.51<!--m:zoomed_background.x4.followed_kept_range[0]--> は、拡大率 4<!--n:value tried--> の実行である。高さの 0.9<!--n:definition--> 未満
しか残らなかった実行のうち、警告が出なかったのは、拡大率 1.5<!--n:value tried--> で 1<!--m:zoomed_background.x1.5.below_90_unwarned--> 回、3<!--n:value tried--> で 3<!--m:zoomed_background.x3.below_90_unwarned--> 回、
4<!--n:value tried--> で 3<!--m:zoomed_background.x4.below_90_unwarned--> 回である。見かけ幅から予測する警告と、補正後の画像を測る警告を分けた結果は
§1.10 にある。

### 1.9 高さが既知の合成繊維

同梱スキャンには繊維の高さが既知のものが無いので、高さが既知の直線繊維を描いて
解析した（実験 synthetic_height）。直径 $D$ = 2<!--n:value tried-->、4<!--n:value tried-->、8<!--n:value tried--> nm の平行な円柱 3<!--n:count--> 本を、半径 15<!--c:scripts/synthetic_suite.py::TIP--> nm の
球状の探針先端で撮ったものとし、320<!--n:value tried--> × 320<!--n:value tried--> px の走査に 1<!--n:value tried-->、2<!--n:value tried-->、5<!--n:value tried-->、10<!--n:value tried--> nm の画素で描いた。
合成データ一式と同じ傾斜・粗さ・走査線ノイズと、0.05<!--n:value tried--> または 0.2<!--n:value tried--> nm の画素ノイズを
加えた。各円柱を探針で撮った断面は、走査が表面を標本化するのと同じく、各画素の中心で
評価した。各繊維の中央 80<!--n:definition--> % で次の 3<!--n:count--> つを読み、$D$ で割る。画素格子が示せる
高さ（繊維だけの画像の、軸に最も近い画素の値）、背景補正がその画素で取り除いた
高さ（繊維だけの画像から補正後の画像を引いた値の中央値）、報告される高さ（追跡した
繊維の高さ標本の中央値）である。`trendfill`、ノイズ 0.05<!--n:value tried--> nm での結果は次のとおり。

| サンプリング間隔（nm/px） | $D$ | $W$ | 画素格子が示す高さ | 取り除かれた高さ | 報告される高さ |
|---|---|---|---|---|---|
| 1<!--n:value tried--> nm | 2<!--n:value tried--> nm | 11.1<!--m:synthetic_height.px1.d2.w_px--> px | 1.00<!--m:synthetic_height.px1.d2.n0.05.peak--> | 0.13<!--m:synthetic_height.trendfill.px1.d2.n0.05.bg_loss--> | 0.94<!--m:synthetic_height.trendfill.px1.d2.n0.05.height--> |
| 1<!--n:value tried--> nm | 4<!--n:value tried--> nm | 16.0<!--m:synthetic_height.px1.d4.w_px--> px | 1.00<!--m:synthetic_height.px1.d4.n0.05.peak--> | 0.53<!--m:synthetic_height.trendfill.px1.d4.n0.05.bg_loss--> | – |
| 1<!--n:value tried--> nm | 8<!--n:value tried--> nm | 23.3<!--m:synthetic_height.px1.d8.w_px--> px | 1.00<!--m:synthetic_height.px1.d8.n0.05.peak--> | 0.84<!--m:synthetic_height.trendfill.px1.d8.n0.05.bg_loss--> | – |
| 2<!--n:value tried--> nm | 2<!--n:value tried--> nm | 5.6<!--m:synthetic_height.px2.d2.w_px--> px | 0.99<!--m:synthetic_height.px2.d2.n0.05.peak--> | 0.00<!--m:synthetic_height.trendfill.px2.d2.n0.05.bg_loss--> | 1.03<!--m:synthetic_height.trendfill.px2.d2.n0.05.height--> |
| 2<!--n:value tried--> nm | 4<!--n:value tried--> nm | 8.0<!--m:synthetic_height.px2.d4.w_px--> px | 1.00<!--m:synthetic_height.px2.d4.n0.05.peak--> | 0.00<!--m:synthetic_height.trendfill.px2.d4.n0.05.bg_loss--> | 1.02<!--m:synthetic_height.trendfill.px2.d4.n0.05.height--> |
| 2<!--n:value tried--> nm | 8<!--n:value tried--> nm | 11.7<!--m:synthetic_height.px2.d8.w_px--> px | 1.00<!--m:synthetic_height.px2.d8.n0.05.peak--> | 0.00<!--m:synthetic_height.trendfill.px2.d8.n0.05.bg_loss--> | 1.01<!--m:synthetic_height.trendfill.px2.d8.n0.05.height--> |
| 5<!--n:value tried--> nm | 2<!--n:value tried--> nm | 2.2<!--m:synthetic_height.px5.d2.w_px--> px | 0.96<!--m:synthetic_height.px5.d2.n0.05.peak--> | 0.01<!--m:synthetic_height.trendfill.px5.d2.n0.05.bg_loss--> | 0.96<!--m:synthetic_height.trendfill.px5.d2.n0.05.height--> |
| 5<!--n:value tried--> nm | 4<!--n:value tried--> nm | 3.2<!--m:synthetic_height.px5.d4.w_px--> px | 0.98<!--m:synthetic_height.px5.d4.n0.05.peak--> | 0.00<!--m:synthetic_height.trendfill.px5.d4.n0.05.bg_loss--> | 0.99<!--m:synthetic_height.trendfill.px5.d4.n0.05.height--> |
| 5<!--n:value tried--> nm | 8<!--n:value tried--> nm | 4.7<!--m:synthetic_height.px5.d8.w_px--> px | 0.99<!--m:synthetic_height.px5.d8.n0.05.peak--> | 0.00<!--m:synthetic_height.trendfill.px5.d8.n0.05.bg_loss--> | 1.00<!--m:synthetic_height.trendfill.px5.d8.n0.05.height--> |
| 10<!--n:value tried--> nm | 2<!--n:value tried--> nm | 1.1<!--m:synthetic_height.px10.d2.w_px--> px | 0.85<!--m:synthetic_height.px10.d2.n0.05.peak--> | 0.01<!--m:synthetic_height.trendfill.px10.d2.n0.05.bg_loss--> | – |
| 10<!--n:value tried--> nm | 4<!--n:value tried--> nm | 1.6<!--m:synthetic_height.px10.d4.w_px--> px | 0.93<!--m:synthetic_height.px10.d4.n0.05.peak--> | 0.00<!--m:synthetic_height.trendfill.px10.d4.n0.05.bg_loss--> | 0.89<!--m:synthetic_height.trendfill.px10.d4.n0.05.height--> |
| 10<!--n:value tried--> nm | 8<!--n:value tried--> nm | 2.3<!--m:synthetic_height.px10.d8.w_px--> px | 0.97<!--m:synthetic_height.px10.d8.n0.05.peak--> | 0.00<!--m:synthetic_height.trendfill.px10.d8.n0.05.bg_loss--> | 0.97<!--m:synthetic_height.trendfill.px10.d8.n0.05.height--> |

「–」は、追跡した線が繊維に沿っておらず、その高さ標本が繊維の高さにならない実行で
ある。画素 1<!--n:value tried--> nm で $D$ = 4<!--n:value tried--> と 8<!--n:value tried--> nm では、補正後の繊維は中がくり抜かれ、追跡した線は
繊維の中で輪を描くか繊維を外れる。画素 10<!--n:value tried--> nm で 2<!--n:value tried--> nm の繊維は、補正後の画像には
見えているが、長さの 0.09<!--m:synthetic_height.trendfill.px10.d2.n0.05.traced--> しか追跡されなかった（いずれも補正後の画像で確認した）。

3<!--n:count--> 方式・2<!--n:count--> つのノイズ水準を通して見ると次のとおりである。画素 2<!--n:value tried--> nm では繊維が 5.6<!--m:synthetic_height.px2.d2.w_px-->〜11.7<!--m:synthetic_height.px2.d8.w_px--> px に
またがり（同梱スキャンの繊維は 7.6<!--m:zoomed_background.hplantTOC.width_px-->〜8.6<!--m:zoomed_background.NDTOC.width_px--> px、§1.8）、補正が取り除いた高さは −0.01<!--m:synthetic_height.px2.removed_range[0]--> から
0.04<!--m:synthetic_height.px2.removed_range[1]--> の間、報告される高さは 0.98〜1.05<!--m:synthetic_height.px2.height_range--> だった。画素 5<!--n:value tried--> nm と 10<!--n:value tried--> nm では、補正が取り除いた
高さは最大 0.01<!--m:synthetic_height.coarse.removed_max--> である。そこで高さを制限するのは画素格子で、繊維の細い頂上が
画素の中心のあいだに落ちるため、5<!--n:value tried--> nm では 0.96〜0.99<!--m:synthetic_height.px5.peak_range-->、10<!--n:value tried--> nm では 0.85〜0.97<!--m:synthetic_height.px10.peak_range--> しか
示せない。画素 1<!--n:value tried--> nm では、どの方式も繊維の一部を取り除いた（$D$ にわたる範囲、ノイズ
0.05<!--n:value tried--> nm と 0.2<!--n:value tried--> nm）。`trendfill` は 0.13〜0.84<!--m:synthetic_height.px1.trendfill.n0.05.removed_range--> と 0.70〜0.95<!--m:synthetic_height.px1.trendfill.n0.2.removed_range-->、`tophat` は 0.08〜0.52<!--m:synthetic_height.px1.tophat.n0.05.removed_range--> と
0.10〜0.55<!--m:synthetic_height.px1.tophat.n0.2.removed_range-->、`spline1d` は 0.01〜0.46<!--m:synthetic_height.px1.spline1d.n0.05.removed_range--> と 0.38〜0.91<!--m:synthetic_height.px1.spline1d.n0.2.removed_range--> である。これらの実行での
`background_warnings` の成績は §1.10 にある。

### 1.10 予測による背景の警告と実測による背景の警告

`background_warnings`（`afm_nanofiber_analyzer/pipeline.py`）の警告には 2<!--n:count--> 種類ある。3<!--n:count--> つは見かけ幅を
§1.8 の限界と比べ、高さの損失を予測する。`element_small`、`flank_step_low`、
`width_unchecked` である。残る 2<!--n:count--> つは補正後の画像を測る。`relief_absorbed` は、繊維
マスクの上で、入力が示した起伏の 0.1<!--c:afm_nanofiber_analyzer/pipeline.py::_MAX_ABSORBED_FRACTION--> 以上が、マスクの脇（マスクから見かけ幅の 2<!--c:afm_nanofiber_analyzer/pipeline.py::_ABSORBED_RING_WIDTHS--> 倍
以内、幅の 3<!--c:afm_nanofiber_analyzer/pipeline.py::_ABSORBED_SMOOTH_WIDTHS--> 倍で平均）の背景より高い背景として引かれたときに出る。
`width_unmeasured` は、大半の成分で見かけ幅を測れず、他の検査をどれも行えなかった
ときに出る。2<!--n:count--> つの長さと限界は下の実行を見て選んだので、これらの実行は独立した
検証ではなく開発用のデータである。

高さの 0.1<!--n:definition--> より多くを失った実行を「損失あり」、0.03<!--n:definition--> 未満しか失わなかった実行を
「健全」と数える。

| 実行 | 損失あり | 健全 | 予測: 捉えた | 予測: 健全で出た | 実測: 捉えた | 実測: 健全で出た | いずれか: 捉えた | いずれか: 健全で出た |
|---|---|---|---|---|---|---|---|---|
| 高さが既知の繊維、23<!--n:value tried--> 度（§1.9） | 13<!--m:synthetic_height.lossy--> | 54<!--m:synthetic_height.sound--> | 7<!--m:synthetic_height.predicted.caught--> | 13<!--m:synthetic_height.predicted.false--> | 12<!--m:synthetic_height.measured.caught--> | 0<!--m:synthetic_height.measured.false--> | 13<!--m:synthetic_height.any.caught--> | 13<!--m:synthetic_height.any.false--> |
| 同じ繊維、ノイズ 0.05<!--n:value tried--> nm、4<!--n:count--> 方向 | 18<!--m:synthetic_height_orientation.lossy--> | 111<!--m:synthetic_height_orientation.sound--> | 8<!--m:synthetic_height_orientation.predicted.caught--> | 21<!--m:synthetic_height_orientation.predicted.false--> | 17<!--m:synthetic_height_orientation.measured.caught--> | 1<!--m:synthetic_height_orientation.measured.false--> | 18<!--m:synthetic_height_orientation.any.caught--> | 22<!--m:synthetic_height_orientation.any.false--> |
| 同梱スキャンの拡大画像（§1.8） | 51<!--m:zoomed_background.tally.lossy--> | 26<!--m:zoomed_background.tally.sound--> | 22<!--m:zoomed_background.tally.predicted.caught--> | 3<!--m:zoomed_background.tally.predicted.false--> | 43<!--m:zoomed_background.tally.measured.caught--> | 1<!--m:zoomed_background.tally.measured.false--> | 44<!--m:zoomed_background.tally.any.caught--> | 4<!--m:zoomed_background.tally.any.false--> |

4<!--n:count--> 方向は、走査線に対して 0<!--n:value tried-->、23<!--n:value tried-->、45<!--n:value tried-->、90<!--n:value tried--> 度である（実験 synthetic_height_orientation）。そこで
実測による警告が出た健全な実行は 1<!--m:synthetic_height_orientation.measured.false_axis_parallel--> 回で、繊維は画像の軸に平行である。画素 1<!--n:value tried--> nm で
90<!--n:value tried--> 度、`spline1d` の実行で、幅を測れなかったという警告であった。描いてみると、補正後の
繊維は高さを保っているが、追跡した線がその中で輪や断片に崩れている。したがって、幅を
測れなかったという警告はそこでも正しく、ただ問題は補正の後で起きている。

### 1.11 `tophat` での走査線ごとの段差

`tophat` が取り除く走査線どうしの高さの段差は、`trendfill` より少ない。隣り合う
走査線の段差を、最小二乗の平面を引いたあと、各行の画素のうち低い方の 60<!--n:definition--> % で
行ごとの中央値を取り（繊維を含めないため）、隣り合う行の中央値の差の絶対値の中央値
として測った（実験 line_steps）。

| 走査 | 生 | `trendfill` | `tophat` |
|---|---|---|---|
| 高等植物 TOC | 0.020<!--m:line_steps.hplantTOC.raw_nm--> nm | 0.004<!--m:line_steps.hplantTOC.trendfill_nm--> nm | 0.019<!--m:line_steps.hplantTOC.tophat_nm--> nm |
| ホヤ CNF | 0.044<!--m:line_steps.tunicate.raw_nm--> nm | 0.005<!--m:line_steps.tunicate.trendfill_nm--> nm | 0.013<!--m:line_steps.tunicate.tophat_nm--> nm |
| Bruker NDTOC | 0.042<!--m:line_steps.NDTOC.raw_nm--> nm | 0.007<!--m:line_steps.NDTOC.trendfill_nm--> nm | 0.021<!--m:line_steps.NDTOC.tophat_nm--> nm |

生の段差のうち、`trendfill` は 0.11<!--m:line_steps.trendfill.over_raw_range[0]-->〜0.20<!--m:line_steps.trendfill.over_raw_range[1]-->、`tophat` は 0.29<!--m:line_steps.tophat.over_raw_range[0]-->〜0.95<!--m:line_steps.tophat.over_raw_range[1]--> を残し、`tophat` は
`trendfill` の 2.6<!--m:line_steps.tophat_over_trendfill_range[0]-->〜4.7<!--m:line_steps.tophat_over_trendfill_range[1]--> 倍を残した。背景にコントラストを合わせて描くと、3<!--n:count--> 枚とも
`tophat` の画像には生の走査の横縞が残っており、ホヤのスキャンを横切る暗い帯は
`trendfill` では消え、`tophat` では残る。`background_warnings` は `trendfill` や
`spline1d` が繊維の高さを失うときに `tophat` を勧める（§1.8）。その勧めに従うと、
繊維の高さは保たれる代わりにこれらの縞が残る。

### 1.12 走査軸に沿う細い繊維

`noise_detect_factor` 画素より細く走査軸に沿って走る繊維に背景の繊維マスクが付くのは、
その短い印がなす物体の大きさによってだけであり（[解析アルゴリズム](algorithms.ja.md) §1.3
、`trendfill` の手順 1<!--n:label-->）、1<!--n:count--> 本の走査線でてっぺんが平らに見えるかどうかは、繊維の軸が
画素格子のどこに来るかで決まる。そこで、走査線に対して 0<!--n:value tried-->、1<!--n:value tried-->、3<!--n:value tried-->、10<!--n:value tried-->、23<!--n:value tried-->、45<!--n:value tried-->、90<!--n:value tried-->° の
角度で直線の繊維を描き、それぞれ軸を 2<!--n:count--> 画素の境目、そこから 1/4 画素ずれた位置、
画素の中心に置いた（実験 narrow_axis_fibers）。各走査には、半径 15<!--n:value tried--> nm の球状の
先端で膨張させた円柱から点標本化した繊維を 3<!--n:count--> 本、平面の傾きと画素ノイズ 0.05<!--n:value tried--> nm
または 0.2<!--n:value tried--> nm を加えた 320<!--n:value tried--> × 320<!--n:value tried--> 画素の上に置いた。円柱は、画素 5<!--n:value tried--> nm で直径 4<!--n:value tried--> nm と
8<!--n:value tried--> nm（見かけの幅 3.2<!--m:narrow_axis_fibers.px5.d4.width_px--> 画素と 4.7<!--m:narrow_axis_fibers.px5.d8.width_px--> 画素）、画素 2<!--n:value tried--> nm で直径 2<!--n:value tried--> nm（5.6<!--m:narrow_axis_fibers.px2.d2.width_px--> 画素）である。
すべての角度・位置・繊維・ノイズで、繊維マスクは、それを使う 2<!--n:count--> つの方法のどちらでも
繊維の軸上の画素の 1.00<!--m:narrow_axis_fibers.mask_min--> 以上を覆い、軸上の補正後の高さの中央値は、真の高さの
`trendfill` で 0.985<!--m:narrow_axis_fibers.trendfill.height_min--> 以上、`spline1d` で 0.950<!--m:narrow_axis_fibers.spline1d.height_min--> 以上であった。

### 1.13 `spline1d` の平滑化スプラインの節点

`spline1d` の穴埋めは、pandas の `interpolate(method='spline')` を通して、行（列）ごとに
`scipy.interpolate.UnivariateSpline` を作る。平滑化の強さ `s` を渡さないので、scipy の既定値、
つまりその行の有効サンプルの数が使われる。scipy は、有効サンプルでのずれの二乗の和が `s` 以下に
なるまで内側の節点を増やす。そのため、行全体に 1<!--n:count--> つの多項式を当てはめたときの、ずれの二乗平均の平方根が
1<!--n:definition--> nm 以下なら、内側の節点は置かれず、その多項式（既定では
2<!--c:afm_nanofiber_analyzer/pipeline.py::ProcParams.spline1d_degree--> 次式）が最小二乗法で当てはめられる。節点が入るかどうかは、高さを nm で
測ったときのずれの大きさで決まる。

各テスト入力を既定の設定の `spline1d` で補正し、pandas が作るスプラインを記録した（実験
spline1d_spline_knots）。

| 入力 | スプラインで埋めた行 | 内側の節点の無い行 | 内側の節点の最大数 | ずれの二乗平均の平方根の最大 (nm) |
|---|---|---|---|---|
| チュニケート CNF | 1023<!--m:spline1d_spline_knots.tunicate.spline_rows--> | 1023<!--m:spline1d_spline_knots.tunicate.no_interior_knot_rows--> | 0<!--m:spline1d_spline_knots.tunicate.max_interior_knots--> | 0.810<!--m:spline1d_spline_knots.tunicate.max_rms_residual_nm--> |
| 高等植物 TOC | 1023<!--m:spline1d_spline_knots.hplantTOC.spline_rows--> | 1023<!--m:spline1d_spline_knots.hplantTOC.no_interior_knot_rows--> | 0<!--m:spline1d_spline_knots.hplantTOC.max_interior_knots--> | 0.142<!--m:spline1d_spline_knots.hplantTOC.max_rms_residual_nm--> |
| Bruker NDTOC | 1023<!--m:spline1d_spline_knots.NDTOC.spline_rows--> | 1023<!--m:spline1d_spline_knots.NDTOC.no_interior_knot_rows--> | 0<!--m:spline1d_spline_knots.NDTOC.max_interior_knots--> | 0.381<!--m:spline1d_spline_knots.NDTOC.max_rms_residual_nm--> |

どの入力でも、スプラインで埋めたすべての行に内側の節点は無かった。つまり、これらの入力では、
`spline1d` の穴埋めは、行ごとに 2<!--c:afm_nanofiber_analyzer/pipeline.py::ProcParams.spline1d_degree--> 次式を最小二乗法で当てはめたものになっている。

## 2. 二値化

[解析アルゴリズム](algorithms.ja.md) §2 を参照。

### 2.1 直線性フィルタのエッジマップ

1.0.0 までは、外接矩形内のマスク全体からエッジマップを作っていた。同梱
スキャン 3<!--m:hough_edge_map.identical--> 枚すべてで、最終的な二値化マスクはどちらでもビット単位で一致する
（実験 hough_edge_map）。

### 2.2 リッジ回収

チュニケートの走査では、二値化マスクから 10<!--n:value tried--> px 以上離れた画素の
99.8<!--m:ridge_hysteresis.ridge.far_below_low_percent--> % が、リッジ応答のヒステリシスの低い側のレベルを下回る（実験
ridge_hysteresis）。

### 2.3 Closing

closing は、厚さ 3<!--n:value tried--> px 以上のマスク成分どうしを 2<!--m:closing_gaps.thick3.largest_gap_joined_px--> px までの隙間越しに
つなぐが、厚さ 1<!--n:value tried--> px の線どうしはつながない（試した 3<!--n:count--> 通りの隙間で
0<!--m:closing_gaps.thick1.gaps_joined--> 件。実験 closing_gaps）。

### 2.4 局所しきい値

ほかはすべて既定値のまま、全体のしきい値だけで二値化すると、マスクは次のように
変わる（実験 local_threshold）。マスクの平均の幅は、最終的なマスクの面積を最終的な
スケルトンの長さで割ったものである。2<!--n:count--> つの高さは中央値で、3<!--n:definition--> px 以内でいちばん
高い高さに対する百分率である。

| スキャン | マスクの平均の幅、全体のみ → 両方 (px) | マスクのかたまりの数 | 最終スケルトンの分岐点 | 局所しきい値が落とす画素 / 残す画素の高さ (%) |
|---|---|---|---|---|
| チュニケート CNF | 15.6<!--m:local_threshold.tunicate.global.mask_width_px--> → 10.1<!--m:local_threshold.tunicate.both.mask_width_px--> | 1<!--m:local_threshold.tunicate.global.mask_components--> → 11<!--m:local_threshold.tunicate.both.mask_components--> | 69<!--m:local_threshold.tunicate.global.branch_points--> → 33<!--m:local_threshold.tunicate.both.branch_points--> | 25<!--m:local_threshold.tunicate.removed_percent_of_crest--> / 83<!--m:local_threshold.tunicate.kept_percent_of_crest--> |
| 高等植物 TOC | 12.6<!--m:local_threshold.hplantTOC.global.mask_width_px--> → 8.9<!--m:local_threshold.hplantTOC.both.mask_width_px--> | 8<!--m:local_threshold.hplantTOC.global.mask_components--> → 8<!--m:local_threshold.hplantTOC.both.mask_components--> | 6<!--m:local_threshold.hplantTOC.global.branch_points--> → 5<!--m:local_threshold.hplantTOC.both.branch_points--> | 34<!--m:local_threshold.hplantTOC.removed_percent_of_crest--> / 75<!--m:local_threshold.hplantTOC.kept_percent_of_crest--> |
| Bruker NDTOC | 12.9<!--m:local_threshold.NDTOC.global.mask_width_px--> → 9.5<!--m:local_threshold.NDTOC.both.mask_width_px--> | 22<!--m:local_threshold.NDTOC.global.mask_components--> → 24<!--m:local_threshold.NDTOC.both.mask_components--> | 156<!--m:local_threshold.NDTOC.global.branch_points--> → 75<!--m:local_threshold.NDTOC.both.branch_points--> | 35<!--m:local_threshold.NDTOC.removed_percent_of_crest--> / 72<!--m:local_threshold.NDTOC.kept_percent_of_crest--> |

同梱スキャン 3<!--m:kink_reference.scans--> 枚すべての高さ画像に重ねて描くと、局所しきい値が落とす画素は、繊維の斜面の下のほうである。繊維が 1<!--n:count--> 本だけで離れている場所では、
マスクが細くなるだけである。次に書くつながりが見られたのは、繊維が近くを並んで
走るか、背景に凹凸のある、チュニケートと Bruker のスキャンである。全体のしきい値だけでは、近くを並んで走る
2<!--n:count--> 本の繊維が斜面どうしでつながって 1<!--n:count--> つのかたまりになり、スケルトンがその間を
通った。チュニケートのスキャンでは、網目全体がひとつのかたまりになった。Bruker の
スキャンでは、背景のミミズ状の凹凸が繊維の斜面に触れて繊維のマスクとつながり、
スケルトンに横枝を残した。局所しきい値を加えると、そうした凹凸は繊維から離れ、
二値化の後段のフィルタで取り除かれた。

### 2.5 直線性フィルタ

3<!--m:linearity_filter.inputs--> 個のテスト入力（実験 linearity_filter）で、$s_{	ext{ratio}}$ は最大 5.16<!--m:linearity_filter.s_ratio_max--> に
なり、$s_{	ext{ratio}} > 1$ となったかたまりは 154<!--m:linearity_filter.s_ratio_above_one--> 個あった。フィルタが消したかたまりのうち、
最大の差し渡しが `h_length` に届くものは 161<!--m:linearity_filter.removed_reaching_h_length--> 個で、すべてを補正後の高さ画像に
重ねて描き、目で判断した。ほとんどは背景の凹凸、粒子、高等植物のスキャンの
走査線のグリッチであったが、2<!--m:linearity_filter.removed_fiber_pieces--> 個は本物の繊維の片であった。チュニケートの
スキャンで画像の端に届く曲がった短い片と、Bruker のスキャンで画像の端に切られた繊維の
端である。

行の向きに走る合成の帯（面積 865<!--m:linearity_filter.band.horizontal.area--> 画素）では、囲む長方形で切り出した画像の
中に Canny が見つけた輪郭は、フィルタが付ける 1<!--n:literal in the quoted code--> 画素の余白ありで 264<!--m:linearity_filter.band.horizontal.edge_pixels--> 画素、
余白なしで 14<!--m:linearity_filter.band.horizontal.edge_pixels_unpadded--> 画素（すべて丸い両端）であった。点数は 1.39<!--m:linearity_filter.band.horizontal.s_ratio--> で、帯は残った。
同じ帯を 45<!--n:definition--> 度に傾けると（面積 620<!--m:linearity_filter.band.diagonal.area--> 画素）、輪郭は 364<!--m:linearity_filter.band.diagonal.edge_pixels--> 画素
（余白なしで 356<!--m:linearity_filter.band.diagonal.edge_pixels_unpadded--> 画素）、点数は 1.81<!--m:linearity_filter.band.diagonal.s_ratio--> で、帯は残った。

Bruker スキャン上の、1000<!--n:literal in the quoted code--> px 未満ではっきり見える繊維のうち最もまっすぐな 2<!--n:count--> 本を
（実験 linearity_axis_fibers）、走査したままの向きと、走査全体を回して各繊維のかたまりの
主軸が列に沿うようにした向き、さらに 90<!--n:definition--> 度回して行に沿うようにした向きで解析した。
5<!--n:label--> 列目は、輪郭のうち囲む長方形の辺の上にある画素の数で、Canny がこれを見つけられるのは
余白があるからである。フィルタが検査した場合は、どれも残した。

| 繊維 | 向き | 面積 (px) | 輪郭の画素 | うち長方形の辺の上 | $s_{	ext{ratio}}$ |
|---|---|---|---|---|---|
| 1<!--n:label--> 本目 | 走査したまま、主軸 91.1<!--m:linearity_axis_fibers.a.original_axis_deg--> 度 | 871<!--m:linearity_axis_fibers.a.original.area--> | 300<!--m:linearity_axis_fibers.a.original.outline_px--> | 22<!--m:linearity_axis_fibers.a.original.outline_on_box_sides_px--> | 2.52<!--m:linearity_axis_fibers.a.original.s_ratio--> |
| 2<!--n:label--> 本目 | 走査したまま、主軸 63.4<!--m:linearity_axis_fibers.b.original_axis_deg--> 度 | 482<!--m:linearity_axis_fibers.b.original.area--> | 177<!--m:linearity_axis_fibers.b.original.outline_px--> | 18<!--m:linearity_axis_fibers.b.original.outline_on_box_sides_px--> | 1.28<!--m:linearity_axis_fibers.b.original.s_ratio--> |
| 2<!--n:label--> 本目 | 列に沿う向き | 574<!--m:linearity_axis_fibers.b.columns.area--> | 247<!--m:linearity_axis_fibers.b.columns.outline_px--> | 36<!--m:linearity_axis_fibers.b.columns.outline_on_box_sides_px--> | 1.83<!--m:linearity_axis_fibers.b.columns.s_ratio--> |
| 2<!--n:label--> 本目 | 行に沿う向き | 685<!--m:linearity_axis_fibers.b.rows.area--> | 339<!--m:linearity_axis_fibers.b.rows.outline_px--> | 19<!--m:linearity_axis_fibers.b.rows.outline_on_box_sides_px--> | 3.16<!--m:linearity_axis_fibers.b.rows.s_ratio--> |

1<!--n:label--> 本目は、回すと脇の背景の凹凸とつながり、かたまりは 1349<!--m:linearity_axis_fibers.a.columns.area--> px と 1367<!--m:linearity_axis_fibers.a.rows.area--> px になった。
フィルタはこの大きさを検査しない。どちらの繊維も、どの向きでも最終の二値化マスクに
残った（補正後の画像で確認した）。対象は 1<!--n:count--> 枚のスキャンの 2<!--n:count--> 本である。

まっすぐな形の判定が、それでも角度にどれだけ左右されるかを、両端の丸い合成の棒で
測った。0<!--n:value tried--> 度から 90<!--n:value tried--> 度まで 5<!--n:value tried--> 度ごとに、それぞれ画素以下の位置をランダムに
3<!--n:value tried--> 通りずらして描き、1<!--n:count--> 本ずつフィルタに通した（実験 linearity_rotated_rods）。表は、各棒の
57<!--m:linearity_rotated_rods.placements--> 通りの置き方のうち、残った数である。

| 幅 (px) | 長さ 16<!--n:value tried--> px | 20<!--n:value tried--> | 22<!--n:value tried--> | 24<!--n:value tried--> | 26<!--n:value tried--> | 28<!--n:value tried--> | 32<!--n:value tried--> | 40<!--n:value tried--> |
|---|---|---|---|---|---|---|---|---|
| 3<!--n:value tried--> | 0<!--m:linearity_rotated_rods.w3.l16.kept--> | 20<!--m:linearity_rotated_rods.w3.l20.kept--> | 46<!--m:linearity_rotated_rods.w3.l22.kept--> | 57<!--m:linearity_rotated_rods.w3.l24.kept--> | 57<!--m:linearity_rotated_rods.w3.l26.kept--> | 57<!--m:linearity_rotated_rods.w3.l28.kept--> | 57<!--m:linearity_rotated_rods.w3.l32.kept--> | 57<!--m:linearity_rotated_rods.w3.l40.kept--> |
| 5<!--n:value tried--> | 0<!--m:linearity_rotated_rods.w5.l16.kept--> | 12<!--m:linearity_rotated_rods.w5.l20.kept--> | 37<!--m:linearity_rotated_rods.w5.l22.kept--> | 52<!--m:linearity_rotated_rods.w5.l24.kept--> | 56<!--m:linearity_rotated_rods.w5.l26.kept--> | 57<!--m:linearity_rotated_rods.w5.l28.kept--> | 57<!--m:linearity_rotated_rods.w5.l32.kept--> | 57<!--m:linearity_rotated_rods.w5.l40.kept--> |
| 7<!--n:value tried--> | 0<!--m:linearity_rotated_rods.w7.l16.kept--> | 8<!--m:linearity_rotated_rods.w7.l20.kept--> | 22<!--m:linearity_rotated_rods.w7.l22.kept--> | 50<!--m:linearity_rotated_rods.w7.l24.kept--> | 56<!--m:linearity_rotated_rods.w7.l26.kept--> | 57<!--m:linearity_rotated_rods.w7.l28.kept--> | 57<!--m:linearity_rotated_rods.w7.l32.kept--> | 57<!--m:linearity_rotated_rods.w7.l40.kept--> |
| 9<!--n:value tried--> | 0<!--m:linearity_rotated_rods.w9.l16.kept--> | 5<!--m:linearity_rotated_rods.w9.l20.kept--> | 11<!--m:linearity_rotated_rods.w9.l22.kept--> | 30<!--m:linearity_rotated_rods.w9.l24.kept--> | 52<!--m:linearity_rotated_rods.w9.l26.kept--> | 57<!--m:linearity_rotated_rods.w9.l28.kept--> | 57<!--m:linearity_rotated_rods.w9.l32.kept--> | 57<!--m:linearity_rotated_rods.w9.l40.kept--> |

棒は、幅 3<!--n:value tried--> px では長さ 24<!--m:linearity_rotated_rods.w3.shortest_always_kept--> px から、ほかの幅では 28<!--m:linearity_rotated_rods.w9.shortest_always_kept--> px から、どの置き方でも
残り、長さ 16<!--m:linearity_rotated_rods.w9.longest_never_kept--> px ではどの置き方でも残らなかった。その間の長さでは、残るかどうかが
角度と置き方で変わった。

### 2.6 直線性フィルタが検査しないかたまり

直線性フィルタは、面積 1000<!--n:literal in the quoted code--> 画素以上のかたまりを検査せずに残す。各テスト入力を、
コードのとおりの場合と、すべてのかたまりを検査する場合とでフィルタにかけた（実験
linearity_large_exemption。両方の実行時間も記録している）。

| 入力 | 1000<!--n:literal in the quoted code--> px 以上のかたまり | そのうち検査すると消えるもの |
|---|---|---|
| チュニケート CNF | 9<!--m:linearity_large_exemption.tunicate.large_components--> | 0<!--m:linearity_large_exemption.tunicate.large_removed_if_tested--> |
| 高等植物 TOC | 4<!--m:linearity_large_exemption.hplantTOC.large_components--> | 0<!--m:linearity_large_exemption.hplantTOC.large_removed_if_tested--> |
| Bruker NDTOC | 15<!--m:linearity_large_exemption.NDTOC.large_components--> | 0<!--m:linearity_large_exemption.NDTOC.large_removed_if_tested--> |
どの入力でも、大きなかたまりを検査して消えるものは無かった。一方、検査すると
フィルタの時間は数倍になり、チュニケートのスキャンでは十倍を超えた。大きな
切り出しの Hough 変換は時間がかかるからである。ただし、大きな汚れのかたまりのような、
線の形をしていない大きなものも、検査されずに残る。

### 2.7 高さフィルタ

高さフィルタ（`Segmenter.remove_low_component`）は、最大の高さが `low_threshold`
（既定値 1.8<!--c:afm_nanofiber_analyzer/pipeline.py::ProcParams.low_threshold--> nm）に届かないかたまりを消す。二値化のほかの段の後に動き、それらが
残したかたまりだけを見る（`Segmenter.__call__`）。各テスト入力を既定値で解析し
（実験 low_threshold_removal）、フィルタが消したかたまりをすべて補正後の高さ画像
（−0.5<!--n:display range-->〜3<!--n:display range--> nm で表示）に重ねて描き、目視で判断した。

| 入力 | 検査したかたまり | 消えたもの | 消えたものの最大の高さ (nm) | 残ったものの最大の高さの最小値 (nm) |
|---|---|---|---|---|
| チュニケート CNF | 22<!--m:low_threshold_removal.tunicate.tested--> | 5<!--m:low_threshold_removal.tunicate.removed--> | 0.69–1.02<!--m:low_threshold_removal.tunicate.removed_max_nm--> | 2.29<!--m:low_threshold_removal.tunicate.kept_lowest_max_nm--> |
| 高等植物 TOC | 15<!--m:low_threshold_removal.hplantTOC.tested--> | 7<!--m:low_threshold_removal.hplantTOC.removed--> | 0.65–1.67<!--m:low_threshold_removal.hplantTOC.removed_max_nm--> | 1.83<!--m:low_threshold_removal.hplantTOC.kept_lowest_max_nm--> |
| Bruker NDTOC | 198<!--m:low_threshold_removal.NDTOC.tested--> | 171<!--m:low_threshold_removal.NDTOC.removed--> | 0.72–1.80<!--m:low_threshold_removal.NDTOC.removed_max_nm--> | 2.16<!--m:low_threshold_removal.NDTOC.kept_lowest_max_nm--> |

消えたかたまりを後の段が戻すことは無かった。チュニケートのスキャンでは、消えた
かたまりのうち 2<!--m:low_threshold_removal.tunicate.removed.fibril--> 個は細い筋で、著者はこれをフィブリル（解繊の際に太い繊維から
剥離したものと考えられる）と判断した。2<!--m:low_threshold_removal.tunicate.removed.line--> 個は一本の走査線に沿う横筋、画像の端の
1<!--m:low_threshold_removal.tunicate.removed.unclear--> 個は何か判断できなかった。高等植物スキャンでは、5<!--m:low_threshold_removal.hplantTOC.removed.fibril--> 個が著者が同じ種類の
フィブリルと判断した細い筋、1<!--m:low_threshold_removal.hplantTOC.removed.line--> 個が走査線のグリッチの断片で、画像の端の 1<!--m:low_threshold_removal.hplantTOC.removed.unclear--> 個はおそらくフィブリルだが確かには判断
できなかった。
Bruker スキャンでは、消えたかたまりは背景を覆う低い筋の網目の断片で、著者は大部分を
剥離したフィブリルと判断した。したがって既定値の解析は、太い主たるフィブリルを測り、
剥離した細いフィブリルを測定対象から外す。高等植物スキャンでは、しきい値がフィブリルの
高さの範囲にかかっている。残ったかたまりで最も低いもの（フィブリル）は 1.83<!--m:low_threshold_removal.hplantTOC.kept_lowest_max_nm--> nm に
届き、消えた筋は 1.67<!--m:low_threshold_removal.hplantTOC.removed_max_nm[1]--> nm まで届く。

最大の高さが 2.6<!--c:scripts/measure_docs.py::LOW_THRESHOLD_KEPT_LOW_NM--> nm 未満で残ったかたまりも描いた。チュニケートのスキャンでは
1<!--m:low_threshold_removal.tunicate.kept_below_limit.fibril--> 個で、絡み合いの交差の間にあるフィブリルの短い片である。高等植物スキャンでは
3<!--m:low_threshold_removal.hplantTOC.kept_below_limit.fibril--> 個ともフィブリルである。Bruker スキャンでは 4<!--m:low_threshold_removal.NDTOC.kept_below_limit.fibril--> 個がフィブリル、3<!--m:low_threshold_removal.NDTOC.kept_below_limit.particle--> 個が低い
網目の断片で、それぞれに明るい粒子が乗っている。フィルタはかたまりごとの最大値を読む
ので、低い筋の上に粒子があると、その筋は残る。

同じ実験で、`low_threshold` を切った解析も行った。チュニケートのスキャンでは、
消えていたかたまりがすべて残った（フィブリルの筋 2<!--m:low_threshold_removal.tunicate.off.kept.fibril--> 個、横筋の断片
2<!--m:low_threshold_removal.tunicate.off.kept.line--> 個、判断できなかったもの 1<!--m:low_threshold_removal.tunicate.off.kept.unclear--> 個）。高等植物スキャンでも同様に、
フィブリルの筋 5<!--m:low_threshold_removal.hplantTOC.off.kept.fibril--> 個、グリッチの断片 1<!--m:low_threshold_removal.hplantTOC.off.kept.line--> 個、判断できなかったもの
1<!--m:low_threshold_removal.hplantTOC.off.kept.unclear--> 個が残った。既定値で残る繊維の範囲では、骨格と分岐点はほとんど変わらなかった。

| 入力 | 骨格の画素 | そのうち変わったもの | 分岐点 | そのうち変わったもの |
|---|---|---|---|---|
| チュニケート CNF | 8068<!--m:low_threshold_removal.tunicate.off.skeleton_px--> | 0<!--m:low_threshold_removal.tunicate.off.skeleton_px_changed--> | 33<!--m:low_threshold_removal.tunicate.off.branch_points--> | 0<!--m:low_threshold_removal.tunicate.off.branch_points_changed--> |
| 高等植物 TOC | 1903<!--m:low_threshold_removal.hplantTOC.off.skeleton_px--> | 0<!--m:low_threshold_removal.hplantTOC.off.skeleton_px_changed--> | 4<!--m:low_threshold_removal.hplantTOC.off.branch_points--> | 0<!--m:low_threshold_removal.hplantTOC.off.branch_points_changed--> |
| Bruker NDTOC | 9139<!--m:low_threshold_removal.NDTOC.off.skeleton_px--> | 6<!--m:low_threshold_removal.NDTOC.off.skeleton_px_changed--> | 71<!--m:low_threshold_removal.NDTOC.off.branch_points--> | 0<!--m:low_threshold_removal.NDTOC.off.branch_points_changed--> |

フィルタを切ったときだけ残る 20<!--n:definition--> px 以上の片のうち、既定値で残る繊維に接する
ものは、チュニケートのスキャンで 0<!--m:low_threshold_removal.tunicate.off.attached--> 個、高等植物スキャンで 0<!--m:low_threshold_removal.hplantTOC.off.attached--> 個、Bruker
スキャンで 1<!--m:low_threshold_removal.NDTOC.off.attached--> 個であった。Bruker スキャンのその片は、残る繊維の端から続く低い筋で、
変わった 6<!--m:low_threshold_removal.NDTOC.off.skeleton_px_changed--> 画素はそこにある。その繊維は長く追跡されるようになるが、分岐点は
現れず、残る繊維が切れることは無い。

したがって `low_threshold` を下げると、二値化の前の段がかたまりとして残した細い
フィブリルが加わる。走査線の横筋やグリッチの断片も一緒に加わり、繊維として測られる
ので、GUI04 で手で除外する必要がある。Bruker スキャンの例のように残る繊維と端で
つながった筋は、その繊維の追跡の一部になるので、繊維ごとでなければ除外できない。
前の段が消した筋は、高さフィルタでは戻らない。

### 2.8 解析が残す最短の繊維

`measure.length_floor_nm` は、バンドルの下限長を
$\max(\texttt{h\_length},\ \texttt{area\_min} / W)$ 画素に、大きいほうのサンプリング間隔（nm/px）を
掛けた長さとする。$W$ はバンドルの見かけ幅の中央値である。GUI03 は、同じ
グループにまとめたバンドルの下限が違うと警告する。この下限を確かめるため、長さ 12<!--n:value tried-->〜56<!--n:value tried--> px の合成の直線繊維を、
0<!--n:value tried-->〜90<!--n:value tried--> 度の 10<!--n:value tried--> 度ごとに、画素未満のずれ 3<!--c:scripts/measure_docs.py::len(LENGTH_FLOOR_OFFSETS_PX)--> 通りで描き（走査 1<!--n:count--> 枚に 30<!--m:length_floor_completeness.fibers_per_scan--> 本）、キンクの掃引と
同じ繊維と背景、画素ノイズ 0.05<!--n:value tried--> nm で、既定の設定で解析した（実験
length_floor_completeness）。

| 測った $W$ (px) | 下限 (px) | どの置き方でも残る長さ (px) | 失われた最長の長さ (px) | 下限以上で失われた本数 | 下限より短い繊維の最長の測定長 (px) |
|---|---|---|---|---|---|
| 2.0<!--m:length_floor_completeness.w3.measured_width_px--> | 50.0<!--m:length_floor_completeness.w3.floor_px--> | 48<!--m:length_floor_completeness.w3.shortest_always_kept_px--> | 46<!--m:length_floor_completeness.w3.longest_with_loss_px--> | 0<!--m:length_floor_completeness.w3.lost_at_or_above_floor--> | 78<!--m:length_floor_completeness.w3.longest_measured_below_floor_px--> |
| 2.75<!--m:length_floor_completeness.w4.measured_width_px--> | 36.4<!--m:length_floor_completeness.w4.floor_px--> | 30<!--m:length_floor_completeness.w4.shortest_always_kept_px--> | 28<!--m:length_floor_completeness.w4.longest_with_loss_px--> | 0<!--m:length_floor_completeness.w4.lost_at_or_above_floor--> | 90<!--m:length_floor_completeness.w4.longest_measured_below_floor_px--> |
| 3.5<!--m:length_floor_completeness.w5.measured_width_px--> | 28.6<!--m:length_floor_completeness.w5.floor_px--> | 22<!--m:length_floor_completeness.w5.shortest_always_kept_px--> | 20<!--m:length_floor_completeness.w5.longest_with_loss_px--> | 0<!--m:length_floor_completeness.w5.lost_at_or_above_floor--> | 53<!--m:length_floor_completeness.w5.longest_measured_below_floor_px--> |
| 4.5<!--m:length_floor_completeness.w6.5.measured_width_px--> | 22.2<!--m:length_floor_completeness.w6.5.floor_px--> | 18<!--m:length_floor_completeness.w6.5.shortest_always_kept_px--> | 16<!--m:length_floor_completeness.w6.5.longest_with_loss_px--> | 0<!--m:length_floor_completeness.w6.5.lost_at_or_above_floor--> | 32<!--m:length_floor_completeness.w6.5.longest_measured_below_floor_px--> |
| 5.75<!--m:length_floor_completeness.w8.measured_width_px--> | 20.0<!--m:length_floor_completeness.w8.floor_px--> | 18<!--m:length_floor_completeness.w8.shortest_always_kept_px--> | 16<!--m:length_floor_completeness.w8.longest_with_loss_px--> | 0<!--m:length_floor_completeness.w8.lost_at_or_above_floor--> | 21<!--m:length_floor_completeness.w8.longest_measured_below_floor_px--> |
| 8.6<!--m:length_floor_completeness.w12.measured_width_px--> | 20.0<!--m:length_floor_completeness.w12.floor_px--> | 18<!--m:length_floor_completeness.w12.shortest_always_kept_px--> | 16<!--m:length_floor_completeness.w12.longest_with_loss_px--> | 0<!--m:length_floor_completeness.w12.lost_at_or_above_floor--> | 21<!--m:length_floor_completeness.w12.longest_measured_below_floor_px--> |

「どの置き方でも残る長さ」は、その長さ以上がすべて残る最短の長さである。追跡した中心線の
点の半分より多くが繊維の軸の上にあれば、その繊維は残ったとみなす。下限以上の繊維は
1<!--n:count--> 本も失われず、どの設定でも下限より短い繊維の一部が失われた。補正後の画像に重ねて
描くと、$W$ = 2.0<!--m:length_floor_completeness.w3.measured_width_px--> px と 3.5<!--m:length_floor_completeness.w5.measured_width_px--> px の設定の下限の走査では、すべての繊維に中心線が
乗っている。より短い走査で失われたとした繊維は画像に写っており、中心線が乗っていない。

下限は測った長さと比べる。表の最後の列のとおり、下限より短く描いた繊維が下限より
長く測られることがある。描いてみると、$W$ = 2.75<!--m:length_floor_completeness.w4.measured_width_px--> px と 3.5<!--m:length_floor_completeness.w5.measured_width_px--> px で最も長いものは、中心線が
片方の端から背景の模様に沿って続いている繊維である。こうした繊維は、それを残した
バンドルでは下限を通る。この実験が扱うのは、高さとノイズが 1<!--n:count--> 通りの直線の繊維で、
走査の中の繊維の幅はそろっている。バンドルの幅の中央値より細い繊維は、バンドルが
報告する下限より長い、自身の下限を持つことがある。

## 3. 細線化

[解析アルゴリズム](algorithms.ja.md) §3 を参照。

### 3.1 画像端での細線化

同梱スキャンでは、端を複製しない場合、画像の外へ抜けるトラックの最後の
5<!--n:definition--> 点が、法線方向に測って高さの稜線から中央値で 3.9<!--m:border_drift.plain.end_median_px--> px 離れており、繊維の
中ほどの 0.9<!--m:border_drift.plain.middle_median_px--> px と対比される。複製すると、端の点は稜線から 1.1<!--m:border_drift.padded.end_median_px--> px になる
（実験 border_drift）。12<!--c:afm_nanofiber_analyzer/skeletonizer.py::DEFAULT_BORDER_PAD--> px の縁帯より内側のスケルトンは、同梱スキャン
3<!--m:border_padding.identical_inside_band--> 枚すべてで本補正の有無によらず完全に一致した（実験 border_padding）。ただし
これは保証ではない。

### 3.2 `bp_height` と繊維の高さ

既定の `bp_height` 10<!--c:afm_nanofiber_analyzer/pipeline.py::ProcParams.bp_height--> nm は、どの同梱スキャンでもスケルトン下の高さの
中央値（1.7<!--m:bg_stats.hplantTOC.skeleton_height_median_nm-->〜7.9<!--m:bg_stats.tunicate.skeleton_height_median_nm--> nm、§1.1）より高い。最初のスケルトンの分岐点の高さ
（実験 branch_pruning）は、チュニケートのスキャンでは中央値 9.2<!--m:branch_pruning.tunicate.bp_height_median_nm--> nm で、分岐点の
41<!--m:branch_pruning.tunicate.bp_at_or_above_percent--> % が `bp_height` に届く。ほかのスキャンではひとつも届かない（中央値は高等植物の
スキャンで 1.8<!--m:branch_pruning.hplantTOC.bp_height_median_nm--> nm、Bruker のスキャンで 2.0<!--m:branch_pruning.NDTOC.bp_height_median_nm--> nm）。そこではすべての分岐点が「低い」になり、高さによる区別は何もしない。

チュニケートの高さ画像に重ねて描くと、`bp_height` 以上の分岐点は、2<!--n:count--> 本の繊維が
交差する場所か、1<!--n:count--> 本がもう 1<!--n:count--> 本に合流する場所にある。重なった 2<!--n:count--> 本の繊維の高さが
足し合わされる場所である。それより低い分岐点にも、交差や合流が含まれる。たとえば
スキャンの下部の絡まりにある、細い繊維どうしの交差である。そのため、このスキャン
では、分岐点が低いことは偽の枝であることの印にならない。

高さで決める枝刈りは、最終的なスケルトンを少ししか変えない。この処理を外すと、
変わるスケルトンの画素は、チュニケートのスキャンで 8077<!--m:branch_pruning.tunicate.final_pixels--> 画素のうち 1<!--m:branch_pruning.tunicate.skipped.final_changed_pixels--> 画素、
高等植物のスキャンで 1908<!--m:branch_pruning.hplantTOC.final_pixels--> 画素のうち 10<!--m:branch_pruning.hplantTOC.skipped.final_changed_pixels--> 画素、Bruker のスキャンで 9195<!--m:branch_pruning.NDTOC.final_pixels--> 画素のうち
194<!--m:branch_pruning.NDTOC.skipped.final_changed_pixels--> 画素である。この処理が刈る短い枝の多くは、[解析アルゴリズム](algorithms.ja.md)
§3.5 のとげ刈りが、長さだけで判断して刈り直す。とげ刈りを止めると、この処理を外した
ときに変わる画素は、同じ 3<!--n:count--> 枚のスキャンでそれぞれ 133<!--m:branch_pruning.tunicate.spurs_off.skipped.final_changed_pixels-->、154<!--m:branch_pruning.hplantTOC.spurs_off.skipped.final_changed_pixels-->、966<!--m:branch_pruning.NDTOC.spurs_off.skipped.final_changed_pixels--> 画素
になる。

変わる画素を補正後の高さ画像に重ねて描くと、この処理を外したときに増える画素は、次の
3<!--n:count--> 種類であった。線の角の 1<!--n:definition--> 画素の段差、繊維の端から先の繊維より低い所へ延びる線や
端の釣り針形の曲がり、そして分岐点から伸びる短い枝である。短い枝の行き先は、かすかな
筋や小さな盛り上がりで、繊維かどうかは画像からは見分けられない。

すべての分岐点を「低い」として扱うと、最終的なスケルトンが変わる画素は、3<!--n:count--> 枚の
スキャンでそれぞれ 0<!--m:branch_pruning.tunicate.all_low.final_changed_pixels-->、0<!--m:branch_pruning.hplantTOC.all_low.final_changed_pixels-->、0<!--m:branch_pruning.NDTOC.all_low.final_changed_pixels--> である。高い分岐点があるのはチュニケートの
スキャンだけで、そこで高さによって残された枝も、最終的なスケルトンには残らない。つまり
既定の設定では、この処理のうち結果に表れているのは低い分岐点のまわりの刈り取りで、
高さによる区別は表れていない。

### 3.3 ループの囲み

同梱スキャンでは、マスク内部の穴が残すループ 1<!--n:count--> つが、その輪の上に分岐点を
1<!--m:loop_candidates.all.branch_points_range[0]-->〜4<!--m:loop_candidates.all.branch_points_range[1]--> 個作る。充填の大きさの条件を満たす 19<!--m:loop_candidates.candidates--> 個の囲みを高さ画像で
目視すると、8<!--m:loop_candidates.fiber.count--> 個は繊維の内側に、9<!--m:loop_candidates.crossing.count--> 個は交差にあり、tunicate のスキャンの
1<!--m:loop_candidates.gap.count--> 個は、別々の 2<!--n:count--> 本の繊維が囲む細長い隙間であった。2<!--n:count--> 本は溝をはさんで並び、
両端で接している。残る 1<!--m:loop_candidates.particle.count--> 個は Bruker のスキャンで、淡い筋の端にある粒子の内側にある。内部の高さの中央値は、どの囲みでも周囲リッジの中央値の
83<!--m:loop_candidates.all.ratio_percent_range[0]-->〜105<!--m:loop_candidates.all.ratio_percent_range[1]--> % であり、隙間の 83<!--m:loop_candidates.gap.ratio_percent_range[0]--> % もこの範囲に、繊維の内側にあるループのアーティファクトの
ひとつのすぐ上に入る（実験 loop_candidates）。そのため、この比の
しきい値では、ループのアーティファクトをすべて塗りつぶしつつ隙間だけを残すことは
できない。実際に隙間も塗りつぶされ、描いてみると、2<!--n:count--> 本の繊維は溝の中を通る
1<!--n:count--> 本の線にまとめられていた。そうした隙間は、合成画像でも作った（§3.4）。

### 3.4 2 本の繊維が囲む細長い隙間

まっすぐな 2<!--n:count--> 本の繊維がレンズ形の隙間をはさんで分かれ、また合わさる合成画像
24<!--m:loop_sliver.scans--> 枚（断面は高さ 4<!--n:value tried--> nm、標準偏差 1.5<!--n:value tried-->・2<!--n:value tried-->・3<!--n:value tried--> px のガウス形、隙間の幅は 4<!--n:value tried-->〜12<!--n:value tried--> px。
実験 loop_sliver）では、`collapse_skeleton_loops` が調べる大きさの囲みが 4<!--m:loop_sliver.candidates--> 個できた。
内側の高さの中央値は、周りの尾根の 63<!--m:loop_sliver.ratio_percent_range[0]-->〜98<!--m:loop_sliver.ratio_percent_range[1]--> % であった。近い 2<!--n:count--> 本の繊維の斜面が
重なるからである。そのため 4<!--m:loop_sliver.filled--> 個とも 0.3<!--c:afm_nanofiber_analyzer/skeletonizer.py::DEFAULT_LOOP_HEIGHT_RATIO--> のチェックを通って塗りつぶされ、描いて
みると、2<!--n:count--> 本の繊維は隙間の真ん中を通る 1<!--n:count--> 本の線にまとめられていた。隙間がもっと
広いと、囲みが `max_loop_area` より大きくなり、2<!--n:count--> 本のまま残った。これらの画像では、
このチェックが塗りつぶしを止めたことは 1<!--n:count--> 度も無かった。

### 3.5 2 つの刈り取りの端の幅

枝刈り（解析アルゴリズムの §3.3）は、画像の端から `branch_length`（12<!--c:afm_nanofiber_analyzer/pipeline.py::ProcParams.branch_length--> px）以内の端点を
調べず、とげ刈り（同 §3.5）は、端から 2<!--c:afm_nanofiber_analyzer/skeletonizer.py::prune_short_spurs(border_margin)--> px 以内の枝を刈らない。各テスト入力を、片方の
幅を相手の値に変えて 1<!--n:count--> つずつ細線化した（実験 border_margins）。

| 入力 | 枝刈りを 2<!--c:afm_nanofiber_analyzer/skeletonizer.py::prune_short_spurs(border_margin)--> px にしたとき変わった画素 | 端からの最大の距離 (px) | とげ刈りを 12<!--c:afm_nanofiber_analyzer/pipeline.py::ProcParams.branch_length--> px にしたとき変わった画素 | 端からの最大の距離 (px) |
|---|---|---|---|---|
| チュニケート CNF | 0<!--m:border_margins.tunicate.branch_margin_2.changed_px--> | 0<!--m:border_margins.tunicate.branch_margin_2.farthest_from_border_px--> | 8<!--m:border_margins.tunicate.spur_margin_wide.changed_px--> | 12<!--m:border_margins.tunicate.spur_margin_wide.farthest_from_border_px--> |
| 高等植物 TOC | 0<!--m:border_margins.hplantTOC.branch_margin_2.changed_px--> | 0<!--m:border_margins.hplantTOC.branch_margin_2.farthest_from_border_px--> | 0<!--m:border_margins.hplantTOC.spur_margin_wide.changed_px--> | 0<!--m:border_margins.hplantTOC.spur_margin_wide.farthest_from_border_px--> |
| Bruker NDTOC | 8<!--m:border_margins.NDTOC.branch_margin_2.changed_px--> | 7<!--m:border_margins.NDTOC.branch_margin_2.farthest_from_border_px--> | 21<!--m:border_margins.NDTOC.spur_margin_wide.changed_px--> | 13<!--m:border_margins.NDTOC.spur_margin_wide.farthest_from_border_px--> |
描いてみると、枝刈りの幅を狭めると、端へ向かう短い枝が刈られた。とげ刈りの幅を
広げると、コードでは刈られる、端のすぐそばの短いとげが残った。どちらの場合も、
変化は端に沿った帯の中に収まる。2<!--n:count--> つの幅が違う理由は見つからなかった。

### 3.6 分岐点探索の斜め Y カーネル

`imp_tools.branchedPoints` は骨格をヒットオアミスのカーネルと照合する。その
1<!--n:count--> つである斜め Y カーネルは、9<!--n:definition--> マスのうち 4<!--n:definition--> マスを任意として、軸に沿ったカーネルが
取りこぼす角度の Y 分岐を拾う。各テスト入力の既定の骨格で（実験 diagonal_ybranch）、
113<!--m:diagonal_ybranch.all.branch_points--> 個の分岐点のうち 52<!--m:diagonal_ybranch.all.only_diagonal_y--> 個はこのカーネルだけが見つけた。チュニケートのスキャンでは
33<!--m:diagonal_ybranch.tunicate.branch_points--> 個中 15<!--m:diagonal_ybranch.tunicate.only_diagonal_y--> 個、高等植物 TOC のスキャンでは 5<!--m:diagonal_ybranch.hplantTOC.branch_points--> 個中 3<!--m:diagonal_ybranch.hplantTOC.only_diagonal_y--> 個、Bruker のスキャンでは 75<!--m:diagonal_ybranch.NDTOC.branch_points--> 個中 34<!--m:diagonal_ybranch.NDTOC.only_diagonal_y--> 個
である。このカーネルだけが見つけた画素は、どれも
8<!--n:definition--> 連結の骨格近傍を 3<!--n:definition--> つ以上持ち（それより少ない画素: 0<!--m:diagonal_ybranch.all.only_diagonal_y_below_3_neighbours--> 個）、近傍が 2<!--n:definition--> つである
骨格の素直な区間には 1<!--n:count--> つも無い。

### 3.7 繊維の区間ごと取り除かれる輪

`Skeletonizer.remove_small_and_ring` は端点を持たない骨格の成分をすべて取り除く
（アルゴリズムのページの §3.7）。3<!--n:count--> つのテスト入力を既定で解析すると（実験
ring_components）、この段階に届いたそのような成分は 2<!--m:ring_components.all.rings--> 個で、どれもこの段階に
入る骨格とともに補正後の高さ画像に重ねて描いた。チュニケートのスキャンでは、
77<!--m:ring_components.tunicate.ring_pixels--> px の輪が 1<!--m:ring_components.tunicate.rings--> 個あり、網目の 1<!--n:count--> つの目を囲む繊維の区間に沿って走る。その区間は
保存される骨格に無いので、そこに沿って測られる繊維は無い。高等植物 TOC のスキャンでは、
41<!--m:ring_components.hplantTOC.ring_pixels--> px の輪が 1<!--m:ring_components.hplantTOC.rings--> 個あり、短く明るく幅の広い物体の輪郭をなぞる。その物体が繊維かどうかは
判断できなかった。Bruker のスキャンの輪は 0<!--m:ring_components.NDTOC.rings--> 個である。

## 4. 中心線とキンク

[解析アルゴリズム](algorithms.ja.md) §4 を参照。

### 4.1 Y 字分岐の下のまっすぐな繊維

同梱の高等植物 TOC スキャンでは、Y 字分岐の下で、実際には折れていない繊維の
スケルトンを、以前の折れ線規則が 118<!--m:y_branch_kink.old_rule_angle_deg--> 度の「キンク」と読んでいた。中心線上で
判定する現在の規則がその 1<!--n:count--> 幅以内に報告するキンクは 0<!--m:y_branch_kink.current_kinks_within_one_width--> 件である（実験
y_branch_kink）。

### 4.2 半値中点と 1/4 幅を選んだ理由

既定の中心線 `"half_max_025w"` は、この節と次の節の比較から選んだ。

**なぜ半値中点か。** すぐ思いつく代替案は各断面の頂上（最大値の位置）だが、
断面が異方的なフィブリルは、ねじれに伴って最も高い縁を左右交互に向ける。ねじれた
セルロースナノファイバーは AFM で観察されており、AFM の振幅像でそのねじれが見えるのは
断面に明確な角がある場合だけである（Usov ら、2015<!--n:citation-->、*Nat. Commun.* 6<!--n:citation-->, 7564<!--n:citation-->）。合成
データ一式のねじれリボン 5<!--m:synthetic_centerline.ribbons.anisotropic_count--> 本（直線の軸に沿った 4<!--n:value tried-->×2<!--n:value tried-->〜16<!--n:value tried-->×3<!--n:value tried--> nm の
長方形断面、探針 10<!--c:scripts/synthetic_suite.py::RIBBON_TIP_NM--> nm で描画）では、測った 3<!--n:count--> 本の線（既定の線、1/4 高さの
中点、頂上）のうち頂上が 4<!--m:synthetic_centerline.ribbons.crest_farthest_of_three--> 本で軸から最も離れた。頂上の横方向のずれの二乗平均平方根は
既定の線の 0.99<!--m:synthetic_centerline.ribbons.crest_over_default_range[0]-->〜1.48<!--m:synthetic_centerline.ribbons.crest_over_default_range[1]--> 倍で、例外は 0.99<!--m:synthetic_centerline.ribbons.crest_over_default_range[0]--> 倍の、150<!--n:value tried--> nm ごとにねじれる 10<!--n:value tried-->×3<!--n:value tried--> nm の
リボン（一式の中で最も短いねじれ周期）であった。またキンク規則が、円形の
対照繊維を含むリボンの走査 6<!--m:synthetic_centerline.ribbons.count--> 枚で報告したキンクは 0<!--m:synthetic_centerline.ribbons.kinks_reported--> 件であった（実験
synthetic_centerline）。半値より低いレベルが一様に良かったわけではない。1/4 高さの
中点はリボン 5<!--m:synthetic_centerline.ribbons.anisotropic_count--> 本中 4<!--m:synthetic_centerline.ribbons.quarter_closer_than_default--> 本で既定の線より軸に近かったが、細い円形の対照繊維
では背景の凹凸に最大 3.6<!--m:synthetic_centerline.G_circle_d3.max_nm.quarter_max--> nm 引き寄せられた。

**探針の先端。** 揺れが探針によってどう変わるかを、次のように確かめた。
リボンのうち 3<!--n:count--> 本（16<!--n:value tried-->×3<!--n:value tried-->、10<!--n:value tried-->×3<!--n:value tried-->、6<!--n:value tried-->×2<!--n:value tried--> nm、ねじれの周期 300<!--n:value tried--> nm）を、雑音・傾き・
凹凸なしで描き、先端半径 0<!--n:value tried-->（膨張なし）、10<!--n:value tried-->、40<!--n:value tried--> nm の球状の探針で膨張させて、
真の軸の画素トラックの上に各中心線を置いた（実験 ribbon_tip_swing）。表は、トラックの
中ほどでの軸からの横方向のずれの二乗平均平方根（nm）である。

| リボン (nm) | 先端半径 (nm) | 既定の線 | 1/4 高さの中点 | 重心 | 頂上 |
|---|---|---|---|---|---|
| 16<!--n:value tried-->×3<!--n:value tried--> | 0<!--n:value tried--> | 1.48<!--m:ribbon_tip_swing.16x3.R0.half_max_025w.rms_nm--> | 0.69<!--m:ribbon_tip_swing.16x3.R0.quarter_max.rms_nm--> | 1.11<!--m:ribbon_tip_swing.16x3.R0.centroid.rms_nm--> | 2.99<!--m:ribbon_tip_swing.16x3.R0.crest.rms_nm--> |
| 16<!--n:value tried-->×3<!--n:value tried--> | 10<!--n:value tried--> | 3.41<!--m:ribbon_tip_swing.16x3.R10.half_max_025w.rms_nm--> | 2.37<!--m:ribbon_tip_swing.16x3.R10.quarter_max.rms_nm--> | 2.89<!--m:ribbon_tip_swing.16x3.R10.centroid.rms_nm--> | 4.48<!--m:ribbon_tip_swing.16x3.R10.crest.rms_nm--> |
| 16<!--n:value tried-->×3<!--n:value tried--> | 40<!--n:value tried--> | 3.31<!--m:ribbon_tip_swing.16x3.R40.half_max_025w.rms_nm--> | 3.24<!--m:ribbon_tip_swing.16x3.R40.quarter_max.rms_nm--> | 3.23<!--m:ribbon_tip_swing.16x3.R40.centroid.rms_nm--> | 3.24<!--m:ribbon_tip_swing.16x3.R40.crest.rms_nm--> |
| 10<!--n:value tried-->×3<!--n:value tried--> | 0<!--n:value tried--> | 0.74<!--m:ribbon_tip_swing.10x3.R0.half_max_025w.rms_nm--> | 0.45<!--m:ribbon_tip_swing.10x3.R0.quarter_max.rms_nm--> | 0.66<!--m:ribbon_tip_swing.10x3.R0.centroid.rms_nm--> | 1.82<!--m:ribbon_tip_swing.10x3.R0.crest.rms_nm--> |
| 10<!--n:value tried-->×3<!--n:value tried--> | 10<!--n:value tried--> | 1.97<!--m:ribbon_tip_swing.10x3.R10.half_max_025w.rms_nm--> | 1.54<!--m:ribbon_tip_swing.10x3.R10.quarter_max.rms_nm--> | 1.75<!--m:ribbon_tip_swing.10x3.R10.centroid.rms_nm--> | 2.68<!--m:ribbon_tip_swing.10x3.R10.crest.rms_nm--> |
| 10<!--n:value tried-->×3<!--n:value tried--> | 40<!--n:value tried--> | 2.05<!--m:ribbon_tip_swing.10x3.R40.half_max_025w.rms_nm--> | 1.96<!--m:ribbon_tip_swing.10x3.R40.quarter_max.rms_nm--> | 1.99<!--m:ribbon_tip_swing.10x3.R40.centroid.rms_nm--> | 2.08<!--m:ribbon_tip_swing.10x3.R40.crest.rms_nm--> |
| 6<!--n:value tried-->×2<!--n:value tried--> | 0<!--n:value tried--> | 0.48<!--m:ribbon_tip_swing.6x2.R0.half_max_025w.rms_nm--> | 0.37<!--m:ribbon_tip_swing.6x2.R0.quarter_max.rms_nm--> | 0.43<!--m:ribbon_tip_swing.6x2.R0.centroid.rms_nm--> | 0.83<!--m:ribbon_tip_swing.6x2.R0.crest.rms_nm--> |
| 6<!--n:value tried-->×2<!--n:value tried--> | 10<!--n:value tried--> | 1.25<!--m:ribbon_tip_swing.6x2.R10.half_max_025w.rms_nm--> | 1.06<!--m:ribbon_tip_swing.6x2.R10.quarter_max.rms_nm--> | 1.16<!--m:ribbon_tip_swing.6x2.R10.centroid.rms_nm--> | 1.64<!--m:ribbon_tip_swing.6x2.R10.crest.rms_nm--> |
| 6<!--n:value tried-->×2<!--n:value tried--> | 40<!--n:value tried--> | 1.32<!--m:ribbon_tip_swing.6x2.R40.half_max_025w.rms_nm--> | 1.27<!--m:ribbon_tip_swing.6x2.R40.quarter_max.rms_nm--> | 1.29<!--m:ribbon_tip_swing.6x2.R40.centroid.rms_nm--> | 1.37<!--m:ribbon_tip_swing.6x2.R40.crest.rms_nm--> |

頂上に比べると、既定の線のずれは、膨張なしで 0.41<!--m:ribbon_tip_swing.R0.default_over_crest_range[0]-->〜0.58<!--m:ribbon_tip_swing.R0.default_over_crest_range[1]--> 倍、先端半径 10<!--n:value tried--> nm で
0.74<!--m:ribbon_tip_swing.R10.default_over_crest_range[0]-->〜0.76<!--m:ribbon_tip_swing.R10.default_over_crest_range[1]--> 倍、40<!--n:value tried--> nm で 0.97<!--m:ribbon_tip_swing.R40.default_over_crest_range[0]-->〜1.02<!--m:ribbon_tip_swing.R40.default_over_crest_range[1]--> 倍であった。40<!--n:value tried--> nm では、既定の線、1/4 高さの
中点、重心のずれは、どれも頂上の 0.93<!--m:ribbon_tip_swing.R40.height_lines_over_crest_range[0]-->〜1.02<!--m:ribbon_tip_swing.R40.height_lines_over_crest_range[1]--> 倍になった。試したこの 3<!--n:count--> 本のリボンと 3<!--n:count--> つの先端半径では、探針の先端が
太いほど、この 3<!--n:count--> つの線の揺れは頂上の揺れに近づいた。

**なぜ 1/4 幅か。** 平滑化の幅は、2<!--n:count--> つの特徴がどこまで近づくと中心線がそれらを
1<!--n:count--> つに均してしまうかを決める。合成データ一式の同じ向きのコーナー対で調べた。
8<!--m:synthetic_centerline.pairs--> 枚の走査のそれぞれに、1〜3<!--n:value tried--> $W$ 離れた 60<!--n:value tried--> 度のコーナーが 2<!--n:count--> つある。

| 枠とオフセットの平滑化 | 1<!--n:count--> つの折れと判定された組 | コーナー頂点から中心線までの距離（中央値。間隔ごとの範囲） | 真の中心線までの距離（中央値） |
|---|---|---|---|
| $W/2$ | 8<!--m:synthetic_centerline.pairs--> 組中 2<!--m:synthetic_centerline.pairs_w2.merged_pairs--> 組 | 0.94<!--m:synthetic_centerline.pairs_w2.vertex_median_px_range[0]-->〜1.13<!--m:synthetic_centerline.pairs_w2.vertex_median_px_range[1]--> px | 0.11<!--m:synthetic_centerline.pairs_w2.centerline_median_px--> px |
| $W/4$（既定） | 8<!--m:synthetic_centerline.pairs--> 組中 1<!--m:synthetic_centerline.pairs_w4.merged_pairs--> 組 | 0.59<!--m:synthetic_centerline.pairs_w4.vertex_median_px_range[0]-->〜0.89<!--m:synthetic_centerline.pairs_w4.vertex_median_px_range[1]--> px | 0.11<!--m:synthetic_centerline.pairs_w4.centerline_median_px--> px |

**既知の中心線に対する精度。** 合成データ一式の A〜F 群の走査 60<!--m:synthetic_centerline.scans_af--> 枚（球状の探針で
描画。コーナー、ジグザグ、コーナー対、端に近いコーナー、直線、円弧、蛇行、交差、
分岐）で比べた結果は次のとおりである。

| | 真の中心線までの距離（中央値） | 同 95<!--n:definition--> パーセンタイル | 輪郭長の誤差（スキャン群ごとの範囲） |
|---|---|---|---|
| 半値中点の中心線 | 0.11<!--m:synthetic_centerline.half_max_025w.median_px--> px | 0.37<!--m:synthetic_centerline.half_max_025w.p95_px--> px | −0.5<!--m:synthetic_centerline.half_max_025w.length_error_percent_range[0]-->〜+2.3<!--m:synthetic_centerline.half_max_025w.length_error_percent_range[1]--> % |
| スケルトントラック（補正済みチェーンコード長） | 0.29<!--m:synthetic_centerline.skeleton_track.median_px--> px | 0.90<!--m:synthetic_centerline.skeleton_track.p95_px--> px | −0.5<!--m:synthetic_centerline.skeleton_track.length_error_percent_range[0]-->〜+3.8<!--m:synthetic_centerline.skeleton_track.length_error_percent_range[1]--> % |

輪郭長の誤差は、計測した中心線の両端に最も近い真の中心線上の点どうしの間で測って
いるので、端で増えたり減ったりする長さを含まない。それは §4.14 で測った。

これらは中心線とキンク規則を選んだときの場面である（`scripts/synthetic_suite.py`）。
したがって §4.4 の目視基準と同じく、独立した検証ではなく開発用のデータである。

### 4.3 選べる中心線の比較

表を読むときは 2<!--n:count--> 点に注意してほしい。

- **距離の中央値**は、合成データ一式の A〜F 群の群ごとに求めた、真の中心線まで
  の距離の中央値（nm）であり、欄には群全体での範囲を示す（実験
  synthetic_centerline）。
- **実スキャン**は、目視基準に対し超過回転規則で採点した結果で、「検出 /
  見落とし / どの印とも一致しない折れ」の件数である。印から 1〜2<!--n:definition--> 幅ずれた検出
  （§4.4 の表の「印から 1〜2<!--n:definition--> 幅ずれて検出」）と、1<!--n:count--> つの検出が 2<!--n:count--> つの印に
  またがった「統合」はこの表に含めていないので、検出と見落としの和は 53<!--m:kink_reference.clear_marks--> に
  なるとは限らない。採点したのは 3<!--n:count--> 種類だけである。

| `centerline_method` | 距離の中央値（nm） | 実スキャン | 備考 |
|---|---|---|---|
| `"half_max_025w"`（既定） | 0.22<!--m:synthetic_centerline.half_max_025w.group_median_nm_range[0]-->〜0.24<!--m:synthetic_centerline.half_max_025w.group_median_nm_range[1]--> | 49<!--m:kink_reference.default.found--> / 3<!--m:kink_reference.default.missed--> / 63<!--m:kink_reference.default.false--> | |
| `"half_max_05w"` | 0.19<!--m:synthetic_centerline.half_max_05w.group_median_nm_range[0]-->〜0.26<!--m:synthetic_centerline.half_max_05w.group_median_nm_range[1]--> | 48<!--m:kink_reference.hm05.found--> / 4<!--m:kink_reference.hm05.missed--> / 45<!--m:kink_reference.hm05.false--> | 採点した 3<!--n:count--> 種類の中で一致しない折れが最も少ない。ただし合成の同じ向きのコーナー対 8<!--m:synthetic_centerline.pairs--> 組中 2<!--m:synthetic_centerline.pairs_w2.merged_pairs--> 組で 2<!--n:count--> つのコーナーを 1<!--n:count--> つにまとめ（既定は 1<!--m:synthetic_centerline.pairs_w4.merged_pairs--> 組）、平滑化をわずかに強めると見落としが 10〜12<!--m:kink_reference.hm05_stronger.missed_range--> 件に増えた。 |
| `"skeleton_pixels"` | 0.54<!--m:synthetic_centerline.skeleton_pixels.group_median_nm_range[0]-->〜0.64<!--m:synthetic_centerline.skeleton_pixels.group_median_nm_range[1]--> | 51<!--m:kink_reference.skeleton_pixels.found--> / 1<!--m:kink_reference.skeleton_pixels.missed--> / 133<!--m:kink_reference.skeleton_pixels.false--> | 階段状のギザつきと分岐部での振れを折れとして読んでしまう。 |
| `"smoothed_skeleton_05w"`、`"smoothed_skeleton_1w"` | 0.37<!--m:synthetic_centerline.smoothed_skeleton_05w.group_median_nm_range[0]-->〜0.51<!--m:synthetic_centerline.smoothed_skeleton_05w.group_median_nm_range[1]--> / 0.44<!--m:synthetic_centerline.smoothed_skeleton_1w.group_median_nm_range[0]-->〜0.95<!--m:synthetic_centerline.smoothed_skeleton_1w.group_median_nm_range[1]--> | 採点なし | |
| `"quarter_max"` | 0.20<!--m:synthetic_centerline.quarter_max.group_median_nm_range[0]-->〜0.25<!--m:synthetic_centerline.quarter_max.group_median_nm_range[1]--> | 採点なし | ねじれリボン 5<!--m:synthetic_centerline.ribbons.anisotropic_count--> 本中 4<!--m:synthetic_centerline.ribbons.quarter_closer_than_default--> 本で既定より軸に近いが、細い円形の対照繊維では背景の凹凸に最大 3.6<!--m:synthetic_centerline.G_circle_d3.max_nm.quarter_max--> nm 引き寄せられた。 |
| `"centroid"` | 0.31<!--m:synthetic_centerline.centroid.group_median_nm_range[0]-->〜0.39<!--m:synthetic_centerline.centroid.group_median_nm_range[1]--> | 採点なし | |
| `"crest"` | 0.43<!--m:synthetic_centerline.crest.group_median_nm_range[0]-->〜0.48<!--m:synthetic_centerline.crest.group_median_nm_range[1]--> | 採点なし | ねじれリボン 5<!--m:synthetic_centerline.ribbons.anisotropic_count--> 本中 4<!--m:synthetic_centerline.ribbons.crest_farthest_of_three--> 本で軸から最も離れた（既定の 0.99<!--m:synthetic_centerline.ribbons.crest_over_default_range[0]-->〜1.48<!--m:synthetic_centerline.ribbons.crest_over_default_range[1]--> 倍）。 |

### 4.4 目視基準との比較

「一致なし」は、どの印とも一致しない報告された折れの件数で、以下で誤検出と
呼ぶのはこれである。

| 規則 | 検出 | 印から 1〜2<!--n:definition--> 幅ずれて検出 | 見落とし | 一致なし |
|---|---|---|---|---|
| 超過回転規則（中心線上） | 49<!--m:kink_reference.default.found--> | 1<!--m:kink_reference.default.displaced--> | 3<!--m:kink_reference.default.missed--> | 63<!--m:kink_reference.default.false--> |
| 以前の折れ線規則（スケルトントラック上） | 42<!--m:kink_reference.old_rule.found--> | 3<!--m:kink_reference.old_rule.displaced--> | 8<!--m:kink_reference.old_rule.missed--> | 76<!--m:kink_reference.old_rule.false--> |

以前の規則の行は、同じ画像の追跡済みスケルトントラックに、形式 1.0<!--n:bundle format version--> の
バンドルのために残してある `KinkDetector.kinks_and_decomposed_from_track`
（`kink_decompose_px` = 3<!--c:afm_nanofiber_analyzer/pipeline.py::ProcParams.kink_decompose_px--> px、`kinkangle_deg` = 150<!--c:afm_nanofiber_analyzer/pipeline.py::ProcParams.kinkangle_deg--> 度）を適用して採点した。

基準が曖昧な折れまたは合流点とした印から $W$ 以内の報告された折れは、検出にも
一致なしにも数えない。超過回転規則が報告した 139<!--m:kink_reference.default.detections--> 件の折れのうち、26<!--m:kink_reference.default.exempt--> 件がこれにあたる。
規則の行を走査ごとに分けると次のとおりである。

| 走査 | 印を付けた明瞭なキンク | 報告された折れ | 検出 | 見落とし | 一致なし | 曖昧・合流の印のそば |
|---|---|---|---|---|---|---|
| 高等植物 TOC | 3<!--m:kink_reference.default.hplantTOC.ref--> | 7<!--m:kink_reference.default.hplantTOC.detections--> | 3<!--m:kink_reference.default.hplantTOC.found--> | 0<!--m:kink_reference.default.hplantTOC.missed--> | 3<!--m:kink_reference.default.hplantTOC.false--> | 1<!--m:kink_reference.default.hplantTOC.exempt--> |
| ホヤ CNF | 44<!--m:kink_reference.default.tunicate.ref--> | 69<!--m:kink_reference.default.tunicate.detections--> | 42<!--m:kink_reference.default.tunicate.found--> | 2<!--m:kink_reference.default.tunicate.missed--> | 15<!--m:kink_reference.default.tunicate.false--> | 12<!--m:kink_reference.default.tunicate.exempt--> |
| Bruker NDTOC | 6<!--m:kink_reference.default.NDTOC.ref--> | 63<!--m:kink_reference.default.NDTOC.detections--> | 4<!--m:kink_reference.default.NDTOC.found--> | 1<!--m:kink_reference.default.NDTOC.missed--> | 45<!--m:kink_reference.default.NDTOC.false--> | 13<!--m:kink_reference.default.NDTOC.exempt--> |

高等植物 TOC と Bruker NDTOC の走査は同じ分散液を撮ったものである。基準が明瞭な
キンクを 3<!--m:kink_reference.default.hplantTOC.ref--> 件と 6<!--m:kink_reference.default.NDTOC.ref--> 件印したのに対し、規則はそれぞれ 7<!--m:kink_reference.default.hplantTOC.detections--> 件と 63<!--m:kink_reference.default.NDTOC.detections--> 件の折れを報告した。

規則の長さは、$W$ が画像の分解能であることから決めた $W$ の倍数であり、この基準に
対して最適化はしていない。ただし規則と中心線は、候補の中からこの基準での成績によって
選んだ。したがってこの基準は独立した検証ではなく開発用のデータであり、評価用に
取り分けたスキャンでの採点は行っていない。2<!--n:count--> 人が付けた印（§4.19）に対しては、以前の
折れ線規則が見つけた明瞭なキンクは超過回転規則より少なくない。またサンプリング間隔（nm/px）が違うと、
折れ線規則は `kink_decompose_px` が固定であるため、キンクを落とすか一致しない折れを増やす（§4.21）。どれか 1<!--n:count--> つを隣の値に変えると、検出
できた明瞭なキンクは 48〜51<!--m:kink_reference.sens_all.found_range--> 件、一致なしは 46〜82<!--m:kink_reference.sens_all.false_range--> 件の範囲で動いた（既定は
それぞれ 49<!--m:kink_reference.default.found--> 件と 63<!--m:kink_reference.default.false--> 件）。明瞭なキンクの検出が減ったのは向きの平滑化を
強めたときだけで、0.35<!--n:value tried--> W で 48<!--m:kink_reference.sens_heading_0.35.found--> 件であった。

| 長さ | 既定値 | 試した隣の値 |
|---|---|---|
| 中心線の平滑化 | W/4 | ×0.6<!--n:value tried-->、×1.4<!--n:value tried--> |
| 折れの区間の半長 $c$ | 0.75<!--c:afm_nanofiber_analyzer/kink_detector.py::_CORE_WIDTHS--> W | 0.6<!--n:value tried--> W、0.9<!--n:value tried--> W |
| 前後の区間の長さ $f$ | 1.0<!--c:afm_nanofiber_analyzer/kink_detector.py::_FLANK_WIDTHS--> W | 0.75<!--n:value tried--> W、1.5<!--n:value tried--> W |
| 向きの平滑化 $\sigma$ | 0.25<!--c:afm_nanofiber_analyzer/kink_detector.py::_HEADING_SIGMA_WIDTHS--> W | 0.15<!--n:value tried--> W、0.35<!--n:value tried--> W |
| 端の範囲 | 1.5<!--c:afm_nanofiber_analyzer/kink_detector.py::END_MARGIN_WIDTHS--> W | 1.0<!--n:value tried--> W、2.0<!--n:value tried--> W |
| 抑制半径 | 0.75<!--c:afm_nanofiber_analyzer/kink_detector.py::_SUPPRESS_WIDTHS--> W | 0.5<!--n:value tried--> W、1.0<!--n:value tried--> W |

折れの区間での回転そのものの極大から取る候補を除くと、明瞭な基準キンクの検出は
49<!--m:turn_maxima.with.found--> 件から 47<!--m:turn_maxima.without.found--> 件に減り、一致しない折れは 63<!--m:turn_maxima.with.false--> 件から 49<!--m:turn_maxima.without.false--> 件に減った（実験
turn_maxima）。

同じ規則を 2<!--n:count--> 人が付けたキンクの印に対して採点した結果は §4.19 にある。

### 4.5 キンクとして保存する角度

鋭い合成コーナーでは、探針と中心線が頂点を丸めるため、超過回転は実際より
小さく読まれた。

| コーナーの回転角 | 読まれた超過回転 |
|---|---|
| 40<!--n:value tried--> 度 | 38〜39<!--m:synthetic_kinks.corner40.excess_read_range_deg--> 度 |
| 60<!--n:value tried--> 度 | 56〜59<!--m:synthetic_kinks.corner60.excess_read_range_deg--> 度 |
| 90<!--n:value tried--> 度 | 85〜87<!--m:synthetic_kinks.corner90.excess_read_range_deg--> 度 |
| 120<!--n:value tried--> 度 | 100〜102<!--m:synthetic_kinks.corner120.excess_read_range_deg--> 度 |

このため、しきい値をわずかに上回る折れが下回って読まれることがある。テスト
スイートで 33.5<!--m:test_suite_bend.drawn_turn_deg--> 度に描いた折れは 27.3<!--m:test_suite_bend.read_excess_deg--> 度と読まれる（実験 test_suite_bend）。
キンクとして保存する角度を、180<!--n:definition--> 度から超過回転を引いた値ではなく腕から読むのは
このためである。10<!--c:scripts/kink_rule_sweep.py::TIP_RADIUS_NM--> nm の探針で描画した内角 120<!--n:example-->・140<!--n:example-->・145<!--n:example--> 度の合成
コーナーでは、見つかったコーナーについて、3<!--c:scripts/kink_rule_sweep.py::len(NOISES_NM)--> つのノイズ水準をまとめた角度の
誤差の中央値は次のとおりであった。

| 見かけ幅 | 腕のなす角 | 180<!--n:definition--> 度 − 超過回転 |
|---|---|---|
| 3.5<!--m:kink_rule_sweep.W5.measured_width_px--> px | 0.7<!--m:kink_rule_sweep.W5.arm_error_deg--> 度 | 1.6<!--m:kink_rule_sweep.W5.excess_error_deg--> 度 |
| 5.75<!--m:kink_rule_sweep.W8.measured_width_px--> px | 1.9<!--m:kink_rule_sweep.W8.arm_error_deg--> 度 | 2.4<!--m:kink_rule_sweep.W8.excess_error_deg--> 度 |
| 11.5<!--m:kink_rule_sweep.W16.measured_width_px--> px | 2.65<!--m:kink_rule_sweep.W16.arm_error_deg--> 度 | 4.5<!--m:kink_rule_sweep.W16.excess_error_deg--> 度 |

どの幅でも、腕の角度のほうが誤差が小さかった。

腕は、両腕の中心の間での繊維自体の回転も含む。腕が打ち切られなければ両腕の中心は
$2\,W$ 離れており、この回転は差し引かれない。回転 40<!--n:value tried-->°・60<!--n:value tried-->°・90<!--n:value tried-->° の角を、両側で半径 $R$ で
曲がる繊維（角の両側にそれぞれ 60<!--c:scripts/measure_docs.py::ARC_KINK_ARC_TURN_DEG-->° の円弧、その先は直線）の上に、角と同じ向きに曲がる
場合と逆向きに曲がる場合について置き、まっすぐな繊維の上にも置いた。繊維と背景は
上のスイープと同じで、設計上の幅は 8<!--n:value tried--> px（測定した $W$ = 5.75<!--m:kink_angle_on_arcs.measured_width_px--> px）、種は各 4<!--c:scripts/measure_docs.py::len(ARC_KINK_SEEDS)--> 個である
（実験 kink_angle_on_arcs）。保存された角から角の頂点での接線のなす内角を引いた値の
中央値と、置いた角のうち見つかった数を示す。

| $R$ (px) | $2W/R$ | 角と同じ向きに曲がる繊維 | 角と逆向きに曲がる繊維 |
|---|---|---|---|
| — | — | +1.2<!--m:kink_angle_on_arcs.straight.median_error_deg--> 度 (12<!--m:kink_angle_on_arcs.straight.found-->/12<!--m:kink_angle_on_arcs.straight.cases-->) | — |
| 80<!--x:10 * 8--> | 8.2<!--m:kink_angle_on_arcs.r10.predicted_deg--> 度 | −8.1<!--m:kink_angle_on_arcs.r10.same.median_error_deg--> 度 (8<!--m:kink_angle_on_arcs.r10.same.found-->/12<!--m:kink_angle_on_arcs.r10.same.cases-->) | +9.1<!--m:kink_angle_on_arcs.r10.opposite.median_error_deg--> 度 (12<!--m:kink_angle_on_arcs.r10.opposite.found-->/12<!--m:kink_angle_on_arcs.r10.opposite.cases-->) |
| 40<!--x:5 * 8--> | 16.5<!--m:kink_angle_on_arcs.r5.predicted_deg--> 度 | −16.7<!--m:kink_angle_on_arcs.r5.same.median_error_deg--> 度 (12<!--m:kink_angle_on_arcs.r5.same.found-->/12<!--m:kink_angle_on_arcs.r5.same.cases-->) | +19.0<!--m:kink_angle_on_arcs.r5.opposite.median_error_deg--> 度 (8<!--m:kink_angle_on_arcs.r5.opposite.found-->/12<!--m:kink_angle_on_arcs.r5.opposite.cases-->) |
| 24<!--x:3 * 8--> | 27.5<!--m:kink_angle_on_arcs.r3.predicted_deg--> 度 | −27.5<!--m:kink_angle_on_arcs.r3.same.median_error_deg--> 度 (12<!--m:kink_angle_on_arcs.r3.same.found-->/12<!--m:kink_angle_on_arcs.r3.same.cases-->) | +30.4<!--m:kink_angle_on_arcs.r3.opposite.median_error_deg--> 度 (8<!--m:kink_angle_on_arcs.r3.opposite.found-->/12<!--m:kink_angle_on_arcs.r3.opposite.cases-->) |

角と同じ向きに曲がる繊維では保存角が鋭く、逆向きに曲がる繊維では鈍くなり、その差は
おおよそ $2W/R$ であった。

同梱の 3<!--n:count--> スキャンでは、各キンクについてこの回転を、キンクの規則が読む前後の区間で読み、
前後の区間が同じ向きに曲がるときに数えた。139<!--m:kink_angle_on_arcs.bundled.kinks--> 個のキンクで中央値は 0<!--m:kink_angle_on_arcs.bundled.median_abs_deg--> 度、10<!--n:value tried--> 度を超えたのは
22<!--m:kink_angle_on_arcs.bundled.over_10_deg--> 個、最大は 85<!--m:kink_angle_on_arcs.bundled.max_abs_deg--> 度であった。補正後の高さ画像に重ねて描くと、この回転が最も大きい
12<!--n:number rendered--> 個のキンクに、なめらかに曲がる繊維の上の角は 1<!--n:count--> つもなかった。それらは交差や分岐、
かすかな繊維や絡まり、繊維が背景の凹凸に入るところ、粒子の横、明るい繊維に低い筋が
横から合わさるところ、交差の横の段のある細い繊維の上、ヘアピン状に折り返す繊維の先端にあった。

### 4.6 合成形状での結果

- 合成ジグザグでは、1.5〜3<!--n:value tried--> $W$ 離れたコーナーはすべて見つかった
  （30<!--m:synthetic_kinks.zigzag_1.5W_up.clear--> 件中 30<!--m:synthetic_kinks.zigzag_1.5W_up.found--> 件）が、1<!--n:value tried--> $W$ 離れたコーナーは 10<!--m:synthetic_kinks.zigzag1W.clear--> 件中 4<!--m:synthetic_kinks.zigzag1W.found--> 件に
  とどまった。
- 直線の繊維（2<!--m:synthetic_kinks.straight.scans--> 枚で 0<!--m:synthetic_kinks.straight.reported--> 件）、半径 3〜10<!--n:value tried--> $W$ の円弧（6<!--m:synthetic_kinks.arcs.scans--> 枚で 0<!--m:synthetic_kinks.arcs.reported--> 件）、
  交差と分岐（10<!--m:synthetic_kinks.crossings_branches.scans--> 枚で 0<!--m:synthetic_kinks.crossings_branches.reported--> 件）、ねじれリボン（6<!--m:synthetic_centerline.ribbons.count--> 枚で 0<!--m:synthetic_centerline.ribbons.kinks_reported--> 件）では、折れを
  報告しなかった。
- 40<!--n:value tried--> 度以上の孤立したコーナーはすべて見つけた（8<!--m:synthetic_kinks.corners_40_up.clear--> 件中 8<!--m:synthetic_kinks.corners_40_up.found--> 件）。
- 最小曲率半径が 1.6〜1.8<!--m:synthetic_kinks.sines.tightest_radius_w_range--> $W$ の正弦波状の蛇行 4<!--m:synthetic_kinks.sines.scans--> 枚では、11<!--m:synthetic_kinks.sines.reported--> 件の折れを
  報告した。半径が約 $2.9\,W$ を下回ると折れの区間だけで 30<!--c:afm_nanofiber_analyzer/pipeline.py::ProcParams.kinkangle_deg|180 - v--> 度を超えて回り、
  曲率が急に変わる場所では前後の区間の回転でそれを打ち消しきれないためである。
- 以前の折れ線規則は、同じ円弧と蛇行で 31<!--m:synthetic_kinks.old_rule.arcs_sines_reported--> 件を報告した（実験 synthetic_kinks）。

### 4.7 中心線ごとのノイズ床

ノイズ床を既定で無効にしているのは、誤検出と本物のキンクを分けられなかった
ためである。目視基準で採点した結果（`scripts/kink_reference_score.py`）は次の
とおりである。

| ノイズ床の倍数 | 失った明瞭なキンク | 減った誤検出 |
|---|---|---|
| 3<!--n:value tried--> | 3<!--m:kink_reference.noise3.lost--> | 8<!--m:kink_reference.noise3.fewer_false--> |
| 4<!--n:value tried--> | 5<!--m:kink_reference.noise4.lost--> | 10<!--m:kink_reference.noise4.fewer_false--> |

これらのスキャンの誤検出は、丸みのある曲がり、絡まり、交差の近くの折れ、淡い筋の
上の折れ、それに超過回転がしきい値を
わずかに上回るだけの浅い折れであって、ノイズではない。63<!--m:kink_reference.default.false--> 件のうち 23<!--m:kink_reference.default.false_excess_30_40--> 件は超過回転が 30<!--c:afm_nanofiber_analyzer/pipeline.py::ProcParams.kinkangle_deg|180 - v-->〜40<!--c:afm_nanofiber_analyzer/pipeline.py::ProcParams.kinkangle_deg|190 - v--> 度である。そのうち
13<!--m:kink_reference.default.false_arm_turn_below_threshold--> 件は、腕から読んだ回転（180<!--n:definition--> 度 − `ka`）が 30<!--c:afm_nanofiber_analyzer/pipeline.py::ProcParams.kinkangle_deg|180 - v--> 度を下回る。腕の角度は
判定に使う超過回転とは別に測るためである。また強く折れ曲がった繊維では、その
繊維自身のキンクがノイズ床を押し上げる。失われた明瞭なキンクはそうした繊維に
あった。合成データの掃引では、ノイズ床が直線・円弧・正弦波の繊維の偽の折れを変えたのは、
最も小さいサンプリング間隔（nm/px）と最も強いノイズの条件（幅 11.5<!--m:kink_rule_sweep.W16.measured_width_px--> px、画素ノイズ 0.30<!--n:value tried--> nm）だけで、
1<!--n:definition--> µm あたり 5.4<!--m:kink_rule_sweep.W16.n0.30.base.fp_per_um--> から 4.1<!--m:kink_rule_sweep.W16.n0.30.k3.fp_per_um--> に減らした。その条件で、報告してはならない 165<!--n:example--> 度の
曲がりに報告した折れは、ノイズ床なしの 6<!--m:kink_rule_sweep.W16.n0.30.base.kink165_reported--> 件からありの 3<!--m:kink_rule_sweep.W16.n0.30.k3.kink165_reported--> 件になった。見つかる
コーナーはどの条件でも変えなかった。たとえば最も大きいサンプリング間隔（nm/px）と最も強いノイズの条件
では、ノイズ床なしで 4<!--m:kink_rule_sweep.W3.n0.30.base.kinked_found-->、ありで 4<!--m:kink_rule_sweep.W3.n0.30.k3.kinked_found--> つ見つかった（§4.8）。

### 4.8 掃引で規則が働いた範囲

ここでの見かけ幅は、合成画像の設計値ではなく、各設定の直線の繊維でパイプラインが
実際に測った $W$ である。各コーナーは 3<!--c:scripts/kink_rule_sweep.py::len(NOISES_NM)--> つのノイズ水準と 2<!--c:scripts/kink_rule_sweep.py::len(SEEDS)--> つのシードで
描き、角度と幅ごとに 6<!--m:kink_rule_sweep.W5.kink120.cases--> 枚である。

- 3.5<!--m:kink_rule_sweep.W5.measured_width_px--> px では、すべてのコーナーが見つかった（6<!--m:kink_rule_sweep.W5.kink145.cases--> 枚中 6<!--m:kink_rule_sweep.W5.kink120.found-->・6<!--m:kink_rule_sweep.W5.kink140.found-->・6<!--m:kink_rule_sweep.W5.kink145.found--> 枚）。
- 5.75<!--m:kink_rule_sweep.W8.measured_width_px--> px では、すべてのコーナーが見つかった（6<!--m:kink_rule_sweep.W8.kink140.cases--> 枚中 6<!--m:kink_rule_sweep.W8.kink120.found-->・6<!--m:kink_rule_sweep.W8.kink140.found-->・6<!--m:kink_rule_sweep.W8.kink145.found--> 枚）。
- 11.5<!--m:kink_rule_sweep.W16.measured_width_px--> px では、各角度とも 6<!--m:kink_rule_sweep.W16.kink140.cases--> 枚中 5<!--m:kink_rule_sweep.W16.kink120.found-->・5<!--m:kink_rule_sweep.W16.kink140.found-->・5<!--m:kink_rule_sweep.W16.kink145.found--> 枚であった。画素ノイズ 0.15<!--n:value tried--> nm
  まではすべて見つかり、0.30<!--n:value tried--> nm では 2<!--c:scripts/kink_rule_sweep.py::len(SEEDS)--> 枚中 1<!--m:kink_rule_sweep.W16.n0.30.kink120.found--> 枚であった。このノイズでは、描いて
  みると、生の走査では途切れていないほぼ水平な腕の高さの大部分を背景補正が取り除いた。
  そのうち 1<!--n:count--> 枚では、繊維マスクが腕の一部しか覆わず、マスクした画素を最寄りの
  マスク外の画素（腕そのものの上にある）で埋めたため、腕の高さのほぼすべてが背景に
  入った。腕が沿って走る走査線の方向の平滑化はそれを背景に残したが、走査を
  90<!--n:value tried--> 度回すと、同じ平滑化がその大部分を背景から取り除いた。この走査には
  `background_warnings` が警告を出していた（`flank_step_low` と `relief_absorbed`）。
  追跡はその腕を多数の断片に分け、偽の折れがその腕に集まった。同じ設定の直線・
  円弧・正弦波の繊維では、規則は 1<!--n:definition--> µm あたり 5.4<!--m:kink_rule_sweep.W16.n0.30.base.fp_per_um--> 件の偽の折れを報告した。
- 小さい方の 3<!--n:count--> つのサンプリング間隔（nm/px）では、画素ノイズ 0.15<!--n:value tried--> nm までの直線・円弧・蛇行に
  偽陽性は無く、165<!--n:example--> 度の曲がりにも無かった。
- 掃引で最も大きいサンプリング間隔（nm/px）である 5.2<!--c:scripts/kink_rule_sweep.py::APPARENT_WIDTH_NM|v / 3--> nm（繊維が占める画素は 3.5<!--m:kink_rule_sweep.W5.measured_width_px--> px の設定より
  少ない）では、幅は 2<!--c:afm_nanofiber_analyzer/centerline.py::_MIN_WIDTH_PX--> px 未満と測られて 2<!--m:kink_rule_sweep.W3.measured_width_px--> px に引き上げられた。120<!--n:example--> 度の
  コーナーは 6<!--m:kink_rule_sweep.W3.kink120.cases--> 枚中 6<!--m:kink_rule_sweep.W3.kink120.found--> 枚、145<!--n:example--> 度は 5<!--m:kink_rule_sweep.W3.kink145.found--> 枚、140<!--n:example--> 度は 5<!--m:kink_rule_sweep.W3.kink140.found--> 枚で見つかった。描いてみると、
  140<!--n:example--> 度の 6<!--n:count--> 枚はどれもコーナーを途切れずに追跡しており、そこで規則が報告した
  ほかの折れは斜めの腕の端にある。幅が 2<!--m:kink_rule_sweep.W3.measured_width_px--> px なので、判定しないのは
  トラック端から 3<!--x:1.5 * 2--> px 以内の折れだけである。直線・円弧・正弦波の繊維には、どのノイズの
  水準でも 1<!--n:definition--> µm あたり 0.3<!--m:kink_rule_sweep.W3.n0.15.base.fp_per_um-->〜1.0<!--m:kink_rule_sweep.W3.n0.05.base.fp_per_um--> 件の偽の折れを報告し、165<!--n:example--> 度の曲がりには
  0.30<!--n:value tried--> nm で 1<!--m:kink_rule_sweep.W3.n0.30.base.kink165_reported--> 件報告した。

### 4.9 端の範囲

実データの同梱スキャン 3<!--n:count--> 枚では、トラック端の 43<!--m:track_ends.hplantTOC.near_branch_percent-->〜64<!--m:track_ends.tunicate.near_branch_percent--> % が分岐点から
3<!--n:definition--> px 以内にある（実験 track_ends）。トラックの端の多くは繊維の本当の終端では
なく、交差での切断である。

端の範囲を $1.0\,W$ にすると、同梱スキャンの誤検出は 63<!--m:kink_reference.default.false--> 件から 81<!--m:kink_reference.sens_end_1.false--> 件に
増え、明瞭なキンクの検出は 1<!--n:count--> 件も増えなかった。$2.0\,W$ にすると誤検出は
46<!--m:kink_reference.sens_end_2.false--> 件に減り、明瞭なキンクの検出は同じ 49<!--m:kink_reference.sens_end_2.found--> 件であった。端から 1.5<!--n:value tried--> $W$ の
合成コーナーは、既定で 2<!--m:synthetic_kinks.end_cases_per_distance--> 件中 2<!--m:synthetic_kinks.margin_default.end1.5W.corners_judged--> 件、$2.0\,W$ で 0<!--m:synthetic_kinks.margin_2W.end1.5W.corners_judged--> 件を判定した。端から 2<!--n:value tried--> $W$ の
合成コーナーは、既定で 2<!--m:synthetic_kinks.end_cases_per_distance--> 件中 2<!--m:synthetic_kinks.margin_default.end2W.corners_judged--> 件、$2.0\,W$ で 1<!--m:synthetic_kinks.margin_2W.end2W.corners_judged--> 件を判定した。同梱スキャンで判定しな
かった 45<!--m:kink_reference.default.unjudged--> 件の折れには、明瞭な基準キンクに当たるものは無かった。

### 4.10 頂上の高さと中心線上の高さ

各テスト入力の、追跡できるスケルトンのつながった部分すべてについて、既定の中心線を
`KinkDetector` と同じやり方で置き（実験 crest_height）、信頼できる点で、頂上の高さと、
中心線の位置で読んだ補正後の高さとを比べた。

| 入力 | 差の中央値 (nm) | 差の 90<!--n:definition--> パーセンタイル (nm) | 中央値、頂上の高さに対する % | 90<!--n:definition--> パーセンタイル、頂上の高さに対する % |
|---|---|---|---|---|
| チュニケート CNF | 0.071<!--m:crest_height.tunicate.median_nm--> | 0.209<!--m:crest_height.tunicate.p90_nm--> | 0.942<!--m:crest_height.tunicate.median_percent--> | 2.600<!--m:crest_height.tunicate.p90_percent--> |
| 高等植物 TOC | 0.014<!--m:crest_height.hplantTOC.median_nm--> | 0.078<!--m:crest_height.hplantTOC.p90_nm--> | 0.809<!--m:crest_height.hplantTOC.median_percent--> | 4.478<!--m:crest_height.hplantTOC.p90_percent--> |
| Bruker NDTOC | 0.023<!--m:crest_height.NDTOC.median_nm--> | 0.125<!--m:crest_height.NDTOC.p90_nm--> | 1.190<!--m:crest_height.NDTOC.median_percent--> | 7.044<!--m:crest_height.NDTOC.p90_percent--> |
頂上の高さが中心線上の高さより低いことは、1<!--n:count--> 度も無かった。したがって、中心線の
位置で高さを読むと、繊維は低く出る。差は表のとおり小さいが、いつも低く出る向きで
ある。左右が非対称な断面では、半値の中点が頂上の横にずれるからである。

### 4.11 切り口の近くの高さ

各テスト入力の、長さ 5<!--n:definition--> W 以上のトラックについて、既定の中心線に沿って、端の近くの
頂上の高さをそのトラックの頂上の高さの中央値で割り、交差で切れた端（分岐点から 3<!--n:definition--> px
以内）と自由な端とに分けて中央値をとった（実験 cut_end_skirt）。

| 入力 | 切り口の数 | 切り口での比 | 1.05<!--n:definition--> 以下に戻るまでの距離 (W) | 自由な端での比 |
|---|---|---|---|---|
| チュニケート CNF | 45<!--m:cut_end_skirt.tunicate.cut_ends--> | 1.43<!--m:cut_end_skirt.tunicate.cut.ratio_at_end--> | 0.75<!--m:cut_end_skirt.tunicate.cut.back_within_widths--> | 1.03<!--m:cut_end_skirt.tunicate.free.ratio_at_end--> |
| 高等植物 TOC | 7<!--m:cut_end_skirt.hplantTOC.cut_ends--> | 1.26<!--m:cut_end_skirt.hplantTOC.cut.ratio_at_end--> | 1.00<!--m:cut_end_skirt.hplantTOC.cut.back_within_widths--> | 0.99<!--m:cut_end_skirt.hplantTOC.free.ratio_at_end--> |
| Bruker NDTOC | 83<!--m:cut_end_skirt.NDTOC.cut_ends--> | 1.27<!--m:cut_end_skirt.NDTOC.cut.ratio_at_end--> | 0.50<!--m:cut_end_skirt.NDTOC.cut.back_within_widths--> | 0.70<!--m:cut_end_skirt.NDTOC.free.ratio_at_end--> |

距離ごとの変化を描くと、切り口では高さが繊維自身の高さより持ち上がり、幅ひとつ分
ほどのうちに戻る。自由な端には、この持ち上がりが無い。交差での相手繊維の裾が、
分岐点で消した画素の先まで届いているからである。

### 4.12 断面の幅の上限

`centerline._refine` は、半値全幅が 1.5<!--c:afm_nanofiber_analyzer/centerline.py::_MAX_SECTION_WIDTHS--> W 以下の断面だけをこの繊維のものとみなす。
上限は断面の各半分には課さない。代わりに頂上から各半分を 0.75<!--c:afm_nanofiber_analyzer/centerline.py::_MAX_SECTION_WIDTHS|v / 2--> W 以内に制限すると
（実験 section_width_limit）、自身の断面で位置を決めた中心線の点の割合は、どの
テスト入力でも下がり、上がった入力は無かった。

| 入力 | 点 | 位置を決めた点、全幅 (%) | 位置を決めた点、各半分 (%) |
|---|---|---|---|
| チュニケート CNF | 7919<!--m:section_width_limit.tunicate.points--> | 88.1<!--m:section_width_limit.tunicate.reliable_full_percent--> | 83.9<!--m:section_width_limit.tunicate.reliable_half_percent--> |
| 高等植物 TOC | 1883<!--m:section_width_limit.hplantTOC.points--> | 92.5<!--m:section_width_limit.hplantTOC.reliable_full_percent--> | 88.2<!--m:section_width_limit.hplantTOC.reliable_half_percent--> |
| Bruker NDTOC | 8788<!--m:section_width_limit.NDTOC.points--> | 81.7<!--m:section_width_limit.NDTOC.reliable_full_percent--> | 75.8<!--m:section_width_limit.NDTOC.reliable_half_percent--> |

チュニケートのスキャンで最も多くの点を失う繊維（920<!--m:section_width_limit.tunicate.most_lost.points--> 点中 141<!--m:section_width_limit.tunicate.most_lost.lost--> 点）を、補正後の
高さ画像に断面とともに描いた。失う点の大半は、角から右端までの直線区間にある。この
区間は他の繊維に 1<!--n:count--> 回交差されるだけの 1<!--n:count--> 本の繊維で、断面は単峰だが頂上が中央から少し
ずれている。そのため全幅は 1.5<!--c:afm_nanofiber_analyzer/centerline.py::_MAX_SECTION_WIDTHS--> W 以内に収まるのに、片側の半分が 0.75<!--c:afm_nanofiber_analyzer/centerline.py::_MAX_SECTION_WIDTHS|v / 2--> W を超える。

### 4.13 まっすぐな繊維の曲率

`measure.fiber_mean_curvature` は符号なしの曲率を平均するので、まっすぐな繊維でも
0<!--n:comparison--> より大きい値になる。高さ 2<!--n:condition--> nm、半値全幅 20<!--n:condition--> nm のガウス断面で、長さ
1200<!--n:condition--> nm、行に対して 20<!--n:condition-->° 傾いたまっすぐな合成繊維を、3<!--n:count--> 通りのサンプリング間隔（nm/px）と
3<!--n:count--> 通りのガウス高さノイズで描き（ノイズは各 5<!--n:condition--> 回）、軸の画素トラックに置いた
既定の中心線で平均曲率を求めた（実験 curvature_noise_floor、rad/µm、5<!--n:condition--> 回の平均）。

| 画素 (nm) | ノイズ 0<!--n:condition--> nm | ノイズ 0.05<!--n:condition--> nm | ノイズ 0.15<!--n:condition--> nm |
|---|---|---|---|
| 2<!--n:condition--> | 0.02<!--m:curvature_noise_floor.px2.noise0.mean--> | 0.06<!--m:curvature_noise_floor.px2.noise0.05.mean--> | 0.15<!--m:curvature_noise_floor.px2.noise0.15.mean--> |
| 5<!--n:condition--> | 0.33<!--m:curvature_noise_floor.px5.noise0.mean--> | 0.29<!--m:curvature_noise_floor.px5.noise0.05.mean--> | 0.35<!--m:curvature_noise_floor.px5.noise0.15.mean--> |
| 10<!--n:condition--> | 0.36<!--m:curvature_noise_floor.px10.noise0.mean--> | 0.37<!--m:curvature_noise_floor.px10.noise0.05.mean--> | 0.57<!--m:curvature_noise_floor.px10.noise0.15.mean--> |

ノイズが無いときの値は画素の格子から来る。真の軸に対して描くと、画素 5<!--n:condition-->・10<!--n:condition--> nm
では中心線にスケルトントラックの階段の周期で揺れが残っており、繊維がまたぐ画素が
少ない 10<!--n:condition--> nm のほうが大きい。2<!--n:condition--> nm では横方向のずれはずっと小さい（W は画素
2<!--n:condition-->・5<!--n:condition-->・10<!--n:condition--> nm でそれぞれ 9.5<!--m:curvature_noise_floor.px2.width_px-->・3.75<!--m:curvature_noise_floor.px5.width_px-->・2.00<!--m:curvature_noise_floor.px10.width_px--> px）。0.15<!--n:condition--> nm のノイズはどのサンプリング間隔（nm/px）でも
平均を上げ、0.05<!--n:condition--> nm のノイズは画素 2<!--n:condition-->・10<!--n:condition--> nm では上げ、5<!--n:condition--> nm ではわずかに下げた。どちらもサンプリング間隔（nm/px）に依存するので、異なるサンプリング間隔（nm/px）で撮像した群の間の
曲率の差には、撮像条件の違いが含まれる。GUI03 は、曲率で比べるバンドルのサンプリング間隔（nm/px）が
違うときに警告する。

### 4.14 繊維の自由端での長さ

端が輪郭長に加えたり差し引いたりする長さを、走査の内側に収まった長さ
600<!--c:scripts/measure_docs.py::END_LOSS_LENGTH_NM--> nm の直線の繊維 1<!--n:count--> 本で測った。端は角ばったものと、20<!--n:value tried--> nm かけて直径の 0.3<!--n:value tried--> まで
細くなるものの 2<!--n:count--> 通りである（実験 end_loss。直径 3<!--n:value tried--> nm の円柱を先端半径 10<!--n:value tried--> nm の
探針で描き、背景はキンクの掃引と同じものに画素ノイズ 0.05<!--n:value tried--> nm を加え、設定ごとに
シード 3<!--c:scripts/measure_docs.py::len(END_LOSS_SEEDS)--> つ）。計測した中心線の各端を真の軸に投影した。不足量が正なら計測した
中心線が真の端の手前で止まり、負なら真の端を越えて伸びている。どの走査でも繊維は
1<!--n:count--> 本につながって追跡された（18<!--m:end_loss.runs--> 枚中 18<!--m:end_loss.single_fiber_runs--> 枚）。

| サンプリング間隔（nm/px） | 端 | 端 1<!--n:count--> つあたりの不足量 | 見かけ幅単位 | 輪郭長の誤差 |
|---|---|---|---|---|
| 1<!--n:value tried--> nm | 角ばった端 | −0.5<!--m:end_loss.px1.taper0.end_deficit_nm_range[0]-->〜+0.5<!--m:end_loss.px1.taper0.end_deficit_nm_range[1]--> nm | −0.04<!--m:end_loss.px1.taper0.end_deficit_w_range[0]-->〜+0.04<!--m:end_loss.px1.taper0.end_deficit_w_range[1]--> | +0.07<!--m:end_loss.px1.taper0.length_error_percent_range[0]-->〜+0.33<!--m:end_loss.px1.taper0.length_error_percent_range[1]--> % |
| 1<!--n:value tried--> nm | 細くなる端 | −5.4<!--m:end_loss.px1.taper20.end_deficit_nm_range[0]-->〜+0.9<!--m:end_loss.px1.taper20.end_deficit_nm_range[1]--> nm | −0.49<!--m:end_loss.px1.taper20.end_deficit_w_range[0]-->〜+0.08<!--m:end_loss.px1.taper20.end_deficit_w_range[1]--> | +0.03<!--m:end_loss.px1.taper20.length_error_percent_range[0]-->〜+1.62<!--m:end_loss.px1.taper20.length_error_percent_range[1]--> % |
| 2<!--n:value tried--> nm | 角ばった端 | −0.8<!--m:end_loss.px2.taper0.end_deficit_nm_range[0]-->〜+0.2<!--m:end_loss.px2.taper0.end_deficit_nm_range[1]--> nm | −0.07<!--m:end_loss.px2.taper0.end_deficit_w_range[0]-->〜+0.02<!--m:end_loss.px2.taper0.end_deficit_w_range[1]--> | +0.25<!--m:end_loss.px2.taper0.length_error_percent_range[0]-->〜+0.34<!--m:end_loss.px2.taper0.length_error_percent_range[1]--> % |
| 2<!--n:value tried--> nm | 細くなる端 | −2.6<!--m:end_loss.px2.taper20.end_deficit_nm_range[0]-->〜+1.3<!--m:end_loss.px2.taper20.end_deficit_nm_range[1]--> nm | −0.24<!--m:end_loss.px2.taper20.end_deficit_w_range[0]-->〜+0.12<!--m:end_loss.px2.taper20.end_deficit_w_range[1]--> | +0.03<!--m:end_loss.px2.taper20.length_error_percent_range[0]-->〜+0.74<!--m:end_loss.px2.taper20.length_error_percent_range[1]--> % |
| 4<!--n:value tried--> nm | 角ばった端 | −3.3<!--m:end_loss.px4.taper0.end_deficit_nm_range[0]-->〜+0.5<!--m:end_loss.px4.taper0.end_deficit_nm_range[1]--> nm | −0.30<!--m:end_loss.px4.taper0.end_deficit_w_range[0]-->〜+0.05<!--m:end_loss.px4.taper0.end_deficit_w_range[1]--> | +0.47<!--m:end_loss.px4.taper0.length_error_percent_range[0]-->〜+1.13<!--m:end_loss.px4.taper0.length_error_percent_range[1]--> % |
| 4<!--n:value tried--> nm | 細くなる端 | +1.0<!--m:end_loss.px4.taper20.end_deficit_nm_range[0]-->〜+9.3<!--m:end_loss.px4.taper20.end_deficit_nm_range[1]--> nm | +0.10<!--m:end_loss.px4.taper20.end_deficit_w_range[0]-->〜+0.85<!--m:end_loss.px4.taper20.end_deficit_w_range[1]--> | −1.67<!--m:end_loss.px4.taper20.length_error_percent_range[0]-->〜−0.91<!--m:end_loss.px4.taper20.length_error_percent_range[1]--> % |

描いてみると、画素 1<!--n:value tried--> nm では、細くなる端の計測した中心線は、繊維の端を越えて、
探針がその周りに広げた像の中まで伸び、ある走査ではそこで軸から曲がって離れている。
画素 4<!--n:value tried--> nm では、細くなる端は背景に溶け込み、計測した中心線はその手前で止まる。
角ばった端は、真の端から画素の幅以内で止まる。したがって端の誤差の向きは一定ではなく、
サンプリング間隔（nm/px）と繊維の終わり方によって決まり、実際の走査からは繊維がどう終わっているかは
分からない。これらは自由端の結果であり、交差で切れた端は §4.11 の場合である。

### 4.15 画素ノイズのもとでの頂上の高さ

半径 15<!--n:value tried--> nm の球状の先端で膨張させた直径 2<!--n:value tried--> nm の円柱から点標本化した繊維を、行に対して
20<!--n:value tried--> 度の直線と、半径 4<!--n:value tried--> $W$ の円弧として、下の各見かけ幅になるサンプリング間隔（nm/px）で描き、画素ノイズ
0<!--n:value tried-->、0.05<!--n:value tried-->、0.1<!--n:value tried-->、0.2<!--n:value tried--> nm、シード 3<!--n:count--> 通りを加えた（実験 crest_noise）。既定の中心線を真の軸の画素トラックの
上に置き、繊維の中央 60<!--n:definition--> % での頂上の高さの中央値を真の高さと比べた。直線の繊維での差（nm）は
次のとおり。

| 見かけの幅（画素） | ノイズ無し | 0.05<!--n:value tried--> nm | 0.1<!--n:value tried--> nm | 0.2<!--n:value tried--> nm |
|---|---|---|---|---|
| 3<!--n:value tried--> | −0.064<!--m:crest_noise.line.W3.n0_nm--> | −0.045<!--m:crest_noise.line.W3.n0.05_nm--> | −0.039<!--m:crest_noise.line.W3.n0.1_nm--> | −0.001<!--m:crest_noise.line.W3.n0.2_nm--> |
| 5<!--n:value tried--> | −0.021<!--m:crest_noise.line.W5.n0_nm--> | −0.011<!--m:crest_noise.line.W5.n0.05_nm--> | +0.007<!--m:crest_noise.line.W5.n0.1_nm--> | +0.052<!--m:crest_noise.line.W5.n0.2_nm--> |
| 8<!--n:value tried--> | −0.008<!--m:crest_noise.line.W8.n0_nm--> | +0.006<!--m:crest_noise.line.W8.n0.05_nm--> | +0.029<!--m:crest_noise.line.W8.n0.1_nm--> | +0.086<!--m:crest_noise.line.W8.n0.2_nm--> |
| 16<!--n:value tried--> | −0.002<!--m:crest_noise.line.W16.n0_nm--> | +0.017<!--m:crest_noise.line.W16.n0.05_nm--> | +0.042<!--m:crest_noise.line.W16.n0.1_nm--> | +0.095<!--m:crest_noise.line.W16.n0.2_nm--> |
| 24<!--n:value tried--> | −0.001<!--m:crest_noise.line.W24.n0_nm--> | +0.026<!--m:crest_noise.line.W24.n0.05_nm--> | +0.058<!--m:crest_noise.line.W24.n0.1_nm--> | +0.172<!--m:crest_noise.line.W24.n0.2_nm--> |

各断面の頂上は頂部付近の標本の最大値であり、ノイズがあると、それは標本がばらつく中心の
頂部より上にあり、頂部が平らなほど大きく上回る。そのため頂上の高さは、ノイズが大きく繊維が
太いほど高く出て、24<!--n:value tried--> 画素・0.2<!--n:value tried--> nm では直線の繊維で +0.172<!--m:crest_noise.line.W24.n0.2_nm--> nm、円弧で +0.176<!--m:crest_noise.arc.W24.n0.2_nm--> nm に
達した。高さの四十分の一にあたる 0.05<!--n:value tried--> nm のノイズでは、差が最も大きかったのは直線の繊維の
3<!--n:value tried--> 画素での −0.045<!--m:crest_noise.line.W3.n0.05_nm--> nm で、画素格子が高さを制限する場合である（§1.9）。

### 4.16 画素ノイズのもとでの見かけの幅

§4.15 の直線の繊維を、見かけの幅 8<!--n:value tried-->〜32<!--n:value tried--> 画素、画素ノイズ 0.05<!--n:value tried-->〜0.3<!--n:value tried--> nm で、シード
3<!--n:count--> 通りずつ描いた（実験 width_noise）。`place_centerline` が測った幅（画素）と、かっこ内に、
自身の断面の上に置けた中心線の点の割合を示す。

| 見かけの幅（画素） | 0.05<!--n:value tried--> nm | 0.1<!--n:value tried--> nm | 0.15<!--n:value tried--> nm | 0.2<!--n:value tried--> nm | 0.3<!--n:value tried--> nm |
|---|---|---|---|---|---|
| 8<!--n:value tried--> | 7.75<!--m:width_noise.W8.n0.05.width_px--> (100<!--m:width_noise.W8.n0.05.located_percent--> %) | 7.75<!--m:width_noise.W8.n0.1.width_px--> (100<!--m:width_noise.W8.n0.1.located_percent--> %) | 7.75<!--m:width_noise.W8.n0.15.width_px--> (100<!--m:width_noise.W8.n0.15.located_percent--> %) | 7.75<!--m:width_noise.W8.n0.2.width_px--> (100<!--m:width_noise.W8.n0.2.located_percent--> %) | 7.75<!--m:width_noise.W8.n0.3.width_px--> (100<!--m:width_noise.W8.n0.3.located_percent--> %) |
| 16<!--n:value tried--> | 15.75<!--m:width_noise.W16.n0.05.width_px--> (100<!--m:width_noise.W16.n0.05.located_percent--> %) | 15.92<!--m:width_noise.W16.n0.1.width_px--> (100<!--m:width_noise.W16.n0.1.located_percent--> %) | 15.92<!--m:width_noise.W16.n0.15.width_px--> (100<!--m:width_noise.W16.n0.15.located_percent--> %) | 14.50<!--m:width_noise.W16.n0.2.width_px--> (100<!--m:width_noise.W16.n0.2.located_percent--> %) | 13.92<!--m:width_noise.W16.n0.3.width_px--> (100<!--m:width_noise.W16.n0.3.located_percent--> %) |
| 24<!--n:value tried--> | 23.75<!--m:width_noise.W24.n0.05.width_px--> (100<!--m:width_noise.W24.n0.05.located_percent--> %) | 23.75<!--m:width_noise.W24.n0.1.width_px--> (100<!--m:width_noise.W24.n0.1.located_percent--> %) | 13.50<!--m:width_noise.W24.n0.15.width_px--> (0<!--m:width_noise.W24.n0.15.located_percent--> %) | 12.17<!--m:width_noise.W24.n0.2.width_px--> (0<!--m:width_noise.W24.n0.2.located_percent--> %) | 9.46<!--m:width_noise.W24.n0.3.width_px--> (10<!--m:width_noise.W24.n0.3.located_percent--> %) |
| 32<!--n:value tried--> | 31.83<!--m:width_noise.W32.n0.05.width_px--> (100<!--m:width_noise.W32.n0.05.located_percent--> %) | 31.75<!--m:width_noise.W32.n0.1.width_px--> (100<!--m:width_noise.W32.n0.1.located_percent--> %) | 10.33<!--m:width_noise.W32.n0.15.width_px--> (2<!--m:width_noise.W32.n0.15.located_percent--> %) | 8.33<!--m:width_noise.W32.n0.2.width_px--> (34<!--m:width_noise.W32.n0.2.located_percent--> %) | 6.00<!--m:width_noise.W32.n0.3.width_px--> (59<!--m:width_noise.W32.n0.3.located_percent--> %) |

ノイズが 0.15<!--n:value tried--> nm 以上になると、24<!--n:value tried--> 画素と 32<!--n:value tried--> 画素の幅は半分程度以下に読まれ、置けた点も
わずかになった。最初の範囲 ±12<!--c:afm_nanofiber_analyzer/centerline.py::_WIDTH_SEARCH_PX--> 画素が幅の 1.25<!--c:afm_nanofiber_analyzer/centerline.py::_WIDTH_RANGE_MIN_WIDTHS--> 倍より短いときは、より長い範囲で断面を読み直し、
その読み取りは大半の断面が頂上を 1<!--n:count--> つしか含まないときだけ使われる
（`centerline.measure_apparent_width`）。ふもとから見た頂上の高さの十分の一を超えて立ち上がる
ノイズの山があるとこの判定に通らず、ふもとが繊維の裾に来る狭い最初の読み取りが残る。中心線の配置とキンク規則の長さは
どれも $W$ の倍数なので、そうした走査では両方とも誤った尺度で働く。

### 4.17 ノイズの警告

`pipeline.noise_warnings` は、スケルトン上の補正後の高さの中央値が、補正後の背景の
画素ノイズの 20<!--c:afm_nanofiber_analyzer/pipeline.py::MIN_FIBER_SNR--> 倍に満たないときに警告する（`pipeline.fiber_snr`）。画素ノイズは、
二値化マスクから 4<!--c:afm_nanofiber_analyzer/pipeline.py::_NOISE_MASK_MARGIN_PX--> 画素より離れた、横に隣り合う画素の差の中央絶対偏差の 1.4826<!--n:definition--> 倍を
$\sqrt{2}$ で割ったものである。この限界は §4.15〜§4.16 から決めた。ノイズが高さの
二十分の一のとき、頂上の高さの高めのずれは最大 +0.061<!--m:crest_noise.arc.W24.n0.1_nm--> nm（円弧の 24<!--n:value tried--> 画素）で、どの幅も保たれ、
それよりノイズが大きいと頂上の高さはさらに高く出て、24<!--n:value tried--> 画素と 32<!--n:value tried--> 画素の幅は崩れた。

同梱の 3<!--n:count--> つのスキャンでは比は 42–406<!--m:noise_warning.inputs.snr_range--> で（実験 noise_warning）、どれも警告されなかった。
§4.15 の直線の繊維をパイプライン全体で解析した。8<!--n:value tried--> 画素では、ノイズ 0.1<!--n:value tried--> nm 以上で
警告が出て（読んだ比 19.6<!--m:noise_warning.W8.n0.1.default.snr-->）、0.05<!--n:value tried--> nm（39.6<!--m:noise_warning.W8.n0.05.default.snr-->）では出なかった。24<!--n:value tried--> 画素では、既定の解析は
どのノイズでも何も追跡しなかった。背景補正が繊維を取り除き（§1.8。補正後の画像で確認）、
`background_warnings` が幅を測れなかったことを報告した。その警告が勧める設定である、幅の
3<!--n:value tried--> 倍の構造要素の `tophat` では、0.05<!--n:value tried--> nm で繊維が幅 23.75<!--m:noise_warning.W24.n0.05.tophat.width_px--> 画素で追跡され、警告は
出なかった。0.1<!--n:value tried--> nm 以上では警告が出て（比 18.1<!--m:noise_warning.W24.n0.1.tophat.snr--> 以下）、大半の成分で幅を測れず、
スケルトンは 0.05<!--n:value tried--> nm の 362<!--m:noise_warning.W24.n0.05.tophat.skeleton_px--> 画素に対して 585<!--m:noise_warning.W24.n0.3.tophat.skeleton_px-->〜870<!--m:noise_warning.W24.n0.15.tophat.skeleton_px--> 画素になった。

### 4.18 キンクのしきい値をどこまで下げて意味があるか

掃引のキンクの無い合成繊維
（直線・円弧・正弦波。設計の幅 5<!--n:value tried-->・8<!--n:value tried-->・16<!--n:value tried--> px、画素ノイズ 0.05<!--n:value tried-->・0.15<!--n:value tried--> nm、シード 2<!--n:value tried--> 通り）の
すべての線を、超過回転 1<!--n:value tried--> 度のしきい値で判定し直した（実験 weak_bend_noise）。見つかった
折れの超過回転は、95<!--n:definition--> パーセンタイルが 13.0<!--m:weak_bend_noise.excess_p95_deg--> 度、99<!--n:definition--> パーセンタイルが 17.3<!--m:weak_bend_noise.excess_p99_deg--> 度で、輪郭長
1<!--n:definition--> µm あたり 6.5<!--m:weak_bend_noise.per_um_at_least_10--> 個が 10<!--n:value tried--> 度に、0.21<!--m:weak_bend_noise.per_um_at_least_20--> 個が 20<!--n:value tried--> 度に、0<!--m:weak_bend_noise.per_um_at_least_30--> 個が 30<!--n:value tried--> 度に届いた。これらの繊維に
キンクは無いので、この範囲のしきい値では、それらの折れをキンクとして数えることになる。

### 4.19 2<!--n:count--> 人が付けた印との比較

本ソフトウェアの著者 A と B の 2<!--n:count--> 人が、同梱スキャン 3<!--n:count--> 枚に、互いに独立に作業してキンクの印を
付けた。印は `docs/data/human_kink_marks.csv` にある。2<!--n:count--> 人とも、印を付ける前に検出器の
出力を一切見ていない。2<!--n:count--> 人が見たのは、較正高さ画像に追跡済みの
中心線を重ねたもので、検出器のキンクは描いていない。印ごとに明瞭か曖昧かを選んで
もらった。印はすべて正解として扱う。印を付けた画像は以前のコードによる解析
（バンドル形式 1.5<!--n:bundle format version-->）のもので、スケルトンが現在の解析と異なるため、現在の解析とは
位置で比べる。規則の設定は、どれもこの印に対する得点で選んでいない。ただしスキャンは
規則の開発に使ったものと同じ（§4.4）なので、開発に使っていないスキャンでの試験では
ない（実験 kink_reference_human）。

2<!--n:count--> 人の印は、近いものから順に 1<!--n:definition--> 対 1<!--n:definition--> で組にして、スキャンの見かけ幅の中央値 $W$ 以内に
収まれば同じ場所とする。Dice は明瞭な印だけを組にして求め、組の数の 2<!--n:definition--> 倍を 2<!--n:count--> 人の
件数の和で割った値である。

| スキャン | $W$ (px) | A の明瞭な印 | B の明瞭な印 | 同じ場所 | 2<!--n:count--> 人とも明瞭 | 一方が明瞭、他方が曖昧 | 2<!--n:count--> 人とも曖昧 | A のみ | B のみ | 明瞭な印の Dice |
|---|---|---|---|---|---|---|---|---|---|---|
| 高等植物 TOC | 7.6<!--m:kink_reference_human.hplantTOC.width_px--> | 5<!--m:kink_reference_human.hplantTOC.agree.clear_a--> | 6<!--m:kink_reference_human.hplantTOC.agree.clear_b--> | 5<!--m:kink_reference_human.hplantTOC.agree.same_place--> | 4<!--m:kink_reference_human.hplantTOC.agree.both_clear--> | 1<!--m:kink_reference_human.hplantTOC.agree.kinds_differ--> | 0<!--m:kink_reference_human.hplantTOC.agree.both_ambiguous--> | 0<!--m:kink_reference_human.hplantTOC.agree.only_a--> | 7<!--m:kink_reference_human.hplantTOC.agree.only_b--> | 0.73<!--m:kink_reference_human.hplantTOC.agree.clear_dice--> |
| チュニケート CNF | 8.0<!--m:kink_reference_human.tunicate.width_px--> | 62<!--m:kink_reference_human.tunicate.agree.clear_a--> | 94<!--m:kink_reference_human.tunicate.agree.clear_b--> | 71<!--m:kink_reference_human.tunicate.agree.same_place--> | 61<!--m:kink_reference_human.tunicate.agree.both_clear--> | 8<!--m:kink_reference_human.tunicate.agree.kinds_differ--> | 2<!--m:kink_reference_human.tunicate.agree.both_ambiguous--> | 0<!--m:kink_reference_human.tunicate.agree.only_a--> | 40<!--m:kink_reference_human.tunicate.agree.only_b--> | 0.78<!--m:kink_reference_human.tunicate.agree.clear_dice--> |
| Bruker NDTOC | 8.6<!--m:kink_reference_human.NDTOC.width_px--> | 13<!--m:kink_reference_human.NDTOC.agree.clear_a--> | 22<!--m:kink_reference_human.NDTOC.agree.clear_b--> | 21<!--m:kink_reference_human.NDTOC.agree.same_place--> | 11<!--m:kink_reference_human.NDTOC.agree.both_clear--> | 6<!--m:kink_reference_human.NDTOC.agree.kinds_differ--> | 4<!--m:kink_reference_human.NDTOC.agree.both_ambiguous--> | 2<!--m:kink_reference_human.NDTOC.agree.only_a--> | 11<!--m:kink_reference_human.NDTOC.agree.only_b--> | 0.63<!--m:kink_reference_human.NDTOC.agree.clear_dice--> |
| 合計 | — | 80<!--m:kink_reference_human.all.agree.clear_a--> | 122<!--m:kink_reference_human.all.agree.clear_b--> | 97<!--m:kink_reference_human.all.agree.same_place--> | 76<!--m:kink_reference_human.all.agree.both_clear--> | 15<!--m:kink_reference_human.all.agree.kinds_differ--> | 6<!--m:kink_reference_human.all.agree.both_ambiguous--> | 2<!--m:kink_reference_human.all.agree.only_a--> | 58<!--m:kink_reference_human.all.agree.only_b--> | 0.75<!--m:kink_reference_human.all.agree.clear_dice--> |

規則を既定の設定で、§4.4 の手順により 3<!--n:count--> つの基準に対して採点した。A の印、B の印、
そして 2<!--n:count--> 人とも明瞭とした印である。最後の基準では、それ以外のどちらかの人の印をすべて
曖昧として扱い、組になった印はその中点に置く。統合とは、$W$ 以内にある唯一の報告された
折れが、既に別の明瞭な印に対応していたことをいう。最後の列は、その基準で明瞭でない印から
$W$ 以内にある報告された折れの件数である。規則が報告した折れは 139<!--m:kink_reference_human.all.detections--> 件だった。

| 基準 | スキャン | 明瞭な印 | 検出 | 印から 1〜2<!--n:definition--> 幅ずれて検出 | 統合 | 見落とし | 一致なし | 明瞭でない印のそば |
|---|---|---|---|---|---|---|---|---|
| A の明瞭な印 | 高等植物 TOC | 5<!--m:kink_reference_human.hplantTOC.A.ref--> | 4<!--m:kink_reference_human.hplantTOC.A.found--> | 0<!--m:kink_reference_human.hplantTOC.A.displaced--> | 0<!--m:kink_reference_human.hplantTOC.A.merged--> | 1<!--m:kink_reference_human.hplantTOC.A.missed--> | 3<!--m:kink_reference_human.hplantTOC.A.false--> | 0<!--m:kink_reference_human.hplantTOC.A.exempt--> |
| A の明瞭な印 | チュニケート CNF | 62<!--m:kink_reference_human.tunicate.A.ref--> | 48<!--m:kink_reference_human.tunicate.A.found--> | 3<!--m:kink_reference_human.tunicate.A.displaced--> | 3<!--m:kink_reference_human.tunicate.A.merged--> | 8<!--m:kink_reference_human.tunicate.A.missed--> | 12<!--m:kink_reference_human.tunicate.A.false--> | 6<!--m:kink_reference_human.tunicate.A.exempt--> |
| A の明瞭な印 | Bruker NDTOC | 13<!--m:kink_reference_human.NDTOC.A.ref--> | 13<!--m:kink_reference_human.NDTOC.A.found--> | 0<!--m:kink_reference_human.NDTOC.A.displaced--> | 0<!--m:kink_reference_human.NDTOC.A.merged--> | 0<!--m:kink_reference_human.NDTOC.A.missed--> | 44<!--m:kink_reference_human.NDTOC.A.false--> | 6<!--m:kink_reference_human.NDTOC.A.exempt--> |
| A の明瞭な印 | 合計 | 80<!--m:kink_reference_human.all.A.ref--> | 65<!--m:kink_reference_human.all.A.found--> | 3<!--m:kink_reference_human.all.A.displaced--> | 3<!--m:kink_reference_human.all.A.merged--> | 9<!--m:kink_reference_human.all.A.missed--> | 59<!--m:kink_reference_human.all.A.false--> | 12<!--m:kink_reference_human.all.A.exempt--> |
| B の明瞭な印 | 高等植物 TOC | 6<!--m:kink_reference_human.hplantTOC.B.ref--> | 4<!--m:kink_reference_human.hplantTOC.B.found--> | 0<!--m:kink_reference_human.hplantTOC.B.displaced--> | 0<!--m:kink_reference_human.hplantTOC.B.merged--> | 2<!--m:kink_reference_human.hplantTOC.B.missed--> | 1<!--m:kink_reference_human.hplantTOC.B.false--> | 2<!--m:kink_reference_human.hplantTOC.B.exempt--> |
| B の明瞭な印 | チュニケート CNF | 94<!--m:kink_reference_human.tunicate.B.ref--> | 63<!--m:kink_reference_human.tunicate.B.found--> | 3<!--m:kink_reference_human.tunicate.B.displaced--> | 4<!--m:kink_reference_human.tunicate.B.merged--> | 24<!--m:kink_reference_human.tunicate.B.missed--> | 0<!--m:kink_reference_human.tunicate.B.false--> | 3<!--m:kink_reference_human.tunicate.B.exempt--> |
| B の明瞭な印 | Bruker NDTOC | 22<!--m:kink_reference_human.NDTOC.B.ref--> | 15<!--m:kink_reference_human.NDTOC.B.found--> | 0<!--m:kink_reference_human.NDTOC.B.displaced--> | 0<!--m:kink_reference_human.NDTOC.B.merged--> | 7<!--m:kink_reference_human.NDTOC.B.missed--> | 44<!--m:kink_reference_human.NDTOC.B.false--> | 4<!--m:kink_reference_human.NDTOC.B.exempt--> |
| B の明瞭な印 | 合計 | 122<!--m:kink_reference_human.all.B.ref--> | 82<!--m:kink_reference_human.all.B.found--> | 3<!--m:kink_reference_human.all.B.displaced--> | 4<!--m:kink_reference_human.all.B.merged--> | 33<!--m:kink_reference_human.all.B.missed--> | 45<!--m:kink_reference_human.all.B.false--> | 9<!--m:kink_reference_human.all.B.exempt--> |
| 2<!--n:count--> 人とも明瞭とした印 | 高等植物 TOC | 4<!--m:kink_reference_human.hplantTOC.both.ref--> | 4<!--m:kink_reference_human.hplantTOC.both.found--> | 0<!--m:kink_reference_human.hplantTOC.both.displaced--> | 0<!--m:kink_reference_human.hplantTOC.both.merged--> | 0<!--m:kink_reference_human.hplantTOC.both.missed--> | 1<!--m:kink_reference_human.hplantTOC.both.false--> | 2<!--m:kink_reference_human.hplantTOC.both.exempt--> |
| 2<!--n:count--> 人とも明瞭とした印 | チュニケート CNF | 61<!--m:kink_reference_human.tunicate.both.ref--> | 49<!--m:kink_reference_human.tunicate.both.found--> | 2<!--m:kink_reference_human.tunicate.both.displaced--> | 2<!--m:kink_reference_human.tunicate.both.merged--> | 8<!--m:kink_reference_human.tunicate.both.missed--> | 0<!--m:kink_reference_human.tunicate.both.false--> | 18<!--m:kink_reference_human.tunicate.both.exempt--> |
| 2<!--n:count--> 人とも明瞭とした印 | Bruker NDTOC | 11<!--m:kink_reference_human.NDTOC.both.ref--> | 11<!--m:kink_reference_human.NDTOC.both.found--> | 0<!--m:kink_reference_human.NDTOC.both.displaced--> | 0<!--m:kink_reference_human.NDTOC.both.merged--> | 0<!--m:kink_reference_human.NDTOC.both.missed--> | 42<!--m:kink_reference_human.NDTOC.both.false--> | 10<!--m:kink_reference_human.NDTOC.both.exempt--> |
| 2<!--n:count--> 人とも明瞭とした印 | 合計 | 76<!--m:kink_reference_human.all.both.ref--> | 64<!--m:kink_reference_human.all.both.found--> | 2<!--m:kink_reference_human.all.both.displaced--> | 2<!--m:kink_reference_human.all.both.merged--> | 8<!--m:kink_reference_human.all.both.missed--> | 43<!--m:kink_reference_human.all.both.false--> | 30<!--m:kink_reference_human.all.both.exempt--> |

どの基準でも、一致しない折れの多くは Bruker NDTOC スキャンにある。2<!--n:count--> 人とも明瞭とした印に
対しては 43<!--m:kink_reference_human.all.both.false--> 件のうち 42<!--m:kink_reference_human.NDTOC.both.false--> 件で、このスキャンではその印 11<!--m:kink_reference_human.NDTOC.both.ref--> 件をすべて検出している。

見落とした印は、次の判定のうち最初に当てはまるもので分けた。$W$ 以内に中心線が無い。
中心線の端から 1.5<!--c:afm_nanofiber_analyzer/kink_detector.py::END_MARGIN_WIDTHS--> W の範囲内にある（規則はここの折れを判定しない）。画像の縁から $W$ 以内に
ある。分岐点から 2<!--n:definition--> W 以内にある。別の明瞭な印から 1.5<!--n:definition--> W 以内にある。いずれでもなければ
その他とする。画像の縁と分岐点の判定で分けられた印は、どの基準にも無かった。

| 基準 | 見落とし | $W$ 以内に中心線なし | 端の範囲内 | 別の明瞭な印のそば | その他 |
|---|---|---|---|---|---|
| A の明瞭な印 | 9<!--m:kink_reference_human.all.A.missed--> | 0<!--m:kink_reference_human.all.A.missed_no_centerline--> | 9<!--m:kink_reference_human.all.A.missed_near_end--> | 0<!--m:kink_reference_human.all.A.missed_near_mark--> | 0<!--m:kink_reference_human.all.A.missed_elsewhere--> |
| B の明瞭な印 | 33<!--m:kink_reference_human.all.B.missed--> | 7<!--m:kink_reference_human.all.B.missed_no_centerline--> | 15<!--m:kink_reference_human.all.B.missed_near_end--> | 2<!--m:kink_reference_human.all.B.missed_near_mark--> | 9<!--m:kink_reference_human.all.B.missed_elsewhere--> |
| 2<!--n:count--> 人とも明瞭とした印 | 8<!--m:kink_reference_human.all.both.missed--> | 0<!--m:kink_reference_human.all.both.missed_no_centerline--> | 7<!--m:kink_reference_human.all.both.missed_near_end--> | 1<!--m:kink_reference_human.all.both.missed_near_mark--> | 0<!--m:kink_reference_human.all.both.missed_elsewhere--> |

§4.4 の目視基準の明瞭なキンク 53<!--m:kink_reference_human.all.ai.clear--> 件のうち、$W$ 以内に A の明瞭な印があるものは 43<!--m:kink_reference_human.all.ai.by_a--> 件、
B の明瞭な印があるものは 50<!--m:kink_reference_human.all.ai.by_b--> 件、2<!--n:count--> 人とも明瞭とした印があるものは 43<!--m:kink_reference_human.all.ai.by_both--> 件だった。

形式 1.0<!--n:bundle format version--> のバンドルのために残してある折れ線規則（§4.4。
`KinkDetector.kinks_and_decomposed_from_track`、`kink_decompose_px` = 3<!--c:afm_nanofiber_analyzer/pipeline.py::ProcParams.kink_decompose_px--> px、
`kinkangle_deg` = 150<!--c:afm_nanofiber_analyzer/pipeline.py::ProcParams.kinkangle_deg--> 度）を、同じ繊維のスケルトントラックに適用した。この規則は、折れがその頂点の
角度の誤差を超えることも条件にしている（[アルゴリズムの説明](algorithms.ja.md) §4.6）。報告した折れは
149<!--m:kink_reference_polyline.all.detections--> 件で、採点の結果を上の表の超過回転規則の合計と並べて示す（実験 kink_reference_polyline）。

| 基準 | 規則 | 明瞭な印 | 検出 | 印から 1〜2<!--n:definition--> 幅ずれて検出 | 統合 | 見落とし | 一致なし |
|---|---|---|---|---|---|---|---|
| A の明瞭な印 | 超過回転規則（中心線上） | 80<!--m:kink_reference_human.all.A.ref--> | 65<!--m:kink_reference_human.all.A.found--> | 3<!--m:kink_reference_human.all.A.displaced--> | 3<!--m:kink_reference_human.all.A.merged--> | 9<!--m:kink_reference_human.all.A.missed--> | 59<!--m:kink_reference_human.all.A.false--> |
| A の明瞭な印 | 折れ線規則（スケルトントラック上） | 80<!--m:kink_reference_polyline.all.A.ref--> | 70<!--m:kink_reference_polyline.all.A.found--> | 1<!--m:kink_reference_polyline.all.A.displaced--> | 1<!--m:kink_reference_polyline.all.A.merged--> | 8<!--m:kink_reference_polyline.all.A.missed--> | 67<!--m:kink_reference_polyline.all.A.false--> |
| B の明瞭な印 | 超過回転規則（中心線上） | 122<!--m:kink_reference_human.all.B.ref--> | 82<!--m:kink_reference_human.all.B.found--> | 3<!--m:kink_reference_human.all.B.displaced--> | 4<!--m:kink_reference_human.all.B.merged--> | 33<!--m:kink_reference_human.all.B.missed--> | 45<!--m:kink_reference_human.all.B.false--> |
| B の明瞭な印 | 折れ線規則（スケルトントラック上） | 122<!--m:kink_reference_polyline.all.B.ref--> | 81<!--m:kink_reference_polyline.all.B.found--> | 5<!--m:kink_reference_polyline.all.B.displaced--> | 7<!--m:kink_reference_polyline.all.B.merged--> | 29<!--m:kink_reference_polyline.all.B.missed--> | 53<!--m:kink_reference_polyline.all.B.false--> |
| 2<!--n:count--> 人とも明瞭とした印 | 超過回転規則（中心線上） | 76<!--m:kink_reference_human.all.both.ref--> | 64<!--m:kink_reference_human.all.both.found--> | 2<!--m:kink_reference_human.all.both.displaced--> | 2<!--m:kink_reference_human.all.both.merged--> | 8<!--m:kink_reference_human.all.both.missed--> | 43<!--m:kink_reference_human.all.both.false--> |
| 2<!--n:count--> 人とも明瞭とした印 | 折れ線規則（スケルトントラック上） | 76<!--m:kink_reference_polyline.all.both.ref--> | 66<!--m:kink_reference_polyline.all.both.found--> | 2<!--m:kink_reference_polyline.all.both.displaced--> | 2<!--m:kink_reference_polyline.all.both.merged--> | 6<!--m:kink_reference_polyline.all.both.missed--> | 52<!--m:kink_reference_polyline.all.both.false--> |

どの基準でも、折れ線規則の一致しない折れのほうが多い。A の印、B の印、2<!--n:count--> 人とも明瞭とした
印に対して、それぞれ 8<!--x:67 - 59--> 件、8<!--x:53 - 45--> 件、9<!--x:52 - 43--> 件多い。一方、見つけた明瞭な印は、それぞれ 5<!--x:70 - 65--> 件多く、
1<!--x:82 - 81--> 件少なく、2<!--x:66 - 64--> 件多い。§4.4 では、超過回転規則とその中心線を選ぶのに使った目視基準に対して、
見つけたキンクの数に差が出ている。この印に対しては、その差は現れない。2<!--n:count--> つの規則を
別のサンプリング間隔（nm/px）で比べた結果は §4.21 にある。

### 4.20 明瞭なキンクの前後の区間にある別の折れ

規則は前後の区間の回転を区間全体の平均として読むので、区間の中にある別の折れは一様な曲がりとして
読まれる（[アルゴリズムの説明](algorithms.ja.md) §4.3）。2<!--n:count--> 人とも明瞭なキンクとした 76<!--m:kink_neighbour_flanks.marks--> か所（§4.19）
それぞれで、最も近い中心線の上の、印から $W/2$ 以内で折れの区間の回転が最大になる位置で、
前後の区間が長さ $W$ の間に折れの区間と同じ向きに曲がる角度を読んだ。その向きに 10<!--n:definition-->° を超えて
曲がれば同じ側へ、逆向きに 10<!--n:definition-->° を超えて曲がれば逆側へ曲がるとする。端の判定しない範囲にある
印は 9<!--m:kink_neighbour_flanks.near_end--> か所、$W$ 以内に中心線が無い印は 0<!--m:kink_neighbour_flanks.no_centerline--> か所だった（実験 kink_neighbour_flanks）。

| 前後の区間 | 明瞭なキンク | 規則が見つけた数 |
|---|---|---|
| 片方が逆側へ曲がる | 32<!--m:kink_neighbour_flanks.one_other--> | 31<!--m:kink_neighbour_flanks.one_other_found--> |
| 両方とも同じ側へ曲がる | 5<!--m:kink_neighbour_flanks.both_same--> | 4<!--m:kink_neighbour_flanks.both_same_found--> |
| それ以外 | 30<!--m:kink_neighbour_flanks.otherwise--> | 29<!--m:kink_neighbour_flanks.otherwise_found--> |

### 4.21 サンプリング間隔（nm/px）を変えたときのキンクの規則

超過回転規則の長さは $W$ の倍数である。一方 §4.19 の折れ線規則は、スケルトントラックを
固定の `kink_decompose_px` で分割する。その影響を見るため、同梱の各スキャンを同じ視野のまま
サンプリング間隔（nm/px）を変えて作り直した。倍率 0.5<!--n:value tried--> では生データの 2<!--n:definition-->×2<!--n:definition--> 画素ごとに平均し、倍率 2<!--n:value tried--> では
生データを 3<!--n:definition--> 次補間し、補正後の背景と同じ水準の白色ノイズを加えた。画素数で表す
`ProcParams` の設定はすべて倍率を掛け（面積は倍率の 2<!--n:definition--> 乗を掛け）、二値化を比べられる
ようにしたので、差はキンクの規則だけによる。2<!--n:count--> 人が付けた印を作り直した格子へ移し、
§4.19 と同じく 2<!--n:count--> 人とも明瞭とした印に対して採点した（実験 kink_pixel_size）。各欄は
「検出 / 見落とし / 一致なし」である。倍率 1<!--n:value tried--> は §4.19 の解析である。

| 倍率 | $W$ (px)：高等植物 TOC、チュニケート CNF、Bruker NDTOC | 超過回転規則（中心線上） | 折れ線規則、`kink_decompose_px` = 3<!--c:afm_nanofiber_analyzer/pipeline.py::ProcParams.kink_decompose_px--> px | 折れ線規則、3<!--c:afm_nanofiber_analyzer/pipeline.py::ProcParams.kink_decompose_px--> px × 倍率 |
|---|---|---|---|---|
| 0.5<!--n:value tried--> | 4.0<!--m:kink_pixel_size.x0.5.hplantTOC.width_px-->、4.25<!--m:kink_pixel_size.x0.5.tunicate.width_px-->、4.25<!--m:kink_pixel_size.x0.5.NDTOC.width_px--> | 60<!--m:kink_pixel_size.x0.5.excess.found--> / 14<!--m:kink_pixel_size.x0.5.excess.missed--> / 53<!--m:kink_pixel_size.x0.5.excess.false--> | 44<!--m:kink_pixel_size.x0.5.polyline.found--> / 27<!--m:kink_pixel_size.x0.5.polyline.missed--> / 28<!--m:kink_pixel_size.x0.5.polyline.false--> | 58<!--m:kink_pixel_size.x0.5.polyline_scaled.found--> / 12<!--m:kink_pixel_size.x0.5.polyline_scaled.missed--> / 69<!--m:kink_pixel_size.x0.5.polyline_scaled.false--> |
| 1<!--n:value tried--> | 7.625<!--m:kink_pixel_size.x1.hplantTOC.width_px-->、8.0<!--m:kink_pixel_size.x1.tunicate.width_px-->、8.625<!--m:kink_pixel_size.x1.NDTOC.width_px--> | 64<!--m:kink_pixel_size.x1.excess.found--> / 8<!--m:kink_pixel_size.x1.excess.missed--> / 43<!--m:kink_pixel_size.x1.excess.false--> | 66<!--m:kink_pixel_size.x1.polyline.found--> / 6<!--m:kink_pixel_size.x1.polyline.missed--> / 52<!--m:kink_pixel_size.x1.polyline.false--> | 66<!--m:kink_pixel_size.x1.polyline_scaled.found--> / 6<!--m:kink_pixel_size.x1.polyline_scaled.missed--> / 52<!--m:kink_pixel_size.x1.polyline_scaled.false--> |
| 2<!--n:value tried--> | 15.5<!--m:kink_pixel_size.x2.hplantTOC.width_px-->、16.0<!--m:kink_pixel_size.x2.tunicate.width_px-->、17.0<!--m:kink_pixel_size.x2.NDTOC.width_px--> | 60<!--m:kink_pixel_size.x2.excess.found--> / 11<!--m:kink_pixel_size.x2.excess.missed--> / 31<!--m:kink_pixel_size.x2.excess.false--> | 62<!--m:kink_pixel_size.x2.polyline.found--> / 11<!--m:kink_pixel_size.x2.polyline.missed--> / 166<!--m:kink_pixel_size.x2.polyline.false--> | 59<!--m:kink_pixel_size.x2.polyline_scaled.found--> / 13<!--m:kink_pixel_size.x2.polyline_scaled.missed--> / 34<!--m:kink_pixel_size.x2.polyline_scaled.false--> |

`kink_decompose_px` を 3<!--c:afm_nanofiber_analyzer/pipeline.py::ProcParams.kink_decompose_px--> px のままにすると、折れ線規則は倍率 0.5<!--n:value tried--> で 76<!--m:kink_pixel_size.x0.5.polyline.ref--> 件の印のうち
27<!--m:kink_pixel_size.x0.5.polyline.missed--> 件を見落とし、倍率 2<!--n:value tried--> で一致しない折れを 166<!--m:kink_pixel_size.x2.polyline.false--> 件報告した。チュニケートのスキャンで、
補正後の画像に重ねて描くと、倍率 0.5<!--n:value tried--> で見落とした折れには、ほかの繊維から離れた繊維の
明瞭な角が含まれていた。倍率 2<!--n:value tried--> の一致しない折れは、幅の広い繊維に沿ったスケルトン
トラックの画素単位の小さな揺れの上と、1<!--n:count--> 本の繊維の中でスケルトンが分かれる所にあった。
`kink_decompose_px` に倍率を掛けると、折れ線規則の検出と見落としは、設定を変えていない超過回転規則と
2<!--x:max(60 - 58, 14 - 12, 60 - 59, 13 - 11)--> 件以内で一致した。一致しない折れは、倍率 0.5<!--n:value tried--> と 2<!--n:value tried--> で 69<!--m:kink_pixel_size.x0.5.polyline_scaled.false--> 件と 34<!--m:kink_pixel_size.x2.polyline_scaled.false--> 件で、
超過回転規則の 53<!--m:kink_pixel_size.x0.5.excess.false--> 件と 31<!--m:kink_pixel_size.x2.excess.false--> 件より多かった。

どの倍率でも、規則は同じ繊維の上で採点した。ただし追跡された繊維は、Bruker NDTOC の
スキャンでは倍率によって違い、倍率 0.5<!--n:value tried-->、1<!--n:value tried-->、2<!--n:value tried--> でそれぞれ 121<!--m:kink_pixel_size.x0.5.NDTOC.fibers--> 本、142<!--m:kink_pixel_size.x1.NDTOC.fibers--> 本、96<!--m:kink_pixel_size.x2.NDTOC.fibers--> 本
だった。チュニケートのスキャンではどの倍率でも 63<!--m:kink_pixel_size.x0.5.tunicate.fibers--> 本だった。作り直したスキャンは同梱の
スキャンから作ったもので、別のサンプリング間隔（nm/px）で撮ったものではない。

### 4.22 円弧の曲率と窓

`measure.fiber_mean_curvature` は、弧の長さの窓にわたる回転を測る。窓の既定値は
100<!--c:afm_nanofiber_analyzer/measure.py::DEFAULT_CURVATURE_WINDOW_NM--> nm である（GUI03 の「曲率窓」）。半径 80<!--n:condition-->、150<!--n:condition-->、250<!--n:condition-->、400<!--n:condition--> nm の円弧を
サンプリング間隔 2<!--n:condition--> nm/px で、シードを変えて 3<!--n:condition--> 枚ずつ画像にし、既定の設定で解析した。
どの円弧も、ひとつの繊維として追跡された。表は、その繊維の曲率を真の曲率 $1/R$ で
割り、シードについて平均した値で、中心線とスケルトントラックの両方で測った
（実験 curvature_window_arcs）。

| 半径 (nm) | 中心線、窓 100<!--n:condition--> nm | 中心線、50<!--n:condition--> nm | 中心線、20<!--n:condition--> nm | スケルトントラック、20<!--n:condition--> nm |
|---|---|---|---|---|
| 80<!--n:condition--> | 1.002<!--m:curvature_window_arcs.r80.w100_ratio--> | 0.999<!--m:curvature_window_arcs.r80.w50_ratio--> | 1.001<!--m:curvature_window_arcs.r80.w20_ratio--> | 1.074<!--m:curvature_window_arcs.r80.skeleton_w20_ratio--> |
| 150<!--n:condition--> | 0.999<!--m:curvature_window_arcs.r150.w100_ratio--> | 1.000<!--m:curvature_window_arcs.r150.w50_ratio--> | 0.998<!--m:curvature_window_arcs.r150.w20_ratio--> | 1.417<!--m:curvature_window_arcs.r150.skeleton_w20_ratio--> |
| 250<!--n:condition--> | 0.999<!--m:curvature_window_arcs.r250.w100_ratio--> | 0.998<!--m:curvature_window_arcs.r250.w50_ratio--> | 1.010<!--m:curvature_window_arcs.r250.w20_ratio--> | 2.039<!--m:curvature_window_arcs.r250.skeleton_w20_ratio--> |
| 400<!--n:condition--> | 0.999<!--m:curvature_window_arcs.r400.w100_ratio--> | 0.997<!--m:curvature_window_arcs.r400.w50_ratio--> | 1.111<!--m:curvature_window_arcs.r400.w20_ratio--> | 3.231<!--m:curvature_window_arcs.r400.skeleton_w20_ratio--> |

中心線では、100<!--n:condition--> nm と 50<!--n:condition--> nm の窓は $1/R$ の 0.2<!--m:curvature_window_arcs.centerline_w100.max_error_percent--> % 以内と 0.3<!--m:curvature_window_arcs.centerline_w50.max_error_percent--> % 以内で読み、
20<!--n:condition--> nm の窓は 400<!--n:condition--> nm の円弧を実際の 1.11<!--m:curvature_window_arcs.centerline_w20.r400_ratio--> 倍曲がっていると読んだ。ステップが直交か斜め
しか無いスケルトントラックでは、20<!--n:condition--> nm の窓は $1/R$ の 1.07–3.23<!--m:curvature_window_arcs.skeleton_w20.ratio_range--> 倍を読み、円弧が
緩いほど大きくずれた。

## 5. 縞ノイズの検査

### 5.1 段差のしきい値

`stripe_noise.evaluate_scan_lines` は、中央値の高さが 3<!--c:afm_nanofiber_analyzer/stripe_noise.py::DEFAULT_STEP_THRESHOLD_NM--> nm を超えて違う 2<!--n:count--> 本の
走査線の境界を検出する。GUI01 が検査するのと同じく、各テスト入力の生の高さで調べた
（実験 stripe_threshold）。

| 入力 | 検出された境界 | 検出された最小の段差 (nm) | 検出されない最大の段差 (nm) | 検出されない段差の 99<!--n:definition--> パーセンタイル (nm) |
|---|---|---|---|---|
| チュニケート CNF | 0<!--m:stripe_threshold.tunicate.flagged--> | — | 2.71<!--m:stripe_threshold.tunicate.unflagged_max_step_nm--> | 1.24<!--m:stripe_threshold.tunicate.unflagged_p99_step_nm--> |
| 高等植物 TOC | 2<!--m:stripe_threshold.hplantTOC.flagged--> | 5.53<!--m:stripe_threshold.hplantTOC.flagged_min_step_nm--> | 0.21<!--m:stripe_threshold.hplantTOC.unflagged_max_step_nm--> | 0.13<!--m:stripe_threshold.hplantTOC.unflagged_p99_step_nm--> |
| Bruker NDTOC | 0<!--m:stripe_threshold.NDTOC.flagged--> | — | 0.23<!--m:stripe_threshold.NDTOC.unflagged_max_step_nm--> | 0.18<!--m:stripe_threshold.NDTOC.unflagged_p99_step_nm--> |

描いてみると、高等植物のスキャンで検出された 2<!--n:count--> つの境界は、全幅にわたってずれた
行を挟んでおり、フィードバックのグリッチである。検出されない最大の段差
（チュニケートのスキャン）はグリッチではない。この生のスキャンは各行に沿って強く
傾いているため、行の中央値は、中央の順位の値を持つ列の高さになる。数行を横切る物質が
その列を動かす。平面を引いた高さには、そこに帯は無い。このスキャンでは、しきい値は
グリッチではない段差の 0.29<!--x:3 - 2.70925--> nm 上にしかない。

## 6. GUI04 の孤立判定

### 6.1 枠

`measure.isolated_fiber_flags` は、骨格の画素が最外周の行か列に達した繊維を、
走査範囲の外へ続くものとみなす。余白は取らない。各テスト入力の追跡済みの繊維で、
枠を 1<!--n:value tried-->〜5<!--n:value tried--> px の余白に広げた（実験 frame_margin）。

| 入力 | 繊維 | 枠に達する、余白なし | 余白 2<!--n:value tried--> px | 余白 5<!--n:value tried--> px |
|---|---|---|---|---|
| チュニケート CNF | 63<!--m:frame_margin.tunicate.fibers--> | 17<!--m:frame_margin.tunicate.margin_0.reaching--> | 17<!--m:frame_margin.tunicate.margin_2.reaching--> | 17<!--m:frame_margin.tunicate.margin_5.reaching--> |
| 高等植物 TOC | 15<!--m:frame_margin.hplantTOC.fibers--> | 3<!--m:frame_margin.hplantTOC.margin_0.reaching--> | 3<!--m:frame_margin.hplantTOC.margin_2.reaching--> | 3<!--m:frame_margin.hplantTOC.margin_5.reaching--> |
| Bruker NDTOC | 142<!--m:frame_margin.NDTOC.fibers--> | 16<!--m:frame_margin.NDTOC.margin_0.reaching--> | 16<!--m:frame_margin.NDTOC.margin_2.reaching--> | 17<!--m:frame_margin.NDTOC.margin_5.reaching--> |

余白 1<!--n:value tried--> px と 2<!--n:value tried--> px では判定は 1<!--n:count--> つも変わらなかった（変化: 0<!--m:frame_margin.all.changed_up_to_2-->）。3<!--n:value tried--> px 以上では、
Bruker のスキャンの繊維が 1<!--m:frame_margin.all.changed_at_5--> 本加わる。補正後の高さ画像に重ねて描くと、それは
交差の間にある短い断片で、走査範囲の外へ出るのではなく、左端から数画素のところを
端に沿って走っている。余白を取ると、外へ続いていない繊維を外へ続くものと数えることになる。

### 6.2 孤立した母集団の長さの偏り

「非孤立を除外」は、他のファイバーに接せず走査範囲の内側にとどまるファイバーを残す。
その母集団がファイバーの長さの公平な標本かどうかを、単位正方形に無作為に置いた直線の
線分で確かめた（実験 isolation_length_bias）。長さは中央値 0.08<!--c:scripts/measure_docs.py::ISOLATION_MEDIAN_LENGTH-->、対数の標準偏差 0.6<!--c:scripts/measure_docs.py::ISOLATION_LOG_SIGMA--> の
対数正規分布から取り、中心と向きは一様に無作為とし、本数ごとに 200<!--c:scripts/measure_docs.py::ISOLATION_SCENES--> 場面を作った。
他のどの線分とも交わらず、正方形の内側に収まる線分を孤立とした。

| 場面あたりの本数 | 孤立 (%) | 長さの中央値、全体 | 長さの中央値、孤立 | 孤立のほうが短い割合 (%) |
|---|---|---|---|---|
| 20<!--n:value tried--> | 79<!--m:isolation_length_bias.n20.isolated_share_percent--> | 0.081<!--m:isolation_length_bias.n20.all_median--> | 0.074<!--m:isolation_length_bias.n20.isolated_median--> | 9<!--m:isolation_length_bias.n20.shorter_percent--> |
| 60<!--n:value tried--> | 65<!--m:isolation_length_bias.n60.isolated_share_percent--> | 0.080<!--m:isolation_length_bias.n60.all_median--> | 0.070<!--m:isolation_length_bias.n60.isolated_median--> | 13<!--m:isolation_length_bias.n60.shorter_percent--> |
| 150<!--n:value tried--> | 44<!--m:isolation_length_bias.n150.isolated_share_percent--> | 0.080<!--m:isolation_length_bias.n150.all_median--> | 0.062<!--m:isolation_length_bias.n150.isolated_median--> | 23<!--m:isolation_length_bias.n150.shorter_percent--> |

孤立した線分は、どの密度でも全体より短く、場面が密なほどその差は大きかった。したがって孤立した母集団では長いファイバーが少なく、
全長を測ったファイバーではあっても、ファイバーの長さの公平な標本ではない。

### 6.3 Kaplan–Meier による長さの推定

GUI03 の枠の扱い `Kaplan-Meier`（`measure.kaplan_meier_length_weights`）は、自身の端を
持つ全ファイバーを使う。両端とも自身の端であるファイバーは全長を見た長さ、自身の端が
1<!--n:count--> つだけのファイバーは計測した長さ以上であることだけが分かっている長さ（打ち切り）
とし、自身の端の無いファイバーは使わない。これを、§6.2 と同じ対数正規の長さの直線の
線分で確かめた。線分は走査範囲より広い領域に、中心と向きを一様に無作為に置き、走査
範囲が一様な分散の上の窓になるようにした（実験 kaplan_meier_length）。各線分を走査
範囲の縁と、他の線分とのすべての交差で切った。ただし、ファイバー連結がつなぎ直すと
みなした割合の交差では切っていない。各行 200<!--c:scripts/measure_docs.py::KAPLAN_MEIER_SCENES--> 場面である。生成した分布の中央値は
0.080<!--m:kaplan_meier_length.true.q50-->、90<!--n:label--> パーセンタイルは 0.173<!--m:kaplan_meier_length.true.q90--> である。

| 単位面積あたりの線分数 | つなぎ直した交差 (%) | 全長を見たもの (%) | 中央値、全断片 | 中央値、全長を見たもの | 中央値、Kaplan–Meier | 90<!--n:label--> パーセンタイル、全長を見たもの | 90<!--n:label--> パーセンタイル、Kaplan–Meier |
|---|---|---|---|---|---|---|---|
| 20<!--n:value tried--> | 0<!--n:value tried--> | 64<!--m:kaplan_meier_length.d20.r0.whole_percent--> | 0.066<!--m:kaplan_meier_length.d20.r0.pieces.q50--> | 0.074<!--m:kaplan_meier_length.d20.r0.isolated.q50--> | 0.080<!--m:kaplan_meier_length.d20.r0.km.q50--> | 0.153<!--m:kaplan_meier_length.d20.r0.isolated.q90--> | 0.176<!--m:kaplan_meier_length.d20.r0.km.q90--> |
| 20<!--n:value tried--> | 90<!--n:value tried--> | 79<!--m:kaplan_meier_length.d20.r90.whole_percent--> | 0.073<!--m:kaplan_meier_length.d20.r90.pieces.q50--> | 0.077<!--m:kaplan_meier_length.d20.r90.isolated.q50--> | 0.080<!--m:kaplan_meier_length.d20.r90.km.q50--> | 0.158<!--m:kaplan_meier_length.d20.r90.isolated.q90--> | 0.170<!--m:kaplan_meier_length.d20.r90.km.q90--> |
| 60<!--n:value tried--> | 0<!--n:value tried--> | 43<!--m:kaplan_meier_length.d60.r0.whole_percent--> | 0.054<!--m:kaplan_meier_length.d60.r0.pieces.q50--> | 0.069<!--m:kaplan_meier_length.d60.r0.isolated.q50--> | 0.079<!--m:kaplan_meier_length.d60.r0.km.q50--> | 0.140<!--m:kaplan_meier_length.d60.r0.isolated.q90--> | 0.170<!--m:kaplan_meier_length.d60.r0.km.q90--> |
| 60<!--n:value tried--> | 90<!--n:value tried--> | 78<!--m:kaplan_meier_length.d60.r90.whole_percent--> | 0.072<!--m:kaplan_meier_length.d60.r90.pieces.q50--> | 0.076<!--m:kaplan_meier_length.d60.r90.isolated.q50--> | 0.080<!--m:kaplan_meier_length.d60.r90.km.q50--> | 0.161<!--m:kaplan_meier_length.d60.r90.isolated.q90--> | 0.173<!--m:kaplan_meier_length.d60.r90.km.q90--> |
| 150<!--n:value tried--> | 0<!--n:value tried--> | 21<!--m:kaplan_meier_length.d150.r0.whole_percent--> | 0.038<!--m:kaplan_meier_length.d150.r0.pieces.q50--> | 0.062<!--m:kaplan_meier_length.d150.r0.isolated.q50--> | 0.080<!--m:kaplan_meier_length.d150.r0.km.q50--> | 0.120<!--m:kaplan_meier_length.d150.r0.isolated.q90--> | 0.173<!--m:kaplan_meier_length.d150.r0.km.q90--> |
| 150<!--n:value tried--> | 90<!--n:value tried--> | 77<!--m:kaplan_meier_length.d150.r90.whole_percent--> | 0.071<!--m:kaplan_meier_length.d150.r90.pieces.q50--> | 0.076<!--m:kaplan_meier_length.d150.r90.isolated.q50--> | 0.080<!--m:kaplan_meier_length.d150.r90.km.q50--> | 0.161<!--m:kaplan_meier_length.d150.r90.isolated.q90--> | 0.173<!--m:kaplan_meier_length.d150.r90.km.q90--> |

すべての行の四分位点と 90<!--n:label--> パーセンタイルで、Kaplan–Meier の推定は生成した分布の
−1.4〜1.9<!--m:kaplan_meier_length.km.error_range_percent--> % に収まり、全長を見た断片だけでは −30〜−3.2<!--m:kaplan_meier_length.isolated.error_range_percent--> % であった。
推定した分布のうち、全長を見た最長の断片より長い側にあって置けなかったのは、多くても
0.41<!--m:kaplan_meier_length.d150.r0.unassigned_percent--> % であった。線分は直線で、交差はすべて見つかり、短いために失われる断片は
無い。また推定は、ファイバーがどこで切れるかがその長さによらないことを前提とする。
ここでは、交差は各線分に沿って無作為に落ちる。

## 7. 合成スキャンでの真値ベンチマーク

`scripts/ground_truth_benchmark.py` は、高さ・長さ・見かけ幅・キンクが既知の繊維を
描いたスキャンを作り、既定の設定で解析し、解析が報告した断片を真値と照合する
（実験 ground_truth_benchmark）。設計はスクリプトの docstring にあり、主表・掃引・対照の
組を走らせる前にコミットした。最初の実行の後に加えた 2<!--n:count--> つの変更は §7.1 に
挙げる。合否の基準は置かない。結果は以下の精度と、それが成り立つ条件の範囲である。

### 7.1 設計

3<!--n:count--> つの条件は 3<!--n:count--> 枚の同梱スキャンに合わせる。各条件は 1<!--n:count--> 枚のスキャンから、走査範囲、
繊維の高さの範囲、面積あたりの繊維長、丸い粒子、グリッチの帯（実験
bundled_scene_stats）と背景を取る。背景は白色ノイズ、走査線のオフセット、傾き、
お椀形の曲がり、そして既定の解析が補正後にそのスキャンと同じばらつきを残すように
選んだ粗さの振幅である（実験 synthetic_background_match）。シーンはどれも
1024<!--c:scripts/ground_truth_benchmark.py::FIELD_PX--> px 四方である。繊維は確率 0.5<!--c:scripts/ground_truth_benchmark.py::P_KINKED--> でキンクを持ち、キンクの間は直線で、キンクの内角は
60〜175<!--c:scripts/ground_truth_benchmark.py::KINK_INTERIOR_RANGE_DEG-->° の一様分布に従う。それ以外の繊維はキンクの無い滑らかな繊維で、直線と緩い
曲線の区間からなる。厚さは、既定の解析がそのスキャンで残した断片の高さの中央値の
10<!--n:label--> パーセンタイルと 90<!--n:label--> パーセンタイルの間の一様分布、長さは 100<!--c:scripts/ground_truth_benchmark.py::FIBER_LENGTH_MIN_NM--> nm から走査範囲の幅までの
対数一様分布に従い、始点と向きは無作為なので、繊維は互いに交差し、画像の枠をはみ出す。

探針は、当研究室のカンチレバー Olympus OMCL-AC240TS-C3 の公称の探針で、先端半径
7<!--c:scripts/ground_truth_benchmark.py::NOMINAL_TIP_RADIUS_NM--> nm、半頂角 17.5<!--c:scripts/ground_truth_benchmark.py::TIP_HALF_ANGLE_DEG-->° である。繊維の断面は文献から取り、スキャンに合わせては
いない。高等植物と NDTOC の条件では、幅の広い面を下にした長方形で、幅は厚さの
1.3<!--n:design value--> 倍である。これは Jiang et al. (2013<!--n:citation-->, *RSC Adv.* 3<!--n:citation-->(30<!--n:citation-->), 12366–12375<!--n:citation-->) が
TEMPO 酸化した稲わらのナノフィブリルについて、TEM の幅と AFM の厚さの比として報告した
1.24〜1.38<!--n:citation--> の中ほどである。チュニケートの条件では、幅が厚さの 2<!--n:design value--> 倍で、側面が底面に
60<!--n:design value-->° で立つ平行四辺形である。この 2<!--n:count--> つの値の出典は見つからなかった。こうして描いた繊維は、画像の上でスキャンの繊維より細い（§7.2）。
スキャンの幅がどこに来るかは、断面と先端半径の掃引（§7.6）が示す。それに合わせる
調整は何もしていない。

断片は、その中心線が、ある繊維の中心線から中央値で見てその繊維の見かけ幅の
0.5<!--c:scripts/ground_truth_benchmark.py::MATCH_TOL_W--> 倍（最小 2<!--c:scripts/ground_truth_benchmark.py::MATCH_TOL_MIN_PX--> px）以内を通るとき、その繊維に属する。どの繊維にも属さない断片は
偽の断片である。繊維の点は、その繊維の断片が同じ距離以内を通るとき覆われていると
する。断片の高さは断面の高さと、見かけ幅は探針で描いた断面の半値全幅と比べる。
繊維は、画像の枠のところと接触域で区間に切る。接触域は、別の繊維の中心線、または
自分自身の先の部分が、2<!--n:count--> 本の繊維の見かけ幅の和より近づくところである。断片が
1<!--n:count--> つの区間を 1<!--n:count--> 幅以上または長さの 5<!--n:count--> 分の 1<!--n:count--> 以上覆い、ほかの区間を覆わず、ほかの断片が
その区間をそのように覆っていないとき、長さをその区間の長さと比べる。真値のキンクは、
その繊維の断片のキンクが見かけ幅の 1<!--c:scripts/ground_truth_benchmark.py::KINK_TOL_W--> 倍以内にあるとき、1<!--n:count--> 対 1<!--n:count--> で見つかったと
する。接触域から 1<!--n:count--> 幅以内にあるか、どの断片にも載らない真値のキンクは別に数え、
そうしたキンクや接触域の近くにある検出キンクは、偽ではなく接触部のキンクとして数える。主表は条件ごとに 20<!--m:ground_truth_benchmark.main.hplantTOC.scenes--> 個のシードを使う。高等植物の条件で行う
1<!--n:count--> 因子ずつの掃引の各水準と、各陰性対照は 5<!--m:ground_truth_benchmark.sweeps.hplantTOC_scan_um2.scenes--> 個のシードを使う。このページで何が
検出されたかを書く前に、各条件の最初のシードと、各掃引の両端の水準について、
真値と断片を重ねた図を見た。

最初の実行の後に 2<!--n:count--> つの変更を加え、スクリプトの docstring に記録した。繊維の無い
対照は、シーンの描画が中心線を必要とするため失敗した。いまは画像の外にあって何も
描かない中心線を 1<!--n:count--> 本与える。また各結果は、繊維ごとにその厚さと、点のうち断片が
覆う数も持つようになった。これは最初の結果で繊維が丸ごと失われているのが見えた
後に、§7.3 の厚さ別の表を出すために加えた。

### 7.2 同梱スキャンの条件での精度

中央値。括弧内は四分位点。

| | 高等植物 TOC | チュニケート CNF | Bruker NDTOC |
|---|---|---|---|
| シーン | 20<!--m:ground_truth_benchmark.main.hplantTOC.scenes--> | 20<!--m:ground_truth_benchmark.main.tunicate.scenes--> | 20<!--m:ground_truth_benchmark.main.NDTOC.scenes--> |
| 断片が覆う真値の長さの割合 | 0.79<!--m:ground_truth_benchmark.main.hplantTOC.covered_fraction--> | 0.95<!--m:ground_truth_benchmark.main.tunicate.covered_fraction--> | 0.86<!--m:ground_truth_benchmark.main.NDTOC.covered_fraction--> |
| 真値の繊維の上にある断片の長さの割合 | 0.943<!--m:ground_truth_benchmark.main.hplantTOC.on_truth_fraction--> | 0.999<!--m:ground_truth_benchmark.main.tunicate.on_truth_fraction--> | 1.000<!--m:ground_truth_benchmark.main.NDTOC.on_truth_fraction--> |
| 断片の見かけ幅の中央値 (px) | 4.25<!--m:ground_truth_benchmark.main.hplantTOC.fragment_width_px.median--> | 5.00<!--m:ground_truth_benchmark.main.tunicate.fragment_width_px.median--> | 4.75<!--m:ground_truth_benchmark.main.NDTOC.fragment_width_px.median--> |
| スキャンの繊維の見かけ幅の中央値 (px) | 7.625<!--m:bundled_scene_stats.hplantTOC.width.analysis_px--> | 8.000<!--m:bundled_scene_stats.tunicate.width.analysis_px--> | 8.625<!--m:bundled_scene_stats.NDTOC.width.analysis_px--> |
| 高さの誤差 (nm) | +0.018<!--m:ground_truth_benchmark.main.hplantTOC.height_error_nm.median-->（−0.000<!--m:ground_truth_benchmark.main.hplantTOC.height_error_nm.q25-->〜+0.034<!--m:ground_truth_benchmark.main.hplantTOC.height_error_nm.q75-->） | +0.027<!--m:ground_truth_benchmark.main.tunicate.height_error_nm.median-->（+0.007<!--m:ground_truth_benchmark.main.tunicate.height_error_nm.q25-->〜+0.050<!--m:ground_truth_benchmark.main.tunicate.height_error_nm.q75-->） | +0.044<!--m:ground_truth_benchmark.main.NDTOC.height_error_nm.median-->（−0.006<!--m:ground_truth_benchmark.main.NDTOC.height_error_nm.q25-->〜+0.090<!--m:ground_truth_benchmark.main.NDTOC.height_error_nm.q75-->） |
| 高さの相対誤差 | +0.010<!--m:ground_truth_benchmark.main.hplantTOC.height_error_rel.median--> | +0.004<!--m:ground_truth_benchmark.main.tunicate.height_error_rel.median--> | +0.023<!--m:ground_truth_benchmark.main.NDTOC.height_error_rel.median--> |
| 見かけ幅の誤差 (nm) | −0.63<!--m:ground_truth_benchmark.main.hplantTOC.width_error_nm.median-->（−0.75<!--m:ground_truth_benchmark.main.hplantTOC.width_error_nm.q25-->〜−0.52<!--m:ground_truth_benchmark.main.hplantTOC.width_error_nm.q75-->） | −1.69<!--m:ground_truth_benchmark.main.tunicate.width_error_nm.median-->（−1.96<!--m:ground_truth_benchmark.main.tunicate.width_error_nm.q25-->〜−1.32<!--m:ground_truth_benchmark.main.tunicate.width_error_nm.q75-->） | −0.45<!--m:ground_truth_benchmark.main.NDTOC.width_error_nm.median-->（−0.62<!--m:ground_truth_benchmark.main.NDTOC.width_error_nm.q25-->〜−0.29<!--m:ground_truth_benchmark.main.NDTOC.width_error_nm.q75-->） |
| 長さの誤差、両端とも繊維自身の端 (nm) | +0.7<!--m:ground_truth_benchmark.main.hplantTOC.length_error_nm.end+end.median-->（−0.7<!--m:ground_truth_benchmark.main.hplantTOC.length_error_nm.end+end.q25-->〜+1.8<!--m:ground_truth_benchmark.main.hplantTOC.length_error_nm.end+end.q75-->） | +1.0<!--m:ground_truth_benchmark.main.tunicate.length_error_nm.end+end.median-->（−2.2<!--m:ground_truth_benchmark.main.tunicate.length_error_nm.end+end.q25-->〜+4.3<!--m:ground_truth_benchmark.main.tunicate.length_error_nm.end+end.q75-->） | +0.5<!--m:ground_truth_benchmark.main.NDTOC.length_error_nm.end+end.median-->（−0.4<!--m:ground_truth_benchmark.main.NDTOC.length_error_nm.end+end.q25-->〜+1.7<!--m:ground_truth_benchmark.main.NDTOC.length_error_nm.end+end.q75-->） |
| 長さの誤差、繊維自身の端と画像の枠 (nm) | −0.2<!--m:ground_truth_benchmark.main.hplantTOC.length_error_nm.end+frame.median-->（−1.8<!--m:ground_truth_benchmark.main.hplantTOC.length_error_nm.end+frame.q25-->〜+0.9<!--m:ground_truth_benchmark.main.hplantTOC.length_error_nm.end+frame.q75-->） | −1.6<!--m:ground_truth_benchmark.main.tunicate.length_error_nm.end+frame.median-->（−7.3<!--m:ground_truth_benchmark.main.tunicate.length_error_nm.end+frame.q25-->〜+3.0<!--m:ground_truth_benchmark.main.tunicate.length_error_nm.end+frame.q75-->） | +0.2<!--m:ground_truth_benchmark.main.NDTOC.length_error_nm.end+frame.median-->（−1.7<!--m:ground_truth_benchmark.main.NDTOC.length_error_nm.end+frame.q25-->〜+1.7<!--m:ground_truth_benchmark.main.NDTOC.length_error_nm.end+frame.q75-->） |
| 長さの誤差、繊維自身の端と接触域 (nm) | +15.3<!--m:ground_truth_benchmark.main.hplantTOC.length_error_nm.contact+end.median-->（+12.7<!--m:ground_truth_benchmark.main.hplantTOC.length_error_nm.contact+end.q25-->〜+17.2<!--m:ground_truth_benchmark.main.hplantTOC.length_error_nm.contact+end.q75-->） | +42.2<!--m:ground_truth_benchmark.main.tunicate.length_error_nm.contact+end.median-->（+33.8<!--m:ground_truth_benchmark.main.tunicate.length_error_nm.contact+end.q25-->〜+54.0<!--m:ground_truth_benchmark.main.tunicate.length_error_nm.contact+end.q75-->） | +15.9<!--m:ground_truth_benchmark.main.NDTOC.length_error_nm.contact+end.median-->（+12.7<!--m:ground_truth_benchmark.main.NDTOC.length_error_nm.contact+end.q25-->〜+19.9<!--m:ground_truth_benchmark.main.NDTOC.length_error_nm.contact+end.q75-->） |
| 長さの誤差、両端とも接触域 (nm) | +31.2<!--m:ground_truth_benchmark.main.hplantTOC.length_error_nm.contact+contact.median-->（+27.2<!--m:ground_truth_benchmark.main.hplantTOC.length_error_nm.contact+contact.q25-->〜+35.9<!--m:ground_truth_benchmark.main.hplantTOC.length_error_nm.contact+contact.q75-->） | +86.6<!--m:ground_truth_benchmark.main.tunicate.length_error_nm.contact+contact.median-->（+73.0<!--m:ground_truth_benchmark.main.tunicate.length_error_nm.contact+contact.q25-->〜+109.7<!--m:ground_truth_benchmark.main.tunicate.length_error_nm.contact+contact.q75-->） | +30.6<!--m:ground_truth_benchmark.main.NDTOC.length_error_nm.contact+contact.median-->（+24.8<!--m:ground_truth_benchmark.main.NDTOC.length_error_nm.contact+contact.q25-->〜+37.2<!--m:ground_truth_benchmark.main.NDTOC.length_error_nm.contact+contact.q75-->） |
| 見つかったキンク、内角 150<!--c:afm_nanofiber_analyzer/pipeline.py::ProcParams.kinkangle_deg-->° 未満 | 29<!--m:ground_truth_benchmark.main.hplantTOC.kink_recall.below_150[0]--> / 32<!--m:ground_truth_benchmark.main.hplantTOC.kink_recall.below_150[1]--> | 253<!--m:ground_truth_benchmark.main.tunicate.kink_recall.below_150[0]--> / 257<!--m:ground_truth_benchmark.main.tunicate.kink_recall.below_150[1]--> | 116<!--m:ground_truth_benchmark.main.NDTOC.kink_recall.below_150[0]--> / 119<!--m:ground_truth_benchmark.main.NDTOC.kink_recall.below_150[1]--> |
| 見つかったキンク、内角 150<!--c:afm_nanofiber_analyzer/pipeline.py::ProcParams.kinkangle_deg-->〜175<!--n:bin edge-->° | 0<!--m:ground_truth_benchmark.main.hplantTOC.kink_recall.above_150[0]--> / 10<!--m:ground_truth_benchmark.main.hplantTOC.kink_recall.above_150[1]--> | 6<!--m:ground_truth_benchmark.main.tunicate.kink_recall.above_150[0]--> / 86<!--m:ground_truth_benchmark.main.tunicate.kink_recall.above_150[1]--> | 0<!--m:ground_truth_benchmark.main.NDTOC.kink_recall.above_150[0]--> / 43<!--m:ground_truth_benchmark.main.NDTOC.kink_recall.above_150[1]--> |
| キンクの角度の誤差 (°) | +2.1<!--m:ground_truth_benchmark.main.hplantTOC.kink_angle_error_deg.median-->（+1.3<!--m:ground_truth_benchmark.main.hplantTOC.kink_angle_error_deg.q25-->〜+3.7<!--m:ground_truth_benchmark.main.hplantTOC.kink_angle_error_deg.q75-->） | +2.3<!--m:ground_truth_benchmark.main.tunicate.kink_angle_error_deg.median-->（+0.9<!--m:ground_truth_benchmark.main.tunicate.kink_angle_error_deg.q25-->〜+3.9<!--m:ground_truth_benchmark.main.tunicate.kink_angle_error_deg.q75-->） | +2.0<!--m:ground_truth_benchmark.main.NDTOC.kink_angle_error_deg.median-->（+0.5<!--m:ground_truth_benchmark.main.NDTOC.kink_angle_error_deg.q25-->〜+3.7<!--m:ground_truth_benchmark.main.NDTOC.kink_angle_error_deg.q75-->） |
| 偽のキンク、キンクのある繊維、1<!--n:unit--> µm あたり | 0.14<!--m:ground_truth_benchmark.main.hplantTOC.false_kinks_per_um.kinked--> | 0.01<!--m:ground_truth_benchmark.main.tunicate.false_kinks_per_um.kinked--> | 0.07<!--m:ground_truth_benchmark.main.NDTOC.false_kinks_per_um.kinked--> |
| 偽のキンク、滑らかな繊維、1<!--n:unit--> µm あたり | 0.17<!--m:ground_truth_benchmark.main.hplantTOC.false_kinks_per_um.smooth--> | 0.01<!--m:ground_truth_benchmark.main.tunicate.false_kinks_per_um.smooth--> | 0.04<!--m:ground_truth_benchmark.main.NDTOC.false_kinks_per_um.smooth--> |
| 偽の断片、粒子の上、µm<!--n:unit-->² あたり | 0.16<!--m:ground_truth_benchmark.main.hplantTOC.false_fragments_per_um2.on_particle--> | 0.00<!--m:ground_truth_benchmark.main.tunicate.false_fragments_per_um2.on_particle--> | 0.01<!--m:ground_truth_benchmark.main.NDTOC.false_fragments_per_um2.on_particle--> |
| 偽の断片、それ以外、µm<!--n:unit-->² あたり | 0.75<!--m:ground_truth_benchmark.main.hplantTOC.false_fragments_per_um2.elsewhere--> | 0.00<!--m:ground_truth_benchmark.main.tunicate.false_fragments_per_um2.elsewhere--> | 0.00<!--m:ground_truth_benchmark.main.NDTOC.false_fragments_per_um2.elsewhere--> |

誤差は対応した断片のものである。解析がまったく報告しない繊維はここに入らず、
覆われた長さを下げる。これは §7.3 で扱う。断片の見かけ幅は、描いた断面の半値全幅
より、表の見かけ幅の誤差の分だけ狭い。また描いた繊維はスキャンの繊維より細い。接触域で終わる区間は、
§7.1 の定義どおりその接触域の端で終わる真値の区間と比べるので、その長さの誤差は、
繊維をそれ自身の両端の間で測ったときの誤差ではない。それに当たるのは、両端が繊維
自身の端か、片方が画像の枠である行である。

### 7.3 丸ごと失われる繊維

重ねた図では、補正後の高さ画像ではっきり見える繊維のいくつかに、断片が 1<!--n:count--> つも
載っていない。高等植物と NDTOC の条件の最初のシードからそのうち 2<!--n:count--> 本を選び、
二値化の段（`Segmenter.__call__`）を順に追った。数えたのは、接触域を除いた繊維の
中心線から 2<!--c:scripts/measure_docs.py::GT_TRACE_RADIUS_PX--> px 以内の画素である。

| | 高等植物 TOC、シード 0<!--n:label-->、繊維 4<!--n:label--> | Bruker NDTOC、シード 0<!--n:label-->、繊維 18<!--n:label--> |
|---|---|---|
| 描いた厚さの中央値 (nm) | 1.27<!--m:ground_truth_benchmark.traced.hplantTOC_s0.fiber4.thickness_nm--> | 0.89<!--m:ground_truth_benchmark.traced.NDTOC_s0.fiber18.thickness_nm--> |
| 高さフィルタが読む画像での最大の高さ (nm) | 1.49<!--m:ground_truth_benchmark.traced.hplantTOC_s0.fiber4.max_height_nm--> | 1.42<!--m:ground_truth_benchmark.traced.NDTOC_s0.fiber18.max_height_nm--> |
| `low_threshold` (nm) | 1.8<!--m:ground_truth_benchmark.traced.hplantTOC_s0.fiber4.low_threshold_nm--> | 1.8<!--m:ground_truth_benchmark.traced.NDTOC_s0.fiber18.low_threshold_nm--> |
| しきい値を超えた画素（`binary_image`） | 813<!--m:ground_truth_benchmark.traced.hplantTOC_s0.fiber4.pixels.binary_image--> | 882<!--m:ground_truth_benchmark.traced.NDTOC_s0.fiber18.pixels.binary_image--> |
| 小さなかたまりを除き 3<!--n:label-->×3<!--n:label--> のメディアンをかけた後（`no_small_binary_image`） | 813<!--m:ground_truth_benchmark.traced.hplantTOC_s0.fiber4.pixels.no_small_binary_image--> | 887<!--m:ground_truth_benchmark.traced.NDTOC_s0.fiber18.pixels.no_small_binary_image--> |
| 直線性フィルタの後（`no_linear_binary_image`） | 813<!--m:ground_truth_benchmark.traced.hplantTOC_s0.fiber4.pixels.no_linear_binary_image--> | 887<!--m:ground_truth_benchmark.traced.NDTOC_s0.fiber18.pixels.no_linear_binary_image--> |
| 高さフィルタの後（`no_low_binary_image`） | 0<!--m:ground_truth_benchmark.traced.hplantTOC_s0.fiber4.pixels.no_low_binary_image--> | 0<!--m:ground_truth_benchmark.traced.NDTOC_s0.fiber18.pixels.no_low_binary_image--> |
| 取りこぼしたリッジとして回収された画素（`ridge_recovered_image`） | 0<!--m:ground_truth_benchmark.traced.hplantTOC_s0.fiber4.pixels.ridge_recovered_image--> | 0<!--m:ground_truth_benchmark.traced.NDTOC_s0.fiber18.pixels.ridge_recovered_image--> |
| 二値化画像（`binarized`） | 0<!--m:ground_truth_benchmark.traced.hplantTOC_s0.fiber4.pixels.binarized--> | 0<!--m:ground_truth_benchmark.traced.NDTOC_s0.fiber18.pixels.binarized--> |

2<!--n:count--> 本とも、しきい値、小さなかたまりの除去、直線性フィルタを通り、§2.7 の高さ
フィルタで丸ごと消える。どちらも沿った高さの最大が `low_threshold` = 1.8<!--c:afm_nanofiber_analyzer/pipeline.py::ProcParams.low_threshold--> nm に
届かない。主表のシーン全体で、繊維の厚さ別に、真値の長さのうち断片が覆う割合を示す。

| 厚さ (nm) | 高等植物 TOC | チュニケート CNF | Bruker NDTOC |
|---|---|---|---|
| 0<!--n:bin edge-->〜1.4<!--n:bin edge--> | 0.27<!--m:ground_truth_benchmark.main.hplantTOC.covered_by_thickness.0-1.4--> | — | 0.64<!--m:ground_truth_benchmark.main.NDTOC.covered_by_thickness.0-1.4--> |
| 1.4<!--n:bin edge-->〜1.6<!--n:bin edge--> | 0.68<!--m:ground_truth_benchmark.main.hplantTOC.covered_by_thickness.1.4-1.6--> | — | 0.96<!--m:ground_truth_benchmark.main.NDTOC.covered_by_thickness.1.4-1.6--> |
| 1.6<!--n:bin edge-->〜1.8<!--n:bin edge--> | 0.98<!--m:ground_truth_benchmark.main.hplantTOC.covered_by_thickness.1.6-1.8--> | — | 0.96<!--m:ground_truth_benchmark.main.NDTOC.covered_by_thickness.1.6-1.8--> |
| 1.8<!--n:bin edge-->〜2<!--n:bin edge--> | 0.98<!--m:ground_truth_benchmark.main.hplantTOC.covered_by_thickness.1.8-2--> | — | 0.96<!--m:ground_truth_benchmark.main.NDTOC.covered_by_thickness.1.8-2--> |
| 2<!--n:bin edge-->〜2.4<!--n:bin edge--> | 0.99<!--m:ground_truth_benchmark.main.hplantTOC.covered_by_thickness.2-2.4--> | — | 0.95<!--m:ground_truth_benchmark.main.NDTOC.covered_by_thickness.2-2.4--> |
| 2.4<!--n:bin edge-->〜3<!--n:bin edge--> | — | — | 0.97<!--m:ground_truth_benchmark.main.NDTOC.covered_by_thickness.2.4-3--> |
| 3<!--n:bin edge-->〜5<!--n:bin edge--> | — | 0.93<!--m:ground_truth_benchmark.main.tunicate.covered_by_thickness.3-5--> | — |
| 5<!--n:bin edge-->〜8<!--n:bin edge--> | — | 0.95<!--m:ground_truth_benchmark.main.tunicate.covered_by_thickness.5-8--> | — |
| 8<!--n:bin edge-->〜11<!--n:bin edge--> | — | 0.96<!--m:ground_truth_benchmark.main.tunicate.covered_by_thickness.8-11--> | — |

繊維が薄いほど、解析が報告する部分は少ない。各条件の厚さは、既定の解析が同梱
スキャンで残した断片から取っている（§7.1）。したがってそこでこのフィルタが消した
繊維はもともと入っておらず、これらの割合は、実際のスキャンでどれだけ失われるかの
推定にはならない。同梱スキャンでこのフィルタが消すものは §2.7 に書いた。覆われた
長さは白色ノイズを大きくしても増え、条件のノイズの半分で 0.75<!--m:ground_truth_benchmark.sweeps.hplantTOC_white_noise_scale0.5.covered_fraction-->、4<!--n:sweep level--> 倍で 0.97<!--m:ground_truth_benchmark.sweeps.hplantTOC_white_noise_scale4.covered_fraction--> であった
（§7.6）。

### 7.4 偽の断片

陰性対照は、各条件のシーンから繊維を除いたもので、粒子のあるものと無いものを、
それぞれ 5<!--m:ground_truth_benchmark.controls.hplantTOC_background_only.scenes--> 個のシードで描いた。

| 条件 | 対照 | 偽の断片、粒子の上、µm<!--n:unit-->² あたり | それ以外 |
|---|---|---|---|
| 高等植物 TOC | `background_only` | 0.00<!--m:ground_truth_benchmark.controls.hplantTOC_background_only.false_fragments_per_um2.on_particle--> | 0.65<!--m:ground_truth_benchmark.controls.hplantTOC_background_only.false_fragments_per_um2.elsewhere--> |
| 高等植物 TOC | `background_particles` | 0.10<!--m:ground_truth_benchmark.controls.hplantTOC_background_particles.false_fragments_per_um2.on_particle--> | 0.60<!--m:ground_truth_benchmark.controls.hplantTOC_background_particles.false_fragments_per_um2.elsewhere--> |
| チュニケート CNF | `background_only` | 0.00<!--m:ground_truth_benchmark.controls.tunicate_background_only.false_fragments_per_um2.on_particle--> | 0.00<!--m:ground_truth_benchmark.controls.tunicate_background_only.false_fragments_per_um2.elsewhere--> |
| チュニケート CNF | `background_particles` | 0.00<!--m:ground_truth_benchmark.controls.tunicate_background_particles.false_fragments_per_um2.on_particle--> | 0.00<!--m:ground_truth_benchmark.controls.tunicate_background_particles.false_fragments_per_um2.elsewhere--> |
| Bruker NDTOC | `background_only` | 0.00<!--m:ground_truth_benchmark.controls.NDTOC_background_only.false_fragments_per_um2.on_particle--> | 0.00<!--m:ground_truth_benchmark.controls.NDTOC_background_only.false_fragments_per_um2.elsewhere--> |
| Bruker NDTOC | `background_particles` | 0.00<!--m:ground_truth_benchmark.controls.NDTOC_background_particles.false_fragments_per_um2.on_particle--> | 0.00<!--m:ground_truth_benchmark.controls.NDTOC_background_particles.false_fragments_per_um2.elsewhere--> |

3<!--n:count--> 枚のスキャンのうち、ずれた走査線の帯を持つのは高等植物のスキャンだけで、その
条件は帯を 1<!--n:count--> 本描く。重ねた図では、高等植物のシーンの偽の断片はその帯に沿って
並ぶ。グリッチの掃引（§7.6）では、粒子から離れた偽の断片は µm<!--n:unit-->² あたり、帯が
無いとき 0.00<!--m:ground_truth_benchmark.sweeps.hplantTOC_glitch_bands0.false_fragments_per_um2.elsewhere-->、1<!--n:sweep level--> 本で 0.80<!--m:ground_truth_benchmark.sweeps.hplantTOC_glitch_bands1.false_fragments_per_um2.elsewhere-->、4<!--n:sweep level--> 本で 2.96<!--m:ground_truth_benchmark.sweeps.hplantTOC_glitch_bands4.false_fragments_per_um2.elsewhere--> であった。粒子の上では、高等植物の
シーンで µm<!--n:unit-->² あたり 0.16<!--m:ground_truth_benchmark.main.hplantTOC.false_fragments_per_um2.on_particle-->、粒子を条件の 3<!--n:sweep level--> 倍にすると 0.60<!--m:ground_truth_benchmark.sweeps.hplantTOC_particle_density_scale3.false_fragments_per_um2.on_particle--> であった。

### 7.5 キンク

主表のシーン全体で、内角別に、見つかった真値のキンクを示す。

| 内角 (°) | 高等植物 TOC | チュニケート CNF | Bruker NDTOC |
|---|---|---|---|
| 60<!--n:bin edge-->〜90<!--n:bin edge--> | 7<!--m:ground_truth_benchmark.main.hplantTOC.kink_recall.60-90[0]--> / 7<!--m:ground_truth_benchmark.main.hplantTOC.kink_recall.60-90[1]--> | 73<!--m:ground_truth_benchmark.main.tunicate.kink_recall.60-90[0]--> / 73<!--m:ground_truth_benchmark.main.tunicate.kink_recall.60-90[1]--> | 34<!--m:ground_truth_benchmark.main.NDTOC.kink_recall.60-90[0]--> / 34<!--m:ground_truth_benchmark.main.NDTOC.kink_recall.60-90[1]--> |
| 90<!--n:bin edge-->〜120<!--n:bin edge--> | 13<!--m:ground_truth_benchmark.main.hplantTOC.kink_recall.90-120[0]--> / 14<!--m:ground_truth_benchmark.main.hplantTOC.kink_recall.90-120[1]--> | 100<!--m:ground_truth_benchmark.main.tunicate.kink_recall.90-120[0]--> / 100<!--m:ground_truth_benchmark.main.tunicate.kink_recall.90-120[1]--> | 42<!--m:ground_truth_benchmark.main.NDTOC.kink_recall.90-120[0]--> / 42<!--m:ground_truth_benchmark.main.NDTOC.kink_recall.90-120[1]--> |
| 120<!--n:bin edge-->〜135<!--n:bin edge--> | 5<!--m:ground_truth_benchmark.main.hplantTOC.kink_recall.120-135[0]--> / 6<!--m:ground_truth_benchmark.main.hplantTOC.kink_recall.120-135[1]--> | 43<!--m:ground_truth_benchmark.main.tunicate.kink_recall.120-135[0]--> / 44<!--m:ground_truth_benchmark.main.tunicate.kink_recall.120-135[1]--> | 18<!--m:ground_truth_benchmark.main.NDTOC.kink_recall.120-135[0]--> / 19<!--m:ground_truth_benchmark.main.NDTOC.kink_recall.120-135[1]--> |
| 135<!--n:bin edge-->〜150<!--n:bin edge--> | 4<!--m:ground_truth_benchmark.main.hplantTOC.kink_recall.135-150[0]--> / 5<!--m:ground_truth_benchmark.main.hplantTOC.kink_recall.135-150[1]--> | 37<!--m:ground_truth_benchmark.main.tunicate.kink_recall.135-150[0]--> / 40<!--m:ground_truth_benchmark.main.tunicate.kink_recall.135-150[1]--> | 22<!--m:ground_truth_benchmark.main.NDTOC.kink_recall.135-150[0]--> / 24<!--m:ground_truth_benchmark.main.NDTOC.kink_recall.135-150[1]--> |
| 150<!--n:bin edge-->〜165<!--n:bin edge--> | 0<!--m:ground_truth_benchmark.main.hplantTOC.kink_recall.150-165[0]--> / 6<!--m:ground_truth_benchmark.main.hplantTOC.kink_recall.150-165[1]--> | 6<!--m:ground_truth_benchmark.main.tunicate.kink_recall.150-165[0]--> / 47<!--m:ground_truth_benchmark.main.tunicate.kink_recall.150-165[1]--> | 0<!--m:ground_truth_benchmark.main.NDTOC.kink_recall.150-165[0]--> / 21<!--m:ground_truth_benchmark.main.NDTOC.kink_recall.150-165[1]--> |
| 165<!--n:bin edge-->〜175<!--n:bin edge--> | 0<!--m:ground_truth_benchmark.main.hplantTOC.kink_recall.165-175[0]--> / 4<!--m:ground_truth_benchmark.main.hplantTOC.kink_recall.165-175[1]--> | 0<!--m:ground_truth_benchmark.main.tunicate.kink_recall.165-175[0]--> / 39<!--m:ground_truth_benchmark.main.tunicate.kink_recall.165-175[1]--> | 0<!--m:ground_truth_benchmark.main.NDTOC.kink_recall.165-175[0]--> / 22<!--m:ground_truth_benchmark.main.NDTOC.kink_recall.165-175[1]--> |

キンク規則は、内角が `kinkangle_deg` = 150<!--c:afm_nanofiber_analyzer/pipeline.py::ProcParams.kinkangle_deg-->° より小さい曲がりだけをキンクとする（§4.4）。
それより大きい真値のキンクも表に挙げる。そのうち見つかったのは、チュニケートのシーンで
86<!--m:ground_truth_benchmark.main.tunicate.kink_recall.above_150[1]--> 個中 6<!--m:ground_truth_benchmark.main.tunicate.kink_recall.above_150[0]--> 個、ほかの 2<!--n:count--> つの条件で 0<!--m:ground_truth_benchmark.main.hplantTOC.kink_recall.above_150[0]--> 個と 0<!--m:ground_truth_benchmark.main.NDTOC.kink_recall.above_150[0]--> 個であった。それより
小さいキンクでは、見つかったキンクの角度は 3<!--n:count--> つの条件で中央値 2.0<!--m:ground_truth_benchmark.main.NDTOC.kink_angle_error_deg.median-->〜2.3<!--m:ground_truth_benchmark.main.tunicate.kink_angle_error_deg.median-->° だけ
真値より大きかった。解析はキンクを描いたものより少し緩く読む。接触域の外にある偽の
キンクは、滑らかな繊維で断片 1<!--n:unit--> µm あたり 0.008<!--m:ground_truth_benchmark.main.tunicate.false_kinks_per_um.smooth-->〜0.17<!--m:ground_truth_benchmark.main.hplantTOC.false_kinks_per_um.smooth--> であった。

### 7.6 適用範囲

高等植物の条件で、1<!--n:count--> つの因子だけを変え、ほかはその条件の値（基準と記す）に
置いた。中央値を示す。

| 因子 | 水準 | 覆われた割合 | 断片の見かけ幅 (px) | 高さの誤差 (nm) | 見かけ幅の誤差 (nm) | 長さの誤差、両端とも繊維自身の端 (nm) | 見つかったキンク、内角 150<!--c:afm_nanofiber_analyzer/pipeline.py::ProcParams.kinkangle_deg-->° 未満 | キンクの角度の誤差 (°) | 粒子の上でない偽の断片、µm<!--n:unit-->² あたり |
|---|---|---|---|---|---|---|---|---|---|
| 断面 | `round` | 0.75<!--m:ground_truth_benchmark.sweeps.hplantTOC_section-round.covered_fraction--> | 3.50<!--m:ground_truth_benchmark.sweeps.hplantTOC_section-round.fragment_width_px.median--> | −0.019<!--m:ground_truth_benchmark.sweeps.hplantTOC_section-round.height_error_nm.median--> | −0.49<!--m:ground_truth_benchmark.sweeps.hplantTOC_section-round.width_error_nm.median--> | +0.9<!--m:ground_truth_benchmark.sweeps.hplantTOC_section-round.length_error_nm.end+end.median--> | 7<!--m:ground_truth_benchmark.sweeps.hplantTOC_section-round.kink_recall.below_150[0]--> / 7<!--m:ground_truth_benchmark.sweeps.hplantTOC_section-round.kink_recall.below_150[1]--> | +1.7<!--m:ground_truth_benchmark.sweeps.hplantTOC_section-round.kink_angle_error_deg.median--> | 0.95<!--m:ground_truth_benchmark.sweeps.hplantTOC_section-round.false_fragments_per_um2.elsewhere--> |
| 断面 | `rect1.3`（基準） | 0.79<!--m:ground_truth_benchmark.sweeps.hplantTOC_section-rect1.3.covered_fraction--> | 4.25<!--m:ground_truth_benchmark.sweeps.hplantTOC_section-rect1.3.fragment_width_px.median--> | +0.013<!--m:ground_truth_benchmark.sweeps.hplantTOC_section-rect1.3.height_error_nm.median--> | −0.66<!--m:ground_truth_benchmark.sweeps.hplantTOC_section-rect1.3.width_error_nm.median--> | +0.2<!--m:ground_truth_benchmark.sweeps.hplantTOC_section-rect1.3.length_error_nm.end+end.median--> | 10<!--m:ground_truth_benchmark.sweeps.hplantTOC_section-rect1.3.kink_recall.below_150[0]--> / 10<!--m:ground_truth_benchmark.sweeps.hplantTOC_section-rect1.3.kink_recall.below_150[1]--> | +2.4<!--m:ground_truth_benchmark.sweeps.hplantTOC_section-rect1.3.kink_angle_error_deg.median--> | 0.80<!--m:ground_truth_benchmark.sweeps.hplantTOC_section-rect1.3.false_fragments_per_um2.elsewhere--> |
| 断面 | `rect2` | 0.79<!--m:ground_truth_benchmark.sweeps.hplantTOC_section-rect2.covered_fraction--> | 5.00<!--m:ground_truth_benchmark.sweeps.hplantTOC_section-rect2.fragment_width_px.median--> | +0.021<!--m:ground_truth_benchmark.sweeps.hplantTOC_section-rect2.height_error_nm.median--> | −0.59<!--m:ground_truth_benchmark.sweeps.hplantTOC_section-rect2.width_error_nm.median--> | +0.8<!--m:ground_truth_benchmark.sweeps.hplantTOC_section-rect2.length_error_nm.end+end.median--> | 10<!--m:ground_truth_benchmark.sweeps.hplantTOC_section-rect2.kink_recall.below_150[0]--> / 10<!--m:ground_truth_benchmark.sweeps.hplantTOC_section-rect2.kink_recall.below_150[1]--> | +1.3<!--m:ground_truth_benchmark.sweeps.hplantTOC_section-rect2.kink_angle_error_deg.median--> | 0.95<!--m:ground_truth_benchmark.sweeps.hplantTOC_section-rect2.false_fragments_per_um2.elsewhere--> |
| 断面 | `rect4` | 0.80<!--m:ground_truth_benchmark.sweeps.hplantTOC_section-rect4.covered_fraction--> | 6.50<!--m:ground_truth_benchmark.sweeps.hplantTOC_section-rect4.fragment_width_px.median--> | +0.034<!--m:ground_truth_benchmark.sweeps.hplantTOC_section-rect4.height_error_nm.median--> | −0.67<!--m:ground_truth_benchmark.sweeps.hplantTOC_section-rect4.width_error_nm.median--> | +0.1<!--m:ground_truth_benchmark.sweeps.hplantTOC_section-rect4.length_error_nm.end+end.median--> | 9<!--m:ground_truth_benchmark.sweeps.hplantTOC_section-rect4.kink_recall.below_150[0]--> / 9<!--m:ground_truth_benchmark.sweeps.hplantTOC_section-rect4.kink_recall.below_150[1]--> | +1.9<!--m:ground_truth_benchmark.sweeps.hplantTOC_section-rect4.kink_angle_error_deg.median--> | 0.75<!--m:ground_truth_benchmark.sweeps.hplantTOC_section-rect4.false_fragments_per_um2.elsewhere--> |
| 断面 | `rect6` | 0.80<!--m:ground_truth_benchmark.sweeps.hplantTOC_section-rect6.covered_fraction--> | 8.25<!--m:ground_truth_benchmark.sweeps.hplantTOC_section-rect6.fragment_width_px.median--> | +0.039<!--m:ground_truth_benchmark.sweeps.hplantTOC_section-rect6.height_error_nm.median--> | −0.73<!--m:ground_truth_benchmark.sweeps.hplantTOC_section-rect6.width_error_nm.median--> | −0.7<!--m:ground_truth_benchmark.sweeps.hplantTOC_section-rect6.length_error_nm.end+end.median--> | 9<!--m:ground_truth_benchmark.sweeps.hplantTOC_section-rect6.kink_recall.below_150[0]--> / 9<!--m:ground_truth_benchmark.sweeps.hplantTOC_section-rect6.kink_recall.below_150[1]--> | +1.1<!--m:ground_truth_benchmark.sweeps.hplantTOC_section-rect6.kink_angle_error_deg.median--> | 0.85<!--m:ground_truth_benchmark.sweeps.hplantTOC_section-rect6.false_fragments_per_um2.elsewhere--> |
| 断面 | `para2-60` | 0.79<!--m:ground_truth_benchmark.sweeps.hplantTOC_section-para2-60.covered_fraction--> | 5.00<!--m:ground_truth_benchmark.sweeps.hplantTOC_section-para2-60.fragment_width_px.median--> | +0.021<!--m:ground_truth_benchmark.sweeps.hplantTOC_section-para2-60.height_error_nm.median--> | −0.58<!--m:ground_truth_benchmark.sweeps.hplantTOC_section-para2-60.width_error_nm.median--> | +1.5<!--m:ground_truth_benchmark.sweeps.hplantTOC_section-para2-60.length_error_nm.end+end.median--> | 10<!--m:ground_truth_benchmark.sweeps.hplantTOC_section-para2-60.kink_recall.below_150[0]--> / 10<!--m:ground_truth_benchmark.sweeps.hplantTOC_section-para2-60.kink_recall.below_150[1]--> | +1.0<!--m:ground_truth_benchmark.sweeps.hplantTOC_section-para2-60.kink_angle_error_deg.median--> | 0.95<!--m:ground_truth_benchmark.sweeps.hplantTOC_section-para2-60.false_fragments_per_um2.elsewhere--> |
| 断面 | `para2-75` | 0.78<!--m:ground_truth_benchmark.sweeps.hplantTOC_section-para2-75.covered_fraction--> | 5.00<!--m:ground_truth_benchmark.sweeps.hplantTOC_section-para2-75.fragment_width_px.median--> | +0.022<!--m:ground_truth_benchmark.sweeps.hplantTOC_section-para2-75.height_error_nm.median--> | −0.60<!--m:ground_truth_benchmark.sweeps.hplantTOC_section-para2-75.width_error_nm.median--> | +1.2<!--m:ground_truth_benchmark.sweeps.hplantTOC_section-para2-75.length_error_nm.end+end.median--> | 9<!--m:ground_truth_benchmark.sweeps.hplantTOC_section-para2-75.kink_recall.below_150[0]--> / 9<!--m:ground_truth_benchmark.sweeps.hplantTOC_section-para2-75.kink_recall.below_150[1]--> | +1.6<!--m:ground_truth_benchmark.sweeps.hplantTOC_section-para2-75.kink_angle_error_deg.median--> | 0.85<!--m:ground_truth_benchmark.sweeps.hplantTOC_section-para2-75.false_fragments_per_um2.elsewhere--> |
| 断面 | `twist2-p150` | 0.99<!--m:ground_truth_benchmark.sweeps.hplantTOC_section-twist2-p150.covered_fraction--> | 4.75<!--m:ground_truth_benchmark.sweeps.hplantTOC_section-twist2-p150.fragment_width_px.median--> | −0.044<!--m:ground_truth_benchmark.sweeps.hplantTOC_section-twist2-p150.height_error_nm.median--> | −0.58<!--m:ground_truth_benchmark.sweeps.hplantTOC_section-twist2-p150.width_error_nm.median--> | +1.5<!--m:ground_truth_benchmark.sweeps.hplantTOC_section-twist2-p150.length_error_nm.end+end.median--> | 10<!--m:ground_truth_benchmark.sweeps.hplantTOC_section-twist2-p150.kink_recall.below_150[0]--> / 10<!--m:ground_truth_benchmark.sweeps.hplantTOC_section-twist2-p150.kink_recall.below_150[1]--> | +2.0<!--m:ground_truth_benchmark.sweeps.hplantTOC_section-twist2-p150.kink_angle_error_deg.median--> | 0.75<!--m:ground_truth_benchmark.sweeps.hplantTOC_section-twist2-p150.false_fragments_per_um2.elsewhere--> |
| 断面 | `twist2-p300` | 0.99<!--m:ground_truth_benchmark.sweeps.hplantTOC_section-twist2-p300.covered_fraction--> | 4.75<!--m:ground_truth_benchmark.sweeps.hplantTOC_section-twist2-p300.fragment_width_px.median--> | −0.027<!--m:ground_truth_benchmark.sweeps.hplantTOC_section-twist2-p300.height_error_nm.median--> | −0.55<!--m:ground_truth_benchmark.sweeps.hplantTOC_section-twist2-p300.width_error_nm.median--> | +0.9<!--m:ground_truth_benchmark.sweeps.hplantTOC_section-twist2-p300.length_error_nm.end+end.median--> | 10<!--m:ground_truth_benchmark.sweeps.hplantTOC_section-twist2-p300.kink_recall.below_150[0]--> / 10<!--m:ground_truth_benchmark.sweeps.hplantTOC_section-twist2-p300.kink_recall.below_150[1]--> | +1.9<!--m:ground_truth_benchmark.sweeps.hplantTOC_section-twist2-p300.kink_angle_error_deg.median--> | 0.65<!--m:ground_truth_benchmark.sweeps.hplantTOC_section-twist2-p300.false_fragments_per_um2.elsewhere--> |
| 断面 | `twist2-p600` | 0.99<!--m:ground_truth_benchmark.sweeps.hplantTOC_section-twist2-p600.covered_fraction--> | 4.50<!--m:ground_truth_benchmark.sweeps.hplantTOC_section-twist2-p600.fragment_width_px.median--> | −0.035<!--m:ground_truth_benchmark.sweeps.hplantTOC_section-twist2-p600.height_error_nm.median--> | −0.55<!--m:ground_truth_benchmark.sweeps.hplantTOC_section-twist2-p600.width_error_nm.median--> | +1.6<!--m:ground_truth_benchmark.sweeps.hplantTOC_section-twist2-p600.length_error_nm.end+end.median--> | 10<!--m:ground_truth_benchmark.sweeps.hplantTOC_section-twist2-p600.kink_recall.below_150[0]--> / 10<!--m:ground_truth_benchmark.sweeps.hplantTOC_section-twist2-p600.kink_recall.below_150[1]--> | +1.4<!--m:ground_truth_benchmark.sweeps.hplantTOC_section-twist2-p600.kink_angle_error_deg.median--> | 1.00<!--m:ground_truth_benchmark.sweeps.hplantTOC_section-twist2-p600.false_fragments_per_um2.elsewhere--> |
| 先端半径 (nm) | 4<!--n:sweep level--> | 0.79<!--m:ground_truth_benchmark.sweeps.hplantTOC_tip_radius_nm4.covered_fraction--> | 3.50<!--m:ground_truth_benchmark.sweeps.hplantTOC_tip_radius_nm4.fragment_width_px.median--> | +0.009<!--m:ground_truth_benchmark.sweeps.hplantTOC_tip_radius_nm4.height_error_nm.median--> | −0.64<!--m:ground_truth_benchmark.sweeps.hplantTOC_tip_radius_nm4.width_error_nm.median--> | +0.7<!--m:ground_truth_benchmark.sweeps.hplantTOC_tip_radius_nm4.length_error_nm.end+end.median--> | 10<!--m:ground_truth_benchmark.sweeps.hplantTOC_tip_radius_nm4.kink_recall.below_150[0]--> / 10<!--m:ground_truth_benchmark.sweeps.hplantTOC_tip_radius_nm4.kink_recall.below_150[1]--> | +2.6<!--m:ground_truth_benchmark.sweeps.hplantTOC_tip_radius_nm4.kink_angle_error_deg.median--> | 0.85<!--m:ground_truth_benchmark.sweeps.hplantTOC_tip_radius_nm4.false_fragments_per_um2.elsewhere--> |
| 先端半径 (nm) | 7<!--n:sweep level-->（基準） | 0.79<!--m:ground_truth_benchmark.sweeps.hplantTOC_tip_radius_nm7.covered_fraction--> | 4.25<!--m:ground_truth_benchmark.sweeps.hplantTOC_tip_radius_nm7.fragment_width_px.median--> | +0.013<!--m:ground_truth_benchmark.sweeps.hplantTOC_tip_radius_nm7.height_error_nm.median--> | −0.66<!--m:ground_truth_benchmark.sweeps.hplantTOC_tip_radius_nm7.width_error_nm.median--> | +0.2<!--m:ground_truth_benchmark.sweeps.hplantTOC_tip_radius_nm7.length_error_nm.end+end.median--> | 10<!--m:ground_truth_benchmark.sweeps.hplantTOC_tip_radius_nm7.kink_recall.below_150[0]--> / 10<!--m:ground_truth_benchmark.sweeps.hplantTOC_tip_radius_nm7.kink_recall.below_150[1]--> | +2.4<!--m:ground_truth_benchmark.sweeps.hplantTOC_tip_radius_nm7.kink_angle_error_deg.median--> | 0.80<!--m:ground_truth_benchmark.sweeps.hplantTOC_tip_radius_nm7.false_fragments_per_um2.elsewhere--> |
| 先端半径 (nm) | 10<!--n:sweep level--> | 0.79<!--m:ground_truth_benchmark.sweeps.hplantTOC_tip_radius_nm10.covered_fraction--> | 5.00<!--m:ground_truth_benchmark.sweeps.hplantTOC_tip_radius_nm10.fragment_width_px.median--> | +0.019<!--m:ground_truth_benchmark.sweeps.hplantTOC_tip_radius_nm10.height_error_nm.median--> | −0.58<!--m:ground_truth_benchmark.sweeps.hplantTOC_tip_radius_nm10.width_error_nm.median--> | +0.0<!--m:ground_truth_benchmark.sweeps.hplantTOC_tip_radius_nm10.length_error_nm.end+end.median--> | 10<!--m:ground_truth_benchmark.sweeps.hplantTOC_tip_radius_nm10.kink_recall.below_150[0]--> / 10<!--m:ground_truth_benchmark.sweeps.hplantTOC_tip_radius_nm10.kink_recall.below_150[1]--> | +0.9<!--m:ground_truth_benchmark.sweeps.hplantTOC_tip_radius_nm10.kink_angle_error_deg.median--> | 0.85<!--m:ground_truth_benchmark.sweeps.hplantTOC_tip_radius_nm10.false_fragments_per_um2.elsewhere--> |
| 先端半径 (nm) | 20<!--n:sweep level--> | 0.80<!--m:ground_truth_benchmark.sweeps.hplantTOC_tip_radius_nm20.covered_fraction--> | 6.75<!--m:ground_truth_benchmark.sweeps.hplantTOC_tip_radius_nm20.fragment_width_px.median--> | +0.021<!--m:ground_truth_benchmark.sweeps.hplantTOC_tip_radius_nm20.height_error_nm.median--> | −0.51<!--m:ground_truth_benchmark.sweeps.hplantTOC_tip_radius_nm20.width_error_nm.median--> | −1.1<!--m:ground_truth_benchmark.sweeps.hplantTOC_tip_radius_nm20.length_error_nm.end+end.median--> | 9<!--m:ground_truth_benchmark.sweeps.hplantTOC_tip_radius_nm20.kink_recall.below_150[0]--> / 9<!--m:ground_truth_benchmark.sweeps.hplantTOC_tip_radius_nm20.kink_recall.below_150[1]--> | +1.6<!--m:ground_truth_benchmark.sweeps.hplantTOC_tip_radius_nm20.kink_angle_error_deg.median--> | 1.10<!--m:ground_truth_benchmark.sweeps.hplantTOC_tip_radius_nm20.false_fragments_per_um2.elsewhere--> |
| 先端半径 (nm) | 40<!--n:sweep level--> | 0.81<!--m:ground_truth_benchmark.sweeps.hplantTOC_tip_radius_nm40.covered_fraction--> | 9.25<!--m:ground_truth_benchmark.sweeps.hplantTOC_tip_radius_nm40.fragment_width_px.median--> | +0.028<!--m:ground_truth_benchmark.sweeps.hplantTOC_tip_radius_nm40.height_error_nm.median--> | −0.43<!--m:ground_truth_benchmark.sweeps.hplantTOC_tip_radius_nm40.width_error_nm.median--> | +0.6<!--m:ground_truth_benchmark.sweeps.hplantTOC_tip_radius_nm40.length_error_nm.end+end.median--> | 8<!--m:ground_truth_benchmark.sweeps.hplantTOC_tip_radius_nm40.kink_recall.below_150[0]--> / 8<!--m:ground_truth_benchmark.sweeps.hplantTOC_tip_radius_nm40.kink_recall.below_150[1]--> | +1.1<!--m:ground_truth_benchmark.sweeps.hplantTOC_tip_radius_nm40.kink_angle_error_deg.median--> | 0.90<!--m:ground_truth_benchmark.sweeps.hplantTOC_tip_radius_nm40.false_fragments_per_um2.elsewhere--> |
| 走査範囲 (µm) | 1<!--n:sweep level--> | 0.79<!--m:ground_truth_benchmark.sweeps.hplantTOC_scan_um1.covered_fraction--> | 9.00<!--m:ground_truth_benchmark.sweeps.hplantTOC_scan_um1.fragment_width_px.median--> | +0.028<!--m:ground_truth_benchmark.sweeps.hplantTOC_scan_um1.height_error_nm.median--> | −0.26<!--m:ground_truth_benchmark.sweeps.hplantTOC_scan_um1.width_error_nm.median--> | +0.5<!--m:ground_truth_benchmark.sweeps.hplantTOC_scan_um1.length_error_nm.end+end.median--> | 2<!--m:ground_truth_benchmark.sweeps.hplantTOC_scan_um1.kink_recall.below_150[0]--> / 2<!--m:ground_truth_benchmark.sweeps.hplantTOC_scan_um1.kink_recall.below_150[1]--> | +1.0<!--m:ground_truth_benchmark.sweeps.hplantTOC_scan_um1.kink_angle_error_deg.median--> | 2.40<!--m:ground_truth_benchmark.sweeps.hplantTOC_scan_um1.false_fragments_per_um2.elsewhere--> |
| 走査範囲 (µm) | 2<!--n:sweep level-->（基準） | 0.79<!--m:ground_truth_benchmark.sweeps.hplantTOC_scan_um2.covered_fraction--> | 4.25<!--m:ground_truth_benchmark.sweeps.hplantTOC_scan_um2.fragment_width_px.median--> | +0.013<!--m:ground_truth_benchmark.sweeps.hplantTOC_scan_um2.height_error_nm.median--> | −0.66<!--m:ground_truth_benchmark.sweeps.hplantTOC_scan_um2.width_error_nm.median--> | +0.2<!--m:ground_truth_benchmark.sweeps.hplantTOC_scan_um2.length_error_nm.end+end.median--> | 10<!--m:ground_truth_benchmark.sweeps.hplantTOC_scan_um2.kink_recall.below_150[0]--> / 10<!--m:ground_truth_benchmark.sweeps.hplantTOC_scan_um2.kink_recall.below_150[1]--> | +2.4<!--m:ground_truth_benchmark.sweeps.hplantTOC_scan_um2.kink_angle_error_deg.median--> | 0.80<!--m:ground_truth_benchmark.sweeps.hplantTOC_scan_um2.false_fragments_per_um2.elsewhere--> |
| 走査範囲 (µm) | 4<!--n:sweep level--> | 0.86<!--m:ground_truth_benchmark.sweeps.hplantTOC_scan_um4.covered_fraction--> | 2.00<!--m:ground_truth_benchmark.sweeps.hplantTOC_scan_um4.fragment_width_px.median--> | −0.011<!--m:ground_truth_benchmark.sweeps.hplantTOC_scan_um4.height_error_nm.median--> | −0.86<!--m:ground_truth_benchmark.sweeps.hplantTOC_scan_um4.width_error_nm.median--> | −1.3<!--m:ground_truth_benchmark.sweeps.hplantTOC_scan_um4.length_error_nm.end+end.median--> | 41<!--m:ground_truth_benchmark.sweeps.hplantTOC_scan_um4.kink_recall.below_150[0]--> / 48<!--m:ground_truth_benchmark.sweeps.hplantTOC_scan_um4.kink_recall.below_150[1]--> | +5.6<!--m:ground_truth_benchmark.sweeps.hplantTOC_scan_um4.kink_angle_error_deg.median--> | 0.21<!--m:ground_truth_benchmark.sweeps.hplantTOC_scan_um4.false_fragments_per_um2.elsewhere--> |
| 走査範囲 (µm) | 8<!--n:sweep level--> | 0.19<!--m:ground_truth_benchmark.sweeps.hplantTOC_scan_um8.covered_fraction--> | 2.00<!--m:ground_truth_benchmark.sweeps.hplantTOC_scan_um8.fragment_width_px.median--> | −0.131<!--m:ground_truth_benchmark.sweeps.hplantTOC_scan_um8.height_error_nm.median--> | +5.95<!--m:ground_truth_benchmark.sweeps.hplantTOC_scan_um8.width_error_nm.median--> | −706.5<!--m:ground_truth_benchmark.sweeps.hplantTOC_scan_um8.length_error_nm.end+end.median--> | 17<!--m:ground_truth_benchmark.sweeps.hplantTOC_scan_um8.kink_recall.below_150[0]--> / 32<!--m:ground_truth_benchmark.sweeps.hplantTOC_scan_um8.kink_recall.below_150[1]--> | +7.7<!--m:ground_truth_benchmark.sweeps.hplantTOC_scan_um8.kink_angle_error_deg.median--> | 0.00<!--m:ground_truth_benchmark.sweeps.hplantTOC_scan_um8.false_fragments_per_um2.elsewhere--> |
| 白色ノイズ（条件の値の倍数） | 0.5<!--n:sweep level--> | 0.75<!--m:ground_truth_benchmark.sweeps.hplantTOC_white_noise_scale0.5.covered_fraction--> | 4.25<!--m:ground_truth_benchmark.sweeps.hplantTOC_white_noise_scale0.5.fragment_width_px.median--> | +0.011<!--m:ground_truth_benchmark.sweeps.hplantTOC_white_noise_scale0.5.height_error_nm.median--> | −0.63<!--m:ground_truth_benchmark.sweeps.hplantTOC_white_noise_scale0.5.width_error_nm.median--> | −0.0<!--m:ground_truth_benchmark.sweeps.hplantTOC_white_noise_scale0.5.length_error_nm.end+end.median--> | 7<!--m:ground_truth_benchmark.sweeps.hplantTOC_white_noise_scale0.5.kink_recall.below_150[0]--> / 7<!--m:ground_truth_benchmark.sweeps.hplantTOC_white_noise_scale0.5.kink_recall.below_150[1]--> | +3.1<!--m:ground_truth_benchmark.sweeps.hplantTOC_white_noise_scale0.5.kink_angle_error_deg.median--> | 1.10<!--m:ground_truth_benchmark.sweeps.hplantTOC_white_noise_scale0.5.false_fragments_per_um2.elsewhere--> |
| 白色ノイズ（条件の値の倍数） | 1<!--n:sweep level-->（基準） | 0.79<!--m:ground_truth_benchmark.sweeps.hplantTOC_white_noise_scale1.covered_fraction--> | 4.25<!--m:ground_truth_benchmark.sweeps.hplantTOC_white_noise_scale1.fragment_width_px.median--> | +0.013<!--m:ground_truth_benchmark.sweeps.hplantTOC_white_noise_scale1.height_error_nm.median--> | −0.66<!--m:ground_truth_benchmark.sweeps.hplantTOC_white_noise_scale1.width_error_nm.median--> | +0.2<!--m:ground_truth_benchmark.sweeps.hplantTOC_white_noise_scale1.length_error_nm.end+end.median--> | 10<!--m:ground_truth_benchmark.sweeps.hplantTOC_white_noise_scale1.kink_recall.below_150[0]--> / 10<!--m:ground_truth_benchmark.sweeps.hplantTOC_white_noise_scale1.kink_recall.below_150[1]--> | +2.4<!--m:ground_truth_benchmark.sweeps.hplantTOC_white_noise_scale1.kink_angle_error_deg.median--> | 0.80<!--m:ground_truth_benchmark.sweeps.hplantTOC_white_noise_scale1.false_fragments_per_um2.elsewhere--> |
| 白色ノイズ（条件の値の倍数） | 2<!--n:sweep level--> | 0.83<!--m:ground_truth_benchmark.sweeps.hplantTOC_white_noise_scale2.covered_fraction--> | 4.25<!--m:ground_truth_benchmark.sweeps.hplantTOC_white_noise_scale2.fragment_width_px.median--> | +0.027<!--m:ground_truth_benchmark.sweeps.hplantTOC_white_noise_scale2.height_error_nm.median--> | −0.63<!--m:ground_truth_benchmark.sweeps.hplantTOC_white_noise_scale2.width_error_nm.median--> | −0.2<!--m:ground_truth_benchmark.sweeps.hplantTOC_white_noise_scale2.length_error_nm.end+end.median--> | 10<!--m:ground_truth_benchmark.sweeps.hplantTOC_white_noise_scale2.kink_recall.below_150[0]--> / 10<!--m:ground_truth_benchmark.sweeps.hplantTOC_white_noise_scale2.kink_recall.below_150[1]--> | +1.8<!--m:ground_truth_benchmark.sweeps.hplantTOC_white_noise_scale2.kink_angle_error_deg.median--> | 0.70<!--m:ground_truth_benchmark.sweeps.hplantTOC_white_noise_scale2.false_fragments_per_um2.elsewhere--> |
| 白色ノイズ（条件の値の倍数） | 4<!--n:sweep level--> | 0.97<!--m:ground_truth_benchmark.sweeps.hplantTOC_white_noise_scale4.covered_fraction--> | 4.25<!--m:ground_truth_benchmark.sweeps.hplantTOC_white_noise_scale4.fragment_width_px.median--> | +0.062<!--m:ground_truth_benchmark.sweeps.hplantTOC_white_noise_scale4.height_error_nm.median--> | −0.61<!--m:ground_truth_benchmark.sweeps.hplantTOC_white_noise_scale4.width_error_nm.median--> | +1.6<!--m:ground_truth_benchmark.sweeps.hplantTOC_white_noise_scale4.length_error_nm.end+end.median--> | 10<!--m:ground_truth_benchmark.sweeps.hplantTOC_white_noise_scale4.kink_recall.below_150[0]--> / 10<!--m:ground_truth_benchmark.sweeps.hplantTOC_white_noise_scale4.kink_recall.below_150[1]--> | +2.4<!--m:ground_truth_benchmark.sweeps.hplantTOC_white_noise_scale4.kink_angle_error_deg.median--> | 1.10<!--m:ground_truth_benchmark.sweeps.hplantTOC_white_noise_scale4.false_fragments_per_um2.elsewhere--> |
| 粗さ（条件の値の倍数） | 0<!--n:sweep level--> | 0.65<!--m:ground_truth_benchmark.sweeps.hplantTOC_roughness_scale0.covered_fraction--> | 4.50<!--m:ground_truth_benchmark.sweeps.hplantTOC_roughness_scale0.fragment_width_px.median--> | +0.010<!--m:ground_truth_benchmark.sweeps.hplantTOC_roughness_scale0.height_error_nm.median--> | −0.68<!--m:ground_truth_benchmark.sweeps.hplantTOC_roughness_scale0.width_error_nm.median--> | −0.0<!--m:ground_truth_benchmark.sweeps.hplantTOC_roughness_scale0.length_error_nm.end+end.median--> | 6<!--m:ground_truth_benchmark.sweeps.hplantTOC_roughness_scale0.kink_recall.below_150[0]--> / 6<!--m:ground_truth_benchmark.sweeps.hplantTOC_roughness_scale0.kink_recall.below_150[1]--> | +2.6<!--m:ground_truth_benchmark.sweeps.hplantTOC_roughness_scale0.kink_angle_error_deg.median--> | 0.35<!--m:ground_truth_benchmark.sweeps.hplantTOC_roughness_scale0.false_fragments_per_um2.elsewhere--> |
| 粗さ（条件の値の倍数） | 1<!--n:sweep level-->（基準） | 0.79<!--m:ground_truth_benchmark.sweeps.hplantTOC_roughness_scale1.covered_fraction--> | 4.25<!--m:ground_truth_benchmark.sweeps.hplantTOC_roughness_scale1.fragment_width_px.median--> | +0.013<!--m:ground_truth_benchmark.sweeps.hplantTOC_roughness_scale1.height_error_nm.median--> | −0.66<!--m:ground_truth_benchmark.sweeps.hplantTOC_roughness_scale1.width_error_nm.median--> | +0.2<!--m:ground_truth_benchmark.sweeps.hplantTOC_roughness_scale1.length_error_nm.end+end.median--> | 10<!--m:ground_truth_benchmark.sweeps.hplantTOC_roughness_scale1.kink_recall.below_150[0]--> / 10<!--m:ground_truth_benchmark.sweeps.hplantTOC_roughness_scale1.kink_recall.below_150[1]--> | +2.4<!--m:ground_truth_benchmark.sweeps.hplantTOC_roughness_scale1.kink_angle_error_deg.median--> | 0.80<!--m:ground_truth_benchmark.sweeps.hplantTOC_roughness_scale1.false_fragments_per_um2.elsewhere--> |
| 粗さ（条件の値の倍数） | 2<!--n:sweep level--> | 0.87<!--m:ground_truth_benchmark.sweeps.hplantTOC_roughness_scale2.covered_fraction--> | 4.25<!--m:ground_truth_benchmark.sweeps.hplantTOC_roughness_scale2.fragment_width_px.median--> | +0.025<!--m:ground_truth_benchmark.sweeps.hplantTOC_roughness_scale2.height_error_nm.median--> | −0.55<!--m:ground_truth_benchmark.sweeps.hplantTOC_roughness_scale2.width_error_nm.median--> | −0.1<!--m:ground_truth_benchmark.sweeps.hplantTOC_roughness_scale2.length_error_nm.end+end.median--> | 10<!--m:ground_truth_benchmark.sweeps.hplantTOC_roughness_scale2.kink_recall.below_150[0]--> / 10<!--m:ground_truth_benchmark.sweeps.hplantTOC_roughness_scale2.kink_recall.below_150[1]--> | +2.9<!--m:ground_truth_benchmark.sweeps.hplantTOC_roughness_scale2.kink_angle_error_deg.median--> | 1.00<!--m:ground_truth_benchmark.sweeps.hplantTOC_roughness_scale2.false_fragments_per_um2.elsewhere--> |
| お椀形の曲がり（条件の値の倍数） | 0<!--n:sweep level--> | 0.79<!--m:ground_truth_benchmark.sweeps.hplantTOC_bowl_scale0.covered_fraction--> | 4.25<!--m:ground_truth_benchmark.sweeps.hplantTOC_bowl_scale0.fragment_width_px.median--> | +0.012<!--m:ground_truth_benchmark.sweeps.hplantTOC_bowl_scale0.height_error_nm.median--> | −0.66<!--m:ground_truth_benchmark.sweeps.hplantTOC_bowl_scale0.width_error_nm.median--> | +0.3<!--m:ground_truth_benchmark.sweeps.hplantTOC_bowl_scale0.length_error_nm.end+end.median--> | 10<!--m:ground_truth_benchmark.sweeps.hplantTOC_bowl_scale0.kink_recall.below_150[0]--> / 10<!--m:ground_truth_benchmark.sweeps.hplantTOC_bowl_scale0.kink_recall.below_150[1]--> | +2.5<!--m:ground_truth_benchmark.sweeps.hplantTOC_bowl_scale0.kink_angle_error_deg.median--> | 0.80<!--m:ground_truth_benchmark.sweeps.hplantTOC_bowl_scale0.false_fragments_per_um2.elsewhere--> |
| お椀形の曲がり（条件の値の倍数） | 1<!--n:sweep level-->（基準） | 0.79<!--m:ground_truth_benchmark.sweeps.hplantTOC_bowl_scale1.covered_fraction--> | 4.25<!--m:ground_truth_benchmark.sweeps.hplantTOC_bowl_scale1.fragment_width_px.median--> | +0.013<!--m:ground_truth_benchmark.sweeps.hplantTOC_bowl_scale1.height_error_nm.median--> | −0.66<!--m:ground_truth_benchmark.sweeps.hplantTOC_bowl_scale1.width_error_nm.median--> | +0.2<!--m:ground_truth_benchmark.sweeps.hplantTOC_bowl_scale1.length_error_nm.end+end.median--> | 10<!--m:ground_truth_benchmark.sweeps.hplantTOC_bowl_scale1.kink_recall.below_150[0]--> / 10<!--m:ground_truth_benchmark.sweeps.hplantTOC_bowl_scale1.kink_recall.below_150[1]--> | +2.4<!--m:ground_truth_benchmark.sweeps.hplantTOC_bowl_scale1.kink_angle_error_deg.median--> | 0.80<!--m:ground_truth_benchmark.sweeps.hplantTOC_bowl_scale1.false_fragments_per_um2.elsewhere--> |
| お椀形の曲がり（条件の値の倍数） | 4<!--n:sweep level--> | 0.79<!--m:ground_truth_benchmark.sweeps.hplantTOC_bowl_scale4.covered_fraction--> | 4.25<!--m:ground_truth_benchmark.sweeps.hplantTOC_bowl_scale4.fragment_width_px.median--> | +0.012<!--m:ground_truth_benchmark.sweeps.hplantTOC_bowl_scale4.height_error_nm.median--> | −0.63<!--m:ground_truth_benchmark.sweeps.hplantTOC_bowl_scale4.width_error_nm.median--> | +0.2<!--m:ground_truth_benchmark.sweeps.hplantTOC_bowl_scale4.length_error_nm.end+end.median--> | 10<!--m:ground_truth_benchmark.sweeps.hplantTOC_bowl_scale4.kink_recall.below_150[0]--> / 10<!--m:ground_truth_benchmark.sweeps.hplantTOC_bowl_scale4.kink_recall.below_150[1]--> | +2.4<!--m:ground_truth_benchmark.sweeps.hplantTOC_bowl_scale4.kink_angle_error_deg.median--> | 0.75<!--m:ground_truth_benchmark.sweeps.hplantTOC_bowl_scale4.false_fragments_per_um2.elsewhere--> |
| 面積あたりの繊維長（条件の値の倍数） | 0.5<!--n:sweep level--> | 0.71<!--m:ground_truth_benchmark.sweeps.hplantTOC_fiber_density_scale0.5.covered_fraction--> | 4.25<!--m:ground_truth_benchmark.sweeps.hplantTOC_fiber_density_scale0.5.fragment_width_px.median--> | +0.014<!--m:ground_truth_benchmark.sweeps.hplantTOC_fiber_density_scale0.5.height_error_nm.median--> | −0.61<!--m:ground_truth_benchmark.sweeps.hplantTOC_fiber_density_scale0.5.width_error_nm.median--> | −0.3<!--m:ground_truth_benchmark.sweeps.hplantTOC_fiber_density_scale0.5.length_error_nm.end+end.median--> | 5<!--m:ground_truth_benchmark.sweeps.hplantTOC_fiber_density_scale0.5.kink_recall.below_150[0]--> / 5<!--m:ground_truth_benchmark.sweeps.hplantTOC_fiber_density_scale0.5.kink_recall.below_150[1]--> | +2.9<!--m:ground_truth_benchmark.sweeps.hplantTOC_fiber_density_scale0.5.kink_angle_error_deg.median--> | 0.75<!--m:ground_truth_benchmark.sweeps.hplantTOC_fiber_density_scale0.5.false_fragments_per_um2.elsewhere--> |
| 面積あたりの繊維長（条件の値の倍数） | 1<!--n:sweep level-->（基準） | 0.79<!--m:ground_truth_benchmark.sweeps.hplantTOC_fiber_density_scale1.covered_fraction--> | 4.25<!--m:ground_truth_benchmark.sweeps.hplantTOC_fiber_density_scale1.fragment_width_px.median--> | +0.013<!--m:ground_truth_benchmark.sweeps.hplantTOC_fiber_density_scale1.height_error_nm.median--> | −0.66<!--m:ground_truth_benchmark.sweeps.hplantTOC_fiber_density_scale1.width_error_nm.median--> | +0.2<!--m:ground_truth_benchmark.sweeps.hplantTOC_fiber_density_scale1.length_error_nm.end+end.median--> | 10<!--m:ground_truth_benchmark.sweeps.hplantTOC_fiber_density_scale1.kink_recall.below_150[0]--> / 10<!--m:ground_truth_benchmark.sweeps.hplantTOC_fiber_density_scale1.kink_recall.below_150[1]--> | +2.4<!--m:ground_truth_benchmark.sweeps.hplantTOC_fiber_density_scale1.kink_angle_error_deg.median--> | 0.80<!--m:ground_truth_benchmark.sweeps.hplantTOC_fiber_density_scale1.false_fragments_per_um2.elsewhere--> |
| 面積あたりの繊維長（条件の値の倍数） | 2<!--n:sweep level--> | 0.83<!--m:ground_truth_benchmark.sweeps.hplantTOC_fiber_density_scale2.covered_fraction--> | 4.25<!--m:ground_truth_benchmark.sweeps.hplantTOC_fiber_density_scale2.fragment_width_px.median--> | +0.014<!--m:ground_truth_benchmark.sweeps.hplantTOC_fiber_density_scale2.height_error_nm.median--> | −0.61<!--m:ground_truth_benchmark.sweeps.hplantTOC_fiber_density_scale2.width_error_nm.median--> | +0.2<!--m:ground_truth_benchmark.sweeps.hplantTOC_fiber_density_scale2.length_error_nm.end+end.median--> | 13<!--m:ground_truth_benchmark.sweeps.hplantTOC_fiber_density_scale2.kink_recall.below_150[0]--> / 13<!--m:ground_truth_benchmark.sweeps.hplantTOC_fiber_density_scale2.kink_recall.below_150[1]--> | +3.1<!--m:ground_truth_benchmark.sweeps.hplantTOC_fiber_density_scale2.kink_angle_error_deg.median--> | 0.95<!--m:ground_truth_benchmark.sweeps.hplantTOC_fiber_density_scale2.false_fragments_per_um2.elsewhere--> |
| 面積あたりの繊維長（条件の値の倍数） | 4<!--n:sweep level--> | 0.88<!--m:ground_truth_benchmark.sweeps.hplantTOC_fiber_density_scale4.covered_fraction--> | 4.25<!--m:ground_truth_benchmark.sweeps.hplantTOC_fiber_density_scale4.fragment_width_px.median--> | +0.015<!--m:ground_truth_benchmark.sweeps.hplantTOC_fiber_density_scale4.height_error_nm.median--> | −0.61<!--m:ground_truth_benchmark.sweeps.hplantTOC_fiber_density_scale4.width_error_nm.median--> | −0.2<!--m:ground_truth_benchmark.sweeps.hplantTOC_fiber_density_scale4.length_error_nm.end+end.median--> | 25<!--m:ground_truth_benchmark.sweeps.hplantTOC_fiber_density_scale4.kink_recall.below_150[0]--> / 25<!--m:ground_truth_benchmark.sweeps.hplantTOC_fiber_density_scale4.kink_recall.below_150[1]--> | +3.5<!--m:ground_truth_benchmark.sweeps.hplantTOC_fiber_density_scale4.kink_angle_error_deg.median--> | 1.55<!--m:ground_truth_benchmark.sweeps.hplantTOC_fiber_density_scale4.false_fragments_per_um2.elsewhere--> |
| 面積あたりの粒子数（条件の値の倍数） | 0<!--n:sweep level--> | 0.79<!--m:ground_truth_benchmark.sweeps.hplantTOC_particle_density_scale0.covered_fraction--> | 4.25<!--m:ground_truth_benchmark.sweeps.hplantTOC_particle_density_scale0.fragment_width_px.median--> | +0.015<!--m:ground_truth_benchmark.sweeps.hplantTOC_particle_density_scale0.height_error_nm.median--> | −0.66<!--m:ground_truth_benchmark.sweeps.hplantTOC_particle_density_scale0.width_error_nm.median--> | +0.2<!--m:ground_truth_benchmark.sweeps.hplantTOC_particle_density_scale0.length_error_nm.end+end.median--> | 10<!--m:ground_truth_benchmark.sweeps.hplantTOC_particle_density_scale0.kink_recall.below_150[0]--> / 10<!--m:ground_truth_benchmark.sweeps.hplantTOC_particle_density_scale0.kink_recall.below_150[1]--> | +2.4<!--m:ground_truth_benchmark.sweeps.hplantTOC_particle_density_scale0.kink_angle_error_deg.median--> | 0.85<!--m:ground_truth_benchmark.sweeps.hplantTOC_particle_density_scale0.false_fragments_per_um2.elsewhere--> |
| 面積あたりの粒子数（条件の値の倍数） | 1<!--n:sweep level-->（基準） | 0.79<!--m:ground_truth_benchmark.sweeps.hplantTOC_particle_density_scale1.covered_fraction--> | 4.25<!--m:ground_truth_benchmark.sweeps.hplantTOC_particle_density_scale1.fragment_width_px.median--> | +0.013<!--m:ground_truth_benchmark.sweeps.hplantTOC_particle_density_scale1.height_error_nm.median--> | −0.66<!--m:ground_truth_benchmark.sweeps.hplantTOC_particle_density_scale1.width_error_nm.median--> | +0.2<!--m:ground_truth_benchmark.sweeps.hplantTOC_particle_density_scale1.length_error_nm.end+end.median--> | 10<!--m:ground_truth_benchmark.sweeps.hplantTOC_particle_density_scale1.kink_recall.below_150[0]--> / 10<!--m:ground_truth_benchmark.sweeps.hplantTOC_particle_density_scale1.kink_recall.below_150[1]--> | +2.4<!--m:ground_truth_benchmark.sweeps.hplantTOC_particle_density_scale1.kink_angle_error_deg.median--> | 0.80<!--m:ground_truth_benchmark.sweeps.hplantTOC_particle_density_scale1.false_fragments_per_um2.elsewhere--> |
| 面積あたりの粒子数（条件の値の倍数） | 3<!--n:sweep level--> | 0.79<!--m:ground_truth_benchmark.sweeps.hplantTOC_particle_density_scale3.covered_fraction--> | 4.25<!--m:ground_truth_benchmark.sweeps.hplantTOC_particle_density_scale3.fragment_width_px.median--> | +0.012<!--m:ground_truth_benchmark.sweeps.hplantTOC_particle_density_scale3.height_error_nm.median--> | −0.66<!--m:ground_truth_benchmark.sweeps.hplantTOC_particle_density_scale3.width_error_nm.median--> | +0.2<!--m:ground_truth_benchmark.sweeps.hplantTOC_particle_density_scale3.length_error_nm.end+end.median--> | 10<!--m:ground_truth_benchmark.sweeps.hplantTOC_particle_density_scale3.kink_recall.below_150[0]--> / 10<!--m:ground_truth_benchmark.sweeps.hplantTOC_particle_density_scale3.kink_recall.below_150[1]--> | +2.4<!--m:ground_truth_benchmark.sweeps.hplantTOC_particle_density_scale3.kink_angle_error_deg.median--> | 0.45<!--m:ground_truth_benchmark.sweeps.hplantTOC_particle_density_scale3.false_fragments_per_um2.elsewhere--> |
| グリッチの帯の数 | 0<!--n:sweep level--> | 0.77<!--m:ground_truth_benchmark.sweeps.hplantTOC_glitch_bands0.covered_fraction--> | 4.50<!--m:ground_truth_benchmark.sweeps.hplantTOC_glitch_bands0.fragment_width_px.median--> | +0.013<!--m:ground_truth_benchmark.sweeps.hplantTOC_glitch_bands0.height_error_nm.median--> | −0.68<!--m:ground_truth_benchmark.sweeps.hplantTOC_glitch_bands0.width_error_nm.median--> | +0.2<!--m:ground_truth_benchmark.sweeps.hplantTOC_glitch_bands0.length_error_nm.end+end.median--> | 10<!--m:ground_truth_benchmark.sweeps.hplantTOC_glitch_bands0.kink_recall.below_150[0]--> / 10<!--m:ground_truth_benchmark.sweeps.hplantTOC_glitch_bands0.kink_recall.below_150[1]--> | +2.4<!--m:ground_truth_benchmark.sweeps.hplantTOC_glitch_bands0.kink_angle_error_deg.median--> | 0.00<!--m:ground_truth_benchmark.sweeps.hplantTOC_glitch_bands0.false_fragments_per_um2.elsewhere--> |
| グリッチの帯の数 | 1<!--n:sweep level-->（基準） | 0.79<!--m:ground_truth_benchmark.sweeps.hplantTOC_glitch_bands1.covered_fraction--> | 4.25<!--m:ground_truth_benchmark.sweeps.hplantTOC_glitch_bands1.fragment_width_px.median--> | +0.013<!--m:ground_truth_benchmark.sweeps.hplantTOC_glitch_bands1.height_error_nm.median--> | −0.66<!--m:ground_truth_benchmark.sweeps.hplantTOC_glitch_bands1.width_error_nm.median--> | +0.2<!--m:ground_truth_benchmark.sweeps.hplantTOC_glitch_bands1.length_error_nm.end+end.median--> | 10<!--m:ground_truth_benchmark.sweeps.hplantTOC_glitch_bands1.kink_recall.below_150[0]--> / 10<!--m:ground_truth_benchmark.sweeps.hplantTOC_glitch_bands1.kink_recall.below_150[1]--> | +2.4<!--m:ground_truth_benchmark.sweeps.hplantTOC_glitch_bands1.kink_angle_error_deg.median--> | 0.80<!--m:ground_truth_benchmark.sweeps.hplantTOC_glitch_bands1.false_fragments_per_um2.elsewhere--> |
| グリッチの帯の数 | 4<!--n:sweep level--> | 0.87<!--m:ground_truth_benchmark.sweeps.hplantTOC_glitch_bands4.covered_fraction--> | 4.25<!--m:ground_truth_benchmark.sweeps.hplantTOC_glitch_bands4.fragment_width_px.median--> | +0.013<!--m:ground_truth_benchmark.sweeps.hplantTOC_glitch_bands4.height_error_nm.median--> | −0.63<!--m:ground_truth_benchmark.sweeps.hplantTOC_glitch_bands4.width_error_nm.median--> | −1.3<!--m:ground_truth_benchmark.sweeps.hplantTOC_glitch_bands4.length_error_nm.end+end.median--> | 10<!--m:ground_truth_benchmark.sweeps.hplantTOC_glitch_bands4.kink_recall.below_150[0]--> / 10<!--m:ground_truth_benchmark.sweeps.hplantTOC_glitch_bands4.kink_recall.below_150[1]--> | +2.4<!--m:ground_truth_benchmark.sweeps.hplantTOC_glitch_bands4.kink_angle_error_deg.median--> | 2.96<!--m:ground_truth_benchmark.sweeps.hplantTOC_glitch_bands4.false_fragments_per_um2.elsewhere--> |

- 断面と先端半径の水準のうち、断片の見かけ幅が高等植物のスキャンの値（7.625<!--m:bundled_scene_stats.hplantTOC.width.analysis_px--> px）に
  届いたのは、幅が厚さの 6<!--n:sweep level--> 倍の断面（8.25<!--m:ground_truth_benchmark.sweeps.hplantTOC_section-rect6.fragment_width_px.median--> px）か、先端半径 40<!--n:sweep level--> nm（9.25<!--m:ground_truth_benchmark.sweeps.hplantTOC_tip_radius_nm40.fragment_width_px.median--> px）のとき
  だけであった。20<!--n:sweep level--> nm では 6.75<!--m:ground_truth_benchmark.sweeps.hplantTOC_tip_radius_nm20.fragment_width_px.median--> px であった。試したどの断面と先端半径でも、内角 150<!--c:afm_nanofiber_analyzer/pipeline.py::ProcParams.kinkangle_deg-->° 未満で評価できたキンクは
  すべて見つかった。
- 幅が厚さの 2<!--n:design value--> 倍で、回転につれて繊維に沿った高さが変わるねじれた断面では、
  半回転の長さ 300<!--n:sweep level--> nm で覆われた長さが 0.99<!--m:ground_truth_benchmark.sweeps.hplantTOC_section-twist2-p300.covered_fraction--> に上がった。
- 走査範囲 4<!--n:sweep level--> µm（画素 3.9<!--x:4000 / 1024--> nm）では、150<!--c:afm_nanofiber_analyzer/pipeline.py::ProcParams.kinkangle_deg-->° 未満のキンク 48<!--m:ground_truth_benchmark.sweeps.hplantTOC_scan_um4.kink_recall.below_150[1]--> 個のうち
  41<!--m:ground_truth_benchmark.sweeps.hplantTOC_scan_um4.kink_recall.below_150[0]--> 個が見つかり、角度の誤差は 5.6<!--m:ground_truth_benchmark.sweeps.hplantTOC_scan_um4.kink_angle_error_deg.median-->° に増えた。走査範囲 8<!--n:sweep level--> µm（画素 7.8<!--x:8000 / 1024--> nm）
  では、断片が覆ったのは真値の長さの 0.19<!--m:ground_truth_benchmark.sweeps.hplantTOC_scan_um8.covered_fraction--> であった。この繊維は、そこでは解析が
  分解できる範囲の外にある。

### 7.7 このベンチマークが示さないこと

- 同梱スキャンの背景には、かすかな短い筋、小さな凸、くぼみ、走査線に沿った筋が
  ある。合成の背景は等方的な相関のある粗さで、その振幅は、解析が補正後にスキャンと
  同じばらつきを残すように決めた。模様はスキャンのものではなく、その上の誤検出は
  実際の背景での誤検出を表さない。
- 粒子は球である。細長い粒子やごみは描いていない。
- 繊維は全長にわたって 1<!--n:count--> つの断面を保ち、断面掃引のねじれの水準を除いてねじれない。
  その半回転の長さに出典は無い。先細りも無く、フィブリルの束でもなく、交差する 2<!--n:count--> 本の
  繊維は変形しない。交差のところの画像は 2<!--n:count--> つの断面の高い方である。
- チュニケートの断面の比と角度には、出典が見つからなかった（§7.1）。
- シーンの設定は解析が実際のスキャンで報告したものなので、解析自身の誤差を含む（§7.3）。
