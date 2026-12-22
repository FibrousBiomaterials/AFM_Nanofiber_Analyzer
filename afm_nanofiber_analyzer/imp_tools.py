"""
Skeleton morphology and fiber measurement helpers for AFM nanofiber images.
AFM ナノファイバー画像のスケルトン形態処理と繊維計測用ヘルパー。

Provides branch/end-point detection, skeleton cleanup, ordered tracing, and
per-axis path-distance conversion used by the preprocessing and measurement
layers.
前処理層と計測層で使う分岐点・端点検出、スケルトン整理、順序付き追跡、
軸別の経路距離換算を提供する。
"""

from typing import Optional, Union

import cv2
import numpy as np
from numpy.typing import NDArray


# ---------------------------------------------------------------------------
# Hit-or-miss pattern matching (OpenCV MORPH_HITMISS).
# ヒットオアミス・パターンマッチング（OpenCV MORPH_HITMISS）。
#
# Patterns are written with 0 = background, 1 = foreground, 2 = wildcard and
# converted once to the OpenCV convention (-1 = background, 1 = foreground,
# 0 = wildcard).
# パターンは 0=背景, 1=前景, 2=ワイルドカードで記述し、OpenCV 表記
# （-1=背景, 1=前景, 0=ワイルドカード）へ一度だけ変換する。
# ---------------------------------------------------------------------------

def _to_cv2_hitmiss_kernel(arr: np.ndarray) -> np.ndarray:
    """
    Convert a 0/1/2-encoded hit-or-miss kernel to the OpenCV convention.
    0/1/2 符号化の hit-or-miss カーネルを OpenCV 表記へ変換する。

    Parameters
    ----------
    arr
        Kernel with 1 = skeleton pixel, 0 = background, 2 = either.
        1 = 骨格画素、0 = 背景、2 = どちらでもよい、で書いたカーネル。

    Returns
    -------
    ndarray
        int8 kernel with 1 = foreground, -1 = background, 0 = either, as
        ``cv2.MORPH_HITMISS`` expects.
        ``cv2.MORPH_HITMISS`` が受け取る形（1 = 前景、-1 = 背景、0 = どちらでも
        よい）の int8 カーネル。
    """
    return np.where(arr == 2, 0, np.where(arr == 0, -1, 1)).astype(np.int8)


def _build_branch_patterns() -> list:
    """
    Build the branch-point kernels.
    分岐点のカーネルを作る。

    They are four rotations of the Y- and T-shaped patterns, plus the X-shaped
    and square ones.
    Y 字形と T 字形のパターンをそれぞれ 4 方向に回したものと、X 字形と正方形の
    パターンである。

    Returns
    -------
    list of ndarray
        OpenCV hit-or-miss kernels (`_to_cv2_hitmiss_kernel`).
        OpenCV の hit-or-miss カーネル（`_to_cv2_hitmiss_kernel`）。
    """
    vh_xbranch = np.array([[0, 1, 0], [1, 1, 1], [0, 1, 0]])
    diagonal_xbranch = np.array([[1, 0, 1], [0, 1, 0], [1, 0, 1]])
    vh_ybranch = np.array([[1, 0, 1], [0, 1, 0], [2, 1, 2]])
    # diagonal_ybranch is intentionally permissive (4 wildcard cells) so it
    # catches diagonally oriented Y-junctions the axis-aligned kernels miss.
    # Whether the wildcards flag pixels that are not junctions is checked on the
    # bundled scans in docs/validation.md §3.6.
    # diagonal_ybranch はワイルドカード 4 セルで意図的に緩く、軸平行カーネルが
    # 取りこぼす斜め方向の Y 分岐を拾う。ワイルドカードが分岐でない画素を拾うか
    # どうかは、同梱スキャンで docs/validation.ja.md §3.6 に確かめてある。
    diagonal_ybranch = np.array([[0, 1, 2], [1, 1, 2], [2, 2, 1]])
    vh_tbranch = np.array([[0, 0, 0], [1, 1, 1], [0, 1, 0]])
    diagonal_tbranch = np.array([[1, 0, 1], [0, 1, 0], [1, 0, 0]])
    square_branch = np.array([[2, 2, 2], [1, 1, 2], [1, 1, 2]])
    patterns = []
    for rot_time in range(4):
        for branch_pattern in [vh_ybranch, diagonal_ybranch, vh_tbranch, diagonal_tbranch]:
            patterns.append(_to_cv2_hitmiss_kernel(np.rot90(branch_pattern, k=rot_time)))
    for branch_pattern in [vh_xbranch, diagonal_xbranch, square_branch]:
        patterns.append(_to_cv2_hitmiss_kernel(branch_pattern))
    return patterns


def _build_end_patterns() -> list:
    """
    Build the endpoint kernels.
    端点のカーネルを作る。

    They are four rotations of each end pattern, plus the isolated pixel.
    各端点パターンを 4 方向に回したものと、孤立画素のパターンである。

    Returns
    -------
    list of ndarray
        OpenCV hit-or-miss kernels (`_to_cv2_hitmiss_kernel`).
        OpenCV の hit-or-miss カーネル（`_to_cv2_hitmiss_kernel`）。
    """
    endpoint1 = np.array([[0, 0, 0], [0, 1, 0], [2, 1, 2]])
    endpoint2 = np.array([[0, 0, 0], [0, 1, 0], [0, 0, 1]])
    endpoint_single = np.array([[0, 0, 0], [0, 1, 0], [0, 0, 0]])
    patterns = []
    for rot_time in range(4):
        for end_pattern in [endpoint1, endpoint2]:
            patterns.append(_to_cv2_hitmiss_kernel(np.rot90(end_pattern, k=rot_time)))
    patterns.append(_to_cv2_hitmiss_kernel(endpoint_single))
    return patterns


# Precompute kernels once at import time; endPoints is called per fiber.
# カーネルは import 時に一度だけ計算する（endPoints はファイバーごとに呼ばれる）。
_BRANCH_PATTERNS = _build_branch_patterns()
_END_PATTERNS = _build_end_patterns()


def _hitmiss_table(patterns: list) -> NDArray[np.uint8]:
    """
    Tabulate the union of hit-or-miss responses over every 3x3 neighbourhood.
    3x3 近傍のすべての並びについて、hit-or-miss 応答の論理和を表にする。

    Entry ``code`` is the response for the neighbourhood whose cell
    ``(r, c)`` is a skeleton pixel when bit ``3 * r + c`` of ``code`` is set,
    the numbering `_hitmiss_union` reads an image with. OpenCV fills the table
    itself: the 512 neighbourhoods are drawn side by side, each in a cell four
    columns wide. A 3x3 kernel centred on the middle pixel of a neighbourhood
    covers that neighbourhood only, so each entry is what
    ``cv2.morphologyEx`` returns for that neighbourhood.
    表の ``code`` 番目は、``code`` のビット ``3 * r + c`` が立っているときにマス
    ``(r, c)`` が骨格画素であるような近傍に対する応答で、`_hitmiss_union` が画像を
    読むときの番号付けと同じである。表は OpenCV 自身が埋める。512 通りの近傍を、
    それぞれ幅 4 列の枠に入れて横に並べる。近傍の中央の画素に中心を置いた 3x3 の
    カーネルはその近傍だけを覆うので、各要素はその近傍に対して
    ``cv2.morphologyEx`` が返す値そのものになる。

    Parameters
    ----------
    patterns
        OpenCV hit-or-miss kernels.
        OpenCV の hit-or-miss カーネル。

    Returns
    -------
    ndarray
        uint8 array of 512 entries, 1 where any kernel matches.
        いずれかのカーネルが一致する並びを 1 とする、512 要素の uint8 配列。
    """
    codes = np.arange(512)
    tiles = ((codes[:, None] >> np.arange(9)) & 1).astype(np.uint8).reshape(512, 3, 3)
    cells = np.zeros((5, 512, 4), dtype=np.uint8)
    cells[1:4, :, :3] = tiles.transpose(1, 0, 2)
    canvas = np.pad(cells.reshape(5, 512 * 4), ((0, 0), (1, 0)))
    hits = np.zeros_like(canvas)
    for p in patterns:
        hits |= cv2.morphologyEx(canvas, cv2.MORPH_HITMISS, p)
    return (hits[2, 2::4] > 0).astype(np.uint8)


# Tables already built, keyed by the kernels they were built from.
# 作成済みの表。作成元のカーネルをキーとする。
_HITMISS_TABLES: dict = {}

# Weight 2 ** (3 * r + c) on cell (r, c): correlating a 0/1 image with it gives
# each pixel the number of its neighbourhood in `_hitmiss_table`. The sums are
# integers below 512, which float32 holds exactly.
# マス (r, c) に重み 2 ** (3 * r + c)。0/1 画像との相関が、各画素に
# `_hitmiss_table` での近傍の番号を与える。和は 512 未満の整数で、float32 で正確に
# 表せる。
_NEIGHBOURHOOD_WEIGHTS = (1 << np.arange(9)).reshape(3, 3).astype(np.float32)


def _hitmiss_union(skel: NDArray[np.uint8], patterns: list) -> NDArray[np.uint8]:
    """
    Union the OpenCV hit-or-miss responses of a skeleton against several kernels.
    複数カーネルに対するスケルトンの OpenCV hit-or-miss 応答を論理和で集約する。

    The one-pixel zero pad lets 3x3 kernels evaluate border skeleton pixels,
    and the matching crop restores the original shape. The result holds only
    values 0 and 1.
    1 画素ゼロパディングで境界画素にも 3x3 カーネルを適用し、対応するクロップで
    元の形状へ戻す。戻り値の値は 0 と 1 のみ。

    Parameters
    ----------
    skel
        Binary skeleton image.
        2 値の骨格画像。
    patterns
        OpenCV hit-or-miss kernels.
        OpenCV の hit-or-miss カーネル。

    Returns
    -------
    ndarray
        uint8 image, 1 where any kernel matches, shaped like `skel`.
        いずれかのカーネルが一致した画素を 1 とする uint8 画像（`skel` と同じ形）。

    Notes
    -----
    A pixel's response depends only on its 3x3 neighbourhood, so each pixel
    reads it from a table of the 512 possible neighbourhoods
    (`_hitmiss_table`) instead of the image being matched against every
    kernel. A pixel counts as a skeleton pixel when it is nonzero after the
    cast to uint8, as it does for ``cv2.morphologyEx``.
    画素の応答は 3x3 近傍だけで決まるため、画像をカーネルごとに照合する代わりに、
    ありうる 512 通りの近傍の表（`_hitmiss_table`）から各画素の応答を読む。
    uint8 へ変換した後に 0 でない画素を骨格画素とみなす点は ``cv2.morphologyEx`` と
    同じである。
    """
    key = tuple((p.shape, p.dtype.str, p.tobytes()) for p in patterns)
    table = _HITMISS_TABLES.get(key)
    if table is None:
        table = _HITMISS_TABLES[key] = _hitmiss_table(patterns)
    padded = np.pad(skel, pad_width=1, mode='constant', constant_values=0).astype(np.uint8)
    foreground = (padded != 0).astype(np.float32)
    codes = cv2.filter2D(foreground, -1, _NEIGHBOURHOOD_WEIGHTS)[1:-1, 1:-1]
    return np.ascontiguousarray(table[codes.astype(np.uint16)])


def branchedPoints(skel: NDArray[np.uint8]) -> NDArray[np.uint8]:
    """
    Detect branch points in a skeleton image by hit-or-miss templates.
    hit-or-miss テンプレートによりスケルトン画像内の分岐点を検出する。

    Parameters
    ----------
    skel
        Binary skeleton image. Nonzero pixels are treated as skeleton pixels.
        二値スケルトン画像。非ゼロ画素をスケルトン画素として扱う。

    Returns
    -------
    ndarray
        Binary image whose nonzero pixels mark detected branch points.
        検出された分岐点を非ゼロ画素で示す二値画像。

    Notes
    -----
    The templates are written with ``2`` as the wildcard value and converted
    once to OpenCV hit-or-miss kernels in `_build_branch_patterns`. Pixels
    matched by more than one template are still reported as 1 because the
    per-template responses are OR-combined.
    テンプレートは ``2`` をワイルドカード値として記述し、`_build_branch_patterns`
    で OpenCV の hit-or-miss カーネルへ一度だけ変換する。複数テンプレートに一致
    した画素も、応答を論理和で結合するため 1 として返る。

    Examples
    --------
    Two lines crossing at row 3, column 3 meet at one branch point:

    >>> import numpy as np
    >>> from afm_nanofiber_analyzer.imp_tools import branchedPoints
    >>> skel = np.zeros((7, 7), dtype=np.uint8)
    >>> skel[3, :] = 1
    >>> skel[:, 3] = 1
    >>> np.argwhere(branchedPoints(skel)).tolist()
    [[3, 3]]
    """
    return _hitmiss_union(skel, _BRANCH_PATTERNS)


def endPoints(skel: NDArray[np.uint8]) -> NDArray[np.uint8]:
    """
    Detect end points in a skeleton image by hit-or-miss templates.
    hit-or-miss テンプレートによりスケルトン画像内の端点を検出する。

    Parameters
    ----------
    skel
        Binary skeleton image. Nonzero pixels are treated as skeleton pixels.
        二値スケルトン画像。非ゼロ画素をスケルトン画素として扱う。

    Returns
    -------
    ndarray
        Binary image whose nonzero pixels mark detected end points.
        検出された端点を非ゼロ画素で示す二値画像。

    Examples
    --------
    The same crossing has four ends, one per arm (``(row, column)``):

    >>> import numpy as np
    >>> from afm_nanofiber_analyzer.imp_tools import endPoints
    >>> skel = np.zeros((7, 7), dtype=np.uint8)
    >>> skel[3, :] = 1
    >>> skel[:, 3] = 1
    >>> np.argwhere(endPoints(skel)).tolist()
    [[0, 3], [3, 0], [3, 6], [6, 3]]
    """
    return _hitmiss_union(skel, _END_PATTERNS)


def remove_bp(
    img: NDArray[np.uint8],
    remove_size: int = 1,
    min_area: int = 10,
) -> NDArray[np.uint8]:
    """
    Remove branch-point neighborhoods and optionally discard small components.
    分岐点周辺を除去し、必要に応じて小さな連結成分を捨てる。

    Parameters
    ----------
    img
        Binary skeleton image from which branch neighborhoods are removed.
        分岐点周辺を除去する対象の二値スケルトン画像。
    remove_size
        Half-width of the square neighborhood removed around each branch point.
        各分岐点の周囲から除去する正方形近傍の半幅。
    min_area
        Minimum connected-component area retained after branch removal. Set to
        ``0`` to skip area filtering.
        分岐点除去後に保持する連結成分の最小面積。``0`` の場合は面積フィルタを行わない。

    Returns
    -------
    ndarray
        Skeleton image after branch-neighborhood and small-component removal.
        分岐点周辺と小成分を除去した後のスケルトン画像。

    Examples
    --------
    Clearing the 3x3 neighbourhood of the crossing leaves four separate
    two-pixel arms, which an area filter of 3 then removes:

    >>> import numpy as np
    >>> from afm_nanofiber_analyzer.imp_tools import remove_bp
    >>> skel = np.zeros((7, 7), dtype=np.uint8)
    >>> skel[3, :] = 1
    >>> skel[:, 3] = 1
    >>> remove_bp(skel, remove_size=1, min_area=0)
    array([[0, 0, 0, 1, 0, 0, 0],
           [0, 0, 0, 1, 0, 0, 0],
           [0, 0, 0, 0, 0, 0, 0],
           [1, 1, 0, 0, 0, 1, 1],
           [0, 0, 0, 0, 0, 0, 0],
           [0, 0, 0, 1, 0, 0, 0],
           [0, 0, 0, 1, 0, 0, 0]], dtype=uint8)
    >>> int(remove_bp(skel, remove_size=1, min_area=3).sum())
    0
    """
    imgcopy = img.copy()
    bp = branchedPoints(imgcopy)
    bp_coor = np.where(bp)
    for bp_x, bp_y in zip(bp_coor[0], bp_coor[1]):
        # Clamp the low edge at 0: a branch point on the first row or column
        # gives a negative slice start, which NumPy reads as an index from the
        # far end, so the assignment covers nothing and the junction survives.
        # `tracking` then sees a component with more than two endpoints and
        # `FiberTrackingImage` drops that fiber entirely.
        # 下端を 0 で丸める。先頭行・先頭列にある分岐点はスライス開始が負になり、
        # NumPy はこれを末尾からの位置と解釈するため、代入は何も覆わず分岐が
        # 残る。すると `tracking` は端点が 3 つ以上の連結成分を見ることになり、
        # `FiberTrackingImage` はそのファイバーを丸ごと捨ててしまう。
        imgcopy[
        max(int(bp_x) - remove_size, 0): bp_x + remove_size + 1,
        max(int(bp_y) - remove_size, 0): bp_y + remove_size + 1,
        ] = 0

    if min_area != 0:
        tmp_nlabels, tmp_label_image = cv2.connectedComponents(np.uint8(imgcopy))
        sizes = np.bincount(tmp_label_image.ravel())
        small_mask = sizes < min_area
        small_mask[0] = False  # Do not remove the background label.
        imgcopy[small_mask[tmp_label_image]] = 0
    return imgcopy


def remove_Lcorner(skeleton_image: NDArray[np.uint8]) -> NDArray[np.uint8]:
    """
    Remove two-pixel L-corner artifacts from a skeleton image.
    スケルトン画像から 2 画素の L 字コーナーアーティファクトを除去する。

    Parameters
    ----------
    skeleton_image
        Binary skeleton image to clean.
        クリーニング対象の二値スケルトン画像。

    Returns
    -------
    ndarray
        Skeleton image with detected L-corner pixels removed.
        検出された L 字コーナー画素を除去したスケルトン画像。

    Examples
    --------
    The corner pixel of a right-angle step is removed, leaving a diagonal
    step in its place:

    >>> import numpy as np
    >>> from afm_nanofiber_analyzer.imp_tools import remove_Lcorner
    >>> skel = np.zeros((5, 5), dtype=np.uint8)
    >>> skel[1, 1] = skel[1, 2] = skel[2, 2] = skel[3, 2] = 1
    >>> remove_Lcorner(skel)
    array([[0, 0, 0, 0, 0],
           [0, 1, 0, 0, 0],
           [0, 0, 1, 0, 0],
           [0, 0, 1, 0, 0],
           [0, 0, 0, 0, 0]], dtype=uint8)
    """
    imgcopy = skeleton_image.copy()
    imgcopy = np.pad(imgcopy, pad_width=1, mode='constant', constant_values=0)

    # Hit-or-miss patterns identify small L-shaped corner artifacts.
    corner = np.array([[0, 1, 0],
                       [1, 1, 0],
                       [0, 0, 0]])
    corner2 = np.array([[0, 1, 0],
                        [0, 1, 1],
                        [0, 0, 0]])
    corner3 = np.array([[0, 0, 0],
                        [1, 1, 0],
                        [0, 1, 0]])
    corner4 = np.array([[0, 0, 0],
                        [0, 1, 1],
                        [0, 1, 0]])

    # cv2.MORPH_HITMISS needs uint8 input; the corner kernels have no wildcard,
    # so the 0/1/2 -> OpenCV conversion is a plain 0->-1 / 1->1 remap. Each
    # response is normalized to 0/1 before summing so ``imgcopy - hits`` removes
    # exactly the pixels matched as L-shaped corners.
    # cv2.MORPH_HITMISS は uint8 入力を要する。コーナーカーネルはワイルドカード
    # を持たないため、0/1/2→OpenCV 変換は単純な 0→-1 / 1→1 の置換になる。
    # 各応答を 0/1 に正規化してから加算し、``imgcopy - hits`` が L 字コーナーとして
    # 一致した画素だけを取り除くようにする。
    src = imgcopy.astype(np.uint8)
    hits = np.zeros_like(imgcopy, dtype=np.uint8)
    for corner_pattern in [corner, corner2, corner3, corner4]:
        h = cv2.morphologyEx(src, cv2.MORPH_HITMISS, _to_cv2_hitmiss_kernel(corner_pattern))
        hits += np.where(h > 0, 1, 0).astype(np.uint8)

    Lremoved_img = imgcopy - hits
    return Lremoved_img[1:-1, 1:-1].copy()




def tracking(skeleton_image: NDArray[np.uint8]) -> tuple[NDArray, NDArray]:
    """
    Trace a single skeleton line from one end point to the other.
    1 本のスケルトン線を一方の端点からもう一方の端点まで追跡する。

    Parameters
    ----------
    skeleton_image
        Binary skeleton image containing one traceable fiber segment.
        追跡可能な 1 本の繊維セグメントを含む二値スケルトン画像。

    Returns
    -------
    tuple of ndarray
        ``(xtrack, ytrack)`` coordinate arrays in tracing order.
        追跡順の ``(xtrack, ytrack)`` 座標配列。

    Raises
    ------
    ValueError
        If the skeleton does not have exactly two end points, as a branched or
        closed component does.

    Notes
    -----
    If multiple next pixels are available, the first candidate returned by
    ``np.where`` is used. This function assumes branch points were removed
    before tracing.
    複数の次候補画素がある場合は ``np.where`` が返す最初の候補を使う。
    この関数は追跡前に分岐点が除去されていることを前提とする。

    Examples
    --------
    >>> import numpy as np
    >>> from afm_nanofiber_analyzer.imp_tools import tracking
    >>> skel = np.zeros((4, 6), dtype=np.uint8)
    >>> skel[1, 1:5] = 1
    >>> skel[2, 5] = 1
    >>> xtrack, ytrack = tracking(skel)
    >>> xtrack.tolist(), ytrack.tolist()
    ([1, 2, 3, 4, 5], [1, 1, 1, 1, 2])
    """
    if np.array_equal(skeleton_image, np.array([[1]])):
        return (np.array([0]), np.array([0]))
    imgcopy = skeleton_image.copy()
    imgcopy = np.pad(imgcopy, pad_width=1, mode='constant', constant_values=0)

    ep = endPoints(imgcopy)
    ep_y, ep_x = np.where(ep)
    if len(ep_y) != 2:
        raise ValueError(
            "tracking requires exactly 2 endpoints; "
            f"detected {len(ep_y)} endpoint(s)"
        )
    ep_y_start, ep_y_end = ep_y
    ep_x_start, ep_x_end = ep_x

    ytrack = [ep_y_start]
    xtrack = [ep_x_start]

    y = ep_y_start
    x = ep_x_start
    for i in range(np.sum(imgcopy)):
        imgcopy[y, x] = 0
        window = imgcopy[y - 1: y + 2, x - 1: x + 2]
        direction_y, direction_x = np.where(window != 0)
        if len(direction_y) == 0:
            # Stop defensively if no next pixel exists, although this is not expected.
            break
        dy = int(direction_y[0]) - 1
        dx = int(direction_x[0]) - 1
        y += dy
        x += dx
        xtrack.append(x)
        ytrack.append(y)
        if x == ep_x_end and y == ep_y_end:
            break

    xtrack = np.asarray(xtrack) - 1  # subtract 1 to compensate for the padding
    ytrack = np.asarray(ytrack) - 1
    return xtrack, ytrack



# Corrected chain-code step weights for digital curve length estimation.
# Summing naive weights (1 for orthogonal, sqrt(2) for diagonal steps) along
# an 8-connected pixel chain overestimates the length of a straight line at
# angle t (0-45 deg) by the factor cos(t) + (sqrt(2) - 1) sin(t): 1.082 at
# 22.5 deg and 1.055 averaged over orientations (computed from that factor).
# Kulpa (1977) multiplies the naive length by pi / (8 (sqrt(2) - 1)) = 0.948,
# a factor compensating that excess on average for uniformly distributed
# slopes, which gives 0.948 per orthogonal step and 0.948 * sqrt(2) = 1.3407
# per diagonal step. The diagonal weight used here, 1.340, is instead
# 0.948 + 0.392, the coefficients Vossepoel & Smeulders (1982, Table 3) list
# for 8-connectivity without a corner term.
# デジタル曲線長推定のための補正済みチェーンコード重み。8 連結画素チェーンを
# 素朴な重み (直交 1、斜め sqrt(2)) で積算すると、角度 t (0〜45 度) の直線の
# 長さを cos(t) + (sqrt(2) - 1) sin(t) 倍に過大評価する。この倍率は 22.5 度で
# 1.082、方位で平均すると 1.055 である (この式から計算した値)。Kulpa (1977) は
# 素朴な長さに pi / (8 (sqrt(2) - 1)) = 0.948 を掛ける。傾きが一様に分布する
# とき、この過大分を平均として補う係数であり、直交ステップ 0.948、斜めステップ
# 0.948 × sqrt(2) = 1.3407 になる。ここで使う斜めの重み 1.340 はこれとは別に、
# Vossepoel & Smeulders (1982, Table 3) が角の項なしの 8 連結について挙げる
# 係数の和 0.948 + 0.392 である。
_CHAIN_STEP_ORTHOGONAL = 0.948
_CHAIN_STEP_DIAGONAL = 1.340


def convert_track_to_distance(xtrack: np.ndarray,
                              ytrack: np.ndarray,
                              pixel_step_size: Union[int, float],
                              y_pixel_step_size: Optional[Union[int, float]] = None,
                              ) -> np.ndarray:
    """
    Convert traced pixel coordinates to cumulative path distance.
    追跡された画素座標を累積経路距離に変換する。

    Parameters
    ----------
    xtrack
        X-coordinate (column index) array in tracing order.
        追跡順の X 座標（列インデックス）配列。
    ytrack
        Y-coordinate (row index) array in tracing order.
        追跡順の Y 座標（行インデックス）配列。
    pixel_step_size
        Physical size of one pixel along the X (column) axis.
        X（列）軸方向の 1 画素の物理サイズ。
    y_pixel_step_size
        Physical size of one pixel along the Y (row) axis. ``None`` reuses
        ``pixel_step_size``, i.e. an isotropic (square-pixel) scale.
        Y（行）軸方向の 1 画素の物理サイズ。``None`` のときは
        ``pixel_step_size`` を流用する（等方＝正方ピクセルのスケール）。

    Returns
    -------
    ndarray
        Cumulative path distance from the first traced pixel.
        追跡開始画素からの累積経路距離。

    Notes
    -----
    Each inter-pixel step starts from the Euclidean distance with per-axis
    pixel sizes, ``sqrt((dx * x_step)^2 + (dy * y_step)^2)``, so anisotropic
    scans (rectangular field of view or non-square pixel grids) are handled.
    画素間ステップは軸別のサンプリング間隔（nm/px）によるユークリッド距離
    ``sqrt((dx * x_step)^2 + (dy * y_step)^2)`` を基礎とするため、矩形視野や
    非正方ピクセル格子の異方性スキャンにも対応する。

    Each step is then rescaled by the corrected chain-code weight for its
    type: on a square grid, orthogonal steps count as
    ``0.948 * pixel_step_size`` and diagonal steps as
    ``1.340 * pixel_step_size``. The naive weights (1, ``sqrt(2)``)
    overestimate the length of a straight line by 8.2% at 22.5 deg and by 5.5%
    averaged over orientations (computed from the factor
    ``cos(t) + (sqrt(2) - 1) sin(t)``). The orthogonal weight is the factor
    Kulpa (1977) derives to remove that excess on average for uniformly
    distributed slopes; the diagonal weight is 0.948 + 0.392 from Vossepoel &
    Smeulders (1982, Table 3), where Kulpa's factor gives 0.948 * sqrt(2) =
    1.3407. The correction constants are
    derived for square grids; on anisotropic grids they are applied per step
    type as an approximation.
    各ステップはその種別に応じた補正済みチェーンコード重みで再スケールする。
    正方格子では直交ステップが ``0.948 * pixel_step_size``、斜めステップが
    ``1.340 * pixel_step_size`` になる。素朴な重み (1, ``sqrt(2)``) は直線の
    長さを 22.5 度で 8.2%、方位平均で 5.5% 過大評価する (倍率
    ``cos(t) + (sqrt(2) - 1) sin(t)`` から計算した値)。直交の重みは、傾きが一様に
    分布するときこの過大分を平均として取り除くよう Kulpa (1977) が導いた係数
    である。斜めの重みは Vossepoel & Smeulders (1982, Table 3) の
    0.948 + 0.392 であり、Kulpa の係数からは 0.948 × sqrt(2) = 1.3407 になる。
    補正定数は正方格子で導出された
    ものであり、異方性格子ではステップ種別ごとの近似として適用する。

    Examples
    --------
    One orthogonal step followed by two diagonal steps:

    >>> from afm_nanofiber_analyzer.imp_tools import convert_track_to_distance
    >>> convert_track_to_distance(np.array([0, 1, 2, 3]), np.array([0, 0, 1, 2]), 1.0)
    array([0.   , 0.948, 2.288, 3.628])
    """
    x_step = pixel_step_size
    y_step = pixel_step_size if y_pixel_step_size is None else y_pixel_step_size
    xmove = xtrack - np.roll(xtrack, 1)
    ymove = ytrack - np.roll(ytrack, 1)
    xmove = np.delete(xmove, 0)
    ymove = np.delete(ymove, 0)
    steps = np.sqrt((xmove * x_step) ** 2 + (ymove * y_step) ** 2)
    # Rescale each step by its chain-code correction: on a square grid this
    # gives 0.948 * step for orthogonal moves and 1.340 * step for diagonal
    # moves (1.340 = 0.948 + 0.392, not 0.948 * sqrt(2) = 1.3407; see the
    # note above `_CHAIN_STEP_ORTHOGONAL`), removing the known systematic
    # overestimation of naive 8-connected path length.
    # 各ステップをチェーンコード補正で再スケールする。正方格子では直交移動が
    # 0.948 倍、斜め移動が 1.340 倍 (1.340 = 0.948 + 0.392 であり、
    # 0.948 × sqrt(2) = 1.3407 ではない。`_CHAIN_STEP_ORTHOGONAL` の上の説明を参照)
    # になり、素朴な 8 連結経路長の既知の系統的過大評価を除去する。
    diagonal = (xmove != 0) & (ymove != 0)
    steps = steps * np.where(
        diagonal, _CHAIN_STEP_DIAGONAL / np.sqrt(2.0), _CHAIN_STEP_ORTHOGONAL
    )
    horizon = np.empty(len(steps) + 1)
    horizon[0] = 0.0
    horizon[1:] = np.cumsum(steps)
    return horizon
