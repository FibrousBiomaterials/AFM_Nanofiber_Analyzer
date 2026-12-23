"""
Segment AFM height images into binary nanofiber masks.
AFM 高さ画像を二値化されたナノファイバーマスクへ分割するモジュール。

Combines global and local thresholding with component filtering based on area,
linearity, connectivity, and maximum height.
大域・局所しきい値処理に、面積・線形性・接続性・最大高さに基づく成分除去を組み合わせる。
"""

from typing import TYPE_CHECKING, Optional

import cv2
import numpy as np
from scipy.ndimage import binary_dilation, binary_erosion, generate_binary_structure
from scipy.ndimage import label as ndi_label
from scipy.ndimage import maximum as ndi_maximum
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import dijkstra
from skimage.feature import canny
from skimage.filters import (
    apply_hysteresis_threshold, frangi, threshold_local, threshold_otsu,
    threshold_triangle,
)
from skimage.morphology import closing, thin
from skimage.transform import hough_line, hough_line_peaks

if TYPE_CHECKING:
    from .processed_image import ProcessedImage

# 3x3 cross: the pixel and its four orthogonal neighbours.
# 3x3 の十字形。画素とその上下左右の 4 近傍。
_CROSS_FOOTPRINT = generate_binary_structure(2, 1)

# Tiny denominator offset guarding the straightness-ratio division against an
# empty edge map (zero-sum denominator).
# 直線性比の除算で、エッジマップが空（分母の総和が 0）になる場合のゼロ除算を
# 防ぐための微小オフセット。
_DENOM_EPS = 1e-21


def _to_square_pixels(image: np.ndarray, aspect: float, order: int) -> np.ndarray:
    """
    Resample an image along Y onto a grid of square pixels, X pixels wide.
    画像を Y 方向に描き直し、X のサンプリング間隔（nm/px）を一辺とする正方画素の格子に載せる。

    Parameters
    ----------
    image
        2D array on the scan's grid.
        走査の格子上の 2 次元配列。
    aspect
        Y pixel size over X pixel size (`bundle_schema.pixel_aspect`).
        Y のサンプリング間隔（nm/px） ÷ X のサンプリング間隔（nm/px）（`bundle_schema.pixel_aspect`）。
    order
        1 interpolates heights linearly between rows; 0 takes the nearest row,
        for a mask.
        1 なら行の間で高さを線形補間し、0 なら最も近い行を取る（マスク用）。

    Returns
    -------
    np.ndarray
        The resampled array; row ``j`` lies at original row ``j / aspect``.
        描き直した配列。行 ``j`` は元の行 ``j / aspect`` の位置にある。
    """
    rows = image.shape[0]
    n = int(round((rows - 1) * aspect)) + 1
    y = np.clip(np.arange(n) / aspect, 0.0, rows - 1.0)
    if order == 0:
        return image[np.rint(y).astype(np.intp)]
    y0 = np.minimum(np.floor(y).astype(np.intp), rows - 2) if rows > 1 else np.zeros(n, np.intp)
    frac = (y - y0)[:, None]
    upper = image[np.minimum(y0 + 1, rows - 1)]
    return image[y0] * (1.0 - frac) + upper * frac


def _from_square_pixels(mask: np.ndarray, rows: int, aspect: float) -> np.ndarray:
    """
    Map a mask on the square-pixel grid back onto the scan's rows.
    正方画素の格子上のマスクを、走査の行へ戻す。

    Parameters
    ----------
    mask
        Boolean mask from `_to_square_pixels`'s grid.
        `_to_square_pixels` の格子上の真偽値マスク。
    rows
        Number of rows of the scan's grid.
        走査の格子の行数。
    aspect
        Y pixel size over X pixel size.
        Y のサンプリング間隔（nm/px） ÷ X のサンプリング間隔（nm/px）。

    Returns
    -------
    np.ndarray
        A scan row is set wherever any square-pixel row it covers is set, so a
        thin line is not broken where the square grid holds more rows.
        走査の行は、それが覆う正方画素の行のどれかが立っていれば立てる。正方画素の
        格子の行が多い場合にも、細い線が途切れないようにするためである。
    """
    n = mask.shape[0]
    r = np.arange(rows)
    centre = np.clip(np.rint(r * aspect).astype(np.intp), 0, n - 1)
    lo = np.minimum(np.clip(np.ceil((r - 0.5) * aspect).astype(np.intp), 0, n - 1), centre)
    hi = np.maximum(np.clip(np.floor((r + 0.5) * aspect).astype(np.intp), 0, n - 1), centre)
    out = np.zeros((rows, mask.shape[1]), dtype=bool)
    for i in range(rows):
        out[i] = mask[lo[i]:hi[i] + 1].any(axis=0)
    return out


def _max_extent_px(mask: np.ndarray) -> float:
    """
    Maximum Feret diameter of a mask, in pixels: the length of the segment joining its two farthest points.
    マスクの最大フェレ径（画素）。最も離れた 2 点を結ぶ線分の長さ。

    Parameters
    ----------
    mask
        Boolean mask of one component.
        1 つの成分の真偽値マスク。

    Returns
    -------
    float
        The longest distance between two corners of the component's pixels, so
        a run of ``n`` pixels along a row measures about ``n`` and one along a
        diagonal about ``n * sqrt(2)``; it does not depend on how the component
        lies on the grid, as the side of an axis-aligned bounding box does.
        成分の画素の角どうしの最長距離。行に沿った ``n`` 画素の並びはおよそ
        ``n``、斜めの並びはおよそ ``n * sqrt(2)`` と測る。軸に平行な外接矩形の辺と
        違い、成分が格子にどう置かれているかによらない。
    """
    ys, xs = np.nonzero(mask)
    corners = np.concatenate(
        [np.column_stack((xs + dx, ys + dy)) for dx in (0, 1) for dy in (0, 1)]
    ).astype(np.float32)
    hull = cv2.convexHull(corners).reshape(-1, 2).astype(float)
    gaps = hull[:, None, :] - hull[None, :, :]
    return float(np.sqrt((gaps ** 2).sum(axis=-1)).max())


# Weights of the corner-count length estimator (Vossepoel & Smeulders 1982):
# per orthogonal step, per diagonal step, and per change of direction. Counting
# 1 and sqrt(2) per step reads a straight line between the axes and the diagonal
# longer than one along either, because its pixels form a staircase; the corner
# term corrects for the staircase, and the weights are the published
# least-squares values for straight lines.
# 角数え長さ推定（Vossepoel & Smeulders 1982）の重み。縦横の一歩、斜めの一歩、
# 向きの変わり目 1 つごとの値。一歩を 1 と sqrt(2) で数えると、軸と対角の間の
# 向きの直線は画素が階段になるため、軸や対角に沿う直線より長く読まれる。角の項が
# その階段を補正する。重みは論文が直線について最小二乗で求めた値をそのまま使う。
_LENGTH_WEIGHT_ORTHOGONAL = 0.980
_LENGTH_WEIGHT_DIAGONAL = 1.406
_LENGTH_WEIGHT_CORNER = -0.091


def _skeleton_path_length_px(skeleton: np.ndarray) -> float:
    """
    Length of the longest path through a thin skeleton, in pixels.
    細いスケルトンを通る最も長い経路の長さ（画素）。

    Parameters
    ----------
    skeleton
        Boolean one-pixel-wide skeleton.
        1 画素幅の真偽値スケルトン。

    Returns
    -------
    float
        The corner-count estimate of Vossepoel & Smeulders (1982),
        ``0.980 n_e + 1.406 n_o - 0.091 n_c``, along the longest path between
        two pixels of the skeleton: ``n_e`` and ``n_o`` count its orthogonal and
        diagonal steps and ``n_c`` the steps whose direction differs from the
        one before. For a skeleton of several pieces, the longest of their
        paths; 0 for fewer than two pixels.
        スケルトンの 2 画素を結ぶ最も長い経路に沿った、Vossepoel & Smeulders
        (1982) の角数え推定 ``0.980 n_e + 1.406 n_o - 0.091 n_c``。``n_e`` と
        ``n_o`` はその縦横と斜めの歩数、``n_c`` は一つ前と向きの違う歩数。
        スケルトンが複数の断片なら、それぞれの経路のうち最も長いもの。画素が
        2 つ未満なら 0。

    Notes
    -----
    Only the longest path is measured because the side branches thinning grows
    near the ends of a wide region are not part of the ridge's length, and how
    many grow depends on the ridge's direction. The path is found by two
    shortest-path sweeps over the 8-connected pixels (steps of 1 and sqrt(2)):
    from any pixel to the farthest one, and from there to the farthest again,
    which is the longest path of a skeleton without loops.
    No estimate from the pixels makes every direction read exactly the same
    length, because a digitized line has lost part of its direction.
    最も長い経路だけを測るのは、幅のある領域を細線化すると端の近くに生える
    横枝がリッジの長さではなく、その本数がリッジの向きで変わるためである。経路は
    8 連結の画素（一歩 1 と sqrt(2)）上の 2 回の最短経路探索で求める。任意の
    画素から最も遠い画素へ、そこからさらに最も遠い画素へ。ループの無い
    スケルトンなら、これが最も長い経路になる。
    画素に描いた線は向きの情報の一部を失っているので、画素から求めるどの推定も、
    全方向をまったく同じ長さには読めない。

    Examples
    --------
    A row of 10 pixels, a diagonal of 10, and the row with a 3-pixel branch,
    which the longest path leaves out:

    >>> import numpy as np
    >>> from afm_nanofiber_analyzer.segmenter import _skeleton_path_length_px
    >>> row = np.zeros((6, 12), bool); row[2, 1:11] = True
    >>> diagonal = np.eye(10, dtype=bool)
    >>> branched = row.copy(); branched[3:6, 5] = True
    >>> [round(_skeleton_path_length_px(a), 3) for a in (row, diagonal, branched)]
    [8.82, 12.654, 8.82]
    """
    s = np.asarray(skeleton, dtype=bool)
    labels, n_pieces = ndi_label(s, structure=np.ones((3, 3), dtype=bool))
    longest = 0.0
    for piece in range(1, n_pieces + 1):
        ys, xs = np.nonzero(labels == piece)
        if ys.size < 2:
            continue
        index = np.full(s.shape, -1, dtype=np.int64)
        index[ys, xs] = np.arange(ys.size)
        rows, cols, weights = [], [], []
        for dy, dx in ((0, 1), (1, 0), (1, 1), (1, -1)):
            y2, x2 = ys + dy, xs + dx
            inside = (y2 < s.shape[0]) & (x2 >= 0) & (x2 < s.shape[1])
            j = np.full(ys.size, -1, dtype=np.int64)
            j[inside] = index[y2[inside], x2[inside]]
            joined = j >= 0
            rows.append(np.nonzero(joined)[0]); cols.append(j[joined])
            weights.append(np.full(int(joined.sum()), float(np.hypot(dy, dx))))
        r, c, w = np.concatenate(rows), np.concatenate(cols), np.concatenate(weights)
        graph = csr_matrix((np.concatenate([w, w]), (np.concatenate([r, c]), np.concatenate([c, r]))),
                           shape=(ys.size, ys.size))
        start = int(np.argmax(dijkstra(graph, indices=0)))
        distance, previous = dijkstra(graph, indices=start, return_predecessors=True)
        node = int(np.argmax(distance))
        path = [node]
        while node != start:
            node = int(previous[node])
            path.append(node)
        steps = np.diff(np.column_stack([ys[path], xs[path]]), axis=0)
        diagonal = np.abs(steps).sum(axis=1) == 2
        turns = int(np.any(steps[1:] != steps[:-1], axis=1).sum())
        length = (_LENGTH_WEIGHT_ORTHOGONAL * int((~diagonal).sum())
                  + _LENGTH_WEIGHT_DIAGONAL * int(diagonal.sum())
                  + _LENGTH_WEIGHT_CORNER * turns)
        longest = max(longest, length)
    return longest


class Segmenter:
    """
    Create binary nanofiber masks from calibrated AFM height images.
    補正済み AFM 高さ画像から二値化ナノファイバーマスクを作成するクラス。

    Attributes
    ----------
    global_threshold
        Global height threshold used before local thresholding.
        局所しきい値処理の前に用いる大域高さしきい値。
    wsize_localbin
        Window size used by local thresholding.
        局所しきい値処理で使用するウィンドウサイズ。
    area_min
        Minimum component area retained after the first connected-component pass.
        最初の連結成分処理後に保持する最小成分面積。
    area_min_connecting
        Minimum area retained after erosion separates weakly connected fragments.
        収縮で弱く接続した断片を分離した後に保持する最小面積。
    apply_no_connecting
        Whether to remove weakly connected fragments after linearity filtering.
        線形性フィルタ後に弱く接続した断片を除去するかどうか。
    low_threshold
        Minimum maximum height required to retain a labeled component.
        ラベル成分を保持するために必要な最大高さの最小値。
    h_length
        Minimum Hough accumulator vote threshold used as a line-length proxy.
        直線長の代理指標として使う Hough アキュムレータの最小投票数。
    h_sratio
        Minimum linearity score required to retain small components.
        小さい成分を保持するために必要な最小線形性スコア。

    Examples
    --------
    The stage reads the calibrated image, so background calibration runs
    first. Without `nm_per_px` the ridge-recovery step is skipped. The input
    path is relative to the repository root:

    >>> from afm_nanofiber_analyzer.afm_io import load_afm_text
    >>> from afm_nanofiber_analyzer.pipeline import ProcParams, build_stages
    >>> from afm_nanofiber_analyzer.processed_image import ProcessedImage
    >>> heights = load_afm_text("testdata/sample_isotropic.txt")
    >>> image = ProcessedImage(original_AFM=heights, name="sample_isotropic")
    >>> stages = build_stages(ProcParams())
    >>> stages.bg_calibrator(image)
    >>> stages.segmenter(image)
    >>> image.binarized_image.dtype, image.binarized_image.shape
    (dtype('bool'), (255, 255))
    """

    def __init__(
        self,
        area_min: int = 200,
        area_min_connecting: int = 200,
        apply_no_connecting: bool = True,
        low_threshold: float = 1.5,
        global_threshold: float = 0.3,
        wsize_localbin: int = 17,
        h_length: int = 12,
        h_sratio: float = 0.3,
        ridge_recovery: bool = False,
        ridge_min_length_nm: float = 100.0,
        ridge_min_width_nm: float = 3.0,
        ridge_max_width_nm: float = 20.0,
    ) -> None:
        """
        Initialize segmentation thresholds and filtering options.
        セグメンテーションのしきい値とフィルタリング設定を初期化する。

        Parameters
        ----------
        area_min
            Minimum area retained during the first component filtering step.
            最初の成分フィルタリングで保持する最小面積。
        area_min_connecting
            Minimum area retained after erosion separates weak connections.
            収縮で弱い接続を分離した後に保持する最小面積。
        apply_no_connecting
            Whether to remove weakly connected fragments.
            弱く接続した断片を除去するかどうか。
        low_threshold
            Minimum maximum height required for a component to remain.
            成分を保持するために必要な最大高さの最小値。
        global_threshold
            Global threshold applied before local thresholding.
            局所しきい値処理の前に適用する大域しきい値。
        wsize_localbin
            Window size used by local thresholding.
            局所しきい値処理で使用するウィンドウサイズ。
        h_length
            Hough peak threshold used as a proxy for minimum line length.
            最小直線長の代理指標として使う Hough ピークしきい値。
        h_sratio
            Minimum Hough-line score required to retain small components.
            小さい成分を保持するために必要な最小 Hough 直線スコア。
        ridge_recovery
            Whether to add fibers that thresholding missed entirely, found by
            a multi-scale ridge filter. Off by default so a stored parameter
            file reproduces the numbers it was written with. The ridge filter
            dominates the cost of this stage when on.
            しきい値処理が完全に取りこぼした繊維を、マルチスケールのリッジ
            フィルタで検出して追加するか。保存済みパラメータファイルが書かれた
            当時の数値を再現できるよう既定は無効。有効時は本ステージの処理時間
            をリッジフィルタが占める。
        ridge_min_length_nm
            Shortest recovered segment kept, as a physical length. Below about
            100 nm the candidates stop being distinguishable from particle
            skirts and tip artifacts by eye.
            回収するセグメントの最小長（物理量）。100 nm を下回るあたりから、
            候補を粒子の裾や探針アーティファクトと目視で区別できなくなる。
        ridge_min_width_nm, ridge_max_width_nm
            Fiber half-width range searched by the ridge filter, as physical
            lengths. Converted to pixel scales per image, so the same setting
            means the same physical structure at any scan resolution.
            リッジフィルタが探索する繊維半幅の範囲（物理量）。画像ごとに画素
            スケールへ換算するため、同じ設定値がサンプリング間隔（nm/px）によらず同じ物理
            構造を意味する。
        """

        self.global_threshold = global_threshold
        self.wsize_localbin = wsize_localbin
        self.area_min = area_min
        self.area_min_connecting = area_min_connecting
        self.apply_no_connecting = apply_no_connecting
        self.low_threshold = low_threshold
        self.h_length = h_length
        self.h_sratio = h_sratio
        self.ridge_recovery = ridge_recovery
        self.ridge_min_length_nm = ridge_min_length_nm
        self.ridge_min_width_nm = ridge_min_width_nm
        self.ridge_max_width_nm = ridge_max_width_nm

        self.n_label = None
        self.no_linear = None

        # Keep intermediate masks available for tests and diagnostic inspection.
        self.binary_image: Optional[np.ndarray]
        self.no_small_binary_image: Optional[np.ndarray]
        self.no_linear_binary_image: Optional[np.ndarray]
        self.no_connecting_binary_image: Optional[np.ndarray]
        self.no_low_binary_image: Optional[np.ndarray]
        self.ridge_recovered_image: Optional[np.ndarray]

        self.max_height_list: list = []
        self.h_sratio_list: list = []

    def __call__(
        self, image: "ProcessedImage", nm_per_px: Optional[float] = None,
        pixel_aspect: float = 1.0,
    ) -> None:
        """
        Segment a calibrated AFM image and store the binary mask on it.
        補正済み AFM 画像を分割し、二値マスクを画像オブジェクトに格納する。

        Parameters
        ----------
        image
            Processed image object with a `calibrated_image` height map.
            `calibrated_image` 高さマップを持つ処理済み画像オブジェクト。
        nm_per_px
            X pixel size in nanometres, required only by ridge recovery. When
            omitted the recovery step is skipped, because its length and width
            settings are physical and cannot be converted without it.
            X のサンプリング間隔（nm/px）。リッジ回収でのみ必要。省略時は回収段を行わない。
            回収段の長さ・幅設定は物理量であり、これなしでは換算できないため。
        pixel_aspect
            Y pixel size over X pixel size (`bundle_schema.pixel_aspect`),
            read only by ridge recovery.
            Y のサンプリング間隔（nm/px） ÷ X のサンプリング間隔（nm/px）（`bundle_schema.pixel_aspect`）。リッジ
            回収だけが読む。

        Raises
        ------
        ValueError
            If `image.calibrated_image` is None, i.e. background calibration
            has not been run on this image yet.

        Notes
        -----
        Reads `image.detection_image` (the calibrated heights, median filtered
        when `BGCalibrator.apply_median` is set), or `image.calibrated_image`
        when no detection image was stored; writes `image.binarized_image`.

        The pipeline combines global and local threshold masks, removes small
        components, filters nonlinear components with a Hough-line score,
        optionally removes weakly connected fragments, and finally removes
        components whose maximum height is below `low_threshold`.
        この処理では大域・局所しきい値マスクを組み合わせ、小さい成分を除去し、
        Hough 直線スコアで非線形成分を除外し、必要に応じて弱く接続した断片を除去し、
        最後に最大高さが `low_threshold` 未満の成分を除去する。

        """
        # Fail loudly at the stage boundary instead of deep inside cv2/scipy.
        if image.calibrated_image is None:
            raise ValueError(
                "Segmenter requires image.calibrated_image; "
                "run BGCalibrator on the image first."
            )
        heights = getattr(image, "detection_image", None)
        if heights is None:
            heights = image.calibrated_image

        self.binary_image = self._binaryzation(
            heights, self.global_threshold, self.wsize_localbin
        )

        self.no_small_binary_image = self._remove_small_fragments(self.binary_image, self.area_min)

        self.no_linear_binary_image = self._remove_nonlinear_objects(
            self.no_small_binary_image, self.h_length, self.h_sratio
        )
        if self.apply_no_connecting:
            self.no_connecting_binary_image = self._remove_connecting_fragments(
                self.no_linear_binary_image
            )
        else:
            self.no_connecting_binary_image = self.no_linear_binary_image

        self.no_low_binary_image = self.remove_low_component(
            heights, self.no_connecting_binary_image
        )

        # Ridge recovery runs before the closing so a recovered segment that
        # ends next to a kept component is bridged into it rather than left as
        # a separate short fiber.
        # リッジ回収は closing の前に行う。既存成分の隣で終わる回収セグメントが
        # 独立した短繊維として残らず、closing で橋渡しされるようにするため。
        self.ridge_recovered_image = self._recover_missed_ridges(
            heights, self.no_low_binary_image, nm_per_px, pixel_aspect,
        )
        recovered_union = self.no_low_binary_image | self.ridge_recovered_image

        no_small_binary_image4 = closing(recovered_union).astype(bool)
        image.binarized_image = no_small_binary_image4

    def _recover_missed_ridges(
        self,
        calibrated_image: np.ndarray,
        binary_image: np.ndarray,
        nm_per_px: Optional[float],
        pixel_aspect: float = 1.0,
    ) -> np.ndarray:
        """
        Find fibers the thresholding pipeline missed entirely.
        しきい値処理が完全に取りこぼした繊維を検出する。

        Parameters
        ----------
        calibrated_image
            Background-corrected height map the ridge filter runs on.
            リッジフィルタを適用する背景補正済み高さマップ。
        binary_image
            Mask accepted so far; only material outside it can be recovered.
            ここまでに採用されたマスク。この外側の実体だけが回収対象となる。
        nm_per_px
            X pixel size in nanometres, or None to skip recovery.
            X のサンプリング間隔（nm/px）。None なら回収を行わない。
        pixel_aspect
            Y pixel size over X pixel size. When it is not 1, the heights and
            the mask are resampled along Y onto square pixels X pixels wide
            (`_to_square_pixels`), the filter, the thresholds and the length
            test run there, and the recovered mask is mapped back
            (`_from_square_pixels`).
            Y のサンプリング間隔（nm/px） ÷ X のサンプリング間隔（nm/px）。1 でなければ、高さとマスクを Y 方向に
            描き直して X のサンプリング間隔（nm/px）を一辺とする正方画素に載せ（`_to_square_pixels`）、
            フィルタ・しきい値・長さの判定をそこで行い、回収したマスクを元の格子へ
            戻す（`_from_square_pixels`）。

        Returns
        -------
        np.ndarray
            Boolean mask of recovered segments; all False when disabled.
            回収したセグメントの真偽マスク。無効時は全て False。

        Notes
        -----
        The candidate mask is subtracted from `binary_image` *before* the
        connected-component pass, not after. Taking whole candidate components
        that merely fail to touch the existing mask discards a long fiber the
        moment it brushes the detected network anywhere, and long fibers touch
        it most often.
        候補マスクは連結成分処理の *前* に `binary_image` を差し引く。既存
        マスクに一切触れない成分だけを採る方式では、長い繊維が検出済みの網目
        にどこか一点でも接した瞬間に丸ごと捨てられ、しかも長い繊維ほど接触
        しやすい。

        Hysteresis on the ridge response works where the same scheme on raw
        amplitude does not: the response falls to near zero between fibers, so
        the region grows to a boundary instead of percolating across the image.
        リッジ応答に対するヒステリシスは、生の振幅に対する同じ方式と違って
        機能する。応答は繊維間でほぼ 0 まで落ちるため、領域は画像全体へ
        浸透せず境界で止まる。

        The Frangi filter's scales are isotropic, so on a scan whose X and Y
        pixel sizes differ it would look for a different width across a
        fiber running along X than along Y; resampling onto square pixels
        makes one scale one physical width in every direction, and makes the
        length along the skeleton (`_skeleton_path_length_px`) a length in X
        pixels.
        Frangi フィルタのスケールは等方的なので、X と Y のサンプリング間隔（nm/px）が違う走査では、
        X に沿う繊維と Y に沿う繊維とで探す幅が変わってしまう。正方画素に描き直すと、
        1 つのスケールがどの向きでも同じ実寸の幅になり、スケルトンに沿った長さ
        （`_skeleton_path_length_px`）も X 画素単位の長さになる。
        """
        empty = np.zeros_like(binary_image, dtype=bool)
        if not self.ridge_recovery or not nm_per_px or nm_per_px <= 0:
            return empty
        rows = np.asarray(binary_image).shape[0]
        original_binary = np.asarray(binary_image, dtype=bool)
        resampled = float(pixel_aspect) != 1.0
        if resampled:
            calibrated_image = _to_square_pixels(
                np.asarray(calibrated_image, dtype=np.float64), pixel_aspect, 1)
            binary_image = _to_square_pixels(original_binary, pixel_aspect, 0)

        # Physical half-widths become pixel scales here, so one setting means
        # the same structure whatever the scan resolution.
        lo = max(0.6, self.ridge_min_width_nm / nm_per_px)
        hi = max(lo * 1.5, self.ridge_max_width_nm / nm_per_px)
        sigmas = np.geomspace(lo, hi, 5)
        response = np.nan_to_num(
            frangi(calibrated_image, sigmas=sigmas, black_ridges=False)
        )
        if not np.any(response > 0):
            return empty
        try:
            high = threshold_otsu(response)
            low = threshold_triangle(response)
        except ValueError:
            # Degenerate response histogram; nothing dependable to recover.
            return empty
        if not low < high:
            low = high * 0.3
        candidate = apply_hysteresis_threshold(response, low, high)

        outside = candidate & ~binary_image.astype(bool)
        if not outside.any():
            return empty
        n_labels, labels, boxes, _ = cv2.connectedComponentsWithStats(
            outside.astype(np.uint8), connectivity=8)
        # The length is measured along the skeleton, not as its pixel count,
        # which reads a diagonal segment about sqrt(2) times short. The
        # component is thinned with `thin`, as the binarized mask is
        # (`thin_ignoring_image_border`), so a ridge is measured on the same
        # kind of skeleton the fibers are traced on. Each component is thinned
        # inside its bounding box with a one-pixel empty margin, which gives
        # the thinning of the whole image without its cost.
        # 長さはスケルトンに沿って測る。画素数では斜めの区間がおよそ sqrt(2) 分の 1
        # に短く読まれるためである。成分は二値マスクと同じく `thin` で細線化する
        # （`thin_ignoring_image_border`）。繊維をたどるのと同じ種類のスケルトンで
        # リッジを測るためである。各成分は外接矩形に 1 画素の空の余白を付けた範囲で
        # 細線化する。画像全体を細線化したのと同じ結果を、その手間なしに得る。
        keep = []
        for label in range(1, n_labels):
            x, y, w, h = boxes[label, :4]
            component = np.pad(labels[y:y + h, x:x + w] == label, 1)
            if _skeleton_path_length_px(thin(component)) * nm_per_px >= self.ridge_min_length_nm:
                keep.append(label)
        if not keep:
            return empty
        recovered = np.isin(labels, keep)
        if resampled:
            # Mapping back can widen a segment by a row into the accepted
            # mask; recovery only ever adds outside it.
            # 元の格子へ戻すと、セグメントが 1 行ぶん採用済みのマスクに食い込みうる。
            # 回収はその外側にだけ追加する。
            recovered = _from_square_pixels(recovered, rows, pixel_aspect) & ~original_binary
        return recovered

    @staticmethod
    def _binaryzation(
        image: np.ndarray,
        global_threshold: float,
        wsize_localbin: int,
    ) -> np.ndarray:
        """
        Combine global and local threshold masks.
        大域しきい値マスクと局所しきい値マスクを組み合わせる。

        Parameters
        ----------
        image
            Calibrated height image.
            補正後の高さ画像。
        global_threshold
            Height a pixel must exceed everywhere.
            画素がどこでも超えなければならない高さ。
        wsize_localbin
            Block size of the local threshold
            (`skimage.filters.threshold_local`).
            局所しきい値のブロックサイズ（`skimage.filters.threshold_local`）。

        Returns
        -------
        ndarray
            Boolean mask of the pixels above both thresholds.
            両方のしきい値を超える画素の真偽値マスク。
        """
        binary_global = image > global_threshold
        local_threshold = threshold_local(image, wsize_localbin)
        binary_local = image > local_threshold
        binary_final = binary_global & binary_local
        return binary_final

    @staticmethod
    def _remove_small_fragments(binary_image: np.ndarray, area_min: int) -> np.ndarray:
        """
        Remove connected components whose area is below the first threshold.
        最初の面積しきい値を下回る連結成分を除去する。

        Parameters
        ----------
        binary_image
            Mask to clean.
            整理するマスク。
        area_min
            Components of this many pixels or fewer (8-connected) are removed.
            これ以下の画素数の成分（8 連結）を除去する。

        Returns
        -------
        ndarray
            Boolean mask after the removal and a 3x3 median filter.
            除去と 3x3 メディアンフィルタの後の真偽値マスク。
        """
        out_binary_image = binary_image.copy()
        n_labels, label_image, stats, centers = cv2.connectedComponentsWithStats(
            np.uint8(out_binary_image), 8
        )
        areas = stats[:, cv2.CC_STAT_AREA]
        small_labels = np.where(areas <= area_min)[0]
        mask_remove = np.isin(label_image, small_labels)
        out_binary_image[mask_remove] = 0
        out_binary_image = cv2.medianBlur(out_binary_image.astype(np.float32), ksize=3)
        return out_binary_image.astype(bool)

    def _remove_nonlinear_objects(
        self,
        binary_image: np.ndarray,
        h_length: int,
        h_sratio: float,
        linegap: int = 1,
    ) -> np.ndarray:
        """
        Remove small components whose Hough-line score is below the threshold.
        Hough 直線スコアがしきい値を下回る小さい成分を除去する。

        Parameters
        ----------
        binary_image
            Mask to filter.
            ふるいにかけるマスク。
        h_length
            Shortest line kept, in pixels: a component whose maximum Feret
            diameter (`_max_extent_px`) is shorter is removed without the test, and a
            Hough line counts toward the score only when it is longer.
            残す線の最短の長さ（画素）。最大フェレ径（`_max_extent_px`）が
            これより短い成分は検査せずに除去し、Hough 直線はこれより長いときだけ
            スコアに数える。
        h_sratio
            Smallest score (line votes over edge pixels) a component under
            1000 px needs to be kept.
            1000 px 未満の成分が残るのに必要な最小スコア（直線の得票 / エッジ画素数）。
        linegap
            Minimum distance between Hough peaks.
            Hough のピーク同士の最小距離。

        Returns
        -------
        ndarray
            Mask with the non-linear small components removed; each score is
            appended to ``self.h_sratio_list``.
            線状でない小さい成分を除いたマスク。各スコアは ``self.h_sratio_list``
            に追加する。
        """
        out_binary_image = binary_image.copy()
        n_labels, label_image, stats, centers = cv2.connectedComponentsWithStats(
            np.uint8(out_binary_image), 8
        )
        for i in range(1, n_labels):
            left, top, width, height, area = stats[i]
            # Large components are retained without the linearity test.
            if area >= 1000:
                continue
            # Judge this component on its own pixels, not on the whole mask
            # inside its bounding box: a diagonal fiber's axis-aligned box is
            # large and mostly empty, so other components often lie inside it,
            # and their outlines would enter both sides of the `s_ratio`
            # fraction below.
            # 外接矩形内のマスク全体ではなく、対象成分自身の画素だけで判定する。
            # 斜めに走る繊維の軸平行な外接矩形は大きくスカスカで、別成分が入り
            # 込みやすく、その輪郭が下の `s_ratio` の分子・分母の双方に入ってしまう
            # ためである。
            target = label_image[
                top : top + height, left : left + width
            ] == i
            # A component shorter than h_length in every direction cannot hold a
            # retained line. Its maximum Feret diameter is used, not the side of its
            # bounding box, which is up to sqrt(2) shorter for a diagonal one.
            # どの向きにも h_length より短い成分は、残す線を含みえない。外接矩形の
            # 辺ではなく最大フェレ径を使う。斜めの成分では辺が最大 sqrt(2) 倍
            # 短くなるためである。
            if _max_extent_px(target) < h_length:
                out_binary_image[label_image == i] = 0
                continue
            # Pad the crop by one pixel: canny never marks the outermost pixels
            # of its input, so without the margin the borders a component has
            # on the sides of its box (both long borders of a band along the
            # rows or columns) would not count as outline.
            # 切り出しの周りに 1 画素の余白を付ける。canny は入力の最外周の画素を
            # 輪郭にしないので、余白が無いと、成分の縁のうち外接矩形の辺に重なる
            # 部分（行や列に沿う帯なら長い縁の両方）が輪郭に数えられない。
            target_edge = canny(
                np.pad(target, 1), sigma=0, low_threshold=0, high_threshold=1
            )
            # Use Hough accumulator votes as a proxy for detected line length.
            # A digital line of length L holds L * max(|cos|, |sin|) pixels of
            # its angle, so a line counts when its votes exceed h_length times
            # that factor: one test of length at every angle.
            # Hough アキュムレータの投票数を、検出された直線長の代理指標として使う。
            # 長さ L のデジタル直線は、その角度の max(|cos|, |sin|) 倍の L 画素を
            # 持つので、得票が h_length のその倍を超える線を数える。どの角度でも
            # 同じ長さで判定するためである。
            h, theta, d = hough_line(target_edge)
            accums, angles, _ = hough_line_peaks(
                h, theta, d,
                min_distance=max(1, linegap),
                min_angle=1,
                threshold=h_length / np.sqrt(2),
            )
            pixels_per_length = np.maximum(np.abs(np.cos(angles)), np.abs(np.sin(angles)))
            long_enough = accums > h_length * pixels_per_length
            total_length = float(np.sum(accums[long_enough]))
            # Offset the denominator so an empty edge map cannot divide by zero.
            # NumPy only warns (does not raise) on a zero denominator, so this
            # offset is the actual guard.
            # エッジマップが空でもゼロ除算にならないよう分母をオフセットする。
            # NumPy はゼロ除算でも例外を送出せず警告のみのため、このオフセットが
            # 実際の保護になる。
            s_ratio = total_length / (np.sum(target_edge) + _DENOM_EPS)
            self.h_sratio_list.append(s_ratio)

            # `np.sum(target)` is the component's own area, which the
            # `area >= 1000` guard above has already bounded, so this second
            # term decides nothing. It is kept because it states the rule the
            # filter is applying — only small components are dropped for being
            # nonlinear — and removing it would silently widen the filter if
            # that guard is ever changed.
            if s_ratio < h_sratio and np.sum(target) < 1000:
                out_binary_image[label_image == i] = 0

        return out_binary_image

    def _remove_connecting_fragments(self, binary_image: np.ndarray) -> np.ndarray:
        """
        Remove small fragments after erosion separates weak connections.
        収縮で弱い接続を分離した後、小さい断片を除去する。

        Parameters
        ----------
        binary_image
            Mask to clean.
            整理するマスク。

        Returns
        -------
        ndarray
            Boolean mask after erosion, removal of components of
            ``self.area_min_connecting`` pixels or fewer, dilation and closing.
            収縮、``self.area_min_connecting`` 画素以下の成分の除去、膨張、
            クロージングの後の真偽値マスク。
        """
        out_binary_image = binary_image.copy()
        # Pixels outside the image count as fiber (border_value=1), so the
        # erosion does not eat into a component from the scan border: a fiber
        # cut by the border is thinned only where it has real background.
        # 画像の外の画素を繊維とみなす（border_value=1）。走査の縁から成分を
        # 削らないためで、縁で切れた繊維は、実際に背景と接する側だけが削られる。
        out_binary_image = binary_erosion(
            out_binary_image, structure=_CROSS_FOOTPRINT, border_value=1
        )
        n_labels, label_image, stats, centers = cv2.connectedComponentsWithStats(
            np.uint8(out_binary_image), 8
        )
        # `connectedComponentsWithStats` numbers labels 0..n_labels-1 with 0 as
        # the background, so the real components are 1..n_labels-1.
        # ラベルは 0..n_labels-1 で 0 が背景のため、実成分は 1..n_labels-1 で
        # ある。
        for i in range(1, n_labels):
            *_, area = stats[i]
            if area <= self.area_min_connecting:
                out_binary_image[label_image == i] = 0
        out_binary_image = binary_dilation(out_binary_image, structure=_CROSS_FOOTPRINT)
        out_binary_image = closing(out_binary_image).astype(bool)
        return out_binary_image

    def remove_low_component(
        self,
        height_image: np.ndarray,
        binary_image: np.ndarray,
    ) -> np.ndarray:
        """
        Remove components whose maximum height is below `low_threshold`.
        最大高さが `low_threshold` 未満の成分を除去する。

        Parameters
        ----------
        height_image
            Calibrated AFM height map used to measure each component maximum.
            各成分の最大値を測定するための補正済み AFM 高さマップ。
        binary_image
            Binary component mask to filter.
            フィルタリング対象の二値成分マスク。

        Returns
        -------
        ndarray
            Binary mask with low-height components removed.
            高さの低い成分を除去した二値マスク。
        """
        out_binary_image = binary_image.copy()
        n_labels, label_image, data, centers = cv2.connectedComponentsWithStats(
            np.uint8(out_binary_image), 8
        )
        if n_labels <= 1:
            return out_binary_image
    
        labels = np.arange(1, n_labels)
        max_heights = ndi_maximum(height_image, labels=label_image, index=labels)
        low_labels = labels[np.asarray(max_heights) < self.low_threshold]
        if low_labels.size > 0:
            out_binary_image[np.isin(label_image, low_labels)] = 0
        return out_binary_image
