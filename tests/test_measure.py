# -*- coding: utf-8 -*-
"""
Tests for afm_nanofiber_analyzer/measure.py using the synthetic bent-fiber image.
合成の折れ繊維画像を用いた afm_nanofiber_analyzer/measure.py のテスト。

Like test_pipeline.py, these tests assert physically self-evident properties
of the synthetic input (one fiber, drawn length, drawn height, one kink at the
drawn bend) so they stay valid when algorithm details are tuned.
test_pipeline.py と同様、合成入力の物理的に自明な性質（繊維 1 本・描画した
長さと高さ・描いた折れ目にキンク 1 点）を検証するため、アルゴリズムの調整後も
成立し続ける。

The CSV identity test additionally guarantees that `cli.py measure` and the
GUI04 export path produce byte-identical files, because both call
`afm_nanofiber_analyzer.measure.write_fiber_csv`.
CSV 同一性テストは、`cli.py measure` と GUI04 のエクスポート経路がともに
`afm_nanofiber_analyzer.measure.write_fiber_csv` を呼ぶことで、バイト単位で同一のファイルを
出力することを保証する。
"""

import csv
import os
import shutil

import numpy as np
import pytest

import cli
from afm_nanofiber_analyzer import imp_tools
from afm_nanofiber_analyzer import measure as measure_module
from afm_nanofiber_analyzer.blosc2_io import load_bundle, load_bundle_meta, save_bundle
from afm_nanofiber_analyzer.bundle_schema import (
    APPARENT_WIDTH_KEY, BUNDLE_FORMAT_VERSION, CENTERLINE_KEY, make_spatial_calibration,
)
from afm_nanofiber_analyzer.centerline import DEFAULT_CENTERLINE_METHOD
from afm_nanofiber_analyzer.fiber import Fiber
from afm_nanofiber_analyzer.fiber_tracking_image import FiberTrackingImage
from afm_nanofiber_analyzer.connect_selection import (
    ConnectionPlan,
    connect_path_for,
    plan_from_chains,
    save_connect_plan,
    skeleton_digest,
)
from afm_nanofiber_analyzer.fiber_connector import ConnectParams
from afm_nanofiber_analyzer.fiber_selection import (
    exclusion_path_for, fiber_anchor, fiber_track_pixels, save_exclusions,
)
from afm_nanofiber_analyzer.measure import (
    DEFAULT_CURVATURE_WINDOW_NM,
    FIBER_CSV_COLUMNS,
    PROFILE_CSV_COLUMNS,
    SCALE_SOURCE_ENTERED,
    SCALE_SOURCE_RECORDED,
    FiberStats,
    FIBER_CSV_COLUMNS_V1,
    FIBER_CSV_COLUMNS_V7,
    collect_fiber_curvature,
    collect_fiber_stats,
    collect_fiber_stats_from_csv,
    collect_measure_results,
    compute_fiber_stats,
    contour_length_weights,
    fiber_curvature_profile,
    fiber_judged_length_um,
    fiber_kink_density,
    fiber_mean_curvature,
    fiber_straightness,
    isolated_fiber_flags,
    length_floor_nm,
    load_tracking_image,
    measure_bundle,
    read_fiber_csv,
    read_scan_size_from_bundle,
    skeleton_height_values,
    write_fiber_csv,
    write_heights_csv,
    write_profiles_csv,
    height_sample_mask,
)
from afm_nanofiber_analyzer.pipeline import ProcParams, process_file
from tests.conftest import write_synthetic_fiber_txt

# tophat keeps the test fast; physical assertions do not depend on bg_method.
# 高速な tophat を使う。物理的な検証内容は bg_method に依存しない。
# The kink threshold is 155 degrees rather than the default 150 because the
# rule reads the drawn 146.5 degree bend as a 29 degree turn (151 degrees
# interior), just outside the default; see `test_detects_the_drawn_kink` in
# test_pipeline.py. These tests check measurement and export, which need the
# one drawn kink to be present.
# キンクしきい値を既定の 150 度ではなく 155 度にするのは、規則が描いた 146.5 度の
# 折れを 29 度の回転（内角 151 度）と読み、既定のすぐ外側になるためである
# （test_pipeline.py の `test_detects_the_drawn_kink` 参照）。これらのテストは
# 計測と出力を検査するもので、描いたキンク 1 つが存在する必要がある。
FAST_PARAMS = ProcParams(bg_method="tophat", kinkangle_deg=155.0)

# The scan size refers to the raw 192x192 scan; the calibrator trims the
# analysis arrays to 191x191 and measure_bundle divides by the raw pixel
# count (bundle shape + 1), so scale_um=1.92 gives an exact pixel size of
# 10 nm/px and keeps length assertions easy to read.
# 走査範囲は生の 192x192 スキャンに対する寸法。補正器は解析配列を 191x191 に
# トリミングし、measure_bundle は生スキャンの画素数（バンドル形状 +1）で
# 割るため、scale_um=1.92 でピクセルサイズがちょうど 10 nm/px になり、
# 長さの検証式が読みやすくなる。
SCALE_UM = 1.92
EXPECTED_SIZE_PER_PIXEL = 10.0

# Corrected chain-code step weights used by convert_track_to_distance
# (orthogonal: Kulpa 1977; diagonal: Vossepoel & Smeulders 1982, Table 3).
# Pinned here so an accidental change to the documented constants fails
# these tests.
# convert_track_to_distance が使う補正済みチェーンコード重み
# (直交: Kulpa 1977、斜め: Vossepoel & Smeulders 1982, Table 3)。文書化された
# 定数が誤って変わったらテストが失敗するよう、ここに値を固定する。
STEP_ORTHOGONAL = 0.948
STEP_DIAGONAL = 1.340


@pytest.fixture(scope="module")
def measured(tmp_path_factory):
    """
    Run pipeline + measurement once and share across this module's tests.
    パイプラインと計測を 1 回だけ実行し、本モジュールのテストで共有する。
    """
    tmp_path = tmp_path_factory.mktemp("measure")
    txt = write_synthetic_fiber_txt(tmp_path)
    out_dir = os.path.join(tmp_path, "out")
    os.makedirs(out_dir)
    pipeline_result = process_file(txt, FAST_PARAMS, output_dir=out_dir)
    result = measure_bundle(pipeline_result.bundle_path, scale_um=SCALE_UM)
    return pipeline_result.bundle_path, result


def _auto_plan(bundle_path: str, params: ConnectParams = ConnectParams()):
    """
    Record the connection result the automatic search finds for a bundle.
    バンドルについて自動探索が見つける連結結果を記録する。

    The sidecar stores a result, so a test that wants a connected population
    has to produce one first, exactly as the fiber tracker does before saving.
    サイドカーは結果を保存するため、連結済みの母集団を使うテストはまずそれを作る
    必要がある。保存前のファイバートラッカーと同じ手順である。
    """
    from afm_nanofiber_analyzer.fiber_connector import plan_from_auto_connect

    result = measure_bundle(bundle_path, scale_um=SCALE_UM)
    chains = plan_from_auto_connect(result.image, result.fragments, params)
    return plan_from_chains(result.fragments, chains, params)


def test_pixel_size_follows_gui04_convention(measured):
    """size_per_pixel is scale_nm divided by the raw scan pixel count."""
    _bundle_path, result = measured
    assert result.image.size_per_pixel == pytest.approx(EXPECTED_SIZE_PER_PIXEL)


def test_single_fiber_with_drawn_geometry(measured):
    """The synthetic image yields one fiber with the drawn length and features."""
    _bundle_path, result = measured
    assert len(result.fibers) == 1
    assert len(result.stats) == 1
    s = result.stats[0]

    # The drawn pixel path is ~173 px (axis steps plus diagonal steps), i.e.
    # ~1730 nm naive at 10 nm/px, or ~1640 nm after the chain-code length
    # correction (~x0.948); skeleton end erosion shortens it slightly.
    # 描画した画素経路は約 173 px（軸方向ステップ + 斜めステップ）で、
    # 10 nm/px なら素朴計算で約 1730 nm、チェーンコード長補正（約 x0.948）後は
    # 約 1640 nm。骨格端の侵食でわずかに短くなる。
    assert 1400.0 < s.length_nm < 1800.0

    # The fiber is drawn ~3 nm high; the median must sit near that value.
    # 繊維は高さ約 3 nm で描画されており、中央値はその近傍になるはず。
    assert s.height_median_nm == pytest.approx(3.0, abs=0.7)
    assert s.height_max_nm >= s.height_median_nm
    assert s.height_max_nm < 5.0

    # One unbranched fiber has exactly two endpoints and the one drawn kink.
    # 分岐のない繊維 1 本の端点はちょうど 2 つで、キンクは描いた 1 点のみ。
    assert s.ep_count == 2
    assert s.kink_count == 1
    assert len(s.kink_angles_deg) == 1
    assert s.kink_angles_deg[0] == pytest.approx(147.0, abs=8.0)


def test_stats_match_recomputation_from_fibers(measured):
    """compute_fiber_stats on the returned fibers reproduces result.stats."""
    _bundle_path, result = measured
    # The pixel size is passed because straightness needs it; measure_bundle
    # supplies the same values, so the recomputation must too. The same holds
    # for the image shape, which the frame test and the Miles-Lantuejoul weight
    # need.
    # 直線度がピクセルサイズを必要とするため引き渡す。measure_bundle も同じ値を
    # 与えているので、再計算側も渡さなければ一致しない。画像形状も同様で、枠の
    # 判定と Miles-Lantuejoul 重みがそれを必要とする。
    assert compute_fiber_stats(
        result.fibers,
        result.image.size_per_pixel,
        result.image.y_size_per_pixel,
        frame_shape=result.image.calibrated_image.shape,
    ) == result.stats


def test_load_tracking_image_matches_measure_bundle(measured):
    """The standalone loader rebuilds the same arrays measure_bundle used."""
    bundle_path, result = measured
    image = load_tracking_image(bundle_path, EXPECTED_SIZE_PER_PIXEL)
    np.testing.assert_array_equal(
        image.skeleton_image, result.image.skeleton_image
    )
    np.testing.assert_allclose(
        image.calibrated_image, result.image.calibrated_image
    )
    assert image.size_per_pixel == result.image.size_per_pixel


def test_tracking_rejects_non_two_endpoint_component():
    """A malformed skeleton component fails with a clear tracing error."""
    skeleton = np.zeros((8, 8), dtype=np.uint8)
    skeleton[2, 1:5] = 1
    skeleton[1:5, 3] = 1
    with pytest.raises(ValueError, match="exactly 2 endpoints"):
        imp_tools.tracking(skeleton)


def test_tracking_image_skips_untraceable_components():
    """One untraceable component does not discard traceable fibers."""
    skeleton = np.zeros((24, 24), dtype=np.uint8)
    skeleton[2, 2:16] = 1
    # A closed ring has no endpoints, so it reaches tracking as an
    # untraceable component.
    # 閉じたリングには端点が無いため、追跡不能な成分として tracking に届く。
    skeleton[5, 5:20] = 1
    skeleton[19, 5:20] = 1
    skeleton[5:20, 5] = 1
    skeleton[5:20, 19] = 1

    image = FiberTrackingImage(
        original_AFM=np.zeros_like(skeleton, dtype=float),
        name="mixed",
        size_per_pixel=1.0,
    )
    image.calibrated_image = np.ones_like(skeleton, dtype=float)
    image.skeleton_image = skeleton
    image.ep = imp_tools.endPoints(skeleton)
    image.all_kink_coordinates = (
        np.array([], dtype=np.int64),
        np.array([], dtype=np.int64),
    )
    image.decomposed_point_coordinates = np.zeros((2, 0), dtype=np.int64)
    image.all_kink_angles = np.array([], dtype=float)

    fibers = image.fibers_in_image_parallel(max_workers=1)
    assert len(fibers) == 1
    assert len(image.skipped_fiber_labels) == 1
    assert "exactly 2 endpoints" in image.skipped_fiber_labels[0][1]


def _spur_and_loop_skeleton():
    """
    Draw a fiber with a short spur and a fiber split around a small enclosure.
    短いスパーを持つ繊維と、小さな囲みの周りで二股に分かれる繊維を描く。

    Both lie inside the pipeline's cleanup defaults: the spur (11 px) is
    shorter than `skeletonizer.DEFAULT_SPUR_LENGTH` and the enclosure (45 px)
    smaller than `skeletonizer.DEFAULT_MAX_LOOP_AREA`, so cleaning the skeleton
    again would remove both. The spur keeps 10 px once `imp_tools.remove_bp`
    has cleared its junction, enough to stay a component of its own.
    どちらもパイプラインのクリーニングの既定値の内側にある。スパー（11 px）は
    `skeletonizer.DEFAULT_SPUR_LENGTH` より短く、囲み（45 px）は
    `skeletonizer.DEFAULT_MAX_LOOP_AREA` より小さいので、骨格をもう一度
    クリーニングすると両方とも消える。スパーは `imp_tools.remove_bp` が分岐点を
    除いた後も 10 px 残り、単独の成分として残るのに足りる。
    """
    skel = np.zeros((50, 60), np.uint8)
    skel[10, 5:25] = 1
    skel[10, 36:55] = 1
    skel[7, 25:36] = 1
    skel[13, 25:36] = 1
    skel[7:14, 25] = 1
    skel[7:14, 35] = 1
    skel[28, 5:55] = 1
    skel[29:40, 30] = 1
    return skel


def _write_skeleton_bundle(path, skel, version=BUNDLE_FORMAT_VERSION):
    """
    Save a minimal valid bundle around a hand-drawn skeleton.
    手で描いた骨格を持つ最小の有効バンドルを保存する。
    """
    arrays = {
        "calibrated":   np.ones(skel.shape, np.float64),
        "binarized":    skel.astype(bool),
        "skeletonized": skel,
        "bp":           (imp_tools.branchedPoints(skel) > 0).astype(np.uint8),
        "ep":           (imp_tools.endPoints(skel) > 0).astype(np.uint8),
        "kp":           np.zeros((2, 0), np.int64),
        "dp":           np.zeros((2, 0), np.int64),
        "ka":           np.zeros((0,), np.float64),
    }
    meta = {"version": version}
    if version == BUNDLE_FORMAT_VERSION:
        meta[CENTERLINE_KEY] = DEFAULT_CENTERLINE_METHOD
    save_bundle(path, arrays, vlmeta=meta)


def test_measurement_traces_the_stored_skeleton(tmp_path):
    """
    Measuring a bundle traces its skeleton as stored, loops and spurs included.
    バンドルの計測は、ループやスパーも含めて骨格を保存されたとおりに追跡する。

    Loop collapsing and spur pruning belong to the analysis, which applies the
    settings it ran with (``ProcParams.max_loop_area`` and
    ``ProcParams.spur_length``, where 0 disables each). Repeating them when a
    bundle is measured would override those settings and trace pixels the
    stored skeleton does not hold.
    ループの潰しとスパーの除去は解析の側にあり、解析時の設定
    （``ProcParams.max_loop_area`` と ``ProcParams.spur_length``、0 でそれぞれ
    無効）に従う。計測時に繰り返すと、その設定を上書きし、保存された骨格に
    無い画素を追跡してしまう。
    """
    skel = _spur_and_loop_skeleton()
    bundle = os.path.join(tmp_path, "stored.b2z")
    _write_skeleton_bundle(bundle, skel)

    result = measure_bundle(bundle, scale_um=0.61)
    traced = set().union(*(fiber_track_pixels(f) for f in result.fibers))
    stored = {(int(x), int(y)) for y, x in zip(*np.nonzero(skel))}
    assert traced <= stored
    # The spur's tip and both sides of the enclosure are measured.
    # スパーの先端と、囲みの両側が計測される。
    assert {(30, 39), (30, 7), (30, 13)} <= traced


def test_cli_measure_asks_to_reanalyze_a_format_1_0_bundle(tmp_path, capsys):
    """
    `cli.py measure` asks for a format 1.0 bundle to be re-analyzed.
    `cli.py measure` は形式 1.0 のバンドルに再解析を求める。
    """
    bundle = os.path.join(tmp_path, "old.b2z")
    _write_skeleton_bundle(bundle, _spur_and_loop_skeleton(), version="1.0")
    rc = cli.main([
        "measure", bundle, "--scale-um", "0.61", "--output-dir", str(tmp_path),
    ])
    assert rc == 0
    assert "re-analyze" in capsys.readouterr().err


def test_measure_bundle_rejects_invalid_scale(measured):
    """A non-positive scale must fail loudly instead of producing 0-nm output."""
    bundle_path, _result = measured
    with pytest.raises(ValueError):
        measure_bundle(bundle_path, scale_um=0.0)


def test_convert_track_to_distance_isotropic_corrected_weights():
    """Isotropic steps carry the corrected chain-code weights."""
    # Orthogonal steps count as 0.948 * pixel size, Kulpa's factor for the
    # 5.5% by which the naive weights (1, sqrt(2)) overestimate straight lines
    # averaged over orientations.
    # 直交ステップは 0.948 × ピクセルサイズ。素朴な重み (1, sqrt(2)) が直線の
    # 長さを方位平均で 5.5% 過大評価する分に対する Kulpa の係数である。
    horizon = imp_tools.convert_track_to_distance(
        np.array([0, 1, 2, 3]), np.array([0, 0, 0, 0]), 10.0
    )
    assert horizon[-1] == pytest.approx(3 * STEP_ORTHOGONAL * 10.0)
    # Diagonal steps count as 1.340 * pixel size (instead of sqrt(2)).
    # 斜めステップは sqrt(2) ではなく 1.340 × ピクセルサイズ。
    diag = imp_tools.convert_track_to_distance(
        np.array([0, 1, 2]), np.array([0, 1, 2]), 10.0
    )
    assert diag[-1] == pytest.approx(2 * STEP_DIAGONAL * 10.0)


def test_convert_track_to_distance_anisotropic():
    """Per-axis pixel sizes measure X, Y, and diagonal steps independently."""
    horiz = imp_tools.convert_track_to_distance(
        np.array([0, 1, 2, 3]), np.array([0, 0, 0, 0]), 10.0, 20.0
    )
    assert horiz[-1] == pytest.approx(3 * STEP_ORTHOGONAL * 10.0)  # X steps only
    vert = imp_tools.convert_track_to_distance(
        np.array([0, 0, 0, 0]), np.array([0, 1, 2, 3]), 10.0, 20.0
    )
    assert vert[-1] == pytest.approx(3 * STEP_ORTHOGONAL * 20.0)  # Y steps only
    # Anisotropic diagonal steps scale the Euclidean step by the same
    # correction factor as the isotropic case (1.340 / sqrt(2)).
    # 異方性の斜めステップは、等方の場合と同じ補正係数 (1.340 / sqrt(2)) を
    # ユークリッドステップ長に乗じる。
    diag = imp_tools.convert_track_to_distance(
        np.array([0, 1, 2]), np.array([0, 1, 2]), 10.0, 20.0
    )
    assert diag[-1] == pytest.approx(
        2 * (STEP_DIAGONAL / np.sqrt(2)) * np.hypot(10.0, 20.0)
    )


def test_measure_bundle_anisotropic_scale(measured):
    """A larger Y scale enlarges the Y pixel size and the measured lengths."""
    bundle_path, iso = measured
    aniso = measure_bundle(
        bundle_path, scale_um=SCALE_UM, scale_y_um=2 * SCALE_UM
    )
    # Square 191x191 grid: X pixel size unchanged, Y pixel size doubled.
    assert aniso.image.size_per_pixel == pytest.approx(EXPECTED_SIZE_PER_PIXEL)
    assert aniso.image.y_size_per_pixel == pytest.approx(
        2 * EXPECTED_SIZE_PER_PIXEL
    )
    # The fiber spans both axes, so a larger Y scale must lengthen it.
    assert aniso.stats[0].length_nm > iso.stats[0].length_nm


def test_measure_bundle_rejects_invalid_scale_y(measured):
    """A non-positive Y scale fails loudly like an invalid X scale."""
    bundle_path, _result = measured
    with pytest.raises(ValueError):
        measure_bundle(bundle_path, scale_um=SCALE_UM, scale_y_um=0.0)


# A 15-pixel (14-step) straight line traces reliably, unlike a very short one.
LINE_STEPS = 14


def _write_straight_line_bundle(path, shape, orientation):
    """
    Save a minimal valid bundle with one straight skeleton fiber.
    まっすぐな骨格ファイバー 1 本を持つ最小の有効バンドルを保存する。

    The fiber is a single 15-pixel line (``LINE_STEPS`` unit steps) along one
    axis on a flat height image, so its centerline stays on the pixel row or
    column and its physical length is a closed-form ``LINE_STEPS *
    per_axis_pixel_size`` — ideal for asserting per-axis pixel-size
    derivation on non-square arrays without pipeline noise. The bundle is
    written at the current format, so the fiber is measured along the
    centerline, whose length is the plain Euclidean one.
    ファイバーは平坦な高さ画像上の単一軸方向の 15 画素直線（``LINE_STEPS``
    ステップ）で、中心線は画素の行または列の上に留まり、物理長は
    ``LINE_STEPS * 軸別ピクセルサイズ`` の閉形式になる。パイプライン由来の
    ばらつき無しに非正方配列での軸別ピクセルサイズ導出を検証するのに適する。
    バンドルは現行形式で書くため、ファイバーは中心線に沿って計測され、その長さは
    単純なユークリッド長である。
    """
    skel = np.zeros(shape, np.uint8)
    ep = np.zeros(shape, np.uint8)
    if orientation == "horizontal":
        skel[5, 5:5 + LINE_STEPS + 1] = 1
        ep[5, 5] = ep[5, 5 + LINE_STEPS] = 1
    else:  # vertical
        skel[5:5 + LINE_STEPS + 1, 5] = 1
        ep[5, 5] = ep[5 + LINE_STEPS, 5] = 1
    arrays = {
        "calibrated":   np.ones(shape, np.float64),
        "binarized":    skel.astype(bool),
        "skeletonized": skel,
        "bp":           np.zeros(shape, np.uint8),
        "ep":           ep,
        "kp":           np.zeros((2, 0), np.int64),
        "dp":           np.zeros((2, 0), np.int64),
        "ka":           np.zeros((0,), np.float64),
    }
    save_bundle(path, arrays, vlmeta={
        "version": BUNDLE_FORMAT_VERSION, CENTERLINE_KEY: DEFAULT_CENTERLINE_METHOD,
    })


def test_measure_bundle_non_square_horizontal_uses_width_scale(tmp_path):
    """On a tall (H>W) array, a horizontal fiber's length uses X = scale/width."""
    # 40 rows x 30 cols: the old max(H,W) convention would wrongly divide by 40.
    bundle = os.path.join(tmp_path, "h.b2z")
    _write_straight_line_bundle(bundle, shape=(40, 30), orientation="horizontal")

    result = measure_bundle(bundle, scale_um=3.1, scale_y_um=5.0)
    assert result.image.calibrated_image.shape == (40, 30)
    assert len(result.fibers) == 1
    # x_px = 3.1 um * 1000 / (30 + 1) raw cols = 100 nm/px;
    # 14 unit steps along the centerline -> 1400 nm.
    # The Y scale (5.0) must not affect a purely horizontal fiber.
    assert result.stats[0].length_nm == pytest.approx(100.0 * LINE_STEPS)


def test_measure_bundle_non_square_vertical_uses_height_scale(tmp_path):
    """On a wide (W>H) array, a vertical fiber's length uses Y = scale/height."""
    bundle = os.path.join(tmp_path, "v.b2z")
    _write_straight_line_bundle(bundle, shape=(30, 40), orientation="vertical")

    result = measure_bundle(bundle, scale_um=5.0, scale_y_um=3.1)
    assert result.image.calibrated_image.shape == (30, 40)
    assert len(result.fibers) == 1
    # y_px = 3.1 um * 1000 / (30 + 1) raw rows = 100 nm/px;
    # 14 unit steps along the centerline -> 1400 nm.
    # The X scale (5.0) must not affect a purely vertical fiber.
    assert result.stats[0].length_nm == pytest.approx(100.0 * LINE_STEPS)


def test_fiber_csv_schema_and_values(measured, tmp_path):
    """write_fiber_csv emits the documented columns with parseable values."""
    _bundle_path, result = measured
    csv_path = os.path.join(tmp_path, "fibers.csv")
    write_fiber_csv(csv_path, result.stats)

    with open(csv_path, "r", encoding="utf-8-sig", newline="") as f:
        rows = list(csv.reader(f))
    assert rows[0] == list(FIBER_CSV_COLUMNS)
    assert len(rows) == 1 + len(result.stats)

    row = rows[1]
    s = result.stats[0]
    assert int(row[0]) == s.index
    assert float(row[1]) == pytest.approx(s.length_nm, abs=0.1)
    assert float(row[2]) == pytest.approx(s.height_median_nm, abs=1e-3)
    assert int(row[4]) == s.ep_count
    assert int(row[5]) == s.kink_count
    # Angle list is semicolon-joined degrees with one decimal place.
    # 角度リストはセミコロン区切りの度数値（小数 1 桁）。
    assert float(row[6]) == pytest.approx(s.kink_angles_deg[0], abs=0.1)


def test_cli_measure_writes_identical_csv(measured, tmp_path):
    """`cli.py measure` output is byte-identical to write_fiber_csv output."""
    bundle_path, result = measured

    direct_path = os.path.join(tmp_path, "direct.csv")
    write_fiber_csv(
        direct_path, result.stats, scale_um=result.scale_um,
        scale_y_um=result.scale_y_um, scale_source=result.scale_source,
    )

    out_dir = os.path.join(tmp_path, "cli_out")
    rc = cli.main([
        "measure", bundle_path,
        "--scale-um", str(SCALE_UM),
        "--output-dir", out_dir,
    ])
    assert rc == 0

    stem = os.path.splitext(os.path.basename(bundle_path))[0]
    cli_path = os.path.join(out_dir, stem + "_fibers.csv")
    assert os.path.isfile(cli_path)
    with open(direct_path, "rb") as fa, open(cli_path, "rb") as fb:
        assert fa.read() == fb.read()


def _read_profiles(path):
    """Read a profile CSV into a list of dicts."""
    with open(path, "r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        assert tuple(reader.fieldnames) == PROFILE_CSV_COLUMNS
        return list(reader)


def test_profile_csv_holds_the_plot_data(measured, tmp_path):
    """
    Each fiber's rows are its profile plot's points and samples.
    各ファイバーの行は、そのプロファイル図の点と標本そのものである。

    The used samples give back the table's median height, so a reader of the
    file reaches the same statistic GUI04 shows.
    使われる標本から一覧の高さ中央値が再現され、ファイルの読み手は GUI04 が
    示すのと同じ統計値に到達できる。
    """
    bundle_path, result = measured
    assert result.fibers
    path = os.path.join(tmp_path, "profiles.csv")
    written = write_profiles_csv(path, [(
        "scan.b2z", list(enumerate(result.fibers)),
        (result.scale_um, result.scale_y_um, result.scale_source),
    )])
    assert written == len(result.fibers)
    rows = _read_profiles(path)
    assert len(rows) == sum(len(f.horizon) for f in result.fibers)

    for i, fiber in enumerate(result.fibers):
        mine = [r for r in rows if int(r["fiber_index"]) == i]
        assert [int(r["point_index"]) for r in mine] == list(range(len(fiber.horizon)))
        assert np.allclose([float(r["length_nm"]) for r in mine], fiber.horizon,
                           rtol=1e-5, atol=1e-6)
        heights = np.array([float(r["height_nm"]) for r in mine])
        assert np.allclose(heights, fiber.height, rtol=1e-5, atol=1e-6)
        used = np.array([r["used_in_stats"] == "1" for r in mine])
        assert np.array_equal(used, height_sample_mask(fiber))
        kinks = [int(r["point_index"]) for r in mine if r["kink"] == "1"]
        assert kinks == sorted(int(k) for k in fiber.kink_indices)
        if used.any():
            assert float(np.median(heights[used])) == pytest.approx(
                result.stats[i].height_median_nm, rel=1e-4)
        assert {r["scale_source"] for r in mine} == {result.scale_source}


def test_cli_profiles_writes_identical_csv(measured, tmp_path):
    """`cli.py profiles` output is byte-identical to write_profiles_csv output."""
    bundle_path, result = measured
    direct_path = os.path.join(tmp_path, "direct.csv")
    write_profiles_csv(direct_path, [(
        os.path.basename(bundle_path), list(enumerate(result.fibers)),
        (result.scale_um, result.scale_y_um, result.scale_source),
    )])

    cli_path = os.path.join(tmp_path, "cli.csv")
    rc = cli.main([
        "profiles", bundle_path, "--scale-um", str(SCALE_UM), "--output", cli_path,
    ])
    assert rc == 0
    with open(direct_path, "rb") as fa, open(cli_path, "rb") as fb:
        assert fa.read() == fb.read()


def test_cli_profiles_applies_the_exclusion_sidecar_only_when_curated(
    measured, tmp_path,
):
    """
    `--curated` drops the excluded fiber; without it every fiber is written.
    `--curated` 指定時は除外したファイバーを外し、指定しなければ全ファイバーを書く。
    """
    bundle_path, result = measured
    copied = os.path.join(tmp_path, "copy.b2z")
    shutil.copyfile(bundle_path, copied)
    anchor = fiber_anchor(result.fibers[0])
    save_exclusions(
        exclusion_path_for(copied), "copy.b2z",
        [{"x": anchor[0], "y": anchor[1], "note": "debris"}],
    )

    plain_path = os.path.join(tmp_path, "plain.csv")
    curated_path = os.path.join(tmp_path, "curated.csv")
    assert cli.main(["profiles", copied, "--scale-um", str(SCALE_UM),
                     "--output", plain_path]) == 0
    assert cli.main(["profiles", copied, "--scale-um", str(SCALE_UM),
                     "--curated", "--output", curated_path]) == 0
    plain = {int(r["fiber_index"]) for r in _read_profiles(plain_path)}
    curated = {int(r["fiber_index"]) for r in _read_profiles(curated_path)}
    assert len(plain) == len(result.fibers)
    assert len(curated) == len(result.fibers) - 1

    expected, errors = collect_measure_results(
        [copied], scale_um=SCALE_UM, apply_exclusions=True,
    )
    assert errors == []
    assert len(expected[0][1].fibers) == len(curated)


def test_collect_measure_results_reports_missing_bundle(measured, tmp_path):
    """A missing bundle becomes an error entry; the others are still measured."""
    bundle_path, _result = measured
    missing = os.path.join(tmp_path, "missing.b2z")
    per_bundle, errors = collect_measure_results(
        [bundle_path, missing], scale_um=SCALE_UM,
    )
    assert [p for p, _r in per_bundle] == [bundle_path]
    assert [p for p, _m in errors] == [missing]


def test_skeleton_height_values_counts_and_range(measured):
    """
    Collected heights are the skeleton pixels' and sit near 3 nm.
    収集される高さはスケルトン画素のもので、3 nm 付近に分布する。

    The synthetic image has no branch point, so no pixel is left out and the
    count is that of the skeleton.
    この合成画像には分岐点が無いため外れる画素は無く、件数はスケルトンの画素数に
    等しい。
    """
    bundle_path, _result = measured
    heights, errors = skeleton_height_values([bundle_path])
    assert errors == []

    arrays = load_bundle(bundle_path, keys=["skeletonized", "bp"])
    assert not np.asarray(arrays["bp"]).any()
    assert heights.size == int((arrays["skeletonized"] > 0).sum())
    assert float(np.median(heights)) == pytest.approx(3.0, abs=0.7)


def _crossing_bundle(path, width_px=4.0):
    """
    Write a bundle whose skeleton is two lines crossing at one branch point.
    1 つの分岐点で交差する 2 本の線をスケルトンに持つバンドルを書く。

    The calibrated image is 1 nm along the lines and 3 nm in the 9x9 square
    around the crossing, standing in for the other fiber's skirt.
    補正済み画像は線上で 1 nm、交差の周り 9×9 で 3 nm とし、相手の繊維の裾の
    代わりにする。
    """
    n, c = 41, 20
    skeleton = np.zeros((n, n), dtype=np.uint8)
    skeleton[c, :] = 1
    skeleton[:, c] = 1
    bp = np.zeros_like(skeleton)
    bp[c, c] = 1
    cal = np.ones((n, n), dtype=np.float64)
    cal[c - 4:c + 5, c - 4:c + 5] = 3.0
    meta = {"version": BUNDLE_FORMAT_VERSION, CENTERLINE_KEY: DEFAULT_CENTERLINE_METHOD}
    if width_px is not None:
        meta[APPARENT_WIDTH_KEY] = {"median_px": width_px}
    save_bundle(path, {"calibrated": cal, "skeletonized": skeleton, "bp": bp}, vlmeta=meta)
    return path


def test_skeleton_height_values_leave_out_the_crossing(tmp_path):
    """
    The 3x3 at a branch point and one width along each arm are left out.
    分岐点の 3×3 と、各腕に沿った 1 幅分が外れる。

    Each arm keeps 19 pixels after the 3x3 is cleared; the 4 nearest the
    crossing lie within one width (4 px) of it, which leaves 15 per arm, all
    on the 1 nm line beyond the raised square.
    3×3 を消すと各腕に 19 画素が残り、交差に近い 4 画素は交差から 1 幅（4 px）
    以内にあるため、腕ごとに 15 画素が残る。いずれも持ち上げた正方形の外の 1 nm の
    線上にある。
    """
    path = _crossing_bundle(os.path.join(tmp_path, "cross.b2z"))
    heights, errors = skeleton_height_values([path])
    assert errors == []
    assert heights.size == 4 * 15
    assert np.all(heights == 1.0)


def test_skeleton_height_values_keep_the_crossing_arms_without_a_width(tmp_path):
    """
    A bundle that records no width keeps every pixel but the cleared 3x3.
    幅を記録していないバンドルでは、消した 3×3 以外の画素をすべて残す。
    """
    path = _crossing_bundle(os.path.join(tmp_path, "cross.b2z"), width_px=None)
    heights, errors = skeleton_height_values([path])
    assert errors == []
    assert heights.size == 4 * 19


def test_skeleton_height_values_drop_the_excluded_piece(tmp_path):
    """
    An exclusion anchor drops the piece of skeleton that holds it.
    除外アンカーは、それを含むスケルトンの断片を外す。
    """
    path = _crossing_bundle(os.path.join(tmp_path, "cross.b2z"))
    save_exclusions(exclusion_path_for(path), "cross.b2z",
                    [{"x": 5, "y": 20, "note": "debris"}])
    report = []
    heights, errors = skeleton_height_values(
        [path], apply_exclusions=True, curation_report=report)
    assert errors == []
    assert heights.size == 3 * 15
    assert report == [(path, 4, 3, 3)]


def test_skeleton_height_values_applies_the_exclusion_sidecar(measured, tmp_path):
    """
    Excluding the only fiber empties the pixel-unit height population.
    唯一のファイバーを除外すると、画素単位の高さ母集団が空になる。
    """
    bundle_path, result = measured
    copied = os.path.join(tmp_path, "copy.b2z")
    shutil.copyfile(bundle_path, copied)

    anchor = fiber_anchor(result.fibers[0])
    save_exclusions(
        exclusion_path_for(copied), "copy.b2z",
        [{"x": anchor[0], "y": anchor[1], "note": "debris"}],
    )

    plain, _errors = skeleton_height_values([copied])
    curated, _errors2 = skeleton_height_values([copied], apply_exclusions=True)
    assert plain.size > 0
    assert curated.size == 0


@pytest.mark.parametrize("same_skeleton", [True, False])
def test_exclusions_saved_for_another_skeleton_are_refused(
    measured, tmp_path, same_skeleton
):
    """
    Exclusions alone are refused once the bundle's skeleton has changed.
    バンドルの細線化画像が変わった後は、除外だけを適用する場合も拒否する。

    An exclusion names a pixel and records no skeleton, so after a re-analysis
    it would exclude whatever now lies there. The connection file saved with it
    records the skeleton, and it is checked even when only the exclusions are
    applied, by both collectors that read them. With the recorded skeleton
    unchanged the exclusion applies as before.
    除外は画素を指し、細線化画像を記録しないため、再解析の後はそこにあるものを
    何でも除外してしまう。一緒に保存した連結ファイルが細線化画像を記録している
    ので、除外だけを適用する場合も、除外を読む 2 つのコレクタの両方でそれを
    確かめる。記録した細線化画像が変わっていなければ、除外は従来どおり適用される。
    """
    bundle_path, result = measured
    copied = os.path.join(tmp_path, "copy.b2z")
    shutil.copyfile(bundle_path, copied)
    anchor = fiber_anchor(result.fibers[0])
    save_exclusions(
        exclusion_path_for(copied), "copy.b2z",
        [{"x": anchor[0], "y": anchor[1], "note": "debris"}],
    )
    digest = (skeleton_digest(load_bundle(copied, keys=["skeletonized"])["skeletonized"])
              if same_skeleton else "sha256:another-skeleton")
    save_connect_plan(connect_path_for(copied), "copy.b2z",
                      ConnectionPlan(skeleton_digest=digest))

    measured_fibers, errors = collect_measure_results(
        [copied], scale_um=SCALE_UM, apply_exclusions=True,
    )
    heights, height_errors = skeleton_height_values([copied], apply_exclusions=True)

    if same_skeleton:
        assert errors == [] and height_errors == []
        assert len(measured_fibers[0][1].fibers) == len(result.fibers) - 1
        assert heights.size == 0
    else:
        assert measured_fibers == [] and heights.size == 0
        for found in (errors, height_errors):
            assert [path for path, _message in found] == [copied]
            assert "re-analyzed" in found[0][1]


def test_skeleton_height_values_ignore_the_connection_sidecar(measured, tmp_path):
    """
    A saved connection changes no skeleton-pixel height.
    保存済みの連結は、スケルトン画素の高さを 1 つも変えない。

    A connection adds only interpolated bridge heights, which are not image
    samples.
    連結が加えるのは補間した橋渡しの高さだけで、画像の標本ではない。
    """
    bundle_path, _result = measured
    copied = os.path.join(tmp_path, "copy.b2z")
    shutil.copyfile(bundle_path, copied)
    save_connect_plan(connect_path_for(copied), "copy.b2z", _auto_plan(copied))

    connected, errors = skeleton_height_values([copied], apply_connection=True)
    plain, _errors = skeleton_height_values([copied])
    assert errors == []
    assert np.array_equal(connected, plain)


def test_skeleton_height_values_needs_no_recorded_scan_size(measured, tmp_path):
    """
    Heights are measurable on a bundle that records no scan size.
    走査範囲を記録していないバンドルでも高さは計測できる。

    Heights do not depend on the pixel size, which keeps working the one
    combination that GUI03 offers for bundles predating the scan-size
    contract.
    高さはピクセルサイズに依存しないため、走査範囲契約より前のバンドルに対して
    GUI03 が提供する唯一の組み合わせが動き続ける。
    """
    bundle_path, _result = measured
    stripped = os.path.join(tmp_path, "no_scan_size.b2z")
    save_bundle(
        stripped, load_bundle(bundle_path),
        vlmeta={"version": BUNDLE_FORMAT_VERSION,
                CENTERLINE_KEY: DEFAULT_CENTERLINE_METHOD},
    )
    assert read_scan_size_from_bundle(stripped) is None

    heights, errors = skeleton_height_values([stripped])
    assert errors == []
    reference, _errors = skeleton_height_values([bundle_path])
    assert np.allclose(np.sort(heights), np.sort(reference))


def test_collect_fiber_stats_honors_the_connection_sidecar(measured, tmp_path):
    """
    `apply_connection` reproduces a direct `connect_fibers=True` measurement.
    `apply_connection` は `connect_fibers=True` を直接指定した計測を再現する。

    Without a sidecar nothing changes, so an existing file is the only thing
    that can alter what `cli.py measure` reports.
    サイドカーが無ければ何も変わらない。`cli.py measure` の報告内容を変え得るのは
    既存のファイルだけである。
    """
    bundle_path, _result = measured
    copied = os.path.join(tmp_path, "copy.b2z")
    shutil.copyfile(bundle_path, copied)

    no_sidecar, _e1 = collect_fiber_stats(
        [copied], scale_um=SCALE_UM, apply_connection=True,
    )
    plain, _e2 = collect_fiber_stats([copied], scale_um=SCALE_UM)
    assert [s.length_nm for s in no_sidecar[0][1]] == \
        [s.length_nm for s in plain[0][1]]

    plan = _auto_plan(copied)
    save_connect_plan(connect_path_for(copied), "copy.b2z", plan)
    connected, _e3 = collect_fiber_stats(
        [copied], scale_um=SCALE_UM, apply_connection=True,
    )
    direct = measure_bundle(copied, scale_um=SCALE_UM, plan=plan)
    assert [s.length_nm for s in connected[0][1]] == \
        [s.length_nm for s in direct.stats]


def test_a_sidecar_connecting_nothing_measures_fragments(measured, tmp_path):
    """
    A sidecar recording "nothing connects" measures as no sidecar does.
    「何も繋がらない」と記録したサイドカーは、サイドカー無しと同じ計測結果になる。
    """
    bundle_path, _result = measured
    copied = os.path.join(tmp_path, "copy.b2z")
    shutil.copyfile(bundle_path, copied)
    save_connect_plan(
        connect_path_for(copied), "copy.b2z", ConnectionPlan(),
    )

    off, _e1 = collect_fiber_stats(
        [copied], scale_um=SCALE_UM, apply_connection=True,
    )
    plain, _e2 = collect_fiber_stats([copied], scale_um=SCALE_UM)
    assert [s.length_nm for s in off[0][1]] == [s.length_nm for s in plain[0][1]]


def test_skeleton_height_values_reports_missing_bundle(measured, tmp_path):
    """A missing bundle yields one error entry and no height values."""
    missing = os.path.join(tmp_path, "missing.b2z")
    heights, errors = skeleton_height_values([missing])
    assert heights.size == 0
    assert len(errors) == 1
    assert errors[0][0] == missing


def test_partial_failure_keeps_other_bundles(measured, tmp_path):
    """One unreadable bundle does not discard heights from readable ones."""
    bundle_path, _result = measured
    missing = os.path.join(tmp_path, "missing.b2z")
    heights, errors = skeleton_height_values([missing, bundle_path])
    assert heights.size > 0
    assert len(errors) == 1


def test_collect_fiber_stats_matches_measure_bundle(measured):
    """Collecting one bundle reproduces the statistics measure_bundle returns."""
    bundle_path, result = measured
    per_bundle, errors = collect_fiber_stats([bundle_path], scale_um=SCALE_UM)
    assert errors == []
    assert len(per_bundle) == 1
    path, stats = per_bundle[0]
    assert path == bundle_path
    assert stats == result.stats


def test_collect_fiber_stats_keeps_bundles_separate(measured):
    """Each input path yields its own entry, so per-image aggregation is possible."""
    bundle_path, _result = measured
    per_bundle, errors = collect_fiber_stats(
        [bundle_path, bundle_path], scale_um=SCALE_UM,
    )
    assert errors == []
    assert len(per_bundle) == 2
    assert [len(stats) for _p, stats in per_bundle] == [1, 1]


def test_collect_fiber_stats_reports_bundle_without_scan_size(measured):
    """A bundle with no recorded scan size errors instead of raising."""
    bundle_path, _result = measured
    # The synthetic fixture is processed from a header-less text file, so the
    # bundle stores no scan size and the length scale cannot be resolved.
    # 合成データはヘッダの無いテキストから処理されるためバンドルに走査範囲が
    # 無く、長さのスケールを解決できない。
    per_bundle, errors = collect_fiber_stats([bundle_path])
    assert per_bundle == []
    assert len(errors) == 1
    assert errors[0][0] == bundle_path
    assert "scale_um" in errors[0][1]


def test_collect_fiber_stats_partial_failure(measured, tmp_path):
    """One unreadable bundle does not discard statistics from readable ones."""
    bundle_path, _result = measured
    missing = os.path.join(tmp_path, "missing.b2z")
    per_bundle, errors = collect_fiber_stats(
        [missing, bundle_path], scale_um=SCALE_UM,
    )
    assert len(per_bundle) == 1
    assert per_bundle[0][0] == bundle_path
    assert len(errors) == 1
    assert errors[0][0] == missing


def test_contour_length_weights_sum_to_fiber_length(measured):
    """Per-point weights add up to exactly the fiber's contour length."""
    _bundle_path, result = measured
    fiber = result.fibers[0]
    weights = contour_length_weights(fiber.horizon)
    assert weights.shape == fiber.height.shape
    assert float(weights.sum()) == pytest.approx(float(fiber.length))
    # Diagonal skeleton steps are longer than orthogonal ones, so equal
    # weights would be wrong; the spread is what length weighting corrects.
    # 斜めの骨格ステップは直交ステップより長いため、重みが一様では誤りになる。
    # このばらつきこそ長さ重み付けが補正する対象である。
    assert weights.max() > weights.min()


def test_contour_length_weights_single_point_fiber():
    """A one-point track represents no contour length and weighs zero."""
    assert contour_length_weights(np.array([0.0])).tolist() == [0.0]


class _StraightTrack:
    """Minimal stand-in exposing the track and length straightness reads."""

    def __init__(self, xs, ys, length):
        self.xtrack = np.asarray(xs)
        self.ytrack = np.asarray(ys)
        self.length = length


def _chain_code_length(xs, ys, spp):
    return float(imp_tools.convert_track_to_distance(xs, ys, spp, spp)[-1])


@pytest.mark.parametrize("name,xs,ys", [
    ("horizontal", np.arange(51), np.zeros(51, dtype=int)),
    ("vertical", np.zeros(51, dtype=int), np.arange(51)),
    ("diagonal", np.arange(51), np.arange(51)),
])
def test_straight_tracks_have_straightness_one(name, xs, ys):
    """
    A perfectly straight track reads exactly 1.0 in any direction.
    完全な直線トラックは、どの向きでもちょうど 1.0 になる。

    The Euclidean chord over the corrected chain-code length would give about
    1.055 instead, because that metric reports a straight digitised path as
    roughly 5% shorter than its chord. Measuring the reference line the same
    way is what puts straightness on a readable scale.
    ユークリッド弦を補正済みチェーンコード長で割ると約 1.055 になる。この尺度は
    離散化された直線経路を弦より約 5% 短く報告するためである。基準線を同じ方法で
    測ることが、直線度を読める尺度に載せている。
    """
    spp = 10.0
    length = _chain_code_length(xs, ys, spp)
    assert fiber_straightness(
        _StraightTrack(xs, ys, length), spp
    ) == pytest.approx(1.0, abs=1e-9)


def test_curved_track_is_less_straight_than_a_line():
    """A digitised semicircle falls well below a straight track."""
    theta = np.linspace(0.0, np.pi, 200)
    xs = np.rint(50 + 40 * np.cos(theta)).astype(int)
    ys = np.rint(50 + 40 * np.sin(theta)).astype(int)
    keep = np.concatenate([[True], (np.abs(np.diff(xs)) + np.abs(np.diff(ys))) > 0])
    xs, ys = xs[keep], ys[keep]
    value = fiber_straightness(_StraightTrack(xs, ys, _chain_code_length(xs, ys, 10.0)), 10.0)
    assert 0.4 < value < 0.8


def test_closed_track_has_zero_straightness():
    """A track returning to its start has no straight-line extent."""
    xs = np.array([10, 11, 12, 11, 10])
    ys = np.array([10, 11, 10, 9, 10])
    assert fiber_straightness(_StraightTrack(xs, ys, 100.0), 10.0) == 0.0


def test_straightness_is_bounded_on_a_real_bundle(measured):
    """Every measured fiber lands in [0, 1]."""
    _bundle_path, result = measured
    values = [s.straightness for s in result.stats]
    assert values
    assert all(0.0 <= v <= 1.0 + 1e-9 for v in values)


def test_straightness_is_undefined_without_a_pixel_size(measured):
    """Omitting the scale leaves straightness undefined, not zero."""
    _bundle_path, result = measured
    stats = compute_fiber_stats(result.fibers)
    assert all(np.isnan(s.straightness) for s in stats)
    # Every other statistic is unaffected by the missing scale.
    # 他の統計値はスケールが無くても影響を受けない。
    assert [s.length_nm for s in stats] == [s.length_nm for s in result.stats]


def test_read_fiber_csv_accepts_the_released_column_set(measured, tmp_path):
    """
    A CSV written before straightness existed still reads.
    straightness 追加前に書かれた CSV も引き続き読める。

    That file is how a curated fiber population travels from GUI04 to GUI03,
    so rejecting an older export would strand work that is still valid for
    every other column.
    このファイルはキュレーション済みのファイバー母集団が GUI04 から GUI03 へ
    渡る経路であり、古い出力を拒否すると、他の全列については依然として有効な
    作業を無駄にしてしまう。
    """
    _bundle_path, result = measured
    path = os.path.join(tmp_path, "legacy_fibers.csv")
    with open(path, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.writer(f)
        writer.writerow(list(FIBER_CSV_COLUMNS_V1))
        for s in result.stats:
            writer.writerow([
                s.index, f"{s.length_nm:.1f}", f"{s.height_median_nm:.3f}",
                f"{s.height_max_nm:.3f}", s.ep_count, s.kink_count,
                ";".join(f"{a:.1f}" for a in s.kink_angles_deg),
            ])

    restored = read_fiber_csv(path)
    assert len(restored) == len(result.stats)
    assert all(np.isnan(s.straightness) for s in restored)
    assert restored[0].length_nm == pytest.approx(result.stats[0].length_nm, abs=0.05)


def _digitised_arc(radius_px, spp):
    """Digitise a quarter circle the way a skeleton would."""
    span = np.pi / 2.0
    theta = np.linspace(0.0, span, int(radius_px * span * 4) + 2)
    xs = np.rint(radius_px * np.cos(theta)).astype(int) + radius_px + 2
    ys = np.rint(radius_px * np.sin(theta)).astype(int) + 2
    keep = np.concatenate([[True], (np.abs(np.diff(xs)) + np.abs(np.diff(ys))) > 0])
    return _ArcTrack(xs[keep].astype(float), ys[keep].astype(float), spp)


class _ArcTrack:
    """Minimal stand-in exposing the track and horizon curvature reads."""

    def __init__(self, xs, ys, spp):
        self.xtrack = xs
        self.ytrack = ys
        self.horizon = imp_tools.convert_track_to_distance(xs, ys, spp, spp)


def test_curvature_of_a_straight_track_is_zero():
    """A digitised straight line has no curvature at any window."""
    spp = 2.0
    track = _ArcTrack(np.arange(400.0), np.zeros(400), spp)
    for window in (50.0, 100.0, 200.0):
        profile = fiber_curvature_profile(track, spp, spp, window_nm=window)
        assert profile.size > 0
        assert float(np.max(profile)) == pytest.approx(0.0, abs=1e-9)


def test_curvature_recovers_a_known_radius():
    """
    A digitised arc of radius R measures close to 1/R.
    半径 R の離散化円弧は 1/R に近い値として測られる。

    The residual is the contour-length metric over-measuring a strongly
    curved digitised path, not the turning angle, which is exact. The
    tolerance is wide enough to accept that documented bias and narrow enough
    to fail if the estimator loses its factor of two again: dividing by the
    whole window instead of the half-window separating the two chord
    midpoints reported half the true curvature.
    残差は、回転角ではなく、輪郭長の尺度が強く曲がった離散化経路を過大に測ること
    に由来する。回転角は厳密である。許容幅は、その文書化された偏りを受け入れつつ、
    推定量が再び 2 倍の係数を失えば失敗する程度に狭くしてある。2 つの弦の中点を
    隔てる半窓ではなく窓全体で割ると、真の曲率の半分を報告してしまう。
    """
    spp = 1.953
    for radius_px in (100, 250):
        radius_um = radius_px * spp / 1000.0
        expected = 1.0 / radius_um
        arc = _digitised_arc(radius_px, spp)
        measured = float(np.median(
            fiber_curvature_profile(arc, spp, spp, window_nm=100.0)
        ))
        assert measured == pytest.approx(expected, rel=0.30)


def test_curvature_window_below_the_pixel_scale_is_noise():
    """
    A window of a few pixels reads the quantisation, not the true curvature.
    数画素の窓は、真の曲率ではなく量子化を読む。

    Skeleton steps are orthogonal or diagonal only, so the turn between
    consecutive steps is quantised to multiples of 45 degrees. This is why the
    estimator takes a window at all, and why the default is not smaller.
    骨格のステップは直交か斜めのみであり、連続するステップ間の回転は 45 度の
    倍数に量子化される。推定量が窓を取る理由であり、既定値をこれ以上小さく
    しない理由でもある。
    """
    spp = 1.953
    tight = float(np.median(fiber_curvature_profile(
        _digitised_arc(100, spp), spp, spp, window_nm=20.0)))
    gentle = float(np.median(fiber_curvature_profile(
        _digitised_arc(250, spp), spp, spp, window_nm=20.0)))
    # The true curvatures differ by a factor of 2.5; the readings differ by far
    # less, and the gentler arc reads several times too curved.
    # 真の曲率は 2.5 倍違うが、読みの違いははるかに小さく、緩い円弧は何倍も
    # 曲がって読まれる。
    true_gentle = 1000.0 / (250 * spp)
    assert tight / gentle < 1.5
    assert gentle > 3.0 * true_gentle


def test_curvature_window_quantisation_belongs_to_pixel_chains():
    """
    A line whose steps are not pixel steps reads 1/R even at a 20 nm window.
    画素の一歩に縛られない線は、20 nm の窓でも 1/R を読む。

    The quantisation of the test above comes from the pixel chain's steps,
    which is why GUI03's curvature-window tooltip names the pixel-chain lines
    only: the same arcs sampled off the pixel grid, as a placed centerline
    is, read their true curvature.
    上のテストの量子化は画素の連鎖の一歩から生じる。GUI03 の曲率窓のツールチップが
    画素の連鎖の線だけを挙げるのはこのためで、配置した中心線のように画素格子から
    外れて標本化した同じ円弧は、真の曲率を読む。
    """
    from types import SimpleNamespace

    from afm_nanofiber_analyzer.centerline import polyline_distance

    spp = 1.953
    for radius_px in (100, 250):
        chain = _digitised_arc(radius_px, spp)
        cx, cy = radius_px + 2, 2
        angle = np.arctan2(chain.ytrack - cy, chain.xtrack - cx)
        line = SimpleNamespace(
            xtrack=cx + radius_px * np.cos(angle),
            ytrack=cy + radius_px * np.sin(angle),
        )
        line.horizon = polyline_distance(line.xtrack, line.ytrack, spp)
        measured = float(np.median(
            fiber_curvature_profile(line, spp, spp, window_nm=20.0)))
        assert measured == pytest.approx(1000.0 / (radius_px * spp), rel=0.01)


def test_curvature_is_empty_for_a_fiber_shorter_than_the_window():
    """A fiber that cannot span the window yields no curvature at all."""
    spp = 2.0
    short = _ArcTrack(np.arange(10.0), np.zeros(10), spp)
    assert fiber_curvature_profile(short, spp, spp, window_nm=500.0).size == 0


def test_curvature_leaves_out_windows_that_reach_a_bridge():
    """
    The corners a connector bridge makes do not enter the curvature.
    連結の橋渡し部が作る角は曲率に入らない。

    Two straight fragments on one line, joined by a bridge that steps sideways,
    turn only at the bridge's ends; every window that reaches the bridge is left
    out, so what remains reads straight.
    同じ直線上の 2 つの断片を、横にずれる橋渡し部でつなぐと、回転は橋渡し部の
    両端にしかない。橋渡し部にかかる窓はすべて除くので、残りはまっすぐと読む。
    """
    spp = 2.0
    xs = np.arange(300.0)
    ys = np.where(xs < 140, 0.0, 6.0)
    ys[140:160] = np.linspace(0.0, 6.0, 20)
    track = _ArcTrack(xs, ys, spp)
    assert float(np.max(fiber_curvature_profile(track, spp, spp))) > 1.0
    observed = np.ones(xs.size, dtype=bool)
    observed[140:160] = False
    track.height_measured = observed
    profile = fiber_curvature_profile(track, spp, spp)
    assert profile.size > 0
    assert float(np.max(profile)) == pytest.approx(0.0, abs=1e-9)


def test_kink_density_of_a_kinkless_fiber_is_zero():
    """
    A fiber with no kink has a real density of zero.
    キンクの無いファイバーの密度は 0 という実在の値を持つ。

    Zero kinks over a measured contour length is a density that was genuinely
    measured, not a missing value.
    計測済みの輪郭長に対するキンク 0 本は、欠測ではなく実際に計測された密度である。
    """
    kinkless = FiberStats(
        index=0, length_nm=1000.0, height_median_nm=1.0, height_max_nm=2.0,
        ep_count=2, kink_count=0, kink_angles_deg=(), straightness=1.0,
    )
    assert fiber_kink_density(kinkless) == 0.0

    kinked = FiberStats(
        index=1, length_nm=2000.0, height_median_nm=1.0, height_max_nm=2.0,
        ep_count=2, kink_count=3, kink_angles_deg=(100.0, 120.0, 170.0),
        straightness=0.8,
    )
    assert fiber_kink_density(kinked) == pytest.approx(3.0 / 2.0)


def test_kink_density_divides_by_the_judged_length():
    """
    `fiber_kink_density` and the length GUI03 pools are one definition.
    `fiber_kink_density` と GUI03 がまとめる長さは 1 つの定義である。

    GUI03 divides an image's total kink count by the summed judged length, so
    the per-fiber density must be the kink count over exactly that length, or
    a one-fiber image would read a different density in the two windows.
    GUI03 は画像の総キンク数を判定長の合計で割る。ファイバー単位の密度もちょうど
    その長さで割っていなければ、ファイバー 1 本の画像が 2 つのウインドウで異なる
    密度を示してしまう。
    """
    stat = FiberStats(
        index=0, length_nm=2000.0, height_median_nm=1.0, height_max_nm=2.0,
        ep_count=2, kink_count=2, kink_angles_deg=(150.0, 150.0),
        width_nm=50.0, bridge_excluded_nm=100.0,
    )
    # 2 um less 1.5 widths at each end (0.15 um) and the 0.1 um of bridges.
    # 2 µm から両端の 1.5 幅 (0.15 µm) と橋渡し部 0.1 µm を引く。
    assert fiber_judged_length_um(stat) == pytest.approx(1.75)
    assert fiber_kink_density(stat) == pytest.approx(
        2 / fiber_judged_length_um(stat))
    too_short = FiberStats(
        index=1, length_nm=100.0, height_median_nm=1.0, height_max_nm=2.0,
        ep_count=2, kink_count=0, kink_angles_deg=(), width_nm=50.0,
    )
    assert np.isnan(fiber_judged_length_um(too_short))
    assert np.isnan(fiber_kink_density(too_short))


def test_kink_density_normalises_by_length():
    """The same kink count over twice the contour is half the density."""
    short = FiberStats(
        index=0, length_nm=500.0, height_median_nm=1.0, height_max_nm=2.0,
        ep_count=2, kink_count=4, kink_angles_deg=(90.0,) * 4, straightness=0.9,
    )
    long = FiberStats(
        index=1, length_nm=1000.0, height_median_nm=1.0, height_max_nm=2.0,
        ep_count=2, kink_count=4, kink_angles_deg=(90.0,) * 4, straightness=0.9,
    )
    assert fiber_kink_density(short) == pytest.approx(8.0)
    assert fiber_kink_density(long) == pytest.approx(4.0)
    # A zero-length fiber cannot yield a density and must not divide by zero.
    # 長さ 0 のファイバーは密度を出せず、0 除算も起こしてはならない。
    zero = FiberStats(
        index=2, length_nm=0.0, height_median_nm=1.0, height_max_nm=2.0,
        ep_count=2, kink_count=1, kink_angles_deg=(90.0,), straightness=1.0,
    )
    assert np.isnan(fiber_kink_density(zero))


def test_mean_curvature_is_nan_for_a_fiber_shorter_than_the_window():
    """
    An unmeasurable fiber gives NaN, and a measurable one gives the profile mean.
    計測不能なファイバーは NaN を返し、計測可能なものはプロファイルの平均を返す。

    NaN rather than 0.0 because 0.0 means "perfectly straight", which a caller
    would then average into a population that never measured the fiber at all.
    0.0 は「完全な直線」を意味し、そもそも計測していないファイバーを母集団に
    平均として混ぜてしまうため、0.0 ではなく NaN とする。
    """
    spp = 2.0
    short = _ArcTrack(np.arange(10.0), np.zeros(10), spp)
    assert np.isnan(fiber_mean_curvature(short, spp, spp, window_nm=500.0))

    long_track = _ArcTrack(np.arange(400.0), np.zeros(400), spp)
    profile = fiber_curvature_profile(long_track, spp, spp, window_nm=100.0)
    assert fiber_mean_curvature(
        long_track, spp, spp, window_nm=100.0
    ) == pytest.approx(float(np.mean(profile)))


def test_collect_fiber_curvature_reports_unmeasurable_fibers(measured):
    """A window longer than a fiber leaves its curvature undefined, not zero."""
    bundle_path, result = measured
    per_bundle, errors = collect_fiber_curvature(
        [bundle_path], scale_um=SCALE_UM, curvature_window_nm=100000.0,
    )
    assert errors == []
    _path, curvature = per_bundle[0]
    # One entry per fiber survives, so the caller can count what it lost.
    # ファイバー 1 本につき 1 要素が残るため、呼び出し側は失われた本数を数えられる。
    assert curvature.size == len(result.fibers)
    assert np.all(np.isnan(curvature))


def test_fiber_csv_round_trip(measured, tmp_path):
    """Reading back an exported CSV reproduces the statistics that wrote it."""
    _bundle_path, result = measured
    path = os.path.join(tmp_path, "sample_fibers.csv")
    write_fiber_csv(path, result.stats)
    back = read_fiber_csv(path)

    assert len(back) == len(result.stats)
    for original, restored in zip(result.stats, back):
        assert restored.index == original.index
        # write_fiber_csv formats length to 0.1 nm and heights to 0.001 nm.
        # write_fiber_csv は長さを 0.1 nm、高さを 0.001 nm に丸めて出力する。
        assert restored.length_nm == pytest.approx(original.length_nm, abs=0.05)
        assert restored.height_median_nm == pytest.approx(
            original.height_median_nm, abs=0.0005
        )
        assert restored.ep_count == original.ep_count
        assert restored.kink_count == original.kink_count
        assert len(restored.kink_angles_deg) == len(original.kink_angles_deg)


def test_read_fiber_csv_rejects_a_foreign_csv(tmp_path):
    """A CSV with different columns is reported, not partially read."""
    path = os.path.join(tmp_path, "other.csv")
    with open(path, "w", newline="", encoding="utf-8") as f:
        f.write("bundle,height_nm\na,1.0\n")
    with pytest.raises(ValueError):
        read_fiber_csv(path)


def test_collect_fiber_stats_from_csv_keeps_files_separate(measured, tmp_path):
    """Each CSV becomes its own entry, so per-image aggregation is possible."""
    _bundle_path, result = measured
    paths = []
    for name in ("a_fibers.csv", "b_fibers.csv"):
        path = os.path.join(tmp_path, name)
        write_fiber_csv(path, result.stats)
        paths.append(path)
    missing = os.path.join(tmp_path, "missing_fibers.csv")

    per_file, errors = collect_fiber_stats_from_csv(paths + [missing])
    assert [p for p, _s in per_file] == paths
    assert len(errors) == 1
    assert errors[0][0] == missing


def test_collect_fiber_stats_applies_the_exclusion_sidecar(measured, tmp_path):
    """
    An exclusion sidecar drops its fibers only when asked.
    除外サイドカーは、要求されたときにのみ対象ファイバーを取り除く。

    The default stays off so an existing sidecar cannot silently change what
    `cli.py measure` reports for a bundle nobody asked to curate.
    既定を OFF に保つことで、キュレーションを指示されていないバンドルについて
    既存のサイドカーが `cli.py measure` の報告内容を黙って変えないようにする。
    """
    bundle_path, result = measured
    # Copy the bundle so the shipped test data never gains a sidecar.
    # 同梱テストデータにサイドカーを作らないよう、バンドルを複製して使う。
    copied = os.path.join(tmp_path, "copy.b2z")
    shutil.copyfile(bundle_path, copied)

    anchor = fiber_anchor(result.fibers[0])
    save_exclusions(
        exclusion_path_for(copied), "copy.b2z",
        [{"x": anchor[0], "y": anchor[1], "note": "debris"}],
    )

    plain, _errors = collect_fiber_stats([copied], scale_um=SCALE_UM)
    curated, _errors2 = collect_fiber_stats(
        [copied], scale_um=SCALE_UM, apply_exclusions=True,
    )
    assert len(curated[0][1]) == len(plain[0][1]) - 1
    # Retained fibers are renumbered, matching GUI04's export.
    # 残ったファイバーは採番し直され、GUI04 の出力と一致する。
    assert [s.index for s in curated[0][1]] == list(range(len(curated[0][1])))


def test_collectors_reuse_a_measurement_until_its_inputs_change(
        measured, tmp_path, monkeypatch):
    """
    A cached bundle is not traced again until the bundle, a sidecar or a setting changes.
    キャッシュしたバンドルは、バンドル・サイドカー・設定が変わるまで追跡し直さない。

    GUI03 keeps the cache between runs so switching the quantity, the unit or
    the frame mode reads the same fibers; a curation saved since must not be
    answered from the old measurement.
    GUI03 は実行の間でキャッシュを保持し、計測量・集計単位・枠の扱いを切り替えても
    同じファイバーを読む。その後に保存したキュレーションに、古い計測で答えては
    ならない。
    """
    bundle_path, result = measured
    copied = os.path.join(tmp_path, "copy.b2z")
    shutil.copyfile(bundle_path, copied)

    calls = []
    real = measure_module.measure_bundle

    def counting(*args, **kwargs):
        calls.append(args[0])
        return real(*args, **kwargs)

    monkeypatch.setattr(measure_module, "measure_bundle", counting)
    cache = {}
    first, _e = collect_fiber_stats(
        [copied], scale_um=SCALE_UM, apply_exclusions=True, cache=cache)
    again, _e = collect_fiber_stats(
        [copied], scale_um=SCALE_UM, apply_exclusions=True, cache=cache)
    curvature, _e = collect_fiber_curvature(
        [copied], scale_um=SCALE_UM, apply_exclusions=True, cache=cache)
    assert len(calls) == 1
    assert again[0][1] == first[0][1]
    assert curvature[0][1].size == len(first[0][1])

    # A setting the measurement depends on is a new entry.
    # 計測が依存する設定が違えば、別の項目になる。
    collect_fiber_stats([copied], scale_um=SCALE_UM, cache=cache)
    assert len(calls) == 2

    # An exclusion saved since is honored.
    # その後に保存した除外は反映される。
    anchor = fiber_anchor(result.fibers[0])
    save_exclusions(
        exclusion_path_for(copied), "copy.b2z",
        [{"x": anchor[0], "y": anchor[1], "note": "debris"}],
    )
    curated, _e = collect_fiber_stats(
        [copied], scale_um=SCALE_UM, apply_exclusions=True, cache=cache)
    assert len(calls) == 3
    assert len(curated[0][1]) == len(first[0][1]) - 1


def test_collectors_report_how_many_fibers_the_exclusions_removed(
        measured, tmp_path):
    """
    Every tracing collector reports traced, after-exclusion and measured counts.
    追跡するコレクタはどれも、追跡数・除外後の数・計測数を報告する。

    The collectors return only the surviving population, so this report is
    the only place a caller can read how much a manual curation removed.
    コレクタは残った母集団しか返さないため、手動キュレーションが何本取り除いたか
    を呼び出し側が読めるのはこの報告だけである。
    """
    bundle_path, result = measured
    copied = os.path.join(tmp_path, "copy.b2z")
    shutil.copyfile(bundle_path, copied)
    anchor = fiber_anchor(result.fibers[0])
    save_exclusions(
        exclusion_path_for(copied), "copy.b2z",
        [{"x": anchor[0], "y": anchor[1], "note": "debris"}],
    )
    traced = len(result.fragments)

    calls = (
        lambda report: collect_fiber_stats(
            [copied], scale_um=SCALE_UM, apply_exclusions=True,
            curation_report=report),
        lambda report: collect_fiber_curvature(
            [copied], scale_um=SCALE_UM, apply_exclusions=True,
            curation_report=report),
    )
    for call in calls:
        report = []
        call(report)
        assert report == [(copied, traced, traced - 1, traced - 1)]

    # Without exclusions nothing is removed, and no list means no report.
    # 除外しなければ何も外れず、リストを渡さなければ報告もしない。
    report = []
    collect_fiber_stats([copied], scale_um=SCALE_UM, curation_report=report)
    assert report == [(copied, traced, traced, traced)]
    collect_fiber_stats([copied], scale_um=SCALE_UM)


def test_cli_heights_writes_long_format_csv(measured, tmp_path):
    """`cli.py heights` writes one row per skeleton pixel plus a header."""
    bundle_path, _result = measured
    out_csv = os.path.join(tmp_path, "heights.csv")
    rc = cli.main(["heights", bundle_path, "--output", out_csv])
    assert rc == 0

    heights, _errors = skeleton_height_values([bundle_path])
    with open(out_csv, "r", encoding="utf-8-sig", newline="") as f:
        rows = list(csv.reader(f))
    assert rows[0] == ["bundle", "height_nm"]
    assert len(rows) == 1 + heights.size
    assert float(rows[1][1]) == pytest.approx(heights[0], rel=1e-4)


def test_write_heights_csv_groups_by_bundle_name(measured, tmp_path):
    """write_heights_csv labels each row with its source bundle name."""
    bundle_path, _result = measured
    heights, _errors = skeleton_height_values([bundle_path])
    out_csv = os.path.join(tmp_path, "grouped.csv")
    write_heights_csv(out_csv, [("a", heights[:3]), ("b", heights[:2])])

    with open(out_csv, "r", encoding="utf-8-sig", newline="") as f:
        rows = list(csv.reader(f))
    assert [r[0] for r in rows[1:]] == ["a", "a", "a", "b", "b"]


def _straight_fiber(x0: int, x1: int, y: int) -> Fiber:
    """
    Build a minimal horizontal fiber whose track runs from x0 to x1 at row y.
    行 y 上を x0 から x1 まで走る、水平な最小構成のファイバーを作る。

    `isolated_fiber_flags` reads only ``data`` (bbox origin) and the track
    arrays; the remaining fields are valid placeholders.
    `isolated_fiber_flags` が読むのは ``data``（bbox 原点）とトラック配列のみ。
    残りのフィールドは妥当なプレースホルダで埋める。
    """
    n = x1 - x0 + 1
    return Fiber(
        fiber_image=np.zeros((1, n)),
        data=(x0, y, n, 1, n),
        xtrack=np.arange(n),
        ytrack=np.zeros(n, dtype=int),
        horizon=np.arange(n, dtype=float),
        height=np.zeros(n),
        kink_indices=np.array([], dtype=int),
        ep_indices=np.array([0, n - 1]),
        kink_angles=np.array([]),
        decomposed_point_indices=np.array([], dtype=int),
    )


def test_isolated_fiber_flags_exclude_fibers_reaching_a_crossing():
    """
    A fiber whose track reaches a branch point is not isolated.
    トラックが分岐点に達するファイバーは孤立ではない。

    This is the test behind GUI04's "非孤立を除外" button. Fibers cut at a
    crossing have a truncated length, so excluding them is what keeps the
    length statistics free of partial measurements.
    GUI04 の「非孤立を除外」ボタンの判定である。交差部で切断された
    ファイバーは長さが切り詰められているため、除外することで長さ統計に部分
    計測が混ざらないようにする。
    """
    image = FiberTrackingImage(
        original_AFM=np.zeros((40, 40)), name="synthetic", size_per_pixel=10.0,
    )
    bp = np.zeros((40, 40), dtype=np.uint8)
    bp[20, 20] = 1
    image.bp = bp

    far = _straight_fiber(x0=2, x1=12, y=5)
    through = _straight_fiber(x0=14, x1=26, y=20)   # runs through (20, 20)
    ending_at = _straight_fiber(x0=8, x1=18, y=20)  # terminal 2 px from (20, 20)

    assert isolated_fiber_flags(image, [far, through, ending_at]) == [True, False, False]


def test_isolated_fiber_flags_exclude_fibers_reaching_the_frame():
    """
    A fiber touching the outermost row or column is not isolated.
    最外周の行または列に接するファイバーは孤立ではない。

    Such a fiber continues outside the scan, so its measured length is the part
    that happened to fall inside the frame. The branch-point test cannot catch
    this on its own — there are no branch points beyond the frame, which makes
    a fiber leaving the scan look *more* isolated, not less.
    このようなファイバーは走査範囲の外へ続いており、計測された長さは、たまたま
    枠内に入った部分でしかない。分岐点の判定だけではこれを捉えられない。枠の外
    に分岐点は無いため、走査範囲から出ていくファイバーほど、かえって孤立して
    見えてしまう。
    """
    image = FiberTrackingImage(
        original_AFM=np.zeros((40, 40)), name="synthetic", size_per_pixel=10.0,
    )
    image.bp = np.zeros((40, 40), dtype=np.uint8)
    image.bp[35, 35] = 1

    inside = _straight_fiber(x0=5, x1=15, y=5)
    left_edge = _straight_fiber(x0=0, x1=15, y=10)
    right_edge = _straight_fiber(x0=25, x1=39, y=15)

    assert isolated_fiber_flags(
        image, [inside, left_edge, right_edge]
    ) == [True, False, False]


def test_isolated_fiber_flags_exclude_fibers_the_connector_could_extend():
    """
    A fiber with a connectable neighbour is not measured over its whole length.
    連結相手を持つファイバーは、全長を計測できたファイバーではない。

    The branch-point test misses this case whenever the crossing sits just
    outside its 2 px touch radius, while the connector plainly sees the fiber
    continue past the gap.
    交差が 2 画素の接触半径のわずかに外側にあると、分岐点の判定はこの場合を取り
    逃がす。一方で連結器からは、隙間の先へファイバーが続いているのが明らかに
    見えている。
    """
    image = FiberTrackingImage(
        original_AFM=np.zeros((60, 60)), name="synthetic", size_per_pixel=10.0,
    )
    # A flat height field keeps the connector's height gate satisfied, so the
    # test turns on the distance and angle gates alone.
    # 高さを一定にして連結器の高さ判定を常に満たし、距離と角度の判定だけを
    # 切り分けて検証する。
    image.calibrated_image = np.full((60, 60), 5.0, dtype=float)
    image.bp = np.zeros((60, 60), dtype=np.uint8)
    image.bp[55, 55] = 1

    # Two collinear fibers a short gap apart: each is the other's continuation.
    # 短い隙間を挟んで一直線に並ぶ 2 本。互いが互いの続きである。
    left = _straight_fiber(x0=5, x1=20, y=30)
    right = _straight_fiber(x0=26, x1=41, y=30)
    # A third fiber far away, with nothing to join to.
    # 遠く離れた 3 本目。連結相手を持たない。
    lone = _straight_fiber(x0=5, x1=20, y=10)

    assert isolated_fiber_flags(image, [left, right, lone]) == [False, False, True]


def test_isolated_fiber_flags_apply_the_frame_test_without_a_branch_mask():
    """
    The frame test still runs when no `bp` mask is available.
    `bp` マスクが無い場合でも枠の判定は行われる。

    Entanglement is unknowable without the mask, but the frame is not: it needs
    only the image shape, so a fiber leaving the scan is still rejected.
    マスクが無ければ絡まりは判定できないが、枠は判定できる。必要なのは画像の形状
    だけなので、走査範囲から出ていくファイバーはこの場合も除外される。
    """
    image = FiberTrackingImage(
        original_AFM=np.zeros((40, 40)), name="synthetic", size_per_pixel=10.0,
    )
    inside = _straight_fiber(x0=5, x1=15, y=5)
    at_edge = _straight_fiber(x0=20, x1=39, y=10)

    assert isolated_fiber_flags(image, [inside, at_edge]) == [True, False]


def test_isolated_fiber_flags_without_branch_mask_keep_every_fiber():
    """
    Without a `bp` mask the test cannot discriminate, so nothing is dropped.
    `bp` マスクが無い場合は判別できないため、除外は行わない。
    """
    image = FiberTrackingImage(
        original_AFM=np.zeros((40, 40)), name="synthetic", size_per_pixel=10.0,
    )
    fibers = [_straight_fiber(x0=2, x1=12, y=5)]
    assert isolated_fiber_flags(image, fibers) == [True]


def test_isolated_fiber_flags_match_endpoint_count_without_connection(measured):
    """
    Without fiber connection, isolation agrees with having two free ends.
    ファイバー連結なしでは、孤立判定は自由端 2 つを持つことと一致する。

    `remove_bp` cuts every fiber at its crossings before tracing, so a fragment
    keeps both original endpoints exactly when it never reached one. The two
    criteria are therefore equivalent in this mode, and the filter reproduces
    what the endpoint count already showed.
    追跡前に `remove_bp` が交差部で全ファイバーを切断するため、断片が元の端点を
    2 つとも保つのは交差に達しなかった場合に限られる。このモードでは両基準が
    等価であり、フィルターは端点数が示していた内容を再現する。

    The equivalence holds only away from the frame: a fiber running off the
    scan edge keeps two endpoints but is not isolated. No fiber in this
    fixture reaches the frame, which is what lets the assertion stand.
    この等価性が成り立つのは枠から離れている場合に限る。走査範囲の外へ出ていく
    ファイバーは端点を 2 つ保つが孤立ではない。本フィクスチャのファイバーはいず
    れも枠に達しないため、この表明が成立する。
    """
    _bundle_path, result = measured
    flags = isolated_fiber_flags(result.image, result.fibers)
    assert flags == [s.ep_count == 2 for s in result.stats]


def _flagged_fiber(n=40, width_px=4.0, ends=(0, 39), bridge=()):
    """
    Straight fiber along x with the fields `height_sample_mask` reads.
    `height_sample_mask` が読むフィールドを持つ、x 方向の直線ファイバー。
    """
    measured = np.ones(n, dtype=bool)
    for i in bridge:
        measured[i] = False
    return Fiber(
        fiber_image=np.zeros((1, n)), data=(0, 0, n, 1, n),
        xtrack=np.arange(n, dtype=float), ytrack=np.zeros(n),
        horizon=np.arange(n, dtype=float) * 10.0,
        height=np.linspace(1.0, 2.0, n),
        kink_indices=np.array([], dtype=int),
        ep_indices=np.array(ends, dtype=int),
        kink_angles=np.array([]), decomposed_point_indices=np.array([]),
        width_px=width_px, width_measured=True,
        height_measured=measured,
    )


def test_height_sample_mask_excludes_cut_ends_and_bridges():
    """
    The last width at a cut end, the connector's bridges and a width beside them do not count.
    切断端の最後の 1 幅、連結器の橋渡しとその脇の 1 幅は数えない。

    A cut end is one whose point is not a skeleton endpoint: the skeleton went
    on into a crossing there, where the height is partly the other fiber's.
    A bridge spans such a crossing, so the width beside it is left out for the
    same reason. A real end keeps its samples, because the fiber genuinely
    ends there.
    切断端とは、その点がスケルトンの端点でない端である。スケルトンはそこで交差へ
    続いており、高さは一部が相手の繊維のものである。橋渡しはそうした交差をまたぐ
    ため、その脇の 1 幅も同じ理由で外す。本物の端は標本を残す。繊維は実際にそこで
    終わっている。
    """
    from afm_nanofiber_analyzer.measure import height_sample_mask

    mask = height_sample_mask(_flagged_fiber(ends=(39,), bridge=(20, 21, 22)))
    assert not mask[:4].any(), "the last width at the cut head is excluded"
    assert mask[4:17].all()
    assert not mask[17:26].any(), "the bridge and a width either side are excluded"
    assert mask[26:].all(), "a real end keeps its samples"

    both_real = height_sample_mask(_flagged_fiber(ends=(0, 39)))
    assert both_real.all()

    both_cut = height_sample_mask(_flagged_fiber(ends=()))
    assert not both_cut[:4].any() and not both_cut[36:].any()
    assert both_cut[4:36].all()


def test_height_sample_mask_leaves_a_fragment_inside_its_zones_without_samples():
    """
    A fragment lying wholly within its exclusion zones keeps no sample and has no height.
    除外域の中に収まる断片は標本を 1 つも残さず、高さを持たない。

    Every sample of such a fragment reads the crossing, so none is given back:
    its median, maximum and p90 are NaN, not a value of the crossing.
    そのような断片の標本はどれも交差を読むため、どれも戻さない。中央値・最大値・
    p90 は交差の値ではなく NaN になる。
    """
    from afm_nanofiber_analyzer.measure import compute_fiber_stats, height_sample_mask

    short = _flagged_fiber(n=6, ends=(), bridge=(2,))
    assert not height_sample_mask(short).any()
    stat = compute_fiber_stats([short])[0]
    assert np.isnan(stat.height_median_nm)
    assert np.isnan(stat.height_max_nm)
    assert np.isnan(stat.height_p90_nm)

    # Twelve points with cut ends and a bridge in the middle: the cut ends
    # take the outer 4 px on each side and the bridge neighbourhood the rest.
    # 切断端を持ち中央に橋渡しのある 12 点。切断端が両側の外側 4 px を、橋渡しの
    # 周囲が残りを取る。
    assert not height_sample_mask(_flagged_fiber(n=12, ends=(), bridge=(6,))).any()


def test_kink_density_uses_the_judged_length():
    """
    Kinks are counted per micrometer of judged contour, not of contour.
    キンク数は輪郭ではなく判定した輪郭 1 µm あたりで数える。

    The rule judges nothing within 1.5 W of an end, so a 2000 nm fiber of
    W = 100 nm was judged over 1700 nm; a fiber shorter than 3 W was judged
    nowhere and has no density, not a density of zero.
    規則は端から 1.5 W 以内を判定しないので、W = 100 nm の 2000 nm のファイバーは
    1700 nm について判定されている。3 W より短いファイバーはどこも判定されて
    おらず、密度は 0 ではなく無い。
    """
    judged = FiberStats(
        index=0, length_nm=2000.0, height_median_nm=1.0, height_max_nm=2.0,
        ep_count=2, kink_count=3, kink_angles_deg=(100.0,) * 3,
        straightness=0.9, width_nm=100.0, width_measured=True,
    )
    assert fiber_kink_density(judged) == pytest.approx(3.0 / 1.7)

    too_short = FiberStats(
        index=1, length_nm=250.0, height_median_nm=1.0, height_max_nm=2.0,
        ep_count=2, kink_count=0, kink_angles_deg=(),
        straightness=1.0, width_nm=100.0, width_measured=True,
    )
    assert np.isnan(fiber_kink_density(too_short))

    # Without a width -- the skeleton track, or an older CSV -- the whole
    # contour is the judged length.
    # 幅が無ければ（スケルトントラック、古い CSV）輪郭全体が判定長。
    unknown = FiberStats(
        index=2, length_nm=250.0, height_median_nm=1.0, height_max_nm=2.0,
        ep_count=2, kink_count=1, kink_angles_deg=(100.0,), straightness=1.0,
    )
    assert fiber_kink_density(unknown) == pytest.approx(4.0)


def test_stats_carry_width_reliability_and_percentile(measured):
    """
    A measured fiber reports its W, how much of it was located, and a p90
    that cannot exceed its maximum.
    計測したファイバーは、自身の W、位置決めできた割合、最大値を超えない p90 を
    報告する。
    """
    _bundle_path, result = measured
    for stat in result.stats:
        assert stat.width_measured
        assert stat.width_nm > 0.0
        assert 0.0 < stat.line_reliable_fraction <= 1.0
        assert stat.height_p90_nm <= stat.height_max_nm + 1e-9
        assert stat.height_median_nm <= stat.height_p90_nm + 1e-9
        assert stat.unjudged_count >= 0


def test_fiber_height_is_the_crest_of_the_cross_section(measured):
    """
    A fiber's height never falls below the image interpolated at its line.
    ファイバーの高さが、線の位置で補間した画像値を下回ることはない。

    The line sits at the half-maximum midpoint, beside the top of an
    asymmetric section; the height reported is the top.
    線は半値中点にあり、非対称な断面では頂部の脇にある。報告する高さは頂部である。
    """
    from afm_nanofiber_analyzer.centerline import sample_height

    _bundle_path, result = measured
    cal = result.image.calibrated_image
    for fiber in result.fibers:
        at_line = sample_height(
            cal, fiber.xtrack + fiber.data[0], fiber.ytrack + fiber.data[1])
        assert np.all(fiber.height >= at_line - 1e-6)
        assert fiber.line_reliable is not None
        assert fiber.line_reliable.shape == fiber.xtrack.shape


def test_fiber_csv_round_trips_the_provenance_columns(measured, tmp_path):
    """The new columns survive a write and a read."""
    _bundle_path, result = measured
    path = os.path.join(tmp_path, "sample_fibers.csv")
    write_fiber_csv(path, result.stats)
    for original, restored in zip(result.stats, read_fiber_csv(path)):
        assert restored.height_p90_nm == pytest.approx(original.height_p90_nm, abs=0.0005)
        assert restored.width_nm == pytest.approx(original.width_nm, abs=0.005)
        assert restored.width_measured == original.width_measured
        assert restored.line_reliable_fraction == pytest.approx(
            original.line_reliable_fraction, abs=0.0005)
        assert restored.unjudged_count == original.unjudged_count


def test_read_fiber_csv_accepts_the_development_column_set(measured, tmp_path):
    """
    A CSV with the straightness column but none of the later ones still reads.
    straightness 列はあるが後の列が無い CSV も読める。
    """
    from afm_nanofiber_analyzer.measure import FIBER_CSV_COLUMNS_V2

    _bundle_path, result = measured
    path = os.path.join(tmp_path, "v2_fibers.csv")
    with open(path, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.writer(f)
        writer.writerow(list(FIBER_CSV_COLUMNS_V2))
        for s in result.stats:
            writer.writerow([
                s.index, f"{s.length_nm:.1f}", f"{s.height_median_nm:.3f}",
                f"{s.height_max_nm:.3f}", s.ep_count, s.kink_count,
                ";".join(f"{a:.1f}" for a in s.kink_angles_deg),
                f"{s.straightness:.4f}",
            ])
    restored = read_fiber_csv(path)
    assert len(restored) == len(result.stats)
    assert all(np.isfinite(s.straightness) for s in restored)
    assert all(np.isnan(s.width_nm) and not s.width_measured for s in restored)
    assert all(np.isnan(s.height_p90_nm) for s in restored)
    assert all(s.unjudged_count == 0 for s in restored)


def test_frame_columns_mark_the_frame_and_cut_ends():
    """
    The frame test, the cut-end count and the frame weight, per fiber.
    ファイバーごとの枠の判定・切断端の数・枠の重み。

    A fiber reaching the frame gets no weight; one that stays inside is
    weighted by (W - 2)(H - 2) / ((W - 1 - w)(H - 1 - h)); a fiber whose end is
    not a skeleton endpoint has a cut end, which the frame test does not see.
    枠に達するファイバーは重みを持たず、内側に収まるものは
    (W - 2)(H - 2) / ((W - 1 - w)(H - 1 - h)) で重み付けされる。端がスケルトンの
    端点でないファイバーは切断端を持ち、それは枠の判定には現れない。
    """
    import dataclasses

    inside = _straight_fiber(x0=5, x1=15, y=5)
    at_edge = _straight_fiber(x0=20, x1=39, y=10)
    cut = dataclasses.replace(
        _straight_fiber(x0=5, x1=15, y=20), ep_indices=np.array([0]),
    )
    stats = compute_fiber_stats([inside, at_edge, cut], 10.0,
                                frame_shape=(40, 40))

    assert [s.touches_frame for s in stats] == [False, True, False]
    assert [s.cut_end_count for s in stats] == [0, 0, 1]
    # An 11 x 1 box in a 40 x 40 frame.
    # 40 x 40 の枠の中の 11 x 1 の矩形。
    assert stats[0].frame_weight == pytest.approx(38 * 38 / (28 * 38))
    assert np.isnan(stats[1].frame_weight)
    assert stats[2].frame_weight == pytest.approx(stats[0].frame_weight)


def test_frame_end_count_tells_the_frame_from_a_fiber_end():
    """
    An endpoint on the frame is counted; a cut end is not, even on the frame.
    枠上の端点は数え、切断端は枠上でも数えない。

    The fiber's own ends are what is left, and a fiber touching the frame
    away from its ends keeps at most one.
    残りがファイバー自身の端であり、端以外で枠に触れるファイバーは多くても
    1 つしか持たない。
    """
    import dataclasses
    from afm_nanofiber_analyzer.measure import fiber_real_end_count

    inside = _straight_fiber(x0=5, x1=15, y=5)
    one_on_frame = _straight_fiber(x0=20, x1=39, y=10)
    both_on_frame = _straight_fiber(x0=0, x1=39, y=12)
    cut_on_frame = dataclasses.replace(
        _straight_fiber(x0=20, x1=39, y=14), ep_indices=np.array([0]),
    )
    stats = compute_fiber_stats(
        [inside, one_on_frame, both_on_frame, cut_on_frame], 10.0,
        frame_shape=(40, 40),
    )
    assert [s.frame_end_count for s in stats] == [0, 1, 2, 0]
    assert [s.cut_end_count for s in stats] == [0, 0, 0, 1]
    assert [fiber_real_end_count(s) for s in stats] == [2, 1, 0, 1]

    grazing = dataclasses.replace(stats[0], touches_frame=True)
    assert fiber_real_end_count(grazing) == 1
    unrecorded = dataclasses.replace(stats[0], frame_end_count=None)
    assert fiber_real_end_count(unrecorded) is None


def test_kaplan_meier_weights_recover_lengths_cut_at_crossings():
    """
    Kaplan-Meier on end-start observations undoes the bias of cut fibers.
    端から始まる観測に対する Kaplan-Meier は、切れたファイバーの偏りを解消する。

    Each fiber of log-normal length is cut where crossings fall along it, at
    the same rate per unit length on every fiber. The pieces run short, the
    fibers seen whole run short too, and the weighted median of the fibers
    seen whole has to come back to the true median.
    対数正規の長さの各ファイバーを、その上に交差が落ちる位置で切る。交差は
    どのファイバーでも単位長さあたり同じ率で落ちる。断片も、全長を見たファイバーも
    短く出るが、全長を見たファイバーの重み付き中央値は真の中央値へ戻らなければ
    ならない。
    """
    from afm_nanofiber_analyzer.measure import kaplan_meier_length_weights

    rng = np.random.default_rng(0)
    true = 100.0 * np.exp(rng.normal(0.0, 0.6, 20000))
    lengths, own = [], []
    for t in true:
        cuts = np.sort(rng.uniform(0.0, t, rng.poisson(t / 100.0)))
        bounds = np.concatenate([[0.0], cuts, [t]])
        for k in range(bounds.size - 1):
            lengths.append(bounds[k + 1] - bounds[k])
            own.append(int(k == 0) + int(k == bounds.size - 2))
    lengths, own = np.asarray(lengths), np.asarray(own)

    weights, rest = kaplan_meier_length_weights(lengths, own)
    whole = own == 2
    order = np.argsort(lengths[whole])
    cdf = np.cumsum(weights[whole][order]) / np.sum(weights)
    km_median = lengths[whole][order][np.searchsorted(cdf, 0.5)]

    assert np.median(lengths) < 0.6 * np.median(true)
    assert np.median(lengths[whole]) < 0.8 * np.median(true)
    assert km_median == pytest.approx(np.median(true), rel=0.03)
    assert rest < 0.01
    # The weights count fibers: they add up to the fibers the ends stand for.
    # 重みはファイバーの本数を数え、端が代表する本数に合計が一致する。
    assert np.sum(weights) == pytest.approx(own.sum() / 2.0 * (1.0 - rest))


def test_frame_columns_are_unrecorded_without_an_image_shape():
    """
    Without the image shape the frame test reads as "not recorded", not False.
    画像形状が無ければ枠の判定は False ではなく「記録なし」になる。
    """
    stats = compute_fiber_stats([_straight_fiber(x0=5, x1=15, y=5)], 10.0)
    assert stats[0].touches_frame is None
    assert np.isnan(stats[0].frame_weight)
    # The cut-end count needs no frame, so it is still recorded.
    # 切断端の数は枠を必要としないため、引き続き記録される。
    assert stats[0].cut_end_count == 0


def test_frame_weight_recovers_the_length_distribution():
    """
    Weighting the fibers inside the frame undoes the bias against long ones.
    枠内のファイバーを重み付けすると、長いファイバーに対する偏りが解消される。

    Horizontal fibers of 10 and 60 px are laid down at the same density over a
    region larger than a 100 x 100 frame, and each is clipped to the frame.
    Of the fibers that do not touch the frame, only about 30 % are the long
    ones, because a long fiber is less likely to fit; the Miles-Lantuejoul
    weight has to bring that back to the true 50 %.
    10 px と 60 px の水平なファイバーを、100 x 100 の枠より広い領域に同じ密度で
    置き、それぞれを枠で切り取る。枠に触れないファイバーのうち長いものは約 30 %
    しかない。長いファイバーほど収まりにくいためである。Miles-Lantuejoul 重みは
    それを真の 50 % へ戻さなければならない。
    """
    from afm_nanofiber_analyzer.measure import _frame_weight, _reaches_frame

    rng = np.random.default_rng(0)
    size = 100
    frame = (size, size)
    per_length = {}
    for length in (10, 60):
        # Equal density: the count is proportional to the area the left ends
        # can occupy while the fiber still overlaps the frame.
        # 同じ密度にするため、ファイバーが枠に重なり得る左端の範囲の面積に比例
        # した本数を置く。
        n = (size - 1 + length) * size // 2
        x0 = rng.integers(-(length - 1), size, n)
        y = rng.integers(0, size, n)
        kept = []
        for a, row in zip(x0.tolist(), y.tolist()):
            fiber = _straight_fiber(max(a, 0), min(a + length - 1, size - 1), row)
            if not _reaches_frame(fiber, frame):
                kept.append(_frame_weight(fiber, frame))
        per_length[length] = np.asarray(kept)

    counts = {k: v.size for k, v in per_length.items()}
    weights = {k: float(v.sum()) for k, v in per_length.items()}
    unweighted = counts[60] / (counts[10] + counts[60])
    weighted = weights[60] / (weights[10] + weights[60])
    assert unweighted == pytest.approx(0.30, abs=0.03)
    assert weighted == pytest.approx(0.50, abs=0.03)


def test_fiber_csv_round_trips_the_frame_columns(tmp_path):
    """The frame and cut-end columns survive a write and a read."""
    import dataclasses

    fibers = [
        _straight_fiber(x0=5, x1=15, y=5),
        _straight_fiber(x0=20, x1=39, y=10),
        dataclasses.replace(_straight_fiber(x0=5, x1=15, y=20),
                            ep_indices=np.array([], dtype=int)),
    ]
    stats = compute_fiber_stats(fibers, 10.0, frame_shape=(40, 40))
    path = os.path.join(tmp_path, "frame_fibers.csv")
    write_fiber_csv(path, stats)
    back = read_fiber_csv(path)

    assert [s.touches_frame for s in back] == [False, True, False]
    assert [s.cut_end_count for s in back] == [0, 0, 2]
    assert back[0].frame_weight == pytest.approx(stats[0].frame_weight, rel=1e-5)
    assert np.isnan(back[1].frame_weight)


def test_read_fiber_csv_leaves_the_frame_unrecorded_in_an_older_csv(
        measured, tmp_path):
    """
    A CSV written before the frame columns reads them as not recorded.
    枠の列の追加前に書かれた CSV では、それらは「記録なし」として読まれる。

    "Not recorded" must stay distinguishable from "does not touch the frame",
    or GUI03 would keep every fiber of an old export as if it had been judged.
    「記録なし」は「枠に触れない」と区別できなければならない。さもないと GUI03
    は古い出力の全ファイバーを、判定済みであるかのように残してしまう。
    """
    from afm_nanofiber_analyzer.measure import FIBER_CSV_COLUMNS_V3

    _bundle_path, result = measured
    full = os.path.join(tmp_path, "full_fibers.csv")
    write_fiber_csv(full, result.stats)
    with open(full, newline="", encoding="utf-8-sig") as f:
        rows = list(csv.reader(f))
    old = os.path.join(tmp_path, "v3_fibers.csv")
    with open(old, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.writer(f)
        writer.writerow(list(FIBER_CSV_COLUMNS_V3))
        for row in rows[1:]:
            writer.writerow(row[:len(FIBER_CSV_COLUMNS_V3)])

    restored = read_fiber_csv(old)
    assert len(restored) == len(result.stats)
    assert all(s.touches_frame is None for s in restored)
    assert all(s.cut_end_count is None for s in restored)
    assert all(np.isnan(s.frame_weight) for s in restored)


def test_kink_density_leaves_the_bridges_out_of_its_divisor():
    """
    A connected fibril's bridges were not observed, so the kink density divides by the length without them.
    連結フィブリルの橋渡し部は観測していないため、キンク密度はそれを除いた長さで割る。
    """
    from afm_nanofiber_analyzer.measure import FiberStats, fiber_kink_density
    row = dict(index=0, length_nm=2000.0, height_median_nm=2.0, height_max_nm=3.0,
               ep_count=2, kink_count=2, kink_angles_deg=(150.0, 150.0), width_nm=50.0)
    plain = fiber_kink_density(FiberStats(**row))
    bridged = fiber_kink_density(FiberStats(**row, bridge_excluded_nm=150.0))
    assert plain == pytest.approx(2 / 1.85)
    assert bridged == pytest.approx(2 / 1.70)


def test_kink_density_is_blank_when_bridges_take_the_whole_judged_span():
    """
    Bridges covering the whole judged span leave only a rounding residue, which reads as nothing judged.
    判定範囲全体を覆う橋渡し部は丸め誤差しか残さないため、何も判定していないとして空欄にする。
    """
    from afm_nanofiber_analyzer.measure import FiberStats, fiber_kink_density
    # 200 nm less 2 x 1.5 x 50 nm leaves 50 nm judged; 50 nm of bridges take all of
    # it, and 0.2 - 0.15 - 0.05 is not exactly 0 in floating point.
    row = dict(index=0, length_nm=200.0, height_median_nm=2.0, height_max_nm=3.0,
               ep_count=2, kink_count=0, kink_angles_deg=(), width_nm=50.0,
               bridge_excluded_nm=50.0)
    assert np.isnan(fiber_kink_density(FiberStats(**row)))


def test_the_bridge_columns_round_trip_through_the_csv(tmp_path):
    """The bridge columns are written and read back, and an older CSV reads as having no bridge."""
    from afm_nanofiber_analyzer.measure import (FIBER_CSV_COLUMNS, FIBER_CSV_COLUMNS_V4, FiberStats,
                             read_fiber_csv, write_fiber_csv)
    row = FiberStats(index=0, length_nm=812.3, height_median_nm=2.5, height_max_nm=3.1,
                     ep_count=2, kink_count=1, kink_angles_deg=(121.0,),
                     unjudged_count=2, unjudged_bridge_count=1, bridge_excluded_nm=37.25)
    path = str(tmp_path / "fibers.csv")
    write_fiber_csv(path, [row])
    back = read_fiber_csv(path)[0]
    assert back.unjudged_bridge_count == 1
    assert back.bridge_excluded_nm == pytest.approx(37.25)
    with open(path, encoding="utf-8-sig", newline="") as handle:
        rows = list(csv.reader(handle))
    width = len(FIBER_CSV_COLUMNS_V4)
    assert rows[0] == list(FIBER_CSV_COLUMNS)
    with open(path, "w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.writer(handle)
        for r in rows:
            writer.writerow(r[:width])
    older = read_fiber_csv(path)[0]
    assert older.unjudged_bridge_count == 0 and older.bridge_excluded_nm == 0.0


# ---------------------------------------------------------------------------
# The common length floor
# 共通の下限長
# ---------------------------------------------------------------------------

def test_the_length_floor_is_read_from_the_recorded_settings(measured):
    """
    The floor is max(h_length, area_min / W) pixels at the larger pixel size.
    下限は max(h_length, area_min / W) 画素に、大きい方の画素サイズを掛けたもの。
    """
    bundle_path, _ = measured
    assert length_floor_nm(bundle_path) is None  # no scan size recorded
    meta = load_bundle_meta(bundle_path)
    arrays = load_bundle(bundle_path)
    meta["spatial_calibration"] = make_spatial_calibration(SCALE_UM, SCALE_UM, "manual")
    calibrated = os.path.join(os.path.dirname(bundle_path), "calibrated_copy.b2z")
    save_bundle(calibrated, arrays, vlmeta=meta)
    width = meta["apparent_width"]["median_px"]
    expected = max(FAST_PARAMS.h_length, FAST_PARAMS.area_min / width) * EXPECTED_SIZE_PER_PIXEL
    assert length_floor_nm(calibrated) == pytest.approx(expected)


def test_the_csv_records_the_scale_and_whether_the_bundle_recorded_it(measured, tmp_path):
    """
    The scale columns say which scan size the lengths were measured at.
    スケールの列は、長さをどの走査範囲で計測したかを示す。

    A bundle that records no scan size is measured at an entered one; a
    bundle that records one reads as recorded whether the caller omits the
    scale or passes the same value, as GUI04 does, and as entered otherwise.
    走査範囲を記録していないバンドルは入力値で計測される。記録しているバンドルは、
    スケールを省いても、GUI04 のように同じ値を渡しても recorded となり、それ以外は
    entered となる。
    """
    bundle_path, result = measured
    assert (result.scale_um, result.scale_y_um, result.scale_source) == (
        SCALE_UM, SCALE_UM, SCALE_SOURCE_ENTERED)

    meta = load_bundle_meta(bundle_path)
    meta["spatial_calibration"] = make_spatial_calibration(SCALE_UM, SCALE_UM, "manual")
    recorded = os.path.join(tmp_path, "recorded.b2z")
    save_bundle(recorded, load_bundle(bundle_path), vlmeta=meta)
    assert measure_bundle(recorded).scale_source == SCALE_SOURCE_RECORDED
    assert measure_bundle(recorded, scale_um=SCALE_UM).scale_source == SCALE_SOURCE_RECORDED
    other = measure_bundle(recorded, scale_um=2 * SCALE_UM)
    assert (other.scale_um, other.scale_y_um, other.scale_source) == (
        2 * SCALE_UM, 2 * SCALE_UM, SCALE_SOURCE_ENTERED)

    path = os.path.join(tmp_path, "fibers.csv")
    write_fiber_csv(path, other.stats, scale_um=other.scale_um,
                    scale_y_um=other.scale_y_um, scale_source=other.scale_source)
    with open(path, encoding="utf-8-sig", newline="") as f:
        rows = list(csv.reader(f))
    scale = slice(len(FIBER_CSV_COLUMNS_V7) - 3, len(FIBER_CSV_COLUMNS_V7))
    assert rows[0][scale] == ["scale_x_um", "scale_y_um", "scale_source"]
    assert all(row[scale] == ["3.84", "3.84", "entered"] for row in rows[1:])
    assert len(read_fiber_csv(path)) == len(other.stats)


def test_the_csv_holds_the_curvature_and_kink_density_the_fiber_table_shows(
        measured, tmp_path):
    """
    The CSV carries GUI04's curvature and kink density with the curvature window.
    CSV は GUI04 の曲率とキンク密度を、曲率の窓とともに持つ。

    Both are the values `fiber_mean_curvature` and `fiber_kink_density`
    give, which GUI04's table shows; the curvature reads back, and a file
    written before the columns existed reads with the curvature undefined.
    どちらも `fiber_mean_curvature` と `fiber_kink_density` が返す値で、GUI04 の
    表が示す値である。曲率は読み戻せ、列の追加前に書かれたファイルは曲率を
    未定義として読む。
    """
    _bundle_path, result = measured
    x_spp = result.image.size_per_pixel
    y_spp = result.image.y_size_per_pixel
    path = os.path.join(tmp_path, "fibers.csv")
    write_fiber_csv(path, result.stats)
    with open(path, encoding="utf-8-sig", newline="") as f:
        rows = list(csv.reader(f))
    col = {name: i for i, name in enumerate(rows[0])}
    measured_curvatures = 0
    for fiber, stat, row in zip(result.fibers, result.stats, rows[1:]):
        curvature = fiber_mean_curvature(fiber, x_spp, y_spp,
                                         window_nm=DEFAULT_CURVATURE_WINDOW_NM)
        assert stat.curvature_window_nm == DEFAULT_CURVATURE_WINDOW_NM
        assert row[col["curvature_window_nm"]] == f"{DEFAULT_CURVATURE_WINDOW_NM:g}"
        if np.isfinite(curvature):
            measured_curvatures += 1
            assert stat.curvature_rad_per_um == curvature
            assert float(row[col["curvature_rad_per_um"]]) == pytest.approx(
                curvature, abs=5e-5)
        else:
            assert np.isnan(stat.curvature_rad_per_um)
            assert row[col["curvature_rad_per_um"]] == ""
        density = fiber_kink_density(stat)
        cell = row[col["kink_density_per_um"]]
        assert (cell == "") if not np.isfinite(density) else (
            float(cell) == pytest.approx(density, abs=5e-5))
    assert measured_curvatures > 0

    for original, restored in zip(result.stats, read_fiber_csv(path)):
        assert restored.curvature_window_nm == DEFAULT_CURVATURE_WINDOW_NM
        if np.isfinite(original.curvature_rad_per_um):
            assert restored.curvature_rad_per_um == pytest.approx(
                original.curvature_rad_per_um, abs=5e-5)
        else:
            assert np.isnan(restored.curvature_rad_per_um)

    older = os.path.join(tmp_path, "v7_fibers.csv")
    with open(older, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.writer(f)
        writer.writerow(list(FIBER_CSV_COLUMNS_V7))
        for row in rows[1:]:
            writer.writerow(row[:len(FIBER_CSV_COLUMNS_V7)])
    restored = read_fiber_csv(older)
    assert len(restored) == len(result.stats)
    assert all(np.isnan(s.curvature_rad_per_um) and np.isnan(s.curvature_window_nm)
               for s in restored)
