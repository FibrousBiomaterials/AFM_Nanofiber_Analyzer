# -*- coding: utf-8 -*-
"""
Synthetic AFM scans whose fiber centerline is known analytically.
繊維中心線が解析的に既知の合成 AFM 画像を生成する。

The bundled real scans can show that a detected kink is absent from the height
ridge, but they cannot measure a false-positive *rate*, because nobody knows
how many kinks a real fiber truly has. The scans built here have a centerline
that is an analytic curve, so the number of true kinks is known by
construction: zero for the smooth families (`straight`, `arc`, `sine`) and
exactly one for `kinked`. That makes a false-positive count per unit contour
length measurable, and it lets a detection threshold be chosen against a known
answer instead of against a real image whose answer is unknown.
同梱の実測スキャンでは「検出されたキンクが高さ稜線に無い」ことは示せるが、
偽陽性「率」は測れない。実際の繊維が本当は何点折れているか誰も知らないため
である。ここで作る画像は中心線が解析曲線なので、真のキンク数が構成上わかる
（平滑族 `straight` / `arc` / `sine` はゼロ、`kinked` はちょうど 1 点）。
これにより単位輪郭長あたりの偽陽性数が測定可能になり、答えのわからない実画像
ではなく既知の答えに対してしきい値を決められる。

Notes
-----
Height formation follows the standard AFM forward model: the ideal fiber
surface is dilated by the probe apex (Villarrubia), not blurred. The
distinction is what makes these scans able to reproduce the defect they exist
to measure. A Gaussian blur is symmetric about the ridge, so the binarized
mask of a blurred fiber is symmetric about the ridge too, and a medial axis
computed from it cannot be displaced. Dilation by a finite tip is not
symmetric on a curved fiber — the apex reaches further into the outside of a
bend than into the inside — so the mask acquires exactly the asymmetry that
displaces a thinning-based centerline in a real scan.
高さの生成は AFM の標準的な順モデルに従い、理想繊維表面を探針先端で dilation
する（Villarrubia）。ぼかしでは代用できない。ガウスぼかしは稜線に対して対称
なので、ぼかした繊維の二値化マスクも稜線に対して対称になり、そこから求めた
medial axis は原理的にずれ得ない。有限半径の探針による dilation は曲がった
繊維上で対称ではなく——先端は曲がりの内側より外側へ深く入り込む——実スキャンで
細線化中心線をずらしているのと同じ非対称性がマスクに生じる。

Coordinates follow the project convention: ``image[y, x]``, with centerline
positions in pixel units where the centre of pixel ``(row i, column j)`` is
``(j + 0.5, i + 0.5)``. A detected track therefore has to be compared at
``xtrack + 0.5``, the same half-pixel shift GUI04 applies when it draws one.
座標はプロジェクトの慣例に従う（``image[y, x]``、中心線は画素単位で、画素
``(行 i, 列 j)`` の中心が ``(j + 0.5, i + 0.5)``）。したがって検出トラックとの
比較は ``xtrack + 0.5`` で行う。GUI04 が描画時に掛けるのと同じ半画素補正である。
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional, Sequence, Tuple

import numpy as np
from numpy.typing import NDArray
from scipy.spatial import cKDTree

# Centerline sampling step in pixels. A quarter pixel keeps the ground truth
# itself free of the staircase that integer-endpoint line drawing would add.
# 中心線のサンプリング間隔（画素）。1/4 画素にすることで、整数端点の直線描画が
# 真値そのものに階段状の量子化を持ち込むのを避ける。
CENTERLINE_STEP_PX: float = 0.25

@dataclass(frozen=True)
class Centerline:
    """
    One analytic fiber centerline with its true kink positions.
    真のキンク位置を伴う解析的な繊維中心線 1 本。

    Attributes
    ----------
    x, y
        Densely sampled centerline in pixel coordinates.
        画素座標で密にサンプリングした中心線。
    kink_indices
        Indices into `x` / `y` where the curve has a tangent discontinuity.
        Empty for every smooth family.
        接線が不連続になる点の `x` / `y` 上のインデックス。平滑族では空。
    kink_angles_deg
        Interior angle at each entry of `kink_indices`.
        `kink_indices` の各点における内角（度）。
    kind
        Family name: ``"straight"``, ``"arc"``, ``"sine"`` or ``"kinked"``.
        族の名前。``"straight"`` / ``"arc"`` / ``"sine"`` / ``"kinked"``。
    curvature_radius_nm
        Smallest radius of curvature along the curve; ``inf`` where the curve
        is piecewise straight. This is the physical scale a detector has to
        distinguish from a kink.
        曲線上で最小の曲率半径。区分的に直線なら ``inf``。検出器がキンクと
        区別しなければならない物理スケールそのものである。
    """

    x: NDArray[np.float64]
    y: NDArray[np.float64]
    kink_indices: NDArray[np.int64]
    kink_angles_deg: NDArray[np.float64]
    kind: str
    curvature_radius_nm: float


@dataclass(frozen=True)
class SyntheticScan:
    """
    A rendered height image together with the ground truth that produced it.
    描画した高さ画像と、その生成に用いた真値の組。

    Attributes
    ----------
    image
        Height image in nanometers, indexed ``[y, x]``.
        ナノメートル単位の高さ画像。添字は ``[y, x]``。
    nm_per_px
        Pixel size; the pixel grid is square by construction.
        画素サイズ。構成上、画素格子は正方形である。
    centerlines
        Ground-truth centerlines drawn into the image.
        画像に描いた真値の中心線。
    fiber_diameters_nm
        Diameter of each modelled cylinder, i.e. its true apparent height at
        full thickness. One entry per centerline, so a crossing can be built
        from fibers of unequal height.
        モデル化した各円柱の直径。すなわち最大太さでの真の見かけ高さ。中心線
        ごとに 1 要素あるため、高さの異なる繊維どうしの交差も構成できる。
    taper_nm, taper_end_ratio
        Length over which each fiber thins toward its two ends, and the
        fraction of full diameter it retains at the very end.
        各繊維が両端に向かって細くなる長さと、末端で保持する直径の割合。
    tip_radius_nm
        Probe apex radius used for the dilation; ``0`` means an ideal probe.
        dilation に用いた探針先端半径。``0`` は理想探針を意味する。
    noise_nm, line_noise_nm, tilt_nm
        Pixel noise, per-scan-line offset noise, and background tilt applied
        after dilation.
        dilation 後に加えた画素ノイズ、走査線ごとのオフセットノイズ、背景傾斜。
    roughness_nm, roughness_corr_nm, roughness_hurst
        Standard deviation, outer scale, and roughness exponent of the
        spatially correlated background, as injected before the pipeline runs.
        The background stage removes part of it, so these are not what a
        calibrated image shows: the bundled real scans carry 0.15 to 0.46 nm
        of background deviation after calibration, still correlated at 18 nm
        and beyond, against 0.05 nm and no correlation for pixel noise alone.
        空間相関を持つ背景の標準偏差・外側スケール・粗さ指数。いずれもパイプ
        ライン実行前に注入する値である。背景段がその一部を除去するため、較正済み
        画像に現れる値とは異なる。同梱の実スキャンは較正後で背景標準偏差
        0.15〜0.46 nm を持ち、18 nm 以遠まで相関が残る。画素ノイズのみでは
        0.05 nm・無相関である。
    seed
        Seed of the generator that produced the noise.
        ノイズ生成に用いた乱数シード。
    tip_half_angle_deg
        Half angle of the cone that continues the spherical apex, or ``None``
        for a sphere alone.
        球状の先端に続く円錐の半頂角。``None`` なら球のみ。
    bowl_nm
        Peak-to-peak of the second-order background bowl; negative for a dome.
        2 次の背景の椀形の山から谷までの高さ。負なら上に凸。
    particles
        Particles drawn as spheres on the substrate, ``(x_px, y_px,
        diameter_nm)`` each, in the coordinates of the centerlines.
        基板上の球として描いた粒子。各要素は中心線と同じ座標系の
        ``(x_px, y_px, 直径_nm)``。
    glitch_bands
        Scan-line bands displaced as by a lost feedback loop,
        ``(first_row, stop_row, offset_nm)`` each, rows half-open.
        フィードバックが外れたときのようにずらした走査線の帯。各要素は
        ``(先頭行, 終了行, オフセット_nm)`` で、行は半開区間。
    sections
        Cross-section of each fiber when one other than a cylinder was drawn
        (`FiberSection`); ``None`` when every fiber is a cylinder of its
        diameter.
        円柱以外の断面を描いたときの各繊維の断面（`FiberSection`）。すべての
        繊維が直径どおりの円柱なら ``None``。
    """

    image: NDArray[np.float64]
    nm_per_px: float
    centerlines: Tuple[Centerline, ...]
    fiber_diameters_nm: Tuple[float, ...]
    taper_nm: float
    taper_end_ratio: float
    tip_radius_nm: float
    noise_nm: float
    line_noise_nm: float
    tilt_nm: float
    roughness_nm: float
    roughness_corr_nm: float
    roughness_hurst: float
    seed: int
    tip_half_angle_deg: Optional[float] = None
    bowl_nm: float = 0.0
    particles: Tuple[Tuple[float, float, float], ...] = ()
    glitch_bands: Tuple[Tuple[int, int, float], ...] = ()
    sections: Optional[Tuple["FiberSection", ...]] = None

    @property
    def scan_size_um(self) -> Tuple[float, float]:
        """
        Physical scan size ``(x_um, y_um)`` for `pipeline.process_file`.
        `pipeline.process_file` に渡す走査範囲 ``(x_um, y_um)``。
        """
        h, w = self.image.shape[:2]
        return (w * self.nm_per_px / 1000.0, h * self.nm_per_px / 1000.0)

    @property
    def true_kinks_xy(self) -> Tuple[NDArray[np.float64], NDArray[np.float64]]:
        """
        Pixel coordinates of every true kink across all centerlines.
        全中心線にわたる真のキンクの画素座標。
        """
        xs, ys = [], []
        for line in self.centerlines:
            xs.append(line.x[line.kink_indices])
            ys.append(line.y[line.kink_indices])
        if not xs:
            return np.empty(0), np.empty(0)
        return np.concatenate(xs), np.concatenate(ys)

    @property
    def true_length_nm(self) -> float:
        """
        Total contour length of the ground-truth centerlines.
        真値中心線の総輪郭長（nm）。
        """
        total = 0.0
        for line in self.centerlines:
            steps = np.hypot(np.diff(line.x), np.diff(line.y))
            total += float(steps.sum()) * self.nm_per_px
        return total


# ===== Centerline families =====


def _place(
    u_nm: NDArray,
    v_nm: NDArray,
    *,
    shape: Tuple[int, int],
    nm_per_px: float,
    angle_deg: float,
    center_px: Optional[Tuple[float, float]],
) -> Tuple[NDArray, NDArray]:
    """
    Rotate a curve given in its own frame and place it in the image.
    曲線を自身の座標系で回転し、画像内に配置する。

    Rotating by a non-axis-aligned angle is deliberate: the skeleton of an
    axis-aligned line is exact, so an axis-aligned test would understate the
    digitisation noise that every obliquely running real fiber carries.
    軸に平行でない角度で回転させるのは意図的である。軸平行な線のスケルトンは
    厳密に一致するため、軸平行なテストは斜めに走る実際の繊維が必ず持つ量子化
    ノイズを過小評価してしまう。
    """
    ang = np.radians(angle_deg)
    ca, sa = np.cos(ang), np.sin(ang)
    xs = (u_nm * ca - v_nm * sa) / nm_per_px
    ys = (u_nm * sa + v_nm * ca) / nm_per_px
    h, w = shape
    cx, cy = (w / 2.0, h / 2.0) if center_px is None else center_px
    return xs + cx, ys + cy


def _arange_symmetric(length_nm: float, step_nm: float) -> NDArray:
    """
    Sample a curve parameter symmetrically about zero.
    曲線パラメータを 0 を中心に対称にサンプリングする。
    """
    n = int(round(length_nm / step_nm))
    return (np.arange(n + 1) - n / 2.0) * step_nm


def straight_centerline(
    length_nm: float,
    *,
    shape: Tuple[int, int],
    nm_per_px: float,
    angle_deg: float = 23.0,
    center_px: Optional[Tuple[float, float]] = None,
) -> Centerline:
    """
    A straight fiber: the zero-curvature, zero-kink baseline.
    直線繊維。曲率ゼロ・キンクゼロの基準条件。

    Every kink reported on this family is a false positive with no ambiguity
    at all, so it isolates the detector's pure noise floor from the separate
    question of whether curvature should count as a kink.
    この族で報告されたキンクは一切の曖昧さなく偽陽性なので、「曲率をキンクと
    数えるべきか」という別の問題から切り離して検出器の純粋なノイズ床を測れる。
    """
    step = CENTERLINE_STEP_PX * nm_per_px
    u = _arange_symmetric(length_nm, step)
    x, y = _place(u, np.zeros_like(u), shape=shape, nm_per_px=nm_per_px,
                  angle_deg=angle_deg, center_px=center_px)
    return Centerline(x, y, np.empty(0, np.int64), np.empty(0), "straight", float("inf"))


def arc_centerline(
    length_nm: float,
    radius_nm: float,
    *,
    shape: Tuple[int, int],
    nm_per_px: float,
    angle_deg: float = 23.0,
    center_px: Optional[Tuple[float, float]] = None,
) -> Centerline:
    """
    A circular arc: constant curvature, no kink anywhere.
    円弧。曲率一定で、どこにもキンクは無い。

    This is the family that separates "kink" from "curvature". A detector that
    reports a kink here is reporting a bend spread over the whole fiber, which
    is a curvature measurement, not a defect.
    「キンク」と「曲率」を分離するための族である。ここでキンクを報告する検出器
    は、繊維全体に分布した曲がりを報告しているのであって、それは曲率の測定で
    あり欠陥の検出ではない。
    """
    if radius_nm <= 0:
        raise ValueError("radius_nm must be positive")
    step = CENTERLINE_STEP_PX * nm_per_px
    s = _arange_symmetric(length_nm, step)
    t = s / radius_nm
    u = radius_nm * np.sin(t)
    v = radius_nm * (1.0 - np.cos(t))
    x, y = _place(u, v, shape=shape, nm_per_px=nm_per_px,
                  angle_deg=angle_deg, center_px=center_px)
    return Centerline(x, y, np.empty(0, np.int64), np.empty(0), "arc", float(radius_nm))


def sine_centerline(
    length_nm: float,
    amplitude_nm: float,
    wavelength_nm: float,
    *,
    shape: Tuple[int, int],
    nm_per_px: float,
    angle_deg: float = 23.0,
    center_px: Optional[Tuple[float, float]] = None,
) -> Centerline:
    """
    A sinusoidal meander: curvature that varies in sign and magnitude.
    正弦波状の蛇行。曲率の符号と大きさが変化する。

    An arc turns the same way everywhere, so a detector could pass it by
    ignoring slow turns wholesale. A meander reverses, as a dispersed fibril
    does, and its curvature extrema are where a scale-blind detector plants a
    vertex.
    円弧はどこでも同じ向きに曲がるので、緩い曲がりを一律に無視するだけの検出器
    でも通過してしまう。蛇行は向きが反転する——分散したフィブリルの挙動である
    ——ため、スケールを持たない検出器はその曲率極大に頂点を立てる。

    Notes
    -----
    The parameter is sampled uniformly in `u`, not in arc length, so points are
    slightly denser where the curve is steep. That is harmless for a distance
    field and for a nearest-point ground truth, and it is stated here so a
    caller does not read `x` / `y` as arc-length parameterized.
    パラメータは弧長ではなく `u` について等間隔にサンプリングするため、傾きが
    急な場所ほど点がわずかに密になる。距離場と最近傍による真値には無害だが、
    `x` / `y` を弧長パラメータと誤読しないよう明記しておく。
    """
    step = CENTERLINE_STEP_PX * nm_per_px
    u = _arange_symmetric(length_nm, step)
    k = 2.0 * np.pi / wavelength_nm
    v = amplitude_nm * np.sin(k * u)
    x, y = _place(u, v, shape=shape, nm_per_px=nm_per_px,
                  angle_deg=angle_deg, center_px=center_px)
    r_min = float("inf") if amplitude_nm == 0 else 1.0 / (amplitude_nm * k * k)
    return Centerline(x, y, np.empty(0, np.int64), np.empty(0), "sine", r_min)


def kinked_centerline(
    length_nm: float,
    interior_angle_deg: float,
    *,
    shape: Tuple[int, int],
    nm_per_px: float,
    angle_deg: float = 23.0,
    center_px: Optional[Tuple[float, float]] = None,
) -> Centerline:
    """
    Two straight arms meeting at one apex of known interior angle.
    既知の内角を持つ頂点 1 点で交わる 2 本の直線腕。

    The positive control. Recall measured here and the false-positive density
    measured on the smooth families are the two halves of one threshold
    decision; a recall figure quoted without the other half is the
    recovery-only metric that always improves as a threshold loosens.
    陽性対照。ここで測る再現率と平滑族で測る偽陽性密度は、1 つのしきい値決定の
    表裏である。片方だけを引用した再現率は、しきい値を緩めれば常に改善する
    「回収率のみの指標」にすぎない。
    """
    if not 0.0 < interior_angle_deg < 180.0:
        raise ValueError("interior_angle_deg must lie strictly between 0 and 180")
    step = CENTERLINE_STEP_PX * nm_per_px
    half = length_nm / 2.0
    theta = np.radians(interior_angle_deg)
    d1 = np.array([-np.sin(theta / 2.0), np.cos(theta / 2.0)])
    d2 = np.array([np.sin(theta / 2.0), np.cos(theta / 2.0)])
    s = np.arange(step, half + 1e-9, step)
    u = np.concatenate([(s * d1[0])[::-1], [0.0], s * d2[0]])
    v = np.concatenate([(s * d1[1])[::-1], [0.0], s * d2[1]])
    x, y = _place(u, v, shape=shape, nm_per_px=nm_per_px,
                  angle_deg=angle_deg, center_px=center_px)
    return Centerline(
        x, y,
        np.array([len(s)], np.int64),
        np.array([float(interior_angle_deg)]),
        "kinked",
        float("inf"),
    )


# ===== Forward model =====


def _distance_to_line(
    line: Centerline, radii: NDArray, qx: NDArray, qy: NDArray
) -> Tuple[NDArray[np.float64], NDArray[np.float64]]:
    """
    Distance from each query point to a centerline polyline, and the radius there.
    各問い合わせ点から中心線の折れ線までの距離と、そこでの半径。

    Parameters
    ----------
    line
        Centerline whose samples are joined into a polyline.
        サンプルを結んで折れ線とする中心線。
    radii
        Fiber radius at each sample of `line`, in nanometers.
        `line` の各サンプルにおける繊維半径（nm）。
    qx, qy
        Query points in pixel coordinates.
        画素座標の問い合わせ点。

    Returns
    -------
    tuple of ndarray
        Distance in pixels to the nearest point of the polyline, and the
        radius interpolated linearly at that point.
        折れ線上の最近点までの距離（画素）と、その点で線形補間した半径。

    Notes
    -----
    The distance to the nearest *sample* would be up to half a sample step too
    long between two samples, which on a fiber narrower than a pixel is a
    visible fraction of its radius. The nearest sample only selects the two
    segments next to it; the distance is taken to those segments.
    最近傍 *サンプル* までの距離は、2 サンプルの間でサンプル間隔の半分まで長く
    なり、画素より細い繊維ではその半径に対して無視できない。最近傍サンプルは
    隣接する 2 つの線分を選ぶためだけに使い、距離はその線分まで測る。
    """
    x = np.asarray(line.x, dtype=np.float64)
    y = np.asarray(line.y, dtype=np.float64)
    n = x.size
    _d, k = cKDTree(np.column_stack([x, y])).query(np.column_stack([qx, qy]))
    if n == 1:
        return np.hypot(qx - x[0], qy - y[0]), np.full(qx.shape, float(radii[0]))
    best_d = np.full(qx.shape, np.inf)
    best_r = np.zeros(qx.shape)
    for offset in (-1, 0):
        i0 = np.clip(k + offset, 0, n - 2)
        i1 = i0 + 1
        vx, vy = x[i1] - x[i0], y[i1] - y[i0]
        t = np.clip(((qx - x[i0]) * vx + (qy - y[i0]) * vy)
                    / np.maximum(vx * vx + vy * vy, 1e-12), 0.0, 1.0)
        d = np.hypot(qx - x[i0] - t * vx, qy - y[i0] - t * vy)
        better = d < best_d
        best_d = np.where(better, d, best_d)
        best_r = np.where(better, radii[i0] + t * (radii[i1] - radii[i0]), best_r)
    return best_d, best_r


def _tip_reach_nm(tip_radius_nm: float, max_height_nm: float) -> float:
    """
    Lateral reach beyond which a spherical apex cannot touch a surface.
    それより外側では球状の先端が表面に触れ得ない横方向の到達距離。

    Notes
    -----
    An offset ``rho`` from the apex lowers the sphere by
    ``R - sqrt(R^2 - rho^2)``; once that exceeds the tallest feature, the
    substrate under the apex is reached first. A feature at least ``R`` tall
    can meet the sphere anywhere up to its equator, so the reach is then ``R``.
    先端からのずれ ``rho`` で球は ``R - sqrt(R^2 - rho^2)`` 下がる。それが最大の
    高さを超えると、先端直下の基板に先に触れる。高さが ``R`` 以上の形状は球の
    赤道まで触れ得るので、そのとき到達距離は ``R`` である。
    """
    r = float(tip_radius_nm)
    h = float(max_height_nm)
    if h >= r:
        return r
    return float(np.sqrt(2.0 * r * h - h * h))


def dilated_round_section(
    radius_nm: NDArray | float,
    distance_nm: NDArray | float,
    tip_radius_nm: float,
    half_angle_deg: Optional[float] = None,
) -> NDArray[np.float64]:
    """
    Apex height over a round section lying on the substrate, for a sphere-capped cone.
    基板上の円形断面の上を、球で終わる円錐の探針がなぞったときの先端の高さ。

    Parameters
    ----------
    radius_nm
        Radius of the section, whose centre stands at that height above the
        substrate: a cylinder seen across its axis, or a sphere.
        断面の半径。中心は基板からその高さにある。軸に垂直に見た円柱、または球。
    distance_nm
        Lateral distance of the apex from the section's centre.
        断面の中心から先端までの横方向の距離。
    tip_radius_nm
        Radius of the spherical apex; ``0`` gives a sharp cone.
        球状の先端の半径。``0`` なら尖った円錐。
    half_angle_deg
        Half angle of the cone, measured from the probe axis; ``None`` gives
        a sphere with vertical sides beyond its equator, as `render_scan`
        draws when no cone is given.
        探針の軸から測った円錐の半頂角。``None`` なら赤道より外側が垂直な球
        （円錐を指定しないときの `render_scan` の描画）。

    Returns
    -------
    ndarray
        Apex height in nanometers, ``0`` where the apex reaches the substrate.
        先端の高さ（nm）。先端が基板に届く位置では ``0``。

    Notes
    -----
    The probe is axisymmetric, so a cylinder, which does not change along its
    axis, and a sphere are both met in the plane through the apex and the
    section's centre, and the problem is two-dimensional. The apex follows a
    circle of radius ``r + R`` about the section's centre while the sphere
    touches it, up to the lateral distance ``(r + R) cos(alpha)`` where the
    sphere meets the cone; beyond it the cone's flank stays tangent to the
    section and the apex falls along a line of slope ``cot(alpha)``. The two
    pieces meet with equal height and slope. A curved or tapering fiber is
    drawn with the radius and distance of its nearest centerline point, the
    same local approximation as the sphere-only drawing.
    探針は軸対称なので、軸方向に変わらない円柱も球も、先端と断面中心を通る面の
    中で接し、問題は 2 次元になる。球が断面に触れている間、先端は断面中心の
    周りの半径 ``r + R`` の円をたどる。これは球と円錐の境目にあたる横方向距離
    ``(r + R) cos(alpha)`` までで、その外では円錐の側面が断面に接したまま、
    先端は傾き ``cot(alpha)`` の直線に沿って下がる。2 つの部分は高さも傾きも
    連続につながる。曲がった繊維や先細りの繊維は、最も近い中心線上の点の半径と
    距離で描く。球のみの描画と同じ局所近似である。
    """
    r = np.asarray(radius_nm, dtype=np.float64)
    d = np.abs(np.asarray(distance_nm, dtype=np.float64))
    tip = float(tip_radius_nm)
    reach = r + tip
    if half_angle_deg is None:
        height = r + np.sqrt(np.maximum(reach ** 2 - d ** 2, 0.0)) - tip
        return np.where(d >= reach, 0.0, np.maximum(height, 0.0))
    alpha = np.radians(float(half_angle_deg))
    d0 = reach * np.cos(alpha)
    on_sphere = r + np.sqrt(np.maximum(reach ** 2 - d ** 2, 0.0)) - tip
    h0 = r + reach * np.sin(alpha) - tip
    on_cone = h0 - (d - d0) / np.tan(alpha)
    return np.maximum(np.where(d <= d0, on_sphere, on_cone), 0.0)


def _round_section_extent_nm(radius_nm: float, tip_radius_nm: float,
                             half_angle_deg: Optional[float]) -> float:
    """
    Lateral distance beyond which `dilated_round_section` is zero.
    `dilated_round_section` が 0 になる横方向の距離。
    """
    reach = float(radius_nm) + float(tip_radius_nm)
    if half_angle_deg is None:
        return reach
    alpha = np.radians(float(half_angle_deg))
    h0 = float(radius_nm) + reach * np.sin(alpha) - float(tip_radius_nm)
    return reach * float(np.cos(alpha)) + max(h0, 0.0) * float(np.tan(alpha))


# ===== Faceted sections =====

SECTION_KINDS = ("round", "rectangle", "parallelogram", "twisted")
# Sampling of the outline and of the drawn profile across a faceted section,
# and the number of turning angles a twisted section is tabulated at. The
# outline's corners are added to its samples, so the probe meets them exactly.
# 角のある断面の輪郭と、描いた断面像の標本化間隔、およびねじれた断面を表にする
# 回転角の数。輪郭の角は標本に加えるので、探針は角に厳密に触れる。
OUTLINE_STEP_NM = 0.02
PROFILE_STEP_NM = 0.05
TWIST_TABLE_ANGLES = 36


@dataclass(frozen=True)
class FiberSection:
    """
    Cross-section of one fiber lying on the substrate.
    基板に横たわる繊維 1 本の断面。

    Attributes
    ----------
    kind
        ``"round"``: a cylinder of diameter `thickness_nm`.
        ``"rectangle"``: lying on a face `width_nm` wide, `thickness_nm` high.
        ``"parallelogram"``: lying on a face `width_nm` wide, `thickness_nm`
        high, its sides at `angle_deg` to that face, so its top is shifted
        sideways and its image is not symmetric.
        ``"twisted"``: the rectangle turning about the fiber axis, so it lies
        flat and stands on edge in turn.
        ``"round"``: 直径 `thickness_nm` の円柱。
        ``"rectangle"``: 幅 `width_nm` の面を下にして横たわる、高さ
        `thickness_nm` の長方形。
        ``"parallelogram"``: 幅 `width_nm` の面を下にして横たわる高さ
        `thickness_nm` の平行四辺形。側面はその面と `angle_deg` をなすので、上面が
        横にずれ、像は左右対称でない。
        ``"twisted"``: 繊維の軸の周りに回る長方形。平らに寝る所と縁で立つ所が
        交互に来る。
    width_nm
        Width of the face lying on the substrate (unused for ``"round"``).
        基板に接する面の幅（``"round"`` では使わない）。
    thickness_nm
        Height of the section above that face; the diameter of ``"round"``.
        その面からの断面の高さ。``"round"`` では直径。
    angle_deg
        Interior angle between the bottom face and the sides of
        ``"parallelogram"``; 90 is the rectangle.
        ``"parallelogram"`` の底面と側面のなす内角。90 なら長方形。
    twist_period_nm
        Length along the fiber over which ``"twisted"`` turns half a
        revolution, the distance between two places where it lies flat.
        ``"twisted"`` が半回転する繊維沿いの長さ。平らに寝る 2 つの場所の間隔。
    twist_phase_deg
        Turning angle of ``"twisted"`` at the start of its centerline.
        中心線の始点での ``"twisted"`` の回転角。
    """

    kind: str
    width_nm: float
    thickness_nm: float
    angle_deg: float = 90.0
    twist_period_nm: float = 0.0
    twist_phase_deg: float = 0.0

    def __post_init__(self) -> None:
        if self.kind not in SECTION_KINDS:
            raise ValueError(f"kind must be one of {SECTION_KINDS}, not {self.kind!r}")
        if self.thickness_nm <= 0 or (self.kind != "round" and self.width_nm <= 0):
            raise ValueError("a section needs a positive width and thickness")
        if not 0.0 < self.angle_deg < 180.0:
            raise ValueError("angle_deg must lie strictly between 0 and 180")
        if self.kind == "twisted" and self.twist_period_nm <= 0:
            raise ValueError("a twisted section needs a positive twist_period_nm")


def section_outline(section: FiberSection, turn_rad: float = 0.0) -> NDArray[np.float64]:
    """
    Corners ``(u, z)`` of a faceted section resting on the substrate.
    基板に載った角のある断面の頂点 ``(u, z)``。

    Parameters
    ----------
    section
        A section other than ``"round"``.
        ``"round"`` 以外の断面。
    turn_rad
        Turning angle about the fiber axis (``"twisted"`` only).
        繊維の軸の周りの回転角（``"twisted"`` のみ）。

    Returns
    -------
    ndarray
        Corners in order, lateral position ``u`` with the centroid at 0 and
        height ``z`` with the lowest corner at 0 (nm).
        順に並んだ頂点。横方向の位置 ``u`` は図心を 0、高さ ``z`` は最も低い
        頂点を 0 とする（nm）。

    Notes
    -----
    The fiber's axis passes through the centroid, so the truth centerline of
    an asymmetric section lies under its centroid, not under its crest.
    繊維の軸は図心を通る。そのため非対称な断面の真の中心線は、稜線ではなく
    図心の下にある。
    """
    b, h = float(section.width_nm), float(section.thickness_nm)
    shift = h / np.tan(np.radians(section.angle_deg)) if section.kind == "parallelogram" else 0.0
    pts = np.array([[-b / 2, 0.0], [b / 2, 0.0], [b / 2 + shift, h], [-b / 2 + shift, h]])
    # The centroid of a parallelogram is the mean of its corners.
    # 平行四辺形の図心は頂点の平均である。
    pts = pts - pts.mean(axis=0)
    if section.kind == "twisted":
        c, s = np.cos(turn_rad), np.sin(turn_rad)
        pts = pts @ np.array([[c, s], [-s, c]])
    pts[:, 1] -= pts[:, 1].min()
    return pts


def _upper_envelope(pts: NDArray, u: NDArray) -> NDArray[np.float64]:
    """
    Height of the top of a convex outline at lateral positions `u` (``-inf`` outside it).
    凸な輪郭の上端の高さを横方向の位置 `u` で返す（外側では ``-inf``）。
    """
    z = np.full(u.shape, -np.inf)
    for i in range(len(pts)):
        (u1, z1), (u2, z2) = pts[i], pts[(i + 1) % len(pts)]
        if u1 == u2:
            continue
        on = (u >= min(u1, u2)) & (u <= max(u1, u2))
        z[on] = np.maximum(z[on], z1 + (z2 - z1) * (u[on] - u1) / (u2 - u1))
    return z


def _tip_lift_nm(offset_nm: NDArray, tip_radius_nm: float,
                 half_angle_deg: Optional[float]) -> NDArray[np.float64]:
    """
    Height of the probe's surface above its apex at a lateral offset.
    横方向のずれにおける、探針の表面の先端からの高さ。
    """
    q = np.abs(offset_nm)
    r = float(tip_radius_nm)
    if half_angle_deg is None:
        return np.where(q <= r, r - np.sqrt(np.maximum(r * r - q * q, 0.0)), np.inf)
    alpha = np.radians(float(half_angle_deg))
    q0 = r * np.cos(alpha)
    on_sphere = r - np.sqrt(np.maximum(r * r - q * q, 0.0))
    on_cone = r * (1.0 - np.sin(alpha)) + (q - q0) / np.tan(alpha)
    return np.where(q <= q0, on_sphere, on_cone)


def _lift_reach_nm(height_nm: float, tip_radius_nm: float,
                   half_angle_deg: Optional[float]) -> float:
    """
    Lateral offset at which the probe's surface rises `height_nm` above its apex.
    探針の表面が先端から `height_nm` だけ上がる横方向のずれ。
    """
    r, h = float(tip_radius_nm), float(height_nm)
    if half_angle_deg is None:
        return _tip_reach_nm(r, h)
    alpha = np.radians(float(half_angle_deg))
    lift0 = r * (1.0 - np.sin(alpha))
    if h <= lift0:
        return float(np.sqrt(max(2.0 * r * h - h * h, 0.0)))
    return float(r * np.cos(alpha) + (h - lift0) * np.tan(alpha))


def dilated_section_profile(
    section: FiberSection,
    tip_radius_nm: float,
    half_angle_deg: Optional[float] = None,
    turn_rad: float = 0.0,
) -> Tuple[NDArray[np.float64], NDArray[np.float64]]:
    """
    Apex height across a faceted section, for a sphere-capped cone.
    角のある断面を横切るときの、球で終わる円錐の探針の先端の高さ。

    Parameters
    ----------
    section
        A section other than ``"round"``.
        ``"round"`` 以外の断面。
    tip_radius_nm
        Radius of the spherical apex.
        球状の先端の半径。
    half_angle_deg
        Half angle of the cone from the probe axis; ``None`` for the sphere
        alone.
        探針の軸から測った円錐の半頂角。``None`` なら球のみ。
    turn_rad
        Turning angle of a ``"twisted"`` section.
        ``"twisted"`` の断面の回転角。

    Returns
    -------
    tuple of ndarray
        Lateral offset from the centroid (nm), every `PROFILE_STEP_NM`, and the
        apex height there (nm), zero on the substrate.
        図心からの横方向のずれ（nm、`PROFILE_STEP_NM` ごと）と、そこでの先端の
        高さ（nm、基板上では 0）。

    Notes
    -----
    A fiber that does not change along its axis is met by the axisymmetric
    probe in the plane across it, so the apex height at offset ``d`` is the
    largest ``top(u) - lift(d - u)`` over the outline's top ``top`` and the
    probe's surface ``lift``, searched over the outline sampled every
    `OUTLINE_STEP_NM` with its corners. A curved fiber and a twisted one,
    whose section turns along it, are drawn with the section at the nearest
    point of the centerline, the approximation the round section uses; the
    turn is slow on the probe's scale when the half turn is long beside the
    probe's footprint.
    軸方向に変わらない繊維には、軸対称な探針がそれを横切る面内で接する。
    したがってずれ ``d`` での先端の高さは、輪郭の上端 ``top`` と探針の表面
    ``lift`` についての ``top(u) - lift(d - u)`` の最大値であり、輪郭を
    `OUTLINE_STEP_NM` ごとに角も含めて標本化して探す。曲がった繊維や、断面が
    沿って回るねじれた繊維は、中心線上の最近点での断面で描く。円形断面と同じ
    近似であり、半回転の長さが探針の接触範囲より十分長ければ、回転は探針の
    尺度で緩やかである。
    """
    if section.kind == "round":
        raise ValueError("a round section has the closed form dilated_round_section")
    pts = section_outline(section, turn_rad)
    lo, hi = float(pts[:, 0].min()), float(pts[:, 0].max())
    n = max(int(np.ceil((hi - lo) / OUTLINE_STEP_NM)), 1) + 1
    u = np.unique(np.concatenate([np.linspace(lo, hi, n), pts[:, 0]]))
    top = _upper_envelope(pts, u)
    extent = max(abs(lo), abs(hi)) + _lift_reach_nm(float(top.max()), tip_radius_nm,
                                                   half_angle_deg)
    m = int(np.ceil(extent / PROFILE_STEP_NM)) + 1
    d = np.arange(-m, m + 1) * PROFILE_STEP_NM
    height = np.empty(d.shape)
    for a in range(0, len(d), 256):
        block = d[a:a + 256]
        lift = _tip_lift_nm(block[:, None] - u[None, :], tip_radius_nm, half_angle_deg)
        height[a:a + 256] = np.max(top[None, :] - lift, axis=1)
    return d, np.maximum(height, 0.0)


def _signed_offset_to_line(line: Centerline, qx: NDArray,
                           qy: NDArray) -> Tuple[NDArray[np.float64], NDArray[np.float64]]:
    """
    Signed distance (pixels) from query points to a centerline, and the arc position of the foot.
    問い合わせ点から中心線までの符号付き距離（画素）と、垂線の足の弧長位置。

    Notes
    -----
    Positive on the left of the direction the samples run in, as in
    `_distance_to_line` measured to the two segments beside the nearest
    sample. The arc position is in pixels from the first sample.
    サンプルの並ぶ向きの左側が正。`_distance_to_line` と同じく最近傍サンプルの
    両隣の線分まで測る。弧長位置は最初のサンプルからの画素数。
    """
    x = np.asarray(line.x, dtype=np.float64)
    y = np.asarray(line.y, dtype=np.float64)
    n = x.size
    s = np.concatenate([[0.0], np.cumsum(np.hypot(np.diff(x), np.diff(y)))])
    _d, k = cKDTree(np.column_stack([x, y])).query(np.column_stack([qx, qy]))
    best_d = np.full(qx.shape, np.inf)
    best_signed = np.zeros(qx.shape)
    best_s = np.zeros(qx.shape)
    for offset in (-1, 0):
        i0 = np.clip(k + offset, 0, n - 2)
        i1 = i0 + 1
        vx, vy = x[i1] - x[i0], y[i1] - y[i0]
        seg = np.maximum(vx * vx + vy * vy, 1e-12)
        t = np.clip(((qx - x[i0]) * vx + (qy - y[i0]) * vy) / seg, 0.0, 1.0)
        rx, ry = qx - x[i0] - t * vx, qy - y[i0] - t * vy
        d = np.hypot(rx, ry)
        side = np.where(vx * ry - vy * rx >= 0.0, 1.0, -1.0)
        better = d < best_d
        best_d = np.where(better, d, best_d)
        best_signed = np.where(better, side * d, best_signed)
        best_s = np.where(better, s[i0] + t * np.sqrt(seg), best_s)
    return best_signed, best_s


def _faceted_fiber_surface(line: Centerline, section: FiberSection, gx: NDArray, gy: NDArray,
                           nm_per_px: float, tip_radius_nm: float,
                           half_angle_deg: Optional[float]) -> NDArray[np.float64]:
    """
    Image of one fiber of a faceted section at pixel centres ``(gx + 0.5, gy + 0.5)``.
    角のある断面の繊維 1 本の像を、画素中心 ``(gx + 0.5, gy + 0.5)`` で返す。
    """
    off_px, arc_px = _signed_offset_to_line(line, gx + 0.5, gy + 0.5)
    off_nm = off_px * nm_per_px
    if section.kind != "twisted":
        d, prof = dilated_section_profile(section, tip_radius_nm, half_angle_deg)
        return np.interp(off_nm, d, prof, left=0.0, right=0.0)
    k_tab = TWIST_TABLE_ANGLES
    tables = [dilated_section_profile(section, tip_radius_nm, half_angle_deg, np.pi * j / k_tab)
              for j in range(k_tab)]
    # A half turn brings the rectangle back to the same outline, so the turning
    # angle is taken modulo pi and interpolated between the tabulated angles.
    # 半回転で長方形は同じ輪郭に戻るので、回転角は pi を法として取り、表にした
    # 角度の間で補間する。
    turn = (np.pi * arc_px * nm_per_px / float(section.twist_period_nm)
            + np.radians(section.twist_phase_deg)) % np.pi
    pos = turn / (np.pi / k_tab)
    j0 = np.floor(pos).astype(int) % k_tab
    frac = pos - np.floor(pos)
    out = np.zeros(off_nm.shape)
    for j in range(k_tab):
        sel = j0 == j
        if not np.any(sel):
            continue
        d0, p0 = tables[j]
        d1, p1 = tables[(j + 1) % k_tab]
        out[sel] = ((1.0 - frac[sel]) * np.interp(off_nm[sel], d0, p0, left=0.0, right=0.0)
                    + frac[sel] * np.interp(off_nm[sel], d1, p1, left=0.0, right=0.0))
    return out


def _section_extent_nm(section: FiberSection, tip_radius_nm: float,
                       half_angle_deg: Optional[float]) -> float:
    """
    Lateral distance from the axis beyond which a faceted fiber's image is zero.
    それより外では角のある繊維の像が 0 になる、軸からの横方向の距離。
    """
    b, h = float(section.width_nm), float(section.thickness_nm)
    # The diagonal bounds every corner's distance from the centroid and every
    # height the outline can reach, at any turn.
    # 対角線は、どの回転でも、各頂点の図心からの距離と輪郭が届く高さを上から抑える。
    shift = abs(h / np.tan(np.radians(section.angle_deg))) if section.kind == "parallelogram" else 0.0
    diag = float(np.hypot(b + shift, h))
    return diag + _lift_reach_nm(diag, tip_radius_nm, half_angle_deg)


def dilate_analytic(
    surface_at,
    *,
    shape: Tuple[int, int],
    nm_per_px: float,
    tip_radius_nm: float,
    max_height_nm: float,
    near: Optional[NDArray[np.bool_]] = None,
) -> NDArray[np.float64]:
    """
    Image of an analytic surface scanned by a spherical apex, sampled at pixel centres.
    解析的な表面を球状の先端で走査した画像を、画素中心で標本化して返す。

    Parameters
    ----------
    surface_at
        Callable ``(x, y) -> height`` giving the ideal surface in nanometers at
        any point in pixel coordinates (pixel ``(i, j)`` centred at
        ``(j + 0.5, i + 0.5)``); zero on the bare substrate.
        画素座標の任意の点で理想表面の高さ（nm）を返す呼び出し可能オブジェクト
        ``(x, y) -> 高さ``（画素 ``(i, j)`` の中心は ``(j + 0.5, i + 0.5)``）。
        基板上では 0。
    shape
        Image shape ``(rows, columns)``.
        画像の形 ``(行, 列)``。
    nm_per_px
        Pixel size in nanometers.
        画素サイズ（nm）。
    tip_radius_nm
        Apex radius; ``0`` samples the surface itself.
        先端半径。``0`` なら表面そのものを標本化する。
    max_height_nm
        Upper bound on the surface height, which bounds how far from a pixel
        centre the apex can touch.
        表面の高さの上限。先端が画素中心からどこまで離れて触れ得るかを決める。
    near
        Pixels that may lie within reach of the surface; the rest are
        substrate and read 0. ``None`` evaluates every pixel.
        表面に届き得る画素。それ以外は基板で 0 になる。``None`` なら全画素を
        評価する。

    Returns
    -------
    ndarray
        Height image in nanometers.
        ナノメートル単位の高さ画像。

    Notes
    -----
    A scan samples the dilated surface at its pixel positions; it does not
    dilate a pixel-sampled surface. The two differ for any feature that is not
    smooth on the pixel scale: a fiber narrower than a pixel is mostly lost
    between pixel centres before a pixel-grid dilation can widen it, which
    leaves a crest that rises and falls along the fiber with the pixel phase.
    Here the apex height at each pixel centre is the maximum over offsets
    ``q`` of ``surface(p + q) - (R - sqrt(R^2 - |q|^2))``, searched on a grid
    and refined twice around the best offset, each time ten times finer, so
    the result is set by the surface and the probe, not by the pixel grid.
    The refinement assumes a single maximum per pixel, which holds where the
    surface is concave on its support, as a cylinder or a convex ribbon
    section is.
    走査は膨張した表面をその画素位置で標本化するのであって、画素で標本化した
    表面を膨張させるのではない。両者は画素スケールで滑らかでない形状について
    異なる。画素より細い繊維は、画素格子上の膨張で広がる前に画素中心の間で
    ほとんど失われ、繊維に沿って画素の位相とともに上下する稜線が残る。ここでは
    各画素中心での先端の高さを、ずれ ``q`` についての
    ``surface(p + q) - (R - sqrt(R^2 - |q|^2))`` の最大値とし、格子上で探して
    から最良のずれの周りで 2 回、そのたびに 10 倍細かく絞り込む。したがって
    結果は画素格子ではなく表面と探針で決まる。絞り込みは画素ごとに最大値が
    1 つであることを仮定しており、円柱や凸なリボン断面のように表面がその台の
    上で凹であれば成り立つ。
    """
    h, w = shape
    gy, gx = np.mgrid[0:h, 0:w]
    if near is None:
        near = np.ones(shape, dtype=bool)
    qx = gx[near] + 0.5
    qy = gy[near] + 0.5
    image = np.zeros(shape, np.float64)
    r = float(tip_radius_nm)
    if r <= 0:
        image[near] = surface_at(qx, qy)
        return image
    reach = _tip_reach_nm(r, max_height_nm)

    def apex(ox, oy):
        # Apex height for offsets (ox, oy) in nm; offsets beyond the reach lose.
        # ずれ (ox, oy)（nm）での先端の高さ。到達距離の外のずれは選ばれない。
        rho2 = ox * ox + oy * oy
        drop = r - np.sqrt(np.maximum(r * r - rho2, 0.0))
        value = surface_at(qx + ox / nm_per_px, qy + oy / nm_per_px) - drop
        return np.where(rho2 <= reach * reach, value, -np.inf)

    step = max(0.25, reach / 20.0)
    n = int(np.ceil(reach / step))
    best = np.full(qx.shape, -np.inf)
    bx = np.zeros(qx.shape)
    by = np.zeros(qx.shape)
    offsets = [(ox, oy) for oy in np.arange(-n, n + 1) * step
               for ox in np.arange(-n, n + 1) * step if ox * ox + oy * oy <= reach * reach]
    for ox, oy in offsets:
        value = apex(np.full(qx.shape, ox), np.full(qx.shape, oy))
        better = value > best
        best = np.where(better, value, best)
        bx = np.where(better, ox, bx)
        by = np.where(better, oy, by)
    for _level in range(2):
        span, step = 2.0 * step, step / 10.0
        grid = np.arange(-int(round(span / step)), int(round(span / step)) + 1) * step
        cx, cy = bx.copy(), by.copy()
        for dy in grid:
            for dx in grid:
                value = apex(cx + dx, cy + dy)
                better = value > best
                best = np.where(better, value, best)
                bx = np.where(better, cx + dx, bx)
                by = np.where(better, cy + dy, by)
    image[near] = np.maximum(best, 0.0)
    return image


def _per_sample_radii(
    centerlines: Sequence[Centerline],
    diameters_nm: NDArray,
    nm_per_px: float,
    taper_nm: float,
    taper_end_ratio: float,
) -> NDArray[np.float64]:
    """
    Radius at every centerline sample, thinned toward each fiber's ends.
    各中心線サンプルにおける半径。繊維の両端に向かって細くする。

    Notes
    -----
    A real fibril does not stop at full thickness: it thins over its last tens
    of nanometers, and after tip dilation that thin end becomes a low, broad
    foot. Segmentation admits the foot, thinning follows the foot's medial
    axis instead of the ridge, and a false kink appears at the end. A model
    with a square-ended cylinder cannot produce that failure, so a negative
    control built from square-ended cylinders would certify a detector that
    still fails on real ends.
    実際のフィブリルは最大太さのまま終わらない。末端数十 nm にわたって細くなり、
    探針 dilation を経るとその細い末端は低く広い裾になる。セグメンテーションは
    その裾を取り込み、細線化は稜線ではなく裾の medial axis を辿り、末端に偽の
    キンクが現れる。角で終わる円柱のモデルではこの故障を作れないため、そうした
    モデルで組んだ負例対照は、実際の末端では失敗する検出器を合格させてしまう。
    """
    out: list = []
    for line, diameter in zip(centerlines, diameters_nm):
        steps = np.hypot(np.diff(line.x), np.diff(line.y)) * nm_per_px
        s = np.concatenate([[0.0], np.cumsum(steps)])
        if taper_nm > 0:
            frac = np.clip(np.minimum(s, s[-1] - s) / taper_nm, 0.0, 1.0)
            scale = taper_end_ratio + (1.0 - taper_end_ratio) * frac
        else:
            scale = np.ones_like(s)
        out.append(0.5 * float(diameter) * scale)
    return np.concatenate(out)


def self_affine_field(
    shape: Tuple[int, int],
    nm_per_px: float,
    outer_scale_nm: float,
    hurst: float,
    rng: np.random.Generator,
) -> NDArray[np.float64]:
    """
    Unit-variance background roughness with a power-law spectrum.
    べき乗則スペクトルを持つ、分散 1 の背景粗さ。

    Parameters
    ----------
    shape
        Field shape ``(rows, columns)``.
        場の形 ``(行, 列)``。
    nm_per_px
        Pixel size, so the outer scale can be given in nanometers.
        画素サイズ。外側スケールを nm で与えられるようにするため。
    outer_scale_nm
        Length beyond which the spectrum flattens, bounding the power at
        large scales.
        これを超えるとスペクトルが平坦になる長さ。大スケール側の power を有界に
        する。
    hurst
        Roughness exponent; larger values give a smoother surface.
        粗さ指数。大きいほど滑らかな面になる。
    rng
        Generator supplying the white field.
        白色場を供給する乱数生成器。

    Returns
    -------
    ndarray
        Field of unit standard deviation, to be scaled by the caller.
        標準偏差 1 の場。呼び出し側で振幅を掛ける。

    Notes
    -----
    A single-scale field — white noise through one Gaussian filter — is the
    obvious model and the wrong one. Its autocorrelation swings negative about
    one correlation length out, and once the pipeline's background stage
    subtracts a smoothed copy the negative lobe deepens, which no real scan
    shows: a real background decays slowly and stays positive out to several
    fiber widths because its power is spread over many scales. Matching that
    matters because the mask boundary is set by the background near the fiber,
    and a background that reverses sign at 30 nm pushes the two sides of a
    fiber the same way instead of opposite ways.
    単一スケールの場——白色ノイズにガウス平滑を 1 回——は自明なモデルだが誤りで
    ある。その自己相関は相関長の 1 倍付近で負に振れ、パイプラインの背景段が平滑
    コピーを差し引くと負の谷はさらに深くなる。実スキャンにこれは現れない。実際
    の背景は power が多数のスケールに分布しているため、繊維幅の数倍まで緩やかに
    減衰して正のままである。マスク境界は繊維近傍の背景で決まるため、30 nm で符号
    が反転する背景は繊維の両側を逆向きではなく同じ向きに押してしまう。ここを
    合わせることには意味がある。
    """
    h, w = shape
    ky = np.fft.fftfreq(h, d=nm_per_px)[:, None]
    kx = np.fft.fftfreq(w, d=nm_per_px)[None, :]
    k2 = ky ** 2 + kx ** 2
    k0 = 1.0 / max(outer_scale_nm, nm_per_px)
    # Self-affine surface: PSD proportional to k^(-2(1+H)) above the outer
    # scale, flattened below it so the variance stays finite.
    # 自己アフィン面。外側スケールより上では PSD が k^(-2(1+H)) に比例し、
    # それより下では平坦にして分散を有限に保つ。
    psd = (k2 + k0 * k0) ** (-(1.0 + hurst))
    spectrum = np.fft.fft2(rng.normal(0.0, 1.0, (h, w))) * np.sqrt(psd)
    field = np.real(np.fft.ifft2(spectrum))
    field -= field.mean()
    return field / max(float(field.std()), 1e-12)


def render_scan(
    centerlines: Sequence[Centerline],
    *,
    shape: Tuple[int, int],
    nm_per_px: float,
    fiber_diameter_nm: float | Sequence[float] = 3.0,
    taper_nm: float = 0.0,
    taper_end_ratio: float = 0.2,
    tip_radius_nm: float = 10.0,
    noise_nm: float = 0.05,
    line_noise_nm: float = 0.0,
    tilt_nm: float = 1.0,
    roughness_nm: float = 0.0,
    roughness_corr_nm: float = 60.0,
    roughness_hurst: float = 0.5,
    seed: int = 0,
    tip_half_angle_deg: Optional[float] = None,
    bowl_nm: float = 0.0,
    particles: Sequence[Tuple[float, float, float]] = (),
    glitch_bands: Sequence[Tuple[int, int, float]] = (),
    sections: Optional[Sequence["FiberSection"]] = None,
) -> SyntheticScan:
    """
    Render centerlines into an AFM-like height image.
    中心線を AFM 風の高さ画像に描画する。

    Parameters
    ----------
    centerlines
        Ground-truth curves to draw. Two overlapping curves produce a
        crossing, which is where the pipeline cuts the skeleton at a branch
        point; a single curve isolates the detector from that.
        描画する真値曲線。2 本を重ねると交差ができ、そこでパイプラインは分岐点
        でスケルトンを切断する。1 本ならその影響から切り離せる。
    shape
        Image shape ``(rows, columns)``.
        画像の形 ``(行, 列)``。
    nm_per_px
        Pixel size in nanometers.
        画素サイズ（nm）。
    fiber_diameter_nm
        Diameter of the modelled cylinder lying on the substrate; the ideal
        apparent height equals this value. A sequence gives one diameter per
        centerline, so a crossing can pair a tall fiber with a short one — the
        case where the merged mask is asymmetric about both ridges.
        基板上に横たわる円柱の直径。理想的な見かけ高さはこの値に等しい。列を
        渡すと中心線ごとに直径を指定でき、高い繊維と低い繊維の交差——融合した
        マスクがどちらの稜線に対しても非対称になる場合——を構成できる。
    taper_nm
        Length over which each fiber thins toward its ends; ``0`` leaves a
        square-ended cylinder.
        各繊維が末端に向かって細くなる長さ。``0`` なら角で終わる円柱になる。
    taper_end_ratio
        Fraction of the full diameter retained at the very end of a fiber.
        繊維の末端で保持する直径の割合。
    tip_radius_nm
        Probe apex radius; ``0`` renders with an ideal (infinitely sharp)
        probe, the control that isolates tip broadening from everything else.
        探針先端半径。``0`` は理想（無限に鋭い）探針での描画で、探針拡がりだけ
        を他から切り分ける対照条件になる。
    noise_nm
        Standard deviation of independent per-pixel noise.
        画素ごとに独立なノイズの標準偏差。
    line_noise_nm
        Standard deviation of a per-scan-line height offset. This is the slow
        instrumental artifact a real scan carries and an independent per-pixel
        model does not reproduce.
        走査線ごとの高さオフセットの標準偏差。実スキャンが持つ低周波の装置
        アーティファクトで、画素独立モデルでは再現できない。
    tilt_nm
        Peak-to-peak tilt of the background plane, so background calibration
        has something to remove.
        背景平面の傾斜（全幅）。背景補正が除去すべき対象を持つようにする。
    roughness_nm
        Standard deviation of spatially correlated background roughness:
        substrate texture plus the residual of an imperfect background
        subtraction. Independent per-pixel noise cannot stand in for it. Noise
        that is uncorrelated between neighbouring pixels averages out inside
        the segmenter's window, so it moves a mask boundary hardly at all;
        roughness correlated over a fiber width or two displaces the whole
        boundary to one side, which is what pulls a medial axis off the ridge.
        空間相関を持つ背景粗さの標準偏差。基板のテクスチャと、不完全な背景差し
        引きの残差である。画素独立ノイズでは代用できない。隣接画素間で無相関な
        ノイズはセグメンタの窓の中で平均されてしまい、マスク境界をほとんど動か
        さないが、繊維幅の 1〜2 倍にわたって相関した粗さは境界全体を片側へずら
        し、これが medial axis を稜線から引き離す。
    roughness_corr_nm
        Outer scale of that roughness: the length beyond which its spectrum
        flattens.
        その粗さの外側スケール。これを超えるとスペクトルが平坦になる長さ。
    roughness_hurst
        Roughness exponent of the self-affine background; larger is smoother.
        自己アフィン背景の粗さ指数。大きいほど滑らか。
    seed
        Seed for the noise generator.
        ノイズ生成の乱数シード。
    tip_half_angle_deg
        Half angle of a cone continuing the spherical apex, measured from the
        probe axis (`dilated_round_section`). ``None`` draws the sphere alone.
        A fiber taller than ``R (1 - sin(alpha))`` meets the cone with its
        lower flanks, so the cone widens its image beyond the sphere's.
        球状の先端に続く円錐の半頂角。探針の軸から測る
        （`dilated_round_section`）。``None`` なら球のみで描く。高さが
        ``R (1 - sin(alpha))`` を超える繊維は裾が円錐に当たるため、円錐は像を
        球のみの場合より太くする。
    bowl_nm
        Peak-to-peak of a second-order bowl added to the background,
        ``bowl_nm * (0.6 xn^2 + 0.4 yn^2)`` with ``xn`` and ``yn`` running from
        -1 to 1 across the image; negative for a dome. The unequal weights
        keep the bowl from being symmetric about the diagonal. The tilt is a
        plane, and a real scan can carry a bowl much larger than its tilt.
        背景に加える 2 次の椀形の山から谷までの高さ。
        ``bowl_nm * (0.6 xn^2 + 0.4 yn^2)``（``xn``・``yn`` は画像の端から端まで
        -1〜1）で、負なら上に凸。重みを変えてあるのは、椀形が対角線に対して
        対称にならないようにするためである。傾きは平面であり、実スキャンは
        傾きよりずっと大きな椀形を持ち得る。
    particles
        Spheres on the substrate, ``(x_px, y_px, diameter_nm)`` each, in the
        coordinates of the centerlines, imaged by the same probe as the
        fibers. Their true height is the diameter.
        基板上の球。各要素は中心線と同じ座標系の ``(x_px, y_px, 直径_nm)`` で、
        繊維と同じ探針で描く。真の高さは直径である。
    glitch_bands
        Bands of scan lines displaced by a constant height,
        ``(first_row, stop_row, offset_nm)`` each, rows half-open: the
        displacement `stripe_noise.evaluate_scan_lines` screens for, left
        when the feedback loop settles at a wrong height for a few lines.
        一定の高さだけずらした走査線の帯。各要素は
        ``(先頭行, 終了行, オフセット_nm)`` で、行は半開区間。フィードバックが
        数ラインの間誤った高さで整定したときに残るずれで、
        `stripe_noise.evaluate_scan_lines` が検出する対象である。
    sections
        One `FiberSection` per centerline, replacing `fiber_diameter_nm` for
        that fiber; ``None`` draws every fiber as a cylinder. A faceted
        section is drawn without taper (`dilated_section_profile`).
        中心線ごとの `FiberSection`。その繊維については `fiber_diameter_nm` に
        代わる。``None`` ならすべての繊維を円柱で描く。角のある断面は先細り
        なしで描く（`dilated_section_profile`）。

    Returns
    -------
    SyntheticScan
        Image plus the ground truth needed to score a detection against it.
        画像と、検出結果を採点するために必要な真値。

    Raises
    ------
    ValueError
        If `centerlines` is empty.

    Notes
    -----
    The tip-dilated surface is evaluated at each pixel centre, as a scan
    samples it (see `dilate_analytic`). For a cylinder the dilation has a
    closed form, so no search over probe offsets is needed. Dilating a
    pixel-sampled cylinder instead loses most of a fiber narrower than a pixel
    between the pixel centres and leaves a crest that rises and falls with the
    pixel phase, which a detector would then be scored against.
    探針で膨張した表面を、走査が標本化するのと同じく各画素中心で評価する
    （`dilate_analytic` 参照）。円柱では膨張に閉じた式があるため、探針のずれに
    ついての探索は要らない。画素で標本化した円柱を膨張させると、画素より細い
    繊維の大半が画素中心の間で失われ、画素の位相とともに上下する稜線が残り、
    検出器はそれに対して採点されてしまう。
    """
    if not centerlines:
        raise ValueError("at least one centerline is required")
    h, w = shape
    diameters = np.broadcast_to(
        np.atleast_1d(np.asarray(fiber_diameter_nm, dtype=float)),
        (len(centerlines),),
    )
    if sections is not None:
        if len(sections) != len(centerlines):
            raise ValueError("sections needs one FiberSection per centerline")
        diameters = np.array([float(s.thickness_nm) for s in sections])
    tip = float(tip_radius_nm)
    image = np.zeros((h, w), np.float64)
    for i_fiber, (line, diameter) in enumerate(zip(centerlines, diameters)):
        section = None if sections is None else sections[i_fiber]
        if section is not None and section.kind != "round":
            extent = _section_extent_nm(section, tip, tip_half_angle_deg) / nm_per_px
            r0 = max(0, int(np.floor(np.min(line.y) - extent)) - 1)
            r1 = min(h, int(np.ceil(np.max(line.y) + extent)) + 1)
            c0 = max(0, int(np.floor(np.min(line.x) - extent)) - 1)
            c1 = min(w, int(np.ceil(np.max(line.x) + extent)) + 1)
            if r0 >= r1 or c0 >= c1:
                continue
            gy, gx = np.mgrid[r0:r1, c0:c1]
            surface = _faceted_fiber_surface(line, section, gx.ravel(), gy.ravel(), nm_per_px,
                                             tip, tip_half_angle_deg)
            image[r0:r1, c0:c1] = np.maximum(image[r0:r1, c0:c1],
                                             surface.reshape(r1 - r0, c1 - c0))
            continue
        radii = _per_sample_radii([line], np.array([diameter]), nm_per_px,
                                  taper_nm, taper_end_ratio)
        # Only the pixels the fiber's image can reach are evaluated: beyond the
        # extent of its widest section the image is zero, as it would be if
        # every pixel were evaluated, so the result is the same, only faster.
        # 繊維の像が届き得る画素だけを評価する。最も太い断面の到達距離より外では
        # 像は 0 であり、全画素を評価した場合と同じなので、結果は変わらず速くなる。
        extent = _round_section_extent_nm(float(np.max(radii)), tip,
                                          tip_half_angle_deg) / nm_per_px
        r0 = max(0, int(np.floor(np.min(line.y) - extent)) - 1)
        r1 = min(h, int(np.ceil(np.max(line.y) + extent)) + 1)
        c0 = max(0, int(np.floor(np.min(line.x) - extent)) - 1)
        c1 = min(w, int(np.ceil(np.max(line.x) + extent)) + 1)
        if r0 >= r1 or c0 >= c1:
            continue
        gy, gx = np.mgrid[r0:r1, c0:c1]
        win = (r1 - r0, c1 - c0)
        dist_px, r = _distance_to_line(line, radii, gx.ravel() + 0.5, gy.ravel() + 0.5)
        d_nm = (dist_px * nm_per_px).reshape(win)
        r = r.reshape(win)
        # A cylinder of radius r lies on the substrate with its axis at height
        # r, so its ridge stands at the diameter. A sphere of radius R touching
        # it has its centre r + R from the axis, so the apex at lateral
        # distance d stands at r + sqrt((r + R)^2 - d^2) - R, until the apex
        # meets the substrate; R = 0 gives the bare cylinder. The radius comes
        # from the nearest point of the centerline, so it can thin along a
        # tapering fiber and differ between two crossing ones.
        # 半径 r の円柱は軸を高さ r にして基板上に横たわるので、稜線は直径の
        # 高さにある。これに触れる半径 R の球の中心は軸から r + R 離れるので、
        # 横方向の距離 d での先端の高さは、先端が基板に触れるまで
        # r + sqrt((r + R)^2 - d^2) - R である。R = 0 なら円柱そのもの。半径は
        # 中心線上の最近点から取るので、先細りする繊維に沿って細くしたり、
        # 交差する 2 本で変えたりできる。
        # With a cone, the flank takes over from the sphere further out
        # (`dilated_round_section`).
        # 円錐があると、外側では球に代わって円錐の側面が接する
        # （`dilated_round_section`）。
        surface = dilated_round_section(r, d_nm, tip, tip_half_angle_deg)
        # Scanning the union of the fibers gives the higher of their images.
        # 繊維の和集合を走査すると、それぞれの像の高い方になる。
        image[r0:r1, c0:c1] = np.maximum(image[r0:r1, c0:c1], surface)
    particle_list = tuple((float(px), float(py), float(pd)) for px, py, pd in particles)
    for px, py, pd in particle_list:
        # Only the window the particle's image can reach is evaluated.
        # 粒子の像が届き得る範囲だけを評価する。
        extent = _round_section_extent_nm(0.5 * pd, tip, tip_half_angle_deg) / nm_per_px
        r0, r1 = max(0, int(np.floor(py - extent)) - 1), min(h, int(np.ceil(py + extent)) + 1)
        c0, c1 = max(0, int(np.floor(px - extent)) - 1), min(w, int(np.ceil(px + extent)) + 1)
        if r0 >= r1 or c0 >= c1:
            continue
        wy, wx = np.mgrid[r0:r1, c0:c1]
        d_nm = np.hypot(wx + 0.5 - px, wy + 0.5 - py) * nm_per_px
        blob = dilated_round_section(0.5 * pd, d_nm, tip, tip_half_angle_deg)
        image[r0:r1, c0:c1] = np.maximum(image[r0:r1, c0:c1], blob)

    rng = np.random.default_rng(seed)
    if tilt_nm:
        yy, xx = np.mgrid[0:h, 0:w].astype(np.float64)
        image = image + tilt_nm * (0.66 * xx / max(w - 1, 1) + 0.34 * yy / max(h - 1, 1))
    if bowl_nm:
        yy, xx = np.mgrid[0:h, 0:w].astype(np.float64)
        xn = xx / max(w - 1, 1) * 2.0 - 1.0
        yn = yy / max(h - 1, 1) * 2.0 - 1.0
        image = image + bowl_nm * (0.6 * xn * xn + 0.4 * yn * yn)
    if roughness_nm > 0:
        field = self_affine_field(shape, nm_per_px, roughness_corr_nm,
                                  roughness_hurst, rng)
        image = image + field * roughness_nm
    if line_noise_nm:
        image = image + rng.normal(0.0, line_noise_nm, (h, 1))
    band_list = tuple((int(a), int(b), float(o)) for a, b, o in glitch_bands)
    for first, stop, offset in band_list:
        image[max(first, 0):min(stop, h)] += offset
    if noise_nm:
        image = image + rng.normal(0.0, noise_nm, (h, w))

    return SyntheticScan(
        image=image,
        nm_per_px=float(nm_per_px),
        centerlines=tuple(centerlines),
        fiber_diameters_nm=tuple(float(d) for d in diameters),
        taper_nm=float(taper_nm),
        taper_end_ratio=float(taper_end_ratio),
        tip_radius_nm=float(tip_radius_nm),
        noise_nm=float(noise_nm),
        line_noise_nm=float(line_noise_nm),
        tilt_nm=float(tilt_nm),
        roughness_nm=float(roughness_nm),
        roughness_corr_nm=float(roughness_corr_nm),
        roughness_hurst=float(roughness_hurst),
        seed=int(seed),
        tip_half_angle_deg=None if tip_half_angle_deg is None else float(tip_half_angle_deg),
        bowl_nm=float(bowl_nm),
        particles=particle_list,
        glitch_bands=band_list,
        sections=None if sections is None else tuple(sections),
    )


def write_afm_text(scan: SyntheticScan, path: str) -> str:
    """
    Write a scan as a headerless CSV the project's text reader accepts.
    走査画像を、本プロジェクトのテキストリーダが受け付けるヘッダ無し CSV として
    書き出す。

    Notes
    -----
    No instrument header is written, so `afm_io.read_scan_size` finds no scan
    size and the caller must pass `scan_size_um` to `pipeline.process_file`.
    That is deliberate: a fabricated Shimadzu header would make the file look
    like an instrument export it is not.
    装置ヘッダは書かないため `afm_io.read_scan_size` は走査範囲を見つけられず、
    呼び出し側が `pipeline.process_file` に `scan_size_um` を渡す必要がある。
    これは意図的で、偽の島津ヘッダを書けば装置エクスポートでないファイルを
    そう見せかけてしまう。
    """
    np.savetxt(path, scan.image, delimiter=",", fmt="%.4f")
    return path
