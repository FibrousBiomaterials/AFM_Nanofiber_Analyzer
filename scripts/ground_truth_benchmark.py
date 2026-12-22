#!/usr/bin/env python3
"""Ground-truth accuracy benchmark on synthetic AFM scans: the pre-registered design.
真値既知の合成 AFM スキャンによる精度評価。事前登録した設計。

This file fixes, before any accuracy result has been computed, what the
benchmark draws, how it analyzes the drawings and how it scores them. Its
constants and rules are committed before the first run; a change made after a
run is reported beside the result it changes, with the reason, and the result
before it is kept.
このファイルは、精度の結果を 1 つも計算する前に、何を描き、どう解析し、どう採点
するかを固定する。定数と規則は最初の実行より前にコミットする。実行後に変えた
ものは、変えた結果の横に理由とともに報告し、変える前の結果も残す。

Purpose
-------
Report how accurately the default analysis recovers the height, length,
apparent width and kinks of fibers whose true values are known, on scans built
to resemble the three bundled scans, and over which range of conditions that
accuracy holds. No pass or fail criterion is set: the output is an accuracy
table and the range of validity.
同梱の 3 スキャンに似せて作ったスキャン上で、真値が分かっている繊維の高さ・長さ・
見かけ幅・キンクを既定の解析がどれだけ正確に求めるか、またその精度がどの条件の
範囲で保たれるかを報告する。合否の基準は置かない。出力は精度表と適用範囲である。

1. Scenes
---------
Each condition (`CONDITIONS`) is taken from one bundled scan: its scan size and
pixel count, its fiber height range and fiber length per area, its round
particles per area and their heights, its glitch bands, and its background
(`scripts/measure_docs.py` experiments ``bundled_scene_stats`` and
``synthetic_background_match``; `design` prints the recorded values beside the
constants here). These are what the analysis
reports on the real scans, so they are a description of the scene, not a
truth: they set how crowded, noisy and tall a synthetic scene is.
各条件（`CONDITIONS`）は同梱スキャン 1 枚から取る。走査範囲と画素数、繊維の高さの
範囲と面積あたりの繊維長、面積あたりの丸い粒子の数とその高さ、グリッチの帯、背景
である（`scripts/measure_docs.py` の実験 ``bundled_scene_stats`` と
``synthetic_background_match``。`design` が記録値をここの定数と並べて表示する）。これらは実スキャンに対する解析の報告値なので真値では
なく、合成シーンの混み具合・ノイズ・高さを決める記述である。

A scene holds fibers until their length inside the image reaches the
condition's length per area. Each fiber is either kinked (probability
`P_KINKED`: straight segments joined at kinks placed by a renewal process of
rate `KINK_RATE_PER_UM`, at least `KINK_SPACING_W` widths apart and from the
fiber's ends, with interior angles uniform over `KINK_INTERIOR_RANGE_DEG`) or
smooth (no kink: segments of `SMOOTH_SEGMENT_NM`, each straight with
probability `SMOOTH_P_STRAIGHT` and otherwise an arc of radius log-uniform from
`SMOOTH_RADIUS_MIN_W` widths to `SMOOTH_RADIUS_MAX_NM`). Its length is
log-uniform from `FIBER_LENGTH_MIN_NM` to the scan width, its start uniform in
the image and its heading uniform, so fibers cross each other and leave the
frame at the rate the density gives. Its thickness is uniform over the
condition's height range and its section is the condition's (section 2); a
twisted section starts at a turning angle uniform over a half turn, drawn for
every fiber so the geometry is the same at every level of the section sweep.
Particles are spheres placed uniformly, with a log-normal diameter through the
condition's quantiles.
シーンには、画像内の繊維長が条件の面積あたり繊維長に達するまで繊維を置く。各繊維は
キンク繊維（確率 `P_KINKED`。直線区間をキンクでつなぐ。キンクは率
`KINK_RATE_PER_UM` の再生過程で置き、互いに、また繊維の端から `KINK_SPACING_W` 幅
以上離す。内角は `KINK_INTERIOR_RANGE_DEG` で一様）か、滑らかな繊維（キンクなし。
`SMOOTH_SEGMENT_NM` ごとの区間が確率 `SMOOTH_P_STRAIGHT` で直線、それ以外は半径が
`SMOOTH_RADIUS_MIN_W` 幅から `SMOOTH_RADIUS_MAX_NM` まで対数一様の円弧）である。
長さは `FIBER_LENGTH_MIN_NM` から走査幅まで対数一様、始点は画像内で一様、向きも
一様なので、繊維は密度に応じた頻度で互いに交差し、枠の外へ出る。厚さは条件の高さ
範囲で一様で、断面は条件のもの（2 節）である。ねじれた断面の始点の回転角は半回転
の範囲で一様とし、断面掃引のどの水準でも形が同じになるよう全繊維で引く。粒子は
一様に置いた球で、直径は条件の
分位点を通る対数正規分布に従う。

2. Probe and section
--------------------
The laboratory's cantilever is an Olympus OMCL-AC240TS-C3: tip radius 7 nm
(4 to 10 nm) and half angle under 17.5 degrees (manufacturer's specification
sheet). Every scene of the main table is drawn with that nominal tip
(`NOMINAL_TIP_RADIUS_NM`, `TIP_HALF_ANGLE_DEG`) and a section taken from the
literature, not fitted to the scans (`SECTION_LEVELS`, `Condition.section`):
- higher-plant TEMPO-oxidized nanofibrils (hplantTOC, NDTOC): a rectangle
  lying on its wide face, 1.3 times as wide as it is thick, the middle of the
  width-to-thickness ratios 1.24 to 1.38 of rice-straw TEMPO nanofibrils
  measured as TEM width over AFM height (Jiang, Han and Hsieh 2013, RSC Adv.
  3, 12366);
- tunicate: a parallelogram, the shape reported for tunicate microfibrils, 2
  times as wide as it is thick with sides at 60 degrees. Neither number has a
  source; they are placeholders.
The fibers so drawn are narrower in the image than the scans' fibers: the
apparent width the analysis records is reported beside the scan's, and the
one-factor sweeps of the section and of the tip radius show where the scans'
width falls. Nothing is tuned to reach it.
研究室のカンチレバーは Olympus OMCL-AC240TS-C3 で、先端半径 7 nm（4〜10 nm）、
半頂角 17.5 度未満である（メーカーの仕様書）。主表のシーンはすべてこの公称の探針
（`NOMINAL_TIP_RADIUS_NM`、`TIP_HALF_ANGLE_DEG`）と、スキャンに合わせず文献から
取った断面（`SECTION_LEVELS`、`Condition.section`）で描く。
- 高等植物の TEMPO 酸化ナノフィブリル（hplantTOC、NDTOC）: 広い面を下にした
  長方形で、幅は厚さの 1.3 倍。稲わらの TEMPO ナノフィブリルについて TEM の幅と
  AFM の高さの比として測られた 1.24〜1.38 の中ほどである（Jiang, Han and Hsieh
  2013, RSC Adv. 3, 12366）。
- ホヤ: ホヤのミクロフィブリルについて報告されている平行四辺形で、幅は厚さの 2 倍、
  側面は 60 度。どちらの数にも出典は無く、仮の値である。
こうして描いた繊維は、画像上でスキャンの繊維より細い。解析が記録する見かけ幅は
スキャンの値と並べて報告し、断面と先端半径の 1 因子掃引でスキャンの幅がどこに
入るかを示す。それに届かせるための調整はしない。

3. Analysis
-----------
Every scene is written as a text scan and analyzed by `pipeline.process_file`
with the default `ProcParams` and the scene's scan size, then measured by
`measure.measure_bundle` with no exclusion and no connection: fibers are
scored as the fragments the analysis leaves.
各シーンはテキストのスキャンとして書き出し、既定の `ProcParams` とシーンの走査範囲で
`pipeline.process_file` により解析し、`measure.measure_bundle` で除外も連結も
せずに測る。繊維は解析が残す断片のまま採点する。

4. Truth
--------
- Height: the section's height above the substrate at each point, the
  thickness unless the section turns (``twisted``); a fragment is compared
  with its median over the truth points it covers.
- Length: the length of the truth piece a fragment covers. A fiber is cut into
  pieces inside the image where another fiber's centerline comes within the
  sum of the two apparent widths (`CONTACT_FACTOR`), and at the frame.
- Apparent width: the full width at half maximum of the drawn section under
  the probe, not the physical width, which an image of this probe cannot
  show; compared as the height is.
- Position: the section's centroid, which an asymmetric section does not put
  under its crest.
- Kink: the apex position and the interior angle between the two straight
  segments.
- 高さ: 各点での断面の基板からの高さ。断面が回らなければ（``twisted`` 以外）厚さ。
  断片は、覆う真値の点でのその中央値と比べる。
- 長さ: 断片が覆う真値の区間の長さ。繊維は画像内で、別の繊維の中心線が 2 本の見かけ
  幅の和（`CONTACT_FACTOR`）より近づく所と、枠とで区間に切る。
- 見かけ幅: 探針で描いた断面の半値全幅。物理的な幅ではない。この探針の画像は
  物理的な幅を示せない。高さと同じように比べる。
- 位置: 断面の図心。非対称な断面では稜線の下にない。
- キンク: 頂点の位置と、2 つの直線区間のなす内角。

5. Matching
-----------
A fragment belongs to the truth fiber whose centerline its own centerline
follows at a median distance within `MATCH_TOL_W` of that fiber's apparent
width (at least `MATCH_TOL_MIN_PX`); otherwise it is a false fragment. A truth
point is covered when a fragment of its fiber passes within that distance. A
fragment and a piece correspond one to one when the fragment covers the piece
over at least one width or a fifth of its length and covers no other piece, and
no other fragment covers it so. Truth kinks are matched to the kinks of the
fragments of their fiber within `KINK_TOL_W` widths, one to one (Hungarian).
A truth kink within a width of a contact zone along its fiber, or not covered,
is reported in its own class; a detected kink within the matching distance of
such a kink or of a contact zone is reported as at a contact, not as false.
断片は、自分の中心線が中央値で見てその繊維の見かけ幅の `MATCH_TOL_W` 倍
（最小 `MATCH_TOL_MIN_PX`）以内を通る真値の繊維に属する。どれにも属さなければ偽の
断片である。真値の点は、その繊維の断片がその距離以内を通るとき覆われているとする。
断片がある区間を 1 幅以上または長さの 5 分の 1 以上覆い、他の区間を覆わず、他の断片
がその区間をそのように覆っていないとき、断片と区間は 1 対 1 に対応する。真値の
キンクは、その繊維の断片のキンクと `KINK_TOL_W` 幅以内で 1 対 1 に対応付ける
（ハンガリー法）。繊維に沿って接触域から 1 幅以内にある真値キンクと、覆われていない
真値キンクは別の区分として報告する。そうしたキンクまたは接触域から対応付けの距離
以内にある検出キンクは、偽ではなく接触部のキンクとして報告する。

6. Reported quantities
----------------------
Per condition: the apparent width of the fragments (pixels,
beside the scan's); the error of height (nm and relative), of length
for one-to-one pieces by how the piece ends (true ends, contact, frame), of
apparent width (nm) and of kink angle (degrees), each as median, quartiles,
2.5 and 97.5 percentiles and count; the covered fraction of the truth length;
the fraction of the fragment length that lies on a truth fiber; false
fragments per square micrometer, split by whether they lie on a particle;
kink recall over the assessable truth kinks per interior-angle bin
(`ANGLE_BINS`) and over all truth kinks; false kinks per micrometer of matched
fragment length, on kinked and on smooth fibers. The one-factor sweeps
(`SWEEPS`) and the negative controls (`CONTROLS`) report the same quantities.
条件ごとに次を報告する。断片の見かけ幅（画素。スキャンの値と並べる）、
高さの誤差（nm と相対）、1 対 1 の区間の長さの
誤差を区間の端の種類（真の端・接触・枠）別に、見かけ幅の誤差（nm）、キンク角の誤差
（度）。それぞれ中央値・四分位・2.5 と 97.5 パーセンタイル・件数で示す。真値の長さの
うち覆われた割合、断片の長さのうち真値の繊維の上にある割合、1 平方マイクロメートル
あたりの偽の断片の数（粒子の上か否かで分ける）、判定可能な真値キンクに対するキンクの
再現率を内角の区間（`ANGLE_BINS`）ごとと全真値キンクに対して、対応した断片の長さ
1 マイクロメートルあたりの偽キンクの数をキンク繊維と滑らかな繊維とで。1 因子の掃引
（`SWEEPS`）と陰性対照（`CONTROLS`）も同じ量を報告する。

7. Seeds and inspection
-----------------------
The main table uses `MAIN_SEEDS`, the sweeps and controls `SWEEP_SEEDS`; no
seed is dropped and a scene that fails is reported as failed. The code is
checked on `PILOT_SEED` only, which no table uses. Before any statement about
what was detected is written, the overlays of `figure` are viewed for seed 0
of every condition and for the extreme levels of every sweep.
主表は `MAIN_SEEDS`、掃引と対照は `SWEEP_SEEDS` を使う。シードは 1 つも落とさず、
失敗したシーンは失敗として報告する。コードの確認には、どの表にも使わない
`PILOT_SEED` だけを使う。何が検出されたかについて書く前に、各条件のシード 0 と、
各掃引の両端の水準について `figure` の重ね描きを見る。

8. What the scenes leave out
----------------------------
- The backgrounds of the bundled scans hold faint short strands, small bumps,
  pits and streaks along the scan lines. The synthetic background is
  isotropic correlated roughness whose amplitude was set so that the analysis
  leaves the scan's spread after calibration; its texture is not the scans'.
  False detections on it do not stand for those on a real background.
- Elongated particles and debris are not drawn, only spheres.
- A fiber keeps one section along its whole length, untwisted except at the
  twisted levels of the section sweep, whose half-turn lengths have no source;
  it has no taper and is not a bundle of fibrils, and two fibers that cross
  do not deform: the image there is the higher of the two sections.
- The tunicate section's proportions and angle are placeholders (section 2).
- The scene settings of section 1 are what the analysis reports on the real
  scans, so they carry the analysis's own errors.
- 同梱スキャンの背景には、淡く短い筋、小さな突起、くぼみ、走査線に沿った筋がある。
  合成の背景は等方的な相関を持つ粗さで、その振幅は補正後のばらつきがスキャンの値に
  なるように決めたものであり、模様はスキャンのものではない。その上での誤検出は、
  実際の背景での誤検出を表さない。
- 細長い粒子や破片は描かず、球だけを描く。
- 繊維は全長で 1 つの断面を保ち、断面掃引のねじれの水準を除いてねじれない。
  その半回転の長さに出典は無い。先細りせず、フィブリルの束でもない。交差する
  2 本の繊維は変形せず、交差部の像は 2 つの断面の高い方である。
- ホヤの断面の比と角度は仮の値である（2 節）。
- 1 節のシーンの設定は解析が実スキャンについて報告する値なので、解析自身の誤差を
  含む。

9. Changes after the first run
------------------------------
- The fiber-free controls (``background_only``, ``background_particles``)
  failed in the first run, because `synthetic_fibers.render_scan` requires a
  centerline; `run_scene` now passes one lying outside the image, which draws
  nothing.
- Each score also lists, per drawn fiber, its median truth height and how many
  of its in-image points are covered (``fibers``). It was added after the
  first results showed whole fibers missing, to report coverage by thickness;
  no other quantity changed.
- 繊維の無い対照（``background_only``、``background_particles``）は、
  `synthetic_fibers.render_scan` が中心線を要するため初回の実行で失敗した。
  `run_scene` は画像の外にある中心線を 1 本渡すようになり、それは何も描かない。
- 各採点は、描いた繊維ごとの真値の高さの中央値と、画像内の点のうち覆われた点の
  数も挙げる（``fibers``）。最初の結果で繊維が丸ごと漏れていたため、厚さ別の
  被覆を報告するよう後から加えた。他の量は変えていない。

Usage
-----
``.venv\\Scripts\\python.exe scripts\\ground_truth_benchmark.py design``
``.venv\\Scripts\\python.exe scripts\\ground_truth_benchmark.py selftest``
``.venv\\Scripts\\python.exe scripts\\ground_truth_benchmark.py pilot``
``.venv\\Scripts\\python.exe scripts\\ground_truth_benchmark.py run --set main``
``.venv\\Scripts\\python.exe scripts\\ground_truth_benchmark.py summary --set main``
``.venv\\Scripts\\python.exe scripts\\ground_truth_benchmark.py figure TAG``
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
for extra in (ROOT, ROOT / "scripts", ROOT / "tests"):
    if str(extra) not in sys.path:
        sys.path.insert(0, str(extra))

import synthetic_fibers as sf  # noqa: E402

DEFAULT_OUT = ROOT / ".tmp" / "ground_truth_benchmark"

# ===== Scene size and probe =====

# Drawing coordinates put the centre of pixel (row i, column j) at
# (j + 0.5, i + 0.5) (`synthetic_fibers`), and the analysis arrays drop the
# first row and column of the raw scan, so a drawn point lies at its drawing
# coordinates less 1.5 in the pixel indices of the bundle.
# 描画座標は画素（行 i, 列 j）の中心を (j + 0.5, i + 0.5) に置き
# （`synthetic_fibers`）、解析の配列は生スキャンの先頭の行と列を落とす。そのため
# 描いた点は、バンドルの画素添字では描画座標から 1.5 を引いた位置にある。
BUNDLE_SHIFT_PX = 1.5

# Every bundled scan is 1024 x 1024 pixels.
# 同梱スキャンはどれも 1024 x 1024 画素。
FIELD_PX = 1024

# Olympus OMCL-AC240TS-C3 specification sheet (Ver.1.2, 2009-11-16): tip radius
# 7 nm (4 to 10 nm), half angle under 17.5 degrees along both axes.
# Olympus OMCL-AC240TS-C3 の仕様書（Ver.1.2、2009-11-16）: 先端半径 7 nm
# （4〜10 nm）、半頂角はどちらの軸も 17.5 度未満。
NOMINAL_TIP_RADIUS_NM = 7.0
NOMINAL_TIP_RANGE_NM = (4.0, 10.0)
TIP_HALF_ANGLE_DEG = 17.5

# The background roughness spectrum the matching experiment used
# (kink_rule_sweep.BACKGROUND); only its amplitude was matched.
# 合わせ込みの実験が使った背景粗さのスペクトル（kink_rule_sweep.BACKGROUND）。
# 合わせたのは振幅だけ。
ROUGHNESS_CORR_NM = 120.0
ROUGHNESS_HURST = 0.6


@dataclass(frozen=True)
class SectionSpec:
    """
    A section shape given by proportions, scaled by each fiber's thickness.
    比で与える断面の形。各繊維の厚さで大きさを決める。

    Attributes
    ----------
    kind
        `synthetic_fibers.FiberSection.kind`.
        `synthetic_fibers.FiberSection.kind`。
    aspect
        Width of the face on the substrate over the thickness (unused for
        ``"round"``).
        基板に接する面の幅と厚さの比（``"round"`` では使わない）。
    angle_deg
        Side angle of ``"parallelogram"``.
        ``"parallelogram"`` の側面の角度。
    twist_period_nm
        Half-turn length of ``"twisted"``.
        ``"twisted"`` の半回転の長さ。
    """

    kind: str
    aspect: float = 1.0
    angle_deg: float = 90.0
    twist_period_nm: float = 0.0

    def section(self, thickness_nm: float, twist_phase_deg: float = 0.0) -> sf.FiberSection:
        """The section of a fiber of this thickness. / この厚さの繊維の断面。"""
        return sf.FiberSection(self.kind, self.aspect * thickness_nm, thickness_nm,
                               self.angle_deg, self.twist_period_nm, twist_phase_deg)


# Section shapes: the main-table ones (section 2 of the design) and the levels
# of the section sweep. The twisted levels are 2 times as wide as thick, so
# their turn shows as a change of height; their half-turn lengths have no
# source.
# 断面の形。主表のもの（設計の 2 節）と断面掃引の水準。ねじれの水準は幅を厚さの
# 2 倍にして、回転が高さの変化として現れるようにした。半回転の長さに出典は無い。
SECTION_LEVELS: Dict[str, SectionSpec] = {
    "round": SectionSpec("round"),
    "rect1.3": SectionSpec("rectangle", 1.3),
    "rect2": SectionSpec("rectangle", 2.0),
    "rect4": SectionSpec("rectangle", 4.0),
    "rect6": SectionSpec("rectangle", 6.0),
    "para2-60": SectionSpec("parallelogram", 2.0, 60.0),
    "para2-75": SectionSpec("parallelogram", 2.0, 75.0),
    "twist2-p150": SectionSpec("twisted", 2.0, twist_period_nm=150.0),
    "twist2-p300": SectionSpec("twisted", 2.0, twist_period_nm=300.0),
    "twist2-p600": SectionSpec("twisted", 2.0, twist_period_nm=600.0),
}


@dataclass(frozen=True)
class Condition:
    """
    The scene settings taken from one bundled scan.
    同梱スキャン 1 枚から取ったシーンの設定。

    Attributes
    ----------
    name
        Key of the bundled scan in `kink_reference_score.SCANS`.
        `kink_reference_score.SCANS` での同梱スキャンの名前。
    scan_um
        Scan width and height (µm).
        走査範囲の幅と高さ（µm）。
    height_range_nm
        10th and 90th percentile of the fragments' median heights; fiber
        thicknesses are drawn uniformly between them.
        断片の高さ中央値の 10 と 90 パーセンタイル。繊維の厚さはその間で一様に引く。
    length_density
        Fiber length per area (µm per µm²).
        面積あたりの繊維長（µm/µm²）。
    particle_density
        Round particles per µm².
        1 µm² あたりの丸い粒子の数。
    particle_peak_q10_50_90
        10th, 50th and 90th percentile of the particles' peak heights (nm).
        粒子の頂点高さの 10・50・90 パーセンタイル（nm）。
    glitch
        Bands of displaced scan lines, ``(rows, offset_nm)`` each.
        ずれた走査線の帯。各要素は ``(行数, オフセット_nm)``。
    white_noise_nm, line_noise_nm, tilt_nm, bowl_nm, roughness_nm
        Background of `synthetic_fibers.render_scan`.
        `synthetic_fibers.render_scan` の背景。
    target_width_px
        The scan's median apparent width W (pixels): reported beside the
        synthetic one, and the length unit of `KINK_SPACING_W`,
        `SMOOTH_RADIUS_MIN_W` and `PARTICLE_NEAR_W`.
        スキャンの見かけ幅 W の中央値（画素）。合成の値と並べて報告し、
        `KINK_SPACING_W`・`SMOOTH_RADIUS_MIN_W`・`PARTICLE_NEAR_W` の長さの単位にする。
    section
        Key of `SECTION_LEVELS` drawn in the main table.
        主表で描く `SECTION_LEVELS` のキー。
    """

    name: str
    scan_um: float
    height_range_nm: Tuple[float, float]
    length_density: float
    particle_density: float
    particle_peak_q10_50_90: Tuple[float, float, float]
    glitch: Tuple[Tuple[int, float], ...]
    white_noise_nm: float
    line_noise_nm: float
    tilt_nm: float
    bowl_nm: float
    roughness_nm: float
    target_width_px: float
    section: str

    @property
    def nm_per_px(self) -> float:
        """Pixel size (nm). / 画素サイズ（nm）。"""
        return self.scan_um * 1000.0 / FIELD_PX


# Values recorded by scripts/measure_docs.py (bundled_scene_stats,
# synthetic_background_match), rounded; `design` compares them with the
# recordings.
# scripts/measure_docs.py が記録した値（bundled_scene_stats、
# synthetic_background_match）を丸めたもの。`design` が記録と照合する。
CONDITIONS: Dict[str, Condition] = {
    "hplantTOC": Condition(
        name="hplantTOC", scan_um=2.0, height_range_nm=(1.256, 2.267),
        length_density=1.012, particle_density=66.38,
        particle_peak_q10_50_90=(0.415, 0.520, 0.986), glitch=((3, -5.504),),
        white_noise_nm=0.04266, line_noise_nm=0.02060, tilt_nm=2.058,
        bowl_nm=-1.691, roughness_nm=0.100,
        target_width_px=7.625, section="rect1.3"),
    "tunicate": Condition(
        name="tunicate", scan_um=5.0, height_range_nm=(3.311, 10.210),
        length_density=1.679, particle_density=1.884,
        particle_peak_q10_50_90=(0.358, 0.504, 0.995), glitch=(),
        white_noise_nm=0.02743, line_noise_nm=0.04571, tilt_nm=321.4,
        bowl_nm=-15.21, roughness_nm=0.075,
        target_width_px=8.0, section="para2-60"),
    "NDTOC": Condition(
        name="NDTOC", scan_um=2.0, height_range_nm=(0.737, 2.803),
        length_density=4.706, particle_density=90.43,
        particle_peak_q10_50_90=(0.852, 1.013, 1.433), glitch=(),
        white_noise_nm=0.06429, line_noise_nm=0.04377, tilt_nm=4.382,
        bowl_nm=21.89, roughness_nm=0.25,
        target_width_px=8.625, section="rect1.3"),
}
CONDITION_ORDER = ("hplantTOC", "tunicate", "NDTOC")


def condition_section(name: str, thickness_nm: float) -> sf.FiberSection:
    """
    The main-table section of a condition at a given thickness.
    条件の主表の断面を、与えた厚さで返す。
    """
    return SECTION_LEVELS[CONDITIONS[name].section].section(thickness_nm)


# ===== Fiber geometry =====

FIBER_LENGTH_MIN_NM = 100.0
P_KINKED = 0.5
KINK_RATE_PER_UM = 2.0
KINK_SPACING_W = 4.0
KINK_INTERIOR_RANGE_DEG = (60.0, 175.0)
SMOOTH_SEGMENT_NM = 200.0
SMOOTH_P_STRAIGHT = 0.3
SMOOTH_RADIUS_MIN_W = 5.0
SMOOTH_RADIUS_MAX_NM = 10000.0
# Glitch bands are kept this many rows from the top and bottom edges.
# グリッチの帯は上下の端からこの行数だけ離す。
GLITCH_EDGE_ROWS = 10

# ===== Matching =====

MATCH_TOL_W = 0.5
MATCH_TOL_MIN_PX = 2.0
CONTACT_FACTOR = 1.0
# A fiber that comes back near itself counts as a contact only between points
# this many widths apart along it, so its own neighbours are not contacts.
# 自分自身に近づく繊維は、沿って測ってこの幅数以上離れた点どうしでだけ接触とする。
# 自分の隣の点を接触と数えないため。
SELF_CONTACT_ARC_W = 4.0
PIECE_OVERLAP_W = 1.0
PIECE_OVERLAP_FRACTION = 0.2
KINK_TOL_W = 1.0
ANGLE_BINS = (60.0, 90.0, 120.0, 135.0, 150.0, 165.0, 175.0)
# A false fragment lies on a particle when it passes within this many widths
# of a particle's center.
# 偽の断片は、粒子の中心からこの幅数以内を通るとき粒子の上にあるとする。
PARTICLE_NEAR_W = 1.0

# ===== Runs =====

MAIN_SEEDS = tuple(range(20))
SWEEP_SEEDS = tuple(range(5))
PILOT_SEED = 1000

SWEEP_BASE = "hplantTOC"
# One factor at a time on SWEEP_BASE; the value 1 of a scale, the nominal tip
# radius and the condition's own section are the base. The tip radius runs
# past the specified range so the scans' apparent width is crossed.
# SWEEP_BASE に対し 1 因子ずつ変える。倍率の 1、公称の先端半径、条件自身の断面が
# 基準。先端半径は仕様の範囲を越えて振り、スキャンの見かけ幅をまたぐようにする。
SWEEPS: Dict[str, Tuple] = {
    "section": tuple(SECTION_LEVELS),
    "tip_radius_nm": (4.0, 7.0, 10.0, 20.0, 40.0),
    "scan_um": (1.0, 2.0, 4.0, 8.0),
    "white_noise_scale": (0.5, 1.0, 2.0, 4.0),
    "roughness_scale": (0.0, 1.0, 2.0),
    "bowl_scale": (0.0, 1.0, 4.0),
    "fiber_density_scale": (0.5, 1.0, 2.0, 4.0),
    "particle_density_scale": (0.0, 1.0, 3.0),
    "glitch_bands": (0.0, 1.0, 4.0),
}
# Negative controls, on every condition.
# 陰性対照。各条件で行う。
CONTROLS = ("background_only", "background_particles", "smooth_only")


@dataclass(frozen=True)
class SceneSpec:
    """
    Everything that decides one scene.
    1 シーンを決めるもののすべて。

    Attributes
    ----------
    condition
        Key of `CONDITIONS`.
        `CONDITIONS` のキー。
    seed
        Scene seed; it draws the fibers, particles, glitch rows and noise.
        シーンのシード。繊維・粒子・グリッチの行・ノイズを引く。
    overrides
        ``(SWEEPS key, value)`` pairs.
        ``(SWEEPS のキー, 値)`` の組。
    control
        One of `CONTROLS`, or empty.
        `CONTROLS` のどれか、または空。
    """

    condition: str
    seed: int
    overrides: Tuple[Tuple[str, object], ...] = ()
    control: str = ""

    @property
    def group(self) -> str:
        """The scene's tag without its seed. / シードを除いたシーンのタグ。"""
        parts = [self.condition]
        parts += [f"{k}-{v}" if isinstance(v, str) else f"{k}{v:g}" for k, v in self.overrides]
        if self.control:
            parts.append(self.control)
        return "_".join(parts)

    @property
    def tag(self) -> str:
        """File-name tag of the scene. / シーンのファイル名用タグ。"""
        return f"{self.group}_s{self.seed}"


def scene_sets() -> Dict[str, List[SceneSpec]]:
    """
    The scenes of the main table, the sweeps and the controls.
    主表・掃引・対照のシーン。
    """
    main = [SceneSpec(c, s) for c in CONDITION_ORDER for s in MAIN_SEEDS]
    sweeps = [SceneSpec(SWEEP_BASE, s, ((k, v if isinstance(v, str) else float(v)),))
              for k, levels in SWEEPS.items() for v in levels for s in SWEEP_SEEDS]
    controls = [SceneSpec(c, s, (), ctl)
                for c in CONDITION_ORDER for ctl in CONTROLS for s in SWEEP_SEEDS]
    return {"main": main, "sweeps": sweeps, "controls": controls}


# ===== Scene construction =====


@dataclass
class TruthFiber:
    """
    One drawn fiber in bundle coordinates (the raw scan less its first row and column).
    描いた繊維 1 本。バンドル座標（生スキャンから先頭の行と列を除いたもの）で表す。

    Attributes
    ----------
    height_nm, width_px
        Crest height (nm) and apparent width (pixels) of the drawn section
        under the probe at each point; they vary along a twisted fiber only.
        各点で描いた断面の、探針を通した稜の高さ（nm）と見かけ幅（画素）。
        ねじれた繊維でだけ沿って変わる。
    scale_px
        Median of `width_px`, the length unit of the matching tolerances.
        `width_px` の中央値。照合の許容幅の長さの単位。
    """

    x: np.ndarray
    y: np.ndarray
    s_nm: np.ndarray
    inside: np.ndarray
    height_nm: np.ndarray
    width_px: np.ndarray
    scale_px: float
    kind: str
    kink_index: np.ndarray
    kink_angle_deg: np.ndarray


@dataclass
class Scene:
    """
    A built scene: its rendering inputs and its truth.
    組み立てたシーン。描画の入力と真値。
    """

    spec: SceneSpec
    nm_per_px: float
    fibers: List[TruthFiber]
    particles: List[Tuple[float, float, float]]
    render_kwargs: dict
    centerlines: List[sf.Centerline]


def _fwhm_nm(d: np.ndarray, prof: np.ndarray) -> float:
    """
    Full width at half maximum of a sampled profile (nm), between its outermost crossings.
    標本化した断面の半値全幅（nm）。最も外側の交点の間で測る。
    """
    half = 0.5 * float(prof.max())
    above = np.flatnonzero(prof >= half)
    i, j = int(above[0]), int(above[-1])
    left = d[i - 1] + (half - prof[i - 1]) * (d[i] - d[i - 1]) / (prof[i] - prof[i - 1])
    right = d[j] + (half - prof[j]) * (d[j + 1] - d[j]) / (prof[j + 1] - prof[j])
    return float(right - left)


def section_truth(section: sf.FiberSection, tip_nm: float,
                  turn_rad: float = 0.0) -> Tuple[float, float]:
    """
    Crest height and apparent width (nm) of a section drawn under the probe.
    探針を通して描いた断面の稜の高さと見かけ幅（nm）。

    Notes
    -----
    The probe's apex reaches the section's highest point, so the crest height
    is the section's own height; the apparent width is the full width at half
    of it. A round section uses the closed form `dilated_round_section`, the
    others the profile `render_scan` draws them with.
    探針の先端は断面の最も高い点に届くので、稜の高さは断面自身の高さであり、
    見かけ幅はその半分の高さでの全幅である。円形の断面は閉じた式
    `dilated_round_section` を、それ以外は `render_scan` が描くのと同じ断面を使う。
    """
    if section.kind == "round":
        radius = section.thickness_nm / 2.0
        lo, hi = 0.0, float(sf._round_section_extent_nm(radius, tip_nm, TIP_HALF_ANGLE_DEG))
        for _ in range(80):
            mid = 0.5 * (lo + hi)
            h = float(sf.dilated_round_section(radius, mid, tip_nm, TIP_HALF_ANGLE_DEG))
            lo, hi = (mid, hi) if h > radius else (lo, mid)
        return float(section.thickness_nm), 2.0 * 0.5 * (lo + hi)
    d, prof = sf.dilated_section_profile(section, tip_nm, TIP_HALF_ANGLE_DEG, turn_rad)
    height = float(sf.section_outline(section, turn_rad)[:, 1].max())
    return height, _fwhm_nm(d, prof)


def fiber_truth(section: sf.FiberSection, tip_nm: float,
                s_nm: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
    """
    Crest height and apparent width (nm) at each arc position of a drawn fiber.
    描いた繊維の各弧長位置での稜の高さと見かけ幅（nm）。

    Notes
    -----
    A twisted fiber is tabulated at the `synthetic_fibers.TWIST_TABLE_ANGLES`
    turning angles and interpolated between them, as `render_scan` draws it.
    ねじれた繊維は `synthetic_fibers.TWIST_TABLE_ANGLES` 個の回転角で表にし、
    その間を補間する。`render_scan` が描くのと同じ扱い。
    """
    if section.kind != "twisted":
        h, w = section_truth(section, tip_nm)
        return np.full(s_nm.shape, h), np.full(s_nm.shape, w)
    k_tab = sf.TWIST_TABLE_ANGLES
    tab = np.array([section_truth(section, tip_nm, math.pi * j / k_tab) for j in range(k_tab)])
    tab = np.vstack([tab, tab[:1]])
    turn = (math.pi * s_nm / section.twist_period_nm
            + math.radians(section.twist_phase_deg)) % math.pi
    grid = np.arange(k_tab + 1) * (math.pi / k_tab)
    return np.interp(turn, grid, tab[:, 0]), np.interp(turn, grid, tab[:, 1])


def _fiber_path(rng: np.random.Generator, length_nm: float, kinked: bool, nm_px: float,
                width_nm: float) -> Tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """
    Heading of each step of one fiber, with its kink points and their interior angles.
    繊維 1 本の各ステップの向きと、キンクの点およびその内角。
    """
    step = sf.CENTERLINE_STEP_PX * nm_px
    m = max(int(round(length_nm / step)), 2)
    turn = np.zeros(m)
    curv = np.zeros(m)
    kinks: List[int] = []
    angles: List[float] = []
    if kinked:
        spacing = KINK_SPACING_W * width_nm
        p = spacing + rng.exponential(1000.0 / KINK_RATE_PER_UM)
        while p <= m * step - spacing:
            k = int(round(p / step))
            interior = rng.uniform(*KINK_INTERIOR_RANGE_DEG)
            turn[k] = rng.choice((-1.0, 1.0)) * math.radians(180.0 - interior)
            kinks.append(k)
            angles.append(interior)
            p += spacing + rng.exponential(1000.0 / KINK_RATE_PER_UM)
    else:
        seg = max(int(round(SMOOTH_SEGMENT_NM / step)), 1)
        r_min = SMOOTH_RADIUS_MIN_W * width_nm
        for a in range(0, m, seg):
            if rng.random() >= SMOOTH_P_STRAIGHT:
                radius = math.exp(rng.uniform(math.log(r_min), math.log(SMOOTH_RADIUS_MAX_NM)))
                curv[a:a + seg] = rng.choice((-1.0, 1.0)) / radius
    # theta[k] is the direction of the step from point k to point k + 1; a kink
    # at point k turns the steps after it.
    # theta[k] は点 k から点 k + 1 へのステップの向き。点 k のキンクはそれ以降の
    # ステップを曲げる。
    theta = np.cumsum(curv * step) + np.cumsum(turn)
    return theta, step, np.asarray(kinks, np.int64), np.asarray(angles, float)


def build_scene(spec: SceneSpec) -> Scene:
    """
    Draw the fibers, particles and glitch rows of a scene and its render settings.
    シーンの繊維・粒子・グリッチの行と描画設定を引く。
    """
    cond = CONDITIONS[spec.condition]
    ov = dict(spec.overrides)
    scan_um = ov.get("scan_um", cond.scan_um)
    nm_px = scan_um * 1000.0 / FIELD_PX
    tip_nm = float(ov.get("tip_radius_nm", NOMINAL_TIP_RADIUS_NM))
    shape = SECTION_LEVELS[str(ov.get("section", cond.section))]
    n = FIELD_PX
    ci = CONDITION_ORDER.index(spec.condition)
    fiber_ss, particle_ss, glitch_ss = np.random.SeedSequence([ci, spec.seed]).spawn(3)
    rng = np.random.default_rng(fiber_ss)
    # Spacing and the smallest arc radius are physical lengths, fixed by the
    # condition's width, so the pixel-size sweep draws the same geometry.
    # 間隔と最小の円弧半径は物理長で、条件の幅で決まる。画素サイズの掃引でも
    # 同じ形を描くため。
    width_nm = cond.target_width_px * cond.nm_per_px

    fibers: List[TruthFiber] = []
    lines: List[sf.Centerline] = []
    sections: List[sf.FiberSection] = []
    density = cond.length_density * ov.get("fiber_density_scale", 1.0)
    if spec.control in ("background_only", "background_particles"):
        density = 0.0
    target_nm = density * scan_um * scan_um * 1000.0
    inside_nm = 0.0
    while inside_nm < target_nm:
        length = math.exp(rng.uniform(math.log(FIBER_LENGTH_MIN_NM), math.log(scan_um * 1000.0)))
        kinked = rng.random() < P_KINKED and spec.control != "smooth_only"
        x0, y0 = rng.uniform(0.0, n, 2)
        heading = rng.uniform(0.0, 2.0 * math.pi)
        thickness = rng.uniform(*cond.height_range_nm)
        # Drawn for every fiber, twisted or not, so the fibers of a scene keep
        # their geometry across the levels of the section sweep.
        # ねじれの有無によらず全繊維で引く。断面掃引の水準をまたいで、シーンの
        # 繊維が同じ形を保つため。
        phase = rng.uniform(0.0, 180.0)
        section = shape.section(thickness, phase)
        theta, step, kinks, angles = _fiber_path(rng, length, kinked, nm_px, width_nm)
        x = np.concatenate([[x0], x0 + np.cumsum(np.cos(theta + heading)) * step / nm_px])
        y = np.concatenate([[y0], y0 + np.cumsum(np.sin(theta + heading)) * step / nm_px])
        line = sf.Centerline(x, y, kinks, angles, "kinked" if kinked else "smooth",
                             float("inf"))
        lines.append(line)
        sections.append(section)
        xb, yb = x - BUNDLE_SHIFT_PX, y - BUNDLE_SHIFT_PX
        inside = (xb >= 0) & (xb <= n - 2) & (yb >= 0) & (yb <= n - 2)
        s_nm = np.arange(len(x)) * step
        h_nm, w_nm = fiber_truth(section, tip_nm, s_nm)
        w_px = w_nm / nm_px
        fibers.append(TruthFiber(xb, yb, s_nm, inside, h_nm, w_px, float(np.median(w_px)),
                                 line.kind, kinks, angles))
        inside_nm += float(np.count_nonzero(inside[1:] & inside[:-1])) * step

    prng = np.random.default_rng(particle_ss)
    particles: List[Tuple[float, float, float]] = []
    p_density = cond.particle_density * ov.get("particle_density_scale", 1.0)
    if spec.control in ("background_only", "smooth_only"):
        p_density = 0.0
    q10, q50, q90 = cond.particle_peak_q10_50_90
    sigma = (math.log(q90) - math.log(q10)) / (2.0 * 1.2815515655446004)
    for _ in range(int(round(p_density * scan_um * scan_um))):
        px, py = prng.uniform(0.0, n, 2)
        particles.append((float(px), float(py), float(q50 * math.exp(sigma * prng.normal()))))

    grng = np.random.default_rng(glitch_ss)
    bands: List[Tuple[int, int, float]] = []
    glitch = list(cond.glitch)
    if "glitch_bands" in ov:
        template = cond.glitch[0] if cond.glitch else (3, -5.504)
        glitch = [template] * int(ov["glitch_bands"])
    for rows, offset in glitch:
        first = int(grng.integers(GLITCH_EDGE_ROWS, n - GLITCH_EDGE_ROWS - rows))
        bands.append((first, first + rows, float(offset)))

    render_kwargs = dict(
        shape=(n, n), nm_per_px=nm_px, sections=tuple(sections), taper_nm=0.0,
        tip_radius_nm=tip_nm, tip_half_angle_deg=TIP_HALF_ANGLE_DEG,
        noise_nm=cond.white_noise_nm * ov.get("white_noise_scale", 1.0),
        line_noise_nm=cond.line_noise_nm, tilt_nm=cond.tilt_nm,
        bowl_nm=cond.bowl_nm * ov.get("bowl_scale", 1.0),
        roughness_nm=cond.roughness_nm * ov.get("roughness_scale", 1.0),
        roughness_corr_nm=ROUGHNESS_CORR_NM, roughness_hurst=ROUGHNESS_HURST,
        seed=spec.seed, particles=tuple(particles), glitch_bands=tuple(bands))
    return Scene(spec, nm_px, fibers, particles, render_kwargs, lines)


# ===== Truth pieces and contacts =====


def contact_flags(fibers: Sequence[TruthFiber], nm_px: float) -> List[np.ndarray]:
    """
    Per fiber, which in-image points lie in a contact zone with another fiber or itself.
    繊維ごとに、画像内のどの点が別の繊維または自分自身との接触域にあるか。
    """
    from scipy.spatial import cKDTree
    pts, owner, index = [], [], []
    for i, f in enumerate(fibers):
        sel = np.flatnonzero(f.inside)
        pts.append(np.column_stack([f.x[sel], f.y[sel]]))
        owner.append(np.full(len(sel), i))
        index.append(sel)
    flags = [np.zeros(len(f.x), bool) for f in fibers]
    if not fibers or not sum(len(p) for p in pts):
        return flags
    allp = np.concatenate(pts)
    allo = np.concatenate(owner)
    alli = np.concatenate(index)
    tree = cKDTree(allp)
    wmax = max(f.scale_px for f in fibers)
    for i, f in enumerate(fibers):
        sel = np.flatnonzero(f.inside)
        if not len(sel):
            continue
        near = tree.query_ball_point(np.column_stack([f.x[sel], f.y[sel]]),
                                     CONTACT_FACTOR * (f.scale_px + wmax))
        for a, cand in zip(sel, near):
            for b in cand:
                j = allo[b]
                d = math.hypot(f.x[a] - allp[b, 0], f.y[a] - allp[b, 1])
                if d >= CONTACT_FACTOR * (f.scale_px + fibers[j].scale_px):
                    continue
                if j != i or abs(f.s_nm[a] - f.s_nm[alli[b]]) > SELF_CONTACT_ARC_W * f.scale_px * nm_px:
                    flags[i][a] = True
                    break
    return flags


def truth_pieces(fibers: Sequence[TruthFiber], contact: Sequence[np.ndarray]) -> List[dict]:
    """
    Runs of in-image points outside contact zones, with how each end is bounded.
    接触域の外にある画像内の点の連なりと、その両端が何で区切られているか。
    """
    pieces = []
    for i, (f, c) in enumerate(zip(fibers, contact)):
        ok = f.inside & ~c
        k = 0
        m = len(ok)
        while k < m:
            if not ok[k]:
                k += 1
                continue
            a = k
            while k < m and ok[k]:
                k += 1
            b = k - 1

            def end_kind(edge: int) -> str:
                if edge < 0 or edge >= m:
                    return "end"
                return "contact" if f.inside[edge] else "frame"

            pieces.append(dict(fiber=i, first=a, last=b,
                               length_nm=float(f.s_nm[b] - f.s_nm[a]),
                               ends=sorted((end_kind(a - 1), end_kind(b + 1)))))
    return pieces


# ===== Detections =====


@dataclass
class Detection:
    """
    One fragment the analysis reports, in bundle coordinates.
    解析が報告する断片 1 つ。バンドル座標で表す。
    """

    x: np.ndarray
    y: np.ndarray
    length_nm: float
    height_nm: float
    width_nm: Optional[float]
    kink_xy: np.ndarray
    kink_angle_deg: np.ndarray
    unjudged_xy: np.ndarray


def detections_from_bundle(bundle: str) -> List[Detection]:
    """
    The fragments of a bundle as `measure.measure_bundle` reports them.
    `measure.measure_bundle` が報告するバンドルの断片。
    """
    from afm_nanofiber_analyzer import measure
    res = measure.measure_bundle(bundle)
    out = []
    for f, st in zip(res.fibers, res.stats):
        ox, oy = float(f.data[0]), float(f.data[1])
        x = np.asarray(f.xtrack, float) + ox
        y = np.asarray(f.ytrack, float) + oy
        ki = np.asarray(f.kink_indices, np.int64)
        ui = np.asarray(getattr(f, "unjudged_indices", ()), np.int64)
        width = st.width_nm if st.width_measured and np.isfinite(st.width_nm) else None
        out.append(Detection(
            x, y, float(st.length_nm), float(st.height_median_nm), width,
            np.column_stack([x[ki], y[ki]]) if len(ki) else np.zeros((0, 2)),
            np.asarray(st.kink_angles_deg, float),
            np.column_stack([x[ui], y[ui]]) if len(ui) else np.zeros((0, 2))))
    return out


def _densify(x: np.ndarray, y: np.ndarray, step: float = 0.25) -> np.ndarray:
    s = np.concatenate([[0.0], np.cumsum(np.hypot(np.diff(x), np.diff(y)))])
    if len(x) < 2 or s[-1] == 0:
        return np.column_stack([x[:1], y[:1]])
    su = np.arange(0.0, s[-1] + 1e-9, step)
    return np.column_stack([np.interp(su, s, x), np.interp(su, s, y)])


# ===== Scoring =====


def evaluate(scene: Scene, detections: Sequence[Detection]) -> dict:
    """
    Score the detections of one scene against its truth (section 5 of the design).
    1 シーンの検出をその真値に対して採点する（設計の 5 節）。
    """
    from scipy.optimize import linear_sum_assignment
    from scipy.spatial import cKDTree

    fibers = scene.fibers
    nm_px = scene.nm_per_px
    contact = contact_flags(fibers, nm_px)
    pieces = truth_pieces(fibers, contact)
    trees = []
    for f in fibers:
        sel = np.flatnonzero(f.inside)
        trees.append((cKDTree(np.column_stack([f.x[sel], f.y[sel]])) if len(sel) else None, sel))
    tol = [max(MATCH_TOL_MIN_PX, MATCH_TOL_W * f.scale_px) for f in fibers]

    # Fragment -> fiber.
    # 断片 -> 繊維。
    assign: List[Optional[int]] = []
    dense = [_densify(d.x, d.y) for d in detections]
    for p in dense:
        best, best_d = None, math.inf
        if len(p) >= 2:
            for i, (tree, _sel) in enumerate(trees):
                if tree is None:
                    continue
                med = float(np.median(tree.query(p)[0]))
                if med < best_d:
                    best, best_d = i, med
        assign.append(best if best is not None and best_d <= tol[best] else None)

    # Coverage of truth points, per fragment.
    # 断片ごとの、真値の点の被覆。
    covered = [np.zeros(len(f.x), bool) for f in fibers]
    cover_by: Dict[int, np.ndarray] = {}
    for k, (p, i) in enumerate(zip(dense, assign)):
        if i is None:
            continue
        tree, sel = trees[i]
        hit = np.zeros(len(fibers[i].x), bool)
        frag_tree = cKDTree(p)
        d, _ = frag_tree.query(np.column_stack([fibers[i].x[sel], fibers[i].y[sel]]))
        hit[sel[d <= tol[i]]] = True
        cover_by[k] = hit
        covered[i] |= hit

    # Piece correspondence.
    # 区間の対応。
    step_nm = sf.CENTERLINE_STEP_PX * nm_px
    piece_frags: List[List[int]] = [[] for _ in pieces]
    frag_pieces: Dict[int, List[int]] = {k: [] for k in cover_by}
    for q, pc in enumerate(pieces):
        need = max(PIECE_OVERLAP_W * fibers[pc["fiber"]].scale_px * nm_px,
                   PIECE_OVERLAP_FRACTION * pc["length_nm"])
        for k, hit in cover_by.items():
            if assign[k] != pc["fiber"]:
                continue
            over = float(np.count_nonzero(hit[pc["first"]:pc["last"] + 1])) * step_nm
            if over >= need:
                piece_frags[q].append(k)
                frag_pieces[k].append(q)
    lengths = []
    for q, pc in enumerate(pieces):
        ks = piece_frags[q]
        if len(ks) == 1 and len(frag_pieces[ks[0]]) == 1:
            lengths.append(dict(ends="+".join(pc["ends"]), truth_nm=pc["length_nm"],
                                measured_nm=detections[ks[0]].length_nm))

    # Height and width of matched fragments.
    # 対応した断片の高さと幅。
    heights, widths = [], []
    for k, i in enumerate(assign):
        if i is None:
            continue
        f = fibers[i]
        # The truth of a fragment is the median over the points it covers, which
        # differs from the fiber's only along a twisted fiber.
        # 断片の真値は、それが覆う点での中央値。違いが出るのはねじれた繊維だけ。
        on = cover_by[k] if np.any(cover_by[k]) else f.inside
        heights.append(dict(truth_nm=float(np.median(f.height_nm[on])),
                            measured_nm=detections[k].height_nm,
                            isolated=len(frag_pieces[k]) == 1))
        if detections[k].width_nm is not None:
            widths.append(dict(truth_nm=float(np.median(f.width_px[on])) * nm_px,
                               measured_nm=detections[k].width_nm))

    # Kinks.
    # キンク。
    truth_kinks, det_kinks = [], []
    for i, f in enumerate(fibers):
        frags = [k for k, a in enumerate(assign) if a == i]
        det = [(k, j) for k in frags for j in range(len(detections[k].kink_xy))]
        contact_s = f.s_nm[contact[i]]
        tol_k = KINK_TOL_W * f.scale_px
        refs = []
        for kk, ang in zip(f.kink_index, f.kink_angle_deg):
            if not f.inside[kk]:
                continue
            near_contact = bool(len(contact_s)) and float(
                np.min(np.abs(contact_s - f.s_nm[kk]))) <= f.scale_px * nm_px
            cls = "contact" if near_contact else ("assessable" if covered[i][kk] else "uncovered")
            refs.append(dict(x=float(f.x[kk]), y=float(f.y[kk]), angle=float(ang), cls=cls,
                             found=False, measured=None, unjudged=False))
        assess = [r for r in refs if r["cls"] == "assessable"]
        used = [False] * len(det)
        if assess and det:
            cost = np.array([[math.hypot(r["x"] - detections[k].kink_xy[j, 0],
                                         r["y"] - detections[k].kink_xy[j, 1]) for k, j in det]
                             for r in assess])
            rows, cols = linear_sum_assignment(np.where(cost <= tol_k, cost, 1e6))
            for a, b in zip(rows, cols):
                if cost[a, b] <= tol_k:
                    k, j = det[b]
                    assess[a]["found"] = True
                    assess[a]["measured"] = float(detections[k].kink_angle_deg[j])
                    used[b] = True
        for r in assess:
            if not r["found"]:
                r["unjudged"] = any(
                    math.hypot(r["x"] - u[0], r["y"] - u[1]) <= tol_k
                    for k in frags for u in detections[k].unjudged_xy)
        others = [r for r in refs if r["cls"] != "assessable"]
        cx, cy = f.x[contact[i]], f.y[contact[i]]
        for b, (k, j) in enumerate(det):
            if used[b]:
                det_kinks.append(dict(cls="found", fiber_kind=f.kind))
                continue
            px, py = detections[k].kink_xy[j]
            at_contact = (any(math.hypot(px - r["x"], py - r["y"]) <= tol_k for r in others)
                          or (len(cx) and float(np.min(np.hypot(cx - px, cy - py))) <= tol_k))
            det_kinks.append(dict(cls="at_contact" if at_contact else "false", fiber_kind=f.kind))
        truth_kinks.extend(refs)
    for k, i in enumerate(assign):
        if i is None:
            det_kinks.extend(dict(cls="on_false_fragment", fiber_kind="")
                             for _ in range(len(detections[k].kink_xy)))

    # Detection totals.
    # 検出の合計。
    part = np.array([(px - BUNDLE_SHIFT_PX, py - BUNDLE_SHIFT_PX)
                     for px, py, _d in scene.particles]).reshape(-1, 2)
    wref = CONDITIONS[scene.spec.condition].target_width_px
    false_frag = []
    for k, i in enumerate(assign):
        if i is not None:
            continue
        p = dense[k]
        on_particle = bool(len(part)) and float(np.min(cKDTree(part).query(p)[0])) <= PARTICLE_NEAR_W * wref
        false_frag.append(dict(length_nm=detections[k].length_nm, on_particle=on_particle))
    truth_len = sum(float(np.count_nonzero(f.inside[1:] & f.inside[:-1])) * step_nm for f in fibers)
    covered_len = sum(float(np.count_nonzero(c[1:] & c[:-1])) * step_nm for c in covered)
    kinds = {i: f.kind for i, f in enumerate(fibers)}
    matched_len = {"kinked": 0.0, "smooth": 0.0}
    for k, i in enumerate(assign):
        if i is not None:
            matched_len[kinds[i]] += detections[k].length_nm
    area = (FIELD_PX - 1) ** 2 * (nm_px / 1000.0) ** 2
    return dict(
        tag=scene.spec.tag, area_um2=area, truth_length_nm=truth_len, covered_length_nm=covered_len,
        fragment_length_nm=sum(d.length_nm for d in detections),
        matched_length_nm=matched_len, fragments=len(detections),
        matched_fragments=sum(a is not None for a in assign), false_fragments=false_frag,
        widths_px=[d.width_nm / nm_px for d in detections if d.width_nm is not None],
        pieces=len(pieces), one_to_one=len(lengths), lengths=lengths, heights=heights,
        widths=widths, truth_kinks=truth_kinks, detected_kinks=det_kinks,
        fibers=[dict(height_nm=float(np.median(f.height_nm[f.inside])) if np.any(f.inside) else None,
                     inside=int(np.count_nonzero(f.inside)),
                     covered=int(np.count_nonzero(c & f.inside)))
                for f, c in zip(fibers, covered)])


# ===== Running =====


def run_scene(spec: SceneSpec, out_dir: Path) -> dict:
    """
    Render, analyze and score one scene; the score is cached as JSON.
    1 シーンを描き、解析し、採点する。採点は JSON として保存する。
    """
    from afm_nanofiber_analyzer.pipeline import ProcParams, process_file
    out_dir.mkdir(parents=True, exist_ok=True)
    result = out_dir / f"{spec.tag}.json"
    if result.is_file():
        return json.loads(result.read_text(encoding="utf-8"))
    scene = build_scene(spec)
    try:
        if not (out_dir / f"{spec.tag}.b2z").is_file():
            lines, kwargs = list(scene.centerlines), dict(scene.render_kwargs)
            if not lines:
                # render_scan needs a centerline; one lying wholly outside the
                # image draws nothing in it, so the scene is its background alone.
                # render_scan は中心線を要する。画像の完全に外にある中心線は画像内に
                # 何も描かないので、シーンは背景だけになる。
                far = np.array([-1.0e4, -1.0e4 + 10.0])
                lines = [sf.Centerline(far, np.full(2, -1.0e4), np.zeros(0, np.int64),
                                       np.zeros(0), "smooth", float("inf"))]
                kwargs["sections"] = (SECTION_LEVELS["round"].section(1.0),)
            scan = sf.render_scan(lines, **kwargs)
            txt = out_dir / f"{spec.tag}.txt"
            sf.write_afm_text(scan, str(txt))
            process_file(str(txt), ProcParams(), scan_size_um=scan.scan_size_um,
                         scan_size_source="manual", output_dir=str(out_dir))
        score = evaluate(scene, detections_from_bundle(str(out_dir / f"{spec.tag}.b2z")))
    except Exception as exc:  # reported, never dropped (design section 7)
        score = dict(tag=spec.tag, failed=f"{type(exc).__name__}: {exc}")
    result.write_text(json.dumps(score), encoding="utf-8")
    return score


def _run_one(args: Tuple[SceneSpec, str]) -> str:
    spec, out = args
    run_scene(spec, Path(out))
    return spec.tag


def run_set(name: str, out_dir: Path, workers: int) -> None:
    """
    Run every scene of one set (`scene_sets`), in parallel processes.
    1 つの組（`scene_sets`）の全シーンを並列プロセスで実行する。
    """
    specs = scene_sets()[name]
    jobs = [(s, str(out_dir)) for s in specs]
    with ProcessPoolExecutor(max_workers=workers) as pool:
        for i, tag in enumerate(pool.map(_run_one, jobs), 1):
            print(f"[{i}/{len(jobs)}] {tag}", flush=True)


# ===== Summaries =====


def spread(values: Sequence[float]) -> dict:
    """
    Median, quartiles, 2.5 and 97.5 percentiles and count of a sample.
    標本の中央値・四分位・2.5 と 97.5 パーセンタイル・件数。
    """
    v = np.asarray([x for x in values if x is not None and np.isfinite(x)], float)
    if not len(v):
        return dict(n=0)
    q = np.percentile(v, [2.5, 25, 50, 75, 97.5])
    return dict(n=int(len(v)), median=float(q[2]), q25=float(q[1]), q75=float(q[3]),
                p2_5=float(q[0]), p97_5=float(q[4]))


def summarize(scores: Sequence[dict]) -> dict:
    """
    The reported quantities (section 6 of the design) over a group of scenes.
    シーンの集まりに対する報告量（設計の 6 節）。
    """
    ok = [s for s in scores if "failed" not in s]
    out: dict = dict(scenes=len(scores), failed=[s["tag"] for s in scores if "failed" in s])
    out["fragment_width_px"] = spread([w for s in ok for w in s["widths_px"]])
    h = [x for s in ok for x in s["heights"]]
    out["height_error_nm"] = spread([x["measured_nm"] - x["truth_nm"] for x in h])
    out["height_error_rel"] = spread([(x["measured_nm"] - x["truth_nm"]) / x["truth_nm"] for x in h])
    out["width_error_nm"] = spread([x["measured_nm"] - x["truth_nm"] for s in ok for x in s["widths"]])
    by_end: Dict[str, List[float]] = {}
    for s in ok:
        for x in s["lengths"]:
            by_end.setdefault(x["ends"], []).append(x["measured_nm"] - x["truth_nm"])
    out["length_error_nm"] = {k: spread(v) for k, v in sorted(by_end.items())}
    tl = sum(s["truth_length_nm"] for s in ok)
    fl = sum(s["fragment_length_nm"] for s in ok)
    ml = sum(sum(s["matched_length_nm"].values()) for s in ok)
    area = sum(s["area_um2"] for s in ok)
    out["covered_fraction"] = sum(s["covered_length_nm"] for s in ok) / tl if tl else None
    out["on_truth_fraction"] = ml / fl if fl else None
    ff = [x for s in ok for x in s["false_fragments"]]
    out["false_fragments_per_um2"] = dict(
        on_particle=sum(x["on_particle"] for x in ff) / area if area else None,
        elsewhere=sum(not x["on_particle"] for x in ff) / area if area else None)
    tk = [x for s in ok for x in s["truth_kinks"]]
    bins = []
    for lo, hi in zip(ANGLE_BINS[:-1], ANGLE_BINS[1:]):
        sel = [x for x in tk if x["cls"] == "assessable" and lo <= x["angle"] < hi]
        bins.append(dict(range=[lo, hi], assessable=len(sel),
                         found=sum(x["found"] for x in sel),
                         unjudged=sum(x["unjudged"] for x in sel)))
    out["kink_recall_by_angle"] = bins
    out["kink_truth_classes"] = {c: sum(x["cls"] == c for x in tk)
                                 for c in ("assessable", "contact", "uncovered")}
    out["kink_found_of_all"] = sum(x["found"] for x in tk)
    out["kink_angle_error_deg"] = spread([x["measured"] - x["angle"] for x in tk if x["found"]])
    dk = [x for s in ok for x in s["detected_kinks"]]
    for kind in ("kinked", "smooth"):
        length_um = sum(s["matched_length_nm"][kind] for s in ok) / 1000.0
        n_false = sum(x["cls"] == "false" and x["fiber_kind"] == kind for x in dk)
        out[f"false_kinks_per_um_{kind}"] = n_false / length_um if length_um else None
    out["detected_kink_classes"] = {c: sum(x["cls"] == c for x in dk)
                                    for c in ("found", "false", "at_contact", "on_false_fragment")}
    return out


# ===== Design check, self-test and figures =====


def design() -> None:
    """
    Print the conditions beside the values recorded in tests/doc_measurements.json.
    条件を tests/doc_measurements.json の記録値と並べて表示する。
    """
    rec = json.loads((ROOT / "tests" / "doc_measurements.json").read_text(encoding="utf-8"))
    exp = rec["experiments"]

    def value(e: str, key: str):
        return exp.get(e, {}).get("values", {}).get(key)

    pairs = {
        "scan_um": ("bundled_scene_stats", "scan_um", lambda v: v[0]),
        "height_range_nm": ("bundled_scene_stats", "fibers.height_nm_q10_50_90",
                            lambda v: (v[0], v[2])),
        "length_density": ("bundled_scene_stats", "fibers.total_length_um_per_um2", None),
        "particle_density": ("bundled_scene_stats", "particles.round_per_um2", None),
        "particle_peak_q10_50_90": ("bundled_scene_stats", "particles.round_peak_nm_q10_50_90", None),
        "target_width_px": ("bundled_scene_stats", "width.analysis_px", None),
        "white_noise_nm": ("synthetic_background_match", "white_noise_nm", None),
        "line_noise_nm": ("synthetic_background_match", "line_noise_nm", None),
        "tilt_nm": ("synthetic_background_match", "tilt_nm", None),
        "bowl_nm": ("synthetic_background_match", "bowl_nm", None),
        "roughness_nm": ("synthetic_background_match", "roughness_nm", None),
    }
    for name in CONDITION_ORDER:
        cond = CONDITIONS[name]
        print(f"== {name}  ({cond.nm_per_px:.4g} nm/px)")
        for field, (e, key, fn) in pairs.items():
            v = value(e, f"{name}.{key}")
            v = fn(v) if (fn and v is not None) else v
            print(f"  {field:26s} here={getattr(cond, field)!s:28s} recorded={v}")
        print(f"  glitch                     here={cond.glitch} recorded="
              f"{value('bundled_scene_stats', name + '.glitch.bands')}")
        # Apparent width of the thinnest and thickest drawn fiber under the
        # nominal probe, a twisted section at its flat and edge-on turns.
        # 公称の探針で描いた最も薄い繊維と最も厚い繊維の見かけ幅。ねじれた断面は
        # 平らな向きと縁で立つ向き。
        for level, shape in SECTION_LEVELS.items():
            turns = (0.0, math.pi / 2) if shape.kind == "twisted" else (0.0,)
            ws = [section_truth(shape.section(h), NOMINAL_TIP_RADIUS_NM, turn)[1] / cond.nm_per_px
                  for h in cond.height_range_nm for turn in turns]
            mark = "  <- main" if level == cond.section else ""
            print(f"  {level:12s} W {min(ws):.2f}-{max(ws):.2f} px{mark}")
    for k, v in scene_sets().items():
        print(f"{k}: {len(v)} scenes")


def selftest() -> None:
    """
    Score detections made from the truth itself; every check must hold exactly.
    真値そのものから作った検出を採点する。どの確認も厳密に成り立たなければならない。
    """
    specs = [SceneSpec(name, PILOT_SEED) for name in CONDITION_ORDER]
    specs.append(SceneSpec(SWEEP_BASE, PILOT_SEED, (("section", "twist2-p150"),)))
    for spec in specs:
        name = spec.group
        scene = build_scene(spec)
        contact = contact_flags(scene.fibers, scene.nm_per_px)
        pieces = truth_pieces(scene.fibers, contact)
        rng = np.random.default_rng(0)
        dets = []
        for pc in pieces:
            f = scene.fibers[pc["fiber"]]
            sl = slice(pc["first"], pc["last"] + 1)
            if pc["length_nm"] < PIECE_OVERLAP_W * f.scale_px * scene.nm_per_px * 2:
                continue
            # Shift by a third of the tolerance across the fiber.
            # 許容距離の 3 分の 1 だけ繊維を横切る向きにずらす。
            dx, dy = np.gradient(f.x[sl]), np.gradient(f.y[sl])
            norm = np.hypot(dx, dy)
            off = max(MATCH_TOL_MIN_PX, MATCH_TOL_W * f.scale_px) / 3.0
            x = f.x[sl] - dy / norm * off
            y = f.y[sl] + dx / norm * off
            kin = [k for k in f.kink_index if pc["first"] <= k <= pc["last"]]
            kxy = np.array([(f.x[k] + 0.3, f.y[k] - 0.3) for k in kin]).reshape(-1, 2)
            kang = np.array([f.kink_angle_deg[list(f.kink_index).index(k)] + 1.0 for k in kin])
            dets.append(Detection(x, y, pc["length_nm"] + 2.0,
                                  float(np.median(f.height_nm[sl])) - 0.1,
                                  float(np.median(f.width_px[sl])) * scene.nm_per_px,
                                  kxy, kang, np.zeros((0, 2))))
        # A spurious fragment far from every fiber, with one kink.
        # どの繊維からも遠い偽の断片を 1 つ、キンク 1 つ付きで加える。
        from scipy.spatial import cKDTree
        allp = np.concatenate([np.column_stack([f.x, f.y]) for f in scene.fibers])
        tree = cKDTree(allp)
        for _ in range(1000):
            cx, cy = rng.uniform(50, FIELD_PX - 50, 2)
            if tree.query([cx, cy])[0] > 40:
                break
        sx = cx + np.arange(0, 20, 0.25)
        dets.append(Detection(sx, np.full_like(sx, cy), 39.0, 1.0, None,
                              np.array([[cx + 10, cy]]), np.array([150.0]), np.zeros((0, 2))))
        score = evaluate(scene, dets)
        n_true = len(dets) - 1
        assert score["matched_fragments"] == n_true, (name, score["matched_fragments"], n_true)
        assert len(score["false_fragments"]) == 1
        assert score["one_to_one"] == n_true, (name, score["one_to_one"], n_true)
        assert all(abs(x["measured_nm"] - x["truth_nm"] - 2.0) < 1e-9 for x in score["lengths"])
        # Along a twisted fiber the points a fragment covers can reach a point
        # or two past its piece, so its truth may differ slightly.
        # ねじれた繊維では断片が覆う点が区間の外に 1〜2 点はみ出しうるので、真値が
        # わずかに違ってよい。
        twisted = any(s.kind == "twisted" for s in scene.render_kwargs["sections"])
        h_tol = 0.02 if twisted else 1e-9
        assert all(abs(x["measured_nm"] - x["truth_nm"] + 0.1) < h_tol
                   for x in score["heights"]), name
        assert all(abs(x["measured_nm"] - x["truth_nm"]) < max(h_tol, 1e-9) * 10
                   for x in score["widths"]), name
        assess = [x for x in score["truth_kinks"] if x["cls"] == "assessable"]
        assert all(x["found"] for x in assess), name
        assert all(abs(x["measured"] - x["angle"] - 1.0) < 1e-9 for x in assess)
        assert score["detected_kinks"].count(dict(cls="on_false_fragment", fiber_kind="")) == 1
        assert not any(x["cls"] == "false" for x in score["detected_kinks"])
        classes = {c: sum(x["cls"] == c for x in score["truth_kinks"])
                   for c in ("assessable", "contact", "uncovered")}
        print(f"{name}: fibers {len(scene.fibers)}, pieces {score['pieces']}, "
              f"fragments {n_true}+1 false, truth kinks {classes}, "
              f"covered {score['covered_length_nm'] / score['truth_length_nm']:.3f}: ok")


def pilot(out_dir: Path) -> None:
    """
    Run `PILOT_SEED` on every condition and on three other sections, checking the code only.
    全条件と他の 3 つの断面で `PILOT_SEED` を実行し、コードだけを確かめる。

    Prints whether each scene ran, the mean offset of the matched fragments
    from the truth (a wrong coordinate convention shows as about one pixel)
    and the path of its overlay; no accuracy figure.
    各シーンが走ったか、対応した断片の真値からの平均のずれ（座標の取り方を
    誤るとおよそ 1 画素になる）、重ね描きのパスを表示する。精度の数値は出さない。
    """
    from scipy.spatial import cKDTree
    specs = [SceneSpec(name, PILOT_SEED) for name in CONDITION_ORDER]
    specs += [SceneSpec(SWEEP_BASE, PILOT_SEED, (("section", level),))
              for level in ("round", "para2-60", "twist2-p150")]
    for spec in specs:
        score = run_scene(spec, out_dir)
        if "failed" in score:
            print(spec.tag, score["failed"])
            continue
        scene = build_scene(spec)
        # Only the offset across a fiber is seen, so the shift s is solved
        # from sum(n n^T) s = sum(n (n . r)) over the residuals r and the
        # truth normals n of every matched point.
        # 繊維を横切るずれしか見えないので、ずれ s は、対応したすべての点の
        # 残差 r と真値の法線 n から sum(n n^T) s = sum(n (n . r)) で解く。
        lhs, rhs = np.zeros((2, 2)), np.zeros(2)
        for d in detections_from_bundle(str(out_dir / f"{spec.tag}.b2z")):
            p = _densify(d.x, d.y)
            for f in scene.fibers:
                sel = np.flatnonzero(f.inside)
                if len(sel) < 3 or len(p) < 2:
                    continue
                tp = np.column_stack([f.x[sel], f.y[sel]])
                tangent = np.gradient(tp, axis=0)
                tangent /= np.linalg.norm(tangent, axis=1)[:, None]
                dist, idx = cKDTree(tp).query(p)
                tol = max(MATCH_TOL_MIN_PX, MATCH_TOL_W * f.scale_px)
                if np.median(dist) > tol:
                    continue
                keep = dist <= tol
                nrm = np.column_stack([-tangent[idx, 1], tangent[idx, 0]])[keep]
                res = (p - tp[idx])[keep]
                lhs += nrm.T @ nrm
                rhs += nrm.T @ np.einsum("ij,ij->i", nrm, res)
        shift = np.linalg.solve(lhs, rhs) if np.linalg.det(lhs) > 0 else (np.nan, np.nan)
        print(f"{spec.tag}: ran, shift x {shift[0]:+.3f} y {shift[1]:+.3f} px, "
              f"{figure(spec, out_dir)}")


def figure(spec: SceneSpec, out_dir: Path) -> Path:
    """
    Overlay the truth (cyan) and the detected fragments (lime) on the calibrated image.
    補正後の画像に真値（シアン）と検出した断片（ライム）を重ねる。
    """
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from afm_nanofiber_analyzer.blosc2_io import load_bundle
    tag = spec.tag
    scene = build_scene(spec)
    loaded = load_bundle(str(out_dir / f"{tag}.b2z"))
    loaded = loaded[0] if isinstance(loaded, tuple) else loaded
    cal = np.asarray(loaded["calibrated"], float)
    dets = detections_from_bundle(str(out_dir / f"{tag}.b2z"))
    fig, ax = plt.subplots(figsize=(14, 14), dpi=100)
    lo, hi = np.percentile(cal, [1, 99.7])
    ax.imshow(cal, cmap="afmhot", vmin=lo, vmax=hi, interpolation="nearest")
    for f in scene.fibers:
        ax.plot(f.x, f.y, color="cyan", lw=0.6, alpha=0.8)
        ks = [k for k in f.kink_index if f.inside[k]]
        ax.plot(f.x[ks], f.y[ks], "o", mfc="none", mec="cyan", ms=9, mew=1.2)
    for d in dets:
        ax.plot(d.x, d.y, color="lime", lw=0.6, ls="--")
        if len(d.kink_xy):
            ax.plot(d.kink_xy[:, 0], d.kink_xy[:, 1], "x", color="lime", ms=8, mew=1.5)
    ax.set_xlim(-0.5, cal.shape[1] - 0.5)
    ax.set_ylim(cal.shape[0] - 0.5, -0.5)
    ax.set_title(f"{tag}: truth cyan (o kink), detected lime dashed (x kink)")
    path = out_dir / f"{tag}_overlay.png"
    fig.savefig(path, bbox_inches="tight")
    plt.close(fig)
    return path


def main() -> None:
    """Command-line entry point. / コマンドラインの入口。"""
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("design")
    sub.add_parser("selftest")
    pl = sub.add_parser("pilot")
    pl.add_argument("--out", type=Path, default=DEFAULT_OUT / "pilot")
    r = sub.add_parser("run")
    r.add_argument("--set", choices=("main", "sweeps", "controls"), required=True)
    r.add_argument("--out", type=Path, default=DEFAULT_OUT)
    r.add_argument("--workers", type=int, default=3)
    s = sub.add_parser("summary")
    s.add_argument("--set", choices=("main", "sweeps", "controls"), required=True)
    s.add_argument("--out", type=Path, default=DEFAULT_OUT)
    f = sub.add_parser("figure")
    f.add_argument("tag")
    f.add_argument("--out", type=Path, default=DEFAULT_OUT)
    a = ap.parse_args()
    if a.cmd == "design":
        design()
    elif a.cmd == "selftest":
        selftest()
    elif a.cmd == "run":
        run_set(a.set, a.out, a.workers)
    elif a.cmd == "summary":
        groups: Dict[str, List[dict]] = {}
        for spec in scene_sets()[a.set]:
            path = a.out / f"{spec.tag}.json"
            if not path.is_file():
                continue
            groups.setdefault(spec.group, []).append(json.loads(path.read_text(encoding="utf-8")))
        print(json.dumps({k: summarize(v) for k, v in groups.items()}, indent=1))
    elif a.cmd == "pilot":
        pilot(a.out)
    else:
        spec = next(s for v in scene_sets().values() for s in v if s.tag == a.tag)
        print(figure(spec, a.out))


if __name__ == "__main__":
    main()
