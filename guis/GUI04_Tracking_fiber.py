# -*- coding: utf-8 -*-
"""
Interactive fiber tracking GUI for AFM datasets exported by GUI01.
GUI01 が出力した AFM データセットを対話的に追跡する GUI。

Loads ``.b2z`` bundle files produced by GUI01, rebuilds
``FiberTrackingImage`` objects, and lets users inspect individual nanofibers,
height profiles, and summary statistics.
GUI01 が生成した ``.b2z`` バンドルファイルを読み込み、``FiberTrackingImage``
を再構築して、ナノファイバーの個別追跡・高さプロファイル・統計情報を
対話的に確認する。

The curation is saved beside the bundle by the save button, which writes
``<stem>_excluded.json`` (manual exclusions) and ``<stem>_connect.json``
(fiber connections) together. Through file dialogs the user also saves the
per-fiber table as CSV, which GUI03 can read, the height profiles as CSV (one
row per point along a fiber), the overview, detail, and profile figures, and
the log.
キュレーションは保存ボタンでバンドルの隣に保存し、``<stem>_excluded.json``
（手動除外）と ``<stem>_connect.json``（ファイバー連結）を同時に書き出す。
ファイルダイアログからは、GUI03 が読めるファイバー単位の表 (CSV)、高さ
プロファイルの CSV（ファイバーに沿った点ごとに 1 行）、全体像・個別表示・
プロファイルの図、ログも保存できる。

Notes
-----
Each analyzed dataset is represented by one ``*.b2z`` file in the GUI01 output
folder. The bundle must contain the keys in
`afm_nanofiber_analyzer.bundle_schema.TRACKING_BUNDLE_KEYS`; the optional ``up`` and ``ke``
are read when present.
GUI01 の出力フォルダ内では、1 解析対象につき 1 つの ``*.b2z`` ファイルを
使用する。バンドルには `afm_nanofiber_analyzer.bundle_schema.TRACKING_BUNDLE_KEYS` のキーが必要で、
任意キー ``up``・``ke`` があれば読む。
"""

# ===== Plugin metadata =====
# Main.py parses this dictionary with ast.literal_eval() for the launcher.
# Main.py は ast.literal_eval() でこの辞書を読み取り、ランチャー画面に表示する。
# Values must remain plain string literals; do not wrap them with gettext _().
# 値は literal_eval 対象のため文字列リテラルのまま（gettext の _() は付けない）。
PLUGIN_INFO = {
    "name": "Fiber Tracker",
    "description": (
        "Image Preprocessor で生成した解析済みファイルを読み込み、\n"
        "ナノファイバーを個別に追跡・表示します。\n"
        "\n"
        "・AFM全体像とファイバー一覧の対応表示\n"
        "・ファイバーごとの高さプロファイル（キンク位置・端点・中央値/最大値線）\n"
        "・統計値（高さ中央値・最大値・長さ・端点数・キンク数・キンク角度）\n"
        "・ファイバー連結（交差・分岐で分断された断片を1本のフィブリルへ再結合、自動探索と手動選択）\n"
        "・高さ範囲フィルター（各ファイバーから、高さが範囲内の区間を切り出す）\n"
        "・高さプロファイル、ファイバー拡大像、およびAFM全体像の PNG 出力\n"
        "・全ファイバーの統計値 CSV エクスポート\n"
        "・高さプロファイルのデータ（長さと高さ）の CSV エクスポート\n"
        "\n"
        "GUI01 が出力した .b2z ファイルを開いてください。"
        "GUI01 の「GUI04で開く」からも開けます。\n"
    )
}

# ===== Standard library =====
import os
import sys
import math
import traceback
import queue
import threading
from dataclasses import replace
from typing import Dict, List, NamedTuple, Optional, Sequence, Tuple

# ===== Numerical / scientific libraries =====
import numpy as np


# ===== GUI libraries =====
import tkinter as tk
from tkinter import ttk, filedialog, messagebox, simpledialog
from tkinter import font as tkfont

# ===== Plotting libraries =====
import matplotlib
matplotlib.use("TkAgg")
import matplotlib.pyplot as plt
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.patches import Patch
from matplotlib.spines import Spine
from matplotlib.widgets import RectangleSelector

# ===== Project libraries =====
# Import the afm_nanofiber_analyzer modules that provide the AFM image-processing core.
# afm_nanofiber_analyzer/ フォルダ内の各モジュールをインポートする。これらが AFM 画像処理の本体。
from afm_nanofiber_analyzer.centerline import (
    DEFAULT_CENTERLINE_METHOD, FALLBACK_WIDTH_PX, SKELETON_PIXEL_LINE,
    SKELETON_TRACK,
)
# The column explanations (`fiber_column_help`) quote these private constants
# so the numbers they state are the ones the computation uses.
# 列の説明（`fiber_column_help`）はこれらの非公開定数を引用し、述べる数値が計算で
# 使われる値と一致するようにする。
from afm_nanofiber_analyzer.centerline import (
    _JUNCTION_WIDTHS as _CENTERLINE_JUNCTION_WIDTHS,
    _MIN_CREST_AMPLITUDE_FRAC as _CENTERLINE_MIN_AMPLITUDE_FRAC,
)
from afm_nanofiber_analyzer.imp_tools import _CHAIN_STEP_DIAGONAL, _CHAIN_STEP_ORTHOGONAL
from afm_nanofiber_analyzer.fiber_tracking_image import FiberTrackingImage
from afm_nanofiber_analyzer.fiber import Fiber, skeleton_track
from afm_nanofiber_analyzer.fiber_connector import (
    ConnectParams, chain_for_manual_join, connection_candidates_by_index,
    filter_fibers_by_height, plan_from_auto_connect,
)
from afm_nanofiber_analyzer.blosc2_io import bundle_has_keys, load_bundle, load_bundle_meta, BUNDLE_EXT
from afm_nanofiber_analyzer.bundle_schema import BUNDLE_FORMAT_VERSION
from afm_nanofiber_analyzer.connect_selection import (
    CONNECT_SUFFIX, ChainMember, ConnectionPlan, connect_path_for,
    load_connect_plan, plan_from_chains, plan_state_key, plan_with_chain,
    plan_without_junctions, resolve_plan_chains, save_connect_plan,
    skeleton_digest,
)
from afm_nanofiber_analyzer.fiber_selection import (
    EXCLUSION_SUFFIX, constituent_anchors, exclusion_path_for, excluded_flags,
    fiber_anchor, fiber_track_pixels, load_exclusions, save_exclusions,
)
from afm_nanofiber_analyzer.kink_detector import END_MARGIN_WIDTHS, UNJUDGED_AT_BRIDGE
from afm_nanofiber_analyzer.measure import (
    CUT_END_EXCLUSION_WIDTHS,
    DEFAULT_CURVATURE_WINDOW_NM, TRACKING_BUNDLE_KEYS, compute_fiber_stats,
    FiberStats, MeasureResult,
    curate_fibers, fiber_kink_density, fiber_mean_curvature,
    height_sample_mask, isolated_fiber_flags, measure_bundle,
    read_scan_size_from_bundle, write_fiber_csv, write_profiles_csv,
)
from afm_nanofiber_analyzer.plugin_launch import call_when_shown
from afm_nanofiber_analyzer.translator import _, current_language
from afm_nanofiber_analyzer.ui_tools import (
    apply_window_size, setup_matplotlib_style, save_figure_with_dialog, ToolTip,
    HeadingToolTip,
    setup_ttk_theme, rewrite_entries, mark_entry_state, replace_log_tail,
    save_text_widget_log, create_scrolled_text, create_scrolled_treeview,
    drain_ui_queue, extent_scales_xy_and_unit,
    save_csv_with_dialog, scale_xy_um, refresh_entry_placeholder,
    bind_mousewheel_scroll, build_pan_zoom_toolbar,
    UnconfirmedEntryMixin, LogMixin, localized_combobox_width,
    PLOT_FS_DEFAULTS, UNIT_MICROMETER,
    DEFAULT_VMIN, DEFAULT_VMAX,
)

# ===== Constants =====

# Required keys used to identify analyzed GUI01 bundle files.
# GUI01 が出力するバンドル内に含まれるべきキー（存在チェックに使用）。
# A .b2z bundle is treated as analyzed data only when all keys are present.
# .b2z バンドル内にこれら全てが揃っていれば解析済みデータとして扱う。
# The key list is owned by afm_nanofiber_analyzer.bundle_schema and re-exported by afm_nanofiber_analyzer.measure so
# the CLI and this GUI stay in sync.
# キー一覧は afm_nanofiber_analyzer.bundle_schema が管理し、afm_nanofiber_analyzer.measure から再公開することで
# CLI と本 GUI の整合を保つ。
REQUIRED_BUNDLE_KEYS = TRACKING_BUNDLE_KEYS

DEFAULT_HEIGHT_YLIM:           float = 20.0
# The full image size is entered in micrometers and converted to nanometers internally.
# 画像全体のサイズはユーザー入力では µm 単位、内部計算では nm 単位で扱う。
# Match GUI01: entry values stay in micrometers, while tick labels can switch units.
# GUI01 と仕様を揃え、入力欄の単位は µm 固定で、軸目盛単位の表示だけ µm/nm を切り替える。
DEFAULT_IMAGE_SIZE_UM:         float = 2.0               # 画像全体のサイズ (µm)
# Margin in pixels drawn around the tracked bounding box in the enlarged view.
# The bounding box is tight, so both fiber ends touch the frame and one cannot
# tell whether tracking stopped at a real end point or at a crossing with a
# neighboring fiber; the margin brings that surrounding context into view.
# Display only: no measured value is derived from the padded crop.
# 個別表示の拡大像で、追跡した外接矩形の周囲に付ける余白（px）。外接矩形は
# 密着しているため両端が必ず枠に接し、追跡が本当の端点で終わったのか隣接
# ファイバーとの交差で切れたのかを判別できない。余白はその周辺状況を可視化
# する。表示専用であり、余白付き切り出しから計測値を算出することはない。
DEFAULT_FIBER_PAD_PX:          int   = 10
# Upper bound for the margin entry. A margin wide enough to swallow the fiber
# itself defeats the enlarged view, so the entry is capped rather than left open.
# 余白入力欄の上限。ファイバー自体が埋もれるほど広い余白は拡大表示の意味を
# 失わせるため、入力を無制限にせず上限を設ける。
MAX_FIBER_PAD_PX:              int   = 200
# Fiber analysis is always parallelized with ThreadPoolExecutor.
# ファイバー解析は常に ThreadPoolExecutor で並列化する。

# AFM overview display modes. Internal state keys (fixed English identifiers),
# selected by the mode radio buttons and read by the overview renderers.
# "height" keeps the afmhot image with per-fiber boxes; "fibers" scatters each
# fiber in its own color over the binarized silhouette.
# AFM 全体像の表示モード。モード選択ラジオが設定し全体像描画が参照する
# 内部状態キー（固定英語識別子）。"height" は afmhot 画像＋ファイバー枠、
# "fibers" は二値化シルエット上に各ファイバーを個別色で散布する。
OVERVIEW_MODE_HEIGHT = "height"
OVERVIEW_MODE_FIBERS = "fibers"

# Margin, in device pixels, added around each selection highlight's extent
# when only that region of the overview is redrawn
# (`App._paint_overview_highlights`), and around a fiber number's or spine's
# extent when testing whether it reaches that region. It covers half the
# widest highlight line and the anti-aliasing beyond the geometric extent.
# 全体像のその領域だけを描き直すとき（`App._paint_overview_highlights`）に、
# 各選択ハイライトの範囲の周りに足す余白（デバイス画素）。ファイバー番号や
# 枠線の範囲がその領域にかかるかを調べるときにも、それらの範囲の周りに足す。
# 最も太いハイライト線の半分と、幾何的な範囲の外に出るアンチエイリアスを覆う。
OVERLAY_REGION_PAD_PX = 8


# ===== Utility functions =====

def read_sidecar_snapshot(stem: str) -> Tuple[Optional[bytes], Optional[bytes]]:
    """
    Read the bytes of a dataset's two curation sidecars as they are on disk.
    データセットの 2 つのキュレーション用サイドカーを、ディスク上のままバイト列で読む。

    Parameters
    ----------
    stem
        Dataset path without the bundle extension.
        バンドル拡張子を除いたデータセットのパス。

    Returns
    -------
    tuple
        ``(exclusion, connection)`` file contents, ``None`` for a file that
        does not exist or cannot be read.
        ``(除外, 連結)`` ファイルの内容。存在しない、または読めないファイルは
        ``None``。

    Notes
    -----
    GUI01 opens a new GUI04 window each time its button is pressed, so two
    windows can hold the same bundle, and a save in one would silently
    replace the other's curation. The window compares this snapshot, taken
    when the sidecars were read, with the files just before it writes them.
    GUI01 はボタンを押すたびに新しい GUI04 ウインドウを開くため、2 つのウインドウ
    が同じバンドルを開くことがあり、一方の保存が他方のキュレーションを黙って置き
    換えてしまう。ウインドウはサイドカーを読んだ時点のこのスナップショットを、
    書き出す直前のファイルと比べる。
    """
    bundle_path = stem + BUNDLE_EXT
    contents = []
    for path in (exclusion_path_for(bundle_path), connect_path_for(bundle_path)):
        try:
            with open(path, "rb") as fh:
                contents.append(fh.read())
        except OSError:
            contents.append(None)
    return contents[0], contents[1]


def crop_with_margin(image: np.ndarray, bbox: tuple, pad: int) -> tuple:
    """
    Crop a fiber bounding box with a surrounding margin, clipped to the image.
    ファイバーの外接矩形を周囲余白付きで切り出す（画像端でクリップする）。

    Parameters
    ----------
    image
        Calibrated height image the fiber was tracked in.
        ファイバーを追跡した補正済み高さ画像。
    bbox
        Bounding box ``(x, y, width, height)`` in pixels, as stored in
        ``Fiber.data``.
        画素単位の外接矩形 ``(x, y, 幅, 高さ)``。``Fiber.data`` の保持形式。
    pad
        Requested margin in pixels on each side.
        各辺に付ける余白 (px)。

    Returns
    -------
    tuple
        ``(crop, off_x, off_y)``: the cropped image, and the bounding-box origin
        measured inside that crop.
        ``(切り出し画像, off_x, off_y)``。off_* は切り出し画像内での外接矩形の原点。

    Notes
    -----
    Near an image border the margin is clipped, so the applied margin is
    asymmetric and smaller than ``pad``. Overlays must be offset by the returned
    origin rather than by ``pad``; otherwise the centerline and kink markers
    drift off the fiber for every fiber that touches a border.
    画像端では余白がクリップされ、実際の余白は非対称かつ ``pad`` より小さくなる。
    重ね描きのオフセットには ``pad`` ではなく戻り値の原点を使う必要がある。
    さもないと画像端に接する全ファイバーで中心線・キンク点が像からずれる。
    """
    x, y, w, h = (int(v) for v in bbox[:4])
    img_h, img_w = image.shape[:2]
    pad = max(0, int(pad))
    x0 = max(0, x - pad)
    y0 = max(0, y - pad)
    x1 = min(img_w, x + w + pad)
    y1 = min(img_h, y + h + pad)
    return image[y0:y1, x0:x1], x - x0, y - y0


def blank_if_nan(value: float, fmt: str = "{0:.6g}") -> str:
    """
    Format a number for a table cell, leaving an undefined one blank.
    表セル用に数値を整形し、未定義の値は空欄にする。

    Parameters
    ----------
    value
        Number to format; NaN means the quantity could not be computed.
        整形する数値。NaN は計算できなかったことを意味する。
    fmt
        Format string applied to a finite value.
        有限値に適用する書式文字列。

    Returns
    -------
    str
        Formatted number, or an empty string.
        整形済みの数値、または空文字列。

    Notes
    -----
    An empty cell reads as "not measured", whereas "nan" looks like a fault
    and 0 would be taken for a measurement. A fiber shorter than the curvature
    window is legitimately unmeasurable, not broken.
    空欄は「未計測」として読まれるが、"nan" は不具合に見え、0 は計測値と取り違え
    られる。曲率窓より短いファイバーは、壊れているのではなく正当に計測不能である。
    """
    return "" if not np.isfinite(value) else fmt.format(value)


def table_row_values(result: MeasureResult) -> List[tuple]:
    """
    Precompute the per-fiber values the fiber table displays.
    ファイバー一覧が表示する、ファイバーごとの値を事前計算する。

    Parameters
    ----------
    result
        Measurement whose `fibers`, `stats`, and `image` pixel sizes are read.
        `fibers`・`stats` と `image` のサンプリング間隔（nm/px）を読み取る計測結果。

    Returns
    -------
    list of tuple
        ``(median_nm, max_nm, straightness, curvature, kink_density, p90_nm,
        width_nm, width_measured, reliable_fraction, unjudged_count,
        length_is_lower_bound)`` per fiber, aligned with ``result.fibers`` by
        index. The first five keep their positions because `_on_file_loaded`
        reads the curvature by index.
        ファイバーごとの ``(median_nm, max_nm, straightness, curvature,
        kink_density, p90_nm, width_nm, width_measured, reliable_fraction,
        unjudged_count, length_is_lower_bound)``。``result.fibers`` と
        インデックスで対応する。`_on_file_loaded` が曲率をインデックスで読むため、
        先頭 5 つの位置は変えない。

    Notes
    -----
    Called off the Tk main thread so a table rebuild never has to measure.
    Everything but the curvature comes from `result.stats`, which the
    measurement already computed with the pixel size.
    Tk メインスレッド外から呼び、テーブル再構築時に計測が走らないようにする。
    曲率以外は、計測時にサンプリング間隔（nm/px）付きで算出済みの `result.stats` から取る。
    """
    return _table_values(result.stats, result.fibers,
                         result.image.size_per_pixel,
                         result.image.y_size_per_pixel)


def length_is_lower_bound(stat: FiberStats) -> bool:
    """
    Report whether a fiber's measured length is only a lower bound.
    ファイバーの計測長が下限値にすぎないかを返す。

    Parameters
    ----------
    stat
        Per-fiber statistics row from `afm_nanofiber_analyzer.measure.compute_fiber_stats`.
        `afm_nanofiber_analyzer.measure.compute_fiber_stats` が返すファイバー単位の統計行。

    Returns
    -------
    bool
        True when the fiber reaches the frame or has an end that is a cut
        (a crossing, or a height-filter cut), so it continues past what was
        measured.
        枠に達している、または切断である端（交差、または高さフィルターによる
        切断）を持ち、計測した範囲の先へ続いている場合に True。
    """
    return bool(stat.touches_frame) or bool(stat.cut_end_count)


def unjudged_split(fiber: Fiber) -> Tuple[np.ndarray, np.ndarray]:
    """
    Split a fiber's unjudged bends by why they were not judged.
    ファイバーの判定しなかった折れを、判定しなかった理由で分ける。

    Parameters
    ----------
    fiber
        A traced fragment or a connected fibril.
        追跡した断片、または連結したフィブリル。

    Returns
    -------
    tuple of ndarray
        ``(near_end, at_bridge)`` line indices: bends within
        `END_MARGIN_WIDTHS` of an end, and bends whose window reaches a
        connector bridge when bridge bends are not judged.
        線の点のインデックス ``(near_end, at_bridge)``。端から
        `END_MARGIN_WIDTHS` 以内の折れと、継ぎ目の折れを判定しない設定で窓が
        連結器の橋渡し部にかかる折れ。
    """
    indices = np.asarray(getattr(fiber, "unjudged_indices", ()), dtype=np.intp)
    reasons = getattr(fiber, "unjudged_reasons", None)
    if reasons is None or len(reasons) != len(indices):
        return indices, np.zeros(0, dtype=np.intp)
    at_bridge = np.asarray(reasons) == UNJUDGED_AT_BRIDGE
    return indices[~at_bridge], indices[at_bridge]


def bridge_point_mask(fiber: Fiber) -> np.ndarray:
    """
    Mark the line points on or bounding a connector bridge.
    連結器の橋渡し部の点と、その両端の点に印を付ける。

    Parameters
    ----------
    fiber
        A traced fragment or a connected fibril.
        追跡した断片、または連結したフィブリル。

    Returns
    -------
    ndarray of bool
        One flag per line point: the points whose height the connector
        interpolated (`Fiber.height_measured` is ``False``) and the fragment
        point on either side, so the straight segment drawn across the gap is
        covered end to end. All ``False`` for a fiber with no bridge.
        線の点ごとのフラグ。連結器が高さを補間した点（`Fiber.height_measured` が
        ``False``）と、その両側の断片の点。これにより隙間に引いた直線の全体を
        覆う。橋渡し部の無いファイバーではすべて ``False``。
    """
    n = len(fiber.xtrack)
    measured = getattr(fiber, "height_measured", None)
    if measured is None or len(measured) != n:
        return np.zeros(n, dtype=bool)
    bridge = ~np.asarray(measured, dtype=bool)
    return (bridge
            | np.roll(bridge, 1) & (np.arange(n) > 0)
            | np.roll(bridge, -1) & (np.arange(n) < n - 1))


def _table_values(stats, fibers, x_spp, y_spp) -> List[tuple]:
    """
    Pair each fiber's statistics row with its curvature, in table order.
    各ファイバーの統計行に曲率を添えて、表の順に並べる。
    """
    return [
        (s.height_median_nm, s.height_max_nm, s.straightness,
         fiber_mean_curvature(
             f, x_spp, y_spp, window_nm=DEFAULT_CURVATURE_WINDOW_NM,
         ),
         fiber_kink_density(s),
         s.height_p90_nm, s.width_nm, s.width_measured,
         s.line_reliable_fraction, s.unjudged_count,
         length_is_lower_bound(s))
        for s, f in zip(stats, fibers)
    ]


def exclusion_state_key(records: Sequence[dict]) -> tuple:
    """
    Reduce an exclusion set to what distinguishes it from another one.
    除外集合を、他の集合と区別される内容だけに還元する。

    Parameters
    ----------
    records
        Exclusion records with ``x`` / ``y`` and an optional ``note``.
        ``x`` / ``y``（および任意の ``note``）を持つ除外レコード列。

    Returns
    -------
    tuple
        Comparable key; two sets with the same key exclude the same fibers.
        比較可能なキー。同じキーの 2 つの集合は同じファイバーを除外する。

    Notes
    -----
    Sorted, so the order the records happen to sit in does not count as a
    difference: an anchor excludes a fiber whose track passes through it, so
    re-excluding the same fibers in another order leaves the measured
    population identical and there is nothing to write.
    ソートするため、レコードの並び順の違いは差分として扱わない。アンカーは
    「その点を通るファイバー」を除外するものであり、同じファイバーを別の順序で
    除外し直しても計測対象は変わらず、書き出すものは何も無い。

    The values are coerced the way `fiber_selection.save_exclusions` writes
    them, so a set built in memory compares equal to the same set read back.
    値は `fiber_selection.save_exclusions` が書き出すときと同じ型へ揃える。
    メモリ上で作った集合と、それを読み戻した集合が等しく比較されるためである。
    """
    return tuple(sorted(
        (int(r["x"]), int(r["y"]), str(r.get("note", "")))
        for r in records
    ))


class ColumnHelp(NamedTuple):
    """
    Explanation of one fiber-table column shown inside GUI04.
    GUI04 内に表示する、ファイバー一覧の 1 列の説明。

    Attributes
    ----------
    meaning
        What the value is, with its unit.
        値が何を表すか（単位を含む）。
    method
        How the value is computed, or an empty string for a column that has
        no formula (a row position, a count, or a summary statistic).
        値の計算方法。計算式を持たない列（行位置・数・要約統計量）では空文字列。
    formula
        The computation as a formula, or an empty string. Fixed notation,
        not translated.
        計算を式で表したもの。無ければ空文字列。表記は固定で翻訳しない。
    blank
        When the cell is left blank, or an empty string if it never is.
        セルが空欄になる条件。空欄にならない列では空文字列。
    section
        Subsection of ``docs/gui04_measurements.md`` that explains the
        computation with its code.
        計算方法をコード付きで説明している ``docs/gui04_measurements.md`` の小節。
    """

    meaning: str
    method: str
    formula: str
    blank: str
    section: str


def fiber_column_help() -> Dict[str, ColumnHelp]:
    """
    Return the in-GUI explanation of every fiber-table column.
    ファイバー一覧の各列について、GUI 内に表示する説明を返す。

    Returns
    -------
    dict of str to ColumnHelp
        Explanation keyed by the column identifier `App._build_fiber_table`
        uses; the heading tooltips and `ColumnHelpWindow` both read it.
        `App._build_fiber_table` の列識別子をキーとする説明。見出しのツール
        チップと `ColumnHelpWindow` の両方がこれを読む。

    Notes
    -----
    Each entry says what a value is and when the cell is blank, in plain
    words. Only a value computed by a formula also carries its computation;
    a count, a row position, or a summary statistic is described in its
    meaning alone. ``docs/gui04_measurements.md`` §3 carries the full
    derivation with the code it quotes. Every number in the text is read from
    the constant the computation uses, so changing a constant changes the
    explanation with it. Built on call rather than at import so every string
    goes through the active translation.
    各項目は、値が何か・いつ空欄になるかを平易に述べる。計算式で求める値だけに
    計算方法を添え、数・行位置・要約統計量は意味の説明だけにする。導出の全体は
    コードを引用した ``docs/gui04_measurements.md`` §3 にある。本文中の数値は
    すべて計算が使う定数から読むため、定数を変えれば説明も一緒に変わる。すべての
    文字列が有効な翻訳を通るよう、import 時ではなく呼び出し時に組み立てる。
    """
    um = UNIT_MICROMETER
    window = f"{DEFAULT_CURVATURE_WINDOW_NM:g}"
    half_window = f"{DEFAULT_CURVATURE_WINDOW_NM / 2:g}"
    margin = f"{END_MARGIN_WIDTHS:g}"
    # Symbols shared by the formulas: L contour length, p_x / p_y pixel sizes.
    # 式で共通の記号: L は輪郭長、p_x / p_y はサンプリング間隔（nm/px）。
    return {
        "#": ColumnHelp(
            _("いま表示している一覧での行番号です。連結を切り替えたり高さフィルターを"
              "掛けたりすると振り直されるので、ファイバーを固定で指す番号ではありません。"),
            "", "", "", "3.1"),
        "length (nm)": ColumnHelp(
            _("ファイバーに沿って測った長さ（輪郭長, nm）です。連結したファイバーでは、"
              "すき間をつなぐ直線部分も長さに含めます。値の前に「≥」が付いている"
              "ファイバーは、画像の枠に達しているか、交差や高さフィルターで切れた端を"
              "持っていて、測った範囲の先へ続いています。その値は本当の長さの下限です。"),
            _("中心線の隣り合う点どうしの距離を、X・Y それぞれのサンプリング間隔（nm/px）で nm に直して"
              "足し合わせます（下の式）。ただし、中心線が画素を 1 つずつたどった列の場合"
              "（形式 1.0 のバンドルのスケルトントラックと {pixels} 方式）は、式の値を"
              "そのまま使わず、縦・横の 1 歩を {orthogonal:g} 画素、斜めの 1 歩を "
              "{diagonal:g} 画素として数えます。画素の列は本来のなめらかな線のまわりを"
              "階段状にたどるので、1 歩ごとの距離（縦・横は 1 画素、斜めは √2 画素）を"
              "そのまま足すと、長さが最大で約 8 %、向きをならしても約 5.5 % 長く出て"
              "しまうためです。この重みはその伸びを平均的に打ち消します。小数の座標で"
              "置いた中心線には階段が無いので、式の値をそのまま使います。").format(
                  pixels=SKELETON_PIXEL_LINE,
                  orthogonal=_CHAIN_STEP_ORTHOGONAL,
                  diagonal=_CHAIN_STEP_DIAGONAL),
            "L = Σ √((Δx·p_x)² + (Δy·p_y)²)",
            "", "3.2"),
        "median (nm)": ColumnHelp(
            _("ファイバーの高さの中央値 (nm) です。高さには、中心線の各点で断面の"
              "いちばん高い所（頂点）の値を使います。連結でつないだ部分（測った値ではなく"
              "補間した値）と、交差で切れた端から {w:g} W 以内（交差した相手のファイバー"
              "のすそが重なる範囲）は除きます。").format(w=CUT_END_EXCLUSION_WIDTHS),
            "", "", _("ファイバー全体が除く範囲に入り、高さの値が 1 つも残らないとき。"),
            "3.3, 3.4"),
        "max (nm)": ColumnHelp(
            _("ファイバーの高さの最大値 (nm) です。{median} と同じ高さの値から求めます。"
              "ノイズや付着したごみが 1 点あるだけでも、大きく変わることがあります。").format(
                  median="median"),
            "", "", _("ファイバー全体が除く範囲に入り、高さの値が 1 つも残らないとき。"),
            "3.3, 3.4"),
        "p90 (nm)": ColumnHelp(
            _("ファイバーの高い部分の目安になる高さ (nm) です。{median} と同じ高さの値を"
              "低い順に並べたとき、下から 90 % の位置にある値で、いちばん高い 1 割を除いた"
              "残りの最大値にあたります。{max} と違って、ノイズが 1 点あっても大きくは"
              "変わりません。").format(median="median", max="max"),
            "", "", _("ファイバー全体が除く範囲に入り、高さの値が 1 つも残らないとき。"),
            "3.3, 3.4"),
        "straightness": ColumnHelp(
            _("ファイバーのまっすぐさです。1.0 なら直線で、曲がっているほど 0 に近づきます。"
              "交差で切れたファイバーでは、追跡できた部分についての値です。"),
            _("中心線の始点から終点までの直線距離を、輪郭長 L で割ります。中心線が画素の列"
              "の場合（形式 1.0 のバンドルのスケルトントラックと {pixels} 方式）は、両端を"
              "結ぶ直線も画素の列に置き換え、輪郭長と同じ重みで長さを測ってから割ります。"
              "分子と分母を同じ方法で測ることで、まっすぐなファイバーがちょうど 1.0 に"
              "なります。").format(pixels=SKELETON_PIXEL_LINE),
            "straightness = √((Δx·p_x)² + (Δy·p_y)²) / L",
            _("輪郭長が 0 のとき。"), "3.5"),
        "curvature (rad/" + um + ")": ColumnHelp(
            _("ファイバーの曲がり具合を、ファイバー全体で平均した値 ({unit}) です。値が"
              "大きいほど強く曲がっています。").format(unit="rad/" + um),
            _("中心線の各点 i について、中心線に沿って {half} nm 手前の点 j と {half} nm "
              "先の点 k を取り、線分 j→i と線分 i→k の向きの差（角度の大きさ）を求めます。"
              "この角度を、2 本の線分にまたがる長さの半分で割ったものが点 i の曲率です。"
              "半分で割るのは、線分の向きはその線分の中点での向きに等しく、2 本の線分の"
              "中点どうしは全体の半分しか離れていないためです。これを全部の点で平均します。"
              "両端から {half} nm 以内の点は、前後の片側に {half} nm を取れないので"
              "測りません。連結したフィブリルでは、j から k までに継ぎ目がかかる点も"
              "測りません。").format(half=half_window),
            "κ_i = |φ(i→k) − φ(j→i)| / ((s_k − s_j) / 2) × 1000   [rad/µm]",
            _("前後それぞれ {half} nm を取れる点が 1 つも無いとき（長さがおよそ "
              "{window} nm 以下のファイバー）、または連結したフィブリルで、どの点でも "
              "j から k までに継ぎ目がかかるとき。曲率 0（まっすぐ）と誤解されない"
              "よう、0 ではなく空欄にします。").format(half=half_window, window=window),
            "3.6"),
        "EP count": ColumnHelp(
            _("ファイバーの端のうち、交差で切れたのではなくファイバー自体がそこで終わって"
              "いる端（スケルトンの端点）の数です。"
              "両端とも自由なら 2、片方の端が他のファイバーとの交差で切れていれば 1、両端"
              "とも交差で切れた断片なら 0 になります。画像の縁で終わる端も数えます。"),
            "", "", "", "3.7"),
        "Kink count": ColumnHelp(
            _("キンク（鋭い折れ曲がり）と判定した箇所の数です。中心線の端から {margin} W "
              "以内の折れは判定しないので、ここには数えず {unjudged} 列に数えます。判定の"
              "仕組みは {doc} の §4.3 で説明しています。").format(
                  margin=margin, unjudged="unjudged",
                  doc=localized_doc_path("algorithms")),
            "", "", "", "3.8"),
        "kink density (1/" + um + ")": ColumnHelp(
            _("長さ 1 µm あたりのキンクの数 ({unit}) です。キンクが 1 つも無いファイバー"
              "は 0 になります。これは判定したうえで見つからなかったという意味の 0 です。").format(
                  unit="1/" + um),
            _("キンク数を、判定の対象になった長さで割ります。キンクは中心線の両端 {margin} W "
              "ずつでは判定しないので、輪郭長からその分を除いた長さを使います。輪郭長全体で"
              "割ると、短いファイバーほど密度が低めに出てしまうためです。連結したフィブリル"
              "では、継ぎ目（繊維が見えていない隙間を直線でつないだ部分）の長さも除きます。"
              "継ぎ目の折れを判定しない設定では、判定しなかった範囲も除きます。形式 1.0 の"
              "バンドル（W が無い）では、輪郭長全体で割ります。").format(margin=margin),
            "density = N_kink / ((L − 2 × " + margin + " W − L_bridge) / 1000)",
            _("ファイバーが {length} W より短く、判定の対象になる長さが残らないとき。").format(
                length=f"{2 * END_MARGIN_WIDTHS:g}"),
            "3.9"),
        "unjudged": ColumnHelp(
            _("キンクかどうかを判定しなかった折れの数です。理由は 2 つあります。中心線の"
              "端から {margin} W 以内の折れは判定しません。端の近くでは片側の腕が短く、"
              "また端の多くは交差で切れた所だからです。灰色の白抜きの円で表示します。"
              "「自動連結の設定」で「継ぎ目の折れもキンクとして判定する」を外した場合、折れの区間"
              "（折れを中心とする区間）が継ぎ目にかかる折れも判定しません。マゼンタの白抜きの菱形で表示します。どちらも {kinks} にも"
              "キンク密度にも数えません。").format(margin=margin, kinks="Kink count"),
            "", "", "", "3.8"),
        "W (nm)": ColumnHelp(
            _("ファイバーの見かけの幅 W (nm) です。高さの断面で、まわりの基準面と頂点の"
              "ちょうど中間の高さでの幅（半値全幅）を測り、ファイバー全体での中央値を"
              "取ったものです。キンクの判定などで、長さの物差しとして使います。探針の太さに"
              "よる広がりを含むので、ファイバーの実際の太さではありません。幅は X の画素"
              "単位で測り、X のサンプリング間隔（nm/px）で nm に直します。形式 1.3 以降のバンドルでは Y を"
              "画素の縦横比で拡大して測るので、どの向きのファイバーでも正確です。形式 1.2 "
              "以前のバンドルで X と Y のサンプリング間隔（nm/px）が違う画像では、Y 方向に伸びるファイバー"
              "でだけ正確です。"),
            "", "",
            _("幅を測れずに代わりの値を使ったとき、または形式 1.0 のバンドルのとき。"),
            "3.10"),
        "reliable": ColumnHelp(
            _("中心線のうち、このファイバー自身の高さの断面から位置を決められた点の割合"
              "（0〜1）です。断面の上に置く中心線（既定の中心線を含む）では、決められなかった"
              "点は、平滑化したスケルトンを前後から補間したずれ量だけ動かした位置に置きます。"
              "値が低いほど、中心線の多くがスケルトンの形に従っており、そこで見つかるキンクや"
              "曲率は高さではなくスケルトンの形を表します。スケルトン系の中心線では、どの点も"
              "スケルトンの画素そのもの、または長さ方向に平滑化したスケルトンの上にあります。"),
            _("中心線の各点のうち、次の条件をすべて満たす点を数え、全体の点の数で割ります。"
              "高さの断面からこのファイバー 1 本の位置を決められること、断面の高さの振れ幅が"
              "典型的な値の {amp:g} 倍以上あること、分岐点から {junction:g} W より離れて"
              "いること。連結でつないだ部分の点は、条件を満たす点に含めません。").format(
                  amp=_CENTERLINE_MIN_AMPLITUDE_FRAC,
                  junction=_CENTERLINE_JUNCTION_WIDTHS),
            "reliable = N_reliable / N_points",
            _("形式 1.0 のバンドルのとき。"), "3.11"),
    }


def localized_doc_path(stem: str) -> str:
    """
    Return the repository path of a document in the UI language.
    UI の言語に合った文書のリポジトリ内パスを返す。

    Parameters
    ----------
    stem
        Document name under ``docs/`` without the language suffix, such as
        ``"algorithms"``.
        言語接尾辞を除いた ``docs/`` 以下の文書名（例: ``"algorithms"``）。

    Returns
    -------
    str
        ``docs/<stem>.ja.md`` for the Japanese UI, ``docs/<stem>.md``
        otherwise; both versions share one section numbering.
        日本語 UI では ``docs/<stem>.ja.md``、それ以外では ``docs/<stem>.md``。
        両版は節番号を共有する。
    """
    if current_language() == "Japanese":
        return f"docs/{stem}.ja.md"
    return f"docs/{stem}.md"


def fit_columns_to_headings(tree: ttk.Treeview, margin_px: int = 8) -> None:
    """
    Widen each Treeview column so its whole heading text fits.
    各 Treeview 列を、見出しの文字列全体が収まる幅まで広げる。

    Parameters
    ----------
    tree
        Treeview whose columns are widened; a column already wide enough is
        left unchanged.
        列を広げる Treeview。すでに十分な幅の列は変更しない。
    margin_px
        Extra pixels beyond the heading's own padding, for its border and
        separator.
        見出し自身のパディングに加える余白 (px)。枠と区切り線の分。

    Notes
    -----
    Fixed pixel widths clip a heading once the display scaling enlarges the
    heading font (at 133 % "median (nm)" needs 67 px of text in a 70 px
    column), so the width is measured in the font the heading is drawn with.
    The width is also set as the column's minimum so the user cannot drag a
    heading narrower than its text.
    固定の画素幅は、表示倍率で見出しのフォントが大きくなると見出しを切り詰める
    （133 % では "median (nm)" の文字列が 70 px の列に 67 px を要する）。そのため、
    見出しを描くフォントで幅を測る。その幅を列の最小幅にも設定し、ドラッグで見出し
    より狭くできないようにする。
    """
    style = ttk.Style(tree)
    font_name = style.lookup("Treeview.Heading", "font") or "TkHeadingFont"
    try:
        heading_font = tkfont.nametofont(font_name)
    except tk.TclError:
        heading_font = tkfont.Font(root=tree, font=font_name)
    # ttk reports the padding as a tuple such as (3,) or as a space-separated
    # string, depending on the theme.
    padding = style.lookup("Treeview.Heading", "padding")
    items = (padding if isinstance(padding, (tuple, list))
             else str(padding).split())
    try:
        pads = [int(float(str(p))) for p in items] or [0]
    except ValueError:
        pads = [0]
    # Tk padding lists read left, top, right, bottom, with missing sides
    # repeating the ones given; only the horizontal pair matters here.
    horizontal = pads[0] + (pads[2] if len(pads) > 2 else pads[0])
    for column in tree.cget("columns"):
        text = str(tree.heading(column, "text"))
        needed = heading_font.measure(text) + horizontal + margin_px
        if tree.column(column, "width") < needed:
            tree.column(column, width=needed)
        tree.column(column, minwidth=needed)


def column_help_tooltip(help_entry: ColumnHelp) -> str:
    """
    Format one column's explanation for its heading tooltip.
    1 列の説明を、見出しのツールチップ用に整形する。

    Parameters
    ----------
    help_entry
        Explanation of the column.
        列の説明。

    Returns
    -------
    str
        The meaning, then the method, formula and blank-cell reason that the
        entry has, one per line.
        意味の後に、説明が持つ計算方法・式・空欄になる理由を 1 行ずつ並べた文字列。
    """
    parts = [help_entry.meaning]
    if help_entry.method:
        parts.append(_("計算方法: {method}").format(method=help_entry.method))
    if help_entry.formula:
        parts.append(help_entry.formula)
    if help_entry.blank:
        parts.append(_("空欄になる場合: {reason}").format(reason=help_entry.blank))
    return "\n".join(parts)


# ===== Main window =====

class App(tk.Tk, UnconfirmedEntryMixin, LogMixin):
    """
    Main window for GUI04 fiber tracking.
    GUI04_Tracking のメインウィンドウ。

    Attributes
    ----------
    folder_path
        Folder of the bundle last opened, where the open and save dialogs
        start; empty before a bundle is opened.
        最後に開いたバンドルのフォルダ。開く・保存ダイアログはここから始まる。
        バンドルを開く前は空。
    current_image
        Currently loaded AFM tracking image, or ``None`` before selection.
        現在読み込まれている AFM 追跡画像。未選択時は ``None``。
    current_fibers
        Fibers detected in the current image.
        現在画像から検出されたファイバー。

    Notes
    -----
    The layout has a top bar, a fiber table, an AFM overview, and a log area;
    one bundle is open at a time, named in the window title. Fiber detail
    images and height profiles are displayed in one non-modal
    ``FiberDetailWindow`` that follows the selected fiber.
    レイアウトはトップバー、ファイバー一覧、AFM 全体像、ログ領域で構成される。
    一度に開くバンドルは 1 つで、その名前をウインドウタイトルに示す。ファイバー
    拡大像と高さプロファイルは、選択ファイバーに追従する非モーダルの
    ``FiberDetailWindow`` で表示する。
    """

    def __init__(self) -> None:
        """
        Initialize the main tracking window and its persistent UI state.
        メイン追跡ウインドウと永続的な UI 状態を初期化する。
        """
        super().__init__()
        self.title(PLUGIN_INFO["name"])
        setup_matplotlib_style(font_size=10)

        # Keep the theme background: the matplotlib navigation toolbar uses
        # classic tk widgets that ignore the ttk theme and must be matched by hand.
        # テーマ背景色を保持する。matplotlib のナビゲーションツールバーは ttk
        # テーマ外の tk ウィジェットのため、手動で色を合わせる必要がある。
        self._clam_bg = setup_ttk_theme(self)

        apply_window_size(self, 1450, 850, min_w=1100, min_h=700)

        # -- Application state --
        self.folder_path:    str = ""
        self.current_image:  Optional[FiberTrackingImage] = None
        self.current_fibers: List[Fiber] = []    # measure_bundle() の結果
        # Traced fragments before exclusions and connection. Kept so changing
        # an exclusion can rebuild the population without tracing again:
        # tracing costs several seconds, reconnecting well under one.
        # 除外・連結を適用する前の追跡済み断片。除外を変更したときに追跡をやり
        # 直さず母集団を組み立て直せるよう保持する。追跡には数秒かかるが、
        # 再結合は 1 秒未満で済むためである。
        self.current_fragments: List[Fiber] = []
        # Fingerprint of the loaded dataset's skeleton; empty until a load.
        # 読み込み済みデータセットの骨格の指紋。読み込みまでは空。
        self._skeleton_digest: str = ""
        # Scan sizes and their source the loaded dataset was measured at
        # (`MeasureResult.scale_source`); unknown until a load.
        # 読み込み済みデータセットを計測した走査範囲とその出どころ
        # （`MeasureResult.scale_source`）。読み込みまでは不明。
        self._measured_scale: tuple = (None, None, "")
        # The (dataset, X, Y) an aspect-changing scale override was last warned
        # about, so the dialog is not repeated on every re-analysis.
        # 縦横比を変えるスケールの上書きを最後に警告した (データセット, X, Y)。
        # 再解析のたびにダイアログを繰り返さないために保持する。
        self._scale_override_warned: Optional[tuple] = None
        self.current_stem:   str = ""
        # The loaded dataset's sidecars as they were read, ``(stem, snapshot)``
        # from `read_sidecar_snapshot`, so a save can tell whether another
        # window wrote them since. The pending copy is taken when a load starts
        # and adopted only when that load succeeds.
        # 読み込んだ時点のサイドカーの内容。`read_sidecar_snapshot` による
        # ``(stem, スナップショット)`` で、保存時に別のウインドウがその後書き換え
        # たかを判別するために使う。読み込み開始時に保留側へ取り、その読み込みが
        # 成功したときだけ採用する。
        self._sidecar_snapshot: Optional[tuple] = None
        self._pending_sidecar_snapshot: Optional[tuple] = None

        # Index of the focused fiber in the current table. The table allows a
        # multi-row selection, and this is the single row the detail window,
        # the zoom, and the export filenames refer to.
        # 一覧テーブル内でフォーカス中のファイバーの番号。テーブルは複数行選択を
        # 許すが、個別表示・ズーム・出力ファイル名が参照するのはこの 1 行である。
        self._sel_idx: Optional[int] = None

        # Every selected row, focused one included, for batch actions.
        # 一括操作用の、フォーカス行を含む選択中の全行。
        self._sel_indices: List[int] = []

        # Height filter state.
        self._filter_active:   bool = False
        self._filtered_fibers: List[Fiber] = []

        # Cache the AFM overview background; only the highlight patch changes.
        self._highlight_patches: List[object] = []
        self._overview_bg_drawn: bool = False

        # -- AFM overview pan/zoom view state --
        # Full-view limits captured after each background draw, used by the
        # whole-view button and to clamp panning at the image edge.
        # 背景描画ごとに取得する全体表示の軸範囲。全体表示ボタンと、画像端で
        # パンを止めるクランプに使う。
        self._afm_home_limits: Optional[tuple] = None
        # Signature of the data extent. A background rebuild keeps the current
        # zoom only while this is unchanged; a unit or scale switch rescales the
        # axes, so the old limits would frame a different region.
        # データ extent の識別子。これが同じ間だけ再構築後もズームを維持する。
        # 単位やスケールの切り替えで軸が張り替わると、旧い軸範囲は別の領域を
        # 指してしまうため。
        self._afm_extent_key: Optional[tuple] = None
        # Fiber-number texts and dashed boxes, kept so the ones outside the
        # visible limits can be skipped: they dominate the redraw cost, and a
        # redraw happens on every pan/zoom step.
        # ファイバー番号テキストと破線枠。表示範囲外のものを描画から外すために
        # 保持する。これらは再描画コストの大半を占め、パン/ズームのたびに
        # 再描画が走るため。
        self._overview_labels: List[object] = []
        self._overview_boxes:  List[object] = []

        # Cache fiber statistics so table rebuilds do not recompute them.
        # [(median, max, straightness, curvature, kink density), ...]
        self._fiber_stats: List[tuple] = []

        # Progress-bar state. The first update of a run appends a fresh log
        # line; later updates overwrite it in place via replace_log_tail.
        # 進捗バーの状態。各実行の最初の更新でログ行を 1 行追加し、以降は
        # replace_log_tail で同じ行を上書きしていく。
        self._progress_started: bool = False

        # Flag used while a worker thread is loading a dataset.
        self.is_running: bool = False

        # Keep at most one non-modal detail window for the enlarged image and profile.
        # 個別表示（拡大像 + プロファイル）への参照。非モーダルで1つだけ開く。
        self._detail_window: Optional["FiberDetailWindow"] = None

        # ===== Committed internal state for Enter-to-commit entries =====
        # Entry display values live in StringVar objects; committed state is separate.
        # Entry の表示値は textvariable (StringVar) に持たせ、内部状態は別に保持する。
        # Pressing Enter updates this state, and plots read only committed values.
        # Enter で確定する際にこの内部状態を更新し、各図の描画はこの内部状態を参照する。
        # Match GUI01: scale_um entries stay fixed in micrometers.
        # scale_um は GUI01 と仕様を揃え、入力欄の単位は µm 固定。
        # Tick-display units switch immediately through unit_var.
        # 軸目盛単位の表示（µm / nm）は unit_var で即時切替する。
        # scale_um is the X (width) size; scale_y_um is the optional Y (height)
        # size for rectangular scans. None means "same as X" (square scan).
        # scale_um は X（幅）サイズ、scale_y_um は矩形スキャン用の任意の Y（高さ）
        # サイズ。None は「X と同値」（正方スキャン）を意味する。
        self.scale_um: float = DEFAULT_IMAGE_SIZE_UM
        self.scale_y_um: Optional[float] = None
        self.vmin:     float = DEFAULT_VMIN
        self.vmax:     float = DEFAULT_VMAX
        self.filter_min: float = 1.6
        self.filter_max: float = 4.0

        # Split AFM overview font sizes into title, labels, ticks, and colorbar.
        # AFM全体像 フォントサイズ4分割（タイトル/軸ラベル/軸目盛/カラーバー）。
        # Use the shared ui_tools defaults for consistency across GUIs.
        # PLOT_FS_DEFAULTS（ui_tools の共通定数）に揃える。
        self.fs_title: float = float(PLOT_FS_DEFAULTS["title_fs"])  # 16
        self.fs_label: float = float(PLOT_FS_DEFAULTS["label_fs"])  # 14
        self.fs_tick:  float = float(PLOT_FS_DEFAULTS["tick_fs"])   # 13
        self.fs_cbar:  float = float(PLOT_FS_DEFAULTS["cbar_fs"])   # 13

        # -- tkinter variables for Entry display --
        self.scale_um_var         = tk.StringVar(value=self._fmt_num(self.scale_um))
        self.scale_y_um_var       = tk.StringVar(value="")
        self.vmin_var             = tk.StringVar(value=self._fmt_num(self.vmin))
        self.vmax_var             = tk.StringVar(value=self._fmt_num(self.vmax))
        self.filter_min_var       = tk.StringVar(value=self._fmt_num(self.filter_min))
        self.filter_max_var       = tk.StringVar(value=self._fmt_num(self.filter_max))
        self.fs_title_var         = tk.StringVar(value=self._fmt_num(self.fs_title))
        self.fs_label_var         = tk.StringVar(value=self._fmt_num(self.fs_label))
        self.fs_tick_var          = tk.StringVar(value=self._fmt_num(self.fs_tick))
        self.fs_cbar_var          = tk.StringVar(value=self._fmt_num(self.fs_cbar))

        # -- Tick-display units (micrometers / nanometers), applied immediately like GUI01 --
        # ── 軸目盛単位（µm / nm）── GUI01 と同じくラジオで即時反映。
        # Entry units stay fixed in micrometers; only display units switch here.
        # 入力欄の単位は µm 固定で、表示の単位だけここで切り替える。
        # When nanometers are selected, extent uses scale_um * 1000.
        # nm を選んだ場合は extent = scale_um * 1000 (= nm 値) に乗算して表示する。
        self.unit_var             = tk.StringVar(value=UNIT_MICROMETER)

        # -- Automatic setting mode, updated on dataset changes when enabled --
        # ── 自動設定モード切替（ON のときデータ切替で自動更新する）──
        # Detail windows always recompute the profile y-limit from the selected fiber.
        # 個別表示側で選択ファイバーからプロファイル y 上限を常時再計算する。
        self.auto_vrange_var      = tk.BooleanVar(value=True)   # vmin/vmax 自動

        # -- Height-filter checkbox --
        # Default is off; toggling applies or resets the filter immediately.
        # デフォルト OFF。即時反映で適用/リセット。
        self.filter_enabled_var   = tk.BooleanVar(value=False)

        # -- Manually excluded fibers for the current dataset --
        # Loaded from and written back to `<stem>_excluded.json` beside the
        # bundle, so a judgement made by looking at the overview survives the
        # session and travels with the data. Automatic filters cannot curate a
        # dense network — nearly every fiber there touches a crossing — so this
        # visual judgement is the only way to drop debris and artifacts.
        # ── 現在のデータセットで手動除外されたファイバー ──
        # バンドル横の `<stem>_excluded.json` から読み書きするため、全体像を見て
        # 下した判断がセッションを越えて残り、データと共に持ち運べる。密な
        # ネットワークでは自動フィルターがキュレーションに使えない（ほぼ全ての
        # ファイバーが交差に接する）ため、ゴミやアーティファクトを落とすには
        # この目視判断しかない。
        self._excluded_records = []

        # How many records each exclusion click appended, newest last, so undo
        # can take back one action rather than one record. A single click on a
        # connected fibril writes one anchor per constituent fragment, and
        # undoing only the last of them would leave the fibril half excluded.
        # The sidecar stores records with no grouping, so a set restored from
        # disk starts as one group per record and undo then steps one at a
        # time; grouping is a within-session convenience, not file content.
        # 除外クリック 1 回で追加したレコード数を、新しいものを末尾にして保持する。
        # 取り消しの単位をレコードではなく操作にするためである。連結済みフィブリル
        # を 1 回クリックすると構成断片ごとにアンカーが書かれるため、末尾 1 件だけ
        # を取り消すとフィブリルが中途半端に除外されたまま残る。サイドカーは
        # グループ情報を持たないので、ディスクから復元した集合は 1 レコード 1
        # グループから始まり、取り消しは 1 件ずつ進む。グループ化はセッション内の
        # 利便性であって、ファイルの内容ではない。
        self._exclusion_groups: List[int] = []

        # Whether the exclusion set differs from what is on disk. Saving is a
        # deliberate act rather than a side effect of clicking, because the
        # sidecar is an analysis input: GUI03 aggregates over what it says, so
        # a mis-click must not reach the file on its own. The cost of that
        # choice is unsaved state, which the guards on opening a bundle and on
        # window close exist to keep from being lost silently.
        # 除外集合がディスク上の内容と異なるかどうか。保存はクリックの副作用では
        # なく意図的な操作とする。サイドカーは解析入力であり、GUI03 はその内容に
        # 従って集計するため、誤クリックが独りでにファイルへ到達してはならない。
        # その代償が未保存状態であり、バンドルを開くとき・ウインドウ終了時の
        # ガードは、それを黙って失わせないために存在する。
        self._exclusions_dirty = False

        # The exclusion set as it stands on disk, kept as a comparison key so
        # that "unsaved" is decided by content rather than by whether the set
        # was touched. Excluding a fiber and undoing it leaves nothing to
        # write, and a prompt raised when nothing is at stake teaches the user
        # to dismiss the one that matters.
        # ディスク上にある除外集合を比較キーとして保持する。「未保存」を、集合に
        # 触ったかどうかではなく内容で判定するためである。除外して取り消せば書き
        # 出すものは何も無く、失うものが無い場面で出る確認は、本当に必要な確認を
        # 反射的に閉じる癖をユーザーに付けてしまう。
        self._exclusions_saved_key: tuple = ()

        # Whether the loaded dataset was opened without its saved curation,
        # because that curation was recorded against a skeleton the bundle no
        # longer holds (`_saved_curation_is_stale`). The files are left on
        # disk, so they differ from the screen even when nothing was edited;
        # this keeps the save button usable, so the user can replace them
        # without curating anything. The pending value arrives with the load.
        # 読み込み済みのデータセットを、保存済みのキュレーションを使わずに開いたか
        # どうか。そのキュレーションが、バンドルがもう持たない細線化画像に対して
        # 記録されていたためである（`_saved_curation_is_stale`）。ファイルは
        # ディスクに残すので、何も編集しなくても画面とは異なる。保存ボタンを使える
        # ままにし、何もキュレーションせずにそれを置き換えられるようにする。
        # 保留中の値は読み込みとともに有効になる。
        self._stale_curation = False
        self._pending_stale_curation = False

        # The rectangle selector while "範囲で選択" waits for a drag, else None.
        # It lives only until one rectangle is drawn, so a left drag on the
        # overview means something other than pan or zoom for one gesture only.
        # 「範囲で選択」がドラッグを待っている間の矩形セレクタ。それ以外は None。
        # 矩形を 1 つ描くまでしか存在しないため、全体像の左ドラッグがパン・ズーム
        # 以外の意味を持つのは 1 回の操作の間だけである。
        self._region_selector: Optional[RectangleSelector] = None
        # Set while the table selection is being replaced by a region, so the
        # overview does not pan away from the region the user just drew.
        # 範囲選択で一覧の選択を置き換えている間だけ立てる。描いた直後の範囲から
        # 全体像がパンして離れないようにするため。
        self._keep_view_on_select = False

        # -- Fiber-connection (whole-fibril) toggle and its parameters --
        # -- Fiber connection --
        # ── ファイバー連結 ──
        # The connection result for the loaded dataset: which fragments form
        # one fibril. It is a record of decisions, not a mode, so nothing here
        # re-runs a search — the automatic button produces a plan and every
        # later read applies that plan. GUI01 fragments split at crossings and
        # branches are measured as one fiber wherever a chain says so.
        # 読み込み済みデータセットの連結結果。どの断片が 1 本のフィブリルを成すか
        # を保持する。これはモードではなく決定の記録であるため、ここでは探索を
        # 再実行しない。自動ボタンがプランを作り、以後の読み取りはそのプランを
        # 適用するだけである。GUI01 が交差・分岐で分断した断片は、連鎖がそう述べる
        # 箇所で 1 本のファイバーとして計測される。
        self.connect_plan: ConnectionPlan = ConnectionPlan()
        self.connect_params: ConnectParams = ConnectParams()

        # Plans this session replaced, newest last, so one press of the undo
        # button walks back one connection decision. The automatic button
        # replaces the whole plan, and that counts as one step: it is a single
        # act from the user's side and has to be reversible as one.
        # 本セッションで置き換えたプランを新しい順に末尾へ積む。取消ボタン 1 回で
        # 連結の判断を 1 つ戻すためである。自動ボタンはプラン全体を置き換えるが、
        # それも 1 ステップとして数える。ユーザーから見れば 1 回の操作であり、
        # 1 回で戻せなければならない。
        # Each entry also names the act that replaced the plan, so the log can
        # say what an undo took back rather than only that one happened.
        # 各要素にはプランを置き換えた操作名も持たせ、何を元に戻したかをログに
        # 示せるようにする。
        self._connect_history: List[Tuple[ConnectionPlan, str]] = []

        # The connection-settings window is modeless, and only one is kept.
        # 連結設定ウインドウは非モーダルで 1 つだけ保持する。
        self._connect_window: Optional["ConnectSettingsWindow"] = None
        # The connection-candidate window is likewise kept as a single one.
        # 連結候補ウインドウも同様に 1 つだけ保持する。
        self._candidate_window: Optional["ConnectCandidateWindow"] = None
        # The connection-list window is kept the same way, and the junctions it
        # has selected are marked on the overview so the user sees which join
        # a row names before cutting it.
        # 連結一覧ウインドウも同様に 1 つだけ保持する。そこで選択中の連結部は全体像
        # に印を付け、切る前にどの連結を指す行なのかを確認できるようにする。
        self._connection_list_window: Optional["ConnectionListWindow"] = None
        self._junction_marks: List[Tuple[float, float]] = []

        # Connection candidates for the displayed population, computed once
        # when it changes and read on every selection. The manual connection
        # button is enabled from this, so it has to be ready before the user
        # clicks a row rather than after.
        # 表示中の母集団に対する連結候補。母集団が変わったときに 1 度計算し、選択の
        # たびに読む。手動連結ボタンの有効・無効をここから決めるため、ユーザーが行を
        # クリックした後ではなく、その前に用意できていなければならない。
        self._candidate_cache: Dict[int, List[dict]] = {}

        # The connection state as it stands in the loaded dataset's sidecar,
        # kept as a comparison key so the save button reports whether the file
        # and the screen still agree. ``None`` means no dataset is loaded and
        # there is nothing to compare against.
        # 読み込み済みデータセットのサイドカーにある連結状態を比較キーとして保持
        # する。保存ボタンが「ファイルと画面の表示が一致しているか」を示せるように
        # するためである。``None`` はデータセット未読込で比較対象が無いことを表す。
        #
        # This key and `_exclusions_saved_key` are one pending state, because
        # one press writes both sidecars and `_confirm_unsaved_curation`
        # guards both. Tracked separately, the pair on disk could record a
        # combination that was never on screen.
        # このキーと `_exclusions_saved_key` は 1 つの保留状態を成す。1 回の押下で
        # 両サイドカーを書き、`_confirm_unsaved_curation` が両方を守るためである。
        # 別々に追跡すると、ディスク上の 2 ファイルが画面に一度も存在しなかった
        # 組み合わせを記録し得る。
        self._connect_saved_key: Optional[str] = None

        # -- Profile element checkboxes --
        # ── プロファイル描画要素チェックボックス ──
        self.show_kink_var   = tk.BooleanVar(value=True)
        self.show_medmax_var = tk.BooleanVar(value=True)

        # -- Enlarged-image element checkboxes --
        # ── 拡大像描画要素チェックボックス ──
        # Kept separate from the profile toggles above: the enlarged image shows
        # where a kink sits in 2D, the profile shows where it sits along the
        # fiber length, so the two views are toggled independently. They live on
        # the App, not on the detail window, so the choice survives closing and
        # reopening that window.
        # 上のプロファイル用とは別変数にする。拡大像は「2次元のどこにキンクが
        # あるか」、プロファイルは「全長のどこにあるか」を示すもので用途が違う。
        # 個別表示ウインドウは閉じると作り直されるため、状態を保持できるよう
        # App 側に置く。
        self.show_fiber_kink_var  = tk.BooleanVar(value=True)
        self.show_fiber_track_var = tk.BooleanVar(value=True)
        # A margin around the crop lets neighboring fibers into the frame, so
        # the tracked extent is outlined to keep the measured object
        # unambiguous, including in exported figures.
        # 余白を付けると隣接ファイバーが枠内に入るため、追跡した範囲を明示して
        # 出力図でも計測対象を取り違えないようにする。
        self.show_fiber_bbox_var  = tk.BooleanVar(value=True)

        # Fiber numbers and boxes on the AFM overview. At full zoom-out on a
        # dense image they overlap into noise and cost most of the redraw time,
        # so they can be switched off.
        # AFM 全体像のファイバー番号と枠。密な画像を全体表示すると番号が重なって
        # 読めないうえ、再描画時間の大半を占めるため OFF にできるようにする。
        self.show_overview_labels_var = tk.BooleanVar(value=True)

        # -- AFM overview display mode (height image vs. color-coded fibers) --
        # Height and fiber modes are two renderings of the same overview and
        # share vmin/vmax, fonts, selection, and the height filter; the radio
        # only re-renders in place. The value is an internal state key.
        # ── AFM 全体像の表示モード（高さ画像／ファイバー色分け）──
        # 両モードは同一全体像の描き分けで、vmin/vmax・フォント・選択・高さ
        # フィルターを共有し、ラジオは同じ場所を再描画するだけ。値は内部状態キー。
        self.overview_mode_var = tk.StringVar(value=OVERVIEW_MODE_HEIGHT)

        # ===== Unconfirmed-entry registry for the main window =====
        # Each entry is (entry_widget, committed-value getter, commit callback).
        # 各要素: (entry_widget, 内部状態取得関数, 確定コールバック)。
        # FiberDetailWindow has its own registry.
        # FiberDetailWindow は独自の登録簿を持つ。
        self._init_unconfirmed_registry()

        # -- Build UI --
        self._build_topbar()
        self._build_main()
        self._init_figures()

        # Closing the window is a way out of the current dataset, so it has to
        # offer to save unsaved exclusions like the other exit paths do.
        # ウインドウを閉じる操作も現在のデータセットから出る経路であるため、他の
        # 離脱経路と同様に未保存の除外の保存を確認する必要がある。
        self.protocol("WM_DELETE_WINDOW", self._on_close)

        # Poll UI queue for current worker-thread messages and future async extensions.
        # キューポーリング（将来の非同期拡張用）。
        self.ui_queue: "queue.Queue" = queue.Queue()
        self.after(50, self._poll_ui_queue)

    # =========================================================================
    # UI construction
    # =========================================================================

    def _build_topbar(self) -> None:
        """
        Build the top toolbar with open, scale, filter, and unit controls.
        ファイルを開く、スケール、フィルター、単位コントロールを持つ上部バーを構築する。
        """
        bar = ttk.Frame(self)
        bar.pack(side="top", fill="x", padx=8, pady=5)

        ttk.Button(bar, text=_("📂 ファイルを開く"), command=self._on_open_file).pack(side="left", padx=4)
        ttk.Separator(bar, orient="vertical").pack(side="left", fill="y", padx=6, pady=2)

        # -- Scale (micrometers): same Enter-to-commit behavior as GUI01 --
        # ── スケール(µm) ── GUI01 と同じ仕様。Enter 確定方式。
        # Entry units stay fixed in micrometers; the radio buttons only change tick units.
        # 入力欄の単位は µm 固定で、右の µm/nm ラジオは軸目盛表示の単位のみを切替える。
        # Nanometer display uses extent = scale_um * 1000.
        # nm 選択時は extent が scale_um * 1000 (= nm 値) になる。
        ttk.Label(bar, text=_("スケール") + " (µm)").pack(side="left", padx=(2, 1))
        # "X" / "Y" labels mark each axis so first-time users can tell the two
        # fields apart (width vs. height).
        # "X" / "Y" ラベルで各軸を示し、初見のユーザーが 2 つの欄（幅・高さ）を
        # 区別できるようにする。
        ttk.Label(bar, text="X").pack(side="left", padx=(0, 1))
        self.ent_scale_um = ttk.Entry(bar, width=7, textvariable=self.scale_um_var)
        self.ent_scale_um.pack(side="left", padx=2)
        self._register_unconfirmed_entry(
            self.ent_scale_um,
            lambda: self._fmt_num(self.scale_um),
            self._commit_scale_um,
        )
        ToolTip(
            self.ent_scale_um,
            _("AFM 画像の X（幅）方向の実寸") + " (µm)。\n"
            + _("ファイバー解析の長さ・座標換算に使われる重要な値。") + "\n"
            + _("変更すると現在のファイルが再解析される。"),
        )
        # Optional Y (height) size for rectangular scans. The "X" / "Y" labels
        # mark which field is which; an empty Y means a square scan (Y = X),
        # reinforced by the "= X" ghost placeholder shown while Y is blank.
        # 矩形スキャン用の任意の Y（高さ）サイズ。"X" / "Y" ラベルでどちらの欄か
        # を示す。Y 空欄は正方スキャン（Y = X）を意味し、Y が空のときに表示する
        # "= X" ゴーストプレースホルダでもそれを補強する。
        ttk.Label(bar, text="×").pack(side="left", padx=(0, 1))
        ttk.Label(bar, text="Y").pack(side="left", padx=(0, 1))
        self.ent_scale_y_um = ttk.Entry(bar, width=7, textvariable=self.scale_y_um_var)
        self.ent_scale_y_um.pack(side="left", padx=2)
        self._register_unconfirmed_entry(
            self.ent_scale_y_um,
            lambda: "" if self.scale_y_um is None
            else self._fmt_num(self.scale_y_um),
            self._commit_scale_y_um,
        )
        ToolTip(
            self.ent_scale_y_um,
            _("AFM 画像の Y（高さ）方向の実寸") + " (µm)。\n"
            + _("空欄なら X（幅）と同じ（正方スキャン）。") + "\n"
            + _("変更すると現在のファイルが再解析される。"),
        )
        # Ghost placeholder overlaid on the empty Y field so first-time users
        # see that a blank Y means "Y = X" (square scan). It is a separate
        # Label placed on top of the Entry rather than inserted text, so
        # Entry.get() stays "" and the Enter-to-commit / validation machinery
        # keeps treating an untouched Y field as unset. Border and padding are
        # stripped so the ghost fits inside the Entry height.
        # 空の Y 欄に重ねるゴーストプレースホルダ。空欄が「Y = X」（正方スキャン）
        # を意味することを初見のユーザーに伝える。入力テキストではなく Entry に
        # 重ねた別 Label なので Entry.get() は "" のままとなり、Enter 確定・検証
        # 機構は未入力の Y 欄を未設定として扱い続ける。枠と余白を除去して Entry の
        # 高さに収める。
        field_bg = ttk.Style(self).lookup("TEntry", "fieldbackground") or "white"
        self._scale_y_ph = tk.Label(
            self.ent_scale_y_um, text="= X", fg="#8a8a8a", bg=field_bg,
            bd=0, padx=0, pady=0, highlightthickness=0,
        )
        # Clicking the ghost text focuses the underlying Entry.
        # ゴーストテキストのクリックで下の Entry にフォーカスを移す。
        self._scale_y_ph.bind(
            "<Button-1>", lambda _e: self.ent_scale_y_um.focus_set()
        )
        self.ent_scale_y_um.bind(
            "<FocusIn>", self._refresh_scale_y_placeholder, add="+"
        )
        self.ent_scale_y_um.bind(
            "<FocusOut>", self._refresh_scale_y_placeholder, add="+"
        )
        self._refresh_scale_y_placeholder()

        # -- Tick units: radio buttons redraw immediately without reanalysis --
        # ── 軸目盛単位（µm / nm）── ラジオで即時反映（再解析は走らない）。
        ttk.Label(bar, text=_("軸目盛単位")).pack(side="left", padx=(10, 2))
        ttk.Radiobutton(
            bar, text=UNIT_MICROMETER, value=UNIT_MICROMETER,
            variable=self.unit_var, command=self._on_unit_changed,
        ).pack(side="left", padx=(0, 2))
        ttk.Radiobutton(
            bar, text="nm", value="nm",
            variable=self.unit_var, command=self._on_unit_changed,
        ).pack(side="left", padx=(0, 2))

        ttk.Separator(bar, orient="vertical").pack(side="left", fill="y", padx=6, pady=2)

        # -- Height filter: checkbox applies or resets immediately --
        # ── 高さフィルター ── チェックボックス化（即適用/即リセット）。
        ttk.Checkbutton(
            bar, text=_("高さフィルター"),
            variable=self.filter_enabled_var,
            command=self._on_filter_toggle,
        ).pack(side="left", padx=(2, 4))
        ttk.Label(bar, text=_("最小")).pack(side="left", padx=(4, 1))
        self.ent_filter_min = ttk.Entry(bar, width=5, textvariable=self.filter_min_var)
        self.ent_filter_min.pack(side="left", padx=2)
        self._register_unconfirmed_entry(
            self.ent_filter_min,
            lambda: self._fmt_num(self.filter_min),
            self._commit_filter_range,
        )
        ttk.Label(bar, text=_("最大")).pack(side="left", padx=(4, 1))
        self.ent_filter_max = ttk.Entry(bar, width=5, textvariable=self.filter_max_var)
        self.ent_filter_max.pack(side="left", padx=2)
        self._register_unconfirmed_entry(
            self.ent_filter_max,
            lambda: self._fmt_num(self.filter_max),
            self._commit_filter_range,
        )

        # The connection and exclusion controls get their own row. Six buttons
        # do not fit beside the scale, unit, and filter controls in every
        # language: measured in a real English run they overflowed the window
        # and clipped the save button's label to "Save ". A second row costs
        # one row of height.
        # 連結・除外の操作部は独立した行に置く。ボタン 6 個は、全ての言語でスケール・
        # 単位・フィルターの各操作と同じ行に収まらない。実際に英語で起動して計測
        # したところ、ウインドウ幅を超えて保存ボタンのラベルが "Save " まで切れて
        # いた。行を 1 つ増やす代償は高さ 1 行分だけである。
        bar = ttk.Frame(self)
        bar.pack(side="top", fill="x", padx=8, pady=(0, 5))

        ttk.Label(bar, text=_("連結")).pack(side="left", padx=(4, 6))

        # -- Fiber connection: actions, not a mode --
        # ── ファイバー連結 ── モードではなく操作。
        #
        # These are buttons rather than a checkbox because what they produce is
        # a result that is kept: the automatic search runs once and its output
        # becomes the connection, which the user then edits by hand. A checkbox
        # would say the connection is re-derived whenever it is on, and that is
        # exactly what stopped being true — a threshold edited afterwards
        # cannot change a fiber, and excluding a fragment can no longer make
        # the search invent a join nobody chose.
        # チェックボックスではなくボタンにするのは、これらが生むのが「保持される
        # 結果」だからである。自動探索は 1 度実行され、その出力が連結となり、
        # ユーザーはそれを手で編集する。チェックボックスは「ON の間ずっと連結が
        # 導出し直される」ことを意味するが、それはもう成り立たない。後からしきい値を
        # 変えてもファイバーは変わらず、断片を除外しても探索が誰も選んでいない連結を
        # 作り出すことはない。
        self._btn_auto_connect = ttk.Button(
            bar, text=_("自動連結"), command=self._on_auto_connect,
        )
        self._btn_auto_connect.pack(side="left", padx=(2, 2))
        ToolTip(self._btn_auto_connect, _(
            "交差・分岐で分断された骨格断片のうち、位置・向き・高さが連続する"
            "ものを探索し、1 本のフィブリルとして連結します。\n"
            "結果は連結として保持され、しきい値を後から変えても変化しません。"
            "条件を変えたいときは設定を変更してから再度実行してください。\n"
            "既に連結がある場合は、破棄してよいか確認します。"
        ))
        ttk.Button(
            bar, text=_("自動連結の設定"),
            command=self._open_connect_settings,
        ).pack(side="left", padx=(0, 4))

        self._btn_manual_connect = ttk.Button(
            bar, text=_("手動で連結"), command=self._on_manual_connect,
            state=tk.DISABLED,
        )
        self._btn_manual_connect.pack(side="left", padx=(0, 2))
        ToolTip(self._btn_manual_connect, _(
            "ファイバー一覧で 1 本を選び、その端の近くにある連結先の候補から"
            "相手を選んで連結します。\n"
            "候補は自動連結より広い範囲で探し、自動連結の条件を満たすかどうかを"
            "一覧に表示します。自動連結が角度や高さで見送った連結を、"
            "画像を見て判断して繋ぐための操作です。\n"
            "候補が 1 つも無いファイバーを選んでいるときは押せません。"
        ))

        self._btn_disconnect = ttk.Button(
            bar, text=_("連結を解除"), command=self._on_open_connection_list,
            state=tk.DISABLED,
        )
        self._btn_disconnect.pack(side="left", padx=(0, 2))
        ToolTip(self._btn_disconnect, _(
            "この画像の連結部を一覧するウインドウを開きます。\n"
            "行を選ぶと全体像で連結部を示し、選んだ連結部だけを解除するか、"
            "すべての連結を解除できます。\n"
            "連結が 1 つも無いときは押せません。"
        ))

        # "元に戻す" rather than "連結を取消": beside "連結を解除" a label naming
        # cancellation of a connection reads as a second way to disconnect, so
        # undoing a disconnect -- which joins the fibril again -- would look
        # like the button doing the opposite of its name.
        # 「連結を取消」ではなく「元に戻す」とする。「連結を解除」の隣で連結の
        # 取り消しを名乗るラベルは解除のもう 1 つの手段に読め、解除を元に戻す
        # （フィブリルが再び繋がる）動作が、名前と逆のことをしているように見える。
        self._btn_undo_connect = ttk.Button(
            bar, text=_("元に戻す"), command=self._on_undo_connect,
            state=tk.DISABLED,
        )
        self._btn_undo_connect.pack(side="left", padx=(0, 4))
        ToolTip(self._btn_undo_connect, _(
            "直前の連結操作（自動連結・手動連結・連結の解除）を 1 つ元に戻します。"
            "自動連結 1 回分も 1 操作として戻せます。\n"
            "連結の解除を元に戻すと、その連結は復活します。"
            "何を元に戻したかはログに表示されます。"
        ))

        ttk.Separator(bar, orient="vertical").pack(side="left", fill="y", padx=6, pady=2)

        # -- Fiber exclusion --
        # ── ファイバー除外 ──
        # The exclusion controls share this row with the connection controls
        # and with the save button that writes both, so the whole curation
        # workflow sits in one place, in the order it is saved.
        # 除外の操作部は、連結の操作部および両方を書き出す保存ボタンと同じ行に
        # 置き、キュレーションの操作全体を 1 か所に保存の順序どおり並べる。
        ttk.Label(bar, text=_("除外")).pack(side="left", padx=(4, 6))

        btn_exclude = ttk.Button(
            bar, text=_("選択を除外"), command=self._on_exclude_selected,
        )
        btn_exclude.pack(side="left", padx=(2, 2))
        ToolTip(btn_exclude, _(
            "選択中のファイバーを計測・CSV 出力の対象から外します。\n"
            "Shift クリックで範囲、Ctrl クリックで 1 本ずつ、複数のファイバーを"
            "選べます。「範囲で選択」を使うと、全体像上で囲んだファイバーを"
            "まとめて選べます。選択中のファイバーは全体像に枠で示されるので、"
            "押す前に対象を確認できます。\n"
            "複数選択したまま押した場合、「直前を取消」の 1 回で全部が戻ります。\n"
            "バンドル横の {suffix} への書き出しは「除外・連結を保存」を押したとき"
            "だけ行われます。自動フィルターでは落とせないゴミや走査線アーティファクト"
            "を、全体像で確認しながら除くための機能です。"
        ).format(suffix=EXCLUSION_SUFFIX))

        # Bulk counterpart of "選択を除外", and deliberately a button rather
        # than a view filter. Isolation is a verdict about whether a fiber's
        # whole length was measured, so it has to be decided on the fibers as
        # traced. Re-evaluated at display time it was instead applied to
        # whatever list the views held, including the sub-segments the height
        # filter cuts out of a fibril, whose ends are cuts made by that filter
        # rather than the fiber's own ends. Deciding it once, here, also lets
        # the height filter run on the isolated population afterwards, which a
        # mutually exclusive pair of filters would have made impossible.
        # 「選択を除外」の一括版であり、表示フィルターではなくボタンとしたのは
        # 意図的である。孤立とは「そのファイバーの全長を計測できたか」という判定
        # であり、追跡された状態のファイバーに対して下さなければならない。表示
        # のたびに再評価する方式では、各表示が保持する任意のリスト（高さフィルター
        # がフィブリルから切り出した部分区間を含む）に適用されてしまう。その区間の
        # 端はファイバー本来の端ではなくフィルターが入れた切断面である。ここで
        # 一度だけ判定することにより、孤立ファイバーの母集団に対して高さフィルター
        # を後からかけることもできる。排他の 2 フィルターでは不可能な操作である。
        btn_non_isolated = ttk.Button(
            bar, text=_("非孤立を除外"),
            command=self._on_exclude_non_isolated,
        )
        btn_non_isolated.pack(side="left", padx=(0, 2))
        ToolTip(btn_non_isolated, _(
            "全長を計測できなかったファイバーをまとめて除外し、孤立ファイバー"
            "だけを残します。\n"
            "他のファイバーと交差・接触しているファイバーは、そこで切断されて"
            "全長が不明なため除外されます。\n"
            "画像の端に達しているファイバーも、枠の外へ続いており全長が不明な"
            "ため除外されます。\n"
            "連結器が連結相手を見つけるファイバーも、その先に続きがあるため"
            "除外されます。判定には「自動連結の設定」の値を使います。\n"
            "密な試料では残る本数が 0 に近くなることがあります。全長を計測できた"
            "ファイバーが実際に存在しないという結果であり、不具合ではありません。\n"
            "除外は「選択を除外」と同じ扱いで、「直前を取消」の 1 回で全部が"
            "戻ります。判定は連結前の断片に対して定義されるため、連結済みの"
            "フィブリルがあるときは先に「連結を解除」ですべての連結を解除して"
            "ください。"
        ))

        self._btn_undo_exclusion = ttk.Button(
            bar, text=_("直前を取消"),
            command=self._on_undo_last_exclusion,
        )
        self._btn_undo_exclusion.pack(side="left", padx=(0, 2))
        ToolTip(self._btn_undo_exclusion, _(
            "最後に行った除外を取り消します。繰り返し押すと、追加した逆順に"
            "さかのぼって取り消せます。"
        ))

        # Selects by region rather than excluding by region: the drag only
        # fills the table selection, so the fibers it caught are framed in the
        # overview and can be checked -- and trimmed with ctrl-click -- before
        # "選択を除外" acts on them. Excluding on release would remove fibers
        # nobody had looked at, including a long fibril that merely clips a
        # corner of the rectangle.
        # 範囲で除外するのではなく範囲で選択する。ドラッグは一覧の選択を埋める
        # だけなので、捉えたファイバーは全体像に枠で示され、「選択を除外」が作用
        # する前に確認でき、Ctrl クリックで外すこともできる。離した時点で除外する
        # と、矩形の角をかすめただけの長いフィブリルを含め、誰も確認していない
        # ファイバーまで取り除いてしまう。
        self._btn_region_select = ttk.Button(
            bar, text=_("範囲で選択"), command=self._on_region_select,
        )
        self._btn_region_select.pack(side="left", padx=(0, 2))
        ToolTip(self._btn_region_select, _(
            "押した後、AFM 全体像の上をドラッグして矩形を描くと、その矩形に一部"
            "でもかかったファイバーを一覧で選択します。\n"
            "Ctrl を押しながらドラッグすると、今の選択に追加します。\n"
            "選択されたファイバーは全体像に枠で示されます。確認してから"
            "「選択を除外」を押してください。\n"
            "矩形を 1 つ描くと終わります。取りやめるには Esc キーを押すか、"
            "このボタンをもう一度押してください。"
        ))
        # Esc is bound on the toplevel so it cancels wherever the focus is; the
        # handler does nothing unless a region is being drawn.
        # Esc はトップレベルに束縛し、フォーカスの位置によらず取りやめられるように
        # する。範囲の指定中でなければハンドラは何もしない。
        self.bind("<Escape>", self._on_region_escape, add="+")

        # Named like the neighbouring "自動連結の設定" because it does the same
        # kind of thing: open a window holding this feature's settings and
        # actions. Its earlier name showed the exclusion count, which read as a
        # status label and left users looking elsewhere for the controls it
        # actually holds.
        # 近くの「自動連結の設定」と同じ命名にする。この機能の設定と操作をまとめた
        # ウインドウを開くという点で同種のボタンだからである。以前の名前は除外
        # 件数を表示しており、状態表示のラベルに見えるため、実際にはこのボタンが
        # 持っている操作をユーザーが別の場所に探しに行くことになっていた。
        self._btn_manage_exclusions = ttk.Button(
            bar, text=_("除外設定"),
            command=self._on_manage_exclusions,
        )
        self._btn_manage_exclusions.pack(side="left", padx=(0, 4))
        ToolTip(self._btn_manage_exclusions, _(
            "このデータセットの除外を一覧し、任意の 1 件または全件を解除します。"
            "解除もファイルへ書き出すには、「除外・連結を保存」が必要です。"
        ))

        ttk.Separator(bar, orient="vertical").pack(side="left", fill="y", padx=6, pady=2)

        # One button writes both sidecars, and there is deliberately no way to
        # write only one. Saving them separately let the pair on disk record a
        # combination that was never on screen -- save the connection, turn it
        # off, curate as fragments, save the exclusions, and GUI03 then
        # aggregated 29 whole fibrils where this window was showing 56
        # fragments, with nothing to say so.
        # 1 つのボタンが両方のサイドカーを書き、片方だけを書く手段は意図的に設け
        # ない。別々に保存できると、ディスク上の 2 ファイルが画面上に一度も存在
        # しなかった組み合わせを記録し得る。連結を保存し、OFF にして断片として
        # キュレーションし、除外を保存すると、この画面が 56 本の断片を表示して
        # いるのに GUI03 は 29 本のフィブリルを集計し、それを知らせるものが何も
        # 無かった。
        #
        # It closes the row, after both groups, because it writes both kinds of
        # curation; beside either group alone it would read as saving only
        # that one.
        # 両方のキュレーションを書き出すボタンであるため、2 つのグループの後ろ、
        # 行の末尾に置く。どちらか一方のグループの隣では、その片方だけを保存する
        # ボタンに読めてしまう。
        self._btn_save_curation = ttk.Button(
            bar, text=_("除外・連結を保存"),
            command=self._on_save_curation,
        )
        self._btn_save_curation.pack(side="left", padx=(0, 4))
        ToolTip(self._btn_save_curation, _(
            "現在の除外と連結を、バンドル横の {excluded} と {connect} へ"
            "まとめて書き出します。Fiber Morphology Statistics の「除外を適用」「連結を適用」"
            "がこの 2 ファイルを読み、この画面と同じ母集団を集計します。連結は"
            "どの断片が繋がっているかを書き出し、自動か手動かは区別しません。"
            "除外が 1 件も無い状態で保存すると除外ファイルは削除されます。"
            "未保存の変更があるときだけ押せます。"
        ).format(excluded=EXCLUSION_SUFFIX, connect=CONNECT_SUFFIX))

        # Every button this refresh configures now exists.
        # この更新が設定するボタンはここで全て生成済みである。
        self._refresh_curation_button()

    def _build_main(self) -> None:
        """
        Build the main area that holds the analysis views.
        解析表示を収めるメイン領域を構築する。
        """
        center = ttk.Frame(self)
        center.pack(fill="both", expand=True, padx=8, pady=4)
        self._build_center_pane(center)

    def _build_center_pane(self, parent: ttk.Frame) -> None:
        """
        Build the center pane with the fiber table, AFM overview, and log.
        ファイバー一覧、AFM 全体像、ログを持つ中央ペインを構築する。

        The right side is split vertically into the AFM overview above and log
        below.
        右側はさらに上下分割で AFM 全体像（上）・ログ（下）を配置する。
        """
        horiz = ttk.PanedWindow(parent, orient="horizontal")
        horiz.pack(fill="both", expand=True)

        # -- Fiber table on the left --
        tbl_outer = ttk.Frame(horiz)
        horiz.add(tbl_outer, weight=2)
        tbl_header = ttk.Frame(tbl_outer)
        tbl_header.pack(side="top", fill="x", padx=2, pady=(2, 0))
        ttk.Label(tbl_header, text=_("ファイバー一覧"), font=("", 9, "bold")).pack(side="left", padx=4)
        ttk.Button(tbl_header, text=_("CSVで保存"), command=self._export_csv).pack(side="left", padx=4)
        btn_profiles = ttk.Menubutton(tbl_header, text=_("プロファイルCSV"))
        profiles_menu = tk.Menu(btn_profiles, tearoff=False)
        profiles_menu.add_command(label=_("選択中のファイバー"),
                                  command=self._export_selected_profiles)
        profiles_menu.add_command(label=_("一覧の全ファイバー"),
                                  command=self._export_all_profiles)
        btn_profiles["menu"] = profiles_menu
        btn_profiles.pack(side="left", padx=4)
        ToolTip(btn_profiles, _(
            "高さプロファイル図の元データ（ファイバーに沿った長さと高さ）を、"
            "点ごとに 1 行の CSV に保存します。fiber_index 列は一覧の番号です。"
        ))
        btn_column_help = ttk.Button(tbl_header, text=_("計測値の説明"),
                                     command=self._show_column_help)
        btn_column_help.pack(side="left", padx=4)
        ToolTip(btn_column_help, _(
            "ファイバー一覧の各計測値が何を表すか、どう計算するか、空欄になるのはどんな"
            "ときかを一覧で表示します。列見出しにマウスを乗せても、その値の説明が表示"
            "されます。"
        ))

        # Stop the table's own width request from reaching the paned window.
        # A Treeview asks for the sum of its column widths, which for this many
        # columns is wider than the pane should be and would squeeze the AFM
        # overview and the buttons above it out of the window. The table
        # scrolls horizontally instead, so every column stays reachable and the
        # user can still widen the pane by dragging the sash.
        # テーブル自身の幅要求がペインドウィンドウへ伝わらないようにする。Treeview
        # は列幅の合計を要求するが、この列数ではペインとして適切な幅を超え、AFM
        # 全体像とその上のボタンをウインドウ外へ押し出してしまう。代わりに横
        # スクロールさせることで全列に到達でき、サッシのドラッグで幅を広げることも
        # できる。
        tbl_frame = ttk.Frame(tbl_outer, width=560)
        tbl_frame.pack(fill="both", expand=True, padx=2, pady=2)
        tbl_frame.pack_propagate(False)
        self._build_fiber_table(tbl_frame)
        fit_columns_to_headings(self.fiber_tree)
        HeadingToolTip(self.fiber_tree, {
            column: column_help_tooltip(entry)
            for column, entry in fiber_column_help().items()
        })

        # -- Right side: AFM overview above log --
        right_outer = ttk.Frame(horiz)
        horiz.add(right_outer, weight=5)
        vert = ttk.PanedWindow(right_outer, orient="vertical")
        vert.pack(fill="both", expand=True)

        self._build_afm_overview(vert)
        self._build_log_panel(vert)

    def _build_afm_overview(self, parent: ttk.Frame) -> None:
        """
        Build the AFM overview panel (controls, font sizes, and plot frame).
        AFM 全体像パネル（操作部・フォントサイズ・描画フレーム）を構築する。
        """
        # -- AFM overview, upper row --
        afm_outer = ttk.Frame(parent)
        parent.add(afm_outer, weight=4)

        self._build_afm_controls(afm_outer)
        self._build_afm_font_row(afm_outer)

        # Pack the view-control row before the canvas frame: the canvas expands,
        # so anything packed after it would be squeezed out of the pane.
        # 表示操作行はキャンバスより先にパックする。キャンバスは expand する
        # ため、後からパックすると領域を確保できない。
        self._afm_tb_row = ttk.Frame(afm_outer)
        self._afm_tb_row.pack(side="bottom", fill="x", padx=2, pady=(0, 2))

        self._afm_frame = ttk.Frame(afm_outer)
        self._afm_frame.pack(fill="both", expand=True, padx=2, pady=2)

    def _build_afm_view_controls(self) -> None:
        """
        Build the AFM overview view row: pan/zoom toolbar and view buttons.
        AFM 全体像の表示操作行（Pan/Zoom ツールバーと表示ボタン）を構築する。

        Notes
        -----
        Called after ``_init_figures`` because the toolbar needs the canvas.
        ツールバーはキャンバスを必要とするため、``_init_figures`` の後に呼ぶ。
        """
        row = self._afm_tb_row

        # Pack the custom controls (side="right") BEFORE the toolbar so the
        # toolbar's growable coordinate readout can never squeeze them.
        # ツールバーの座標表示はホバー時に横へ伸びるため、独自コントロールを
        # 先に右側へ確保して押し潰されないようにする。
        ttk.Button(row, text=_("全体表示"),
                   command=self._reset_overview_view).pack(side="right", padx=(8, 0))
        btn_zoom_sel = ttk.Button(row, text=_("選択へズーム"),
                                  command=self._zoom_to_selected)
        btn_zoom_sel.pack(side="right", padx=(8, 0))
        ToolTip(btn_zoom_sel, _(
            "選択中のファイバーが画面いっぱいになるまで拡大します。\n"
            "表示範囲外のファイバーを選んだ場合は自動で表示範囲へ入りますが、\n"
            "拡大率は変わりません。"
        ))
        chk_labels = ttk.Checkbutton(
            row, text=_("番号・枠"),
            variable=self.show_overview_labels_var,
            command=self._on_overview_labels_toggle,
        )
        chk_labels.pack(side="right", padx=(8, 0))
        ToolTip(chk_labels, _(
            "各ファイバーの番号と破線枠の表示を切り替えます。\n"
            "OFF にすると全体像の再描画が目に見えて速くなるため、\n"
            "拡大・移動の操作が重いときに有効です。\n"
            "選択中ファイバーの黄色い枠は常に表示されます。"
        ))

        # Place the toolbar last (side="left", no fill/expand) so it takes only
        # its own width and leaves the rest of the row to the controls above.
        # ツールバーは最後に左寄せで配置し、自分の幅だけ占有して残りを上の
        # コントロールへ渡す。
        # Kept so "範囲で選択" can switch pan/zoom off: both claim a left drag.
        # 「範囲で選択」がパン・ズームを解除できるよう保持する（どちらも左
        # ドラッグを使うため）。
        toolbar_frame, self._afm_toolbar = build_pan_zoom_toolbar(
            row, self._afm_canvas, clam_bg=self._clam_bg)
        toolbar_frame.pack(side="left")

    def _build_afm_controls(self, afm_outer: ttk.Frame) -> None:
        """
        Build AFM overview row 1: title, display mode, and action buttons.
        AFM 全体像 行1（タイトル・表示モード・操作ボタン）を構築する。
        """
        # Row 1: title, display mode, and action buttons.
        afm_header1 = ttk.Frame(afm_outer)
        afm_header1.pack(side="top", fill="x", padx=2, pady=(2, 0))
        ttk.Label(afm_header1, text=_("AFM 全体像"), font=("", 9, "bold")).pack(side="left", padx=4)

        # Display-mode switch: height image (current) vs. color-coded fibers.
        # Same canvas is re-rendered; this is a mode radio, not a separate tab.
        # 表示モード切替：高さ画像（現行）／ファイバー色分け。同一キャンバスを
        # 再描画する（別タブではなくモードラジオ）。
        rb_height = ttk.Radiobutton(
            afm_header1, text=_("高さ"),
            variable=self.overview_mode_var, value=OVERVIEW_MODE_HEIGHT,
            command=self._on_overview_mode_change,
        )
        rb_height.pack(side="left", padx=(6, 0))
        rb_fibers = ttk.Radiobutton(
            afm_header1, text=_("ファイバー色分け"),
            variable=self.overview_mode_var, value=OVERVIEW_MODE_FIBERS,
            command=self._on_overview_mode_change,
        )
        rb_fibers.pack(side="left", padx=(0, 2))
        ToolTip(rb_fibers, _(
            "各ファイバーを個別色で二値化像上に散布表示します。\n"
            "どの骨格がひとつのフィブリルに繋がったかを一目で確認でき、\n"
            "ファイバー連結の結果検証に有効です。"
        ))

        # Action buttons.
        ttk.Button(afm_header1, text=_("画像を保存"),
                   command=self._export_overview).pack(side="left", padx=(10, 4))
        ttk.Button(
            afm_header1, text=_("個別表示"),
            command=self._open_detail_window,
        ).pack(side="left", padx=4)

    def _build_afm_font_row(self, afm_outer: ttk.Frame) -> None:
        """
        Build AFM overview row 2: font sizes, then the height color range.
        AFM 全体像 行2（フォントサイズと、高さのカラー範囲）を構築する。
        """
        # Row 2: four font sizes for title, axis label, ticks, and colorbar,
        # then auto mode and vmin/vmax.
        afm_header2 = ttk.Frame(afm_outer)
        afm_header2.pack(side="top", fill="x", padx=2, pady=(0, 2))

        ttk.Label(afm_header2, text=_("フォントサイズ：タイトル")).pack(side="left", padx=(8, 1))
        self.ent_fs_title = ttk.Entry(afm_header2, width=4, textvariable=self.fs_title_var)
        self.ent_fs_title.pack(side="left", padx=2)
        self._register_unconfirmed_entry(
            self.ent_fs_title,
            lambda: self._fmt_num(self.fs_title),
            self._commit_afm_font_sizes,
        )

        ttk.Label(afm_header2, text=_("軸ラベル")).pack(side="left", padx=(8, 1))
        self.ent_fs_label = ttk.Entry(afm_header2, width=4, textvariable=self.fs_label_var)
        self.ent_fs_label.pack(side="left", padx=2)
        self._register_unconfirmed_entry(
            self.ent_fs_label,
            lambda: self._fmt_num(self.fs_label),
            self._commit_afm_font_sizes,
        )

        ttk.Label(afm_header2, text=_("軸目盛")).pack(side="left", padx=(8, 1))
        self.ent_fs_tick = ttk.Entry(afm_header2, width=4, textvariable=self.fs_tick_var)
        self.ent_fs_tick.pack(side="left", padx=2)
        self._register_unconfirmed_entry(
            self.ent_fs_tick,
            lambda: self._fmt_num(self.fs_tick),
            self._commit_afm_font_sizes,
        )

        ttk.Label(afm_header2, text=_("カラーバー")).pack(side="left", padx=(8, 1))
        self.ent_fs_cbar = ttk.Entry(afm_header2, width=4, textvariable=self.fs_cbar_var)
        self.ent_fs_cbar.pack(side="left", padx=2)
        self._register_unconfirmed_entry(
            self.ent_fs_cbar,
            lambda: self._fmt_num(self.fs_cbar),
            self._commit_afm_font_sizes,
        )

        ttk.Separator(afm_header2, orient="vertical").pack(side="left", fill="y", padx=6, pady=2)

        # Auto checkbox to the left of vmin.
        chk_auto = ttk.Checkbutton(
            afm_header2, text=_("自動"),
            variable=self.auto_vrange_var,
            command=self._on_auto_vrange_toggle,
        )
        chk_auto.pack(side="left", padx=(6, 2))
        ToolTip(chk_auto, _(
            "ON時: 画像ごとに vmin/vmax を自動計算。\n"
            "  vmin = 画像最小値 を切り下げ\n"
            "  vmax = 画像最大値 + 1 を切り上げ\n"
            "OFF時: 入力欄の vmin / vmax を固定使用。"
        ))

        # vmin / vmax use Enter-to-commit entries.
        ttk.Label(afm_header2, text=_("vmin")).pack(side="left", padx=(6, 1))
        self.ent_vmin = ttk.Entry(afm_header2, width=6, textvariable=self.vmin_var)
        self.ent_vmin.pack(side="left", padx=2)
        self._register_unconfirmed_entry(
            self.ent_vmin,
            lambda: self._fmt_num(self.vmin),
            self._commit_vrange,
        )
        ttk.Label(afm_header2, text=_("vmax")).pack(side="left", padx=(4, 1))
        self.ent_vmax = ttk.Entry(afm_header2, width=6, textvariable=self.vmax_var)
        self.ent_vmax.pack(side="left", padx=2)
        self._register_unconfirmed_entry(
            self.ent_vmax,
            lambda: self._fmt_num(self.vmax),
            self._commit_vrange,
        )

    def _build_log_panel(self, parent: ttk.Frame) -> None:
        """
        Build the log panel (save-log button and scrolled text), matching GUI01.
        ログパネル（ログ保存ボタンとスクロール付きテキスト）を GUI01 と同様に構築する。
        """
        # -- Log, lower row: match GUI01 behavior --
        # ── ログ（下段） ── GUI01 と同じ仕様に揃える。
        # Use only a Save Log button in the header, without a LabelFrame.
        # ・LabelFrame は使わず、「ログを保存」ボタンのみをヘッダー行に置く。
        # Keep the text area and scrollbar in the inner log container.
        # ・テキストエリアとスクロールバーは内側コンテナ log_inner にまとめる。
        log_outer = ttk.Frame(parent)
        parent.add(log_outer, weight=1)

        # Put the Save Log button at the left edge of the header row.
        # ログヘッダー行：「ログを保存」ボタンを左端に配置する。
        # The button text and text area make the log context clear without an extra label.
        # ボタンのテキスト自体が「ログを保存」と明示しており、直下のテキスト領域が
        # obviously represents the log, so an additional Log label is unnecessary.
        # ログであることは自明なので、別途「ログ」ラベルは設けない。
        log_header = ttk.Frame(log_outer)
        log_header.pack(side="top", fill="x", padx=2, pady=(2, 2))
        self.btn_save_log = ttk.Button(log_header, text=_("ログを保存"),
                                       command=self.on_save_log)
        self.btn_save_log.pack(side="left")
        self.btn_clear_log = ttk.Button(log_header, text=_("ログをクリア"),
                                        command=self._clear_log)
        self.btn_clear_log.pack(side="left", padx=(4, 0))

        # Inner container for log text and scrollbar.
        log_inner = ttk.Frame(log_outer)
        log_inner.pack(fill="both", expand=True, padx=2, pady=(0, 2))
        self.log_text, _log_vsb = create_scrolled_text(
            log_inner,
            wrap="word",
            state="disabled",
            font=("", 8),
            height=6,
        )

    def _build_fiber_table(self, parent: ttk.Frame) -> None:
        """
        Build the fiber table used for selecting tracked fibers.
        追跡済みファイバーを選択するための一覧テーブルを構築する。
        """
        # Straightness and curvature sit beside the fiber they describe so a
        # user can check them against the rendered fiber; GUI03 only ever shows
        # their pooled distribution, where a wrong value is invisible.
        # 直線度と曲率は、対象のファイバーの隣に並べて表示する。描画されたファイバー
        # と照合して確認できるようにするためである。GUI03 はこれらを集約した分布と
        # してしか示さないため、値が誤っていても気付けない。
        # W, the reliable fraction and the unjudged count say how much each
        # number can be trusted: at what scale the kink rule ran, how much of
        # the line was actually located on the fiber, and how many bends were
        # measured but not judged. p90 is the upper height summary one spike
        # cannot set.
        # W・信頼割合・未判定数は各数値がどれだけ信用できるかを示す。キンク規則が
        # どの尺度で走ったか、線のどれだけを実際に繊維上で位置決めできたか、測った
        # が判定しなかった折れがいくつあるか。p90 は尖塔 1 つでは決まらない高さの
        # 上側要約である。
        cols = ("#", "length (nm)", "median (nm)", "max (nm)", "p90 (nm)",
                "straightness", "curvature (rad/" + UNIT_MICROMETER + ")",
                "EP count", "Kink count",
                "kink density (1/" + UNIT_MICROMETER + ")",
                "unjudged", "W (nm)", "reliable")
        # "extended" gives the Explorer selection the user already knows: drag
        # or shift-click for a range, ctrl-click to add or remove one row. It is
        # what makes "選択を除外" usable on a scan whose debris comes in groups.
        # "extended" は Explorer と同じ選択操作を与える。ドラッグまたは Shift
        # クリックで範囲、Ctrl クリックで 1 行の追加・解除。ゴミがまとまって現れる
        # 走査像で「選択を除外」を実用的にするのはこの操作である。
        self.fiber_tree, _fiber_vsb = create_scrolled_treeview(
            parent, columns=cols, show="headings", selectmode="extended",
            hscroll=True,
        )
        col_widths = {
            "#": 30, "length (nm)": 65, "median (nm)": 70, "max (nm)": 70,
            "p90 (nm)": 65,
            # Wide enough for the whole heading: a clipped "curvature (rad/µ"
            # reads as a broken widget rather than as a unit.
            # 見出し全体が収まる幅にする。"curvature (rad/µ" と切れると、単位では
            # なくウィジェットの不具合に見えるため。
            "straightness": 75, "curvature (rad/" + UNIT_MICROMETER + ")": 118,
            "EP count": 55, "Kink count": 65,
            "kink density (1/" + UNIT_MICROMETER + ")": 118,
            "unjudged": 60, "W (nm)": 60, "reliable": 60,
        }
        for col in cols:
            self.fiber_tree.heading(col, text=col)
            self.fiber_tree.column(col, width=col_widths[col], anchor="center")
        self.fiber_tree.bind("<<TreeviewSelect>>", self._on_fiber_select)

    # =========================================================================
    # matplotlib figure initialization
    # =========================================================================

    def _init_figures(self) -> None:
        """
        Initialize the AFM overview matplotlib figure.
        AFM 全体像用の matplotlib Figure を初期化する。
        """

        # Only the AFM overview remains in the main window.
        # AFM 全体像（メインウインドウに残るのはこれだけ）。
        self._afm_fig = plt.Figure(figsize=(6.0, 6.0), dpi=90)
        self._afm_ax  = self._afm_fig.add_subplot(111)
        self._afm_ax.axis("off")
        self._afm_canvas = FigureCanvasTkAgg(self._afm_fig, master=self._afm_frame)
        self._afm_canvas.get_tk_widget().pack(fill="both", expand=True)
        # What the last full draw saved for redrawing only the selection
        # highlights (`_on_overview_drawn`); `None` until the first draw.
        # 選択ハイライトだけを描き直すために直近の全面描画が保存したもの
        # （`_on_overview_drawn`）。最初の描画までは `None`。
        self._afm_blit_background = None
        self._afm_canvas.mpl_connect("draw_event", self._on_overview_drawn)

        # Store the overview colorbar so redraws can remove and recreate it.
        # AFM 全体像のカラーバー参照（再描画のたびに remove して作り直す）。
        self._afm_cbar = None

        # Call tight_layout only once at initialization because it is expensive.
        # tight_layout は初期化時に1回だけ呼ぶ（描画のたびに呼ぶのは高コスト）。
        self._afm_fig.tight_layout(pad=0.5)

        # The pan/zoom toolbar needs the canvas, so build its row now.
        # Pan/Zoom ツールバーはキャンバスを必要とするため、ここで行を構築する。
        self._build_afm_view_controls()

    # =========================================================================
    # Logging
    # =========================================================================
    # _log is inherited from ui_tools.LogMixin.

    # =========================================================================
    # Unconfirmed-entry mechanism, equivalent to GUI01 / GUI02
    # =========================================================================
    # Each Entry compares the displayed text with committed internal state on KeyRelease.
    # 各 Entry は「内部状態 (self.* の値) と入力欄テキストが一致しているか」を
    # evaluate on each KeyRelease event.
    # KeyRelease のたびに評価する。
    # A mismatch gets the unconfirmed style, and Enter commits all entries in the registry.
    # 不一致なら未確定スタイル (薄青) を当て、Enter で同じ登録簿上の全未確定 Entry の
    # callbacks at once into internal state.
    # commit_cb がまとめて呼ばれて内部状態に一括反映される。
    # Focus-out intentionally does not commit values.
    # フォーカスアウトでは確定しない（Enter のみが確定動作）。
    # FiberDetailWindow uses its own registry, selected by the registry argument.
    # FiberDetailWindow は独自の登録簿を持ち、registry 引数で切り替えて利用する。
    #
    # Shared implementation is centralized in ui_tools.UnconfirmedEntryMixin.
    # 共通実装は ui_tools.UnconfirmedEntryMixin に集約済み。
    # _fmt_num / _register_unconfirmed_entry / _commit_all_unconfirmed /
    # _refresh_all_entry_states は Mixin から継承する。

    def _commit_scale_um(self) -> bool:
        """
        Commit the scale in micrometers and reload if the value changed.
        スケール (µm) を確定し、値が変化していれば再読み込みする。
        """
        old_scale = self.scale_um

        def _on_success():
            """
            Reload the dataset after a committed scale change.
            確定済みスケール変更後にデータセットを再読み込みする。
            """
            # Reload only when a dataset exists and the committed scale changed.
            # 値が変化していてデータが読み込まれていれば再解析する。
            if abs(self.scale_um - old_scale) > 1e-9 \
                    and self.current_stem and self.current_image is not None:
                self._log(
                    (_("スケール変更") + " ({old} → {new} µm): "
                     + _("ファイバーを再解析します...")).format(
                        old=self._fmt_num(old_scale), new=self._fmt_num(self.scale_um)
                    )
                )
                self._overview_bg_drawn = False
                self._reload_current_file()

        return self._commit_float_fields(
            [(self.ent_scale_um, "scale_um", "scale_um")],
            validator=lambda v: None if v["scale_um"] > 0
            else _("スケール") + " (µm) " + _("には正の数値を入力してください。"),
            on_success=_on_success,
        )

    def _commit_scale_y_um(self) -> bool:
        """
        Commit the optional Y (height) scale and reload if the value changed.
        任意の Y（高さ）スケールを確定し、値が変化していれば再読み込みする。

        An empty field commits ``None``, meaning the Y size follows the X size
        (square scan); a non-empty field must be a positive number. Handled
        separately from `_commit_scale_um` because the shared
        `_commit_float_fields` helper cannot express the empty-means-default
        case.
        空欄は ``None`` を確定し、Y サイズが X サイズに従う（正方スキャン）こと
        を意味する。非空欄は正の数であること。空欄を既定値として扱う仕様は共有
        ヘルパー `_commit_float_fields` では表現できないため別実装とする。
        """
        old_scale_y = self.scale_y_um
        raw = self.ent_scale_y_um.get().strip()
        if raw == "":
            self.scale_y_um = None
            committed = ""
        else:
            try:
                value = float(raw)
            except ValueError:
                messagebox.showerror(_("エラー"), _("数値を入力してください"))
                return False
            if not (value > 0):
                messagebox.showerror(
                    _("エラー"),
                    _("スケール") + " (µm) " + _("には正の数値を入力してください。"),
                )
                return False
            self.scale_y_um = value
            committed = self._fmt_num(value)
        rewrite_entries(((self.ent_scale_y_um, committed),))
        mark_entry_state(self.ent_scale_y_um, committed)
        # Re-show the "= X" ghost when the field committed back to empty.
        # 空欄に確定した場合は "= X" ゴーストを再表示する。
        self._refresh_scale_y_placeholder()
        # Reload only when the committed Y scale changed and a dataset exists.
        # Y スケールが変化していてデータが読み込まれている場合のみ再解析する。
        changed = (old_scale_y is None) != (self.scale_y_um is None) or (
            old_scale_y is not None and self.scale_y_um is not None
            and abs(old_scale_y - self.scale_y_um) > 1e-9
        )
        if changed and self.current_stem and self.current_image is not None:
            self._log(_("Y スケール変更: ファイバーを再解析します..."))
            self._overview_bg_drawn = False
            self._reload_current_file()
        return True

    def _refresh_scale_y_placeholder(self, _event=None) -> None:
        """
        Show or hide the "= X" ghost on the Y (height) scale field.
        Y（高さ）スケール欄の "= X" ゴーストの表示/非表示を切り替える。

        The ghost tells the user that a blank Y follows X (square scan, see
        `afm_nanofiber_analyzer.ui_tools.scale_xy_um`); when it is shown is decided by
        `afm_nanofiber_analyzer.ui_tools.refresh_entry_placeholder`.
        ゴーストは、空の Y が X に従う（正方スキャン、`afm_nanofiber_analyzer.ui_tools.scale_xy_um`
        参照）ことを示す。表示する条件は `afm_nanofiber_analyzer.ui_tools.refresh_entry_placeholder`
        が決める。
        """
        refresh_entry_placeholder(self.ent_scale_y_um, self._scale_y_ph)

    def _scale_xy_um(self) -> tuple:
        """
        Return the (X, Y) scan size in micrometers; Y falls back to X when unset.
        走査範囲 (X, Y) を µm で返す。Y 未設定時は X にフォールバックする。
        """
        return scale_xy_um(self.scale_um, self.scale_y_um)

    def _on_unit_changed(self) -> None:
        """
        Handle tick-unit changes without rerunning fiber analysis.
        軸目盛単位の変更時に、解析を再実行せず表示だけ更新する。
        """
        if self.current_image is None:
            return
        # Tick-unit changes invalidate the cached background, including axis labels.
        # 軸目盛変更は背景キャッシュ（軸ラベル含む）を無効化する。
        self._overview_bg_drawn = False
        fiber = self._current_fiber()
        self._draw_overview(selected_fiber=fiber)
        # Redraw the detail image if open; profiles are fixed in nanometers.
        # 個別表示が開いていれば拡大像を再描画（プロファイルは nm 固定なので不要）。
        if self._detail_window_alive():
            try:
                self._detail_window.redraw_fiber_only()
            except Exception:
                pass

    # ---------- Save log ----------
    def on_save_log(self) -> None:
        """
        Save the log text box through the shared log-save helper.
        共通のログ保存ヘルパーでログテキストボックスの内容を保存する。
        """
        save_text_widget_log(
            self,
            self.log_text,
            initial_dir=self._default_save_dir(),
            initialfile="log.txt",
            log_cb=self._log,
            success_message=_("ログ保存: {path}"),
            error_title=_("ログ保存失敗"),
        )

    # ---------- Scale conversion utilities ----------
    def _get_scale_nm(self) -> float:
        """
        Return the committed scale in nanometers for internal processing.
        内部処理用に、確定済みスケールを nm 単位で返す。
        """
        sc = self.scale_um if self.scale_um > 0 else DEFAULT_IMAGE_SIZE_UM
        return sc * 1000.0

    def _get_extent_scale_xy_and_unit(self) -> tuple:
        """
        Return per-axis extent scales and the shared unit label.
        軸別の extent スケールと共通の単位ラベルを返す。

        X uses the width scale and Y the height scale, so rectangular scans and
        non-square pixel grids draw with the correct physical aspect. The input
        fields are fixed in micrometers; nanometer display multiplies by 1000.
        X は幅スケール、Y は高さスケールを使い、矩形スキャンや非正方ピクセル格子
        を正しい物理アスペクトで描画する。入力欄は µm 固定で、nm 表示では 1000 倍する。
        """
        return extent_scales_xy_and_unit(*self._scale_xy_um(), self.unit_var.get())

    def _commit_vrange(self) -> bool:
        """
        Validate and commit vmin and vmax together.
        vmin / vmax をまとめて検証・確定する。
        """
        def _on_success():
            """
            Redraw overview and detail image after vmin/vmax commit.
            vmin/vmax 確定後に全体像と個別拡大像を再描画する。
            """
            # Redraw the AFM overview and any open detail image.
            # AFM全体像 + 個別表示拡大像を再描画する。
            if self.current_image is not None:
                self._overview_bg_drawn = False
                self._rebuild_overview_bg()
                fiber = self._current_fiber()
                if fiber is not None:
                    self._draw_overview(selected_fiber=fiber)
                    self._update_detail_window(fiber)
                else:
                    self._afm_canvas.draw_idle()

        return self._commit_float_fields(
            [
                (self.ent_vmin, "vmin", "vmin"),
                (self.ent_vmax, "vmax", "vmax"),
            ],
            validator=lambda v: None if v["vmax"] >= v["vmin"]
            else _("vmin は vmax 以下にしてください。"),
            on_success=_on_success,
        )

    def _commit_filter_range(self) -> bool:
        """
        Validate and commit the height-filter minimum and maximum.
        高さフィルターの min/max をまとめて検証・確定する。
        """
        def _on_success():
            """
            Reapply the height filter after range commit when enabled.
            有効時は範囲確定後に高さフィルターを再適用する。
            """
            if self.filter_enabled_var.get() and self.current_image is not None:
                self._apply_filter()

        return self._commit_float_fields(
            [
                (self.ent_filter_min, "filter_min", "filter_min"),
                (self.ent_filter_max, "filter_max", "filter_max"),
            ],
            validator=lambda v: None if v["filter_min"] < v["filter_max"]
            else _("最小値 < 最大値 となるように入力してください。"),
            on_success=_on_success,
        )

    def _commit_afm_font_sizes(self) -> bool:
        """
        Validate and commit the four AFM overview font sizes.
        AFM 全体像の 4 種類のフォントサイズをまとめて検証・確定する。
        """
        def _on_success():
            """
            Redraw the overview after AFM font-size commit.
            AFM フォントサイズ確定後に全体像を再描画する。
            """
            # Redraw only the AFM overview; detail image and profile are unaffected.
            # AFM全体像のみ再描画（拡大像・プロファイルには効かない）。
            if self.current_image is not None:
                self._overview_bg_drawn = False
                fiber = self._current_fiber()
                self._draw_overview(selected_fiber=fiber)

        def _check(v):
            """
            Validate AFM overview font-size ranges.
            AFM 全体像のフォントサイズ範囲を検証する。
            """
            if not all(1 <= v[k] <= 60
                       for k in ("fs_title", "fs_label", "fs_tick", "fs_cbar")):
                return _("フォントサイズは 1〜60 の範囲で入力してください。")
            return None

        return self._commit_float_fields(
            [
                (self.ent_fs_title, "fs_title", "title"),
                (self.ent_fs_label, "fs_label", "label"),
                (self.ent_fs_tick,  "fs_tick",  "tick"),
                (self.ent_fs_cbar,  "fs_cbar",  "cbar"),
            ],
            validator=_check,
            on_success=_on_success,
        )

    def _reload_current_file(self) -> None:
        """
        Re-analyze the loaded dataset after a setting such as scale changed.
        スケールなどの設定変更に合わせて、読み込み済みデータセットを再解析する。

        Notes
        -----
        This is not a dataset switch, so it does not go through
        `_on_open_file`: that path asks whether to save unsaved exclusions
        before replacing them, which is right when leaving a dataset and wrong
        here. The dataset stays loaded and its exclusions stay with it, so
        turning fiber connection on, changing the scale, or editing the
        connection parameters carries the curation through untouched.
        これはデータセットの切替ではないため `_on_open_file` を経由しない。同
        メソッドは未保存の除外を置き換える前に保存の可否を尋ねるが、それはデータ
        セットから離れるときに正しい処理であり、ここでは誤りである。データセットは
        読み込まれたままで除外もそれに付随するので、自動連結の実行、スケール
        変更、連結パラメータの編集は、いずれもキュレーションをそのまま引き継ぐ。
        """
        if not self.current_stem or self.current_image is None:
            return
        if self.is_running:
            self._log(_("読み込み中です。しばらくお待ちください。"))
            return
        self._start_analysis(self.current_stem, reuse_exclusions=True)

    # =========================================================================
    # Automatic value helpers
    # =========================================================================
    # vmin/vmax auto calculation is centralized in ui_tools.py and shared by GUI02/GUI04.
    # 注: vmin/vmax の自動計算 (compute_auto_vrange) は ui_tools.py に集約済み。
    # GUI02 and GUI04 share the same helper function.
    # GUI02 / GUI04 で同じ関数を共有する。
    # ylim auto calculation stays here because it is specific to GUI04 profiles.
    # ylim の自動計算は GUI04 固有のロジックのためここに残す。

    def _compute_auto_ylim(self, fiber: Fiber) -> int:
        """
        Compute an automatic profile Y-axis upper limit from a fiber.
        ファイバープロファイルから Y 軸上限を自動計算する。

        The upper limit is ``ceil(max(height) + 1)`` with a default fallback.
        上限は ``ceil(max(height) + 1)`` とし、失敗時は既定値に戻す。
        """
        if fiber is None or len(fiber.height) == 0:
            return int(math.ceil(DEFAULT_HEIGHT_YLIM))
        try:
            mx = float(np.nanmax(fiber.height))
        except (ValueError, TypeError):
            return int(math.ceil(DEFAULT_HEIGHT_YLIM))
        return int(math.ceil(mx + 1.0))

    # =========================================================================
    # Opening a bundle
    # =========================================================================

    def _default_save_dir(self) -> str:
        """
        Return the folder of the bundle last opened, for save dialogs.
        保存ダイアログ用に、最後に開いたバンドルのフォルダを返す。
        """
        return self.folder_path or os.getcwd()

    def _on_open_file(self) -> None:
        """
        Ask for a GUI01 bundle and open it.
        GUI01 のバンドルを選ばせて開く。
        """
        if self.is_running:
            self._log(_("読み込み中です。しばらくお待ちください。"))
            return
        # Opening another bundle leaves the current dataset, so its unsaved
        # curation is offered first, before the dialog is shown.
        # 別のバンドルを開くと現在のデータセットを離れるため、ダイアログを出す前に
        # 未保存のキュレーションの扱いを確認する。
        if not self._confirm_unsaved_curation():
            return
        # Start in the folder of the bundle open now: a window GUI01 started
        # is a new process, in which the dialog remembers no earlier folder.
        # 現在開いているバンドルのフォルダから始める。GUI01 が起動したウインドウは
        # 新しいプロセスであり、ダイアログは以前のフォルダを覚えていない。
        dialog_kwargs = {}
        if self.folder_path:
            dialog_kwargs["initialdir"] = self.folder_path
        path = filedialog.askopenfilename(
            title=_("GUI01 のバンドルを開く"),
            filetypes=[(_("バンドル"), "*" + BUNDLE_EXT)],
            **dialog_kwargs,
        )
        if not path:
            return
        self.open_bundle(path)

    def open_bundle(self, path: str) -> None:
        """
        Open one GUI01 bundle, chosen in the dialog or handed over by GUI01.
        ダイアログで選んだ、または GUI01 から渡された GUI01 バンドルを 1 つ開く。

        Parameters
        ----------
        path
            ``.b2z`` bundle written by GUI01.
            GUI01 が書き出した ``.b2z`` バンドル。

        Notes
        -----
        The bundle is checked for the keys GUI04 reads before anything of the
        current dataset is replaced, so a file that cannot be opened leaves
        the dataset on screen as it was. Unsaved curation is asked about by
        the caller: `_on_open_file` before its dialog, while a window started
        with a bundle has nothing loaded yet.
        現在のデータセットを何も置き換えないうちに、GUI04 が読むキーがバンドルに
        揃っているかを確かめる。開けないファイルでは、画面上のデータセットは元の
        まま残る。未保存のキュレーションの確認は呼び出し側が行う。`_on_open_file`
        はダイアログの前に確認し、バンドルを渡されて起動したウインドウにはまだ何も
        読み込まれていない。
        """
        path = os.path.abspath(path)
        name = os.path.basename(path)
        if not path.lower().endswith(BUNDLE_EXT) or not os.path.isfile(path):
            messagebox.showerror(
                _("エラー"),
                _("GUI01 のバンドル ({ext}) ではないか、ファイルが見つかりません: {path}").format(
                    ext=BUNDLE_EXT, path=path,
                ),
                parent=self,
            )
            return
        # A file that cannot be read reports every key as missing.
        # 読めないファイルでは全キーが欠けていると報告される。
        ok, missing = bundle_has_keys(path, REQUIRED_BUNDLE_KEYS)
        if not ok:
            message = _(
                "このバンドルは開けません。ファイルを読めないか、GUI04 が読むデータが"
                "不足しています: {missing}"
            ).format(missing=", ".join(missing))
            self._log("{0}: {1}".format(name, message))
            messagebox.showerror(_("エラー"), message, parent=self)
            return

        # Opening the bundle that is already loaded reads it again from disk,
        # which is how curation saved from another window is brought in; the
        # unsaved curation of this window was asked about before the dialog.
        # 読み込み済みのバンドルを開くと、ディスクから読み直す。別のウインドウで
        # 保存したキュレーションを取り込む方法がこれである。このウインドウの未保存
        # のキュレーションは、ダイアログの前に確認済みである。
        stem = path[: -len(BUNDLE_EXT)]

        # Curation saved before the bundle was re-analyzed names pixels of a
        # skeleton the bundle no longer holds, and `measure_bundle` refuses
        # it. Asking here, before anything of the current dataset is
        # replaced, lets the user open the bundle without it and curate again,
        # while "no" leaves the window as it was.
        # バンドルを再解析する前に保存したキュレーションは、バンドルがもう持たない
        # 細線化画像の画素を指しており、`measure_bundle` はそれを拒否する。現在の
        # データセットを何も置き換えないうちにここで尋ね、ユーザーがそれを使わずに
        # 開いてキュレーションし直せるようにする。「いいえ」ではウインドウは元の
        # ままである。
        ignore_saved_curation = False
        if self._saved_curation_is_stale(stem):
            if not messagebox.askyesno(
                _("保存済みのキュレーション"),
                _("{name} の除外・連結の記録は、このバンドルを解析し直す前の細線化"
                  "画像に対して保存されたもので、今の細線化画像とは合いません。"
                  "そのまま適用すると、別の場所の繊維を除外・連結してしまいます。\n\n"
                  "記録を使わずに開きますか？記録のファイルは、キュレーションを保存"
                  "するまでそのまま残ります。").format(
                    name=name),
                parent=self,
            ):
                self._log(_("読み込みを中止しました: {name}").format(name=name))
                return
            ignore_saved_curation = True
            self._log(_(
                "保存済みの除外・連結の記録が今の細線化画像と合わないため、"
                "使わずに開きます: {name}"
            ).format(name=name))

        # A region drawn for the dataset being left would select in the next.
        # 離れるデータセットのために始めた範囲指定が次のデータセットで選択しない
        # ようにする。
        self._end_region_select()
        self.folder_path = os.path.dirname(path)
        self._start_analysis(
            stem, reuse_exclusions=False,
            ignore_saved_curation=ignore_saved_curation,
        )

    def _saved_curation_is_stale(self, stem: str) -> bool:
        """
        Report whether a dataset's saved curation belongs to another skeleton.
        データセットの保存済みキュレーションが別の細線化画像のものかを返す。

        Parameters
        ----------
        stem
            Dataset stem about to be opened.
            これから開くデータセットの stem。

        Returns
        -------
        bool
            True when the connection sidecar records a skeleton digest that
            differs from the bundle's skeleton now.
            連結サイドカーが記録する細線化画像のダイジェストが、バンドルの今の
            細線化画像と異なるとき True。

        Notes
        -----
        The connection sidecar is the one that records the skeleton
        (`ConnectionPlan.skeleton_digest`), and GUI04 always writes it with
        the exclusion sidecar, so it stands for both. A sidecar that cannot be
        read, or one without a digest, is left to the load path, which
        reports it as before.
        細線化画像を記録しているのは連結サイドカー（`ConnectionPlan.skeleton_digest`）
        であり、GUI04 は常に除外サイドカーと一緒に書くため、両方を代表する。
        読めないサイドカーやダイジェストの無いサイドカーは、従来どおり報告する
        読み込みの経路に任せる。
        """
        try:
            plan = load_connect_plan(connect_path_for(stem + BUNDLE_EXT))
        except Exception:
            return False
        if plan is None or not plan.skeleton_digest:
            return False
        try:
            skeleton = load_bundle(
                stem + BUNDLE_EXT, keys=["skeletonized"],
            )["skeletonized"]
        except Exception:
            return False
        return skeleton_digest(skeleton) != plan.skeleton_digest

    def _report_scale_override(
        self, stem: str, recorded: Tuple[float, float],
    ) -> None:
        """
        Say when a re-analysis measures at a scale other than the recorded one.
        再解析が記録と異なるスケールで計測するとき、そのことを伝える。

        Parameters
        ----------
        stem
            Dataset being re-analyzed.
            再解析するデータセット。
        recorded
            ``(x_um, y_um)`` scan size the bundle records.
            バンドルに記録された走査範囲 ``(x_um, y_um)``。

        Notes
        -----
        The entered scale sets every length, but the centerline is placed and
        the kinks are judged in the geometry `afm_nanofiber_analyzer.measure` reads from the
        bundle (`bundle_schema.pixel_aspect_from_meta`), because the stored
        kinks were judged there. A scale with the recorded aspect only rescales
        the lengths; one with another aspect measures the lengths in a geometry
        the centerline and the kinks were not placed in, so that case is warned
        about in a dialog as well as the log, once per dataset and scale.
        入力したスケールはすべての長さを決めるが、中心線の配置とキンクの判定は、
        `afm_nanofiber_analyzer.measure` がバンドルから読む幾何（`bundle_schema.pixel_aspect_from_meta`）
        で行う。保存されたキンクがその幾何で判定されたためである。記録と同じ縦横比の
        スケールは長さを拡大縮小するだけだが、縦横比の異なるスケールでは、中心線と
        キンクを置いた幾何とは別の幾何で長さを測ることになる。そこでその場合は、
        データセットとスケールの組ごとに 1 回、ログに加えてダイアログでも警告する。
        """
        rec_x, rec_y = recorded
        x = self.scale_um
        y = self.scale_y_um if self.scale_y_um is not None else x
        if (math.isclose(x, rec_x, rel_tol=1e-9)
                and math.isclose(y, rec_y, rel_tol=1e-9)):
            return
        self._log(_(
            "バンドルに記録された走査範囲 {rx}×{ry} µm ではなく、入力されたスケール "
            "{x}×{y} µm で計測します。"
        ).format(rx=self._fmt_num(rec_x), ry=self._fmt_num(rec_y),
                 x=self._fmt_num(x), y=self._fmt_num(y)))
        if math.isclose(y / x, rec_y / rec_x, rel_tol=1e-6):
            return
        message = _(
            "入力したスケールの縦横比（Y/X = {new}）が、バンドルに記録された走査範囲の"
            "縦横比（Y/X = {rec}）と異なります。長さは入力したスケールで測りますが、"
            "中心線の位置とキンクの判定は解析時の幾何のまま変わりません。そのため長さと"
            "キンクが別の縦横比に基づくことになります。"
        ).format(new=f"{y / x:.4g}", rec=f"{rec_y / rec_x:.4g}")
        self._log(message)
        key = (stem, x, y)
        if self._scale_override_warned != key:
            self._scale_override_warned = key
            messagebox.showwarning(_("スケールの縦横比"), message, parent=self)

    def _start_analysis(self, stem: str, reuse_exclusions: bool = False,
                        ignore_saved_curation: bool = False) -> None:
        """
        Run the analysis for one dataset in a worker thread.
        1 つのデータセットの解析をワーカースレッドで実行する。

        Parameters
        ----------
        stem
            Dataset stem to analyze.
            解析対象データセットの stem。
        reuse_exclusions
            Whether to carry the in-memory exclusion set through instead of
            reading the sidecar. True when re-analyzing the dataset that is
            already loaded.
            サイドカーを読み直す代わりに、メモリ上の除外集合を引き継ぐかどうか。
            既に読み込まれているデータセットを再解析する場合は True。
        ignore_saved_curation
            Whether to open a dataset without reading its sidecars, because
            the user chose to after `_saved_curation_is_stale` found them
            recorded against another skeleton. Only for a dataset switch.
            サイドカーを読まずにデータセットを開くかどうか。
            `_saved_curation_is_stale` が別の細線化画像に対する記録だと判定し、
            ユーザーがそれを選んだ場合に True。データセット切替のときだけ使う。

        Notes
        -----
        Re-analyzing the loaded dataset must not touch its exclusions. They
        belong to the dataset, which is not being left, and saving is a
        deliberate act, so the set lives in memory until the user saves it.
        Reading the sidecar here would replace that set with what is on disk —
        nothing, for curation that has not been saved — and connecting or
        changing the scale would silently undo the user's work.
        読み込み済みデータセットの再解析は、その除外に手を触れてはならない。除外は
        データセットに属し、そのデータセットから離れるわけではない。また保存は
        意図的な操作であるため、集合はユーザーが保存するまでメモリ上に存在する。
        ここでサイドカーを読むと、その集合がディスク上の内容（未保存のキュレーション
        なら「何も無い」）で置き換えられ、連結やスケールの変更がユーザーの作業を
        黙って取り消してしまう。
        """
        self.is_running = True

        # Opening a dataset defaults the scale to the bundle's recorded scan
        # size so fiber lengths are reproduced from the bundle alone. Both axes
        # are adopted: a distinct Y size keeps a rectangular scan, an equal one
        # leaves the Y entry empty (square scan). A re-analysis keeps the scale
        # the user committed in the entries, which overrides the recorded size
        # (below); for a bundle without a recorded scan size the user is asked
        # for it (further below).
        # データセットを開くときは、スケールをバンドル記録の走査範囲で既定化し、
        # ファイバー長をバンドル単体で再現する。両軸を採用し、Y が異なれば矩形
        # スキャン、等しければ Y 欄は空（正方スキャン）とする。再解析では、
        # ユーザーが入力欄で確定したスケールを保ち、記録された走査範囲より優先する
        # （下記）。走査範囲未記録のバンドルではユーザーに入力させる（さらに下記）。
        recorded = read_scan_size_from_bundle(stem + BUNDLE_EXT)
        if recorded is not None and reuse_exclusions:
            self._report_scale_override(stem, recorded)
        elif recorded is not None:
            rec_x, rec_y = recorded
            new_scale_y = rec_y if abs(rec_y - rec_x) > 1e-9 else None
            x_changed = abs(rec_x - self.scale_um) > 1e-9
            y_changed = (new_scale_y is None) != (self.scale_y_um is None) or (
                new_scale_y is not None and self.scale_y_um is not None
                and abs(new_scale_y - self.scale_y_um) > 1e-9
            )
            if x_changed or y_changed:
                self.scale_um = rec_x
                self.scale_um_var.set(self._fmt_num(self.scale_um))
                self.scale_y_um = new_scale_y
                self.scale_y_um_var.set(
                    "" if new_scale_y is None else self._fmt_num(new_scale_y)
                )
                # Refresh the "= X" ghost after mirroring the recorded Y size.
                # 記録された Y サイズを反映した後に "= X" ゴーストを更新する。
                self._refresh_scale_y_placeholder()
                if new_scale_y is None:
                    self._log(
                        (_("バンドル記録のスケール {scale} µm を使用します。")).format(
                            scale=self._fmt_num(self.scale_um)
                        )
                    )
                else:
                    self._log(
                        (_("バンドル記録のスケール {x}×{y} µm を使用します。")).format(
                            x=self._fmt_num(self.scale_um),
                            y=self._fmt_num(new_scale_y),
                        )
                    )
        elif not reuse_exclusions:
            # A bundle that records no scan size would otherwise be measured at
            # whatever the scale fields hold from the dataset opened before, so
            # its lengths would depend on the order the files were opened in.
            # The user states the scale for this dataset instead. A re-analysis
            # keeps the value the user has just committed.
            # 走査範囲を記録していないバンドルは、そのままでは直前に開いた
            # データセットのスケール欄の値で計測され、長さがファイルを開いた順序で
            # 変わってしまう。そこで、このデータセットのスケールをユーザーに入力
            # させる。再解析では、ユーザーが確定したばかりの値をそのまま使う。
            value = simpledialog.askfloat(
                _("スケールの入力"),
                _("このバンドルには走査範囲が記録されていません。"
                  "画像の X（幅）方向の実寸を µm で入力してください。"
                  "Y は X と同じ（正方スキャン）として扱います。"
                  "矩形スキャンの場合は、読み込み後に Y 欄へ入力してください。"),
                initialvalue=self.scale_um, minvalue=1e-9, parent=self,
            )
            if value is None:
                self.is_running = False
                self._log(_("スケールが入力されなかったため、読み込みを中止しました。"))
                return
            self.scale_um = float(value)
            self.scale_um_var.set(self._fmt_num(self.scale_um))
            self.scale_y_um = None
            self.scale_y_um_var.set("")
            self._refresh_scale_y_placeholder()
            self._log(_(
                "このバンドルには走査範囲が記録されていないため、入力されたスケール "
                "{scale} µm（正方スキャン）で計測します。"
            ).format(scale=self._fmt_num(self.scale_um)))

        # Use committed internal scale, not unconfirmed Entry text. While an
        # Entry is unconfirmed, the old committed value remains active.
        # スケールは入力欄の未確定文字列ではなく内部の確定済み値を参照し、
        # Enter で確定するまでは従来値を使う。
        scale_um = self.scale_um
        # measure_bundle takes micrometers. Derive the worker value from
        # _get_scale_nm() to keep its non-positive-input fallback semantics.
        # measure_bundle は µm 単位を受け取る。非正値入力時のフォールバック挙動を
        # 維持するため、ワーカーへ渡す値は _get_scale_nm() から導出する。
        worker_scale_um = self._get_scale_nm() / 1000.0
        # None lets measure_bundle reuse the X scale for Y (square scan).
        # None なら measure_bundle が Y に X スケールを流用する（正方スキャン）。
        worker_scale_y_um = self.scale_y_um

        # A dataset switch adopts the incoming bundle's saved connection
        # settings before the state is captured, so the analysis about to run
        # is the one its sidecar describes. A re-analysis must not: it is
        # started by the very toggle or parameter edit that would be undone.
        # データセット切替では、状態を確定する前に読み込むバンドルの保存済み連結
        # 設定を採用し、これから走る解析をサイドカーが記述するものと一致させる。
        # 再解析では行わない。再解析はまさにその切替やパラメータ編集によって開始
        # されるため、ここで読み直すとそれを取り消してしまう。
        if not reuse_exclusions:
            # Taken before the sidecars are read, so a write that lands in
            # between makes the save ask rather than overwrite unasked.
            # サイドカーを読む前に取る。その間に書き込みがあっても、保存時に黙って
            # 上書きせず確認が出るようにするためである。
            self._pending_sidecar_snapshot = (stem, read_sidecar_snapshot(stem))
            self._pending_stale_curation = ignore_saved_curation
            if ignore_saved_curation:
                # Unconnected, as for a bundle without a sidecar; the file on
                # disk is left as it is (see `_stale_curation`).
                # サイドカーの無いバンドルと同じく未連結で始める。ディスク上の
                # ファイルはそのまま残す（`_stale_curation` を参照）。
                self.connect_plan = ConnectionPlan(params=self.connect_params)
                self._connect_saved_key = plan_state_key(None)
            else:
                self._restore_connect_plan(stem)

        # Capture the connection result now so the worker is not affected by
        # later edits; `ConnectionPlan` is immutable, so sharing it is safe.
        # 後続の編集の影響を受けないよう連結結果をここで確定する。
        # `ConnectionPlan` は不変なので共有して安全である。
        worker_plan = self.connect_plan

        # Resolve the exclusions before starting the worker, so the anchors
        # reach measure_bundle and are applied to the fragments before
        # reconnection. Re-analyzing the loaded dataset carries the in-memory
        # set through; only a dataset switch reads the sidecar. A broken
        # sidecar is reported and treated as no exclusions for this session
        # only; it is not overwritten until the user changes something, so a
        # hand-edited file can still be repaired.
        # 除外はワーカー開始前に確定させる。アンカーを measure_bundle へ渡し、
        # 再結合より前に断片へ適用させるためである。読み込み済みデータセットの
        # 再解析ではメモリ上の集合を引き継ぎ、サイドカーを読むのはデータセット
        # 切替のときだけとする。壊れたサイドカーは報告した上で、このセッションに
        # 限り除外なしとして扱う。ユーザーが何か変更するまで上書きしないため、
        # 手編集したファイルを修復する余地を残す。
        if reuse_exclusions:
            loaded_records = list(self._excluded_records)
        else:
            loaded_records = []
            try:
                if not ignore_saved_curation:
                    loaded_records = load_exclusions(
                        exclusion_path_for(stem + BUNDLE_EXT)
                    )
            except Exception as e:
                self._log(_("除外ファイルを読めませんでした: {err}").format(err=e))
        worker_anchors = [(r["x"], r["y"]) for r in loaded_records]

        self._log(
            (_("読み込み中: {name}  スケール={scale}") + " µm ...").format(
                name=os.path.basename(stem), scale=self._fmt_num(scale_um)
            )
        )
        if worker_plan.chains:
            self._log(_(
                "保存済みの連結を適用します（フィブリル {n} 本）。"
            ).format(n=len(worker_plan.chains)))
        self._set_ui_enabled(False)
        self._show_progress(_("ファイル読み込み中..."), 0)
        # The worker also computes the connection candidates, with the settings
        # in force now; `_on_file_loaded` uses them only if these are still the
        # settings when it runs.
        # ワーカーは連結候補もここでの設定で計算する。`_on_file_loaded` は、
        # 実行時にもこれが設定のままである場合に限りそれを使う。
        worker_connect_params = self.connect_params

        def _worker(stem=stem, scale_um=worker_scale_um,
                    scale_y_um=worker_scale_y_um,
                    plan=worker_plan,
                    exclude_anchors=worker_anchors,
                    records=loaded_records,
                    reuse_exclusions=reuse_exclusions,
                    connect_params=worker_connect_params):
            """
            Load one bundle and run fiber analysis off the Tk main thread.
            Tk メインスレッド外で 1 つのバンドル読み込みとファイバー解析を実行する。

            Loading, tracing, and statistics are delegated to
            `afm_nanofiber_analyzer.measure.measure_bundle`, the same code path as `cli.py
            measure`, so GUI and CLI results are identical.
            読み込み・追跡・統計は `cli.py measure` と同一経路の
            `afm_nanofiber_analyzer.measure.measure_bundle` へ委譲し、GUI と CLI の結果を一致させる。
            """
            try:
                self.ui_queue.put(("log", _("ファイバー解析を開始...")))

                _last_pct_ref = [-1]
                def _progress(done: int, total: int) -> None:
                    """
                    Forward fiber-analysis progress to the UI queue.
                    ファイバー解析の進捗を UI キューへ転送する。
                    """
                    pct = int(done / total * 100) if total > 0 else 0
                    if pct != _last_pct_ref[0]:
                        _last_pct_ref[0] = pct
                        self.ui_queue.put(("progress", (done, total)))

                # One worker thread builds the fibers. With the GIL, further
                # threads do not run the build concurrently; they only compete
                # with the Tk thread for the interpreter. The fibers are the
                # same either way (`FiberTrackingImage._generate_fiber_instances`).
                # ファイバーの構築はワーカースレッド 1 本で行う。GIL の下では
                # スレッドを増やしても構築は同時に進まず、Tk スレッドとインタプリタを
                # 奪い合うだけである。得られるファイバーはどちらでも同じ
                # （`FiberTrackingImage._generate_fiber_instances`）。
                result = measure_bundle(
                    stem + BUNDLE_EXT,
                    scale_um=scale_um,
                    max_workers=1,
                    progress_cb=_progress,
                    scale_y_um=scale_y_um,
                    plan=plan,
                    exclude_anchors=exclude_anchors,
                )
                if result.image.centerline == SKELETON_TRACK:
                    # A bundle analyzed before format 1.1 keeps its skeleton
                    # track, and its skeleton is traced as stored, so it can
                    # still hold the loops and spurs the current analysis
                    # removes. Say why its fibers look and measure as they
                    # do, and that re-analysis is what changes that.
                    # 形式 1.1 より前に解析したバンドルはスケルトントラックを
                    # 使い続け、スケルトンも保存されたとおりに追跡するため、
                    # 現在の解析が取り除く小ループや短い枝が残っていることが
                    # ある。繊維の見え方と計測値がそうなる理由と、それを変える
                    # には再解析が必要なことを伝える。
                    self.ui_queue.put(("log", _(
                        "このバンドルは旧版（形式 1.0）で解析されています。保存された"
                        "スケルトンをそのまま追跡し、ファイバーをスケルトンに沿って"
                        "描画・計測しています。旧版のスケルトンには、現在の解析が"
                        "取り除く小ループや行き止まりの短い枝が残っていることがあり、"
                        "そこでファイバーが分断されます。GUI01 で再解析してください。"
                    )))
                elif result.image.centerline != DEFAULT_CENTERLINE_METHOD:
                    # The line was chosen at analysis time; name it, because
                    # every value in the table and every kink on screen
                    # depends on it and nothing else on screen says so.
                    # 線は解析時に選ばれている。表のすべての値と画面上のすべての
                    # キンクがそれに依存し、画面の他のどこにもそれが示されないため、
                    # 線の名前を伝える。
                    self.ui_queue.put(("log", _(
                        "このバンドルは既定以外の中心線 {line} で解析されています。"
                        "ファイバーはこの線に沿って描画・計測され、キンクもこの線上で"
                        "判定されています。"
                    ).format(line=result.image.centerline)))
                # A bundle of a format between 1.1 and the current one is also
                # measured by its own format's rules (`bundle_schema`
                # `*_from_meta`), which place the centerline and read the width
                # differently; say so, as for format 1.0, since nothing else on
                # screen does.
                # 形式 1.1 から現在の形式の手前までのバンドルも、その形式の規則
                # （`bundle_schema` の `*_from_meta`）で計測され、中心線の置き方や
                # 幅の読み方が異なる。形式 1.0 と同様に、そのことを伝える。画面の他の
                # どこにも示されないためである。
                version = load_bundle_meta(stem + BUNDLE_EXT).get("version")
                if (result.image.centerline != SKELETON_TRACK
                        and version != BUNDLE_FORMAT_VERSION):
                    self.ui_queue.put(("log", _(
                        "このバンドルは旧版（形式 {version}）で解析されています。"
                        "中心線の置き方と保存されたキンクは、その形式の規則のままです"
                        "（現在の形式は {current}）。現在の規則で計測するには GUI01 で"
                        "再解析してください。"
                    ).format(version=version, current=BUNDLE_FORMAT_VERSION)))
                stats = table_row_values(result)
                # The skeleton is fingerprinted here, on the worker, so a plan
                # this window saves later records the skeleton it was actually
                # built against rather than one read back at save time.
                # 骨格の指紋はワーカー側のここで取る。後でこのウインドウが保存する
                # プランが、保存時に読み直した骨格ではなく、実際に構築の基になった
                # 骨格を記録するようにするためである。
                digest = skeleton_digest(
                    load_bundle(
                        stem + BUNDLE_EXT, keys=["skeletonized"],
                    )["skeletonized"]
                )
                # The connection candidates are computed here rather than on
                # the Tk thread, which would freeze while they are. If this
                # fails, the main thread computes them as `_rebuild_candidate_cache`
                # always does, so an error surfaces where it did before.
                # 連結候補は Tk スレッドではなくここで計算する。Tk スレッドで計算
                # すると、その間画面が固まるためである。ここで失敗した場合は
                # メインスレッドが `_rebuild_candidate_cache` の通常の手順で計算する
                # ため、エラーは従来と同じ場所で表に出る。
                candidates = None
                if len(result.fibers) >= 2:
                    try:
                        candidates = (connect_params, connection_candidates_by_index(
                            result.image, result.fibers, connect_params,
                        ))
                    except Exception:
                        candidates = None
                self.ui_queue.put((
                    "file_loaded",
                    (stem, result.image, result.fibers, stats,
                     result.fragments, records, result.curated_count,
                     reuse_exclusions, digest,
                     (result.scale_um, result.scale_y_um, result.scale_source),
                     candidates),
                ))
            except Exception:
                self.ui_queue.put(("file_error", (stem, traceback.format_exc())))

        threading.Thread(target=_worker, daemon=True).start()

    def _on_file_loaded(self, stem: str, image, fibers: List[Fiber],
                        stats: List[tuple], fragments: List[Fiber],
                        records: List[dict], curated_count: int,
                        reuse_exclusions: bool = False,
                        digest: str = "",
                        scale: tuple = (None, None, ""),
                        candidates: Optional[tuple] = None) -> None:
        """
        Apply worker-thread load results to the UI on the main thread.
        ワーカースレッドから受け取った読み込み結果をメインスレッドで UI に反映する。

        Parameters
        ----------
        stem
            Dataset stem the results belong to.
            結果が属するデータセットの stem。
        image
            Rebuilt tracking container.
            再構築済みの追跡コンテナ。
        fibers
            Measured population, with the dataset's exclusions already applied.
            計測対象の母集団。データセットの除外は適用済み。
        stats
            Per-fiber table values aligned with `fibers`.
            `fibers` と対応する、一覧テーブル用のファイバーごとの値。
        fragments
            Traced fragments before exclusion and connection.
            除外・連結を適用する前の追跡済み断片。
        records
            Exclusion records the worker applied, read from the sidecar.
            ワーカーが適用した除外レコード。サイドカーから読み出したもの。
        curated_count
            How many fibers entered reconnection, i.e. survived the
            exclusions. Reported against `fibers` so the log can say how many
            joins the connector made.
            再結合へ入った本数、すなわち除外を通過した本数。連結器が行った連結の
            件数をログに出せるよう、`fibers` と対比して報告する。
        reuse_exclusions
            Whether this was a re-analysis of the dataset already loaded, in
            which case the exclusion set is carried through untouched: its
            grouping and its unsaved flag both belong to work in progress.
            既に読み込まれているデータセットの再解析かどうか。その場合、除外集合は
            手を触れずに引き継ぐ。グループ情報も未保存フラグも、進行中の作業に
            属するものだからである。
        digest
            `skeleton_digest` of the bundle's skeleton, computed by the worker
            and kept so a connection plan built later records the skeleton it
            describes without hashing it again.
            ワーカーが計算したバンドル骨格の `skeleton_digest`。後で作る連結
            プランが、骨格を再びハッシュせずに自身が記述する骨格を記録できるよう
            保持する。
        scale
            ``(scale_um, scale_y_um, scale_source)`` the worker measured with
            (`MeasureResult`), kept for the CSV export.
            ワーカーが計測に使った ``(scale_um, scale_y_um, scale_source)``
            （`MeasureResult`）。CSV 出力のために保持する。
        candidates
            ``(connect_params, cache)``: the connection candidates the worker
            computed for `fibers` with those settings, or ``None`` when it
            computed none. They are used only while those settings are still
            in force; otherwise they are computed again here.
            ``(connect_params, cache)``。ワーカーがその設定で `fibers` に対して
            計算した連結候補。計算しなかった場合は ``None``。その設定がまだ
            有効な場合に限り使い、そうでなければここで計算し直す。
        """
        self.current_image     = image
        self._measured_scale   = scale
        self.current_stem      = stem
        self.current_fibers    = fibers
        self.current_fragments = fragments
        self._fiber_stats      = stats
        self._sel_idx          = None
        self._sel_indices      = []
        # The skeleton this dataset's fragments came from, fingerprinted so a
        # plan saved for it records what it was built against.
        # このデータセットの断片の由来である骨格の指紋。ここで保存されるプランが、
        # 何を基に構築されたかを記録できるようにする。
        self._skeleton_digest = digest
        # A dataset switch starts a fresh undo history: the plans in it name
        # fragments of the dataset being left, so applying one here would
        # resolve its anchors against a different image.
        # データセットの切替では取消履歴を作り直す。履歴中のプランは離れる側の
        # データセットの断片を指しており、ここで適用するとアンカーが別の画像に
        # 対して解決されてしまう。
        if not reuse_exclusions:
            self._connect_history = []
            self._sidecar_snapshot = self._pending_sidecar_snapshot
            self._stale_curation = self._pending_stale_curation
            self.title("{0} – {1}".format(
                PLUGIN_INFO["name"], os.path.basename(stem) + BUNDLE_EXT,
            ))
        # Filter activation follows the checkbox and is applied later if enabled.
        # フィルターはチェックボックスの状態を参照する（チェックONなら後で適用）。
        self._filter_active  = False
        self._filtered_fibers = []
        self._overview_bg_drawn = False   # invalidate the background cache / 背景キャッシュを無効化
        self._highlight_patches = []
        # Start every dataset at full view. Datasets in one folder usually share
        # a scan size and pixel count, so the extent signature would match and
        # the previous dataset's zoom would silently carry over onto a different
        # image.
        # データセットは必ず全体表示から始める。同一フォルダのデータセットは
        # スキャンサイズも画素数も揃っていることが多く、extent 識別子が一致して
        # 前のデータセットのズームが別の画像へそのまま持ち越されてしまう。
        self._afm_extent_key = None

        # Exclusions belong to the dataset, so they arrive with it. The set was
        # resolved before the worker started and its anchors were applied to
        # the fragments there, so the records only need installing here.
        # 除外はデータセットに属するため、データと共に届く。集合はワーカー開始前に
        # 確定させ、アンカーはその中で断片へ適用済みなので、ここではレコードを
        # 設定するだけでよい。
        #
        # A re-analysis of the dataset already loaded leaves all of this alone:
        # the records are the same objects it was given, and the grouping and
        # the unsaved flag describe work in progress that connecting or
        # rescaling must not discard.
        # 読み込み済みデータセットの再解析では、これらに一切手を触れない。レコード
        # は渡したものと同一であり、グループ情報と未保存フラグは進行中の作業を
        # 表すもので、連結やスケール変更がそれを捨ててはならない。
        if not reuse_exclusions:
            self._excluded_records = list(records)
            # A set restored from disk carries no grouping, so undo steps
            # through it one record at a time; see the _exclusion_groups
            # comment.
            # ディスクから復元した集合はグループ情報を持たないため、取り消しは 1
            # レコードずつ進む。詳細は _exclusion_groups のコメントを参照。
            self._exclusion_groups = [1] * len(self._excluded_records)
            # Freshly loaded from disk, so nothing is pending and this set is
            # the baseline every later edit is compared against. Any unsaved
            # change from the previous dataset was already resolved by the
            # guard in _on_open_file before this load was started.
            # ディスクから読み直した直後なので保留中の変更は無く、この集合が以後
            # の編集を比較する基準となる。前のデータセットの未保存の変更は、この
            # 読み込みが始まる前に _on_open_file のガードで処理済みである。
            #
            # A sidecar that failed to load arrives here empty, so the baseline
            # is "no exclusions" and the broken file is left untouched until
            # the user excludes something, exactly as the read path intends.
            # 読み込みに失敗したサイドカーは空で届くため、基準は「除外なし」と
            # なり、壊れたファイルはユーザーが何か除外するまで手を付けられない。
            # これは読み込み側が意図した通りの挙動である。
            self._exclusions_dirty = False
            self._exclusions_saved_key = exclusion_state_key(
                self._excluded_records
            )
            if self._excluded_records:
                self._log(_("除外を復元しました: {n} 件").format(
                    n=len(self._excluded_records)
                ))
        self._refresh_curation_button()

        # -- Auto-update vmin/vmax only when auto mode is enabled --
        # The skeleton is passed as the fiber mask so the upper bound is a
        # percentile of the fibers themselves rather than of the whole image,
        # which a contamination spike would otherwise dominate.
        # スケルトンをファイバーマスクとして渡し、上端を画像全体ではなく
        # ファイバー自身のパーセンタイルで決める（全体だとコンタミの
        # スパイクに支配される）。
        if self.auto_vrange_var.get() and image.calibrated_image is not None:
            self._apply_auto_vrange(
                image.calibrated_image, mask=image.skeleton_image, log=True,
            )

        self._log(_("読み込み完了: {name}  ファイバー数: {count}").format(
            name=os.path.basename(stem), count=len(fibers)
        ))
        self._report_connection_result(curated_count, len(fibers))
        # A blank curvature cell is a fiber the window cannot span, not a
        # failure; say so once, and name the window so the value can be matched
        # against the one GUI03 histograms.
        # 曲率欄が空なのは窓を張れないファイバーであり、失敗ではない。その旨を
        # 一度だけ知らせ、GUI03 がヒストグラム化する値と照合できるよう窓の値も
        # 併せて示す。
        unmeasurable = sum(1 for s in stats if not np.isfinite(s[3]))
        if unmeasurable:
            self._log(_(
                "曲率窓 {w} nm を張れる点が無いファイバー {n} 本は曲率欄が空欄になります"
                "（前後それぞれ窓の半分を取れる点が無いか、連結したフィブリルで"
                "どの点の窓にも継ぎ目がかかるため）。"
            ).format(
                w=self._fmt_num(DEFAULT_CURVATURE_WINDOW_NM), n=unmeasurable,
            ))
        self._log_apparent_width(fibers)
        # The manual connection button has to be right the moment the user
        # clicks a row, so the candidates are ready before the table is filled.
        # 手動連結ボタンは、ユーザーが行をクリックした瞬間に正しくなければならな
        # いため、テーブルを埋める前に候補を用意しておく。
        self._rebuild_candidate_cache(
            candidates[1]
            if candidates is not None and candidates[0] == self.connect_params
            else None
        )
        # Read back through the accessor, which is the single source of the
        # displayed population; the height filter below then re-applies itself.
        # 表示対象母集団の唯一の供給元であるアクセサ経由で読み直す。下の高さ
        # フィルターはその後で自らを適用し直す。
        self._populate_fiber_table(self._display_fibers())
        # Dispatch by display mode so the fiber view survives a file switch.
        # 表示モードで分岐し、ファイル切替後も色分け表示を維持する。
        self._rebuild_overview_bg()

        # Auto-select the first fiber once a bundle is loaded.
        # バンドルを読み込んだら先頭ファイバーを自動選択する。
        children = self.fiber_tree.get_children()
        if children:
            self.fiber_tree.selection_set(children[0])
            self.fiber_tree.focus(children[0])
            # Programmatic re-selection, so keep the current pan/zoom view.
            # プログラムによる選び直しのため、現在のパン/ズームを維持する。
            self._on_fiber_select(follow_view=False)
        else:
            self._clear_fiber_selection()

        # If a new file is selected while the height filter is on, apply it automatically.
        # 高さフィルター ON のまま新ファイルに切り替わった場合、自動で適用する。
        if self.filter_enabled_var.get():
            self._apply_filter()

    def _log_apparent_width(self, fibers: List[Fiber]) -> None:
        """
        Log the scale the kink rule ran at: the median apparent width W.
        キンク規則が走った尺度、すなわち見かけ幅 W の中央値をログに出す。

        Parameters
        ----------
        fibers
            Measured population; fibers on the skeleton track carry no width
            and are skipped.
            計測対象の母集団。スケルトントラック上のファイバーは幅を持たず、
            飛ばす。

        Notes
        -----
        Every length of the kink rule is a multiple of W, and W is the probe's
        broadening as much as the fiber's, so two datasets scanned with
        different tips were judged at different physical scales even when
        their pixel sizes agree. The log is where that becomes visible. Fibers
        whose sections gave no width were placed with the fallback, a pixel
        count, and their count is reported so a blank W cell in the table is
        read as "not measured" rather than as a fault.
        キンク規則の長さはすべて W の倍数であり、W は繊維の幅であると同時に
        探針による広がりでもある。そのため探針の異なる 2 つのデータセットは、
        サンプリング間隔（nm/px）が同じでも異なる物理尺度で判定されている。それが見える
        場所がこのログである。断面から幅が得られなかったファイバーは画素数である
        代替値で線を置いており、その本数を報告することで、表の空欄の W が不具合
        ではなく「未計測」と読めるようにする。
        """
        widths = [
            float(f.width_px) for f in fibers
            if np.isfinite(getattr(f, "width_px", float("nan")))
            and getattr(f, "width_measured", False)
        ]
        fallback = sum(
            1 for f in fibers
            if np.isfinite(getattr(f, "width_px", float("nan")))
            and not getattr(f, "width_measured", False)
        )
        if not widths and not fallback:
            return
        spp = self.current_image.size_per_pixel if self.current_image else None
        if widths:
            median_px = float(np.median(widths))
            if spp:
                self._log(_(
                    "見かけ幅 W の中央値: {w_nm} nm ({w_px} px)。"
                    "キンク規則の長さはこの W の倍数です。"
                ).format(w_nm=f"{median_px * spp:.1f}", w_px=f"{median_px:.1f}"))
            else:
                self._log(_(
                    "見かけ幅 W の中央値: {w_px} px。"
                    "キンク規則の長さはこの W の倍数です。"
                ).format(w_px=f"{median_px:.1f}"))
        if fallback:
            self._log(_(
                "幅を測れず既定の {fallback_px} px を使ったファイバー: {n} 本"
                "（表の W 欄は空欄）"
            ).format(fallback_px=self._fmt_num(FALLBACK_WIDTH_PX), n=fallback))

    def _set_ui_enabled(self, enabled: bool) -> None:
        """
        Enable or disable selection widgets during loading.
        読み込み中の誤操作を防ぐため、選択ウィジェットを有効化または無効化する。
        """
        self.fiber_tree.configure(selectmode="extended" if enabled else "none")

    # =========================================================================
    # Fiber table
    # =========================================================================

    def _populate_fiber_table(self, fibers: List[Fiber]) -> None:
        """
        Rebuild the fiber table and reuse cached statistics when available.
        ファイバー一覧テーブルを再構築し、可能なら統計値キャッシュを再利用する。
        """
        for iid in self.fiber_tree.get_children():
            self.fiber_tree.delete(iid)

        # Use direct index lookup when no filter is active and the cache is valid.
        # The cache is indexed by position in current_fibers, so any filter that
        # drops rows invalidates that mapping.
        # フィルターなし かつ キャッシュが有効な場合はインデックスで直接参照する。
        # キャッシュは current_fibers 内の位置で引くため、行を除外するフィルター
        # が有効ならその対応は無効になる。
        use_cache = (
            (not self._filter_active)
            and len(self._fiber_stats) == len(fibers)
        )
        if not use_cache:
            # Recompute through afm_nanofiber_analyzer.measure so filtered rows use the same
            # statistic definitions as the worker and the CSV export.
            # フィルター後の行もワーカー・CSV 出力と同じ統計定義になるよう、
            # afm_nanofiber_analyzer.measure 経由で再計算する。
            x_spp = self.current_image.size_per_pixel
            y_spp = self.current_image.y_size_per_pixel
            fresh = _table_values(
                compute_fiber_stats(
                    fibers, x_spp, y_spp,
                    frame_shape=np.shape(self.current_image.calibrated_image),
                ),
                fibers, x_spp, y_spp,
            )

        for i, f in enumerate(fibers):
            (med, mx, straight, curv, kink_dens,
             p90, width_nm, width_measured, reliable, unjudged,
             lower_bound) = (
                self._fiber_stats[i] if use_cache else fresh[i]
            )
            self.fiber_tree.insert("", "end", iid=str(i), values=(
                i,
                # "≥" marks a length cut short by the frame or at a cut end:
                # the fiber continues past what was measured.
                # 「≥」は枠または切断端で切り詰められた長さを示す。ファイバーは
                # 計測した範囲の先へ続いている。
                ("≥ " if lower_bound else "") + f"{f.length:.0f}",
                blank_if_nan(med, "{0:.2f}"),
                blank_if_nan(mx, "{0:.2f}"),
                blank_if_nan(p90, "{0:.2f}"),
                blank_if_nan(straight, "{0:.3f}"),
                blank_if_nan(curv, "{0:.2f}"),
                len(f.ep_indices),
                len(f.kink_indices),
                # Zero kinks over a judged length is a real density, so a
                # kinkless fiber shows 0.00 here rather than a blank cell; a
                # fiber too short for the rule to judge anything is blank.
                # 判定済み長さに対するキンク 0 本は実在の密度であるため、キンクの
                # 無いファイバーはここでは空欄ではなく 0.00 を表示する。規則が
                # 何も判定できない短さのファイバーは空欄になる。
                blank_if_nan(kink_dens, "{0:.2f}"),
                int(unjudged),
                # A width the fiber's own sections could not give is the
                # fallback, shown blank so it is not read as a measurement;
                # the load log says how many fibers used it.
                # 繊維自身の断面から得られなかった幅は代替値であり、測定値と
                # 読まれないよう空欄にする。使った本数は読み込みログに出る。
                blank_if_nan(width_nm if width_measured else float("nan"),
                             "{0:.1f}"),
                blank_if_nan(reliable, "{0:.2f}"),
            ))

    # =========================================================================
    # Fiber selection
    # =========================================================================

    def _on_fiber_select(self, _event=None, *, follow_view: bool = True) -> None:
        """
        Update overview highlighting and detail windows after fiber selection.
        ファイバー選択後に全体像のハイライトと個別表示を更新する。

        Parameters
        ----------
        _event
            Tk event when called as a binding; not used.
            バインドから呼ばれたときの Tk イベント。使わない。
        follow_view
            Whether a zoomed-in overview may pan to the selected fiber. Callers
            that re-select row 0 after repopulating the table pass ``False``.
            ズーム中の全体像が選択ファイバーへパンしてよいか。テーブル再構築後に
            先頭行を選び直す呼び出しは ``False`` を渡す。

        Notes
        -----
        Repopulating the fiber table (a file load, the height filter, or an
        exclusion) re-selects the first row programmatically. That is not the
        user choosing a fiber, so panning there would teleport a zoomed-in view
        to fiber 0 on every such change.
        ファイバーテーブルの再構築（ファイル読み込み・高さフィルター・除外）は
        プログラム側で先頭行を選び直す。これはユーザーがファイバーを選んだ
        わけではないため、ここでパンすると母集団が変わるたびにズーム中の視野が
        ファイバー 0 へ飛ばされてしまう。
        """
        sel = self.fiber_tree.selection()
        if not sel:
            return
        # The focused row is the one the user last clicked, and it is what the
        # detail window, the zoom, and the exports act on. It is not always the
        # first selected row: shift-clicking upwards focuses the top of the
        # range while the anchor stays below it.
        # フォーカス行はユーザーが最後にクリックした行であり、個別表示・ズーム・
        # 出力の対象となる。選択の先頭行とは限らない。上方向へ Shift クリックした
        # 場合、アンカーは下に残ったままフォーカスは範囲の先頭へ移る。
        focus = self.fiber_tree.focus()
        idx = int(focus) if focus in sel else int(sel[0])
        self._sel_idx = idx
        self._sel_indices = sorted(int(iid) for iid in sel)
        # The connection buttons describe what can be done to this selection,
        # so they follow it rather than waiting for the next population change.
        # 連結ボタンはこの選択に対して何ができるかを示すため、次の母集団変化を
        # 待たず選択に追随させる。
        self._refresh_connect_buttons()

        fiber = self._current_fiber()
        if fiber is None:
            return

        # The detail window owns automatic profile Y-limit updates.
        # プロファイルY上限の自動更新は個別表示側で行う（_update_detail_window 経由）。
        # Detail display always recomputes the profile y-limit for the selected fiber.
        # 個別表示では選択ファイバーごとにプロファイル y 上限を常に再計算する。

        # Frame every selected fiber, so a multi-row selection is visible in the
        # overview before "選択を除外" acts on it.
        # 選択中の全ファイバーを枠で示し、「選択を除外」を実行する前に対象を
        # 全体像で確認できるようにする。
        others = [f for f in self._selected_fibers() if f is not fiber]
        self._draw_overview(selected_fiber=fiber, also_selected=others)

        # A user selection is the one event that may move the view: while
        # zoomed in, a highlight outside the visible limits would leave the
        # screen unchanged and read as a dead control. A full draw is needed
        # only when the view moved (or `_draw_overview` could not blit), which
        # is when the figure is stale; both requests share one idle draw.
        # 視野を動かしてよいのはユーザーによる選択だけである。ズーム中に表示
        # 範囲外へハイライトを置いても画面は変わらず、操作が効いていないように
        # 見える。全面描画が要るのは視野が動いた（または `_draw_overview` が
        # blit できなかった）とき、すなわち図が stale のときだけである。両方の
        # 要求は 1 回のアイドル描画にまとめられる。
        # A region selection is also a user selection, but its fibers were
        # picked from what is on screen, so moving the view would only pull
        # the region the user just drew out of sight.
        # 範囲選択もユーザーによる選択だが、そのファイバーは画面上から選ばれて
        # いるため、視野を動かすと描いたばかりの範囲が見えなくなるだけである。
        if follow_view and not self._keep_view_on_select:
            self._ensure_fiber_visible(fiber)
            if self._afm_fig.stale:
                self._afm_canvas.draw_idle()

        # Keep the non-modal detail window synchronized if it is open.
        # 個別表示が開いていれば追従させる（非モーダル）。
        self._update_detail_window(fiber)

    def _display_fibers(self) -> List[Fiber]:
        """
        Return the fiber list every view, selection, and export must use.
        一覧・選択・エクスポートが共通で使うファイバーリストを返す。

        Single accessor for the displayed population, so the fiber table, the
        overview, the detail window, and the CSV export can never disagree
        about which fibers are in scope. Table row ids are positions in this
        list, so all callers must read it rather than the raw fiber lists.
        表示対象母集団への唯一のアクセサ。一覧テーブル・全体像・個別表示・CSV
        出力の対象がずれないようにする。テーブルの行 ID はこのリスト内の位置な
        ので、呼び出し側は生のリストではなく必ずこれを参照すること。

        The height filter is the only narrowing applied here, and it is the
        only one that belongs here: it selects a height band *inside* the
        fibers, so it has to be re-derived whenever the population changes.
        ここで適用する絞り込みは高さフィルターだけであり、ここに置いてよいのも
        これだけである。ファイバーの*内部*で高さ帯を選ぶ操作であるため、母集団が
        変わるたびに導き直す必要がある。

        Manual exclusions are not applied here — neither the ones picked in the
        table nor the ones "非孤立を除外" records. They act on the fragments,
        before reconnection, so `current_fibers` already excludes them; see
        `afm_nanofiber_analyzer.measure.curate_fibers` for why that order is required.
        手動除外はここでは適用しない。一覧で選んだものも「非孤立を除外」が記録
        したものも同様である。除外は再結合より前に断片へ作用するため、
        `current_fibers` の時点で既に除かれている。その順序が必要な理由は
        `afm_nanofiber_analyzer.measure.curate_fibers` を参照。
        """
        return self._filtered_fibers if self._filter_active else self.current_fibers

    # =========================================================================
    # Manual fiber exclusion
    # =========================================================================

    def _exclusion_path(self) -> str:
        """
        Return the exclusion sidecar path for the current dataset.
        現在のデータセットに対応する除外サイドカーのパスを返す。
        """
        return exclusion_path_for(self.current_stem + BUNDLE_EXT)

    def _curation_dirty(self) -> bool:
        """
        Report whether the sidecars still describe what this window shows.
        サイドカーがこのウインドウの表示内容をなお記述しているかを判定する。

        Returns
        -------
        bool
            True when either the exclusion set or the connection state differs
            from what was last written.
            除外集合または連結状態のいずれかが、最後に書き出した内容と異なる
            場合に True。

        Notes
        -----
        The two are one pending state because they are saved by one press.
        Tracked separately, the pair on disk could describe a combination that
        was never on screen.
        両者は 1 回の押下で保存されるため、保留状態も 1 つとして扱う。別々に
        追跡すると、ディスク上の 2 ファイルが画面に一度も存在しなかった組み合わせを
        記述し得る。

        A dataset that is not loaded has nothing to compare, and reports clean.
        読み込まれていないデータセットは比較対象を持たないため、未保存なしと
        報告する。
        """
        if self.current_image is None:
            return False
        connect_dirty = (
            self._connect_saved_key is not None
            and self._current_connect_key() != self._connect_saved_key
        )
        return self._exclusions_dirty or connect_dirty or self._stale_curation

    def _refresh_curation_button(self) -> None:
        """
        Enable the curation controls for the current exclusion and connection state.
        現在の除外・連結状態に合わせてキュレーション関連の操作部を有効・無効にする。

        Notes
        -----
        Undo and the settings window act on the exclusion set, so with an
        empty one they can only report that there is nothing to do; their
        enabled state doubles as the at-a-glance indicator that this dataset
        has exclusions at all. Save follows the combined pending state
        instead, so an enabled save button is the signal that the files beside
        this bundle no longer describe what the window is showing.
        取消と設定ウインドウは除外集合に対する操作であり、空のときは「対象が
        無い」としか返せない。有効・無効の状態は、このデータセットに除外がある
        かどうかを一目で示す指標も兼ねる。保存は統合された保留状態に従うため、
        保存ボタンが有効であること自体が「このバンドル横のファイルがもう画面の
        表示を記述していない」という合図になる。
        """
        state = tk.NORMAL if self._excluded_records else tk.DISABLED
        for widget in (self._btn_undo_exclusion, self._btn_manage_exclusions):
            widget.configure(state=state)
        self._btn_save_curation.configure(
            state=tk.NORMAL if self._curation_dirty() else tk.DISABLED
        )
        self._btn_undo_connect.configure(
            state=tk.NORMAL if self._connect_history else tk.DISABLED
        )
        self._refresh_connect_buttons()

    def _refresh_connect_buttons(self) -> None:
        """
        Enable the connection buttons for the current selection.
        現在の選択状態に合わせて連結ボタンの有効・無効を切り替える。

        Notes
        -----
        Manual connection needs one fiber that has somewhere to go, so its
        button follows the candidate list rather than merely "a row is
        selected". A button that opens an empty list would make "no candidate
        here" look like a defect; a disabled one says it before the click.
        手動連結には、行き先を持つファイバーが 1 本必要である。そのためボタンは
        「行が選択されている」ことではなく候補一覧に従う。空の一覧を開くボタンは
        「ここには候補が無い」を不具合のように見せるが、無効なボタンはクリックする
        前にそれを伝える。
        """
        index = self._selected_display_index()
        self._btn_manual_connect.configure(
            state=tk.NORMAL if self._candidate_cache.get(index) else tk.DISABLED
        )
        # The list window covers every junction in the image, so it opens
        # whenever anything is connected, whatever row is selected.
        # 一覧ウインドウは画像内のすべての連結部を扱うため、選択行にかかわらず
        # 何かが連結されていれば開ける。
        connected = any(len(c) > 1 for c in self._display_chains())
        self._btn_disconnect.configure(
            state=tk.NORMAL if connected else tk.DISABLED
        )

    def _rebuild_candidate_cache(self, precomputed: Optional[dict] = None) -> None:
        """
        Recompute the connection candidates for the measured population.
        計測対象母集団に対する連結候補を計算し直す。

        Parameters
        ----------
        precomputed
            Candidates already computed for `current_fibers` with the current
            `connect_params`, as the load worker does; installed instead of
            computing them again. ``None`` computes them here.
            現在の `connect_params` で `current_fibers` に対して計算済みの候補
            （読み込みワーカーが計算するもの）。再計算せずにそれを設定する。
            ``None`` ならここで計算する。

        Notes
        -----
        Computed once per population change rather than once per selection,
        because the manual connection button has to be right the moment a row
        is clicked. `connection_candidates_by_index` builds the end geometry
        and the median heights once for the whole population, which is the same
        order of work the isolated-fiber test already pays; asking
        `connection_candidates` per fiber instead rebuilt both `n` times over.
        選択のたびではなく母集団の変化のたびに 1 度計算する。手動連結ボタンは行が
        クリックされた瞬間に正しくなければならないためである。
        `connection_candidates_by_index` は端の幾何と高さ中央値を母集団全体に対し
        1 度だけ構築するため、孤立ファイバー判定が既に払っているのと同程度の計算量
        で済む。ファイバーごとに `connection_candidates` を呼ぶと、両者を `n` 回
        作り直すことになっていた。

        Candidates are computed on `current_fibers`, never on the filtered
        list: a filter cut is not a fiber's end, so a candidate found at one
        would offer a connection between objects that exist only inside the
        filter.
        候補は `current_fibers` に対して計算し、フィルター後のリストに対しては
        決して計算しない。フィルターの切断面はファイバーの端ではなく、そこで
        見つかる候補はフィルターの中にしか存在しない対象どうしの連結を提示して
        しまう。

        An open candidate window is closed: its rows and the fiber it was
        opened for are positions in the population it was built from, so after
        a change its connect button would join two other fibers.
        開いている候補ウインドウは閉じる。その行と、開いた対象のファイバーは、
        作られたときの母集団での位置であり、母集団が変わった後は連結ボタンが別の
        2 本を繋いでしまうためである。
        """
        window = self._candidate_window
        if window is not None and window.winfo_exists():
            window.destroy()
        self._candidate_window = None
        if self.current_image is None or len(self.current_fibers) < 2:
            self._candidate_cache = {}
            return
        if precomputed is not None:
            self._candidate_cache = precomputed
            return
        self._candidate_cache = connection_candidates_by_index(
            self.current_image, self.current_fibers, self.connect_params,
        )

    def _clear_fiber_selection(self) -> None:
        """
        Forget the selected fiber and blank the detail window.
        選択中のファイバーを解除し、個別表示ウインドウを空にする。

        Notes
        -----
        Called when the fiber list is rebuilt without a row being selected
        again. Row ids are positions in the displayed list, so a kept index
        would name another fiber of the new list, and the detail window would
        go on showing a fiber the list no longer has.
        一覧を作り直して行を選び直さないときに呼ぶ。行 ID は表示リスト内の位置
        なので、番号を残すと新しい一覧の別のファイバーを指し、個別表示は一覧に
        もう無いファイバーを表示し続ける。
        """
        self._sel_idx = None
        self._sel_indices = []
        self._refresh_connect_buttons()
        if self._detail_window_alive():
            self._detail_window.clear_for_no_selection()

    def _refresh_population_views(self) -> None:
        """
        Rebuild the table and overview after the measured population changed.
        計測対象母集団が変化した後に、一覧と全体像を再構築する。

        Notes
        -----
        No worker thread and no reanalysis: this is a selection over fibers
        that are already measured, and the table, overview, detail window, and
        CSV export all read `_display_fibers`.
        ワーカースレッドも再解析も不要。既に計測済みのファイバーに対する絞り込み
        であり、一覧・全体像・個別表示・CSV 出力はいずれも `_display_fibers` を
        参照するため。
        """
        # Row ids are positions in the displayed list, so a stale selection can
        # point past its end; clear it and let the table re-select.
        # 行 ID は表示リスト内の位置なので、古い選択は末尾を超えることがある。
        # いったん解除し、テーブル側で選び直させる。
        self._sel_idx = None
        self._sel_indices = []
        self._rebuild_candidate_cache()
        self._populate_fiber_table(self._display_fibers())
        self._overview_bg_drawn = False
        self._rebuild_overview_bg()
        self._afm_canvas.draw_idle()

        children = self.fiber_tree.get_children()
        if children:
            self.fiber_tree.selection_set(children[0])
            self.fiber_tree.focus(children[0])
            # Programmatic re-selection, so keep the current pan/zoom view.
            # プログラムによる選び直しのため、現在のパン/ズームを維持する。
            self._on_fiber_select(follow_view=False)
        else:
            self._clear_fiber_selection()

    def _recurate_population(self) -> None:
        """
        Rebuild the measured population after the curation changed.
        キュレーションが変化した後に、計測対象の母集団を組み立て直す。

        Notes
        -----
        Exclusions act on the fragments before connection, so the population is
        rebuilt from `current_fragments` instead of being filtered. Tracing is
        not repeated — that is why the fragments are kept.
        除外は連結より前に断片へ作用するため、母集団は絞り込みではなく
        `current_fragments` から組み立て直す。追跡はやり直さない（断片を保持して
        いるのはそのためである）。

        This runs inline even with a connection applied, with no worker thread
        or progress bar: no search is run here, and a recorded plan only has
        to dock the chains it names, which costs what the kink detection over
        those tracks costs.
        連結が適用されている場合でも、この処理はワーカースレッドや進捗バーを使わず
        その場で実行する。ここでは探索を行わず、記録済みプランは指定された連鎖を
        繋ぐだけでよく、その費用はそれらのトラックに対する kink 検出と同程度で
        ある。

        A split is reported, because a chain that came apart is a fibril the
        user connected and is no longer seeing.
        分割は報告する。割れた連鎖は、ユーザーが連結したにもかかわらず今は見えて
        いないフィブリルだからである。
        """
        if self.current_image is None or not self.current_fragments:
            self._refresh_population_views()
            return

        anchors = [(r["x"], r["y"]) for r in self._excluded_records]
        result = curate_fibers(
            self.current_image, self.current_fragments,
            exclude_anchors=anchors,
            plan=self.connect_plan,
        )
        # `plan_splits` also counts a fibril every fragment of which was
        # excluded; that one was removed, not split, so it is reported apart.
        # `plan_splits` は、すべての断片が除外されたフィブリルも数える。それは分割
        # ではなく取り除かれたものなので、分けて報告する。
        kept_pixels = set()
        for fragment in self._surviving_fragments():
            kept_pixels |= fiber_track_pixels(fragment)
        removed = [
            chain for chain in self.connect_plan.chains
            if not any(
                (int(m.anchor[0]), int(m.anchor[1])) in kept_pixels
                for m in chain
            )
        ]
        split = result.plan_splits - len(removed)
        if split:
            self._log(_(
                "除外により、連結したフィブリル {n} 本が分割されました"
                "（断片 {m} 本が除外対象）。"
            ).format(n=split,
                     m=result.plan_missing - sum(len(c) for c in removed)))
        if removed:
            self._log(_(
                "連結したフィブリル {n} 本は、すべての断片を除外したため"
                "取り除かれました。"
            ).format(n=len(removed)))
        self._apply_curated(result)

    def _apply_curated(self, result) -> None:
        """
        Install a rebuilt population and refresh everything that reads it.
        組み立て直した母集団を反映し、それを参照する表示を更新する。

        Parameters
        ----------
        result
            Rebuilt measurement whose `fibers` replace the current population.
            `fibers` が現在の母集団を置き換える、組み立て直した計測結果。
        """
        self.current_fibers = list(result.fibers)
        self._fiber_stats = table_row_values(result)
        self._install_population()

    def _install_population(self) -> None:
        """
        Refresh the views after `current_fibers` was replaced.
        `current_fibers` を差し替えた後に表示を更新する。

        Notes
        -----
        A height filter holds a list derived from the previous population, so
        it is re-applied rather than reused; it refreshes the views itself.
        高さフィルターは差し替え前の母集団から導かれたリストを保持しているため、
        再利用せず適用し直す。表示の更新はフィルター側が行う。

        An open connection list is refilled last, because its rows name the
        fibrils of the population just installed.
        連結一覧ウインドウが開いていれば最後に作り直す。その行は、いま反映した
        母集団のフィブリルを指すためである。

        The connection candidates are rebuilt on the filtered path too: they
        index `current_fibers`, which has just changed, and turning the filter
        off later only refills the table.
        連結候補はフィルター有効時の経路でも作り直す。候補は今変わった
        `current_fibers` を指しており、後でフィルターを外しても一覧が埋め直される
        だけだからである。
        """
        if self._filter_active:
            self._rebuild_candidate_cache()
            self._apply_filter()
        else:
            self._refresh_population_views()
        self._refresh_connection_list()

    def _commit_exclusions(self) -> None:
        """
        Apply an exclusion-set change in memory and record whether it is saved.
        除外集合の変更をメモリ上に反映し、保存済みかどうかを記録する。

        Notes
        -----
        The change takes effect in the table, the overview, and the CSV export
        immediately, so the result of a judgement is visible at once; only the
        sidecar waits for an explicit save. Nothing reaches disk here.
        変更は一覧・全体像・CSV 出力へ即座に反映されるため、判断の結果はすぐ
        目に見える。明示的な保存を待つのはサイドカーだけである。ここでは
        ディスクへの書き込みを一切行わない。

        The unsaved flag is a comparison against the set on disk, not a mark
        that something was touched: excluding and adding, undoing, restoring
        and clearing all arrive here, so a set walked back to what was saved
        has nothing left to write and must not be announced as pending.
        未保存フラグは「触った」という印ではなく、ディスク上の集合との比較結果で
        ある。除外の追加・取消・個別解除・全解除はいずれもここを通るため、保存
        済みの状態まで戻した集合には書き出すものが残っておらず、保留中として
        知らせてはならない。

        Exclusions act on the fragments, before reconnection, so the measured
        population has to be rebuilt rather than merely re-filtered.
        除外は再結合より前に断片へ作用するため、計測対象の母集団は絞り直しでは
        なく組み立て直す必要がある。
        """
        self._exclusions_dirty = (
            exclusion_state_key(self._excluded_records)
            != self._exclusions_saved_key
        )
        self._refresh_curation_button()
        self._recurate_population()

    def _on_save_curation(self) -> bool:
        """
        Write the exclusion set and the connection result in one action.
        除外集合と連結結果を 1 回の操作で書き出す。

        Returns
        -------
        bool
            True when both files were written (or the exclusion file removed),
            False when either write failed. The caller uses this to decide
            whether it is safe to leave the dataset.
            両ファイルの書き出し（または除外ファイルの削除）に成功した場合は
            True、いずれかが失敗した場合は False。呼び出し側はこれを見て、
            データセットを離れてよいか判断する。

        Notes
        -----
        Both sidecars are written together and there is no way to write only
        one, because they are read together: `afm_nanofiber_analyzer.measure.curate_fibers`
        applies the exclusions to the fragments and then connects the
        survivors, so a pair recorded at different moments describes a
        population that was never on screen. Saving them separately produced
        exactly that -- 29 aggregated fibrils against 56 displayed fragments,
        with nothing to say so.
        2 つのサイドカーは常にまとめて書き出し、片方だけを書く手段は設けない。
        読む側がまとめて読むためである。`afm_nanofiber_analyzer.measure.curate_fibers` は除外を断片へ
        適用してから残りを連結するので、別々の時点で記録された組は画面に一度も
        存在しなかった母集団を記述する。実際、別々に保存できた時点では、表示中の
        断片 56 本に対して集計側が 29 本のフィブリルを数え、それを知らせるものが
        何も無かった。

        An exclusion set that became empty removes its file rather than
        writing an empty list, so "no sidecar" always means "nothing
        excluded". The connection file is kept either way; see
        `afm_nanofiber_analyzer.connect_selection.save_connect_plan` for why the two differ.
        空になった除外集合は空リストを書かずファイルを削除する。これにより
        「サイドカーが無い」は常に「除外なし」を意味する。連結ファイルはどちらの
        場合も残す。両者が異なる理由は
        `afm_nanofiber_analyzer.connect_selection.save_connect_plan` を参照。

        The exclusion file is written first. If the connection write then
        fails, the baselines are left untouched, so the button stays enabled
        and the pending state still describes real work; a partial write is
        reported rather than recorded as done.
        除外ファイルを先に書く。続く連結の書き出しが失敗した場合は基準値を更新
        しないため、ボタンは有効なままで保留状態は実際に残っている作業を示し
        続ける。部分的な書き出しは、完了として記録せず報告する。
        """
        if self.current_image is None:
            messagebox.showinfo(_("情報"), _("データセットを選択してください。"))
            return False
        if not self._confirm_sidecars_unchanged():
            return False

        bundle_name = os.path.basename(self.current_stem) + BUNDLE_EXT
        try:
            save_exclusions(
                self._exclusion_path(), bundle_name, self._excluded_records,
            )
        except Exception as e:
            messagebox.showerror(
                _("保存失敗"),
                _("除外ファイルを保存できませんでした:\n{err}").format(err=e),
            )
            return False
        # Recorded after each write, so a failed connection write below does
        # not make this window's own exclusion file read as someone else's.
        # 書き込みごとに記録し直す。下の連結の書き出しが失敗しても、このウインドウ
        # 自身が書いた除外ファイルを他者の変更と取り違えないようにする。
        self._record_sidecar_snapshot()

        # The plan is written with the thresholds now in the settings window
        # and the fingerprint of the skeleton it was built on, so a later read
        # can tell a re-analyzed bundle from an untouched one.
        # プランは、現在設定ウインドウにあるしきい値と、構築元となった骨格の指紋
        # を添えて書き出す。後から読むときに、再解析されたバンドルと手つかずの
        # バンドルを区別できるようにするためである。
        plan = ConnectionPlan(
            chains=self.connect_plan.chains,
            params=self.connect_params,
            skeleton_digest=self._skeleton_digest,
            fragment_count=len(self.current_fragments),
        )
        try:
            save_connect_plan(self._connect_path(), bundle_name, plan)
        except Exception as e:
            messagebox.showerror(
                _("保存失敗"),
                _("連結ファイルを保存できませんでした:\n{err}").format(err=e),
            )
            return False
        self._record_sidecar_snapshot()
        self.connect_plan = plan

        if self._excluded_records:
            self._log(_("除外を保存しました（{n} 件）: {path}").format(
                n=len(self._excluded_records),
                path=os.path.basename(self._exclusion_path()),
            ))
        else:
            self._log(_("除外が無くなったため、除外ファイルを削除しました: {path}").format(
                path=os.path.basename(self._exclusion_path()),
            ))
        if plan.chains:
            self._log(_(
                "連結を保存しました（フィブリル {n} 本 / 断片 {m} 本）: {path}"
            ).format(
                n=len(plan.chains), m=plan.joined_fragment_count(),
                path=os.path.basename(self._connect_path()),
            ))
        else:
            self._log(_("連結を保存しました（連結なし）: {path}").format(
                path=os.path.basename(self._connect_path()),
            ))

        # What was just written becomes the baseline for later comparisons.
        # 今書き出した内容が、以後の比較の基準になる。
        self._stale_curation = False
        self._exclusions_dirty = False
        self._exclusions_saved_key = exclusion_state_key(self._excluded_records)
        self._connect_saved_key = self._current_connect_key()
        self._refresh_curation_button()
        return True

    def _record_sidecar_snapshot(self) -> None:
        """
        Remember the loaded dataset's sidecars as they are on disk now.
        読み込み済みデータセットのサイドカーの現在のディスク上の内容を記録する。
        """
        self._sidecar_snapshot = (
            self.current_stem, read_sidecar_snapshot(self.current_stem),
        )

    def _confirm_sidecars_unchanged(self) -> bool:
        """
        Ask before overwriting sidecars written elsewhere since they were read.
        読み込み後に他所で書き換えられたサイドカーを上書きする前に確認する。

        Returns
        -------
        bool
            True when the files are as this window read them or the user
            chose to overwrite them, False when the save is to be abandoned.
            ファイルがこのウインドウの読んだときのままか、ユーザーが上書きを
            選んだ場合は True、保存を中止する場合は False。

        Notes
        -----
        GUI01 opens a new window each time "GUI04で開く" is pressed, so the
        same bundle can be open twice. Each window keeps its curation in
        memory until it saves, so without this check the later save would
        replace the earlier one's work with nothing to say so.
        GUI01 は「GUI04で開く」を押すたびに新しいウインドウを開くため、同じバンドル
        が 2 つ開いていることがある。各ウインドウは保存するまでキュレーションを
        メモリ上に持つので、この確認が無ければ、後から保存した側が先に保存した側
        の作業を、何も知らせずに置き換えてしまう。
        """
        snapshot = self._sidecar_snapshot
        if snapshot is None or snapshot[0] != self.current_stem:
            return True
        if read_sidecar_snapshot(self.current_stem) == snapshot[1]:
            return True
        return messagebox.askyesno(
            _("除外・連結ファイルの上書き"),
            _("このバンドルの {excluded} または {connect} は、このウインドウが読み込んだ"
              "後に、別のウインドウなどで書き換えられています。上書きすると、その変更は"
              "失われます。上書きしますか？\n"
              "「いいえ」で保存を中止します。書き換えられた内容を読み込むには、この"
              "バンドルを開き直してください。").format(
                excluded=EXCLUSION_SUFFIX, connect=CONNECT_SUFFIX,
            ),
            icon="warning",
            parent=self,
        )

    def _confirm_unsaved_curation(self) -> bool:
        """
        Offer to save unsaved curation before leaving the current dataset.
        現在のデータセットを離れる前に、未保存のキュレーションの保存可否を確認する。

        Returns
        -------
        bool
            True when it is safe to proceed, False when the user cancelled.
            続行してよい場合は True、ユーザーが中止した場合は False。

        Notes
        -----
        Manual saving is only safe if leaving cannot silently drop the work,
        so every path out of a dataset — opening a bundle, closing the
        window — goes through here.
        手動保存が成立するのは、離脱によって作業が黙って失われない場合に限る。
        そのため、データセットから出る全ての経路（バンドルを開く、ウインドウ
        終了）はここを通す。

        The connection state is covered as well as the exclusion set, so a
        dataset switch cannot drop an unsaved connection change without a word.
        除外集合だけでなく連結状態も対象とする。未保存の連結変更が
        データセット切替で黙って失われないようにするためである。

        Nothing is asked when both match the sidecars, which is what an
        exclusion followed by its undo leaves behind: there would be no
        difference to save and none to discard.
        両方がサイドカーと一致するときは何も尋ねない。除外してから取り消した後は
        この状態であり、保存すべき差分も破棄すべき差分も存在しない。
        """
        if not self._curation_dirty():
            return True

        answer = messagebox.askyesnocancel(
            _("未保存のキュレーション"),
            _("除外・連結に未保存の変更があります（除外 {n} 件）。保存しますか？\n"
              "「いいえ」で破棄、「キャンセル」で操作を中止します。").format(
                n=len(self._excluded_records)
            ),
        )
        if answer is None:
            return False
        if answer:
            return self._on_save_curation()

        self._log(_("未保存のキュレーションを破棄しました。"))
        # The discarded state stays in memory until the next load replaces it,
        # so it also becomes the baseline; otherwise the next edit would be
        # compared against files the user has just declined to write.
        # 破棄された状態は次の読み込みで置き換わるまでメモリ上に残るため、これも
        # 基準として扱う。そうしなければ、次の編集を「ユーザーが今まさに書かない
        # と決めたファイル」と比較することになる。
        self._stale_curation = False
        self._exclusions_dirty = False
        self._exclusions_saved_key = exclusion_state_key(self._excluded_records)
        self._connect_saved_key = self._current_connect_key()
        return True

    def _on_close(self) -> None:
        """
        Close the window, offering to save unsaved curation first.
        未保存のキュレーションの保存を確認したうえでウインドウを閉じる。
        """
        if not self._confirm_unsaved_curation():
            return
        self.destroy()

    def _on_undo_last_exclusion(self) -> None:
        """
        Undo the most recent exclusion for the current dataset.
        現在のデータセットで最後に行った除外を取り消す。

        Notes
        -----
        Excluding is one click, so undoing must be too. Pressing this
        repeatedly walks back through the exclusions in reverse order, because
        the records keep the order they were added in and the sidecar
        round-trips that order.
        除外が 1 クリックである以上、取り消しも 1 クリックでなければならない。
        繰り返し押すと追加した逆順にさかのぼる。レコードは追加順を保持し、
        サイドカーもその順序を保って読み書きされるためである。

        The unit is one exclusion click, not one record: excluding a connected
        fibril writes an anchor per constituent fragment, and taking back only
        the last of them would leave that fibril partly excluded.
        取り消しの単位はレコード 1 件ではなく除外クリック 1 回である。連結済み
        フィブリルの除外は構成断片ごとにアンカーを書くため、末尾 1 件だけを戻すと
        そのフィブリルが部分的に除外されたまま残ってしまう。
        """
        if not self._excluded_records:
            messagebox.showinfo(_("情報"), _("取り消せる除外がありません。"))
            return
        count = self._exclusion_groups.pop() if self._exclusion_groups else 1
        count = max(1, min(count, len(self._excluded_records)))
        removed = self._excluded_records[-count:]
        del self._excluded_records[-count:]
        if count == 1:
            self._log(_("直前の除外を取り消しました: 位置 ({x}, {y})").format(
                x=removed[0]["x"], y=removed[0]["y"],
            ))
        else:
            self._log(_(
                "直前の除外を取り消しました: {n} 件の記録"
            ).format(n=count))
        self._commit_exclusions()


    def _on_exclude_selected(self) -> None:
        """
        Exclude every selected fiber from measurement and export.
        選択中の全ファイバーを計測・出力の対象から除外する。

        Notes
        -----
        One anchor is recorded per fragment of each fiber's chain
        (`_display_chains`), so that excluding a connected fibril removes all
        of it; `afm_nanofiber_analyzer.fiber_selection` explains why the fibril's own midpoint is
        not enough. The fragments are read from the chain rather than found by
        overlap (`fiber_selection.constituent_anchors`), because a short
        fragment trimmed at both of its junctions keeps less than half of its
        pixels on the fibril and would not be found.
        各ファイバーの連鎖（`_display_chains`）の断片ごとに 1 つのアンカーを記録し、
        連結済みフィブリルを除外したときにその全体が取り除かれるようにする。
        フィブリル自身の中点では不十分な理由は `afm_nanofiber_analyzer.fiber_selection` に記載して
        いる。断片は重なり（`fiber_selection.constituent_anchors`）で探すのではなく
        連鎖から読む。両方の接合部で切り詰められた短い断片は、画素の半分以上が
        フィブリル上に残らず、重なりでは見つからないためである。

        Refused while the height filter is active: the rows are then pieces
        cut out of a fiber, while an exclusion names a whole fragment, so
        excluding a row would remove more than the row, or, for a piece whose
        middle lies on a connector bridge, nothing at all. Connection is
        refused for the same reason (`_selected_display_indices`).
        高さフィルターが有効な間は受け付けない。そのとき行はファイバーから
        切り出した部分区間であり、除外は断片全体を指すため、行を除外すると行より
        多くを取り除くか、中央が連結器の橋渡し部にある区間では何も取り除かない。
        連結も同じ理由で受け付けない（`_selected_display_indices`）。

        The whole selection becomes one undo step. Debris and scan-line
        artifacts are judged in groups while looking at the overview, so
        undoing a mis-click must take back the same act the user performed,
        not the last anchor that act happened to write.
        選択全体で 1 回分の取り消し単位とする。ゴミや走査線アーティファクトは
        全体像を見ながらまとめて判断するものであり、誤クリックの取り消しは、
        その操作がたまたま最後に書いたアンカー 1 件ではなく、ユーザーが行った
        操作そのものを戻さなければならない。
        """
        if self._filter_active:
            messagebox.showinfo(_("情報"), _(
                "高さフィルターが有効な間は除外できません。一覧の行はファイバーから"
                "切り出した部分区間ですが、除外はファイバー全体に対して行うためです。"
                "高さフィルターを外してから除外してください。"
            ))
            return
        fibers = self._selected_fibers()
        if not fibers:
            messagebox.showinfo(_("情報"), _("除外するファイバーを選択してください。"))
            return

        fragments = self._surviving_fragments()
        chains = self._display_chains()
        anchors = []
        for index in self._sel_indices:
            if 0 <= index < len(chains):
                anchors.extend(
                    fiber_anchor(fragments[i]) for i, _flip in chains[index]
                )
        for x, y in anchors:
            self._excluded_records.append({"x": x, "y": y, "note": ""})
        self._exclusion_groups.append(len(anchors))

        if len(fibers) == 1:
            self._log(_(
                "ファイバーを除外しました: 位置 ({x}, {y}) / 長さ {length:.0f} nm"
            ).format(x=anchors[0][0], y=anchors[0][1], length=fibers[0].length))
        else:
            self._log(_(
                "ファイバーを {n} 本除外しました（合計長さ {length:.0f} nm）"
            ).format(n=len(fibers), length=sum(f.length for f in fibers)))
        self._commit_exclusions()

    def _on_exclude_non_isolated(self) -> None:
        """
        Exclude every fiber whose whole length could not be measured.
        全長を計測できなかったファイバーをすべて除外する。

        Notes
        -----
        The same act as "選択を除外", decided by `afm_nanofiber_analyzer.measure.isolated_fiber_flags`
        instead of by pointing at rows: a fiber cut where it crosses another
        one, a fiber running off the scan, or one the connector can see a
        continuation past has a truncated length rather than a short one.
        Recording it as an exclusion is what makes the judgement auditable in
        「除外設定」, undoable in one press, and persistent in the sidecar,
        exactly like a hand-picked one.
        「選択を除外」と同じ操作であり、対象を行で指す代わりに
        `afm_nanofiber_analyzer.measure.isolated_fiber_flags` が判定する。他のファイバーとの交差部で
        切断されたファイバー、走査範囲の外へ出ていくファイバー、連結器から見て
        続きのあるファイバーは、長さが「短い」のではなく「切り詰められている」。
        これを除外として記録することで、手で選んだ除外と同じように「除外設定」
        で監査でき、1 回の取消で戻せ、サイドカーに残る。

        The verdict is taken on `current_fibers`, never on `_display_fibers`.
        With a height filter active the latter holds sub-segments cut out of a
        fibril, whose ends are the filter's cuts rather than the fiber's own,
        and "was this measured over its whole length?" has no meaning for them.
        Deciding on the measured population instead lets the height filter be
        applied to the isolated fibers afterwards.
        判定は `_display_fibers` ではなく必ず `current_fibers` に対して行う。高さ
        フィルターが有効なとき前者はフィブリルから切り出された部分区間を保持して
        おり、その端はファイバー本来の端ではなくフィルターの切断面であるため、
        「全長を計測できたか」という問い自体が成立しない。計測対象の母集団に対して
        判定することで、孤立ファイバーへ後から高さフィルターをかけられる。

        Nothing may be connected yet. Isolation is defined on the fragments as
        traced, and reconnection joins a fiber across a crossing into the
        network so that it stops being isolated. So a plan holding any chain
        makes this refuse and point at 「連結を解除」, rather than taking the
        connection apart and re-analyzing behind the user's back: the chains
        are a decision they made, and only they can say it should go.
        連結が 1 件も無い状態でなければならない。孤立は追跡された状態の断片に対
        して定義され、再結合は交差を越えてファイバーをネットワークへつなぐため、
        そのファイバーは孤立でなくなる。したがって連鎖を 1 本でも持つプランがある
        ときは実行を拒否し、「連結を解除」を案内する。ユーザーの知らないところで
        連結を解いて再解析することはしない。連鎖はユーザーが下した決定であり、
        それを取り消してよいと言えるのは本人だけだからである。
        """
        if self.current_image is None or not self.current_fibers:
            messagebox.showinfo(_("情報"), _("データセットを選択してください。"))
            return

        if self.connect_plan.chains:
            messagebox.showinfo(
                _("情報"),
                _("「連結を解除」ですべての連結を解除してから実行してください。\n"
                  "孤立かどうかは連結前の断片に対して定義されます。連結は交差を"
                  "越えてファイバーをつなぐため、孤立ファイバーがネットワークへ"
                  "取り込まれ、孤立と判定されなくなります。\n"
                  "連結と本操作は、断片化への対処として互いに排他的な方法です。"),
            )
            return

        # Pass the connection settings the user actually has, so this and the
        # connection feature agree on what counts as a continuation.
        # ユーザーが実際に設定している連結パラメータを渡し、何を「続き」とみなすか
        # について本判定と連結機能の判断を一致させる。
        flags = isolated_fiber_flags(
            self.current_image, self.current_fibers, self.connect_params,
        )
        targets = [f for f, keep in zip(self.current_fibers, flags) if not keep]
        total = len(self.current_fibers)
        if not targets:
            messagebox.showinfo(_("情報"), _(
                "除外対象がありません。{n} 本すべてが孤立と判定されました。"
            ).format(n=total))
            return

        # Confirmed first because this is a committed edit, not a view toggle,
        # and on a dense scan it removes nearly the whole population. The count
        # is in the question so the size of the act is visible before it runs.
        # 表示の切り替えではなく確定的な編集であり、密な走査像では母集団のほぼ
        # 全部を取り除くため、先に確認する。操作の規模が実行前に見えるよう件数を
        # 問い合わせ文に含める。
        if not messagebox.askyesno(_("確認"), _(
            "全長を計測できなかったファイバー {n} 本を除外します"
            "（残り {rest} 本）。よろしいですか？"
        ).format(n=len(targets), rest=total - len(targets))):
            return

        anchors = []
        for fiber in targets:
            anchors.extend(constituent_anchors(fiber, self.current_fragments))
        # The note distinguishes these from fibers rejected by eye, so the
        # exclusion window and the sidecar still say why each one went.
        # このメモにより目視で棄却したファイバーと区別でき、除外ウインドウと
        # サイドカーのどちらでも除外理由が分かる。
        for x, y in anchors:
            self._excluded_records.append({"x": x, "y": y, "note": "not isolated"})
        # One press is one undo step, as for a multi-row "選択を除外".
        # 1 回の押下を 1 回分の取り消し単位とする（複数行の「選択を除外」と同じ）。
        self._exclusion_groups.append(len(anchors))

        self._log(_(
            "全長を計測できなかったファイバーを {n} 本除外しました"
            "（残り {rest} / {total} 件）。"
            "他のファイバーと交差・接触せず、画像の端にも達しておらず、"
            "連結相手も見つからないファイバーだけが残ります。"
        ).format(n=len(targets), rest=total - len(targets), total=total))
        # In a dense network almost every fiber reaches a crossing, so a small
        # remainder is the expected outcome, not a detection failure.
        # 密なネットワーク像ではほぼ全ファイバーが交差に達するため、残る本数が
        # 少ないのは想定どおりの結果であり、検出失敗ではない。
        if (total - len(targets)) * 4 < total:
            self._log(_(
                "注意: 交差に達したファイバーを全て除外したため、"
                "残った本数が少なくなっています。"
            ))
        self._commit_exclusions()

    def _on_manage_exclusions(self) -> None:
        """
        Open the window listing this dataset's exclusions.
        このデータセットの除外一覧ウィンドウを開く。
        """
        if self.current_image is None:
            messagebox.showinfo(_("情報"), _("データセットを選択してください。"))
            return
        if not self._excluded_records:
            messagebox.showinfo(_("情報"), _("除外されたファイバーはありません。"))
            return
        ExclusionWindow(self)

    def _show_column_help(self) -> None:
        """
        Open the fiber-table column explanations, or raise them if open.
        ファイバー一覧の計測値の説明を開く。開いていれば前面に出す。
        """
        window = getattr(self, "_column_help_window", None)
        if window is not None and window.winfo_exists():
            window.deiconify()
            window.lift()
            window.focus_set()
            return
        self._column_help_window = ColumnHelpWindow(
            self, tuple(self.fiber_tree.cget("columns")),
        )

    def _on_region_select(self) -> None:
        """
        Start, or cancel, selecting fibers by dragging a rectangle on the overview.
        全体像上の矩形ドラッグによるファイバー選択を開始、または取りやめる。

        Notes
        -----
        The mode ends after one rectangle, so a left drag on the overview goes
        back to meaning pan or zoom without the user having to remember to
        switch it off. Pan and zoom are switched off here because they take the
        same drag: while either holds the canvas, the selector never sees it.
        矩形を 1 つ描くとモードは終わる。ユーザーが解除を覚えておかなくても、
        全体像の左ドラッグはパン・ズームの意味に戻る。パン・ズームをここで解除
        するのは同じドラッグを使うためであり、どちらかがキャンバスを占有して
        いる間はセレクタにドラッグが届かない。
        """
        if self._region_selector is not None:
            self._end_region_select()
            self._log(_("範囲選択を取りやめました。"))
            return
        if self.current_image is None or not self._display_fibers():
            messagebox.showinfo(_("情報"), _("データセットを選択してください。"))
            return
        toolbar = self._afm_toolbar
        if toolbar.mode == "pan/zoom":
            toolbar.pan()
        elif toolbar.mode == "zoom rect":
            toolbar.zoom()
        self._arm_region_selector()
        self._log(_(
            "AFM 全体像の上をドラッグして範囲を指定してください。"
            "Esc キーで取りやめます。"
        ))

    def _arm_region_selector(self) -> None:
        """
        Attach a fresh rectangle selector to the overview axes.
        全体像の軸に新しい矩形セレクタを取り付ける。

        Notes
        -----
        Also called after every background rebuild while the mode is active:
        the rebuild clears the axes, which removes the selector's rectangle
        from them, so the old selector would draw nothing.
        モード中は背景の再構築のたびにも呼ぶ。再構築は軸をクリアし、セレクタの
        矩形も軸から取り除かれるため、古いセレクタでは何も描かれない。

        The modifier keys the selector would otherwise interpret are disabled:
        by default ctrl draws the rectangle centered on the press point, while
        here ctrl means "add to the selection".
        セレクタが本来解釈する修飾キーは無効にする。既定では Ctrl で押下点を
        中心とする矩形になるが、ここでの Ctrl は「選択に追加」を意味する。
        """
        self._disconnect_region_selector()
        self._region_selector = RectangleSelector(
            self._afm_ax, self._on_region_selected,
            useblit=True, button=[1], interactive=False,
            minspanx=3, minspany=3, spancoords="pixels",
            # "disabled" is a name no key event carries; an empty string would
            # match an event whose key is unknown.
            # "disabled" はどのキーイベントも持たない名前である。空文字列だと
            # キー名不明のイベントに一致してしまう。
            state_modifier_keys={state: "disabled" for state in
                                 ("move", "clear", "square", "center", "rotate")},
            props={"edgecolor": "cyan", "facecolor": "cyan", "alpha": 0.25,
                   "fill": True, "linewidth": 1.5},
        )
        self._afm_canvas.get_tk_widget().configure(cursor="crosshair")

    def _disconnect_region_selector(self) -> None:
        """
        Detach the current rectangle selector, if any, from the overview.
        現在の矩形セレクタがあれば全体像から切り離す。
        """
        selector = self._region_selector
        self._region_selector = None
        if selector is None:
            return
        selector.set_active(False)
        selector.disconnect_events()
        for artist in selector.artists:
            try:
                artist.remove()
            except (ValueError, NotImplementedError):
                # Already gone with a cleared axes.
                # 軸のクリアで既に取り除かれている。
                pass

    def _end_region_select(self) -> None:
        """
        Leave region-selection mode and restore the overview cursor.
        範囲選択モードを抜け、全体像のカーソルを元に戻す。
        """
        was_active = self._region_selector is not None
        self._disconnect_region_selector()
        self._afm_canvas.get_tk_widget().configure(cursor="")
        if was_active:
            self._afm_canvas.draw_idle()

    def _on_region_escape(self, _event=None) -> None:
        """
        Cancel region selection when Esc is pressed during it.
        範囲の指定中に Esc が押されたら範囲選択を取りやめる。
        """
        if self._region_selector is None:
            return
        self._end_region_select()
        self._log(_("範囲選択を取りやめました。"))

    def _on_region_selected(self, press, release) -> None:
        """
        Select every displayed fiber that the drawn rectangle touches.
        描いた矩形にかかる表示中の全ファイバーを選択する。

        Parameters
        ----------
        press, release
            Matplotlib mouse events at the two corners of the rectangle, in
            the overview's display units.
            矩形の 2 隅での matplotlib マウスイベント。座標は全体像の表示単位。
        """
        # Tear the selector down after it has finished handling this release;
        # removing its artists from inside its own callback would leave it
        # drawing artists that are no longer on the axes.
        # セレクタがこの離上イベントの処理を終えてから取り外す。自身の
        # コールバック内で矩形を取り除くと、軸に無い図形を描こうとしてしまう。
        self.after_idle(self._end_region_select)
        if None in (press.xdata, press.ydata, release.xdata, release.ydata):
            return
        x0, x1 = sorted((press.xdata, release.xdata))
        y0, y1 = sorted((press.ydata, release.ydata))
        gui_event = getattr(release, "guiEvent", None)
        # Tk sets bit 0x0004 of the event state while ctrl is held.
        # Tk は Ctrl 押下中にイベント状態のビット 0x0004 を立てる。
        additive = bool(gui_event is not None and int(gui_event.state) & 0x0004)

        hits = self._fibers_in_region(x0, x1, y0, y1)
        if not hits:
            self._log(_("範囲内にファイバーがありません。"))
            return
        iids = [str(i) for i in hits]
        # The virtual select event is queued and handled before idle
        # callbacks, so the flag covers exactly the one it causes.
        # 選択の仮想イベントはキューに入り、アイドル処理より先に処理されるため、
        # フラグが及ぶのはこの操作が起こすイベントだけである。
        self._keep_view_on_select = True
        self.after_idle(self._clear_keep_view_on_select)
        if additive:
            self.fiber_tree.selection_add(iids)
        else:
            self.fiber_tree.selection_set(iids)
        self.fiber_tree.focus(iids[0])
        self.fiber_tree.see(iids[0])
        total = len(self.fiber_tree.selection())
        self._log(_(
            "範囲にかかるファイバー {n} 本を選択しました（選択中 {total} 本）。"
            "全体像の枠で確認してから「選択を除外」を押してください。"
        ).format(n=len(hits), total=total))

    def _clear_keep_view_on_select(self) -> None:
        """
        Let the next fiber selection pan the overview again.
        次のファイバー選択で全体像が再びパンできるようにする。
        """
        self._keep_view_on_select = False

    def _fibers_in_region(
        self, x0: float, x1: float, y0: float, y1: float,
    ) -> List[int]:
        """
        Return the displayed fibers with any centerline point inside a rectangle.
        矩形内に中心線の点が 1 つでもある表示中のファイバーを返す。

        Parameters
        ----------
        x0, x1, y0, y1
            Rectangle bounds in the overview's display units, ``x0 <= x1`` and
            ``y0 <= y1``.
            全体像の表示単位での矩形の範囲。``x0 <= x1``、``y0 <= y1``。

        Returns
        -------
        list of int
            Positions in `_display_fibers`, which are the fiber-table row ids.
            `_display_fibers` 内の位置。ファイバー一覧の行 ID と同じである。

        Notes
        -----
        The test is on the centerline the overview draws, with the same
        pixel-center offset, because the user aims at what is on screen. It
        only chooses rows: what gets recorded on exclusion is still the
        skeleton-pixel anchors of each row's fragments (`_on_exclude_selected`).
        判定には全体像が描く中心線を、同じ画素中心の補正付きで使う。ユーザーは
        画面上に見えているものを狙うためである。ここで決まるのは行の選択だけで
        あり、除外時に記録されるのは各行の断片のスケルトン画素のアンカーである
        （`_on_exclude_selected`）。
        """
        x_scale, y_scale, _unit = self._get_extent_scale_xy_and_unit()
        h_px, w_px = self.current_image.calibrated_image.shape[:2]
        x_spp = x_scale / w_px
        y_spp = y_scale / h_px
        hits = []
        for i, fiber in enumerate(self._display_fibers()):
            x, y, _h, _w, _unused = fiber.data
            fx = (np.asarray(fiber.xtrack, dtype=float) + x + 0.5) * x_spp
            fy = (np.asarray(fiber.ytrack, dtype=float) + y + 0.5) * y_spp
            inside = (fx >= x0) & (fx <= x1) & (fy >= y0) & (fy <= y1)
            if np.any(inside):
                hits.append(i)
        return hits

    def _current_fiber(self) -> Optional[Fiber]:
        """
        Return the focused fiber, or ``None`` if no fiber is focused.
        フォーカス中の Fiber を返し、未選択なら ``None`` を返す。

        Notes
        -----
        One fiber even while several rows are selected, because everything
        that calls this shows or names a single object: the detail window, the
        zoom, the export filename.
        複数行が選択されていても 1 本を返す。本メソッドの呼び出し元（個別表示・
        ズーム・出力ファイル名）はいずれも単一の対象を表示または命名するため
        である。
        """
        if self._sel_idx is None:
            return None
        fibers = self._display_fibers()
        if self._sel_idx >= len(fibers):
            return None
        return fibers[self._sel_idx]

    def _selected_fibers(self) -> List[Fiber]:
        """
        Return every fiber the table currently has selected, in table order.
        一覧テーブルで現在選択中の全 Fiber を、テーブル順で返す。

        Returns
        -------
        list of Fiber
            Selected fibers; the focused fiber alone when nothing else is
            selected, and empty when the selection is stale or empty.
            選択中のファイバー列。他に選択が無ければフォーカス中の 1 本のみ、
            選択が空または古い場合は空リスト。

        Notes
        -----
        Row ids are positions in `_display_fibers`, so a selection recorded
        before the population changed can point past its end; those entries are
        dropped rather than raising, because the table re-selects on its own
        after every rebuild.
        行 ID は `_display_fibers` 内の位置なので、母集団が変わる前に記録された
        選択は末尾を超えることがある。テーブルは再構築のたびに自ら選び直すため、
        そうした項目は例外にせず取り除く。
        """
        fibers = self._display_fibers()
        return [fibers[i] for i in self._sel_indices if 0 <= i < len(fibers)]

    def _selected_display_indices(self) -> List[int]:
        """
        Return the selected rows as positions in the measured population.
        選択中の行を、計測対象母集団での位置として返す。

        Returns
        -------
        list of int
            Positions in `current_fibers`, which is the list the connection
            plan indexes into. Empty while a height filter is active, because
            the rows then name sub-segments cut out of a fibril rather than
            the fibril itself.
            `current_fibers` 内の位置。連結プランがインデックスで参照するのは
            このリストである。高さフィルターが有効な間は空を返す。そのとき行が
            指すのはフィブリルそのものではなく、そこから切り出された部分区間で
            あるためである。

        Notes
        -----
        Connecting is an act on whole fibers, so it is refused rather than
        approximated while the displayed rows are filter cuts. This is the
        same reasoning that keeps "非孤立を除外" off the filtered list: a cut
        end is not a fiber's end, and a connection made to one would record a
        join between objects that do not exist outside the filter.
        連結はファイバー全体に対する操作であるため、表示行がフィルターの切断片で
        ある間は近似せず拒否する。「非孤立を除外」をフィルター後のリストに対して
        行わないのと同じ理屈である。切断面はファイバーの端ではなく、そこへの連結
        はフィルターの外では存在しない対象どうしの結合を記録してしまう。
        """
        if self._filter_active:
            return []
        n = len(self.current_fibers)
        return [i for i in self._sel_indices if 0 <= i < n]

    def _selected_display_index(self) -> Optional[int]:
        """
        Return the single selected fiber's position, or ``None``.
        単一選択されたファイバーの位置を返す。該当しなければ ``None``。

        Notes
        -----
        A manual connection needs exactly one fiber, because the second one is
        chosen from its candidate list rather than from the table.
        手動連結にはちょうど 1 本が必要である。相手はテーブルではなく候補一覧から
        選ぶためである。
        """
        indices = self._selected_display_indices()
        return indices[0] if len(indices) == 1 else None

    # =========================================================================
    # Drawing: AFM overview
    # =========================================================================

    def _draw_overview_background(
        self,
        labeled_fibers: Optional[List[tuple]] = None,
        title_suffix: str = "",
    ) -> None:
        """
        Draw and cache the AFM overview background.
        AFM 全体像の背景を描画してキャッシュする。

        Parameters
        ----------
        labeled_fibers
            Fiber/display-index pairs to draw. ``None`` uses all fibers with
            their original indices.
            描画するファイバーと表示番号のペア。``None`` の場合は全ファイバーを
            元の番号で表示する。
        title_suffix
            Extra title text, such as the filtered-fiber count.
            フィルター件数など、タイトルに付加する文字列。

        Notes
        -----
        This expensive background draw is reserved for dataset loads and
        vmin/vmax/scale changes; selection changes replace only the highlight.
        この高コストな背景描画は、データセット読み込み時や vmin/vmax/scale
        変更時に限定し、選択変更時はハイライトだけ差し替える。
        """
        if self.current_image is None:
            return
        # Use committed internal state so unconfirmed Entry text has no effect.
        # 内部状態を参照（Entry が未確定でも影響を受けない）。
        vmin = self.vmin
        vmax = self.vmax
        # Extent and unit labels follow unit_var; nanometers use scale_um * 1000 like GUI01.
        # extent に使うスケール値と軸単位ラベルは unit_var に従う（µm / nm 切替）。
        # As in GUI01, nanometer display uses scale_um * 1000.
        # GUI01 と同じく、nm 選択時は scale_um * 1000 を使う。
        x_scale, y_scale, unit_label = self._get_extent_scale_xy_and_unit()

        img = self.current_image.calibrated_image
        h_px, w_px = img.shape[:2]
        # Per-axis pixel size keeps the correct physical aspect for rectangular
        # scans and non-square pixel grids (X from width, Y from height).
        # 軸別のサンプリング間隔（軸表示の単位/px）で矩形スキャン・非正方格子の物理アスペクトを保つ
        # （X は幅、Y は高さ由来）。
        x_spp = x_scale / w_px
        y_spp = y_scale / h_px
        extent = [0, w_px * x_spp, h_px * y_spp, 0]

        ax = self._afm_ax
        ax.clear()
        # Remove the previous colorbar to avoid one being added on every redraw.
        # 既存カラーバーを削除（再描画のたびに増殖するのを防ぐ）。
        if self._afm_cbar is not None:
            try:
                self._afm_cbar.remove()
            except Exception:
                pass
            self._afm_cbar = None
        ax.axis("on")
        self._mark_overview_spines()
        im = ax.imshow(img, cmap="afmhot", vmin=vmin, vmax=vmax, extent=extent, aspect="equal")

        # Decide which fibers to draw.
        if labeled_fibers is None:
            labeled_fibers = list(enumerate(self.current_fibers))

        # ax.clear() above discarded the previous artists; collect the new ones
        # so _cull_overview_labels can hide those outside the visible limits.
        # 上の ax.clear() で以前の artist は破棄済み。表示範囲外を
        # _cull_overview_labels で隠せるよう、新しい artist を集める。
        self._overview_labels = []
        self._overview_boxes  = []

        for disp_i, f in labeled_fibers:
            # f.data is OpenCV stats (x, y, width, height, area); here `h` is the
            # width (X extent) and `w` is the height (Y extent).
            # f.data は OpenCV 統計 (x, y, 幅, 高さ, 面積)。ここで `h` は幅
            # （X 方向）、`w` は高さ（Y 方向）。
            x, y, h, w, _unused = f.data
            # Convert pixels to the physical scale used by extent (per axis).
            x_p = x * x_spp
            y_p = y * y_spp
            h_p = h * x_spp
            w_p = w * y_spp
            box = plt.Rectangle(
                (x_p, y_p), h_p, w_p,
                linewidth=1.0, linestyle="--", edgecolor="white", facecolor="none", alpha=0.6,
            )
            ax.add_patch(box)
            # clip_on keeps a zoomed-in view from painting the numbers of
            # off-screen fibers over the figure margins; patches clip already.
            # The numbers are drawn above the selection highlight, so they
            # belong to the overlay (`_overview_overlay_artists`).
            # clip_on はズーム時に画面外ファイバーの番号が図の余白へはみ出して
            # 描かれるのを防ぐ。パッチ側は既定でクリップされる。番号は選択
            # ハイライトより上に描かれるため、重ね描き要素
            # （`_overview_overlay_artists`）に属する。
            label = ax.text(x_p + h_p / 2, y_p + w_p / 2, str(disp_i),
                            color="white", fontsize=7, ha="center", va="center",
                            fontweight="bold", clip_on=True, animated=True)
            self._overview_boxes.append(box)
            self._overview_labels.append(label)

        # Kinks of the fibers drawn, at their points on each fiber's line and
        # centered in their pixels as in the fiber view. The bundle's own copy
        # sits at skeleton pixels and cannot show a reconnected fibril's
        # kinks, so the overview would disagree with the fiber it frames.
        # Bends not judged are hollow, as in the fiber view: grey circles next
        # to an end, magenta diamonds at a bridge whose bends are not judged.
        # 描画するファイバーのキンクを、各ファイバーの線上の点に、ファイバー表示と
        # 同じ画素中心補正を掛けて描く。バンドル自身の写しはスケルトン画素にあり、
        # 再結合フィブリルのキンクも示せないため、全体像が枠で囲んだファイバーと
        # 食い違ってしまう。判定しなかった折れは、ファイバー表示と同じく中空で描く。
        # 端のそばは灰色の円、継ぎ目の折れを判定しない橋渡し部ではマゼンタの菱形。
        kink_points, near_end_points, bridge_points = [], [], []
        for _disp_i, f in labeled_fibers:
            ox, oy = f.data[0] + 0.5, f.data[1] + 0.5
            if len(f.kink_indices) > 0:
                kink_points.append(np.column_stack([
                    f.xtrack[f.kink_indices] + ox, f.ytrack[f.kink_indices] + oy]))
            near_end, at_bridge = unjudged_split(f)
            for idx, out in ((near_end, near_end_points), (at_bridge, bridge_points)):
                if len(idx) > 0:
                    out.append(np.column_stack([f.xtrack[idx] + ox, f.ytrack[idx] + oy]))
        if kink_points:
            pts = np.vstack(kink_points)
            ax.scatter(pts[:, 0] * x_spp, pts[:, 1] * y_spp,
                       c="cyan", s=4, alpha=0.7, linewidths=0)
        for points, marker, color in ((near_end_points, "o", "0.6"),
                                      (bridge_points, "D", "magenta")):
            if points:
                pts = np.vstack(points)
                ax.scatter(pts[:, 0] * x_spp, pts[:, 1] * y_spp, s=6, marker=marker,
                           facecolors="none", edgecolors=color, linewidths=0.6)

        # Use the four committed font-size settings.
        fs_title = self.fs_title
        fs_label = self.fs_label
        fs_tick  = self.fs_tick
        fs_cbar  = self.fs_cbar

        ax.set_xlabel("({0})".format(unit_label), fontsize=fs_label)
        ax.set_ylabel("({0})".format(unit_label), fontsize=fs_label)
        ax.tick_params(labelsize=fs_tick)

        # Add a colorbar with the same height as the AFM image.
        from mpl_toolkits.axes_grid1 import make_axes_locatable
        divider = make_axes_locatable(ax)
        cax = divider.append_axes("right", size="4%", pad=0.08)
        self._afm_cbar = self._afm_fig.colorbar(im, cax=cax)
        self._afm_cbar.ax.tick_params(labelsize=fs_cbar)
        self._afm_cbar.set_label("Height (nm)", fontsize=fs_cbar)

        base_title = f"{self.current_image.name}"
        ax.set_title(
            base_title + title_suffix,
            fontsize=fs_title, pad=3,
        )
        # Call tight_layout only for background redraws because it is expensive.
        # tight_layout は背景描画時のみ（描画コストが高いため）。
        self._afm_fig.tight_layout(pad=0.5)

        self._highlight_patches = []
        self._overview_bg_drawn  = True
        # Do not call draw_idle here; callers own the final canvas draw.
        # draw_idle はここでは呼ばない。
        # The caller, such as _draw_overview or _on_file_loaded, is responsible for drawing.
        # 呼び出し元(_draw_overview / _on_file_loaded)が責任を持って描画する。

    def _rebuild_overview_bg(self) -> None:
        """
        Rebuild the overview background while preserving the pan/zoom view.
        パン/ズームの表示範囲を保ったまま全体像の背景を再構築する。

        Notes
        -----
        Ten call sites invalidate the background cache (vmin/vmax, scale, unit,
        filters, connection, display mode), and each one redraws through here.
        Without restoring the limits, every one of those would snap a zoomed-in
        view back to the whole image, which is exactly when the user is
        comparing settings on one region.
        背景キャッシュを無効化する呼び出しは 10 箇所（vmin/vmax・スケール・単位・
        各フィルター・連結・表示モード）あり、いずれもここを通って再描画する。
        軸範囲を復元しないと、そのすべてでズームが全体表示へ戻ってしまう。
        設定を変えながら 1 箇所を見比べている最中こそ、その操作が起きる。

        The view is restored only while the data extent is unchanged. Switching
        the tick unit (µm/nm) or the scale rescales the axes, so the previous
        limits would frame a different physical region; those reset to the full
        view instead.
        復元するのはデータ extent が変わらない間だけである。軸目盛単位（µm/nm）
        やスケールを変えると軸が張り替わり、以前の軸範囲は別の物理領域を指す。
        その場合は全体表示に戻す。
        """
        if self.current_image is None:
            return
        prev_key    = self._afm_extent_key
        prev_limits = None
        # Read the live axes, not `_overview_bg_drawn`: every caller clears that
        # flag *before* redrawing, so keying off it would always miss the view
        # that is still on screen.
        # 参照するのは実際の軸であって `_overview_bg_drawn` ではない。呼び出し側は
        # 再描画の前にこのフラグを落とすため、これを条件にすると画面に出ている
        # 表示範囲を必ず取り逃がす。
        if self._afm_home_limits is not None:
            prev_limits = (self._afm_ax.get_xlim(), self._afm_ax.get_ylim())

        self._rebuild_overview_artists()

        ax = self._afm_ax
        # Capture the full view before restoring, so the whole-view button and
        # the pan clamp always refer to the whole image.
        # 復元前に全体表示を控える。全体表示ボタンとパンのクランプが常に画像全体を
        # 基準にするため。
        self._afm_home_limits = (ax.get_xlim(), ax.get_ylim())
        new_key = self._overview_extent_key()
        if prev_limits is not None and prev_key is not None and prev_key == new_key:
            ax.set_xlim(*prev_limits[0])
            ax.set_ylim(*prev_limits[1])
        self._afm_extent_key = new_key

        # ax.clear() replaces the axes callback registry, so reconnect after
        # every rebuild. Nothing accumulates: the old registry is discarded.
        # ax.clear() は軸のコールバック登録簿を作り直すため、再構築のたびに
        # 接続し直す。古い登録簿は破棄されるので多重登録にはならない。
        ax.callbacks.connect("xlim_changed", self._on_overview_lims_changed)
        ax.callbacks.connect("ylim_changed", self._on_overview_lims_changed)
        self._cull_overview_labels()
        # The clear above also took the waiting selector's rectangle off the
        # axes, so a region selection in progress needs a fresh one.
        # 上のクリアは待機中のセレクタの矩形も軸から外したため、範囲選択の
        # 途中であれば新しいセレクタを付け直す。
        if self._region_selector is not None:
            self._arm_region_selector()

    def _overview_extent_key(self) -> Optional[tuple]:
        """
        Return a signature of the overview's current data extent.
        全体像の現在のデータ extent を表す識別子を返す。

        Notes
        -----
        Two background draws share a signature exactly when their axes span the
        same physical region, which is the condition for carrying a zoomed view
        across a rebuild.
        2 回の背景描画の識別子が一致するのは、軸が同じ物理領域を張るときだけで
        あり、それがズーム状態を再構築後に持ち越せる条件である。
        """
        if self.current_image is None:
            return None
        x_scale, y_scale, unit_label = self._get_extent_scale_xy_and_unit()
        h_px, w_px = self.current_image.calibrated_image.shape[:2]
        return (round(float(x_scale), 9), round(float(y_scale), 9),
                int(w_px), int(h_px), unit_label)

    def _on_overview_lims_changed(self, _ax=None) -> None:
        """
        Re-cull the overview labels after a pan, zoom, or reset.
        パン・ズーム・リセット後に全体像のラベルを絞り直す。
        """
        self._cull_overview_labels()

    def _cull_overview_labels(self) -> None:
        """
        Draw only the fiber numbers and boxes inside the visible limits.
        表示範囲内にあるファイバー番号と枠だけを描画対象にする。

        Notes
        -----
        The numbers dominate the overview redraw: on a 136-fiber scan they cost
        about 410 ms of a 940 ms redraw, and a redraw runs on every pan or zoom
        step. Restricting them to the visible region cuts a zoomed-in redraw to
        roughly 350 ms, and the display toggle removes them entirely.
        番号の描画が全体像の再描画コストの大半を占める。136 本の画像では 940 ms
        の再描画のうち約 410 ms がこれで、パン/ズームのたびに再描画が走る。表示
        範囲内に限定すると拡大時の再描画は約 350 ms まで下がり、表示トグルを
        OFF にすれば描画自体がなくなる。

        The selected fiber's highlight patch is not in these lists, so it stays
        visible in every case.
        選択ファイバーの黄色いハイライトはこれらのリストに含まれないため、
        どの場合でも表示され続ける。
        """
        show = self.show_overview_labels_var.get()
        ax = self._afm_ax
        x0, x1 = sorted(ax.get_xlim())
        y0, y1 = sorted(ax.get_ylim())
        for label in self._overview_labels:
            if not show:
                label.set_visible(False)
                continue
            lx, ly = label.get_position()
            label.set_visible(x0 <= lx <= x1 and y0 <= ly <= y1)
        for box in self._overview_boxes:
            if not show:
                box.set_visible(False)
                continue
            bx, by = box.get_xy()
            bw, bh = box.get_width(), box.get_height()
            # Keep a partially visible box: it is clipped to the axes anyway.
            # 一部だけ見える枠は残す（軸でクリップされるため）。
            box.set_visible(not (bx > x1 or bx + bw < x0 or by > y1 or by + bh < y0))

    def _on_overview_labels_toggle(self) -> None:
        """
        Apply the fiber number and box display toggle.
        ファイバー番号・枠の表示トグルを反映する。
        """
        self._cull_overview_labels()
        self._afm_canvas.draw_idle()

    def _fiber_view_bbox(self, fiber: Fiber) -> Optional[tuple]:
        """
        Return one fiber's bounding box in the overview's display units.
        全体像の表示単位に変換したファイバー外接矩形を返す。

        Returns
        -------
        tuple or None
            ``(x0, x1, y0, y1)`` with ``x0 < x1`` and ``y0 < y1``, or ``None``
            when no dataset is loaded.
            ``x0 < x1``、``y0 < y1`` の ``(x0, x1, y0, y1)``。データ未ロード時は
            ``None``。
        """
        if self.current_image is None:
            return None
        x_scale, y_scale, _unit = self._get_extent_scale_xy_and_unit()
        h_px, w_px = self.current_image.calibrated_image.shape[:2]
        x_spp = x_scale / w_px
        y_spp = y_scale / h_px
        # f.data is OpenCV stats (x, y, width, height, area); `h` is the X
        # extent and `w` the Y extent, as elsewhere in this file.
        x, y, h, w, _unused = fiber.data
        return (x * x_spp, (x + h) * x_spp, y * y_spp, (y + w) * y_spp)

    def _apply_overview_view(self, cx: float, cy: float,
                             half_x: float, half_y: float) -> None:
        """
        Center the overview on a point, clamped to the full image.
        全体像を指定点に中心合わせする（画像全体の範囲でクランプする）。

        Parameters
        ----------
        cx, cy
            Target center in display units.
            表示単位での中心座標。
        half_x, half_y
            Half-spans of the requested view in display units.
            表示単位での表示範囲の半幅・半高。

        Notes
        -----
        Clamping keeps the view inside the image so panning to a fiber near the
        border does not scroll empty space into the frame. The Y axis is
        inverted by ``imshow``'s extent, so its orientation is read from the
        current limits rather than assumed.
        クランプにより表示範囲が画像内に収まり、端のファイバーへ移動しても
        余白が入り込まない。Y 軸は ``imshow`` の extent により反転しているため、
        向きは仮定せず現在の軸範囲から読み取る。
        """
        if self._afm_home_limits is None:
            return
        ax = self._afm_ax
        hx0, hx1 = sorted(self._afm_home_limits[0])
        hy0, hy1 = sorted(self._afm_home_limits[1])
        half_x = min(half_x, (hx1 - hx0) / 2)
        half_y = min(half_y, (hy1 - hy0) / 2)
        cx = min(max(cx, hx0 + half_x), hx1 - half_x)
        cy = min(max(cy, hy0 + half_y), hy1 - half_y)

        y_inverted = ax.get_ylim()[0] > ax.get_ylim()[1]
        ax.set_xlim(cx - half_x, cx + half_x)
        if y_inverted:
            ax.set_ylim(cy + half_y, cy - half_y)
        else:
            ax.set_ylim(cy - half_y, cy + half_y)

    def _ensure_fiber_visible(self, fiber: Fiber) -> None:
        """
        Pan the overview to the selected fiber only when it is off-screen.
        選択ファイバーが表示範囲外のときだけ全体像をパンする。

        Notes
        -----
        Selecting a fiber replaces only the highlight patch, so while zoomed in
        a selection outside the view would change nothing on screen and read as
        a broken control. The zoom level is kept: this moves the view, it does
        not reframe it.
        ファイバー選択はハイライトを差し替えるだけのため、ズーム中に表示範囲外の
        ファイバーを選ぶと画面上は何も起きず、操作が壊れているように見える。
        拡大率は保つ。ここで行うのは表示位置の移動であって、拡大のやり直しでは
        ない。
        """
        bbox = self._fiber_view_bbox(fiber)
        if bbox is None or self._afm_home_limits is None:
            return
        fx0, fx1, fy0, fy1 = bbox
        ax = self._afm_ax
        vx0, vx1 = sorted(ax.get_xlim())
        vy0, vy1 = sorted(ax.get_ylim())
        if fx0 >= vx0 and fx1 <= vx1 and fy0 >= vy0 and fy1 <= vy1:
            return
        self._apply_overview_view(
            (fx0 + fx1) / 2, (fy0 + fy1) / 2,
            (vx1 - vx0) / 2, (vy1 - vy0) / 2,
        )

    def _zoom_to_selected(self) -> None:
        """
        Zoom the overview to the selected fiber.
        全体像を選択中のファイバーまで拡大する。

        Notes
        -----
        The requested span keeps the current view's aspect ratio, because the
        axes hold ``aspect="equal"``: framing a long thin fiber by its bounding
        box alone would shrink the axes box to that shape.
        要求する表示範囲は現在の表示アスペクト比を保つ。軸は ``aspect="equal"``
        のため、細長いファイバーを外接矩形そのままで囲むと軸の箱がその形まで
        つぶれてしまう。
        """
        fiber = self._current_fiber()
        if fiber is None or not self._overview_bg_drawn:
            messagebox.showinfo(_("情報"), _("ファイバーを選択してください。"))
            return
        bbox = self._fiber_view_bbox(fiber)
        if bbox is None or self._afm_home_limits is None:
            return
        fx0, fx1, fy0, fy1 = bbox
        ax = self._afm_ax
        vx0, vx1 = sorted(ax.get_xlim())
        vy0, vy1 = sorted(ax.get_ylim())
        view_ratio = (vx1 - vx0) / (vy1 - vy0) if vy1 > vy0 else 1.0

        # 30% margin so the fiber is not flush with the panel edge.
        # 端に密着しないよう 30% の余裕を持たせる。
        half_x = max((fx1 - fx0) / 2, 1e-9) * 1.3
        half_y = max((fy1 - fy0) / 2, 1e-9) * 1.3
        if half_x / half_y < view_ratio:
            half_x = half_y * view_ratio
        else:
            half_y = half_x / view_ratio
        self._apply_overview_view((fx0 + fx1) / 2, (fy0 + fy1) / 2, half_x, half_y)
        self._afm_canvas.draw_idle()

    def _reset_overview_view(self) -> None:
        """
        Reset the overview to the full image without redrawing the background.
        背景を再描画せずに全体像の表示範囲を画像全体へ戻す。
        """
        if self._afm_home_limits is None or not self._overview_bg_drawn:
            return
        self._afm_ax.set_xlim(*self._afm_home_limits[0])
        self._afm_ax.set_ylim(*self._afm_home_limits[1])
        self._afm_canvas.draw_idle()

    def _rebuild_overview_artists(self) -> None:
        """
        Rebuild the AFM overview background with the current filter state.
        現在のフィルター状態に合わせて AFM 全体像の背景を再構築する。

        Without a filter, every fiber is shown with a dashed white box and its
        original index. With the height filter on, each surviving fiber keeps
        the same dashed white box and number (renumbered over the filtered
        list, matching the fiber table) and additionally has the centerline
        points of its extracted sub-segments scattered in magenta over the AFM
        image: a fiber contributes only the sub-segments whose height
        (`Fiber.height`) lies in the selected range
        (`fiber_connector.filter_fibers_by_height`).
        フィルターなしでは全ファイバーを破線白枠と元番号で表示する。高さ
        フィルター ON でも各残存ファイバーを同じ破線白枠と番号（フィルター後
        リストで振り直した、一覧テーブルと一致する番号）で表示し、さらに抽出
        された部分区間の中心線の点をマゼンタで AFM 像上に散布表示する。各
        ファイバーからは、高さ（`Fiber.height`）が範囲内の部分区間だけが残る
        （`fiber_connector.filter_fibers_by_height`）。

        In color-coded fiber mode the height background is replaced entirely by
        `_draw_overview_fibers_bg`, which honors the same filter state.
        色分けモードでは高さ背景を `_draw_overview_fibers_bg` で丸ごと差し替える
        （同じフィルター状態を反映する）。
        """
        # Color-coded fiber mode owns its own background renderer.
        # 色分けモードは専用の背景描画に委譲する。
        if self.overview_mode_var.get() == OVERVIEW_MODE_FIBERS:
            self._draw_overview_fibers_bg()
            return

        excluded = bool(self._excluded_records)
        # The shortcut below draws every fiber with its position in
        # `current_fibers`, which is only the right numbering while nothing
        # narrows the population further. The height filter does, and renumbers
        # the table over the surviving fibers, so the overview has to be
        # numbered from the same list or its labels stop naming the same
        # objects. Manual exclusions are already applied in `current_fibers`,
        # so the numbering would hold without them; they take the long path
        # only to have the count annotated in the title.
        # 下のショートカットは全ファイバーを `current_fibers` 内の位置で描画する。
        # この番号が正しいのは、母集団がそれ以上絞られていない場合だけである。
        # 高さフィルターは母集団を絞り、一覧テーブルは残ったファイバーで採番し直す
        # ため、全体像も同じリストから採番しないとラベルが同じ対象を指さなくなる。
        # 手動除外は `current_fibers` の時点で適用済みなので採番だけなら分岐は
        # 不要だが、件数をタイトルへ注記するためにこちらの経路を通す。
        if not self._filter_active and not excluded:
            self._draw_overview_background()
            return

        # Narrowed-population path (height filter, manual exclusions, or both).
        # 母集団が絞られている場合の経路（高さフィルター・手動除外・その併用）。
        filtered = self._display_fibers()
        # Compute per-axis pixel size in the selected tick-display unit.
        # 軸表示の単位に合わせて軸別のサンプリング間隔を計算する（µm/px または nm/px）。
        x_scale, y_scale, _unit_label = self._get_extent_scale_xy_and_unit()
        img = self.current_image.calibrated_image
        h_px, w_px = img.shape[:2]
        x_spp = x_scale / w_px
        y_spp = y_scale / h_px

        # Box and number each surviving fiber with the filtered-list index so
        # the overview labels match the fiber table, then overlay the magenta
        # skeleton scatter below.
        # 残存ファイバーをフィルター後リストの番号で枠付け・番号付けし、一覧
        # テーブルと一致させたうえで、下にマゼンタのスケルトン散布を重ねる。
        # Plot title text stays fixed English per the UI-string policy.
        parts = []
        if self._filter_active:
            parts.append("filter: {count} segments".format(count=len(filtered)))
        if excluded:
            # One exclusion record names one fragment, so excluding a connected
            # fibril adds one per fragment; the count says so.
            # 除外の記録は断片 1 つにつき 1 件なので、連結したフィブリルを除外すると
            # 断片の数だけ増える。表示もそのとおりに書く。
            parts.append("excluded fragments: {n}".format(
                n=len(self._excluded_records)))
        self._draw_overview_background(
            labeled_fibers=list(enumerate(filtered)),
            title_suffix="  [{parts}]".format(parts=", ".join(parts)),
        )
        ax = self._afm_ax
        # Scatter the surviving skeleton pixels of each extracted segment. The
        # track arrays are bbox-local (xtrack = global_x - x), so add the bbox
        # origin before scaling to the physical tick-display unit.
        # 抽出された各区間の残存スケルトン画素を散布表示する。track 配列は BBox
        # ローカル座標（xtrack = グローバルx - x）なので、物理表示単位へスケール
        # する前に BBox 原点を加える。
        # The magenta scatter marks pixels the height filter extracted.
        # Exclusions remove whole fibers instead of pixels, so with only those
        # applied the path above leaves the boxes and numbers without this
        # overlay.
        # マゼンタ散布は高さフィルターが抽出した画素を示す。除外は画素ではなく
        # ファイバー単位で取り除くため、除外だけが適用されている場合は上の経路で
        # 重ね描きを行わず枠と番号のみとする。
        if not self._filter_active:
            return
        for f in filtered:
            x, y, _h, _w, _unused = f.data
            # The 0.5 places each marker at the pixel center: imshow spreads
            # w columns over the extent, so column c covers [c, c+1) * x_spp.
            # 0.5 はマーカーを画素中心へ置くための補正。imshow は w 列を extent
            # 全体へ広げるため、列 c は [c, c+1) * x_spp を占める。
            ax.scatter(
                (f.xtrack + x + 0.5) * x_spp,
                (f.ytrack + y + 0.5) * y_spp,
                c="magenta", s=4, edgecolors="none",
            )

    def _binarized_backdrop(self) -> Optional[np.ndarray]:
        """
        Return the binarized fiber mask for the current dataset, or ``None``.
        現在データセットの二値化ファイバーマスクを返す。取得できなければ ``None``。

        ``binarized`` is a required ``.b2z`` key but `measure_bundle` does not
        load it, so it is read lazily on first use and cached on the tracking
        image to avoid re-reading the bundle on every color-mode redraw.
        ``binarized`` は ``.b2z`` の必須キーだが `measure_bundle` は読み込まない
        ため、初回に遅延読み込みして tracking 画像へキャッシュし、色分けモードの
        再描画ごとにバンドルを読み直さないようにする。
        """
        image = self.current_image
        if image is None:
            return None
        if image.binarized_image is not None:
            return image.binarized_image
        if not self.current_stem:
            return None
        try:
            arrays = load_bundle(self.current_stem + BUNDLE_EXT, keys=["binarized"])
            image.binarized_image = arrays["binarized"]
        except Exception:
            # Leave it unset so the caller falls back to the grayscale height image.
            # 未設定のままにし、呼び出し側でグレースケール高さ画像にフォールバックする。
            image.binarized_image = None
        return image.binarized_image

    def _draw_overview_fibers_bg(self) -> None:
        """
        Draw and cache the color-coded fiber overview background.
        色分けファイバー表示の背景を描画してキャッシュする。

        Each fiber (the filtered subset when the height filter is active,
        otherwise every fiber) is scattered in its own color over the binarized
        fiber silhouette, so which skeleton pixels belong to one fibril is
        visible at a glance. This is the primary way to verify the
        fiber-connection result, which the single-color height overview cannot
        show. vmin/vmax do not apply because the background is binary, so no
        height colorbar is drawn.
        各ファイバー（高さフィルター有効時は残存分、無効時は全ファイバー）を
        二値化シルエット上に個別色で散布し、どの骨格画素が 1 本のフィブリルに
        属するかを一目で確認できるようにする。単色の高さ表示では見えない
        ファイバー連結の結果を検証する主手段。背景が二値のため vmin/vmax は
        効かず、高さカラーバーも描かない。
        """
        if self.current_image is None:
            return
        # Extent and units follow unit_var, matching the height overview.
        # extent と単位は unit_var に従い、高さ表示と揃える。
        x_scale, y_scale, unit_label = self._get_extent_scale_xy_and_unit()
        img = self.current_image.calibrated_image
        h_px, w_px = img.shape[:2]
        x_spp = x_scale / w_px
        y_spp = y_scale / h_px
        extent = [0, w_px * x_spp, h_px * y_spp, 0]

        ax = self._afm_ax
        ax.clear()
        # A binary background carries no height scale, so drop the colorbar left
        # over from height mode instead of stacking a new one each redraw.
        # 二値背景に高さスケールは無いため、高さモードのカラーバーを削除する
        # （再描画ごとに増殖させない）。
        if self._afm_cbar is not None:
            try:
                self._afm_cbar.remove()
            except Exception:
                pass
            self._afm_cbar = None
        ax.axis("on")
        self._mark_overview_spines()

        # Prefer the binarized silhouette as a clean, high-contrast backdrop;
        # fall back to the grayscale height image if it cannot be read.
        # 高コントラストな背景として二値化シルエットを優先し、読み込めない場合は
        # グレースケールの高さ画像にフォールバックする。
        backdrop = self._binarized_backdrop()
        if backdrop is None:
            backdrop = img
        ax.imshow(backdrop, cmap="gray", extent=extent, aspect="equal")

        # This mode draws no fiber numbers or boxes, so nothing is left to cull.
        # 本モードは番号・枠を描かないため、カリング対象は空にする。
        self._overview_labels = []
        self._overview_boxes  = []

        # Color each fiber the same way in both filtered and unfiltered states.
        # フィルター有無にかかわらず同じ方式で各ファイバーを配色する。
        fibers = self._display_fibers()
        n = len(fibers)
        if n > 0:
            # Deterministic shuffle: neighboring fibers get distinct colors while
            # the same dataset always colors identically across redraws (unlike
            # the reference notebook, which re-randomizes every run).
            # 決定論的シャッフル：近接ファイバーに異なる色を与えつつ、同一データ
            # セットでは再描画ごとに同じ配色になる（毎回ランダム化する参照
            # ノートブックとは異なる）。
            order = np.random.default_rng(0).permutation(n)
            cmap = plt.get_cmap("rainbow")
            denom = max(n - 1, 1)
            for color_idx, f in zip(order, fibers):
                # f.data is OpenCV stats (x, y, width, height, area); tracks are
                # bbox-local, so add the bbox origin before scaling.
                # f.data は OpenCV 統計 (x, y, 幅, 高さ, 面積)。track は BBox
                # ローカルなので、スケールする前に BBox 原点を加える。
                x, y, _h, _w, _unused = f.data
                # +0.5 centers each marker in its pixel (see the height overview).
                # +0.5 で各マーカーを画素中心に置く（高さ表示側と同じ補正）。
                ax.scatter(
                    (f.xtrack + x + 0.5) * x_spp,
                    (f.ytrack + y + 0.5) * y_spp,
                    color=cmap(color_idx / denom),
                    s=4, alpha=0.7, edgecolors="none",
                )

        # Reuse the committed font sizes; the colorbar size is unused here.
        # 確定済みフォントサイズを流用する（ここではカラーバー用は未使用）。
        ax.set_xlabel("({0})".format(unit_label), fontsize=self.fs_label)
        ax.set_ylabel("({0})".format(unit_label), fontsize=self.fs_label)
        ax.tick_params(labelsize=self.fs_tick)

        suffix = (
            "  [filter: {count} segments]".format(count=n)
            if self._filter_active
            else "  [fibers: {count}]".format(count=n)
        )
        ax.set_title(self.current_image.name + suffix, fontsize=self.fs_title, pad=3)
        self._afm_fig.tight_layout(pad=0.5)

        self._highlight_patches = []
        self._overview_bg_drawn = True
        # Do not call draw_idle here; the caller owns the final canvas draw.
        # draw_idle はここでは呼ばない。呼び出し元が最終描画を行う。

    def _draw_overview(
        self,
        selected_fiber: Optional[Fiber] = None,
        also_selected: Sequence[Fiber] = (),
    ) -> None:
        """
        Replace only the overview highlight patches.
        全体像のハイライト枠だけを差し替える。

        The cached background is reused. If it is invalid, it is rebuilt first.
        背景は再描画せずキャッシュを使う。背景未描画の場合は先に再構築する。

        Parameters
        ----------
        selected_fiber
            Focused fiber, drawn with a solid frame. This is the one the detail
            window and the export actions act on.
            フォーカス中のファイバー。実線の枠で描く。個別表示や出力操作の対象と
            なるのはこのファイバーである。
        also_selected
            The rest of a multi-row selection, drawn with dashed frames.
            複数行選択の残り。破線の枠で描く。

        Notes
        -----
        Every selected fiber is framed, not only the focused one, so a batch
        exclusion can be checked against the image before it is applied.
        フォーカス中のものだけでなく選択中の全ファイバーを枠で示す。一括除外を
        実行する前に、その対象を画像上で確認できるようにするためである。

        When nothing else in the figure has changed since the last full draw,
        only the region around the highlights is drawn again, over the frame
        saved from that draw (`_blit_overview_overlay`), instead of a full draw
        that renders every fiber number, box and kink again. Anything else
        that changed — a rebuilt background, a pan or zoom, a culling pass —
        leaves the figure stale and is drawn in full as before.
        前回の全面描画以降に図の他の部分が何も変わっていなければ、その描画から
        保存した画面の上にハイライト周りの領域だけを描き直す
        （`_blit_overview_overlay`）。すべてのファイバー番号・枠・キンクを
        描き直す全面描画は行わない。それ以外の変更
        （背景の再構築・パンやズーム・表示範囲による絞り込み）があれば図は
        stale のままであり、従来どおり全面描画する。
        """
        if self.current_image is None:
            return

        # Decided before anything below touches the figure: removing and adding
        # the highlights marks it stale on their own.
        # 以下で図に手を加える前に判定する。ハイライトの削除と追加だけでも図は
        # stale になるためである。
        can_blit = self._overview_bg_drawn and not self._afm_fig.stale

        # Rebuild invalid backgrounds after vmin/vmax changes or explicit redraws.
        # 背景が無効なら再構築（vmin/vmax変更後の再描画ボタン経由など）。
        if not self._overview_bg_drawn:
            self._rebuild_overview_bg()

        # Remove the previous highlight patches.
        for patch in self._highlight_patches:
            try:
                patch.remove()
            except ValueError:
                pass
        self._highlight_patches = []

        # Convert pixels to the selected physical tick-display unit (per axis).
        # 軸表示単位に合わせて px → 物理スケールへ軸別変換する。
        x_scale, y_scale, _unit_label = self._get_extent_scale_xy_and_unit()
        img = self.current_image.calibrated_image
        h_px, w_px = img.shape[:2]
        x_spp = x_scale / w_px
        y_spp = y_scale / h_px

        # Draw the co-selected fibers first so the focused frame stays on top.
        # フォーカス枠が上に来るよう、同時選択されたファイバーを先に描く。
        outlines = [(f, "--", 1.2) for f in also_selected]
        if selected_fiber is not None:
            outlines.append((selected_fiber, "-", 2.0))
        for fiber, style, width in outlines:
            # `h` is the width (X extent), `w` the height (Y extent).
            # `h` は幅（X 方向）、`w` は高さ（Y 方向）。
            x, y, h, w, _unused = fiber.data
            patch = plt.Rectangle(
                (x * x_spp, y * y_spp), h * x_spp, w * y_spp,
                linewidth=width, linestyle=style, edgecolor="yellow",
                facecolor="none", animated=True,
            )
            self._afm_ax.add_patch(patch)
            self._highlight_patches.append(patch)

        # Junctions picked in the connection list; +0.5 puts the mark on the
        # pixel center, which is where imshow's extent draws that pixel.
        # 連結一覧で選んだ連結部。+0.5 で、imshow の extent がその画素を描く
        # 画素中心に印を置く。
        for jx, jy in self._junction_marks:
            (mark,) = self._afm_ax.plot(
                (jx + 0.5) * x_spp, (jy + 0.5) * y_spp,
                marker="o", markersize=14, markerfacecolor="none",
                markeredgecolor="cyan", markeredgewidth=2.0, linestyle="none",
                animated=True,
            )
            self._highlight_patches.append(mark)

        # Panning to the selection belongs to _on_fiber_select, not here: this
        # method also runs for vmin/vmax, filter, and mode changes, and moving
        # the view on those would yank a zoomed-in comparison off its region.
        # 選択位置へのパンは _on_fiber_select の仕事であり、ここではない。本
        # メソッドは vmin/vmax・フィルター・モード変更でも走るため、ここで視野を
        # 動かすと、拡大して見比べている領域から引き剥がしてしまう。
        if can_blit and self._blit_overview_overlay():
            # Only overlay artists changed, and they are now on screen, so the
            # figure matches its last draw again.
            # 変わったのは重ね描き要素だけで、それはもう画面に描かれたため、図は
            # 再び直近の描画と一致している。
            self._afm_ax.stale = False
            self._afm_fig.stale = False
        else:
            self._afm_canvas.draw_idle()   # Do not call tight_layout().

    def _mark_overview_spines(self) -> None:
        """
        Put the overview frame (spines) in the overlay.
        全体像の枠線（spines）を重ね描き要素に入れる。

        Notes
        -----
        The spines are drawn after the selection highlights (higher zorder) and
        a highlight at the image border touches them, so they are redrawn with
        the overlay to keep that order. Called after ``ax.clear()``, which
        resets the spines' properties.
        枠線は選択ハイライトより後に描かれ（zorder が高い）、画像の縁にある
        ハイライトは枠線に接するため、その順序を保つよう重ね描き要素と一緒に
        描き直す。spines の設定を初期化する ``ax.clear()`` の後に呼ぶ。
        """
        for spine in self._afm_ax.spines.values():
            spine.set_animated(True)

    def _overview_overlay_artists(self) -> list:
        """
        Return the overview artists drawn over the saved background, in draw order.
        保存した背景の上に描く全体像の要素を、描画順に返す。

        Returns
        -------
        list
            The artists marked animated — the selection highlights and junction
            marks, the fiber numbers and the spines — sorted by zorder in the
            order of `Axes.get_children`, as `Axes.draw` orders them.
            animated に指定した要素（選択ハイライトと連結部の印、ファイバー番号、
            枠線）。`Axes.draw` と同じく、`Axes.get_children` の順のまま zorder
            で並べたもの。

        Notes
        -----
        A full draw leaves animated artists out, and saving a figure draws them
        in their normal place, so an exported overview is unaffected. These
        artists are the ones a selection changes and the ones drawn above
        them.
        全面描画は animated の要素を描かず、図の保存ではそれらを本来の位置に
        描くため、出力される全体像は影響を受けない。これらの要素は、選択で
        変わる要素と、その上に描かれる要素である。
        """
        return sorted(
            (a for a in self._afm_ax.get_children() if a.get_animated()),
            key=lambda a: a.get_zorder(),
        )

    def _on_overview_drawn(self, event) -> None:
        """
        Save the backgrounds of a full overview draw and draw the overlay on it.
        全体像の全面描画の背景を保存し、その上に重ね描き要素を描く。

        Parameters
        ----------
        event
            Matplotlib ``draw_event``. Draws made while saving a figure are
            ignored: they render into another buffer and include the overlay
            themselves.
            Matplotlib の ``draw_event``。図の保存中の描画は無視する。別の
            バッファへ描かれ、重ね描き要素もそれ自身が描くためである。

        Notes
        -----
        Two copies of the rendered buffer are kept: one without the overlay,
        and one with every overlay artist except the selection highlights
        (the fiber numbers and the spines). With the extents of those artists
        they are what `_paint_overview_highlights` needs to redraw only the
        region around the highlights. The handler runs before the Tk canvas
        copies the rendered buffer to the screen, so the overlay drawn here
        appears with the full draw.
        描画済みバッファの写しを 2 つ保持する。重ね描き要素を含まないものと、
        選択ハイライト以外の重ね描き要素（ファイバー番号と枠線）を描いたもので
        ある。それらの要素の範囲とともに、`_paint_overview_highlights` が
        ハイライト周りの領域だけを描き直すのに必要なものである。この処理は
        Tk キャンバスが描画済みバッファを画面へ転送する前に走るため、ここで
        描いた重ね描き要素は全面描画と同時に表示される。
        """
        canvas = self._afm_canvas
        if event.canvas is not canvas or canvas.is_saving():
            return
        renderer = canvas.get_renderer()
        buffer = np.asarray(renderer.buffer_rgba())
        without_overlay = buffer.copy()
        highlights = {id(a) for a in self._highlight_patches}
        others = [a for a in self._overview_overlay_artists()
                  if id(a) not in highlights]
        for artist in others:
            self._afm_ax.draw_artist(artist)
        # A spine's own extent is that of its line: `Spine.get_window_extent`
        # adds the ticks, and updating them marks the figure stale, which
        # would make every later selection draw in full.
        # 枠線の範囲は線そのものの範囲とする。`Spine.get_window_extent` は
        # 目盛りを加え、その更新が図を stale にするため、以後の選択がすべて
        # 全面描画になってしまう。
        extents = [
            (a, (Patch.get_window_extent(a, renderer) if isinstance(a, Spine)
                 else a.get_window_extent(renderer)))
            for a in others if a.get_visible()
        ]
        self._afm_blit_background = (
            renderer, without_overlay, buffer.copy(), extents,
        )
        self._paint_overview_highlights()

    def _paint_overview_highlights(self) -> None:
        """
        Draw the selection highlights into the overview buffer.
        選択ハイライトを全体像のバッファへ描く。

        Notes
        -----
        The buffer is reset to the saved frame without highlights. Inside a
        rectangle R around all highlights (`OVERLAY_REGION_PAD_PX` beyond
        their extents) it is reset to the frame without any overlay, and the
        highlights and every fiber number or spine reaching R are drawn there
        in the order a full draw uses (`_overview_overlay_artists`). Outside R
        the saved frame is copied back over whatever those artists drew, so
        each pixel holds what a full draw puts there while only the artists
        near the selection are drawn.
        バッファを、保存したハイライト無しの画面に戻す。全ハイライトを囲む
        矩形 R（範囲から `OVERLAY_REGION_PAD_PX` 外側）の中は重ね描き要素を
        一切含まない画面に戻し、ハイライトと、R にかかるファイバー番号・
        枠線を、全面描画と同じ順序（`_overview_overlay_artists`）でそこに描く。
        R の外はそれらの要素が描いた分の上から保存した画面を写し戻すため、
        選択の近くの要素だけを描きながら、各画素は全面描画と同じ値になる。
        """
        renderer, without_overlay, frame, extents = self._afm_blit_background
        buffer = np.asarray(renderer.buffer_rgba())
        buffer[...] = frame
        highlights = [a for a in self._highlight_patches if a.get_visible()]
        if not highlights:
            return
        rows, cols = buffer.shape[:2]
        pad = OVERLAY_REGION_PAD_PX
        boxes = [a.get_window_extent(renderer) for a in highlights]
        # Display coordinates have their origin at the bottom left, buffer
        # rows at the top.
        # 表示座標の原点は左下、バッファの行は上から数える。
        c0 = max(0, int(np.floor(min(b.x0 for b in boxes) - pad)))
        c1 = min(cols, int(np.ceil(max(b.x1 for b in boxes) + pad)))
        r0 = max(0, int(np.floor(rows - max(b.y1 for b in boxes) - pad)))
        r1 = min(rows, int(np.ceil(rows - min(b.y0 for b in boxes) + pad)))
        if c0 >= c1 or r0 >= r1:
            return
        buffer[r0:r1, c0:c1] = without_overlay[r0:r1, c0:c1]
        reaching = {id(a) for a, box in extents
                    if box.x1 + pad > c0 and box.x0 - pad < c1
                    and rows - box.y0 + pad > r0 and rows - box.y1 - pad < r1}
        reaching.update(id(a) for a in highlights)
        for artist in self._overview_overlay_artists():
            if id(artist) in reaching:
                self._afm_ax.draw_artist(artist)
        buffer[:r0] = frame[:r0]
        buffer[r1:] = frame[r1:]
        buffer[r0:r1, :c0] = frame[r0:r1, :c0]
        buffer[r0:r1, c1:] = frame[r0:r1, c1:]

    def _blit_overview_overlay(self) -> bool:
        """
        Redraw only the selection highlights over the saved frame.
        保存した画面の上に選択ハイライトだけを描き直す。

        Returns
        -------
        bool
            Whether the highlights were drawn. ``False`` asks the caller for a
            full draw: there is no saved frame, the renderer it was saved from
            has been replaced (a resize or a saved figure), or the region
            selector, which blits its own rectangle, is active.
            ハイライトを描いたかどうか。``False`` は呼び出し側に全面描画を求める。
            保存した画面が無い、保存元のレンダラーが置き換わった（サイズ変更や
            図の保存）、または自身の矩形を blit する領域選択が有効である場合。
        """
        saved = self._afm_blit_background
        if saved is None or self._region_selector is not None:
            return False
        canvas = self._afm_canvas
        if canvas.get_renderer() is not saved[0]:
            return False
        self._paint_overview_highlights()
        canvas.blit(self._afm_fig.bbox)
        return True

    # =========================================================================
    # Drawing: fiber enlarged image
    # =========================================================================

    # =========================================================================
    # Drawing: fiber enlarged image / height profile
    # Detail image/profile actions are owned by FiberDetailWindow.
    # これらは FiberDetailWindow（別ウインドウ）に移管された。
    # The main window requests detail redraws through _update_detail_window().
    # メインウィンドウからは _update_detail_window() を経由して再描画依頼する。
    # =========================================================================

    @staticmethod
    def _format_progress_bar(done: int, total: int, width: int = 24) -> str:
        """
        Render a smooth text progress bar for the log.
        ログ用に滑らかなテキスト進捗バーを生成する。

        Eighth-block characters give the bar 8x the resolution of a whole-cell
        bar, so each ~1% worker update visibly advances it instead of standing
        still for several updates and then jumping a full cell.
        1/8 ブロック文字で、セル単位のバーの 8 倍の細かさで進み具合を表す。これにより
        ワーカーからの約 1% ごとの更新でバーが必ず少し進み、数回分まったく
        動かずに突然 1 セル飛ぶ「飛び飛び」表示を防ぐ。
        """
        frac = (done / total) if total > 0 else 0.0
        frac = 0.0 if frac < 0.0 else (1.0 if frac > 1.0 else frac)
        # Quantize to eighth-cell steps (width * 8 sub-steps total).
        eighths = int(round(frac * width * 8))
        full, rem = divmod(eighths, 8)
        partials = " ▏▎▍▌▋▊▉"   # index 0 = none, 1..7 = left eighth blocks
        bar = "█" * full
        if full < width:
            if rem:
                bar += partials[rem] + "░" * (width - full - 1)
            else:
                bar += "░" * (width - full)
        pct = int(round(frac * 100))
        return f"  [{bar}] {done}/{total} ({pct}%)"

    def _show_progress(self, label: str = "", value: int = 0) -> None:
        """
        Begin a progress run shown as a single, in-place log line.
        進捗の表示を開始する（ログ内の 1 行を上書き更新する方式）。

        Progress is rendered in the log rather than a separate widget, so this
        only arms the next update to append a fresh bar line; subsequent
        updates overwrite that line.
        進捗は専用ウィジェットではなくログに描画するため、ここでは次の更新で
        バー行を新規追加するよう状態を整えるだけ。以降の更新は同じ行を上書きする。
        """
        self._progress_started = False

    def _hide_progress(self) -> None:
        """
        End the current progress run.
        進捗の表示を終了する。

        Resets the in-place update state so the next run starts on a new line.
        上書き更新の状態をリセットし、次回の進捗が新しい行から始まるようにする。
        """
        self._progress_started = False

    # =========================================================================
    # Height filter
    # =========================================================================

    def _on_filter_toggle(self) -> None:
        """
        Handle height-filter checkbox changes.
        高さフィルターのチェックボックス変更を処理する。

        On applies the committed filter range; off resets the filter.
        ON では確定済み範囲を適用し、OFF ではフィルターを解除する。
        """
        if self.current_image is None:
            # Keep only the checkbox state until a dataset is selected.
            # データ未選択ならチェック状態だけ保持する（後で適用される）。
            return
        if self.filter_enabled_var.get():
            self._apply_filter()
        else:
            self._reset_filter()

    def _apply_filter(self) -> None:
        """
        Apply the committed height-filter range in a worker thread.
        確定済みの高さフィルター範囲をワーカースレッドで適用する。
        """
        if self.current_image is None:
            return
        # Use committed filter_min/filter_max values.
        # 内部状態（確定済みの filter_min/max）を使う。
        lo = self.filter_min
        hi = self.filter_max
        if lo >= hi:
            # Invalid committed state should be rare because commit already validates it.
            # 内部状態が不正なら適用しない（commit時にチェック済みなので通常起きない）。
            return

        self._set_ui_enabled(False)
        self._show_progress(_("フィルター適用中..."), 0)
        self._log(
            (_("フィルター適用中: 高さ {lo}〜{hi}") + " nm").format(lo=lo, hi=hi)
        )

        image = self.current_image
        # Filter the measured population (current_fibers), which already has
        # the exclusions and any connection applied, rather than the raw
        # skeleton: an excluded fiber stays out, the "connect, then filter"
        # order is preserved so the connector cannot bridge across regions the
        # filter removes, and one definition of a height-band piece holds
        # whether or not anything in the image is connected.
        # 生スケルトンではなく計測対象の母集団（current_fibers。除外と連結を
        # 適用済み）をフィルターする。除外したファイバーは外れたままとなり、
        # 「連結してからフィルター」の順序が保たれて連結器がフィルターで除去した
        # 領域を橋渡しで埋め戻すことはなく、画像内に連結があってもなくても高さ帯の
        # 区間は 1 つの定義で作られる。
        connected_fibers = self.current_fibers
        # A piece of a fibril is judged at its bridges as the fibril was.
        # フィブリルの一部は、橋渡し部でフィブリルと同じく判定する。
        judge_bridge_kinks = bool(self.connect_plan.params.judge_bridge_kinks)

        def _worker():
            """
            Extract specific-height fiber segments off the Tk main thread.
            Tk メインスレッド外で特定高さのファイバー区間を抽出する。
            """
            try:
                _last_pct_ref = [-1]
                def _progress(done: int, total: int) -> None:
                    """
                    Forward height-filter rebuild progress to the UI queue.
                    高さフィルター再構築の進捗を UI キューへ転送する。
                    """
                    pct = int(done / total * 100) if total > 0 else 0
                    if pct != _last_pct_ref[0]:
                        _last_pct_ref[0] = pct
                        self.ui_queue.put(("progress", (done, total)))

                # Test each fiber against its own height profile (including the
                # interpolated bridge heights of a connected fibril) and slice
                # out the in-band runs, so the filter isolates the portions at a
                # target height (e.g. dents) rather than selecting whole fibers
                # by a summary statistic, and an in-band bridge keeps a fibril
                # joined instead of re-splitting it.
                # 各ファイバーを自身の高さプロファイル（連結フィブリルでは橋渡しの
                # 補間値を含む）で判定し帯域内区間を切り出す。要約統計でファイバーを
                # 丸ごと選ぶのではなく特定高さの箇所（凹みなど）を切り出し、帯域内の
                # 橋渡しはフィブリルを連結したまま保つ。
                result = filter_fibers_by_height(
                    image, connected_fibers, lo, hi, progress_cb=_progress,
                    judge_bridge_kinks=judge_bridge_kinks,
                )
                self.ui_queue.put(("filter_done", (result, lo, hi)))
            except Exception:
                self.ui_queue.put(("filter_error", traceback.format_exc()))

        threading.Thread(target=_worker, daemon=True).start()

    def _on_filter_done(self, filtered, lo, hi) -> None:
        """
        Apply completed filter results to the UI.
        完了したフィルター結果を UI に反映する。
        """
        self._filter_active   = True
        self._filtered_fibers = filtered
        self._populate_fiber_table(self._display_fibers())
        self._clear_fiber_selection()

        # Rebuild the overview so the extracted skeleton pixels are scattered
        # over the AFM image. The drawing itself lives in _rebuild_overview_bg
        # so the filtered overview is defined in one place.
        # 抽出スケルトン画素を AFM 像上に散布表示するため全体像を再構築する。
        # 描画本体は _rebuild_overview_bg に一本化している。
        self._overview_bg_drawn = False
        self._rebuild_overview_bg()
        self._afm_canvas.draw_idle()

        self._log(
            (_("フィルター適用完了: 高さ {lo}〜{hi}") + " nm → "
             + _("{count} 件")).format(lo=lo, hi=hi, count=len(filtered))
        )

    def _reset_filter(self) -> None:
        """
        Clear the height filter and restore the full fiber table.
        高さフィルターを解除し、全ファイバーの一覧に戻す。
        """
        self._filter_active   = False
        self._filtered_fibers = []
        if self.current_image is not None:
            self._populate_fiber_table(self._display_fibers())
            self._clear_fiber_selection()
            self._overview_bg_drawn = False
            self._rebuild_overview_bg()
            self._afm_canvas.draw_idle()
        self._log(_("フィルターをリセットしました。"))

    # =========================================================================
    # Fiber connection (whole-fibril)
    # =========================================================================

    def _report_connection_result(self, before: int, after: int) -> None:
        """
        Log how many fibers the connector joined, and flag a run that joined none.
        連結器が何本を連結したかをログに出し、1 件も連結しなかった実行を知らせる。

        Parameters
        ----------
        before
            Fibers that entered reconnection.
            再結合へ入った本数。
        after
            Fibers that came out of it.
            再結合から出てきた本数。

        Notes
        -----
        A log line saying only that connection is enabled cannot tell a run
        that joined nothing from a run that joined everything, so the counts
        are reported.
        連結が有効であることだけを伝えるログでは、1 件も連結しなかった実行と
        すべて連結した実行を見分けられないため、件数を報告する。

        Joining nothing is a legitimate result, not an error — a well dispersed
        specimen has no fragments to rejoin — so it is reported rather than
        treated as a failure, and the checkbox is left as the user set it. The
        dialog appears only when the user just pressed the checkbox: on a
        dataset switch the same message would interrupt every load.
        1 件も連結しないことは正当な結果でありエラーではない。よく分散した試料には
        再結合すべき断片が存在しない。したがって失敗として扱わず報告にとどめ、
        チェックボックスはユーザーが設定したままにする。ダイアログはユーザーが
        チェックボックスを操作した直後にだけ出す。データセット切替のたびに同じ
        メッセージを出せば、読み込みのたびに操作を遮ることになる。
        """
        if not self.connect_plan.chains:
            return

        joins = max(0, before - after)
        self._log(_(
            "ファイバー連結: 断片 {before} 本 → フィブリル {after} 本"
            "（{joins} 件連結）"
        ).format(before=before, after=after, joins=joins))

    def _surviving_fragments(self) -> List[Fiber]:
        """
        Return the fragments the plan is applied to, after exclusions.
        除外を適用した後の、プランの適用対象となる断片を返す。

        Notes
        -----
        The same list `afm_nanofiber_analyzer.measure.curate_fibers` builds the population from,
        so a chain index here means the same fragment it does there. Deriving
        it rather than caching it is what keeps the two from drifting when an
        exclusion changes.
        `afm_nanofiber_analyzer.measure.curate_fibers` が母集団を組み立てる際に使うものと同じリスト
        であり、ここでの連鎖インデックスは向こうと同じ断片を指す。保持せず毎回
        導出することで、除外が変わったときに両者がずれない。
        """
        if not self.current_fragments:
            return []
        if not self._excluded_records:
            return list(self.current_fragments)
        anchors = [(r["x"], r["y"]) for r in self._excluded_records]
        drop = excluded_flags(self.current_fragments, anchors)
        return [f for f, d in zip(self.current_fragments, drop) if not d]

    def _display_chains(self) -> List[List[tuple]]:
        """
        Return one chain per displayed fiber, in the displayed order.
        表示中のファイバー 1 本につき 1 本の連鎖を、表示順で返す。

        Returns
        -------
        list of list of tuple
            ``(fragment_index, flip)`` per member, indexed into
            `_surviving_fragments`. A fiber that is a bare fragment gets a
            one-member chain, so a manual connection treats a fragment and a
            fibril alike.
            `_surviving_fragments` を参照する ``(断片インデックス, 反転)`` を
            メンバーごとに持つ。素の断片であるファイバーは 1 メンバーの連鎖に
            なるため、手動連結は断片とフィブリルを同じものとして扱える。

        Notes
        -----
        Built to the same ordering rule
        `afm_nanofiber_analyzer.fiber_connector.build_connected_fibers` uses — a chain sits at its
        lowest member index — so entry ``i`` here is the chain behind displayed
        fiber ``i``. Any other rule would connect the wrong pair of fibers
        while showing the right ones.
        `afm_nanofiber_analyzer.fiber_connector.build_connected_fibers` と同じ並び順の規則（連鎖は
        その最小メンバーインデックスの位置に入る）で構築するため、ここでの要素
        ``i`` は表示中のファイバー ``i`` の背後にある連鎖である。他の規則にすると、
        正しいファイバーを表示しながら誤った組を連結することになる。
        """
        fragments = self._surviving_fragments()
        if not fragments:
            return []
        chains, _missing, _splits = resolve_plan_chains(
            fragments, self.connect_plan,
        )
        head = {min(int(i) for i, _f in c): c for c in chains}
        claimed = {int(i) for c in chains for i, _f in c}
        out: List[List[tuple]] = []
        for i in range(len(fragments)):
            if i in head:
                out.append([(int(j), bool(f)) for j, f in head[i]])
            elif i not in claimed:
                out.append([(i, False)])
        return out

    def _set_connect_plan(
        self, plan: ConnectionPlan, message: str, action: str,
    ) -> None:
        """
        Adopt a new connection result and rebuild everything that reads it.
        新しい連結結果を採用し、それを参照する表示を組み立て直す。

        Parameters
        ----------
        plan
            Result to adopt.
            採用する結果。
        message
            Log line describing the act, already localized.
            操作を説明するログ行。翻訳済みのものを渡す。
        action
            Short localized name of the act, recorded with the undo step so
            the undo can say what it took back.
            操作の短い名前（翻訳済み）。取り消し履歴に記録し、元に戻したときに
            何を戻したかを示すために使う。

        Notes
        -----
        The plan the window held is pushed onto the undo history first, so
        every path that changes the connection is undoable by one press
        without each caller having to remember to record it.
        直前までウインドウが保持していたプランを先に取消履歴へ積む。これにより、
        連結を変更するすべての経路が 1 回の押下で戻せるようになり、呼び出し側が
        記録を忘れる余地が無くなる。
        """
        self._connect_history.append((self.connect_plan, action))
        self.connect_plan = plan
        self._log(message)
        self._commit_connection()

    def _commit_connection(self) -> None:
        """
        Apply a connection change in memory and record whether it is saved.
        連結の変更をメモリ上に反映し、保存済みかどうかを記録する。

        Notes
        -----
        The counterpart of `_commit_exclusions`, and deliberately its twin:
        both compare against what is on disk rather than marking that
        something was touched, so a change walked back to the saved state
        leaves nothing pending.
        `_commit_exclusions` の対応物であり、意図的にその双子としている。両者とも
        「触った」という印ではなくディスク上の内容との比較を行うため、保存済みの
        状態まで戻した変更には保留が残らない。
        """
        self._refresh_curation_button()
        self._recurate_population()

    def _on_auto_connect(self) -> None:
        """
        Search for continuations and adopt the result as the connection.
        続きとなる断片を探索し、その結果を連結として採用する。

        Notes
        -----
        The search runs over the traced fragments, not over the fibrils
        currently on screen, so it produces a whole result rather than
        extending one. That is why an existing connection is discarded rather
        than added to: growing a fibril that is already the product of earlier
        decisions would mix a fresh search with those decisions into something
        the user could not take apart again.
        探索は画面上のフィブリルではなく追跡済みの断片に対して実行されるため、
        既存の連結を延長するのではなく結果全体を生む。既存の連結へ追加するのでは
        なく破棄するのはそのためである。過去の判断の産物であるフィブリルをさらに
        成長させると、新しい探索とそれらの判断が混ざり、ユーザーには二度と切り
        分けられないものになる。
        """
        if self.current_image is None or not self.current_fragments:
            messagebox.showinfo(_("情報"), _("データセットを選択してください。"))
            return
        if self.is_running:
            self._log(_("読み込み中です。しばらくお待ちください。"))
            return

        if self.connect_plan.chains:
            if not messagebox.askyesno(_("確認"), _(
                "現在の連結結果（フィブリル {n} 本）は破棄され、自動連結の結果に"
                "置き換わります。手動で連結したものも含まれます。\n"
                "よろしいですか？"
            ).format(n=len(self.connect_plan.chains))):
                return

        fragments = self._surviving_fragments()
        if not fragments:
            messagebox.showinfo(_("情報"), _("連結できるファイバーがありません。"))
            return

        image = self.current_image
        params = self.connect_params
        stem = self.current_stem
        digest = self._skeleton_digest
        self.is_running = True
        self._set_ui_enabled(False)
        self._show_progress(_("自動連結中..."), 0)

        def _worker():
            """
            Search for continuations off the Tk main thread.
            Tk メインスレッド外で、続きとなる断片を探索する。
            """
            try:
                def _progress(done: int, total: int) -> None:
                    self.ui_queue.put(("progress", (done, total)))

                chains = plan_from_auto_connect(
                    image, fragments, params, progress_cb=_progress,
                )
                self.ui_queue.put((
                    "auto_connected",
                    plan_from_chains(
                        fragments, chains, params, digest=digest or "",
                    ),
                ))
            except Exception:
                self.ui_queue.put(("file_error", (stem, traceback.format_exc())))

        threading.Thread(target=_worker, daemon=True).start()

    def _on_auto_connected(self, plan: ConnectionPlan) -> None:
        """
        Adopt the plan the automatic search produced.
        自動探索が生成したプランを採用する。

        Parameters
        ----------
        plan
            Search result.
            探索の結果。

        Notes
        -----
        Joining nothing is a legitimate outcome, not an error — a well
        dispersed specimen has no fragments to rejoin — so it is reported and
        the plan is adopted as it stands. Treating it as a failure would
        invite tuning the thresholds until the number looked right.
        1 件も連結しないことは正当な結果でありエラーではない。よく分散した試料には
        再結合すべき断片が存在しない。したがって報告したうえでプランをそのまま採用
        する。失敗として扱えば、数字が良く見えるまでしきい値を調整することを招く。
        """
        self.is_running = False
        self._set_ui_enabled(True)
        self._hide_progress()
        if not plan.chains:
            self._log(_("自動連結: 連結できる断片はありませんでした。"))
            messagebox.showinfo(
                _("情報"),
                _("連結できる断片がありませんでした。\n"
                  "この画像では、交差や隙間で分断された断片が見つからないという"
                  "ことです。条件を変えたい場合は「自動連結の設定」のしきい値を"
                  "変更してから、もう一度実行してください。"),
            )
            return
        self._set_connect_plan(plan, _(
            "自動連結を実行しました: フィブリル {n} 本（断片 {m} 本を連結）"
        ).format(n=len(plan.chains), m=plan.joined_fragment_count()),
            _("自動連結"))

    def _on_manual_connect(self) -> None:
        """
        Offer the connection candidates for the selected fiber.
        選択中のファイバーに対する連結候補を提示する。
        """
        if self.current_image is None:
            messagebox.showinfo(_("情報"), _("データセットを選択してください。"))
            return
        index = self._selected_display_index()
        if index is None:
            messagebox.showinfo(
                _("情報"), _("連結するファイバーを 1 本だけ選択してください。"),
            )
            return
        if not self._candidate_cache.get(index):
            messagebox.showinfo(
                _("情報"),
                _("このファイバーの端の近くに、連結できる相手がありません。"),
            )
            return
        if self._candidate_window is not None \
                and self._candidate_window.winfo_exists():
            self._candidate_window.destroy()
        self._candidate_window = ConnectCandidateWindow(self, index)

    def _apply_manual_connection(self, index: int, candidate: dict) -> None:
        """
        Join the selected fiber to a chosen candidate.
        選択中のファイバーを、選ばれた候補へ連結する。

        Parameters
        ----------
        index
            Position in the displayed population of the fiber being extended.
            延長する側のファイバーの、表示中の母集団での位置。
        candidate
            One entry from `afm_nanofiber_analyzer.fiber_connector.connection_candidates`.
            `afm_nanofiber_analyzer.fiber_connector.connection_candidates` の要素 1 つ。
        """
        fragments = self._surviving_fragments()
        chains = self._display_chains()
        if index >= len(chains) or candidate["index"] >= len(chains):
            self._log(_("連結対象が変化したため、連結を中止しました。"))
            return

        merged = chain_for_manual_join(
            chains, index, candidate["self_end"],
            candidate["index"], candidate["other_end"],
        )
        # The merged chain sits where the extended fiber was; take it back out
        # so only the new fibril is recorded, leaving every other chain in the
        # plan exactly as it was.
        # 統合された連鎖は、延長した側のファイバーがあった位置に入る。そこから
        # 取り出し、新しいフィブリルだけを記録することで、プラン内の他の連鎖は
        # そのまま残る。
        position = index if index < candidate["index"] else index - 1
        members = [
            ChainMember(anchor=fiber_anchor(fragments[i]), flip=bool(flip))
            for i, flip in merged[position]
        ]
        self._set_connect_plan(
            plan_with_chain(self.connect_plan, members),
            _("手動で連結しました: 断片 {n} 本のフィブリル"
              "（距離 {d:.1f} px / 角度 {a:.0f} 度{auto}）").format(
                n=len(members), d=candidate["distance"], a=candidate["angle"],
                auto="" if candidate["auto"] else _(" / 自動連結の条件外"),
            ),
            _("手動連結"),
        )

    def _junction_rows(self) -> List[dict]:
        """
        List every junction of the displayed fibrils.
        表示中のフィブリルのすべての連結部を列挙する。

        Returns
        -------
        list of dict
            One entry per pair of adjacent chain members, with ``fiber`` (the
            fibril's position in the displayed population), ``anchors`` (the
            two members' anchor pixels, as `plan_without_junctions` takes
            them), ``x`` / ``y`` (the midpoint of the two docked ends, in whole
            image pixels) and ``gap`` (the distance between those ends, px).
            隣接する連鎖メンバーの組ごとに 1 エントリ。``fiber``（表示中の母集団
            でのフィブリルの位置）、``anchors``（2 メンバーのアンカー画素。
            `plan_without_junctions` が受け取る形）、``x`` / ``y``（繋がれた
            2 端の中点。全体像の画素座標）、``gap``（その 2 端の距離、px）を持つ。

        Notes
        -----
        The position is taken from the skeleton pixels the chain docks, which
        are what the connector joined, not from the drawn centerline.
        位置は描画される中心線ではなく、連鎖が繋ぐスケルトン画素から取る。
        連結器が繋いだのはそちらだからである。
        """
        def end_pixel(frag: Fiber, last: bool) -> Tuple[float, float]:
            """Return one end of a fragment's skeleton track in image pixels."""
            sx, sy = skeleton_track(frag)
            k = -1 if last else 0
            return float(sx[k] + frag.data[0]), float(sy[k] + frag.data[1])

        fragments = self._surviving_fragments()
        rows: List[dict] = []
        for d, chain in enumerate(self._display_chains()):
            for (a, flip_a), (b, flip_b) in zip(chain, chain[1:]):
                # A member runs forward unless flipped, so the end that meets
                # the next member is its last pixel, or its first if flipped.
                # メンバーは反転していなければ順方向に進むため、次のメンバーと
                # 接する端は最後の画素、反転していれば最初の画素である。
                ax, ay = end_pixel(fragments[a], last=not flip_a)
                bx, by = end_pixel(fragments[b], last=flip_b)
                rows.append({
                    "fiber": d,
                    "anchors": (
                        fiber_anchor(fragments[a]), fiber_anchor(fragments[b]),
                    ),
                    "x": (ax + bx) / 2.0,
                    "y": (ay + by) / 2.0,
                    "gap": float(np.hypot(ax - bx, ay - by)),
                })
        return rows

    def _on_open_connection_list(self) -> None:
        """
        Open the non-modal connection list, reusing one instance.
        非モーダルの連結一覧ウインドウを開く（インスタンスは 1 つを再利用）。
        """
        if self.current_image is None:
            messagebox.showinfo(_("情報"), _("データセットを選択してください。"))
            return
        window = self._connection_list_window
        if window is not None and window.winfo_exists():
            window.reload()
            window.deiconify()
            window.lift()
            return
        self._connection_list_window = ConnectionListWindow(self)

    def _on_connection_list_closed(self) -> None:
        """
        Forget the connection list and remove its marks from the overview.
        連結一覧ウインドウへの参照を捨て、全体像からその印を消す。
        """
        self._connection_list_window = None
        self.set_junction_marks([])

    def set_junction_marks(self, marks: Sequence[Tuple[float, float]]) -> None:
        """
        Mark junctions on the overview and redraw its highlight.
        全体像に連結部の印を付け、ハイライトを描き直す。

        Parameters
        ----------
        marks
            ``(x, y)`` junction positions in whole-image pixels.
            全体像の画素座標での連結部の位置 ``(x, y)``。
        """
        self._junction_marks = [(float(x), float(y)) for x, y in marks]
        if self.current_image is None:
            return
        fiber = self._current_fiber()
        others = [f for f in self._selected_fibers() if f is not fiber]
        self._draw_overview(selected_fiber=fiber, also_selected=others)

    def _refresh_connection_list(self) -> None:
        """
        Refill the connection list, if open, after the population changed.
        母集団が変化した後、連結一覧ウインドウが開いていれば内容を作り直す。
        """
        window = self._connection_list_window
        if window is not None and window.winfo_exists():
            window.reload()

    def disconnect_junctions(self, rows: Sequence[dict]) -> None:
        """
        Cut the given junctions and keep every other join.
        指定した連結部を切り、他の連結はすべて保つ。

        Parameters
        ----------
        rows
            Entries from `_junction_rows`.
            `_junction_rows` の要素。
        """
        if not rows:
            return
        fibrils = len({r["fiber"] for r in rows})
        self._set_connect_plan(
            plan_without_junctions(
                self.connect_plan, [r["anchors"] for r in rows],
            ),
            _("連結を解除しました: {n} 箇所（フィブリル {m} 本）").format(
                n=len(rows), m=fibrils,
            ),
            _("連結の解除"),
        )

    def disconnect_all(self) -> None:
        """
        Remove every connection of the current dataset.
        現在のデータセットのすべての連結を解除する。

        Notes
        -----
        The thresholds and the skeleton fingerprint are kept: this clears the
        decision, not the settings it was searched with, and saving it records
        that nothing is connected rather than deleting the file.
        しきい値と骨格の指紋は保つ。消すのは決定であって、探索に使った設定では
        ない。保存するとファイルは削除されず、「何も連結しない」ことが記録される。
        """
        plan = self.connect_plan
        if not plan.chains:
            return
        self._set_connect_plan(
            ConnectionPlan(
                chains=(),
                params=plan.params,
                skeleton_digest=plan.skeleton_digest,
                fragment_count=plan.fragment_count,
            ),
            _("すべての連結を解除しました: フィブリル {n} 本を断片へ戻しました。"
              ).format(n=len(plan.chains)),
            _("すべての連結の解除"),
        )

    def _on_undo_connect(self) -> None:
        """
        Undo the most recent connection change for the current dataset.
        現在のデータセットで最後に行った連結の変更を元に戻す。

        Notes
        -----
        Every change is undoable, a disconnection included, so undoing one
        joins the fibril again. The log names the act that was taken back, so
        a join reappearing is visibly the undo of a disconnection.
        解除を含むすべての変更を元に戻せるため、解除を元に戻すとフィブリルは再び
        繋がる。ログには元に戻した操作の名前を出し、再び繋がったのが解除の取り消し
        によるものだと分かるようにする。
        """
        if not self._connect_history:
            messagebox.showinfo(_("情報"), _("元に戻せる連結操作がありません。"))
            return
        previous, action = self._connect_history.pop()
        self.connect_plan = previous
        self._log(_("「{action}」を元に戻しました。").format(action=action))
        self._commit_connection()

    def _open_connect_settings(self) -> None:
        """
        Open the non-modal connection-settings window, reusing one instance.
        非モーダルの連結設定ウインドウを開く（インスタンスは 1 つを再利用）。
        """
        if self._connect_window is not None and self._connect_window.winfo_exists():
            try:
                self._connect_window.deiconify()
                self._connect_window.lift()
                self._connect_window.focus_set()
            except Exception:
                # Recreate the window if the stored reference is stale.
                # 参照が壊れていれば作り直す。
                self._connect_window = None
                self._open_connect_settings()
            return
        self._connect_window = ConnectSettingsWindow(self)

    def _apply_connect_params(self, params: ConnectParams) -> None:
        """
        Store the connection settings: the thresholds the next automatic search
        will use, and whether bends at the bridges are judged.
        連結の設定を保存する。次回の自動連結が使うしきい値と、橋渡し部の折れを
        判定するかどうか。

        Notes
        -----
        A threshold change re-analyzes nothing and changes no fiber. The
        thresholds are inputs to the automatic search, and the search is an
        action the user takes; they are not a mode the measured population is
        derived through, so editing one never re-runs the analysis behind the
        user; the search runs only when its button is pressed.
        しきい値の変更では再解析は行わず、ファイバーも変化しない。しきい値は
        自動探索への入力であり、探索はユーザーが起こす操作である。計測対象の母集団が
        そこを経由して導出されるようなモードではないため、編集してもユーザーの背後で
        解析が走り直すことはなく、探索はそのボタンを押したときだけ実行する。

        `ConnectParams.judge_bridge_kinks` is the exception: it decides which
        bends of the fibrils already built are judged, so a change to it is
        applied to the current connection at once and the connected fibrils'
        kinks are judged again.
        `ConnectParams.judge_bridge_kinks` は例外である。組み立て済みのフィブリルの
        どの折れを判定するかを決めるため、変更は現在の連結に直ちに反映し、連結した
        フィブリルのキンクを判定し直す。
        """
        bridge_changed = (
            params.judge_bridge_kinks != self.connect_plan.params.judge_bridge_kinks)
        thresholds_changed = replace(
            params, judge_bridge_kinks=self.connect_params.judge_bridge_kinks,
        ) != self.connect_params
        self.connect_params = params
        if bridge_changed:
            # This setting decides which bends of the fibrils already built
            # are judged, so it takes effect on the current connection at
            # once, unlike the search thresholds.
            # この設定は組み立て済みのフィブリルのどの折れを判定するかを決めるため、
            # 探索のしきい値と違い、現在の連結に直ちに反映する。
            self.connect_plan = replace(
                self.connect_plan,
                params=replace(self.connect_plan.params,
                               judge_bridge_kinks=params.judge_bridge_kinks),
            )
            self._commit_connection()
            at_bridge = sum(len(unjudged_split(f)[1]) for f in self.current_fibers)
            if params.judge_bridge_kinks:
                self._log(_(
                    "継ぎ目の折れもキンクとして判定します。連結したフィブリルのキンクを"
                    "判定し直しました。"
                ))
            else:
                self._log(_(
                    "継ぎ目の折れは判定しません。連結したフィブリルのキンクを判定し直し、"
                    "継ぎ目にかかる折れ {n} 箇所を判定しない折れ（マゼンタの菱形）にしました。"
                ).format(n=at_bridge))
            if not thresholds_changed:
                return
        self._log(_(
            "自動連結のしきい値を更新しました。"
            "「自動連結」を実行すると反映されます。"
        ))
        self._refresh_curation_button()

    def _on_connect_window_closed(self) -> None:
        """
        Clear the stored connection-settings window reference after close.
        連結設定ウインドウのクローズ後に参照をクリアする。
        """
        self._connect_window = None

    def _connect_path(self) -> str:
        """
        Return the connection-result sidecar path for the current dataset.
        現在のデータセットに対応する連結結果サイドカーのパスを返す。
        """
        return connect_path_for(self.current_stem + BUNDLE_EXT)

    def _current_connect_key(self) -> str:
        """
        Return the comparison key for the connection state now in the UI.
        現在 UI 上にある連結状態の比較キーを返す。
        """
        return plan_state_key(self.connect_plan)

    def _restore_connect_plan(self, stem: str) -> None:
        """
        Adopt a dataset's saved connection result before it is analyzed.
        データセットの解析前に、保存済みの連結結果を採用する。

        Parameters
        ----------
        stem
            Dataset stem about to be analyzed.
            これから解析するデータセットの stem。

        Notes
        -----
        A bundle whose sidecar records a connection is shown connected that
        way, so what this window displays and what GUI03 aggregates from the
        same file cannot disagree. A bundle without a sidecar starts
        unconnected — a result cannot carry over to another image, because its
        chains name fragments of the image it was made on — while the
        thresholds are kept, so working through a folder does not reset them at
        every step. The save button then reports that this bundle has not been
        recorded yet.
        サイドカーが連結を記録しているバンドルは、その通りに連結した状態で表示
        する。同じファイルについてこのウインドウの表示と GUI03 の集計が食い違わ
        ないようにするためである。サイドカーの無いバンドルは未連結で始まる。結果は
        別の画像へ持ち越せない。その連鎖は、作られた画像の断片を指しているためで
        ある。一方でしきい値は保つため、フォルダを順に処理しても毎回リセットされ
        ない。この場合、保存ボタンが「このバンドルはまだ記録されていない」ことを
        示す。

        A sidecar that cannot be read is reported and treated as absent for
        this session, matching how a broken exclusion file is handled: it is
        left on disk untouched so a hand-edited file can still be repaired.
        読み込めないサイドカーは報告のうえ、このセッションに限り無いものとして
        扱う。壊れた除外ファイルと同じ扱いであり、手編集したファイルを修復できる
        よう、ディスク上のファイルには手を触れない。
        """
        plan = None
        try:
            plan = load_connect_plan(connect_path_for(stem + BUNDLE_EXT))
        except Exception as e:
            self._log(_("連結ファイルを読めませんでした: {err}").format(err=e))

        if plan is None:
            # No saved decision for this bundle. A missing file measures as
            # "not connected", so it is compared as that: with nothing
            # connected there is nothing to write and the save button stays
            # quiet. This is not the ``None`` that means no dataset is loaded.
            # このバンドルには保存済みの決定が無い。ファイルが無い状態は「連結
            # なし」として計測されるため、比較でもそう扱う。何も連結されていなけ
            # れば書き出すものは無く、保存ボタンは静かなままである。これはデータ
            # セット未読込を意味する ``None`` とは別の状態である。
            self.connect_plan = ConnectionPlan(params=self.connect_params)
            self._connect_saved_key = plan_state_key(None)
            return

        self.connect_plan = plan
        self.connect_params = plan.params
        self._connect_saved_key = plan_state_key(plan)
        if plan.chains:
            self._log(_(
                "連結を復元しました: フィブリル {n} 本（断片 {m} 本）"
            ).format(n=len(plan.chains), m=plan.joined_fragment_count()))
        else:
            self._log(_("連結を復元しました: 連結なし"))

    # =========================================================================
    # Automatic vrange toggle
    # =========================================================================

    def _on_auto_vrange_toggle(self) -> None:
        """
        Handle the vmin/vmax auto checkbox.
        vmin/vmax の自動チェックボックスを処理する。

        Switching on recomputes vmin/vmax from the current image; switching off
        keeps the current values.
        ON へ切り替えた瞬間に現在画像から再計算し、OFF では現在値を維持する。
        """
        if not self.auto_vrange_var.get():
            return
        if self.current_image is None or self.current_image.calibrated_image is None:
            return
        self._apply_auto_vrange(
            self.current_image.calibrated_image,
            mask=self.current_image.skeleton_image,
            log=True,
        )
        # Update the drawings as well.
        self._overview_bg_drawn = False
        fiber = self._current_fiber()
        if fiber is not None:
            self._draw_overview(selected_fiber=fiber)
            self._update_detail_window(fiber)
        elif self.current_image is not None:
            # Dispatch by display mode so a mode-mismatched background is not drawn.
            # 表示モードで分岐し、モード不一致の背景を描かないようにする。
            self._rebuild_overview_bg()
            self._afm_canvas.draw_idle()

    def _on_overview_mode_change(self) -> None:
        """
        Redraw the overview in place after switching display mode.
        表示モード切替後に全体像を同じ場所で再描画する。

        Height and fiber modes are two renderings of the same overview, so only
        the cached background is invalidated and rebuilt; the current selection,
        height filter, vmin/vmax, and font sizes are preserved.
        高さ／色分けは同一全体像の描き分けなので、背景キャッシュだけを無効化して
        再構築し、選択・高さフィルター・vmin/vmax・フォントサイズは保持する。
        """
        if self.current_image is None:
            return
        self._overview_bg_drawn = False
        fiber = self._current_fiber()
        if fiber is not None:
            # _draw_overview rebuilds the invalidated background (mode-aware via
            # _rebuild_overview_bg) and re-adds the selection highlight.
            # _draw_overview は無効化した背景を（_rebuild_overview_bg 経由で
            # モード対応で）再構築し、選択ハイライトを付け直す。
            self._draw_overview(selected_fiber=fiber)
        else:
            self._rebuild_overview_bg()
            self._afm_canvas.draw_idle()

    def _redraw_profile(self) -> None:
        """
        Redraw only the detail-window profile after display-option changes.
        表示オプション変更後、個別表示のプロファイルだけを再描画する。
        """
        if self._detail_window_alive():
            self._detail_window.redraw_profile_only()

    # =========================================================================
    # Detail-window management
    # =========================================================================

    def _detail_window_alive(self) -> bool:
        """
        Return whether the detail window exists and is alive.
        個別表示ウインドウが存在し、生きているかを返す。
        """
        return self._detail_window is not None and self._detail_window.winfo_exists()

    def _open_detail_window(self) -> None:
        """
        Open the non-modal detail window for the selected fiber.
        選択ファイバー用の非モーダル個別表示ウインドウを開く。
        """
        fiber = self._current_fiber()
        if fiber is None:
            messagebox.showinfo(_("情報"), _("ファイバーを選択してください。"))
            return

        if self._detail_window_alive():
            # Bring the existing window forward and update it to the current fiber.
            # 既に開いていれば前面に出して内容を最新に更新する。
            try:
                self._detail_window.update_fiber(fiber)
                self._detail_window.deiconify()
                self._detail_window.lift()
                self._detail_window.focus_set()
            except Exception:
                # Recreate the window if the stored reference is stale.
                # ウインドウ参照が壊れていれば作り直す。
                self._detail_window = None
                self._open_detail_window()
            return

        self._detail_window = FiberDetailWindow(self, fiber)

    def _update_detail_window(self, fiber: Fiber) -> None:
        """
        Update an open detail window without opening a new one.
        個別表示が開いている場合だけ更新し、新規には開かない。
        """
        if self._detail_window_alive():
            try:
                self._detail_window.update_fiber(fiber)
            except Exception:
                self._detail_window = None

    def _on_detail_window_closed(self) -> None:
        """
        Clear the stored detail-window reference after close notification.
        クローズ通知を受けた後、個別表示ウインドウ参照をクリアする。
        """
        self._detail_window = None

    # =========================================================================
    # Export
    # =========================================================================

    def _export_overview(self) -> None:
        """
        Export the current AFM overview figure through a save dialog.
        現在の AFM 全体像 Figure を保存ダイアログ経由で出力する。
        """
        name = self.current_image.name if self.current_image else "overview"
        save_figure_with_dialog(
            self, self._afm_fig,
            initial_name=f"{name}_overview.png",
            initial_dir=self._default_save_dir(),
            title=_("画像を保存"),
            log_cb=self._log,
        )

    def _export_csv(self) -> None:
        """
        Export fiber statistics for the current table to CSV.
        現在テーブルのファイバー統計値を CSV に出力する。
        """
        if self.current_image is None:
            messagebox.showinfo(_("情報"), _("データセットを選択してください。"))
            return

        fibers = self._display_fibers()
        if not fibers:
            messagebox.showinfo(_("情報"), _("エクスポートするファイバーがありません。"))
            return

        name = self.current_image.name
        def _write_csv(path):
            # Columns and formatting are owned by afm_nanofiber_analyzer.measure. A complete,
            # unfiltered export is byte-identical to `cli.py measure`; an
            # active height filter intentionally writes only retained portions,
            # and any exclusion has already removed its fibers from the
            # population. Either way the rows are renumbered from the exported
            # list, so the `index` column matches the fiber table.
            # 列と書式は afm_nanofiber_analyzer.measure が管理する。全件・フィルターなしなら
            # `cli.py measure` とバイト単位で一致し、高さフィルター有効時は
            # 意図どおり残った部分だけを書き出す。除外されたファイバーはこの時点
            # で既に母集団から外れている。いずれの場合も出力リストで採番し直す
            # ため、`index` 列は一覧テーブルと一致する。
            # Pass the per-axis pixel size so the exported straightness is
            # filled in; without it that column would be blank and GUI03 could
            # not histogram straightness from a curated export.
            # 軸別のサンプリング間隔（nm/px）を渡し、出力される straightness を埋める。渡さ
            # ないとその列は空になり、キュレーション済み出力から GUI03 が直線度
            # のヒストグラムを作れなくなる。
            # The image shape fills the frame columns in the same way, which
            # GUI03 needs to exclude or weight lengths cut by the frame.
            # 画像形状も同様に枠の列を埋める。GUI03 が枠で切れた長さを除外・
            # 重み付けするのに必要である。
            # The scale the dataset was measured at closes every row, so the
            # file says what its lengths rest on, including a scale entered
            # for a bundle that records none.
            # 計測に使ったスケールを全行の末尾に書き、長さが何に基づくかを
            # ファイル自体が示すようにする。走査範囲を記録していないバンドルに
            # 入力したスケールも含む。
            scale_x, scale_y, source = self._measured_scale
            write_fiber_csv(path, compute_fiber_stats(
                fibers,
                self.current_image.size_per_pixel,
                self.current_image.y_size_per_pixel,
                frame_shape=np.shape(self.current_image.calibrated_image),
            ), scale_um=scale_x, scale_y_um=scale_y, scale_source=source)

        save_csv_with_dialog(
            self,
            _write_csv,
            initial_dir=self._default_save_dir(),
            initial_name=f"{name}_fibers.csv",
            title=_("CSVで保存"),
            log_cb=lambda msg: self._log(
                _("{msg} ({count} 件)").format(msg=msg, count=len(fibers))
            ),
        )

    def _export_profiles(self, indices: Sequence[int], initial_name: str) -> None:
        """
        Export the height profiles of the given table rows to CSV.
        指定した一覧の行のファイバーの高さプロファイルを CSV に出力する。

        Parameters
        ----------
        indices
            Row numbers of the fiber table, which are positions in
            `_display_fibers`; they are written as the `fiber_index` column.
            ファイバー一覧の行番号（`_display_fibers` 内の位置）。`fiber_index`
            列として書く。
        initial_name
            Default file name offered by the save dialog.
            保存ダイアログに示す既定のファイル名。
        """
        if self.current_image is None:
            messagebox.showinfo(_("情報"), _("データセットを選択してください。"))
            return
        fibers = self._display_fibers()
        rows = [(i, fibers[i]) for i in indices if 0 <= i < len(fibers)]
        if not rows:
            messagebox.showinfo(_("情報"), _("エクスポートするファイバーがありません。"))
            return

        # The rows are the fibers as the table shows them, so with a height
        # filter active they are the retained portions, numbered as in the
        # table, like the statistics export.
        # 行は一覧に表示されているファイバーそのものなので、高さフィルター有効時は
        # 残った部分区間を一覧と同じ番号で書く。統計値の出力と同じ扱い。
        bundle_name = self.current_image.name + BUNDLE_EXT
        scale = self._measured_scale

        def _write_csv(path):
            write_profiles_csv(path, [(bundle_name, rows, scale)])

        save_csv_with_dialog(
            self,
            _write_csv,
            initial_dir=self._default_save_dir(),
            initial_name=initial_name,
            title=_("CSVで保存"),
            log_cb=lambda msg: self._log(
                _("{msg} ({count} 件)").format(msg=msg, count=len(rows))
            ),
        )

    def _export_selected_profiles(self) -> None:
        """
        Export the height profiles of the selected table rows to CSV.
        一覧で選択中のファイバーの高さプロファイルを CSV に出力する。
        """
        name = self.current_image.name if self.current_image else "fiber"
        self._export_profiles(list(self._sel_indices), f"{name}_profiles_selected.csv")

    def _export_all_profiles(self) -> None:
        """
        Export the height profiles of every fiber in the table to CSV.
        一覧の全ファイバーの高さプロファイルを CSV に出力する。
        """
        name = self.current_image.name if self.current_image else "fiber"
        self._export_profiles(range(len(self._display_fibers())), f"{name}_profiles.csv")

    # =========================================================================
    # Queue polling for worker messages and future async extensions
    # =========================================================================

    def _poll_ui_queue(self) -> None:
        """
        Poll worker-thread messages and apply them on the Tk main thread.
        ワーカースレッドからのメッセージを Tk メインスレッドで処理する。
        """
        def _on_progress(payload):
            done, total = payload
            bar_line = self._format_progress_bar(done, total)
            # First update of a run appends a new line; later ones overwrite it
            # so the bar advances in place instead of flooding the log.
            # 実行の最初の更新で行を追加し、以降は同じ行を上書きしてバーをその場で
            # 進める（ログが大量の行で埋まらないようにする）。
            if not self._progress_started:
                self._log(bar_line)
                self._progress_started = True
            else:
                replace_log_tail(self.log_text, bar_line)

        def _on_file_loaded(payload):
            (stem, image, fibers, stats, fragments, records, curated,
             reuse, digest, scale, candidates) = payload
            self.is_running = False
            self._hide_progress()
            self._set_ui_enabled(True)
            self._on_file_loaded(stem, image, fibers, stats, fragments,
                                 records, curated, reuse, digest, scale,
                                 candidates)

        def _on_file_error(payload):
            stem, tb = payload
            self.is_running = False
            self._hide_progress()
            self._set_ui_enabled(True)
            self._log(_("読み込みエラー: {name}\n{tb}").format(
                name=os.path.basename(stem), tb=tb
            ))

        def _on_filter_done(payload):
            filtered, lo, hi = payload
            self._hide_progress()
            self._set_ui_enabled(True)
            self._on_filter_done(filtered, lo, hi)

        def _on_filter_error(payload):
            tb = payload
            self._hide_progress()
            self._set_ui_enabled(True)
            self._log(_("フィルターエラー:\n{tb}").format(tb=tb))

        drain_ui_queue(self.ui_queue, {
            "log": lambda payload: self._log(str(payload)),
            "progress": _on_progress,
            "file_loaded": _on_file_loaded,
            "auto_connected": self._on_auto_connected,
            "file_error": _on_file_error,
            "filter_done": _on_filter_done,
            "filter_error": _on_filter_error,
        })
        self.after(50, self._poll_ui_queue)


# ===== Detail view: enlarged fiber image and height profile =====

class FiberDetailWindow(tk.Toplevel, UnconfirmedEntryMixin):
    """
    Non-modal detail window for the selected fiber.
    選択中ファイバーを表示する非モーダル個別表示ウインドウ。

    Attributes
    ----------
    _app
        Main application window that owns the dataset and shared plot settings.
        データセットと共有描画設定を保持するメインアプリケーションウインドウ。
    _fiber
        Currently displayed fiber.
        現在表示しているファイバー。

    Notes
    -----
    The left panel shows the enlarged AFM fiber image and inherits
    ``vmin``, ``vmax``, ``scale_um``, and ``unit_var`` from the main window to
    avoid duplicated settings. The right panel shows the height profile with
    local controls for figure size, fonts, tick direction, grid, and displayed
    elements. The profile Y-axis limit is recalculated whenever the displayed
    fiber changes.
    左側には拡大 AFM 像を表示し、設定の重複による同期問題を避けるため
    ``vmin``、``vmax``、``scale_um``、``unit_var`` はメインウインドウから継承する。
    右側には高さプロファイルを表示し、Figure サイズ、フォント、目盛り向き、
    グリッド、表示要素を本ウインドウ内で調整できる。プロファイルの Y 軸上限は
    表示ファイバーが変わるたびに自動再計算する。
    """

    def __init__(self, parent: "App", fiber: "Fiber") -> None:
        """
        Initialize the non-modal detail window for one fiber.
        1 本のファイバーを表示する非モーダル個別表示ウインドウを初期化する。
        """
        super().__init__(parent)
        self._app: "App" = parent
        self._fiber: "Fiber" = fiber
        self._update_title()


        apply_window_size(self, 1300, 700, min_w=700, min_h=600)

        # -- ttk theme: keep the same clam theme as the main window --
        # Style is application-wide; the main window already applies it, but this is explicit.
        # Style はアプリケーション全体で共有されるため、メイン側で既に "clam" が
        # already applied, but this window repeats it for clarity.
        # 適用済みだが、念のためここでも明示しておく。
        setup_ttk_theme(self)

        # -- Committed internal state for Enter-to-commit entries --
        # Sizes assume a side-by-side layout: enlarged image on the left, profile on the right.
        # サイズは横並び（左：拡大像 / 右：プロファイル）を前提に決定。
        self._fiber_w:    int   = 520
        self._fiber_h:    int   = 600
        self._prof_w:     int   = 520
        self._prof_h:     int   = 600

        # Display-only margin around the tracked bounding box (see
        # DEFAULT_FIBER_PAD_PX). Setting it to 0 crops tightly to the box.
        # 追跡した外接矩形の周囲に付ける表示専用の余白（DEFAULT_FIBER_PAD_PX
        # 参照）。0 にすると外接矩形ぴったりの切り出しになる。
        self._fiber_pad:  int   = int(DEFAULT_FIBER_PAD_PX)

        # Use shared ui_tools font defaults.
        # フォントサイズは ui_tools の共通定数（PLOT_FS_DEFAULTS）に揃える。
        # The enlarged image splits label, tick, and colorbar font sizes.
        # 拡大像は軸ラベル/軸目盛/カラーバーの3分割。
        # Colorbar ticks and label share one value, following GUI01 / GUI02.
        # カラーバーは目盛とラベルを一つの値で制御する GUI01 / GUI02 流儀。
        self._fiber_label_fs: float = float(PLOT_FS_DEFAULTS["label_fs"])   # 14
        self._fiber_tick_fs:  float = float(PLOT_FS_DEFAULTS["tick_fs"])    # 13
        self._fiber_cbar_fs:  float = float(PLOT_FS_DEFAULTS["cbar_fs"])    # 13

        # Profile font sizes are split into labels, ticks, and legend.
        # プロファイルも軸ラベル/軸目盛/凡例の3分割。
        self._label_fs:   float = float(PLOT_FS_DEFAULTS["label_fs"])       # 14
        self._tick_fs:    float = float(PLOT_FS_DEFAULTS["tick_fs"])        # 13
        self._legend_fs:  float = float(PLOT_FS_DEFAULTS["legend_fs"])      # 12

        # Profile Y-axis upper limit is local to this window and computed from the selected fiber.
        # プロファイル y軸最大値（nm）は本ウインドウ内で完結。
        # The initial value is computed automatically from the current fiber.
        # 初期値は現在選択中のファイバーから自動算出する。
        self._ylim: float = float(DEFAULT_HEIGHT_YLIM)
        if self._fiber is not None:
            try:
                self._ylim = float(self._app._compute_auto_ylim(self._fiber))
            except Exception:
                self._ylim = float(DEFAULT_HEIGHT_YLIM)

        # -- tk variables for profile settings --
        self._prof_w_var      = tk.StringVar(value=self._app._fmt_num(self._prof_w))
        self._prof_h_var      = tk.StringVar(value=self._app._fmt_num(self._prof_h))
        self._label_fs_var    = tk.StringVar(value=self._app._fmt_num(self._label_fs))
        self._tick_fs_var     = tk.StringVar(value=self._app._fmt_num(self._tick_fs))
        self._legend_fs_var   = tk.StringVar(value=self._app._fmt_num(self._legend_fs))
        self._ylim_var        = tk.StringVar(value=self._app._fmt_num(self._ylim))
        self._tick_dir_var    = tk.StringVar(value="")
        self._grid_var        = tk.StringVar(value="")
        self._legend_loc_var  = tk.StringVar(value="")

        # -- tk variables for enlarged-image settings --
        self._fiber_w_var         = tk.StringVar(value=self._app._fmt_num(self._fiber_w))
        self._fiber_h_var         = tk.StringVar(value=self._app._fmt_num(self._fiber_h))
        self._fiber_pad_var       = tk.StringVar(value=self._app._fmt_num(self._fiber_pad))
        self._fiber_label_fs_var  = tk.StringVar(value=self._app._fmt_num(self._fiber_label_fs))
        self._fiber_tick_fs_var   = tk.StringVar(value=self._app._fmt_num(self._fiber_tick_fs))
        self._fiber_cbar_fs_var   = tk.StringVar(value=self._app._fmt_num(self._fiber_cbar_fs))

        self._tick_dir_choices = [
            ("out", _("外向き")),
            ("in", _("内向き")),
            ("inout", _("両方")),
        ]
        self._grid_choices = [
            ("x", _("x軸")),
            ("y", _("y軸")),
            ("both", _("両方")),
            ("none", _("無し")),
        ]
        self._tick_dir_label_to_key = {label: key for key, label in self._tick_dir_choices}
        self._grid_label_to_key = {label: key for key, label in self._grid_choices}
        self._tick_dir_var.set(self._tick_dir_choices[0][1])  # default: outward / 外向き
        self._grid_var.set(self._grid_choices[-1][1])         # default: none / 無し

        # -- Legend location choices --
        # Use nine matplotlib loc strings, best, outside-right, and off.
        # matplotlib の loc 文字列 9種 + best + 軸外右 + 非表示(OFF)。
        # The internal "axes_right" key maps to an outside-axes placement.
        # 内部キーのうち "axes_right" は loc="upper left",
        # and bbox_to_anchor=(1.02, 1), placing the legend outside the axes.
        # bbox_to_anchor=(1.02, 1) として軸の外に出す特別扱い。
        # "off" suppresses legend drawing entirely.
        # "off" は凡例自体を描画しない。
        self._legend_loc_choices = [
            ("best",         _("自動(best)")),
            ("upper right",  _("右上")),
            ("upper left",   _("左上")),
            ("lower right",  _("右下")),
            ("lower left",   _("左下")),
            ("upper center", _("上中央")),
            ("lower center", _("下中央")),
            ("center left",  _("左中央")),
            ("center right", _("右中央")),
            ("center",       _("中央")),
            ("axes_right",   _("軸外(右)")),
            ("off",          _("非表示")),
        ]
        self._legend_loc_label_to_key = {label: key for key, label in self._legend_loc_choices}
        # Default legend placement is the upper-right corner of the axes.
        # 凡例の既定位置は軸内の右上。
        self._legend_loc_var.set(self._legend_loc_choices[1][1])

        # -- Unconfirmed-entry registry local to the detail window --
        self._init_unconfirmed_registry()

        # -- Build UI --
        self._build_canvases_and_controls()

        self._redraw_fiber_image()
        self._redraw_profile()

        # Do not call grab_set() so this window stays non-modal.
        # 非モーダルにするため grab_set() は呼ばない。
        # Do not call transient(); otherwise minimized windows may disappear from the taskbar.
        # transient() も呼ばない（最小化時にタスクバーから消えないようにするため）。
        self.protocol("WM_DELETE_WINDOW", self._on_close)
        self.lift()
        self.focus_set()

    # -- Public methods --------------------------------------------------------

    def update_fiber(self, fiber: "Fiber") -> None:
        """
        Update this window to display a newly selected fiber.
        新しく選択されたファイバーを表示するように本ウインドウを更新する。

        Parameters
        ----------
        fiber
            Fiber to show. The profile's y-axis limit is recomputed for it.
            表示するファイバー。プロファイルの y 軸上限はこのファイバーに合わせて
            計算し直す。
        """
        self._fiber = fiber
        self._update_title()
        # Recompute automatic ylim and synchronize the committed state with the StringVar.
        # 自動 ylim を再計算して内部状態と表示用 StringVar を同期させる。
        try:
            new_ylim = float(self._app._compute_auto_ylim(fiber))
            if new_ylim > 0:
                self._ylim = new_ylim
                self._ylim_var.set(self._app._fmt_num(self._ylim))
        except Exception:
            pass
        self._redraw_fiber_image()
        self._redraw_profile()
        # Refresh Entry styles so automatic updates do not look unconfirmed.
        # Entry スタイルを再評価（自動更新で薄青になるのを防ぐ）。
        try:
            self._refresh_all_entry_states()
        except Exception:
            pass

    def redraw_profile_only(self) -> None:
        """
        Redraw only the profile after main-window display toggles change.
        メイン側の表示チェックボックス変更時にプロファイルだけを再描画する。
        """
        self._redraw_profile()

    def redraw_fiber_only(self) -> None:
        """
        Redraw only the enlarged image after main-window unit changes.
        メイン側の軸目盛単位変更などで拡大像だけを再描画する。
        """
        self._redraw_fiber_image()

    def clear_for_no_selection(self) -> None:
        """
        Clear both plots when no dataset or fiber is selected.
        データセットまたはファイバーが未選択になったとき、両方の図を空にする。
        """
        self._fiber = None
        try:
            self._fiber_ax.clear()
            self._fiber_ax.axis("off")
            if self._fiber_cbar is not None:
                try:
                    self._fiber_cbar.remove()
                except Exception:
                    pass
                self._fiber_cbar = None
            self._fiber_canvas.draw_idle()
        except Exception:
            pass
        try:
            self._prof_ax.clear()
            self._prof_ax.axis("off")
            self._prof_canvas.draw_idle()
        except Exception:
            pass
        self._update_title()

    # -- Title -----------------------------------------------------------------

    def _update_title(self) -> None:
        """
        Update the detail-window title from the current fiber index.
        現在のファイバー番号から個別表示ウインドウのタイトルを更新する。
        """
        app = self._app
        name = app.current_image.name if app.current_image is not None else "fiber"
        idx  = app._sel_idx
        if idx is None:
            self.title(_("個別表示 – {name}").format(name=name))
        else:
            self.title(_("個別表示 – {name} / fiber #{idx}").format(name=name, idx=idx))

    # -- UI construction -------------------------------------------------------

    def _build_canvases_and_controls(self) -> None:
        """
        Build the side-by-side detail-window controls and plot canvases.
        個別表示ウインドウの左右 2 分割コントロールと描画 Canvas を構築する。

        Each column contains a settings row and a plot canvas. Settings sections
        are marked with row prefixes instead of LabelFrames, following GUI01.
        各カラムは「設定 + 図」のセットで構成する。GUI01 の流儀に合わせ、
        LabelFrame は使わず、設定セクションは行頭プレフィックスで区別する。
        """
        horiz = ttk.PanedWindow(self, orient="horizontal")
        horiz.pack(fill="both", expand=True, padx=8, pady=8)

        # =====================================================================
        # Left column: enlarged-image settings and canvas.
        # =====================================================================
        fiber_outer = ttk.Frame(horiz)
        horiz.add(fiber_outer, weight=1)
        self._build_fiber_settings(fiber_outer)
        self._build_fiber_canvas(fiber_outer)

        # =====================================================================
        # Right column: profile settings and canvas.
        # =====================================================================
        prof_outer = ttk.Frame(horiz)
        horiz.add(prof_outer, weight=1)
        self._build_profile_settings(prof_outer)
        self._build_profile_canvas(prof_outer)

    def _build_fiber_settings(self, parent: ttk.Frame) -> None:
        """
        Build the enlarged-image settings rows (size, fonts, display, save).
        拡大像の設定行（サイズ・フォント・表示要素・画像保存ボタン）を構築する。
        """
        # -- Enlarged-image display settings, row 1: width, height, and font sizes --
        # Use a leading label instead of a LabelFrame.
        # LabelFrame は使わず、行頭ラベルでセクションを示す。
        # Font-size entries sit to the right of the height entry after the layout change.
        # 各フォントサイズ入力欄（軸ラベル/軸目盛/カラーバー）は高さ入力欄の右側に並べる（仕様変更）。
        f_row1 = ttk.Frame(parent)
        f_row1.pack(side="top", fill="x", padx=2, pady=(2, 2))
        ttk.Label(f_row1, text=_("幅") + " (px)").pack(side="left", padx=(0, 6))
        self.ent_fiber_w = ttk.Entry(f_row1, width=5, textvariable=self._fiber_w_var)
        self.ent_fiber_w.pack(side="left", padx=(2, 8))
        self._app._register_unconfirmed_entry(
            self.ent_fiber_w,
            lambda: self._app._fmt_num(self._fiber_w),
            self._commit_fiber_settings,
            registry=self._unconfirmed_entries,
        )
        ttk.Label(f_row1, text=_("高さ") + " (px)").pack(side="left")
        self.ent_fiber_h = ttk.Entry(f_row1, width=5, textvariable=self._fiber_h_var)
        self.ent_fiber_h.pack(side="left", padx=(2, 8))
        self._app._register_unconfirmed_entry(
            self.ent_fiber_h,
            lambda: self._app._fmt_num(self._fiber_h),
            self._commit_fiber_settings,
            registry=self._unconfirmed_entries,
        )
        # Margin around the tracked bounding box; see DEFAULT_FIBER_PAD_PX.
        # 追跡した外接矩形の周囲余白。DEFAULT_FIBER_PAD_PX 参照。
        ttk.Label(f_row1, text=_("余白") + " (px)").pack(side="left")
        self.ent_fiber_pad = ttk.Entry(f_row1, width=4, textvariable=self._fiber_pad_var)
        self.ent_fiber_pad.pack(side="left", padx=(2, 8))
        self._app._register_unconfirmed_entry(
            self.ent_fiber_pad,
            lambda: self._app._fmt_num(self._fiber_pad),
            self._commit_fiber_settings,
            registry=self._unconfirmed_entries,
        )
        ToolTip(self.ent_fiber_pad, _(
            "追跡範囲の周囲を何画素分まで表示に含めるかを指定します。\n"
            "端点で終わったのか交差で切れたのかを周囲ごと確認できます。\n"
            "表示専用の設定で、長さ・高さなどの計測値には影響しません。\n"
            "0 を指定すると追跡範囲ぴったりの切り出しに戻ります。"
        ))
        # Split font sizes into axis label, tick, and colorbar controls.
        # フォントサイズは軸ラベル・軸目盛・カラーバーの3分割（高さの右側に配置）。
        # Colorbar tick and label fonts share one value, following GUI01 / GUI02.
        # カラーバーは目盛とラベルを同じ値で制御（GUI01 / GUI02 と同じ流儀）。
        ttk.Label(f_row1, text=_("フォントサイズ：軸ラベル")).pack(side="left", padx=(0, 2))
        self.ent_fiber_label_fs = ttk.Entry(f_row1, width=4,
                                            textvariable=self._fiber_label_fs_var)
        self.ent_fiber_label_fs.pack(side="left", padx=(0, 8))
        self._app._register_unconfirmed_entry(
            self.ent_fiber_label_fs,
            lambda: self._app._fmt_num(self._fiber_label_fs),
            self._commit_fiber_settings,
            registry=self._unconfirmed_entries,
        )
        ttk.Label(f_row1, text=_("軸目盛")).pack(side="left", padx=(0, 2))
        self.ent_fiber_tick_fs = ttk.Entry(f_row1, width=4,
                                           textvariable=self._fiber_tick_fs_var)
        self.ent_fiber_tick_fs.pack(side="left", padx=(0, 8))
        self._app._register_unconfirmed_entry(
            self.ent_fiber_tick_fs,
            lambda: self._app._fmt_num(self._fiber_tick_fs),
            self._commit_fiber_settings,
            registry=self._unconfirmed_entries,
        )
        ttk.Label(f_row1, text=_("カラーバー")).pack(side="left", padx=(0, 2))
        self.ent_fiber_cbar_fs = ttk.Entry(f_row1, width=4,
                                           textvariable=self._fiber_cbar_fs_var)
        self.ent_fiber_cbar_fs.pack(side="left", padx=(0, 8))
        self._app._register_unconfirmed_entry(
            self.ent_fiber_cbar_fs,
            lambda: self._app._fmt_num(self._fiber_cbar_fs),
            self._commit_fiber_settings,
            registry=self._unconfirmed_entries,
        )

        # -- Enlarged-image display settings, row 2: display elements and save --
        # Row 2 mirrors the profile column's checkbox row so each column's save
        # button exports exactly what that column currently shows.
        # 行2 はプロファイル側の表示要素行と同じ並びにする。各カラムの保存
        # ボタンが、そのカラムで見えているものをそのまま出力するようにする。
        f_row2 = ttk.Frame(parent)
        f_row2.pack(side="top", fill="x", padx=2, pady=(0, 2))
        ttk.Label(f_row2, text=_("表示：")).pack(side="left", padx=(2, 4))
        ttk.Checkbutton(
            f_row2, text=_("キンク"),
            variable=self._app.show_fiber_kink_var,
            command=self._redraw_fiber_image,
        ).pack(side="left", padx=(0, 4))
        ttk.Checkbutton(
            f_row2, text=_("中心線"),
            variable=self._app.show_fiber_track_var,
            command=self._redraw_fiber_image,
        ).pack(side="left", padx=(0, 4))
        chk_bbox = ttk.Checkbutton(
            f_row2, text=_("追跡範囲"),
            variable=self._app.show_fiber_bbox_var,
            command=self._redraw_fiber_image,
        )
        chk_bbox.pack(side="left", padx=(0, 4))
        ToolTip(chk_bbox, _(
            "計測対象のファイバーを囲む破線枠を表示します。\n"
            "余白に隣接ファイバーが写り込んでも、どれが計測対象かを取り違えずに済みます。"
        ))
        ttk.Button(f_row2, text=_("画像を保存"),
                   command=self._save_fiber_image).pack(side="left", padx=(0, 4))

    def _build_fiber_canvas(self, parent: ttk.Frame) -> None:
        """
        Build the enlarged-image canvas and its Matplotlib figure.
        拡大像 Canvas と Matplotlib Figure を構築する。
        """
        # -- Enlarged-image canvas --
        fiber_canvas_holder = tk.Canvas(parent, highlightthickness=0,
                                        borderwidth=0)
        fiber_canvas_holder.pack(side="top", fill="both", expand=True)
        self._fiber_holder = fiber_canvas_holder
        self._fiber_inner  = ttk.Frame(fiber_canvas_holder)
        fiber_canvas_holder.create_window((0, 0), window=self._fiber_inner,
                                          anchor="nw")

        self._fiber_fig    = plt.Figure()
        self._fiber_ax     = self._fiber_fig.add_subplot(111)
        self._fiber_cbar   = None
        self._fiber_canvas = FigureCanvasTkAgg(self._fiber_fig, master=self._fiber_inner)
        self._fiber_canvas.get_tk_widget().pack(side="top", anchor="nw")

        # This holder has no scrollbar, so the wheel is the only way to reach a
        # figure taller than the pane. Scope it to the enlarged-image side so it
        # does not fight the profile pane sharing this window.
        # このホルダにはスクロールバーが無いため、ペインより縦長の Figure に
        # 届く手段はホイールだけである。同一ウィンドウのプロファイル側と競合
        # しないよう、拡大像側に範囲を限定する。
        bind_mousewheel_scroll(self._fiber_holder, scope=parent)

    def _build_profile_settings(self, parent: ttk.Frame) -> None:
        """
        Build the three profile-settings rows (entries, display options, save).
        プロファイル設定の3行（入力欄・表示オプション・保存）を構築する。
        """
        # Row 1: profile width, height, Y-axis maximum, then label/tick/legend fonts.
        # 行1: プロファイル表示設定: 幅 / 高さ / y軸最大値 / 軸ラベルfs / 軸目盛fs / 凡例fs。
        # Y-axis maximum sits between the height entry and the font-size entries.
        # y軸最大値(nm) は高さ入力欄と各フォントサイズ入力欄の間に配置する。
        p_row1 = ttk.Frame(parent)
        p_row1.pack(side="top", fill="x", padx=2, pady=(2, 2))
        ttk.Label(p_row1, text=_("幅") + " (px)").pack(side="left", padx=(0, 6))
        self.ent_prof_w = ttk.Entry(p_row1, width=5, textvariable=self._prof_w_var)
        self.ent_prof_w.pack(side="left", padx=(2, 8))
        self._app._register_unconfirmed_entry(
            self.ent_prof_w,
            lambda: self._app._fmt_num(self._prof_w),
            self._commit_profile_settings,
            registry=self._unconfirmed_entries,
        )
        ttk.Label(p_row1, text=_("高さ") + " (px)").pack(side="left")
        self.ent_prof_h = ttk.Entry(p_row1, width=5, textvariable=self._prof_h_var)
        self.ent_prof_h.pack(side="left", padx=(2, 8))
        self._app._register_unconfirmed_entry(
            self.ent_prof_h,
            lambda: self._app._fmt_num(self._prof_h),
            self._commit_profile_settings,
            registry=self._unconfirmed_entries,
        )
        # Place Y-axis maximum to the left of the axis-label font size after the layout change.
        # y軸最大値(nm) は軸ラベル fs の左（高さ入力欄の右）に配置（仕様変更）。
        # Synchronize _ylim and _ylim_var with _fmt_num to avoid a false
        # unconfirmed state during initial drawing.
        # 内部状態 self._ylim と表示用 StringVar self._ylim_var を _fmt_num で同期させて、
        # 初期描画時に「未確定」状態（青色）になるバグを回避する。
        ttk.Label(p_row1, text=_("Y最大") + " (nm)").pack(side="left", padx=(0, 2))
        self.ent_ylim = ttk.Entry(p_row1, width=5, textvariable=self._ylim_var)
        self.ent_ylim.pack(side="left", padx=(0, 8))
        self._app._register_unconfirmed_entry(
            self.ent_ylim,
            lambda: self._app._fmt_num(self._ylim),
            self._commit_ylim,
            registry=self._unconfirmed_entries,
        )
        ttk.Label(p_row1, text=_("フォントサイズ：軸ラベル")).pack(side="left", padx=(0, 2))
        self.ent_label_fs = ttk.Entry(p_row1, width=4, textvariable=self._label_fs_var)
        self.ent_label_fs.pack(side="left", padx=(0, 8))
        self._app._register_unconfirmed_entry(
            self.ent_label_fs,
            lambda: self._app._fmt_num(self._label_fs),
            self._commit_profile_settings,
            registry=self._unconfirmed_entries,
        )
        ttk.Label(p_row1, text=_("軸目盛")).pack(side="left", padx=(0, 2))
        self.ent_tick_fs = ttk.Entry(p_row1, width=4, textvariable=self._tick_fs_var)
        self.ent_tick_fs.pack(side="left", padx=(0, 8))
        self._app._register_unconfirmed_entry(
            self.ent_tick_fs,
            lambda: self._app._fmt_num(self._tick_fs),
            self._commit_profile_settings,
            registry=self._unconfirmed_entries,
        )
        ttk.Label(p_row1, text=_("凡例")).pack(side="left", padx=(0, 2))
        self.ent_legend_fs = ttk.Entry(p_row1, width=4, textvariable=self._legend_fs_var)
        self.ent_legend_fs.pack(side="left", padx=(0, 8))
        self._app._register_unconfirmed_entry(
            self.ent_legend_fs,
            lambda: self._app._fmt_num(self._legend_fs),
            self._commit_profile_settings,
            registry=self._unconfirmed_entries,
        )

        # Row 2: tick direction, grid mode, and legend location.
        # 行2: 目盛りの向き / グリッド表示 / 凡例位置。
        # Display-element checkboxes live with the save button in row 3.
        # 表示要素チェックボックスは行3の保存ボタンと同じ行に置く。
        # Profile y-limits are recomputed automatically for each selected fiber.
        # プロファイル y 上限は選択ファイバーごとに自動再計算する。
        p_row2 = ttk.Frame(parent)
        p_row2.pack(side="top", fill="x", padx=2, pady=(0, 2))
        ttk.Label(p_row2, text=_("目盛りの向き")).pack(side="left")
        tick_dir_labels = [label for _key, label in self._tick_dir_choices]
        cb_tick_dir = ttk.Combobox(p_row2, textvariable=self._tick_dir_var,
                                   values=tick_dir_labels,
                                   state="readonly",
                                   width=localized_combobox_width(
                                       tick_dir_labels, min_width=7, max_width=14))
        cb_tick_dir.pack(side="left", padx=(2, 8))
        ttk.Label(p_row2, text=_("グリッド表示")).pack(side="left")
        grid_labels = [label for _key, label in self._grid_choices]
        cb_grid = ttk.Combobox(p_row2, textvariable=self._grid_var,
                               values=grid_labels,
                               state="readonly",
                               width=localized_combobox_width(
                                   grid_labels, min_width=7, max_width=14))
        cb_grid.pack(side="left", padx=(2, 8))
        ttk.Label(p_row2, text=_("凡例位置")).pack(side="left")
        legend_loc_labels = [label for _key, label in self._legend_loc_choices]
        cb_legend_loc = ttk.Combobox(p_row2, textvariable=self._legend_loc_var,
                                     values=legend_loc_labels,
                                     state="readonly",
                                     width=localized_combobox_width(
                                         legend_loc_labels, min_width=9, max_width=24))
        cb_legend_loc.pack(side="left", padx=(2, 8))

        # Row 3: display-element checkboxes, then the Save Image button.
        # 行3: 表示要素チェックボックス → 画像保存ボタン。
        p_row3 = ttk.Frame(parent)
        p_row3.pack(side="top", fill="x", padx=2, pady=(0, 2))
        # Display-element label and checkboxes, placed left of the save button.
        # 表示要素ラベル＋チェックボックス（画像を保存ボタンの左に配置）。
        ttk.Label(p_row3, text=_("表示：")).pack(side="left", padx=(2, 4))
        ttk.Checkbutton(
            p_row3, text=_("キンク"),
            variable=self._app.show_kink_var,
            command=self._redraw_profile,
        ).pack(side="left", padx=(0, 4))
        ttk.Checkbutton(
            p_row3, text=_("中央値/最大値"),
            variable=self._app.show_medmax_var,
            command=self._redraw_profile,
        ).pack(side="left", padx=(0, 4))
        ttk.Button(p_row3, text=_("画像を保存"),
                   command=self._save_profile_image).pack(side="left", padx=(0, 4))
        ttk.Button(p_row3, text=_("CSVで保存"),
                   command=self._save_profile_csv).pack(side="left", padx=(0, 4))
        # Combobox selections redraw immediately.
        cb_tick_dir.bind("<<ComboboxSelected>>", lambda _e: self._redraw_profile())
        cb_grid.bind("<<ComboboxSelected>>", lambda _e: self._redraw_profile())
        cb_legend_loc.bind("<<ComboboxSelected>>", lambda _e: self._redraw_profile())

    def _build_profile_canvas(self, parent: ttk.Frame) -> None:
        """
        Build the profile canvas and its Matplotlib figure.
        プロファイル Canvas と Matplotlib Figure を構築する。
        """
        # -- Profile canvas --
        prof_canvas_holder = tk.Canvas(parent, highlightthickness=0,
                                       borderwidth=0)
        prof_canvas_holder.pack(side="top", fill="both", expand=True)
        self._prof_holder = prof_canvas_holder
        self._prof_inner  = ttk.Frame(prof_canvas_holder)
        prof_canvas_holder.create_window((0, 0), window=self._prof_inner,
                                         anchor="nw")

        self._prof_fig    = plt.Figure()
        self._prof_ax     = self._prof_fig.add_subplot(111)
        self._prof_canvas = FigureCanvasTkAgg(self._prof_fig, master=self._prof_inner)
        self._prof_canvas.get_tk_widget().pack(side="top", anchor="nw")

        # Same reasoning as the enlarged-image holder: no scrollbar here either,
        # and the scope keeps the wheel on the profile side of the window.
        bind_mousewheel_scroll(self._prof_holder, scope=parent)

    # -- Commit callbacks local to the detail window ---------------------------

    def _commit_fiber_settings(self) -> bool:
        """
        Commit enlarged-image size and font settings together.
        拡大像のサイズとフォント設定をまとめて確定する。
        """
        try:
            new_w     = max(200, int(self._fiber_w_var.get().strip()))
            new_h     = max(150, int(self._fiber_h_var.get().strip()))
            new_pad   = int(self._fiber_pad_var.get().strip())
            new_lblfs = float(self._fiber_label_fs_var.get().strip())
            new_tkfs  = float(self._fiber_tick_fs_var.get().strip())
            new_cbfs  = float(self._fiber_cbar_fs_var.get().strip())
        except ValueError:
            messagebox.showerror(_("エラー"), _("拡大像の設定値が不正です。"))
            return False
        if not all(1 <= v <= 60 for v in (new_lblfs, new_tkfs, new_cbfs)):
            messagebox.showerror(_("エラー"), _("フォントサイズは 1〜60 の範囲で入力してください。"))
            return False
        if not 0 <= new_pad <= MAX_FIBER_PAD_PX:
            messagebox.showerror(
                _("エラー"),
                _("余白は 0〜{max} px の範囲で入力してください。").format(
                    max=MAX_FIBER_PAD_PX),
            )
            return False
        self._fiber_w        = new_w
        self._fiber_h        = new_h
        self._fiber_pad      = new_pad
        self._fiber_label_fs = new_lblfs
        self._fiber_tick_fs  = new_tkfs
        self._fiber_cbar_fs  = new_cbfs
        rewrite_entries((
            (self.ent_fiber_w,        self._fiber_w),
            (self.ent_fiber_h,        self._fiber_h),
            (self.ent_fiber_pad,      self._fiber_pad),
            (self.ent_fiber_label_fs, self._fiber_label_fs),
            (self.ent_fiber_tick_fs,  self._fiber_tick_fs),
            (self.ent_fiber_cbar_fs,  self._fiber_cbar_fs),
        ), formatter=self._fmt_num)
        self._redraw_fiber_image()
        self._refresh_all_entry_states()
        return True

    def _commit_profile_settings(self) -> bool:
        """
        Commit profile size and font settings together.
        プロファイルのサイズとフォント設定をまとめて確定する。
        """
        try:
            new_w  = max(200, int(self._prof_w_var.get().strip()))
            new_h  = max(150, int(self._prof_h_var.get().strip()))
            new_lfs = float(self._label_fs_var.get().strip())
            new_tfs = float(self._tick_fs_var.get().strip())
            new_efs = float(self._legend_fs_var.get().strip())
        except ValueError:
            messagebox.showerror(_("エラー"), _("プロファイルの設定値が不正です。"))
            return False
        if not all(1 <= v <= 60 for v in (new_lfs, new_tfs, new_efs)):
            messagebox.showerror(_("エラー"), _("フォントサイズは 1〜60 の範囲で入力してください。"))
            return False
        self._prof_w    = new_w
        self._prof_h    = new_h
        self._label_fs  = new_lfs
        self._tick_fs   = new_tfs
        self._legend_fs = new_efs
        rewrite_entries((
            (self.ent_prof_w,    self._prof_w),
            (self.ent_prof_h,    self._prof_h),
            (self.ent_label_fs,  self._label_fs),
            (self.ent_tick_fs,   self._tick_fs),
            (self.ent_legend_fs, self._legend_fs),
        ), formatter=self._fmt_num)
        self._redraw_profile()
        self._refresh_all_entry_states()
        return True

    def _commit_ylim(self) -> bool:
        """
        Commit the profile Y-axis upper limit.
        プロファイルの Y 軸最大値を確定する。
        """
        return self._commit_float_fields(
            [(self.ent_ylim, "_ylim", "y軸最大値")],
            validator=lambda v: None if v["_ylim"] > 0
            else _("y軸最大値には正の数値を入力してください。"),
            on_success=self._redraw_profile,
        )

    # -- Drawing: enlarged image -----------------------------------------------

    def _redraw_fiber_image(self) -> None:
        """
        Redraw the enlarged AFM image for the current fiber.
        現在ファイバーの拡大 AFM 像を再描画する。

        This window inherits ``vmin``, ``vmax``, ``scale_um``, and tick-display
        units from the main app; figure size, local font sizes, and the margin
        around the tracked bounding box are adjusted here.
        本ウインドウはメインアプリの ``vmin``、``vmax``、``scale_um``、軸目盛単位
        を継承し、ここでは Figure サイズ・ローカルフォントサイズ・追跡範囲周囲の
        余白を調整する。
        """
        app = self._app
        fiber = self._fiber

        # Do nothing when no fiber is selected; clear_for_no_selection already clears plots.
        # ファイバー未選択時は何もしない（clear_for_no_selection で空にされる）。
        if fiber is None:
            return

        # Use the main window's committed state and selected tick-display unit.
        # メイン側の確定済み内部状態を参照する。
        # Tick-display units follow the main-window radio buttons.
        # 軸目盛単位（µm / nm）はメイン側ラジオの選択に従う。
        vmin = app.vmin
        vmax = app.vmax
        x_scale, y_scale, unit_label = app._get_extent_scale_xy_and_unit()

        # Derive per-axis physical scale per pixel from the main image size
        # (X from width, Y from height).
        # 軸別のサンプリング間隔（軸ラベルの単位/px）を、メイン画像の画素数（横 × 縦）から算出する（X は横、Y は縦の画素数から）。
        if app.current_image is not None:
            full_h, full_w = app.current_image.calibrated_image.shape[:2]
            x_spp = x_scale / full_w
            y_spp = y_scale / full_h
        else:
            # Fallback when no dataset is loaded: assume a 1024 px image and
            # derive the pixel size from the committed scale (already in the
            # axis-label unit), so this path stays consistent with the
            # scale-entry fallback instead of assuming a separate fixed size.
            # データ未ロード時のフォールバック：1024 px 画像を仮定し、確定済み
            # スケールからサンプリング間隔（軸ラベルの単位/px）を導出する（スケールは軸ラベルの単位に換算済み）。
            # スケール入力欄のフォールバックと別の固定サイズを仮定せず整合を保つ。
            x_spp = x_scale / 1024.0
            y_spp = y_scale / 1024.0

        # Use the three local font-size settings.
        fs_label = self._fiber_label_fs
        fs_tick  = self._fiber_tick_fs
        fs_cbar  = self._fiber_cbar_fs
        w_px = self._fiber_w
        h_px = self._fiber_h

        dpi = 100
        self._fiber_fig.set_size_inches(w_px / dpi, h_px / dpi)
        # Match the Tk widget size to the Figure pixel size.
        # Tk ウィジェット側も、画面上の大きさ（ピクセル単位）を Figure と揃える。
        # Otherwise stale pixels can remain when the Figure becomes smaller.
        # これをやらないと、Figure を小さくした時に親フレームに残る
        # as clipped remnants from stale canvas pixels.
        # 古いキャンバス画素が切れ端として表示されてしまう。
        self._fiber_canvas.get_tk_widget().configure(width=w_px, height=h_px)
        try:
            self._fiber_holder.configure(scrollregion=(0, 0, w_px, h_px))
        except Exception:
            pass

        ax = self._fiber_ax
        ax.clear()
        if self._fiber_cbar is not None:
            try:
                self._fiber_cbar.remove()
            except Exception:
                pass
            self._fiber_cbar = None
        ax.axis("on")

        # Re-crop the same calibrated image with a margin so the fiber ends are
        # not flush with the frame and the surroundings (a real end point vs. a
        # crossing with a neighbor) stay visible. This is display only: the
        # cached Fiber.fiber_image and the bounding-box-relative xtrack/ytrack
        # that afm_nanofiber_analyzer/ measures from are left untouched, so overlays are shifted by
        # the crop origin instead.
        # 同じ補正画像を余白付きで切り直し、ファイバー端が枠に密着せず周囲の
        # 状況（本当の端点か、隣接ファイバーとの交差か）を確認できるようにする。
        # これは表示専用で、キャッシュ済みの Fiber.fiber_image と afm_nanofiber_analyzer/ が計測に
        # 使う外接矩形基準の xtrack/ytrack は変更しない。そのぶん重ね描き側を
        # 切り出し原点だけずらす。
        bbox_x, bbox_y, bbox_w, bbox_h = (int(v) for v in fiber.data[:4])
        if app.current_image is not None and self._fiber_pad > 0:
            img, off_x, off_y = crop_with_margin(
                app.current_image.calibrated_image,
                (bbox_x, bbox_y, bbox_w, bbox_h),
                self._fiber_pad,
            )
        else:
            # No dataset loaded, or no margin requested: the cached crop is
            # already exactly the bounding box.
            # データ未ロード、または余白なし指定：キャッシュ済み切り出しが
            # そのまま外接矩形に一致する。
            img, off_x, off_y = fiber.fiber_image, 0, 0
        h_px_img, w_px_img = img.shape[:2]
        extent = [0, w_px_img * x_spp, h_px_img * y_spp, 0]

        im = ax.imshow(img, cmap="afmhot", vmin=vmin, vmax=vmax,
                       extent=extent, aspect="equal")

        # Outline the tracked bounding box so the measured fiber stays
        # identifiable once the margin lets neighboring fibers into the frame.
        # Same dashed white style as the overview boxes.
        # 余白によって隣接ファイバーが枠内に入っても計測対象を識別できるよう、
        # 追跡した外接矩形を明示する。全体像の枠と同じ白破線スタイル。
        if app.show_fiber_bbox_var.get():
            ax.add_patch(plt.Rectangle(
                (off_x * x_spp, off_y * y_spp), bbox_w * x_spp, bbox_h * y_spp,
                linewidth=0.8, linestyle="--", edgecolor="white",
                facecolor="none", alpha=0.6, zorder=3,
            ))

        # Add a colorbar with the same height as the heatmap.
        from mpl_toolkits.axes_grid1 import make_axes_locatable
        divider = make_axes_locatable(ax)
        cax = divider.append_axes("right", size="4%", pad=0.05)
        self._fiber_cbar = self._fiber_fig.colorbar(im, cax=cax)
        # Control colorbar ticks and label with the same fs_cbar value.
        # カラーバーは目盛とラベルを同じ fs_cbar で制御（GUI01 / GUI02 流儀）。
        self._fiber_cbar.ax.tick_params(labelsize=fs_cbar)
        self._fiber_cbar.set_label("Height (nm)", fontsize=fs_cbar)

        # Fiber track line. The 0.5 puts each track point at its pixel center
        # so the line sits on the ridge instead of half a pixel up and left.
        # 0.5 は各追跡点を画素中心へ置く補正。これを入れないと線が稜線から
        # 左上へ半画素ずれる。
        # A connector bridge is drawn dashed: it is a straight segment across a
        # gap where no fiber was observed, and the user has to be able to tell
        # it from the centerline placed on the image.
        # 連結器の橋渡し部は破線で描く。繊維を観測していない隙間に引いた直線で
        # あり、画像上に置いた中心線と見分けられる必要があるためである。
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

        # Kink points, centered in their pixels like the track line above so
        # the markers stay on it.
        # キンク点。上のトラック線と同じ画素中心補正を掛け、線上に載るようにする。
        if app.show_fiber_kink_var.get() and len(fiber.kink_indices) > 0:
            kx = (fiber.xtrack[fiber.kink_indices] + off_x + 0.5) * x_spp
            ky = (fiber.ytrack[fiber.kink_indices] + off_y + 0.5) * y_spp
            ax.scatter(kx, ky, c="cyan", s=20, zorder=5, label="Kink")
            legend.append("kink")

        # Bends the kink rule measured and did not judge, drawn hollow so they
        # read as "not judged" rather than as a kink or as nothing, and never
        # counted: grey circles next to an end, magenta diamonds where the
        # window reaches a bridge and bridge bends are not judged.
        # キンク規則が測ったが判定しなかった折れ。中空で描き、キンクとも「何も
        # ない」とも読めない「判定なし」として示す。数には入れない。端のそばは灰色の
        # 円、継ぎ目の折れを判定しない設定で窓が橋渡し部にかかるものはマゼンタの菱形。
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
        # The legend appears only when the figure shows something beyond the
        # kinks, so an ordinary fragment's view is not cluttered, and it sits
        # above the image so it covers neither the fiber nor the axis labels.
        # 凡例は、キンク以外のものが図にあるときだけ出し、通常の断片の表示を
        # 煩雑にしない。繊維も軸ラベルも隠さないよう、画像の上に置く。
        if any(item != "kink" for item in legend):
            ax.legend(loc="lower center", bbox_to_anchor=(0.5, 1.01),
                      ncol=len(legend), fontsize=max(fs_tick - 2, 6),
                      frameon=False, handletextpad=0.4, columnspacing=1.0)

        ax.set_xlabel("({0})".format(unit_label), fontsize=fs_label)
        ax.set_ylabel("({0})".format(unit_label), fontsize=fs_label)
        ax.tick_params(labelsize=fs_tick)
        self._fiber_fig.tight_layout(pad=0.4)
        self._fiber_canvas.draw_idle()

    # -- Drawing: profile -------------------------------------------------------

    def _redraw_profile(self) -> None:
        """
        Redraw the height profile using main-window display toggles.
        メイン側の表示切替を参照して高さプロファイルを再描画する。
        """
        app = self._app
        fiber = self._fiber

        # Do nothing when no fiber is selected.
        if fiber is None:
            return

        # Use committed local state.
        ylim = self._ylim if self._ylim > 0 else DEFAULT_HEIGHT_YLIM
        w_px = self._prof_w
        h_px = self._prof_h
        label_fs  = self._label_fs
        tick_fs   = self._tick_fs
        legend_fs = self._legend_fs

        tick_dir  = self._tick_dir_label_to_key.get(self._tick_dir_var.get(), "out")
        grid_mode = self._grid_label_to_key.get(self._grid_var.get(), "none")
        legend_loc = self._legend_loc_label_to_key.get(
            self._legend_loc_var.get(), "upper right")

        dpi = 100
        self._prof_fig.set_size_inches(w_px / dpi, h_px / dpi)
        # Match the Tk widget size to the Figure pixel size.
        # Tk ウィジェット側も、画面上の大きさ（ピクセル単位）を Figure と揃える。
        self._prof_canvas.get_tk_widget().configure(width=w_px, height=h_px)
        try:
            self._prof_holder.configure(scrollregion=(0, 0, w_px, h_px))
        except Exception:
            pass

        ax = self._prof_ax
        ax.clear()
        ax.axis("on")
        # The samples the height statistics use are drawn solid; the ones
        # they leave out -- the last width at a cut end, the connector's
        # interpolated bridges and a width on each side of them -- are drawn
        # dashed and lighter, so the guide lines below visibly come from the
        # solid part only. Each run is extended by one sample so the two
        # styles meet instead of leaving a gap.
        # 高さ統計が使う標本は実線で、外す標本（切断端の最後の 1 幅、連結器が
        # 補間した橋渡しとその両側 1 幅）は薄い破線で描く。下の補助線が実線部分だけから来ている
        # ことが見て分かるようにするためである。各区間は 1 標本ずつ延ばし、2 つの
        # 線種が途切れずに接するようにする。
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

        # Median and maximum guide lines follow the main-window checkbox and
        # read the same samples as the fiber table, so the two agree.
        # 中央値・最大値の水平線（メイン側のチェック状態を参照）。一覧テーブルと
        # 同じ標本を読むため、両者は一致する。
        # A fiber with no sample left has blank cells in the table and no
        # guide lines here.
        # 標本が 1 つも残らないファイバーは、表のセルが空欄で、ここでも補助線を引かない。
        if app.show_medmax_var.get() and used.any():
            med = float(np.median(height[used]))
            mx  = float(np.max(height[used]))
            ax.axhline(y=med, color="blue",      linestyle="--", lw=1.5, alpha=0.85,
                       label=f"Median {med:.2f} nm")
            ax.axhline(y=mx,  color="red", linestyle="--", lw=1.5, alpha=0.85,
                       label=f"Max {mx:.2f} nm")

        # Kink locations as vertical dashed lines.
        # キンク位置（垂直破線）。
        if app.show_kink_var.get() and len(fiber.kink_indices) > 0:
            for i, ki in enumerate(fiber.kink_indices):
                if ki < len(fiber.horizon):
                    ax.axvline(x=fiber.horizon[ki], color="cyan", linestyle="--", lw=1.0,
                               label="Kink" if i == 0 else None)

        if len(fiber.horizon) > 0:
            ax.set_xlim(0, fiber.horizon[-1])
        ax.set_ylim(0, ylim)
        ax.set_xlabel("Length (nm)", fontsize=label_fs)
        ax.set_ylabel("Height (nm)", fontsize=label_fs)
        ax.tick_params(axis="both", labelsize=tick_fs, direction=tick_dir)

        # Draw a legend only when plotted elements provide labels.
        # legend は描画要素がある場合のみ。凡例 fs は独立した内部状態を使用。
        # Legend location follows the Combobox key:
        # 凡例位置は Combobox の選択キーに従う:
        #   "off"        ... do not draw a legend
        #   "off"        ... 凡例を描画しない
        #   "axes_right" ... place it outside the axes to avoid overlap
        #   "axes_right" ... 軸の外（右側）に配置（プロットとの重なりを物理的に回避）
        #   other keys   ... pass the matplotlib loc string through
        #   それ以外      ... matplotlib の loc 文字列をそのまま使用
        handles = ax.get_legend_handles_labels()[0]
        if handles and legend_loc != "off":
            if legend_loc == "axes_right":
                ax.legend(fontsize=legend_fs, loc="upper left",
                          bbox_to_anchor=(1.02, 1.0), borderaxespad=0.0)
            else:
                ax.legend(fontsize=legend_fs, loc=legend_loc)

        ax.grid(False)
        if grid_mode == "x":
            ax.grid(True, axis="x")
        elif grid_mode == "y":
            ax.grid(True, axis="y")
        elif grid_mode == "both":
            ax.grid(True, axis="both")

        self._prof_fig.tight_layout(pad=0.8)
        self._prof_canvas.draw_idle()

    # -- Image saving ----------------------------------------------------------

    def _default_save_name(self, suffix: str) -> str:
        """
        Build a default export filename for the current fiber or dataset.
        現在のファイバーまたはデータセットから既定の出力ファイル名を組み立てる。
        """
        app = self._app
        name = app.current_image.name if app.current_image is not None else "fiber"
        idx  = app._sel_idx
        if idx is None:
            return f"{name}_{suffix}"
        return f"{name}_fiber{idx}_{suffix}"

    def _save_fig_with_dialog(self, fig: plt.Figure, suffix: str, title: str,
                            ref_w_var: tk.StringVar) -> None:
        """
        Save a Figure through a dialog with DPI derived from the reference width.
        参照幅から DPI を算出し、ダイアログ経由で Figure を保存する。
        """
        # Dynamic DPI calculation is specific to this window.
        # 動的DPI計算はこのウインドウ固有の仕様なので呼び出し側で算出する。
        try:
            dpi = max(72, int(ref_w_var.get()) // int(fig.get_size_inches()[0]))
        except (ValueError, ZeroDivisionError):
            dpi = 150
        save_figure_with_dialog(
            self, fig,
            initial_name=self._default_save_name(suffix),
            initial_dir=self._app._default_save_dir(),
            title=title,
            dpi=dpi,
            log_cb=self._app._log,   # Report the result in the log, matching the other GUIs.
        )

    def _save_fiber_image(self) -> None:
        """
        Save the enlarged fiber image.
        ファイバー拡大像を保存する。
        """
        self._save_fig_with_dialog(self._fiber_fig, "detail",
                                   _("画像を保存"), self._fiber_w_var)

    def _save_profile_image(self) -> None:
        """
        Save the height profile image.
        高さプロファイル画像を保存する。
        """
        self._save_fig_with_dialog(self._prof_fig, "profile",
                                   _("画像を保存"), self._prof_w_var)

    def _save_profile_csv(self) -> None:
        """
        Save the data of the height profile plot as CSV.
        高さプロファイル図のデータを CSV に保存する。
        """
        idx = self._app._sel_idx
        if self._fiber is None or idx is None:
            return
        self._app._export_profiles([idx], self._default_save_name("profile") + ".csv")

    # -- Close -----------------------------------------------------------------

    def _on_close(self) -> None:
        """
        Close matplotlib figures and notify the main app.
        matplotlib Figure を閉じ、メインアプリへ通知する。
        """
        try:
            plt.close(self._fiber_fig)
        except Exception:
            pass
        try:
            plt.close(self._prof_fig)
        except Exception:
            pass
        # Notify the main app so it can clear the stored reference.
        # メインアプリへ通知（参照クリア）。
        try:
            self._app._on_detail_window_closed()
        except Exception:
            pass
        self.destroy()


# ===== Dialog: fiber-connection settings =====

class ConnectSettingsWindow(tk.Toplevel):
    """
    Non-modal window to edit fiber-connection parameters.
    ファイバー連結パラメータを編集する非モーダルウインドウ。

    Attributes
    ----------
    _app
        Main application window that owns `connect_params` and re-analysis.
        `connect_params` と再解析を保持するメインアプリケーションウインドウ。

    Notes
    -----
    Fields map one-to-one onto `afm_nanofiber_analyzer.fiber_connector.ConnectParams`: six entries
    (the four that gate the automatic search and the two that shape a bridge,
    its trim and its height averaging) and one checkbox for
    `ConnectParams.judge_bridge_kinks`. Applying validates every value and
    stores a new immutable `ConnectParams` on the main window
    (`App._apply_connect_params`).
    各入力欄は `afm_nanofiber_analyzer.fiber_connector.ConnectParams` と 1 対 1 に対応する。6 つの
    入力欄（自動探索の 4 つのゲートと、橋渡しの形を決める 2 つ、すなわち切り落としと
    高さの平均）と、`ConnectParams.judge_bridge_kinks` の 1 つのチェックボックスがある。適用時にすべての値を検証し、新しい不変
    `ConnectParams` をメインウインドウへ保存する（`App._apply_connect_params`）。
    """

    def __init__(self, parent: "App") -> None:
        """
        Build the connection-settings window from the app's current parameters.
        アプリの現在パラメータから連結設定ウインドウを構築する。
        """
        super().__init__(parent)
        self._app: "App" = parent
        self.title(_("ファイバー連結の設定"))
        setup_ttk_theme(self)
        apply_window_size(self, 460, 380, min_w=420, min_h=340)

        p = parent.connect_params
        # Row spec: (attr, label text, kind, help text). The label keeps fixed
        # scientific units in English (§6.2); "kind" drives validation.
        # 行仕様: (属性, ラベル, 種別, 補足)。ラベルの科学単位は英語固定（§6.2）。
        # "kind" が検証方法を決める。
        self._rows = (
            ("clusters_range",  _("連結距離") + " (px)", "pos_float",
             _("端点どうしがこの距離以内なら連結候補にする。")),
            ("angle_threshold", _("直線性の角度しきい値") + " (degree)", "angle",
             _("両端点の角度がこの値を超える（＝ほぼ直線）ときのみ連結する。")),
            ("lookback_length", _("方向推定の振り返り点数"), "int_ge2",
             _("端点での向きを推定するのに使うトラック点数。")),
            ("num_avg_points",  _("橋渡し高さの平均点数"), "int_ge1",
             _("連結部の高さを決めるために平均する端点サンプル数。")),
            ("height_diff_ratio", _("高さ差の許容比"), "pos_float",
             _("高さ中央値の相対差がこの値以下の断片のみ連結する。大きいほど緩い。")),
            ("trim_points",     _("交差ノイズのトリミング点数"), "int_ge0",
             _("連結前に接合部付近から切り落とす骨格点数。")),
        )

        self._vars: dict = {}
        body = ttk.Frame(self)
        body.pack(fill="both", expand=True, padx=10, pady=8)

        for r, (attr, label, _kind, hint) in enumerate(self._rows):
            ttk.Label(body, text=label).grid(row=r, column=0, sticky="w", padx=(0, 6), pady=3)
            var = tk.StringVar(value=self._fmt_value(getattr(p, attr)))
            ent = ttk.Entry(body, width=10, textvariable=var)
            ent.grid(row=r, column=1, sticky="w", pady=3)
            self._vars[attr] = var
            ToolTip(ent, hint)
        # Whether bends at the connector's bridges count as kinks. A bridge is
        # drawn across a gap where no fiber was seen, so its corners come from
        # the connection rather than from the image; the user decides.
        # 連結器の橋渡し部の折れをキンクに数えるか。橋渡し部は繊維が見えていない
        # 隙間に引くため、その角は画像ではなく連結から生じる。判断はユーザーに委ねる。
        self._judge_bridge_var = tk.BooleanVar(value=bool(p.judge_bridge_kinks))
        chk = ttk.Checkbutton(
            body, text=_("継ぎ目の折れもキンクとして判定する"),
            variable=self._judge_bridge_var,
        )
        chk.grid(row=len(self._rows), column=0, columnspan=2, sticky="w", pady=(8, 3))
        ToolTip(chk, _(
            "連結した継ぎ目（繊維が見えていない隙間を直線でつないだ部分）にかかる折れを、"
            "キンクとして判定するかどうか。外すと、それらの折れは判定せず、個別表示のウインドウ"
            "と AFM 全体像にマゼンタの白抜きの菱形で表示し、キンク数にもキンク密度にも数えません。どちらの"
            "場合も、継ぎ目そのものの長さはキンク密度の分母に含めません。形式 1.0 の"
            "バンドルでは、この設定は効きません。"
        ))
        body.columnconfigure(0, weight=1)

        btns = ttk.Frame(self)
        btns.pack(side="bottom", fill="x", padx=10, pady=(0, 10))
        ttk.Button(btns, text=_("適用"), command=self._on_apply).pack(side="right", padx=(4, 0))
        ttk.Button(btns, text=_("既定値に戻す"), command=self._on_reset).pack(side="right", padx=(4, 0))
        ttk.Button(btns, text=_("閉じる"), command=self._on_close).pack(side="right", padx=(4, 0))

        self.protocol("WM_DELETE_WINDOW", self._on_close)

    @staticmethod
    def _fmt_value(value) -> str:
        """
        Format a parameter value for its entry (ints without a decimal point).
        パラメータ値を入力欄用に整形する（整数は小数点なしで表示）。
        """
        if isinstance(value, int):
            return str(value)
        # Trim a trailing ".0" so 20.0 shows as "20" while 0.3 stays "0.3".
        # 末尾の ".0" を落とし、20.0 は "20"、0.3 は "0.3" と表示する。
        text = f"{value:g}"
        return text

    def _parse_field(self, attr: str, kind: str, raw: str) -> float:
        """
        Parse and range-check one field, raising ``ValueError`` on invalid input.
        1 つの入力欄を解析・範囲検査し、不正なら ``ValueError`` を送出する。
        """
        raw = raw.strip()
        if kind.startswith("int"):
            value: float = int(round(float(raw)))
        else:
            value = float(raw)

        if kind == "pos_float" and not (value > 0):
            raise ValueError(_("正の数値を入力してください。"))
        if kind == "angle" and not (0 < value <= 180):
            raise ValueError(_("0 より大きく 180 以下の角度を入力してください。"))
        if kind == "int_ge2" and value < 2:
            raise ValueError(_("2 以上の整数を入力してください。"))
        if kind == "int_ge1" and value < 1:
            raise ValueError(_("1 以上の整数を入力してください。"))
        if kind == "int_ge0" and value < 0:
            raise ValueError(_("0 以上の整数を入力してください。"))
        return value

    def _on_apply(self) -> None:
        """
        Validate all fields and push a new `ConnectParams` to the main window.
        全欄を検証し、新しい `ConnectParams` をメインウインドウへ渡す。
        """
        values: dict = {}
        for attr, label, kind, _hint in self._rows:
            try:
                values[attr] = self._parse_field(attr, kind, self._vars[attr].get())
            except ValueError as exc:
                messagebox.showerror(
                    _("入力エラー"),
                    "{label}: {msg}".format(label=label, msg=str(exc)),
                    parent=self,
                )
                return
        values["judge_bridge_kinks"] = bool(self._judge_bridge_var.get())
        self._app._apply_connect_params(ConnectParams(**values))

    def _on_reset(self) -> None:
        """
        Reset all entry fields to the `ConnectParams` defaults.
        全入力欄を `ConnectParams` の既定値に戻す。
        """
        defaults = ConnectParams()
        for attr, _label, _kind, _hint in self._rows:
            self._vars[attr].set(self._fmt_value(getattr(defaults, attr)))
        self._judge_bridge_var.set(bool(defaults.judge_bridge_kinks))

    def _on_close(self) -> None:
        """
        Notify the main window and close this settings window.
        メインウインドウへ通知してこの設定ウインドウを閉じる。
        """
        try:
            self._app._on_connect_window_closed()
        except Exception:
            pass
        self.destroy()


class ConnectCandidateWindow(tk.Toplevel):
    """
    Non-modal window listing what a selected fiber could be connected to.
    選択中のファイバーの連結先候補を一覧する非モーダルウインドウ。

    Attributes
    ----------
    _app
        Main application window that owns the connection plan.
        連結プランを保持するメインアプリケーションウインドウ。
    _index
        Position in the measured population of the fiber being extended.
        延長する側のファイバーの、計測対象母集団での位置。

    Notes
    -----
    The list is the whole point of the feature: the automatic search already
    made its choice, and what a human adds is a decision about the candidates
    it declined. Each row therefore reports the distance, the angle, and
    whether the automatic gates accept it, so the user is choosing with the
    same information the search had rather than against a hidden threshold.
    この一覧こそが本機能の要点である。自動探索は既に選択を済ませており、人間が
    付け加えるのは、探索が見送った候補についての判断である。したがって各行は距離・
    角度と、自動連結の条件を満たすかどうかを示す。ユーザーが隠れたしきい値を相手に
    するのではなく、探索と同じ情報を持って選べるようにするためである。
    """

    def __init__(self, parent: "App", index: int) -> None:
        """
        Build the candidate list for one fiber of the app's population.
        アプリの母集団に属する 1 本のファイバーについて候補一覧を構築する。
        """
        super().__init__(parent)
        self._app: "App" = parent
        self._index = index
        self._candidates = list(parent._candidate_cache.get(index, []))
        self.title(_("連結先の候補"))
        setup_ttk_theme(self)
        apply_window_size(self, 560, 340, min_w=460, min_h=260)

        ttk.Label(self, text=_(
            "ファイバー #{n} の連結先を選んでください。距離は端どうしの画素距離、"
            "角度は連結部の直線性です。「自動」が ✓ の候補は自動連結でも連結"
            "される条件を満たしています。"
        ).format(n=index), wraplength=530).pack(anchor="w", padx=8, pady=(8, 4))

        list_frame = ttk.Frame(self)
        list_frame.pack(fill="both", expand=True, padx=8, pady=(0, 4))
        # Coordinate and unit headings stay fixed English like every other
        # scientific label in this project; only "自動" is a verdict word.
        # 座標・単位の見出しは、本プロジェクトの他の科学ラベルと同様に固定英語と
        # する。「自動」だけが判定を表す語である。
        self._tree, _vsb = create_scrolled_treeview(
            list_frame,
            columns=("fiber", "distance", "angle", "height", "auto"),
            show="headings",
            selectmode="browse",
            headings={
                "fiber": "fiber #", "distance": "distance (px)",
                "angle": "angle (degree)", "height": "height diff",
                "auto": _("自動"),
            },
            column_options={
                "fiber": {"width": 70, "anchor": "e", "stretch": False},
                "distance": {"width": 100, "anchor": "e", "stretch": False},
                "angle": {"width": 110, "anchor": "e", "stretch": False},
                "height": {"width": 90, "anchor": "e", "stretch": False},
                "auto": {"width": 60, "anchor": "center", "stretch": False},
            },
        )
        for i, cand in enumerate(self._candidates):
            self._tree.insert("", "end", iid=str(i), values=(
                cand["index"],
                f"{cand['distance']:.1f}",
                f"{cand['angle']:.0f}",
                f"{cand['height_ratio']:.2f}",
                "✓" if cand["auto"] else "",
            ))
        self._tree.bind("<<TreeviewSelect>>", self._on_highlight)

        btn_row = ttk.Frame(self)
        btn_row.pack(fill="x", padx=8, pady=(0, 8))
        ttk.Button(btn_row, text=_("この候補と連結"),
                   command=self._on_connect).pack(side="left")
        ttk.Button(btn_row, text=_("閉じる"),
                   command=self.destroy).pack(side="right")

        children = self._tree.get_children()
        if children:
            self._tree.selection_set(children[0])
            self._tree.focus(children[0])
            self._on_highlight()

        self.protocol("WM_DELETE_WINDOW", self._on_close)

    def _selected_candidate(self) -> Optional[dict]:
        """
        Return the highlighted candidate, or ``None`` when none is selected.
        選択中の候補を返す。未選択なら ``None``。
        """
        selection = self._tree.selection()
        if not selection:
            return None
        return self._candidates[int(selection[0])]

    def _on_highlight(self, _event=None) -> None:
        """
        Show the highlighted candidate beside the fiber in the overview.
        選択中の候補を、全体像上でファイバーと並べて示す。

        Notes
        -----
        The user is judging whether two ends belong to one fibril, which is a
        question about the image and not about the numbers in this list.
        Selecting both fibers in the table puts them in the overview's
        highlight, which is the view that answers it.
        ユーザーが判断しているのは 2 つの端が 1 本のフィブリルに属するかであり、
        これはこの一覧の数値ではなく画像についての問いである。テーブルで両方の
        ファイバーを選択すると全体像のハイライトに入り、それが答えを与える表示に
        なる。
        """
        candidate = self._selected_candidate()
        if candidate is None:
            return
        tree = self._app.fiber_tree
        rows = [str(self._index), str(candidate["index"])]
        existing = set(tree.get_children())
        rows = [r for r in rows if r in existing]
        if len(rows) == 2:
            tree.selection_set(rows)
            tree.focus(rows[0])

    def _on_connect(self) -> None:
        """
        Connect the fiber to the highlighted candidate and close.
        選択中の候補とファイバーを連結し、ウインドウを閉じる。
        """
        candidate = self._selected_candidate()
        if candidate is None:
            messagebox.showinfo(_("情報"), _("連結する候補を選択してください。"),
                                parent=self)
            return
        self._app._apply_manual_connection(self._index, candidate)
        self.destroy()

    def _on_close(self) -> None:
        """
        Clear the app's reference to this window and close it.
        アプリ側の参照をクリアしてウインドウを閉じる。
        """
        self._app._candidate_window = None
        self.destroy()


class ConnectionListWindow(tk.Toplevel):
    """
    Non-modal window listing every junction and taking chosen ones apart.
    すべての連結部を一覧し、選んだものを解除する非モーダルウインドウ。

    Attributes
    ----------
    _app
        Main application window that owns the connection plan.
        連結プランを保持するメインアプリケーションウインドウ。
    _rows
        Junction entries from `App._junction_rows`, one per list row.
        `App._junction_rows` の連結部エントリ。一覧の 1 行に 1 つ。

    Notes
    -----
    A row is a junction, not a fibril, so one wrong join inside a long fibril
    can be cut while the joins the user agreed with stay. Selecting a row
    frames its fibril and circles the junction on the overview, because which
    join a row names is a question about the image, not about coordinates.
    行はフィブリルではなく連結部である。長いフィブリル内の誤った連結を 1 つだけ
    切り、納得している連結は残せるようにするためである。行を選ぶと全体像で
    そのフィブリルを枠で示し、連結部を丸で囲む。行がどの連結を指すかは座標では
    なく画像についての問いだからである。
    """

    def __init__(self, parent: "App") -> None:
        """
        Build the junction list for the app's current dataset.
        アプリの現在のデータセットについて連結部一覧を構築する。
        """
        super().__init__(parent)
        self._app: "App" = parent
        self._rows: List[dict] = []
        self.title(_("連結の一覧"))
        setup_ttk_theme(self)
        apply_window_size(self, 460, 340, min_w=380, min_h=240)

        ttk.Label(self, text=_(
            "連結部の一覧です。行を選ぶと全体像で連結部を丸で示します。"
            "位置は全体像の画素座標、gap は繋いだ 2 端の画素距離です。"
            "複数行を選んでまとめて解除できます。"
        ), wraplength=430).pack(anchor="w", padx=8, pady=(8, 4))

        # The buttons are packed before the list so the list, not the buttons,
        # gives up height when the user makes the window short.
        # ボタンを一覧より先に配置し、ウインドウを低くしたときに高さを譲るのを
        # ボタンではなく一覧にする。
        btn_row = ttk.Frame(self)
        btn_row.pack(side="bottom", fill="x", padx=8, pady=(0, 8))
        ttk.Button(btn_row, text=_("選択した連結を解除"),
                   command=self._on_disconnect_selected).pack(side="left")
        ttk.Button(btn_row, text=_("すべての連結を解除"),
                   command=self._on_disconnect_all).pack(side="left", padx=(6, 0))
        ttk.Button(btn_row, text=_("閉じる"),
                   command=self._on_close).pack(side="right")

        list_frame = ttk.Frame(self)
        list_frame.pack(fill="both", expand=True, padx=8, pady=(0, 4))
        # Column headings name coordinates and units, so they stay fixed
        # English like every other scientific label in this project.
        # 見出しは座標・単位名のため、本プロジェクトの他の科学ラベルと同様に
        # 固定英語とする。
        self._tree, _vsb = create_scrolled_treeview(
            list_frame,
            columns=("fiber", "x", "y", "gap"),
            show="headings",
            selectmode="extended",
            headings={
                "fiber": "fiber #", "x": "x (px)", "y": "y (px)",
                "gap": "gap (px)",
            },
            column_options={
                "fiber": {"width": 70, "anchor": "e", "stretch": False},
                "x": {"width": 80, "anchor": "e", "stretch": False},
                "y": {"width": 80, "anchor": "e", "stretch": False},
                "gap": {"width": 80, "anchor": "e", "stretch": False},
            },
        )
        self._tree.bind("<<TreeviewSelect>>", self._on_highlight)

        self.protocol("WM_DELETE_WINDOW", self._on_close)
        self.reload()

    def reload(self) -> None:
        """
        Refill the list from the app's current connection.
        アプリの現在の連結から一覧を作り直す。

        Notes
        -----
        The selection is dropped rather than carried over: after a cut the
        remaining rows name different chains, and a selection kept by row
        position would point at junctions the user never picked.
        選択は引き継がずに捨てる。切断後に残る行は別の連鎖を指しており、行位置で
        選択を保つと、ユーザーが選んでいない連結部を指すことになる。
        """
        self._rows = self._app._junction_rows()
        for iid in self._tree.get_children():
            self._tree.delete(iid)
        for i, row in enumerate(self._rows):
            self._tree.insert("", "end", iid=str(i), values=(
                row["fiber"], f"{row['x']:.0f}", f"{row['y']:.0f}",
                f"{row['gap']:.1f}",
            ))
        self._app.set_junction_marks([])

    def _selected_rows(self) -> List[dict]:
        """
        Return the junction entries of the selected list rows.
        一覧で選択中の行の連結部エントリを返す。
        """
        return [self._rows[int(iid)] for iid in self._tree.selection()]

    def _on_highlight(self, _event=None) -> None:
        """
        Frame the selected junctions' fibrils and circle the junctions.
        選択中の連結部のフィブリルを枠で示し、連結部を丸で囲む。
        """
        rows = self._selected_rows()
        if not rows:
            self._app.set_junction_marks([])
            return
        tree = self._app.fiber_tree
        existing = set(tree.get_children())
        fibers = []
        for r in rows:
            iid = str(r["fiber"])
            if iid in existing and iid not in fibers:
                fibers.append(iid)
        # The marks are set before the table selection so the redraw that
        # selection triggers already carries them.
        # 一覧の選択が引き起こす再描画に印が載るよう、選択より先に印を設定する。
        self._app.set_junction_marks([(r["x"], r["y"]) for r in rows])
        if fibers:
            tree.selection_set(fibers)
            tree.focus(fibers[0])
            tree.see(fibers[0])

    def _on_disconnect_selected(self) -> None:
        """
        Cut the selected junctions.
        選択中の連結部を解除する。
        """
        rows = self._selected_rows()
        if not rows:
            messagebox.showinfo(_("情報"), _("解除する連結を選択してください。"),
                                parent=self)
            return
        self._app.disconnect_junctions(rows)

    def _on_disconnect_all(self) -> None:
        """
        Remove every connection after confirmation.
        確認のうえ、すべての連結を解除する。
        """
        if not self._rows:
            return
        if not messagebox.askyesno(_("確認"), _(
            "すべての連結（{n} 箇所）を解除します。\n"
            "「元に戻す」で 1 回で元に戻せます。よろしいですか？"
        ).format(n=len(self._rows)), parent=self):
            return
        self._app.disconnect_all()

    def _on_close(self) -> None:
        """
        Clear the app's reference and marks, then close.
        アプリ側の参照と印をクリアしてウインドウを閉じる。
        """
        self._app._on_connection_list_closed()
        self.destroy()


class ExclusionWindow(tk.Toplevel):
    """
    Non-modal window listing and restoring manually excluded fibers.
    手動除外したファイバーを一覧・復帰させる非モーダルウインドウ。

    Attributes
    ----------
    _app
        Main application window that owns the exclusion records.
        除外レコードを保持するメインアプリケーションウインドウ。

    Notes
    -----
    Excluded fibers leave `App._display_fibers`, which is the single accessor
    the table, overview, detail view, and CSV export all read. That keeps
    those views in agreement, but it also means an excluded fiber can no
    longer be selected in the table — so restoring one needs its own list.
    除外されたファイバーは `App._display_fibers` から外れる。これは一覧・全体像・
    個別表示・CSV 出力が共通して参照する唯一のアクセサであり、各表示の整合性は
    保たれるが、除外したファイバーは一覧で選択できなくなる。そのため復帰には
    専用の一覧が要る。
    """

    def __init__(self, parent: "App") -> None:
        """
        Build the exclusion list window for the app's current dataset.
        アプリの現在のデータセットに対する除外一覧ウインドウを構築する。
        """
        super().__init__(parent)
        self._app: "App" = parent
        self.title(_("除外したファイバー"))
        setup_ttk_theme(self)
        apply_window_size(self, 460, 320, min_w=380, min_h=240)

        ttk.Label(self, text=_(
            "位置は全体像の画素座標です。除外はバンドル横の {suffix} に保存されます。"
        ).format(suffix=EXCLUSION_SUFFIX), wraplength=430).pack(
            anchor="w", padx=8, pady=(8, 4)
        )

        list_frame = ttk.Frame(self)
        list_frame.pack(fill="both", expand=True, padx=8, pady=(0, 4))
        # Column headings name coordinates, so they stay fixed English like
        # every other exported or scientific label in this project.
        # 見出しは座標名のため、本プロジェクトの他の出力・科学ラベルと同様に
        # 固定英語とする。
        self._tree, _vsb = create_scrolled_treeview(
            list_frame,
            columns=("x", "y", "note"),
            show="headings",
            selectmode="browse",
            headings={"x": "x (px)", "y": "y (px)", "note": "note"},
            column_options={
                "x": {"width": 80, "anchor": "e", "stretch": False},
                "y": {"width": 80, "anchor": "e", "stretch": False},
                "note": {"width": 240, "anchor": "w", "stretch": True},
            },
        )

        btn_row = ttk.Frame(self)
        btn_row.pack(fill="x", padx=8, pady=(0, 8))
        ttk.Button(btn_row, text=_("選択を解除"),
                   command=self._on_restore_selected).pack(side="left")
        ttk.Button(btn_row, text=_("すべて解除"),
                   command=self._on_restore_all).pack(side="left", padx=(6, 0))
        ttk.Button(btn_row, text=_("閉じる"),
                   command=self.destroy).pack(side="right")

        self._reload()

    def _reload(self) -> None:
        """
        Refill the list from the app's current exclusion records.
        アプリの現在の除外レコードから一覧を再構築する。
        """
        for iid in self._tree.get_children():
            self._tree.delete(iid)
        for i, record in enumerate(self._app._excluded_records):
            self._tree.insert("", "end", iid=str(i), values=(
                record["x"], record["y"], record.get("note", ""),
            ))
        if not self._app._excluded_records:
            self.destroy()

    def _on_restore_selected(self) -> None:
        """
        Restore the selected fiber to the measured population.
        選択中のファイバーを計測対象へ戻す。
        """
        selection = self._tree.selection()
        if not selection:
            messagebox.showinfo(_("情報"), _("解除する行を選択してください。"),
                                parent=self)
            return
        index = int(selection[0])
        record = self._app._excluded_records.pop(index)
        # This window edits single records, so which records belonged to one
        # exclusion click is no longer reconstructible; undo falls back to one
        # record per press.
        # 本ウインドウはレコード単位で編集するため、どのレコードが 1 回の除外
        # クリックに属していたかは復元できない。取り消しは 1 回につき 1 レコード
        # へ戻す。
        self._app._exclusion_groups = [1] * len(self._app._excluded_records)
        self._app._log(_("除外を解除しました: 位置 ({x}, {y})").format(
            x=record["x"], y=record["y"]
        ))
        self._app._commit_exclusions()
        self._reload()

    def _on_restore_all(self) -> None:
        """
        Restore every excluded fiber for this dataset.
        このデータセットの除外をすべて解除する。

        Confirmed first because it discards curation work made one judgement
        at a time, which the undo button walks back only one step per press.
        1 件ずつの判断を積み重ねたキュレーション結果を破棄する操作であり、取消
        ボタンは 1 回押すごとに 1 件しか戻せないため、先に確認する。
        """
        if not messagebox.askyesno(
            _("確認"),
            _("このデータセットの除外 {n} 件をすべて解除しますか？").format(
                n=len(self._app._excluded_records)
            ),
            parent=self,
        ):
            return
        count = len(self._app._excluded_records)
        self._app._excluded_records = []
        self._app._exclusion_groups = []
        self._app._log(_("除外をすべて解除しました: {n} 件").format(n=count))
        self._app._commit_exclusions()
        self._reload()


# ===== Dialog: fiber-table column explanations =====

class ColumnHelpWindow(tk.Toplevel):
    """
    Non-modal window explaining every column of the fiber table.
    ファイバー一覧の全列を説明する非モーダルウインドウ。

    Notes
    -----
    The text comes from `fiber_column_help`, the same source as the heading
    tooltips, so the two cannot disagree. Columns are listed in the order the
    table shows them.
    本文は見出しのツールチップと同じ `fiber_column_help` から取るため、両者が
    食い違うことはない。列は一覧の表示順に並べる。
    """

    def __init__(self, parent: "App", columns: Sequence[str]) -> None:
        """
        Build the explanation window for the given table columns.
        指定した一覧の列について説明ウインドウを構築する。

        Parameters
        ----------
        parent
            Main application window.
            メインアプリケーションウインドウ。
        columns
            Column identifiers of the fiber table, in display order.
            ファイバー一覧の列識別子（表示順）。
        """
        super().__init__(parent)
        self.title(_("ファイバー一覧の計測値の説明"))
        setup_ttk_theme(self)
        apply_window_size(self, 640, 620, min_w=420, min_h=320)

        ttk.Label(self, text=_(
            "列見出しにマウスを乗せても、その値の説明が表示されます。"
        ), wraplength=600).pack(anchor="w", padx=8, pady=(8, 4))

        doc = localized_doc_path("gui04_measurements")
        btn_row = ttk.Frame(self)
        btn_row.pack(side="bottom", fill="x", padx=8, pady=(0, 8))
        ttk.Label(btn_row, text=_(
            "計算方法とそのコードは、リポジトリの {doc} の各節（§）で説明しています。"
        ).format(doc=doc), wraplength=520).pack(side="left", anchor="w")
        ttk.Button(btn_row, text=_("閉じる"),
                   command=self.destroy).pack(side="right")

        text_frame = ttk.Frame(self)
        text_frame.pack(fill="both", expand=True, padx=8, pady=(0, 6))
        # Japanese and Chinese have no spaces between words, so "word"
        # wrapping would push a whole sentence to the next line before
        # breaking it.
        wrap = "word" if current_language() == "English" else "char"
        text, _vsb = create_scrolled_text(
            text_frame, wrap=wrap, font=("", 10), padx=8, pady=6,
            relief="flat", borderwidth=0,
        )
        text.tag_configure("name", font=("", 10, "bold"),
                           spacing1=8, spacing3=2)
        text.tag_configure("section", foreground="#666666")
        # The computation is indented by one character so it reads as part
        # of the column above it rather than as the next column.
        indent = tkfont.Font(root=self, font=("", 10)).measure(
            "M" if current_language() == "English" else "あ")
        text.tag_configure("label", font=("", 10, "bold"), spacing1=3,
                           lmargin1=indent, lmargin2=indent)
        text.tag_configure("method", lmargin1=indent, lmargin2=indent)
        text.tag_configure("formula", font=("Consolas", 10),
                           lmargin1=2 * indent, lmargin2=2 * indent,
                           spacing1=2, spacing3=2)
        text.tag_configure("blank", foreground="#555555", spacing1=3)

        help_entries = fiber_column_help()
        for column in columns:
            entry = help_entries.get(column)
            if entry is None:
                continue
            text.insert("end", column, "name")
            text.insert("end", f"    §{entry.section}\n", ("name", "section"))
            text.insert("end", entry.meaning + "\n")
            if entry.method:
                text.insert("end", _("計算方法") + "\n", "label")
                text.insert("end", entry.method + "\n", "method")
            if entry.formula:
                text.insert("end", entry.formula + "\n", "formula")
            if entry.blank:
                text.insert("end", _("空欄になる場合: {reason}").format(
                    reason=entry.blank) + "\n", "blank")
        text.configure(state="disabled")
        self._text = text


# ===== Entry point =====

def main() -> None:
    """
    Launch the GUI04 fiber tracking application, opening any bundle named on the command line.
    GUI04 ファイバー追跡アプリケーションを起動し、コマンドラインで指定されたバンドルを開く。

    GUI01's "GUI04で開く" passes the bundle it is showing as the first
    argument (`afm_nanofiber_analyzer.plugin_launch`); without one the window opens empty.
    GUI01 の「GUI04で開く」は表示中のバンドルを第 1 引数として渡す
    （`afm_nanofiber_analyzer.plugin_launch`）。引数が無ければ空のウインドウで開く。
    """
    app = App()
    if len(sys.argv) > 1:
        # Open once the window is on screen, so the scale prompt and any error
        # dialog appear over it.
        # スケール入力やエラーダイアログがウインドウの上に出るよう、ウインドウの
        # 表示後に開く。
        call_when_shown(app, app.open_bundle, sys.argv[1])
    app.mainloop()

# Run main only when this file is executed directly, not when imported.
if __name__ == "__main__":
    main()
