# GUI04 のファイバー計測

このページは、GUI04（`guis/GUI04_Tracking_fiber.py`）が `.b2z` バンドルを開いた
あとに何を計算するのかを説明する。対象は、各ファイバーを描画し計測する中心線と、
ファイバー一覧・ファイバー詳細ウィンドウ・連結ダイアログに表示されるすべての数値
である。各手順を実行するコードを引用するので、図のキャプションに書いた値を、
それを生んだ計算と照らし合わせて確認できる。

バンドルを書き出す前処理 4 段階（背景補正・二値化・細線化・キンク検出）は
[解析アルゴリズム](algorithms.ja.md) で説明している。このページはその続きから
始まる。キンク規則そのものは同ページの §4.3〜§4.6 で説明しており、ここでは
その使われ方だけを扱う。

## コード片の読み方

各コードブロックの先頭には、出典を示すヘッダがある。

```text
# source: afm_nanofiber_analyzer/measure.py::compute_fiber_stats
```

これは、その行が属するファイルと、関数・メソッド（`Class.method`）・モジュール
定数を表す。1 ファイルの複数の定数をカンマ区切りで並べることもある。`...` だけの
行は省略を表す。コード片ではコメント行と空行を省き、メソッド本体は字下げを外して
示す。コメント付きで読みたい場合は、指定されたシンボルを開けばよい。

これらのコード片が黙って古くなることはない。`scripts/check_gui04_docs.py` が、
各コード片をそれが名指すシンボルと 1 行ずつ照合する。さらに、引用した各シンボルを
コメントと docstring を除いて指紋化している。そのためどれかの計算内容が変わると、
このページを読み直して指紋を更新するまで検査が失敗する（§6）。

## 表記規則

| 量 | 単位 | 備考 |
|---|---|---|
| 中心線の座標 `Fiber.xtrack`、`Fiber.ytrack` | px、ファイバーの外接矩形基準 | 矩形の原点は解析配列上の `Fiber.data[0]`、`Fiber.data[1]`。座標は小数。 |
| スケルトントラックの座標 `Fiber.skeleton_xtrack`、`Fiber.skeleton_ytrack` | px、ファイバーの外接矩形基準 | 整数の画素座標。 |
| 中心線に沿った距離 `Fiber.horizon` | nm | 0 から始まる累積値。 |
| 高さ `Fiber.height` | nm | 背景補正後の高さで、基板が 0 nm。 |
| 見かけ幅 W | 内部では px、表では nm | §2.1 参照。 |
| 曲率 | rad/µm | §3.6 参照。 |
| キンク密度 | 1/µm | §3.9 参照。 |
| 連結の距離 | px | スケルトン画素の間で測る。§5.1 参照。 |

**中心線とスケルトントラック。** このページでは、繊維に沿った 2 種類の座標列を
次の名前で区別し、どちらを指すのかを常に名前で明示する。

- **スケルトントラック**：細線化画像（バンドルの `skeletonized`）で 1 本の繊維を
  なす画素を、端から端へ順に並べた整数座標列。`Fiber.skeleton_xtrack` /
  `Fiber.skeleton_ytrack` に入っており、`fiber.skeleton_track` で取り出す。
  繊維の識別に使い、描画にも計測にも使わない（§1.3）。
- **中心線**：スケルトントラックの 1 点につき 1 点を、解析で選んだ方式
  （`ProcParams.centerline_method`。バンドルに記録される）で置いた座標列。既定の
  方式は、スケルトントラックの各点を高さ断面の半値中点へ移した小数座標列である
  （§2）。他の方式は §2.8 にある。`Fiber.xtrack` / `Fiber.ytrack` に入っており、
  描画とすべての計測はこの上で行う。

形式 1.0 のバンドルでは中心線を置かず、`Fiber.xtrack` / `Fiber.ytrack` に
スケルトントラックそのものが入る（§1.2）。そのため形式 1.0 のバンドルでは、この
ページの「中心線」を「`Fiber.xtrack` / `Fiber.ytrack` に入ったスケルトン
トラック」と読み替える。計算方法が変わる箇所では、その違いを個別に書いている
（§2.7、§3.5）。

**サンプリング間隔（nm/px）。** このページの物理的な長さはすべて、`measure.measure_bundle` が
走査範囲から求めたサンプリング間隔（nm/px）を使う。既定の走査範囲はバンドルに記録されたもの
（`spatial_calibration`）である。GUI04 は代わりに、スケール欄の X・Y 走査範囲を
渡す。Y が空欄なら X を使う。データセットを開くとスケール欄は記録された走査範囲に
なり、バンドルに記録が無ければ入力を求める。その後ユーザーがスケール欄で確定した
スケールは、データセットを開き直すまで使われる。その Y/X の比が記録と異なるとき、
GUI04 は、中心線とキンクは置かれた幾何のまま変わらない（§1.2）ため、長さとキンクが
別の縦横比に基づくことを警告する。解析配列は生スキャンより各軸 1 画素小さいので
（[解析アルゴリズム](algorithms.ja.md) の「全体を通じた表記規則」参照）、割る数は
その軸の画素数に 1 を足したものになる。この割り算は `bundle_schema.pixel_size_nm` が
行う。解析パイプラインも、走査の一部の行だけを解析したときの走査範囲を記録する際にこの
関数を使うため、切り出した画像と画像全体は同じサンプリング間隔（nm/px）で測られる。

```python
# source: afm_nanofiber_analyzer/bundle_schema.py::pixel_size_nm
return float(scan_size_um) * 1000.0 / (int(stored_pixels) + 1)
```

```python
# source: afm_nanofiber_analyzer/measure.py::measure_bundle
data, meta = _load_validated_arrays(
    bundle_path, TRACKING_BUNDLE_KEYS, optional=_TRACKING_OPTIONAL_KEYS,
)
...
height_px, width_px = data["calibrated"].shape
x_size_per_pixel = pixel_size_nm(scale_um, width_px)
y_size_per_pixel = pixel_size_nm(scale_y_um, height_px)
...
fragments = image.fibers_in_image_parallel(
    max_workers=max_workers,
    progress_cb=progress_cb,
)
...
result = curate_fibers(
    image,
    fragments,
    exclude_anchors=exclude_anchors,
    plan=plan,
)
```

`curate_fibers` は、保存済みの除外を追跡済みの断片に適用し、残った断片に保存済み
の連結プランを適用する（§5）。返されるファイバーがファイバー一覧の各行になる。
そのため一覧には、バンドルが保存したキンクとすべてのファイバーが出る。

ファイバー CSV は、各行に、長さを計測した走査範囲（`scale_x_um`、`scale_y_um`、
単位 µm）と `scale_source` を書く。`measure_bundle` は、両方がバンドルに記録された
走査範囲と等しいとき `scale_source` を `recorded` に、それ以外では `entered` にする。
これにより、その長さがバンドルだけから再現できるかをファイル自体が示す。

```python
# source: afm_nanofiber_analyzer/measure.py::measure_bundle
scale_source = (
    SCALE_SOURCE_RECORDED
    if recorded is not None
    and math.isclose(scale_um, recorded[0], rel_tol=1e-9)
    and math.isclose(scale_y_um, recorded[1], rel_tol=1e-9)
    else SCALE_SOURCE_ENTERED
)
```

## 1. バンドルからファイバーへ

### 1.1 追跡した成分 1 つが 1 本のファイバー

`FiberTrackingImage` は前処理の段を再実行しない。バンドルの `calibrated`・
`skeletonized`・`bp`・`ep`・`kp`・`ka` を読み、あれば `up` と `ke` も読む。
スケルトンを各分岐点で切断し、残った連結成分をそれぞれ 1 本のファイバーとする。
これはキンク検出と同じ整理である（[解析アルゴリズム](algorithms.ja.md) §4.1）。
各成分は `_build_fiber` に渡される。

### 1.2 ファイバーを中心線とスケルトントラックのどちらの上に組み立てるか

形式 1.2 のバンドルは、キンクをどの中心線の上で判定したかを記録している
（`bundle_schema.CENTERLINE_KEY`）。GUI04 はその中心線の上にファイバーを組み
立てる。形式 1.1 のバンドルは半値中点線の上で判定しているので、それを使う。形式
1.0 のバンドルはスケルトン画素の上で判定しているので、再解析されるまでは
スケルトントラックのまま扱う。この選択は `bundle_schema.centerline_from_meta` が
バンドルのメタデータから行う。そのため、キンクと、それを描く座標列（中心線または
スケルトントラック）は常に同じ定義から来る。バンドルの中心線が既定でない場合、
GUI04 はその名前をログに出す。数値がどの中心線に沿って測られたかは、画面の他の
どこにも示されないためである。形式 1.3 以降のバンドルは中心線も実空間の幾何で置かれて
いる（§2）。そのため GUI04 は、スケール欄に入力された値ではなく、バンドルに記録
された走査範囲の画素の縦横比（`bundle_schema.pixel_aspect_from_meta`）で置き直す。
それより古いバンドルは、判定されたときと同じ画素座標の幾何で置く。同様に、形式 1.4
のバンドルは見かけ幅 W（§2.1）を、各断面の基準と、スケルトン点から坂を上って最初に
着く極大との中間のレベルで読み、
形式 1.1〜1.3 のバンドルは断面全体の最大値との中間で読んでいる。GUI04 は、バンドルの
形式が幅を読む極大（`bundle_schema.width_peak_from_meta`）で中心線を置く。形式 1.5 の
バンドルは W を、繊維に合わせて広がる断面の範囲で読んでおり（§2.1）、それより古い
バンドルは固定の ±12 px で読んでいる。GUI04 はバンドルの形式と同じ読み方で読む
（`bundle_schema.width_range_adaptive_from_meta`）。形式 1.7 のバンドルは各断面を
スケルトン点について対称に標本化し、繊維を追跡した向きに依存しない §2.3 の規則で
上っており、それより古いバンドルは断面の一方の側を優先する規則で上っている。GUI04 は
バンドルの規則で中心線を置く（`bundle_schema.symmetric_section_from_meta`）。

```python
# source: afm_nanofiber_analyzer/fiber_tracking_image.py::_build_fiber
y0, x0 = max(int(y) - 1, 0), max(int(x) - 1, 0)
sub_label = label_image[y0: y + h + 1, x0: x + w + 1]
target_image = (sub_label == label).astype(np.uint8)
xtrack_local, ytrack_local = imp_tools.tracking(target_image)
xtrack_prcimg = xtrack_local + x0
ytrack_prcimg = ytrack_local + y0
fiber_image = cal[y: y + h, x: x + w].copy()
if is_placed_line(centerline):
    placed = place_centerline(
        cal, xtrack_prcimg, ytrack_prcimg, branch_points,
        method=centerline, aspect=pixel_aspect, width_peak=width_peak,
        width_adaptive=width_adaptive, symmetric_section=symmetric_section,
    )
    xtrack = placed.x - x
    ytrack = placed.y - y
    if is_pixel_chain_line(centerline):
        horizon = imp_tools.convert_track_to_distance(
            xtrack, ytrack, size_per_pixel, y_size_per_pixel,
        )
    else:
        horizon = polyline_distance(
            xtrack, ytrack, size_per_pixel, y_size_per_pixel,
        )
    height = placed.crest
    skeleton_xtrack = xtrack_prcimg - x
    skeleton_ytrack = ytrack_prcimg - y
    width_px = placed.width_px
    width_measured = placed.width_measured
    line_reliable = placed.reliable
else:
    xtrack = xtrack_prcimg - x
    ytrack = ytrack_prcimg - y
    horizon = imp_tools.convert_track_to_distance(
        xtrack, ytrack, size_per_pixel, y_size_per_pixel,
    )
    height = cal[ytrack_prcimg, xtrack_prcimg]
...
for i, (px, py) in enumerate(zip(xtrack_prcimg.tolist(), ytrack_prcimg.tolist())):
    if (px, py) in kink_set:
        kink_indices.append(i)
    if (px, py) in dp_set:
        decomposed_point_indices.append(i)
    if (px, py) in ep_set:
        ep_indices.append(i)
    if (px, py) in unjudged:
        unjudged_indices.append(i)
```

`imp_tools.tracking` は成分を一方の端からもう一方の端まで辿り、画素を順番に返す。
追跡は成分の外接矩形（`x`, `y`, `w`, `h`）を 1 画素広げて画像の範囲で切った領域で
行い、返った座標に領域の左上（`x0`, `y0`）を足して、画像全体の座標
`xtrack_prcimg` / `ytrack_prcimg` に戻す。
中心線はスケルトン画素 1 つにつきちょうど 1 点を持つので、添字 `i` は中心線と
スケルトントラックで同じ場所を指す。そのため、バンドルにスケルトン画素として保存された
キンク・端点・未判定の折れを、スケルトン座標で照合したうえで、中心線上の同じ添字に
描ける。

### 1.3 識別と幾何を分けて持つ

ファイバーは、添字の揃った中心線とスケルトントラックの両方を持つ。
`Fiber.xtrack` / `Fiber.ytrack` は描画し計測する中心線である。
`Fiber.skeleton_xtrack` / `Fiber.skeleton_ytrack` は中心線の元になった
スケルトントラックで、`fiber.skeleton_track` で取り出す。ファイバーを
**識別する**処理はすべてスケルトン画素を読む。除外と連結のアンカー、連結の探索
（§5.1）、分岐点と画像端の判定がそうである。スケルトンが変わるのは画像を再解析
したときだけである。一方、中心線はその推定方法が変わるたびに動くので、中心線で識別すると
保存済みのサイドカーが対応を失ってしまう。

## 2. 中心線

スケルトンは二値化マスクの medial axis である。マスク境界はしきい値の等高線
なので、背景の残差や近くの物体によって位置がずれる。さらに 8 連結の画素鎖が
階段状のずれを加える。半値中点線は、代わりに各スケルトン点を繊維自身の高さ断面の
上に置く。この定義の考え方は [解析アルゴリズム](algorithms.ja.md) §4.2 に、
これを選んだ理由と合成スキャンでの精度は [個別データでの評価](validation.ja.md)
§4.2 にある。この節ではコードを順に追う。

`centerline.place_centerline` は幅を測ってから中心線を置く。

```python
# source: afm_nanofiber_analyzer/centerline.py::place_centerline
width, measured = measure_apparent_width(
    height, x, y, return_measured=True, aspect=aspect, peak=width_peak,
    adaptive_range=width_adaptive, symmetric_section=symmetric_section)
lx, ly, reliable, crest = _refine(
    height, x, y, width, branch_points, method, aspect, symmetric_section)
return CenterlineResult(lx, ly, float(width), bool(measured), reliable, crest)
```

`aspect`（`bundle_schema.pixel_aspect`）は Y のサンプリング間隔（nm/px） ÷ X のサンプリング間隔（nm/px）である。
どちらの関数も、向きや距離を計算する前にすべての Y 座標にこれを掛け、高さ画像を
画素の行で読むところではまた割り戻す。そのため X と Y のサンプリング間隔（nm/px）が違う走査でも、
法線は試料上で繊維に垂直になる。以下の長さは W も含めてすべて X 画素単位である。
正方画素では `aspect` は 1 で、何も変わらない。

§2.1〜§2.7 は既定の方式 `half_max_025w` に沿って説明する。他の方式は位置の推定量
以外をすべて共有しており、§2.8 で説明する。

中心線を置くときの長さはすべて見かけ幅 W の倍数である。したがって、この手順は
どのサンプリング間隔（nm/px）でも同じ意味を持つ。

```python
# source: afm_nanofiber_analyzer/centerline.py::_WIDTH_SEARCH_PX, _WIDTH_STEP_PX, _WIDTH_RANGE_MIN_WIDTHS, _WIDTH_RANGE_WIDTHS, _WIDTH_SEARCH_MAX_PX, _WIDTH_SECOND_CREST_FRAC, _WIDTH_TANGENT_HALF, FALLBACK_WIDTH_PX, _MIN_WIDTH_PX, _CREST_WINDOW_WIDTHS, _FRAME_SIGMA_WIDTHS, _CREST_REACH_WIDTHS, _HALF_MAX_REACH_WIDTHS, _MAX_SECTION_WIDTHS, _OFFSET_SMOOTH_WIDTHS, _JUNCTION_WIDTHS, _MIN_CREST_AMPLITUDE_FRAC
_WIDTH_SEARCH_PX = 12.0
_WIDTH_STEP_PX = 0.25
_WIDTH_RANGE_MIN_WIDTHS = 1.25
_WIDTH_RANGE_WIDTHS = 2.0
_WIDTH_SEARCH_MAX_PX = 96.0
_WIDTH_SECOND_CREST_FRAC = 0.1
_WIDTH_TANGENT_HALF = 3
FALLBACK_WIDTH_PX = 8.0
_MIN_WIDTH_PX = 2.0
_CREST_WINDOW_WIDTHS = 0.25
_FRAME_SIGMA_WIDTHS = 0.25
_CREST_REACH_WIDTHS = 0.75
_HALF_MAX_REACH_WIDTHS = 1.5
_MAX_SECTION_WIDTHS = 1.5
_OFFSET_SMOOTH_WIDTHS = 0.25
_JUNCTION_WIDTHS = 1.0
_MIN_CREST_AMPLITUDE_FRAC = 0.25
```

最初の 5 つは画素数か単なる比である。これらは幅のプロファイルをどこまで、どれだけ
細かく標本化するかを決めるもので、繊維の性質ではない。6 つ目は、プロファイルが
どれだけ上がり直したら 2 つ目の頂上とみなすかである（§2.1）。`FALLBACK_WIDTH_PX` と
`_MIN_WIDTH_PX` も画素数であり、幅が測れないときに使う幅と、使う幅の最小値である
（§2.1）。

### 2.1 見かけ幅 W

`centerline.measure_apparent_width` は、繊維の半値全幅を**高さ**画像から読む。
二値化マスクは使わない。

```python
# source: afm_nanofiber_analyzer/centerline.py::measure_apparent_width, _width_in_range
if peak not in WIDTH_PEAKS:
    raise ValueError(f"peak must be one of {WIDTH_PEAKS}, got {peak!r}")
x = np.asarray(xtrack, dtype=np.float64)
y = np.asarray(ytrack, dtype=np.float64) * float(aspect)
if x.size < 2 or height is None:
    return (FALLBACK_WIDTH_PX, False) if return_measured else FALLBACK_WIDTH_PX
search = _WIDTH_SEARCH_PX
width, _single = _width_in_range(height, x, y, aspect, peak, search,
                                 symmetric_section)
while (adaptive_range and width is not None and search < _WIDTH_SEARCH_MAX_PX
       and search < _WIDTH_RANGE_MIN_WIDTHS * width):
    search = min(_WIDTH_SEARCH_MAX_PX,
                 max(_WIDTH_RANGE_WIDTHS * width, search + _WIDTH_STEP_PX))
    wider, single = _width_in_range(height, x, y, aspect, peak, search,
                                    symmetric_section)
    if wider is None or single < 0.5:
        break
    width = wider
if width is None:
    return (FALLBACK_WIDTH_PX, False) if return_measured else FALLBACK_WIDTH_PX
return (width, True) if return_measured else width
...
tx, ty = _unit_tangents(x, y, _WIDTH_TANGENT_HALF)
nx, ny = -ty, tx
offsets = np.arange(-search, search + 1e-9, _WIDTH_STEP_PX)
profiles = _bilinear(
    np.asarray(height, dtype=np.float64),
    (y[:, None] + ny[:, None] * offsets[None, :]) / float(aspect),
    x[:, None] + nx[:, None] * offsets[None, :],
)
centre = offsets.size // 2
if peak == WIDTH_PEAK_NEAREST:
    top = profiles[np.arange(x.size),
                   _climb_to_maximum(profiles, centre, symmetric_section)]
else:
    top = profiles.max(axis=1)
base = np.percentile(profiles, 10.0, axis=1)
level = base + 0.5 * (top - base)
above = profiles >= level[:, None]
left_of_centre = above[:, :centre][:, ::-1]
right_of_centre = above[:, centre + 1:]
lo = centre - np.where(left_of_centre.all(axis=1), left_of_centre.shape[1],
                       np.argmin(left_of_centre, axis=1))
hi = centre + np.where(right_of_centre.all(axis=1), right_of_centre.shape[1],
                       np.argmin(right_of_centre, axis=1))
widths = offsets[hi] - offsets[lo]
usable = (lo > 0) & (hi < offsets.size - 1)
if peak == WIDTH_PEAK_NEAREST:
    usable &= above[:, centre]
if usable.sum() < max(1, x.size // 2):
    return None, 0.0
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
width = float(np.median(widths[usable]))
if not np.isfinite(width) or width <= 0.0:
    return None, single_frac
return max(width, _MIN_WIDTH_PX), single_frac
```

これらの手順が何を測るか、なぜ幅をこのように読むかは、[解析アルゴリズム](algorithms.ja.md)
§4.2 の手順 1 で説明している。コードでは、法線はスケルトントラック上の前後 ±3 点から
`_unit_tangents` で求め、`offsets` が各プロファイルを 0.25 px ごとに `search` まで
標本化する。`base` は各プロファイルの 10 パーセンタイル、`top` は `_climb_to_maximum`
が上って着いた極大（§2.3）であり、`level` を上回る区間をスケルトン点から外側へ広げ、
W は `usable` な点での区間の中央値である。範囲の端まで達した区間は使わず、`top` を坂を
上って求めるときは、`level` より低いスケルトン点も使わない（`usable &= above[:, centre]`）。
その点の区間は両隣から広がるので、この繊維の幅にならないためである。`while` の
ループは、範囲が 1.25 W より短い間、2 W（最大 96 px）の範囲でプロファイルを読み直し、
使える断面の半数以上で頂上が 1 つ（`single`）のときだけ長い範囲での読み取りを残す。
形式 1.1〜1.3 のバンドルはプロファイルのいちばん高い標本（`centerline.WIDTH_PEAK_GLOBAL`）
で、形式 1.4 以前のバンドルは固定の ±12 px で、それぞれ判定されたときと同じく読む（§1.2）。

使える点が半数未満の場合、または中央値がゼロか有限でない場合は、`FALLBACK_WIDTH_PX`
（8 px）で代用する。`_MIN_WIDTH_PX`（2 px）より細く測られた繊維には 2 px を与える。
代用値では自身の幅の数倍の尺度でキンク規則を当てることになり、測った値のままでは規則の
折れの区間が画素の階段 1 段の大きさまで縮むためである。代用したことは報告される。`CenterlineResult.width_measured`
が `False` になり、GUI04 はそのファイバーの `W (nm)` 欄を空欄にする（§3.10）。

### 2.2 枠：方向だけを与える平滑化コピー

`centerline._refine` はまず、スケルトントラックのコピーを $\sigma = W/4$（スケルトン
トラックの点数に換算）のガウスで平滑化する。両端は線形外挿で延長するので、まっすぐな端が内側へ
引き込まれることはない。この平滑化コピー（*枠*）が与えるのは、各点が動ける法線
方向と、横方向オフセットを測る基準だけである。点を平滑化位置へ動かすことは
決してない。そうすると本物のコーナーが丸まってしまう。

```python
# source: afm_nanofiber_analyzer/centerline.py::_refine
a = float(aspect)
y = y * a
width = float(width_px)
mean_step = max(float(np.hypot(np.diff(x), np.diff(y)).mean()), 1e-9)
wide = method == HALF_MAX_05W_CENTERLINE
frame_widths = _WIDE_SMOOTH_WIDTHS if wide else _FRAME_SIGMA_WIDTHS
offset_widths = _WIDE_SMOOTH_WIDTHS if wide else _OFFSET_SMOOTH_WIDTHS
sigma = frame_widths * width / mean_step
fx = _smooth_extrapolated(x, sigma)
fy = _smooth_extrapolated(y, sigma)
tx = np.gradient(fx)
ty = np.gradient(fy)
norm = np.hypot(tx, ty)
norm[norm == 0.0] = 1.0
nx, ny = -ty / norm, tx / norm
reach = _CREST_REACH_WIDTHS * width
half_reach = _HALF_MAX_REACH_WIDTHS * width
if symmetric_section:
    half_grid = np.arange(0.0, reach + half_reach + 1e-9, _WIDTH_STEP_PX)
    s = np.concatenate((-half_grid[:0:-1], half_grid))
else:
    s = np.arange(-(reach + half_reach), reach + half_reach + 1e-9, _WIDTH_STEP_PX)
ns = s.size
prof = _bilinear(img, (fy[:, None] + ny[:, None] * s[None, :]) / a,
                 fx[:, None] + nx[:, None] * s[None, :])
```

`prof[i, :]` は点 $i$ の断面で、法線に沿って 0.25 px ごとに標本化してある。
範囲は枠から $\pm(0.75 + 1.5)\,W$ で、内訳は断面の頂上（§2.3）を探す 0.75 W と、その先で
半値交点を探す 1.5 W である。標本は枠の点から外側へ並べるので、枠の点について鏡映対称
になる。繊維を逆向きに追跡すると法線が反転するため、両側で並び方の違う標本では、
鏡映した断面を別のオフセットで読むことになる。形式 1.6 以前のバンドルは、判定された
ときと同じく範囲の一端から標本化する（§1.2）。

### 2.3 坂を上って最初の極大へ

各断面では、枠の点から坂を上って**最初に着く**極大へ向かう。射程内で最も高い点へは
向かわない。これにより、より明るい隣の繊維に中心線を奪われない。上り方は
`_climb_to_maximum` で、形式 1.4 のバンドルの幅の測定（§2.1）と同じである。

```python
# source: afm_nanofiber_analyzer/centerline.py::_refine
c = int(np.argmin(np.abs(s)))
k = _climb_to_maximum(prof, c, symmetric_section)
peak = prof[rows, k]
within_reach = np.abs(s[k]) < reach - 0.5 * _WIDTH_STEP_PX
```

```python
# source: afm_nanofiber_analyzer/centerline.py::_climb_to_maximum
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
if not symmetric:
    k = np.where(rises_right, right_end, k)
    return np.where(~rises_right & rises_left, left_end, k)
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

`k[i]` はその極大の標本位置、`peak[i]` はその高さである。枠から 0.75 W 以上
離れた極大は別の物体のものである。その断面は `within_reach` を満たさず、中心線を置く
のには使わない。

断面が枠の点の両側で上り坂になっている、つまり点が 2 つの極大の間の谷にあるときは、
近いほうの極大へ、同じ近さなら高いほうへ上る。点について厳密に対称な断面ではその点に
留まる。繊維を逆向きに追跡すると法線が反転して各断面が左右反転するため、一方の側を
優先する規則では、中心線と、そこから読む曲率とキンクがすべて、繊維をたまたまどちら
向きに追跡したかで動いてしまう。形式 1.6 以前のバンドルは、判定されたときの規則
どおり、この場合に標本位置の大きい側へ上る（§1.2）。

### 2.4 半値中点

極大の両側それぞれで、1.5 W 以内の最小の標本を取る。基準はこの 2 つの最小値の
低い方で、レベルは基準とピークの中間である。各側の交点は、そのレベルを下回る
標本のうち極大に最も近いもので、線形補間によって標本間の位置まで求める。中心線の点は
2 つの交点の中点に置く。

```python
# source: afm_nanofiber_analyzer/centerline.py::_refine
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
below = prof < level[:, None]
li = np.where(left & below, col, -1).max(1)
ri = np.where(right & below, col, ns).min(1)
resolved = within_reach & (li >= 0) & (ri < ns) & (amplitude > 0)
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
    owns = (xl <= 0.0) & (xr >= 0.0)
    narrow = (xr - xl) <= _MAX_SECTION_WIDTHS * width
    resolved[r[~(owns & narrow)]] = False
```

したがって、位置を決められた点のオフセットは枠から法線方向に測って

$$
\text{offset}_i = \tfrac{1}{2}\,(x_{\text{L},i} + x_{\text{R},i})
$$

となる。これは平らな頂部ではなく、ノイズが交点を最も動かさない急な斜面から
読む値である。

中点を求めたあとでも、2 つの場合には断面を不採用にする。枠の点が半値区間の外に
ある場合（`owns`）は、その断面はスケルトントラックが載っている断面ではない。区間が 1.5 W
より広い場合（`narrow`）は、2 本の繊維が並んでいる。

### 2.5 信頼できる点と補間されるオフセット

点が**信頼できる**とされるのは、その断面がこの 1 本の繊維の位置を決められた
場合だけである。位置を決められた断面は、さらに次の 2 条件も満たす必要がある。
振幅がスケルトントラック上の決められた振幅の中央値の 1/4 以上であること、そしてどの分岐点
からも 1 W より離れていることである。

```python
# source: afm_nanofiber_analyzer/centerline.py::_refine
typical = float(np.median(amplitude[resolved])) if resolved.any() else float(np.median(amplitude))
weight = (resolved & (amplitude >= _MIN_CREST_AMPLITUDE_FRAC * typical)).astype(np.float64)
...
if branch_points is not None:
    mask = np.asarray(branch_points)
    radius = _JUNCTION_WIDTHS * width
...
    weight[d2 < radius * radius] = 0.0
lam = (offset_widths * width / mean_step) ** 2
lateral = np.clip(_whittaker_first_order(offset, weight, lam), -reach, reach)
reliable = weight > 0.0
```

次に、重み付きの一次 Whittaker 平滑化（Whittaker、1922、*Proc. Edinburgh Math. Soc.* 41, 63–75。
Eilers、2003、*Anal. Chem.* 75(14), 3631–3636）で、オフセットをスケルトントラックに沿ってつなぐ。
信頼できない点の重みは 0 である。

$$
\min_z \; \sum_i w_i\,(z_i - \text{offset}_i)^2 \;+\; \lambda \sum_i (z_{i+1} - z_i)^2,
\qquad \lambda = \left(\frac{W/4}{\overline{\Delta s}}\right)^2
$$

```python
# source: afm_nanofiber_analyzer/centerline.py::_whittaker_first_order
n = target.size
if n == 1:
    return target.astype(np.float64).copy()
main = weight + 1e-6 + lam * np.concatenate([[1.0], np.full(n - 2, 2.0), [1.0]])
off = np.full(n - 1, -lam)
return _solve_tridiagonal(off, main, off, weight * target)
```

一次罰則は、信頼できない点が続く区間を線形に補間する。最後の信頼できる点より先
ではオフセットを一定に保つので、信頼できない端は漂流せず、隣の信頼できる部分の
オフセットを保つ。結果は ±0.75 W にクリップする。補間するのはオフセットだけで
ある。点そのものは、枠（スケルトントラックを W/4 で平滑化したもの、§2.2）を
そのオフセットだけ動かした位置にある。枠はスケルトントラックの折れを残しているので、
補間区間で見つかるキンクや曲率は、高さではなくスケルトントラックの形を表す。これを
示すのが `reliable` 列である（§3.11）。

### 2.6 頂上の高さ

中心線は半値中点にあり、非対称な断面では頂部の上ではなく脇に来る。中心線の位置で補間した
高さは低めに出てしまう。そこで、繊維の高さは断面の**頂上**とする。

```python
# source: afm_nanofiber_analyzer/centerline.py::_refine
near = np.abs(s[None, :] - lateral[:, None]) <= _CREST_WINDOW_WIDTHS * width
crest_near = np.where(near, prof, -np.inf).max(1)
line_x = fx + nx * lateral
line_y = fy + ny * lateral
...
at_line = _bilinear(img, line_y, line_x)
crest_near = np.where(np.isfinite(crest_near), crest_near, at_line)
crest = np.maximum(np.where(reliable, peak, crest_near), at_line)
return line_x, line_y, reliable, crest.astype(np.float64)
```

- 信頼できる点は、その断面で上り着いた最大値 `peak` を取る。
- 補間された点は自身の断面を持たないので、中心線から法線方向に W/4 以内の最大値を取る。
- どちらの値も、必要なら中心線の位置そのもので補間した高さまで引き上げる。プロファイル
  は 0.25 px ごとの標本にすぎないので、こうして頂上の高さが中心線の位置の高さを下回らない
  ようにしている。

`_build_fiber` はこれを `Fiber.height` として保存する（§1.2）。このページの高さの
数値はすべてこれを読む。

### 2.7 輪郭長

長さを測る前に、中心線を画像内に収める。走査範囲の外へ続く繊維では、枠と横方向
オフセットが最後の点を最外の画素中心より外（高さを測っていない位置）へ運ぶことが
あるため、すべての点を画素中心の範囲にクリップする。ここで中心線は X 画素単位から
画素座標へ戻る（`line_y / a`）。

```python
# source: afm_nanofiber_analyzer/centerline.py::_refine
line_x = np.clip(line_x, 0.0, img.shape[1] - 1.0)
line_y = np.clip(line_y / a, 0.0, img.shape[0] - 1.0)
```

点を捨てずにクリップするのは、中心線がスケルトントラックの 1 点につき 1 点を保つ
ためである。クリップしないと、走査範囲の外へ続く繊維の最後の点が、高さを測って
いない画像の外に置かれることがあり、測っていない輪郭長を加え、個別表示の拡大像を
走査範囲の縁の外まで広げてしまう。

中心線では、繊維に沿った距離は折れ線の単純なユークリッド長である。各軸はそれぞれの
サンプリング間隔（nm/px）で換算する。

```python
# source: afm_nanofiber_analyzer/centerline.py::polyline_distance
x = np.asarray(xtrack, dtype=np.float64)
y = np.asarray(ytrack, dtype=np.float64)
x_step = float(pixel_step_size)
y_step = x_step if y_pixel_step_size is None else float(y_pixel_step_size)
out = np.zeros(x.size, dtype=np.float64)
if x.size > 1:
    steps = np.hypot(np.diff(x) * x_step, np.diff(y) * y_step)
    out[1:] = np.cumsum(steps)
return out
```

$$
s_j = \sum_{i=1}^{j} \sqrt{\bigl((x_i - x_{i-1})\,p_x\bigr)^2 + \bigl((y_i - y_{i-1})\,p_y\bigr)^2}
$$

この配列が `Fiber.horizon` で、ファイバーの長さはその末尾の値である。

```python
# source: afm_nanofiber_analyzer/fiber.py::Fiber.length
@property
def length(self) -> float:
...
    return self.horizon[-1]
```

古いバンドルのスケルトントラックと、同じ画素鎖である `skeleton_pixels` の中心線
（§2.8）では、代わりに `imp_tools.convert_track_to_distance` を使う。その補正済み
チェーンコード重み、直交ステップ 0.948（Kulpa、1977、*Comput. Graph. Image Process.*
6(5), 434–451）と斜めステップ 1.340（Vossepoel と Smeulders、1982、*Comput. Graph.
Image Process.* 20(4), 347–364、Table 3）は、8 連結画素鎖の長さの過大評価を平均と
して取り除く。小数座標の中心線にはこの過大評価は無い。

### 2.8 解析に選べる他の中心線

中心線は解析ごとに選ぶ。GUI01 では Kinkdetector 群の `centerline_method`、
`cli.py process` では `--centerline` で指定する。8 つの方式はどれも、どの画素が
繊維をなし、どの順に並ぶかというスケルトントラックの決定をそのまま使い、
スケルトントラックの 1 点につき 1 点を返す。そのため §1 の内容はどの方式にも
当てはまる。枠、登攀（§2.3）、信頼性の判定（方式によらず半値のレベルで行う。
§2.4〜§2.5）、Whittaker による連結、頂上の高さ（§2.6）も共有する。違うのは各点を
置く位置だけである。

| `centerline_method` | 比較での記号 | 各点を置く位置 |
|---|---|---|
| `half_max_025w`（既定） | C | 半値交点の中点。枠と横ずれを W/4 で平滑化（§2.2〜§2.5） |
| `half_max_05w` | C（0.5 W） | 同じく、枠と横ずれを 0.5 W で平滑化 |
| `skeleton_pixels` | A | スケルトントラックの画素そのもの |
| `smoothed_skeleton_05w` | B | スケルトントラックを長さ方向に 0.5 W でガウス平滑化したもの |
| `smoothed_skeleton_1w` | B' | 同じく 1 W で平滑化したもの |
| `quarter_max` | D | 振幅の 1/4 の交点の中点 |
| `centroid` | E | 10 % より上の区間での、断面の基底からの高さの重心 |
| `crest` | F | §2.3 で坂を上って着いた頂上を、放物線で精密化した位置 |

平滑化の幅とレベルは次のとおりである。

```python
# source: afm_nanofiber_analyzer/centerline.py::_SKELETON_SMOOTH_WIDTHS, _WIDE_SMOOTH_WIDTHS, _QUARTER_LEVEL, _CENTROID_LEVEL
_SKELETON_SMOOTH_WIDTHS = {
    SMOOTHED_SKELETON_05W: 0.5,
    SMOOTHED_SKELETON_1W: 1.0,
}
_WIDE_SMOOTH_WIDTHS = 0.5
_QUARTER_LEVEL = 0.25
_CENTROID_LEVEL = 0.10
```

`half_max_05w` が既定と違うのは、枠と横ずれの平滑化だけである（§2.2 と §2.5 の
抜粋）。方式 D・E・F は、信頼性の判定を済ませた後で §2.4 のオフセットを置き換える。

```python
# source: afm_nanofiber_analyzer/centerline.py::_refine
if method == QUARTER_MAX_CENTERLINE:
    ql, qr, qok = _level_crossings(
        prof, s, left, right, base + _QUARTER_LEVEL * amplitude)
    offset = np.where(qok, 0.5 * (ql + qr), s[k])
    weight = weight * qok
elif method == CENTROID_CENTERLINE:
    cl, cr, cok = _level_crossings(
        prof, s, left, right, base + _CENTROID_LEVEL * amplitude)
    run = window & (s[None, :] >= cl[:, None]) & (s[None, :] <= cr[:, None])
    mass = np.where(run, np.clip(prof - base[:, None], 0.0, None), 0.0)
    total = mass.sum(1)
    has_mass = cok & (total > 0)
    offset = np.where(
        has_mass,
        (mass * s[None, :]).sum(1) / np.where(total > 0, total, 1.0),
        s[k],
    )
    weight = weight * has_mass
elif method == CREST_CENTERLINE:
    d = int(round(1.0 / _WIDTH_STEP_PX))
    pl = prof[rows, np.clip(k - d, 0, ns - 1)]
    pr = prof[rows, np.clip(k + d, 0, ns - 1)]
    curv = pl - 2.0 * peak + pr
    delta = np.where(
        curv < 0, 0.5 * (pl - pr) / np.where(curv != 0, curv, -1.0), 0.0)
    offset = s[k] + np.clip(delta, -1.0, 1.0) * d * _WIDTH_STEP_PX
```

`_level_crossings` は、§2.4 が振幅の半分で行うのと同じく、最大値の両側で
あるレベルの 2 つの交点を求める。

```python
# source: afm_nanofiber_analyzer/centerline.py::_level_crossings
n, ns = prof.shape
rows = np.arange(n)
col = np.arange(ns)[None, :]
below = prof < level[:, None]
li = np.where(left & below, col, -1).max(1)
ri = np.where(right & below, col, ns).min(1)
ok = (li >= 0) & (ri < ns)
jl = np.clip(li, 0, ns - 2)
jr = np.clip(ri, 1, ns - 1)
pl0 = prof[rows, jl]
pl1 = prof[rows, jl + 1]
xl = s[jl] + (level - pl0) / np.where(pl1 != pl0, pl1 - pl0, 1.0) * _WIDTH_STEP_PX
pr0 = prof[rows, jr - 1]
pr1 = prof[rows, jr]
xr = s[jr - 1] + (pr0 - level) / np.where(pr0 != pr1, pr0 - pr1, 1.0) * _WIDTH_STEP_PX
return xl, xr, ok
```

$b$ を §2.4 の基底、$a$ を振幅として、

- **D** は $b + a/4$ の交点の $\tfrac12 (x_\text{L} + x_\text{R})$ に点を置く。
- **E** は $b + a/10$ の交点の間の標本について $m_j = \max(p_j - b, 0)$ として、
  $\sum_j m_j s_j / \sum_j m_j$ に点を置く。隣の繊維の裾が和に入らないように
  するためである。
- **F** は頂上 $p_0$ とその両側 1 px の標本 $p_\pm$ を通る放物線を当て、
  $\delta = \tfrac12 (p_- - p_+) / (p_- - 2p_0 + p_+)$ として、±1 にクリップした
  $\delta$ で $s_k + \delta \cdot 1\,\text{px}$ に点を置く。そこで上に凸でない断面は
  頂上の標本の位置 $s_k$ のままとする。

D と E では、低いレベルが最大値から 1.5 W 以内で閉じない断面は位置を与えられない
ため、信頼できない点として他と同じく補間する（§2.5）。

方式 A・B・B' は、点を高さの上へまったく動かさない。断面は引き続き信頼性と頂上
高さを与え、中心線はその後、スケルトントラックそのもの、または長さ方向に平滑化
したもので置き換えられる。

```python
# source: afm_nanofiber_analyzer/centerline.py::_refine
if method == SKELETON_PIXEL_LINE:
    line_x, line_y = x.copy(), y.copy()
elif method in _SKELETON_SMOOTH_WIDTHS:
    chain_sigma = _SKELETON_SMOOTH_WIDTHS[method] * width / mean_step
    line_x = _smooth_extrapolated(x, chain_sigma)
    line_y = _smooth_extrapolated(y, chain_sigma)
```

したがってこの 3 つの方式では、`reliable` 列（§3.11）は、断面が繊維の位置を
決められた割合を表し、中心線の点をその断面の上に置いたかどうかは表さない。
`skeleton_pixels` の中心線は画素鎖なので、長さ（§2.7）と直線度（§3.5）は形式 1.0
のバンドルのスケルトントラックと同じ方法で測る。キンクはどの中心線でも、繊維
自身の W で同じ規則により判定する（[解析アルゴリズム](algorithms.ja.md) §4.3）。

`half_max_025w` を既定とする理由と、各代替案が合成スキャンと実スキャンで何が劣るかは
[個別データでの評価](validation.ja.md) §4.2〜§4.3 にある。同じ画像を別の中心線で再解析
して比べることは、試料ではなく中心線を比べることになる。長さ・高さ・キンクは
すべて中心線と一緒に変わる。そのため GUI03 は、グループのバンドルに既定以外の
中心線が 1 つでもあれば、その中心線の名前を示す。

## 3. ファイバー一覧

GUI04 のファイバー一覧は次の列を持つ。

```python
# source: guis/GUI04_Tracking_fiber.py::App._build_fiber_table
cols = ("#", "length (nm)", "median (nm)", "max (nm)", "p90 (nm)",
        "straightness", "curvature (rad/" + UNIT_MICROMETER + ")",
        "EP count", "Kink count",
        "kink density (1/" + UNIT_MICROMETER + ")",
        "unjudged", "W (nm)", "reliable")
```

`#`・`EP count`・`Kink count` 以外の列はすべて `afm_nanofiber_analyzer/measure.py` が計算する。CSV
出力・GUI03・`cli.py measure` も同じ関数を呼ぶので、ここで確認した値はそれらが
報告する値と同じである。

| 列 | 出所 | 空欄になる場合 |
|---|---|---|
| `#` | 表示中の一覧での行位置 | — |
| `length (nm)` | `Fiber.length`。下限値のときは前に `≥` を付ける（§3.2） | — |
| `median (nm)` | `FiberStats.height_median_nm` | 残る高さ標本が無い（§3.3） |
| `max (nm)` | `FiberStats.height_max_nm` | 残る高さ標本が無い（§3.3） |
| `p90 (nm)` | `FiberStats.height_p90_nm` | 残る高さ標本が無い（§3.3） |
| `straightness` | `measure.fiber_straightness` | 輪郭長が 0 |
| `curvature (rad/µm)` | `FiberStats.curvature_rad_per_um`（`measure.fiber_mean_curvature`） | ファイバーが 100 nm の窓より短い |
| `EP count` | `len(Fiber.ep_indices)` | — |
| `Kink count` | `len(Fiber.kink_indices)` | — |
| `kink density (1/µm)` | `measure.fiber_kink_density` | 何も判定していない |
| `unjudged` | `len(Fiber.unjudged_indices)` | — |
| `W (nm)` | `FiberStats.width_nm` | 幅を測定できなかった、または形式 1.0 のバンドル（スケルトントラック） |
| `reliable` | `FiberStats.line_reliable_fraction` | 形式 1.0 のバンドル（スケルトントラック） |

表は次のように埋める。

```python
# source: guis/GUI04_Tracking_fiber.py::App._populate_fiber_table
x_spp = self.current_image.size_per_pixel
y_spp = self.current_image.y_size_per_pixel
fresh = _table_values(
    compute_fiber_stats(
        fibers, x_spp, y_spp,
        frame_shape=np.shape(self.current_image.calibrated_image),
    ),
)
...
self.fiber_tree.insert("", "end", iid=str(i), values=(
    i,
    ("≥ " if lower_bound else "") + f"{f.length:.0f}",
    blank_if_nan(med, "{0:.2f}"),
    blank_if_nan(mx, "{0:.2f}"),
    blank_if_nan(p90, "{0:.2f}"),
    blank_if_nan(straight, "{0:.3f}"),
    blank_if_nan(curv, "{0:.2f}"),
    len(f.ep_indices),
    len(f.kink_indices),
    blank_if_nan(kink_dens, "{0:.2f}"),
    int(unjudged),
    blank_if_nan(width_nm if width_measured else float("nan"),
                 "{0:.1f}"),
    blank_if_nan(reliable, "{0:.2f}"),
))
```

```python
# source: guis/GUI04_Tracking_fiber.py::_table_values
return [
    (s.height_median_nm, s.height_max_nm, s.straightness,
     s.curvature_rad_per_um,
     fiber_kink_density(s),
     s.height_p90_nm, s.width_nm, s.width_measured,
     s.line_reliable_fraction, s.unjudged_count,
     length_is_lower_bound(s))
    for s in stats
]
```

フィルターが無効なら、解析ワーカーが計算した値を再利用する。有効なら同じ 2 つの
関数で計算し直す。どちらの場合も、各セルの値は `compute_fiber_stats` と
`_table_values` から来る。

### 3.1 `#`

現在表示している一覧での行の位置である。連結の有効・無効を切り替えたり高さ
フィルターを掛けたりすると、番号は振り直される。したがってこの番号は固定の識別子
ではない。除外と連結はこの番号ではなく、スケルトン画素として保存する（§1.3）。

### 3.2 `length (nm)`

`Fiber.length`、すなわちファイバーの中心線に沿った輪郭長（§2.7）を nm 単位に丸めた
ものである。連結したフィブリルでは、各隙間を埋める直線の橋渡しも含む（§5.2）。

値の前の `≥` は、その長さが下限値にすぎないことを示す。ファイバーが計測した範囲の
先へ続いているためである。

```python
# source: guis/GUI04_Tracking_fiber.py::length_is_lower_bound
return bool(stat.touches_frame) or bool(stat.cut_end_count)
```

2 つの条件は、`compute_fiber_stats` が画像の形状とファイバーの端点から記録する。

```python
# source: afm_nanofiber_analyzer/measure.py::compute_fiber_stats
touches_frame=(None if frame_shape is None
               else _reaches_frame(f, frame_shape)),
cut_end_count=_cut_end_count(f),
```

- **枠。** ファイバーのスケルトントラックが解析配列の最外周の行または列に達して
  おり、ファイバーは走査範囲の外へ続いている。判定に余白は取らない。走査範囲から
  出ていくファイバーは最外周まで達するため、余白を取ると、端に近づいただけで外へは
  出ないファイバーを加えるだけになる。同梱スキャンでの余白の効果は
  [個別データでの評価](validation.ja.md) §6.1 にある。

  ```python
  # source: afm_nanofiber_analyzer/measure.py::_reaches_frame
  if frame is None:
      return False
  height, width = frame
  sx, sy = skeleton_track(fiber)
  gx = sx + fiber.data[0]
  gy = sy + fiber.data[1]
  if gx.size == 0:
      return False
  return bool(
      gx.min() <= 0 or gy.min() <= 0
      or gx.max() >= width - 1 or gy.max() >= height - 1
  )
  ```

- **切断端。** 中心線の端のうち、その点が `ep_indices` に無い端である。高さ統計が
  切断端に使うのと同じ定義で（§3.3）、スケルトンがそこで交差へ続いていたか、高さ
  フィルターがファイバーを切った（§5.3）ことを示す。枠に達したファイバーはそこで
  スケルトンの端点で終わるため、枠が二重に数えられることはない。

  ```python
  # source: afm_nanofiber_analyzer/measure.py::_cut_end_count
  n = len(fiber.xtrack)
  if n == 0:
      return 0
  ends = set(int(i) for i in np.asarray(fiber.ep_indices).tolist())
  return len({0, n - 1} - ends)
  ```

連結したフィブリルが切断端を持つのは、外側の断片が交差で終わっていた場合だけである
（§5.2）。CSV 出力は 2 つの条件（`touches_frame`・`cut_end_count`）と、
ファイバーのスケルトン端点のうち枠上にあるものの数（`frame_end_count`、
`_frame_end_count`）を書き出す。GUI03 は枠に達したファイバーを長さの統計から外し、
必要なら残りを Miles-Lantuéjoul 補正（`FiberStats.frame_weight`）で重み付けできる。
また、自身の端を 1 つだけ持つファイバーを計測した長さ以上であると分かっている
ものとして数える Kaplan–Meier 推定で、長さの分布を推定することもできる
（`measure.kaplan_meier_length_weights`）。

### 3.3 どの高さ標本を数えるか

`Fiber.height` のすべての点が高さ統計に入るわけではない。
`measure.height_sample_mask` は 3 種類の標本を外す。

```python
# source: afm_nanofiber_analyzer/measure.py::CUT_END_EXCLUSION_WIDTHS, HEIGHT_UPPER_PERCENTILE
CUT_END_EXCLUSION_WIDTHS = 1.0
HEIGHT_UPPER_PERCENTILE = 90.0
```

```python
# source: afm_nanofiber_analyzer/measure.py::height_sample_mask
n = len(fiber.height)
if n == 0:
    return np.zeros(0, dtype=bool)
measured = getattr(fiber, "height_measured", None)
measured = (np.ones(n, dtype=bool) if measured is None
            else np.asarray(measured, dtype=bool))
mask = measured.copy()
width = float(getattr(fiber, "width_px", float("nan")))
if np.isfinite(width) and width > 0.0 and n > 1:
    ends = set(int(i) for i in np.asarray(fiber.ep_indices).tolist())
    arc = polyline_distance(
        fiber.xtrack, fiber.ytrack, 1.0, getattr(fiber, "pixel_aspect", 1.0))
    zone = CUT_END_EXCLUSION_WIDTHS * width
    if 0 not in ends:
        mask &= ~(arc < zone)
    if n - 1 not in ends:
        mask &= ~(arc > arc[-1] - zone)
    bridge = np.flatnonzero(~measured)
    if bridge.size:
        gap = np.abs(arc[:, None] - arc[bridge][None, :]).min(axis=1)
        mask &= gap >= zone
return mask
```

1. **橋渡しの標本。** 連結したフィブリルの橋渡し部の高さは連結処理が補間した値で
   （§5.2）、画像の測定値ではない。これらは `Fiber.height_measured` が `False` に
   なっている。
2. **切断端の最後の 1 幅。** 点が `ep_indices` に含まれない端は切断である。つまり
   スケルトンはそこで交差へ続いていた。`imp_tools.remove_bp` が消すのは分岐点の
   周りの 3×3 だけだが、相手の繊維の裾はその先さらに約 1 幅広がる。そのため、
   こうした端から 1 W 以内（中心線に沿った X 画素単位の弧長で測る。Y は W と同じ単位にするため
   `Fiber.pixel_aspect` で拡大する）の標本は、一部が相手の
   繊維のものになっている。本物の繊維端の標本は残す。
3. **橋渡し部の両側 1 幅。** 橋渡し部は、スケルトンが交差で切られてできた 2 つの断片の
   間の隙間をまたぐ（§5.2）。そのため、その脇の標本は、切断端と同じ理由でその交差の
   そばにある。橋渡し部の点から同じ測り方で 1 W 以内の標本を外す。

断片全体がこれらの範囲に入るときは、標本が 1 つも残らない。その断片の標本はどれも
交差を読んでおり、どれもこのファイバーの高さではないため、高さのセルは空欄になる
（§3.4）。幅を持たないファイバー（形式 1.0 のバンドルで、
スケルトントラック上のもの）には、W で決まる 2 つの除外をどちらも行わない。

### 3.4 `median (nm)`、`max (nm)`、`p90 (nm)`

```python
# source: afm_nanofiber_analyzer/measure.py::compute_fiber_stats
for i, f in enumerate(fibers):
    samples = np.asarray(f.height, dtype=float)
    if samples.size:
        samples = samples[height_sample_mask(f)]
    med = float(np.median(samples)) if samples.size else float("nan")
    mx = float(np.max(samples)) if samples.size else float("nan")
    p90 = (float(np.percentile(samples, HEIGHT_UPPER_PERCENTILE))
           if samples.size else float("nan"))
```

マスクが残した頂上の高さ（§2.6）の中央値・最大値・90 パーセンタイルである。残る標本が
無いときは 3 つとも NaN で、セルは空欄になる。
パーセンタイルには NumPy 既定の、順序統計量の間の線形補間を使う。最大値は極値
なので、ノイズの尖塔 1 つや汚染粒子 1 つで動く。`p90` は、1 つの標本に左右されずに
繊維の高い側を要約する。

### 3.5 `straightness`

```python
# source: afm_nanofiber_analyzer/measure.py::fiber_straightness
length = float(fiber.length)
if not (length > 0.0):
    return float("nan")
if y_size_per_pixel is None:
    y_size_per_pixel = x_size_per_pixel
if not is_pixel_chain_line(getattr(fiber, "centerline", SKELETON_TRACK)):
    dx = (float(fiber.xtrack[-1]) - float(fiber.xtrack[0])) * x_size_per_pixel
    dy = (float(fiber.ytrack[-1]) - float(fiber.ytrack[0])) * y_size_per_pixel
    return float(np.hypot(dx, dy) / length)
x0, x1 = int(fiber.xtrack[0]), int(fiber.xtrack[-1])
y0, y1 = int(fiber.ytrack[0]), int(fiber.ytrack[-1])
steps = max(abs(x1 - x0), abs(y1 - y0))
if steps == 0:
    return 0.0
t = np.linspace(0.0, 1.0, steps + 1)
line_x = np.rint(x0 + t * (x1 - x0)).astype(int)
line_y = np.rint(y0 + t * (y1 - y0)).astype(int)
straight = float(imp_tools.convert_track_to_distance(
    line_x, line_y, x_size_per_pixel, y_size_per_pixel,
)[-1])
return float(straight / length)
```

中心線では、直線度は中心線の最初の点と最後の点のユークリッド距離を輪郭長で割った
ものである。

$$
\text{straightness} = \frac{\sqrt{(\Delta x\,p_x)^2 + (\Delta y\,p_y)^2}}{L}
$$

1.0 が直線で、巻き込んだファイバーほど 0 に近づく。まっすぐな合成ファイバーは
0.9994 になる。1 を下回るのは、中心線自身のわずかな横方向ノイズのためだけである。
端点は追跡した部分の端なので、交差で切断されたファイバーは、追跡した部分について
記述される。

連結したフィブリル（§5.2）では、輪郭長に、繊維を観測していない隙間に引いた直線の
橋渡し部が含まれる。隙間での繊維の実際の経路は、直線の橋渡し部より短くはならないので、
連結したフィブリルの直線度は、実際の経路で測った場合と同じかそれより高くなる。

古いバンドルのスケルトントラックと `skeleton_pixels` の中心線（§2.8）では、分子は
ユークリッド弦ではない。同じ 2 画素を
結ぶ離散化した直線を、輪郭と同じチェーンコード尺度で測った長さである。この尺度は
行・列・45° の斜めに沿うまっすぐな画素鎖をユークリッド弦より約 5 % 短く、その間の
向きの画素鎖を最大で約 2.6 %（22.5°）長く報告するが、2 つの長さを同じ方法で
測ることで、直線状のファイバーではこの偏りが打ち消される。

### 3.6 `curvature (rad/µm)`

```python
# source: afm_nanofiber_analyzer/measure.py::DEFAULT_CURVATURE_WINDOW_NM
DEFAULT_CURVATURE_WINDOW_NM = 100.0
```

```python
# source: afm_nanofiber_analyzer/measure.py::fiber_curvature_profile
if y_size_per_pixel is None:
    y_size_per_pixel = x_size_per_pixel
horizon = np.asarray(fiber.horizon, dtype=float)
if horizon.size < 3 or float(horizon[-1]) < window_nm:
    return np.empty(0, dtype=float)
xs = np.asarray(fiber.xtrack, dtype=float) * x_size_per_pixel
ys = np.asarray(fiber.ytrack, dtype=float) * y_size_per_pixel
half = window_nm / 2.0
tolerance = 1e-9 * window_nm
before = np.searchsorted(horizon, horizon - half + tolerance, side="right") - 1
after = np.searchsorted(horizon, horizon + half - tolerance, side="left")
valid = (after < horizon.size) & (before >= 0)
before = np.clip(before, 0, horizon.size - 1)
measured = getattr(fiber, "height_measured", None)
if measured is not None:
    bridged = np.concatenate(([0], np.cumsum(~np.asarray(measured, dtype=bool))))
    last = np.clip(after, 0, horizon.size - 1)
    valid &= bridged[last + 1] == bridged[before]
if not valid.any():
    return np.empty(0, dtype=float)
i = np.nonzero(valid)[0]
j = before[i]
k = after[i]
angle_in = np.arctan2(ys[i] - ys[j], xs[i] - xs[j])
angle_out = np.arctan2(ys[k] - ys[i], xs[k] - xs[i])
turn = np.abs((angle_out - angle_in + np.pi) % (2.0 * np.pi) - np.pi)
arc = (horizon[k] - horizon[j]) / 2.0
good = arc > 0.0
return (turn[good] / arc[good]) * 1000.0
```

```python
# source: afm_nanofiber_analyzer/measure.py::fiber_mean_curvature
profile = fiber_curvature_profile(
    fiber, x_size_per_pixel, y_size_per_pixel, window_nm=window_nm,
)
return float(np.mean(profile)) if profile.size else float("nan")
```

中心線の各点 $i$ について、弧長で半窓（50 nm）以上後ろにある最後の点 $j$ と、半窓以上
前にある最初の点 $k$ を取る。
2 本の弦 $j \to i$ と $i \to k$ を引き、それらのなす符号なしの角を、両者が張る弧の
半分で割ったものが曲率である。

$$
\kappa_i = \frac{\lvert \operatorname{wrap}(\phi_{ik} - \phi_{ji}) \rvert}{(s_k - s_j)/2}
\times 1000 \quad [\text{rad/µm}]
$$

弧の半分で割るのは、各弦の方向がその弦自身の中点での接線方向に等しく、2 つの方向の
間隔が窓の半分しかないためである。弧全体で割ると、真の曲率の半分を報告してしまう。
列に表示するのは、ファイバー全体での $\kappa_i$ の平均である。

小数座標の中心線でも窓は必要である。数画素の範囲では、回転角は中心線自身の横方向
ノイズで決まってしまう。各窓が合成円弧の曲率をどこまで正しく読むかは
[個別データでの評価](validation.ja.md) §4.22 にある。

点を使うのは、その**前後両方**に弧長で半窓以上がある場合だけである（`before >= 0`
かつ `after < horizon.size`）。したがって、どちらかの端から 50 nm 以内の点は曲率を
持たない。前後を同じに扱うのは、繊維を逆向きに追跡すると 2 本の弦が入れ替わるため
である。点の前方と後方で窓の届き方が違えば、同じ繊維が逆向きでは別の曲率になって
しまう。`tolerance`（窓の 10 億分の 1）は、ちょうど半窓離れた点を、`horizon` の丸めに
よらず前後とも窓の中に入れる。100 nm より短いファイバーは曲率を持たず、欄は 0 では
なく空欄になる。完全な直線と読まれないようにするためである。

連結したフィブリルでは、窓（$j$ から $k$ まで）に橋渡し部の点（`Fiber.height_measured`
が `False` の点、§5.2）を含む点も使わない。橋渡し部は繊維を観測していない隙間に引いた
直線なので、その両端での回転は繊維ではなく連結から生じる。`bridged` は各インデックス
までの橋渡し部の点の数で、窓の両端でこの数が同じなら、窓は橋渡し部の点を含まない。
どの窓も橋渡し部にかかる連結フィブリルは曲率を持たず、欄は空欄になる。

回転角は符号なしなので、まっすぐなファイバーでも 0 にはならない。中心線自身の横方向の
揺れが平均を 0 より上に保ち、画像のノイズがそれを変える（測った場合のうち 1 つを除いて
平均を上げた）。どちらもサンプリング間隔（nm/px）に依存する。合成の直線
ファイバーでの大きさは [個別データでの評価](validation.ja.md) §4.13 にある。GUI03 は、
曲率で比べるバンドルのサンプリング間隔（nm/px）が違うときに警告する。

この列の値は、`compute_fiber_stats` が既定の窓で 1 回だけ計算し、その窓とともに
`FiberStats` に持たせる。

```python
# source: afm_nanofiber_analyzer/measure.py::compute_fiber_stats
curvature_rad_per_um=(
    float("nan") if x_size_per_pixel is None
    else fiber_mean_curvature(
        f, x_size_per_pixel, y_size_per_pixel,
        window_nm=DEFAULT_CURVATURE_WINDOW_NM,
    )
),
curvature_window_nm=DEFAULT_CURVATURE_WINDOW_NM,
```

CSV の書き出しは、この 2 つを `curvature_rad_per_um`（小数 4 桁）と
`curvature_window_nm` として書く。そのためファイルを見れば、曲率をどの窓で計測したかが
分かる。この 2 列ができる前に書かれた CSV は、曲率を未定義として読む。

### 3.7 `EP count`

`len(Fiber.ep_indices)`。ファイバーの端のうち、バンドルの `ep` 配列にある
**スケルトン端点**の数である（§1.2）。分岐点での切断は端点ではない。したがって、
両端とも自由なファイバーは 2、片端で切断されたファイバーは 1、2 つの交差の間の
断片は 0 になる。連結したフィブリルでは、外側の各端は、元の断片がスケルトン端点で
終わっていた場合だけ数える（§5.2）。画像の縁にある端点も数える。繊維が走査範囲の
外へ続いている可能性があっても同じである。

### 3.8 `Kink count` と `unjudged`

`len(Fiber.kink_indices)` と `len(Fiber.unjudged_indices)`。追跡した断片では、
どちらもバンドルから読む。`kp` は判定したキンク、`up` は中心線の端から 1.5 W 以内で
測って判定しなかった折れを持つ。どちらもスケルトン画素でファイバーと照合する
（§1.2）。これらを生んだ規則は [解析アルゴリズム](algorithms.ja.md) §4.3〜§4.4 に
ある。

折れを判定しない理由は 2 つあり、折れごとに `Fiber.unjudged_reasons` に記録する
（追跡した断片では `None` で、その判定しなかった折れはすべて端のそばにある）。
端から 1.5 W 以内にある場合（`kink_detector.UNJUDGED_NEAR_END`）と、継ぎ目の折れを
判定しない設定で連結したフィブリル上にあり、折れの区間が橋渡し部にかかる場合
（`kink_detector.UNJUDGED_AT_BRIDGE`、§5.2）である。`unjudged` 列は両方を数える。
CSV には、そのうち橋渡し部にかかった数（`unjudged_bridge_count`）も書く。

連結したフィブリルや高さ帯のサブファイバーは、バンドルに含まれない中心線である。GUI04
はこれらを、バンドルに記録された `kinkangle_deg` を使って
`KinkDetector.judge_line` で判定し直す。これにより、1 枚の画像に 2 つの規則の
キンクが混在することはない（§5.2）。未判定の折れは中空で描き、端のそばのものは
灰色の円、橋渡し部のものはマゼンタの菱形である（§4.1）。`Kink count`・キンク密度・CSV の
キンク角のどれにも数えない。

### 3.9 `kink density (1/µm)`

```python
# source: afm_nanofiber_analyzer/kink_detector.py::END_MARGIN_WIDTHS
END_MARGIN_WIDTHS = 1.5
```

```python
# source: afm_nanofiber_analyzer/measure.py::fiber_judged_length_um
length_um = float(stat.length_nm) / 1000.0
width_nm = float(getattr(stat, "width_nm", float("nan")))
if np.isfinite(width_nm) and width_nm > 0.0:
    length_um -= 2.0 * END_MARGIN_WIDTHS * width_nm / 1000.0
bridge_nm = float(getattr(stat, "bridge_excluded_nm", 0.0))
if np.isfinite(bridge_nm):
    length_um -= bridge_nm / 1000.0
if length_um <= 1e-9:
    return float("nan")
return length_um
```

```python
# source: afm_nanofiber_analyzer/measure.py::fiber_kink_density
length_um = fiber_judged_length_um(stat)
if not np.isfinite(length_um):
    return float("nan")
return float(stat.kink_count) / length_um
```

$$
\text{kink density} = \frac{N_\text{kink}}{(L - 2 \times 1.5\,W - L_\text{bridge})/1000}
$$

分母は**判定した**長さで、`measure.fiber_judged_length_um` が求める。GUI03 が画像の
キンクをまとめるときも、この同じ長さを合計する。キンク規則は両端から 1.5 W 以内の折れを判定しない
ので、輪郭全体で割ると密度は低めに偏る。その偏りは、短い断片の多い密な試料ほど
大きい。3 W より短いファイバーは何も判定していないので空欄になる。判定した長さの
上にキンクが無いファイバーは、実在する 0.00 である。ここで使う W は
`FiberStats.width_nm` で、代替幅であってもそのまま使う（`W (nm)` 列では空欄になる
値である）。幅を持たないファイバー（形式 1.0 のバンドルで、スケルトントラック上のもの）は
輪郭全体で割る。

$L_\text{bridge}$ は `FiberStats.bridge_excluded_nm` で、橋渡し部の無いファイバーでは
0 である。形式 1.1 以降のバンドルの連結したフィブリルでは、判定範囲の内側にある
橋渡し部の長さである。
橋渡し部は繊維を観測していない隙間に引いた直線なので、折れがあるのは断片とつながる
両端の角だけである。継ぎ目の折れを判定する設定では、そうした角のキンクは数えるが、
橋渡し部の長さは分母から除く。継ぎ目の折れを判定しない設定では、$L_\text{bridge}$
は折れの区間（±0.75 W）が橋渡し部にかかるすべての位置も含む。そこの折れは判定していない
ためである。この長さはキンク規則が求め
（`KinkJudgement.bridge_excluded_px`、§5.2）、`compute_fiber_stats` が X の画素
サイズで nm に換算する。`bridge_excluded_nm` 列ができる前に書かれた CSV は 0 として
読む。書き出したときの分母がそれだからである。

CSV の書き出しは、密度を `kink_density_per_um`（小数 4 桁）として書く。値は、書き出す
ときに同じ `fiber_kink_density` が計算する。CSV を読み戻すときはこの列を読まず、密度を
構成する列から計算し直す。

### 3.10 `W (nm)`

```python
# source: afm_nanofiber_analyzer/measure.py::compute_fiber_stats
width_px = float(getattr(f, "width_px", float("nan")))
width_nm = (
    width_px * x_size_per_pixel
    if x_size_per_pixel is not None and np.isfinite(width_px)
    else float("nan")
)
```

§2.1 の見かけ幅 W を、**X** のサンプリング間隔（nm/px）で nm に換算したものである。W は、Y を
画素の縦横比で拡大したうえで法線方向に X 画素単位で測る（§2）ので、走査範囲が記録
された形式 1.3 以降のバンドルでは繊維の向きによらず正確である。それより古いバンドルは画素座標の幾何で
測っている（§1.2）。X と Y のサンプリング間隔（nm/px）が異なる走査では、その W が正確なのは Y 方向に
走る繊維の場合だけである。画素の縦横比はバンドルに記録された走査範囲から、X の画素
サイズは GUI04 のスケール欄から取るので、両者が一致するのはスケール欄が記録された
走査範囲のときである。代替幅を代用した場合
（`Fiber.width_measured` が `False`）は空欄になり、読み込みログにその本数が出る。
W はそのファイバーのキンクを判定した尺度であり、探針による広がりを含む。繊維の
物理的な直径ではない。

### 3.11 `reliable`

```python
# source: afm_nanofiber_analyzer/measure.py::compute_fiber_stats
reliable = getattr(f, "line_reliable", None)
reliable_fraction = (
    float("nan") if reliable is None or len(reliable) == 0
    else float(np.mean(np.asarray(reliable, dtype=bool)))
)
```

中心線の点のうち、補間ではなくこのファイバー自身の断面で位置を測った点（§2.5）の割合で
ある。断面の上に置く中心線（スケルトン系以外のすべての方法、§2.8）では、値が低いほど
中心線の多くが高さではなく平滑化したスケルトントラックに従っており、そこで見つかる
キンクや曲率はスケルトントラックの形を表す。スケルトン系の中心線では、値によらず
どの点もスケルトントラックに従う。連結
したフィブリルでは、橋渡しの点を信頼できない点として数える（§5.2）。

## 4. ファイバー詳細ウィンドウ

### 4.1 ファイバー画像

```python
# source: guis/GUI04_Tracking_fiber.py::FiberDetailWindow._redraw_fiber_image
x_scale, y_scale, unit_label = app._get_extent_scale_xy_and_unit()
if app.current_image is not None:
    full_h, full_w = app.current_image.calibrated_image.shape[:2]
    x_spp = x_scale / full_w
    y_spp = y_scale / full_h
...
legend: List = []
if app.show_fiber_track_var.get() and len(fiber.xtrack) > 0:
    tx = (fiber.xtrack + off_x + 0.5) * x_spp
    ty = (fiber.ytrack + off_y + 0.5) * y_spp
    bridge = bridge_point_mask(fiber)
    measured = getattr(fiber, "height_measured", None)
    unobserved = (np.zeros(len(tx), dtype=bool) if measured is None
                  else ~np.asarray(measured, dtype=bool))
    ax.plot(np.where(unobserved, np.nan, tx), np.where(unobserved, np.nan, ty),
            color="lime", lw=1.0, alpha=0.75, zorder=4)
    if bridge.any():
        ax.plot(np.where(bridge, tx, np.nan), np.where(bridge, ty, np.nan),
                color="lime", lw=1.0, alpha=0.9, linestyle=(0, (2, 2)),
                zorder=4, label="Bridge (not observed)")
        legend.append("bridge")
if app.show_fiber_kink_var.get() and len(fiber.kink_indices) > 0:
    kx = (fiber.xtrack[fiber.kink_indices] + off_x + 0.5) * x_spp
    ky = (fiber.ytrack[fiber.kink_indices] + off_y + 0.5) * y_spp
    ax.scatter(kx, ky, c="cyan", s=20, zorder=5, label="Kink")
    legend.append("kink")
near_end, at_bridge = unjudged_split(fiber)
if app.show_fiber_kink_var.get():
    for idx, style, label in (
            (near_end, dict(marker="o", edgecolors="0.6"),
             "Not judged (near end)"),
            (at_bridge, dict(marker="D", edgecolors="magenta"),
             "Not judged (bridge)")):
        if len(idx) == 0:
            continue
        ax.scatter((fiber.xtrack[idx] + off_x + 0.5) * x_spp,
                   (fiber.ytrack[idx] + off_y + 0.5) * y_spp,
                   s=20, facecolors="none", linewidths=1.0, zorder=5,
                   label=label, **style)
        legend.append(label)
if any(item != "kink" for item in legend):
    ax.legend(loc="lower center", bbox_to_anchor=(0.5, 1.01),
              ncol=len(legend), fontsize=max(fs_tick - 2, 6),
              frameon=False, handletextpad=0.4, columnspacing=1.0)
```

緑色で描かれるのは中心線（`Fiber.xtrack` / `Fiber.ytrack`）で、一覧のすべての
数値はこの中心線に沿って測っている。連結したフィブリルでは、各橋渡し部（§5.2）を
またぐ部分の中心線を破線で描く。繊維を観測していない所に引いた直線だからである。
`bridge_point_mask` は橋渡し部の点と、その両側の断片の点に印を付けるので、破線は
一方の断片から次の断片までつながる。シアンの点はキンクである。判定しなかった折れは
中空で描く。端のそばのものは灰色の円、連結が継ぎ目の折れを判定しない設定のときに
橋渡し部にかかるものはマゼンタの菱形である（`unjudged_split` が
`Fiber.unjudged_reasons` で両者を分ける。§3.8）。どれも中心線上の添字の位置に描く。
表示中の像に橋渡し部か判定しなかった折れが描かれているときは、画像の上に凡例を出す。0.5 のずれは各座標を画素の
中心へ置くためのもので、これにより中心線が稜線の上に載る。全体像も、2 種類の
判定しなかった折れを同じ記号で描く。

このビューは、表示範囲をその軸の画素数で割って軸を換算する（`x_scale / full_w`）。
一方、計測用のサンプリング間隔（nm/px）はその軸の画素数に 1 を足した数で割る（「表記規則」参照）。
そのため、描画される軸と計測される長さは、走査幅にして 1 画素分だけ異なる。

### 4.2 高さプロファイル

```python
# source: guis/GUI04_Tracking_fiber.py::FiberDetailWindow._redraw_profile
horizon = np.asarray(fiber.horizon, dtype=float)
height = np.asarray(fiber.height, dtype=float)
used = height_sample_mask(fiber)
if used.all():
    ax.plot(horizon, height, color="dimgray", lw=1.5)
else:
    grown = used | np.roll(used, 1) | np.roll(used, -1)
    ax.plot(horizon, np.where(grown, height, np.nan),
            color="dimgray", lw=1.5)
    ax.plot(horizon, np.where(~used, height, np.nan),
            color="silver", lw=1.2, linestyle="--")
if app.show_medmax_var.get() and used.any():
    med = float(np.median(height[used]))
    mx  = float(np.max(height[used]))
...
if app.show_kink_var.get() and len(fiber.kink_indices) > 0:
    for i, ki in enumerate(fiber.kink_indices):
        if ki < len(fiber.horizon):
            ax.axvline(x=fiber.horizon[ki], color="cyan", linestyle="--", lw=1.0,
                       label="Kink" if i == 0 else None)
```

プロファイルは `Fiber.height`（頂上の高さ、§2.6）を `Fiber.horizon`（§2.7）に対して
描く。高さ統計が使う標本は実線で描く。`height_sample_mask` が外す標本（§3.3）は
薄い破線で描く。中央値と最大値の補助線は `median (nm)`・`max (nm)` と同じマスクから
計算するので、プロットと表は常に一致する。残る標本が無いファイバーはセルが空欄なので、
補助線も引かない。シアンの縦線は、中心線に沿ったキンクの位置を
示す。

## 5. 連結したフィブリル

GUI01 はスケルトンを交差と分岐のたびに切断するので、1 本の物理的なフィブリルは
複数の断片として GUI04 に届く。「自動連結」を押すと、どの断片が 1 本のフィブリルを
なすかを決める探索が走る。連結ダイアログは 1 本のファイバーの連結候補を並べ、
連結を手で選べるようにする。どちらの連結も断片の連鎖として保存され、計測のときに
組み立て直される。

### 5.1 候補の値

```python
# source: afm_nanofiber_analyzer/fiber_connector.py::ConnectParams
clusters_range: float = 20.0
angle_threshold: float = 110.0
lookback_length: int = 15
num_avg_points: int = 5
height_diff_ratio: float = 1.0
trim_points: int = 5
judge_bridge_kinks: bool = True
```

探索と候補一覧は**スケルトン画素**（§1.3）を `(row, col)` の順で読む。どの断片が
互いに続いているかはトポロジーの問題であり、しきい値もスケルトンの上で調整した
ためである。ゲートが比べる点は、まず `_physical` で試料上の幾何に直す。行に画素の
縦横比（`FiberTrackingImage.pixel_aspect`、§1.2）を掛けるので、走査範囲が記録された
形式 1.3 以降のバンドルでは、X と Y のサンプリング間隔（nm/px）が違う走査でも、距離（X 画素単位）と
角度は中心線と同じく試料上のものになる。正方画素、および古いバンドルや走査範囲の
記録が無いバンドル（縦横比 1）では何も変わらない。断片の各端 $B$ について、振り返り点 $A$ は端から
スケルトントラック上で `lookback_length` − 1 = 14 点だけ内側にある。15 点より短い断片では、
断片のもう一方の端になる。

```python
# source: afm_nanofiber_analyzer/fiber_connector.py::_fragment_end_geometry
sx, sy = skeleton_track(frag)
xs = sx + frag.data[0]
ys = sy + frag.data[1]
step = min(lookback_length, len(xs))
ends[i, 0] = _physical((ys[0], xs[0]), aspect)
backs[i, 0] = _physical((ys[step - 1], xs[step - 1]), aspect)
ends[i, 1] = _physical((ys[-1], xs[-1]), aspect)
backs[i, 1] = _physical((ys[-step], xs[-step]), aspect)
```

```python
# source: afm_nanofiber_analyzer/fiber_connector.py::_physical
return (float(point[0]) * float(aspect), float(point[1]))
```

高さゲートで使う各断片の高さは、スケルトン画素上の補正済み画像の中央値である。
§2.6 の頂上の高さではない。

```python
# source: afm_nanofiber_analyzer/fiber_connector.py::_fragment_median_heights
medians[i] = float(np.median(calibrated[ys, xs]))
```

ダイアログは `clusters_range` の 2 倍（既定 40 px）以内を探す。

```python
# source: afm_nanofiber_analyzer/fiber_connector.py::MANUAL_RANGE_FACTOR
MANUAL_RANGE_FACTOR = 2.0
```

```python
# source: afm_nanofiber_analyzer/fiber_connector.py::_manual_reach
if radius is None:
    return float(params.clusters_range * MANUAL_RANGE_FACTOR)
return float(radius)
```

その半径内にある他のファイバーの各端 $C$（振り返り点 $D$）について、ダイアログは
次の値を報告する。

```python
# source: afm_nanofiber_analyzer/fiber_connector.py::_candidates_for
dist = float(np.hypot(B[0] - C[0], B[1] - C[1]))
if dist > reach:
    continue
angle_abd = angle_between_three_points(A, B, D)
angle_acd = angle_between_three_points(A, C, D)
low = min(medians[index], medians[j])
ratio = (
    abs(medians[index] - medians[j]) / low if low > 0 else 0.0
)
auto = (
    dist <= params.clusters_range
    and angle_abd > params.angle_threshold
    and angle_acd > params.angle_threshold
    and ratio <= params.height_diff_ratio
)
out.append({
    "index": j,
    "self_end": e,
    "other_end": f,
    "distance": dist,
    "angle": float(min(angle_abd, angle_acd)),
    "height_ratio": float(ratio),
    "auto": bool(auto),
})
out.sort(key=lambda c: (not c["auto"], c["distance"]))
best: Dict[int, Dict] = {}
for cand in out:
    best.setdefault(cand["index"], cand)
return list(best.values())
```

半径内の端の組はすべて評価するが、ダイアログには**相手ファイバーごとに 1 行**だけを
示す。すべてのゲートを満たすものを先に、次に距離の順に並べたときに先頭に来る組で
ある。短い相手は両端とも選択中のファイバーの近くにあり、組ごとに並べると同じ
ファイバー番号が距離・角度の異なる行として最大 4 回現れていた。行の `self_end` と
`other_end` が、手動連結で実際に繋ぐ端になる。

2 つの角度はどちらも `angle_between_three_points` が計算する。引数 `A`・`B`・`D`
は `(row, col)` の点で、中央の点 `B` における内角を度で返す。
$\theta = \arccos\dfrac{(A-B)\cdot(D-B)}{\lVert A-B\rVert\,\lVert D-B\rVert}$
であり、余弦は $[-1, 1]$ に切り詰める。どちらかの辺の長さが 0 のときは 0 を返す。
2 回目の呼び出しでは $C$ を中央の点として渡す。

```python
# source: afm_nanofiber_analyzer/fiber_connector.py::angle_between_three_points
ba = np.array(A) - np.array(B)
bd = np.array(D) - np.array(B)
denom = np.linalg.norm(ba) * np.linalg.norm(bd)
if denom == 0:
    return 0.0
cosine_angle = np.dot(ba, bd) / denom
return float(np.degrees(np.arccos(np.clip(cosine_angle, -1.0, 1.0))))
```

| ダイアログの列 | 値 |
|---|---|
| distance (px) | 行を画素の縦横比で拡大した、X 画素単位の $\lVert B - C \rVert$。nm には換算しない。 |
| angle (degree) | $\min(\angle ABD,\ \angle ACD)$。一直線に続く 2 断片では約 180°、U ターンでは約 0° になる。 |
| height diff | 2 つの高さ中央値について $\lvert m_1 - m_2 \rvert / \min(m_1, m_2)$。低い方の中央値が正でなければ 0。 |
| 自動 | 4 つのゲート（距離 ≤ `clusters_range`、2 つの角度がともに > `angle_threshold`、高さ差 ≤ `height_diff_ratio`）をすべて満たすかどうか。 |

ゲートは**報告するだけで適用しない**。そのため、角度ゲートが退ける続きも手で
選べる。一覧は `_candidates_for` が並べた順、すなわちすべてのゲートを満たすものを
先に、次に距離の順で返る。

```python
# source: afm_nanofiber_analyzer/fiber_connector.py::connection_candidates
ends, backs = _fragment_end_geometry(
    fibers, params.lookback_length, _aspect_of(image))
medians = _fragment_median_heights(image.calibrated_image, fibers)
reach = _manual_reach(params, radius)
return _candidates_for(index, ends, backs, medians, params, reach)
```

### 5.2 連鎖からフィブリルを組み立てる

連鎖は断片の順序付きリストで、各断片には反転するかどうかのフラグが付いている。
`connect_selection.resolve_plan_chains` は保存されたプランから連鎖を読み、必要なら向きを変えて、
番号の小さい断片から大きい断片へ向かうようにする。キンク規則は中心線を先頭の点から標本化するため、
そうしないと 1 本のフィブリルが 2 通りの向きで保存されたとき別々に判定され、キンク角が異なりうる。
`_build_chain_fiber` は断片を端と端でつなぐ。

```python
# source: afm_nanofiber_analyzer/fiber_connector.py::_build_chain_fiber
long_enough = len(fh) > trim + n_avg
head_trim = trim if (k > 0 and long_enough) else 0
tail_trim = trim if (k < last and long_enough) else 0
...
if xs:
    b_y, b_x = ys[-1], xs[-1]
    c_y, c_x = fy[0], fx[0]
    tail_avg = float(np.mean(hs[-min(n_avg, len(hs)):]))
    head_avg = float(np.mean(fh[:min(n_avg, len(fh))]))
    num_points = max(abs(b_y - c_y), abs(b_x - c_x))
    if num_points > 1:
        bridge_y = np.linspace(b_y, c_y, num=num_points).round().astype(int).tolist()[1:-1]
        bridge_x = np.linspace(b_x, c_x, num=num_points).round().astype(int).tolist()[1:-1]
        ys.extend(bridge_y)
        xs.extend(bridge_x)
        if on_centerline and not pixel_line:
            lys.extend(np.linspace(lys[-1], fly[0], num=num_points).tolist()[1:-1])
            lxs.extend(np.linspace(lxs[-1], flx[0], num=num_points).tolist()[1:-1])
        else:
            lys.extend(bridge_y)
            lxs.extend(bridge_x)
        bridge_h = np.linspace(tail_avg, head_avg, num=num_points).tolist()[1:-1]
        hs.extend(bridge_h)
        rel.extend([False] * len(bridge_h))
        meas.extend([False] * len(bridge_h))
```

1. **切り落とし。** 接合する各端から `trim_points` = 5 点を切り落とし、断片が
   切断された交差のノイズを除く。切り落とすのは、断片が `trim_points` +
   `num_avg_points` より長い場合だけである。両側の切り落としで内側の断片が
   すべて消えてしまう場合は、まず末尾側の切り落としをやめ、それでも足りなければ
   先頭側もやめる。
2. **橋渡し。** 切り落とした 2 つの端の隙間を、直線上の
   $\max(\lvert\Delta\text{row}\rvert, \lvert\Delta\text{col}\rvert) - 2$ 点で
   埋める。これはスケルトントラックと中心線の両方で同時に行い、両者の添字を揃えた
   ままにする。各断片は表示されていた中心線をそのまま保ち、連結によって中心線は
   動かない。`skeleton_pixels` の中心線では、中心線の橋渡しは橋渡しの画素そのもの
   であり、フィブリルは画素鎖のままになる。
3. **橋渡しの高さ。** 隙間の手前の最後の `num_avg_points` = 5 個の高さの平均から、
   隙間の先の最初の 5 個の平均まで、線形に変化させる。橋渡しの点は、信頼できる点
   とも測定値とも扱わない。そのため `reliable` の割合を下げ、その両側 1 幅の標本と
   ともに高さ統計からは外れる（§3.3）が、`length (nm)` には含まれる。

つないだ中心線は、次に `Fiber` になる。

```python
# source: afm_nanofiber_analyzer/fiber_connector.py::_rebuild_connected_fiber
if is_placed_line(kind):
    if is_pixel_chain_line(kind):
        horizon = imp_tools.convert_track_to_distance(
            xtrack, ytrack, size_per_pixel, y_size_per_pixel,
        )
    else:
        horizon = polyline_distance(
            xtrack, ytrack, size_per_pixel, y_size_per_pixel,
        )
...
if is_placed_line(kind):
    aspect = float(getattr(image, "pixel_aspect", 1.0))
    width, width_measured = measure_apparent_width(
        image.calibrated_image, pix_x, pix_y, return_measured=True,
        aspect=aspect,
        peak=getattr(image, "width_peak", WIDTH_PEAK_NEAREST),
        adaptive_range=bool(getattr(image, "width_adaptive", True)),
        symmetric_section=bool(getattr(image, "symmetric_section", True)),
    )
    judged = detector.judge_line(
        line_x, line_y, width, aspect,
        observed=height_measured, judge_bridges=judge_bridges,
    )
    kink_indices, kink_angles = judged.kink_indices, judged.kink_angles
    kink_excess, unjudged_indices = judged.kink_excess, judged.unjudged_indices
    unjudged_reasons = judged.unjudged_reasons
    bridge_excluded_px = judged.bridge_excluded_px
...
ep_indices = np.array([
    i for i, real in zip((0, len(line_x) - 1), end_is_real) if real
], dtype=int)
```

- フィブリルの長さは、つないだ中心線の長さを §2.7 と同じ方法で測ったものである。
- W は、つないだスケルトン画素（橋渡しを含む）の上で測り直す（§2.1）。
- キンクと未判定の折れは、つないだ中心線の上でその W を使い、バンドル自身の
  `kinkangle_deg` と、断片を置いたときの画素の縦横比（§1.2）で判定し直す。断片の切断端のそばにあった折れは、もう端のそばに
  ないので、判定されるようになる。
- 橋渡し部は、高さを測っていない点（`observed=height_measured`）としてキンク規則に
  渡す。折れの区間が橋渡し部にかかる折れを判定するかどうかはユーザーが選ぶ
  （`ConnectParams.judge_bridge_kinks`。GUI04 の「自動連結の設定」ボタンで開くウインドウ
  「ファイバー連結の設定」のチェックボックス
  「継ぎ目の折れもキンクとして判定する」で、既定はオン）。橋渡し部の角は画像で
  見えたものではなく、連結によって生じるためである。この選択は連結のサイドカーに
  保存する。オフのとき、そうした折れは理由 `UNJUDGED_AT_BRIDGE` の未判定の折れと
  して返る（§3.8）。ただし端から 1.5 W 以内の折れは理由 `UNJUDGED_NEAR_END` に
  なる。形式 1.0 のバンドルのスケルトントラックでは、フィブリルを折れ線規則で判定し、
  この設定は効かない。どちらの場合も、規則は橋渡し部がキンクを数える範囲から除く長さ
  （`bridge_excluded_px`）を報告し、キンク密度はそれを分母から除く（§3.9）。

```python
# source: afm_nanofiber_analyzer/kink_detector.py::_bridge_intervals
if observed is None:
    return []
unobserved = ~np.asarray(observed, dtype=bool)
if unobserved.size != arc.size or not unobserved.any():
    return []
edges = np.diff(np.concatenate([[0], unobserved.astype(np.int8), [0]]))
starts = np.nonzero(edges == 1)[0]
stops = np.nonzero(edges == -1)[0] - 1
last = arc.size - 1
return [(float(arc[max(a - 1, 0)]), float(arc[min(b + 1, last)]))
        for a, b in zip(starts, stops)]
```

```python
# source: afm_nanofiber_analyzer/kink_detector.py::KinkDetector.judge_line
...
point_arc = np.concatenate([[0.0], np.cumsum(np.hypot(np.diff(x), np.diff(y)))])
bridges = _bridge_intervals(observed, point_arc)
...
    if not margin <= p <= length - margin:
        unjudged.append((index, UNJUDGED_NEAR_END))
    elif not judge_bridges and any(
            a <= p + c and b >= p - c for a, b in bridges):
        unjudged.append((index, UNJUDGED_AT_BRIDGE))
...
reach = 0.0 if judge_bridges else c
bridge_excluded = _covered_length(
    [(a - reach, b + reach) for a, b in bridges], margin, length - margin)
```
- 端点は最初と最後の点で、それぞれ外側の断片がスケルトン端点で終わっていた場合
  だけ数える（§3.7）。

### 5.3 高さフィルター

GUI04 の高さフィルターは連結のあとに走る。各ファイバーを、`Fiber.height` が指定
した帯に入る連続区間ごとに切り出し（橋渡しの高さも含む）、各区間を
`_rebuild_connected_fiber` で組み立て直す。

```python
# source: afm_nanofiber_analyzer/fiber_connector.py::filter_fibers_by_height
h = np.asarray(fib.height)
lower_cond = (h >= lower_height) if include_lower_limit else (h > lower_height)
upper_cond = (h <= upper_height) if include_upper_limit else (h < upper_height)
in_band = lower_cond & upper_cond
if not in_band.any():
    continue
...
for start, stop in _contiguous_runs(in_band):
    if stop - start < 2:
        continue
```

サブファイバーは親の中心線の一部である。その上で W を測り直し、キンクも判定し直すので、
`Kink count`・`unjudged`・`W (nm)`・キンク密度は親と異なることがある。保持する
橋渡し部は親と同じく判定する。GUI04 は連結の `ConnectParams.judge_bridge_kinks` を
`filter_fibers_by_height` に渡す。サブ
ファイバーの端が本物の端なのは、それが親自身の本物の端である場合だけである。
フィルターの切断で生じた端は切断であり、高さ統計でもそのように扱う（§3.3）。

## 6. このページを最新に保つ

このページはコードを引用している。引用したコードが変わったら、ページを読み直す
必要がある。そうした変更は、次の 3 つの仕組みが捕らえる。

- `scripts/check_gui04_docs.py` は引用するシンボルの一覧（`WATCHED_SYMBOLS`）を
  持ち、すべての検査を実行する。検査内容は、各コード片がシンボルと一致すること、
  監視シンボルがすべて両言語版で引用されていること、両言語版の見出し構造が同じで
  コード片も同一であること、ファイバー一覧の各列に、その列名を見出しに含む §3 の
  小節があること、本文が中心線とスケルトントラックを常に名前で書き分けて
  いること、各シンボルの
  指紋が `tests/gui04_doc_manifest.json` と一致すること、である。
- `.githooks/pre-commit` はこれをステージ済みの内容に対して実行し、指摘があれば
  コミットを止める。指紋だけを更新して、このページのどちらの言語版にも触れない
  コミットも止める。`tests/test_gui04_docs.py` は同じ検査を CI で実行し、そこでは
  省略できない。
- Claude Code フック `.claude/hooks/doc_code_reminder.py` は、AI エージェントが
  監視対象のファイルを編集した直後に走る。その編集で引用中のシンボルの計算内容が
  変わった場合、どの節を更新すべきかをエージェントに伝える。

変更したら、`docs/gui04_measurements.md` と `docs/gui04_measurements.ja.md` の
両方で該当する節とコード片を更新し、指紋を更新する。

```text
.venv\Scripts\python.exe scripts\check_gui04_docs.py --update
```

GUI04 のファイバー一覧に列を追加したら、両言語版の §3 に、その列名を
バッククォートで見出しに含む小節（例：``### 3.12 `new column` ``）を設けて解説する。
概要表に名前を加えるだけでは検査を通らない。

新しいシンボルを引用するときは、先に `WATCHED_SYMBOLS` へ追加する。監視していない
シンボルの引用は検査が拒否するので、引用したコードは常に守られる。
