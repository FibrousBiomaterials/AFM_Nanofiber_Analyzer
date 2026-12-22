"""
GUI plugin showing one analyzed ``.b2z`` bundle as layers and correcting its results by hand.
解析済みの ``.b2z`` バンドル 1 つをレイヤーとして表示し、解析結果を手で修正する GUI プラグイン。

Input: one ``.b2z`` bundle written by GUI01, chosen through a file dialog or
named on the command line. The raw height image is taken from the bundle's
``original`` key or, without one, from the input file the bundle records when
that file sits in the bundle's folder (`afm_nanofiber_analyzer.bundle_edit`).
入力は GUI01 が書き出した ``.b2z`` バンドル 1 つ。ファイルダイアログで選ぶか、
コマンドラインで指定する。生の高さ画像は、バンドルの ``original`` キーから取る。
無ければ、バンドルが記録する入力ファイルがバンドルのフォルダにある場合に、それを
読む（`afm_nanofiber_analyzer.bundle_edit`）。

Output: an edited bundle and its ``_param.json``, written through a save
dialog ("名前を付けて保存…", Ctrl+Shift+S); the default name is the opened
bundle's stem followed by ``_edited``.
The edited bundle has the keys of a GUI01 bundle and records in its metadata
that a person changed it (`bundle_schema.MANUAL_EDIT_KEY`), together with the
points that set the angle of each kink given one by hand
(`bundle_schema.KINK_ARMS_KEY`). It also stores the background-correction mask
(`bundle_schema.FIBER_MASK_KEY`) when that mask is known to belong to the
bundle (`bundle_edit.BundleEditor.save`). The bundle GUI01 wrote is never
overwritten. An edited bundle that is open, including one just saved, can be
saved over with "上書き保存" (Ctrl+S) once something has changed, after a
confirmation. While a bundle GUI01 wrote is being edited, Ctrl+S opens the
save dialog instead.
出力は、編集したバンドルとその ``_param.json`` で、保存ダイアログ（「名前を付けて
保存…」、Ctrl+Shift+S）から書き出す。
既定の名前は、開いたバンドルの stem に ``_edited`` を付けたもの。編集したバンドルは
GUI01 のバンドルと同じキーを持ち、人が変更したことをメタデータに記録する
（`bundle_schema.MANUAL_EDIT_KEY`）。手で角度を決めたキンクについては、その角度を
決める点も記録する（`bundle_schema.KINK_ARMS_KEY`）。背景補正マスクも、そのバンドルの
ものだと分かっているときに保存する（`bundle_schema.FIBER_MASK_KEY`、
`bundle_edit.BundleEditor.save`）。GUI01 が書いたバンドルには上書きしない。
開いている編集済みのバンドル（保存した直後のものを含む）には、何かを変更したあと、
確認のうえ「上書き保存」（Ctrl+S）で上書きできる。GUI01 が書いたバンドルを編集して
いる間の Ctrl+S は、代わりに保存ダイアログを開く。

The image pane draws the results of every analysis stage over one another: the
raw height image, the fiber mask the background stage excluded from its fill
(the "background-correction mask"), the background-corrected image, the binarized image, the
skeleton, the line each fiber is measured along, and the kinks with the bends
that were not judged. A bundle GUI01 wrote does not store the background-correction mask; it is
obtained by repeating the background stage on the raw image with the recorded
settings (with the stored mask, when an edited bundle has one), and the log
says when the repeated stage no longer gives the stored heights, because the
mask shown is then not the one the analysis used.
画像ペインは、解析の各段の結果を重ねて描く。生の高さ画像、背景補正が穴埋めから
除外した繊維マスク（「背景補正マスク」）、背景補正画像、二値化画像、細線化画像、
各繊維を計測する線、キンクと判定しなかった折れである。GUI01 が書いたバンドルは
背景補正マスクを保存しないため、記録された設定で生の画像に背景補正をやり直して得る
（編集したバンドルがマスクを保存していれば、そのマスクを使ってやり直す）。やり直した
補正が保存済みの高さを再現しない場合は、ログがそれを伝える。そのとき表示している
マスクは、解析が使ったものではないためである。

The layer pane lists the layers from the topmost down. Each can be hidden,
given an opacity, and dragged to another place in the stack. A layer whose
data cannot be obtained (no raw image, a background method without a mask) is
left out of the list. Clicking the name of the kink layer, the skeleton, the
binarized image or the background-correction mask makes it the layer the tools above the image
act on (`LAYER_TOOLS`).
レイヤーペインは、レイヤーを上から順に並べる。レイヤーごとに、非表示にする、
不透明度を変える、ドラッグして重ね順を変える、ができる。データを得られない
レイヤー（生の画像が無い、マスクを使わない背景補正の方式）は一覧に入れない。
キンク・細線化画像・二値化画像・背景補正マスクのいずれかのレイヤーの名前を
クリックすると、画像の上のツールがそのレイヤーに働く（`LAYER_TOOLS`）。

The background-correction mask and the binarized image are corrected with a pencil and an
eraser, and the skeleton with the eraser alone, so that its lines stay one
pixel wide (`bundle_edit.PAINTABLE`). Each stage can be run again on the
results as they stand: detecting the background-correction mask, the background stage (with
the current background-correction mask, for the methods that use one), binarization,
skeletonization and kink detection. The settings of the background stage and
of binarization are changed in a dialog. A change to one result, or to the
settings of its stage, marks the results computed from it as stale in the
layer pane until their stages are run again (`bundle_edit.DOWNSTREAM`), and a
saved bundle records which were stale. Stages run in a worker thread.
背景補正マスクと二値化画像は鉛筆と消しゴムで修正し、細線化画像は消しゴムだけで
修正する。線の太さを 1 画素に保つためである（`bundle_edit.PAINTABLE`）。解析の
各段は、現在の結果を入力にして再実行できる。背景補正マスクの検出、背景補正
（マスクを使う方式では現在の背景補正マスクを使う）、二値化、細線化、キンク検出である。
背景補正と二値化の設定はダイアログで変更する。ある結果、またはその段の設定を
変えると、そこから計算される結果には、その段を再実行するまでレイヤーペインで
「古い」の印が付く（`bundle_edit.DOWNSTREAM`）。保存したバンドルには、どれが
古かったかが記録される。段の実行はワーカースレッドで行う。

Kinks are added, removed and moved by hand, always on a skeleton pixel of a
traced fiber, where a bundle stores them. The angle of a kink is set by two
points on its fiber, one on either side, drawn in the color of the kinks when
the kink is chosen with the kink-editing tool and dragged along the skeleton:
they are the ends
of the kink's two arms, each of which starts a set distance from the kink, and
the angle is the one between the arms (`bundle_edit.KinkEditor`). A kink the
bundle stores keeps the angle the kink rule gave it until one of its two
points is moved. Only a bundle of the current format can be edited; an older
one is shown.
キンクは手で足す・消す・動かすことができ、置く場所は常に、追跡した繊維の
スケルトン画素の上である。バンドルがキンクを保存するのもそこである。キンクの角度は、
その繊維の上で両側に 1 つずつ置く 2 つの点で決める。2 つの点は、キンク編集の
ツールでキンクを選ぶとキンクと同じ色で描かれ、スケルトンに沿ってドラッグできる。2 つの点は
キンクの 2 本の腕の端であり、各腕はキンクから決まった距離だけ離れた位置で始まる。
角度は 2 本の腕のなす角である（`bundle_edit.KinkEditor`）。バンドルが保存する
キンクは、2 つの点のどちらかを動かすまで、キンク規則が与えた角度を保つ。編集
できるのは現在の形式のバンドルだけで、古い形式のバンドルは表示だけする。
"""

# ===== Plugin metadata =====
# Main.py parses this dictionary with ast.literal_eval() for the launcher.
# Main.py は ast.literal_eval() でこの辞書を読み取り、ランチャー画面に表示する。
# Values must remain string literals because literal_eval cannot parse gettext calls.
# 値は literal_eval 対象のため文字列リテラルのまま（gettext の _() は付けない）。
PLUGIN_INFO = {
    "name": "Bundle Editor",
    "description": (
        "Image Preprocessor で解析した .b2z バンドルを 1 つ読み込み、解析の各段階の"
        "結果をレイヤーとして重ねて表示します。\n"
        "レイヤーは、元データ、背景補正マスク、背景補正画像、二値化画像、"
        "細線化画像、中心線、キンクです。レイヤーごとに表示・非表示と不透明度を"
        "切り替えられ、ドラッグで重ね順を変えられます。\n"
        "背景補正マスクと二値化画像は鉛筆と消しゴムで、細線化画像は消しゴムで修正できます。"
        "キンクは、繊維の細線化画素の上で、手で追加・消去・移動できます。キンクの角度は、"
        "キンクの両側に置く 2 つの端点をドラッグして決められます。\n"
        "背景補正マスクの検出・背景補正・二値化・細線化・キンク検出は、現在のレイヤーを"
        "入力にして再実行できます。背景補正と二値化は設定を変更できます。元になる"
        "レイヤーが変わったあと計算し直していないレイヤーには「古い」の印が付きます。\n"
        "編集した結果は別名のバンドルとして保存し、手で編集したことを記録します。"
        "編集済みのバンドルを開いているときは、上書き保存もできます。"
        "解析で書き出したバンドルには上書きしません。\n"
        "元データは、バンドルに含まれていなければ、バンドルと同じフォルダにある"
        "元ファイルから読み込みます。背景補正マスクは、元データと記録された解析条件から"
        "計算し直して表示します。"
    )
}

# ===== Standard library =====
import json
import os
import queue
import sys
import threading
from dataclasses import asdict, dataclass, replace
from typing import Any, Dict, List, Optional, Sequence, Tuple

# ===== Numerical / scientific libraries =====
import numpy as np

# ===== GUI libraries =====
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

# ===== Plotting libraries =====
import matplotlib
matplotlib.use("TkAgg")
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.collections import LineCollection
from matplotlib.colors import to_rgb
from matplotlib.figure import Figure
from matplotlib import patheffects
from matplotlib.lines import Line2D
from matplotlib.transforms import Bbox, IdentityTransform

# ===== Project libraries =====
from afm_nanofiber_analyzer.blosc2_io import BUNDLE_EXT
from afm_nanofiber_analyzer.bundle_edit import (
    ARM_AFTER, ARM_BEFORE, CHANGE_ERASE, CHANGE_KINK_ADD, CHANGE_KINK_ARM,
    CHANGE_KINK_MOVE, CHANGE_KINK_REMOVE, CHANGE_PAINT, CHANGE_SETTINGS, CHANGE_STAGE,
    DOWNSTREAM, MARK_KINK, MASK_BG_METHODS, PAINTABLE,
    RAW_FROM_BUNDLE, RAW_MISSING_CHANGED, RAW_MISSING_NOT_FOUND,
    RAW_MISSING_NOT_RECORDED, RAW_MISSING_SHAPE, RAW_MISSING_UNREADABLE, RESULTS,
    STAGE_BACKGROUND, STAGE_BINARIZE, STAGE_KINKS, STAGE_MASK, STAGE_RESULT,
    STAGE_SKELETONIZE, BundleEditor, EditSession, KinkEditor, edited_path_for,
    fiber_line, load_edit_session,
)
from afm_nanofiber_analyzer.bundle_schema import BUNDLE_FORMAT_VERSION, MANUAL_EDIT_KEY
from afm_nanofiber_analyzer.bg_calibrator import BG_METHOD_REMOVED
from afm_nanofiber_analyzer.pipeline import ProcParams, canonical_bg_method
from afm_nanofiber_analyzer.plugin_launch import call_when_shown
from afm_nanofiber_analyzer.translator import _
from afm_nanofiber_analyzer.ui_tools import (
    LogMixin, ToolTip, apply_window_size, build_pan_zoom_toolbar,
    compute_auto_vrange, create_scrolled_text, drain_ui_queue,
    save_text_widget_log, setup_matplotlib_style, setup_ttk_theme,
)

# ===== Internal state keys =====
# Layer identifiers and kinds. Fixed English keys, not user-visible text.
# レイヤーの識別子と種類。固定の英語キーで、表示文字列ではない。
LAYER_RAW = "raw"
LAYER_CALIBRATED = "calibrated"
LAYER_FIBER_MASK = "fiber_mask"
LAYER_BINARIZED = "binarized"
LAYER_SKELETON = "skeletonized"
LAYER_CENTERLINE = "centerline"
LAYER_KINKS = "kinks"

KIND_HEIGHT = "height"
KIND_MASK = "mask"
KIND_LINES = "lines"
KIND_POINTS = "points"

# What a left click on the image does. Fixed English keys, not user-visible text.
# 画像の上での左クリックの働き。固定の英語キーで、表示文字列ではない。
TOOL_PAN = "pan"
TOOL_ZOOM = "zoom"
TOOL_PENCIL = "pencil"
TOOL_ERASER = "eraser"
TOOL_ADD_KINK = "add_kink"
TOOL_ERASE_KINK = "erase_kink"
TOOL_MOVE_KINK = "move_kink"
TOOL_EDIT_KINK = "edit_kink"

# Layers the tools can change, and the tools each allows. The keys of the mask
# layers and of the kink layer are the result names of `bundle_edit`. A mask
# takes the eraser, and the pencil too where `bundle_edit.PAINTABLE` lets its
# pixels be set.
# ツールで変更できるレイヤーと、それぞれで使えるツール。マスクのレイヤーとキンクの
# レイヤーのキーは、`bundle_edit` の結果の名前と同じである。マスクには消しゴムが使え、
# `bundle_edit.PAINTABLE` が画素を立てることを許すものには鉛筆も使える。
LAYER_TOOLS = {
    LAYER_KINKS: (TOOL_ADD_KINK, TOOL_ERASE_KINK, TOOL_MOVE_KINK, TOOL_EDIT_KINK),
    **{name: ((TOOL_PENCIL, TOOL_ERASER) if settable else (TOOL_ERASER,))
       for name, settable in PAINTABLE.items()},
}
EDITABLE_LAYERS = tuple(LAYER_TOOLS)
# Tools that change only the view, usable whatever layer is chosen, and the
# tools that paint with the round brush.
# 表示だけを変えるツール（選んだレイヤーによらず使える）と、丸いブラシで塗るツール。
VIEW_TOOLS = (TOOL_PAN, TOOL_ZOOM)
BRUSH_TOOLS = (TOOL_PENCIL, TOOL_ERASER)

# Stages whose button opens their settings dialog, which runs the stage when
# accepted (`ParamsDialog`); the other stages are run after a confirmation.
# ボタンが設定ダイアログを開く段。ダイアログで実行を選ぶと段を実行する
# （`ParamsDialog`）。それ以外の段は、確認のあとに実行する。
DIALOG_STAGES = (STAGE_MASK, STAGE_BACKGROUND, STAGE_BINARIZE)

# Folder of the tool images drawn by `scripts/make_tool_images.py`: each
# tool's button icon ``<tool>.png`` with its faded copy ``<tool>_disabled.png``
# for a disabled button, and the cursor files named below.
# `scripts/make_tool_images.py` が描いたツールの画像のフォルダ。各ツールのボタンの
# アイコン ``<tool>.png`` と、無効なボタン用の薄い版 ``<tool>_disabled.png``、
# および下に挙げるカーソルファイルがある。
TOOL_IMAGE_DIR = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets", "tools")
# The pointer shape of each tool over the image: a cursor file in
# `TOOL_IMAGE_DIR`, and the Tk cursor name used where the file cannot be
# loaded (Tk reads ``.cur`` files only on Windows). The brush tools hide the
# pointer and draw the brush's footprint instead (`brush_footprint`).
# 画像の上での各ツールのポインタの形。`TOOL_IMAGE_DIR` のカーソルファイルと、
# それを読めない環境で使う Tk のカーソル名（Tk が ``.cur`` ファイルを読めるのは
# Windows だけである）。ブラシのツールはポインタを隠し、代わりにブラシが塗る範囲を
# 描く（`brush_footprint`）。
TOOL_CURSORS = {
    TOOL_PAN: ("pan.cur", "fleur"),
    TOOL_ZOOM: ("zoom.cur", "crosshair"),
    TOOL_ADD_KINK: ("add_kink.cur", "plus"),
    TOOL_ERASE_KINK: ("erase_kink.cur", "X_cursor"),
    TOOL_MOVE_KINK: ("move_kink.cur", "sb_h_double_arrow"),
    TOOL_EDIT_KINK: ("edit_kink.cur", "crosshair"),
}
# Pointer while the chosen tool cannot act (its layer hidden, its fibers being
# traced) and while a stage runs. The blocked pointer lists names in order of
# preference, because Tk knows "no" only on Windows and "notallowed" only on
# macOS; the first one Tk accepts is used, and "circle" is known everywhere.
# 選んだツールが働けない間（レイヤーが非表示、繊維を追跡中）と、段の実行中のポインタ。
# 働けない間のポインタは名前を優先順に並べる。Tk が "no" を知っているのは Windows
# だけ、"notallowed" は macOS だけなので、Tk が受け付けた最初の名前を使う。
# "circle" はどの環境でも使える。
CURSOR_BLOCKED = ("no", "notallowed", "circle")
CURSOR_BUSY = "watch"
CURSOR_HIDDEN = "none"

# Brush diameter the pencil and the eraser start with, and its range, in
# image pixels.
# 鉛筆と消しゴムのブラシの直径の初期値と、その範囲（画像の画素）。
DEFAULT_BRUSH_PX = 5
BRUSH_RANGE_PX = (1, 99)

# Delay after the last change of the skeleton before its fibers are traced
# again, so a series of eraser strokes is followed by one tracing.
# スケルトンの最後の変更から、繊維を追跡し直すまでの待ち時間。消しゴムを続けて
# 使ったとき、追跡を 1 回で済ませるためのもの。
RETRACE_DELAY_MS = 600

# The stack a bundle opens with, topmost first: key, kind, color, shown,
# opacity. A height image is drawn with `HEIGHT_COLORMAP`, and its color here
# is only the swatch of its layer row; a mask is drawn in its color where it
# is set and left transparent elsewhere, so it never hides the layers below.
# The kinks are cyan, as in GUI04, which stands out against the warm colors
# the fibers take in the height image; the background-correction mask is a blue violet, apart
# from the cyan of the kinks, the magenta of the skeleton and the blue of the
# centerline, so no two layers share a color.
# バンドルを開いたときの重なり（上から順）。キー、種類、色、表示するか、不透明度。
# 高さ画像は `HEIGHT_COLORMAP` で描き、ここでの色はレイヤーの行の色見本にだけ使う。
# マスクは、立っている画素をその色で描き、それ以外は透明にするので、下のレイヤーを
# 隠さない。キンクは GUI04 と同じシアンで、高さ画像で繊維が取る暖色の上で目立つ。
# 背景補正マスクは青紫で、キンクのシアン、細線化画像のマゼンタ、中心線の青のどれとも
# 異なり、2 つのレイヤーが同じ色を持たない。
DEFAULT_STACK = (
    (LAYER_KINKS, KIND_POINTS, "#00FFFF", True, 1.0),
    (LAYER_CENTERLINE, KIND_LINES, "#3D7BFF", True, 1.0),
    (LAYER_SKELETON, KIND_MASK, "#EE66FF", True, 1.0),
    (LAYER_BINARIZED, KIND_MASK, "#44DD66", False, 0.45),
    (LAYER_FIBER_MASK, KIND_MASK, "#8F4FFF", False, 0.45),
    (LAYER_CALIBRATED, KIND_HEIGHT, "#FF9933", True, 1.0),
    (LAYER_RAW, KIND_HEIGHT, "#FF9933", False, 1.0),
)

# Colormap of the height images: the one GUI03, GUI04 and GUI05 draw heights
# with, over the same automatic range (`ui_tools.compute_auto_vrange`), so a
# bundle looks alike in every window. It is applied as a table of 256 colors
# to the levels `height_to_levels` gives.
# 高さ画像のカラーマップ。GUI03・GUI04・GUI05 が高さを描くものと同じで、自動で
# 決める範囲（`ui_tools.compute_auto_vrange`）も同じなので、同じバンドルはどの
# ウィンドウでも同じように見える。`height_to_levels` が与える濃淡に、256 色の表として
# 当てる。
HEIGHT_COLORMAP = "afmhot"
HEIGHT_LUT = np.ascontiguousarray(
    matplotlib.colormaps[HEIGHT_COLORMAP](np.linspace(0.0, 1.0, 256))[:, :3].T,
    dtype=np.float32)

# ===== Display constants =====
FIGURE_FACE_COLOR = "#303030"
CENTERLINE_WIDTH_PT = 1.2
KINK_MARKER_PT = 6.0
SELECTED_ROW_COLOR = "#cfe6ff"
# Text color of the mark on a layer that was not computed again after what
# it is computed from changed.
# 計算の元になるものが変わってから計算し直していないレイヤーに付ける印の文字色。
STALE_COLOR = "#b45f06"
# The two arm ends of the chosen kink and the lines from the kink to them,
# in the color of the kinks: they belong to the kink and set its angle.
# 選んだキンクの 2 つの腕の端と、キンクからそこまでの線。キンクと同じ色にする。
# 腕はキンクに属し、その角度を決めるものだからである。
ARM_COLOR = "#00FFFF"
ARM_END_MARKER_PT = 7.0
ARM_LINE_WIDTH_PT = 1.6
# One wheel notch scales the view by this factor about the pointer.
# ホイール 1 目盛りで、ポインタの位置を中心に表示をこの倍率だけ拡大・縮小する。
WHEEL_ZOOM_FACTOR = 1.25
# A click with the zoom tool scales the view about the pointer by this factor,
# in with the left button and out with the right one. A press released within
# `CLICK_TOLERANCE_PX` screen pixels of where it began is a click; a longer
# drag draws a rectangle (left) or moves the view (right).
# ズームのツールでクリックすると、ポインタの位置を中心に表示をこの倍率だけ拡大
# （左ボタン）・縮小（右ボタン）する。押した位置から `CLICK_TOLERANCE_PX` 画面
# ピクセル以内で離せばクリックとみなす。それより長いドラッグは、矩形を描く（左）か、
# 表示を動かす（右）。
ZOOM_CLICK_FACTOR = 2.0
CLICK_TOLERANCE_PX = 4.0
# The brush footprint is outlined white over a wider black line, so it stays
# visible over any color, with a small crosshair at the pointer that stays
# visible when the footprint is drawn smaller than a few screen pixels.
# ブラシが塗る範囲は、太い黒の線の上に白の線で縁取る。どの色の上でも見えるように
# するためである。ポインタの位置には小さな十字を描く。塗る範囲が数画面ピクセル
# より小さく描かれても、位置が見えるようにするためである。
BRUSH_OUTLINE_PT = (2.6, 1.0)
BRUSH_CROSS_PX = (3.0, 8.0)
# Delay before a requested redraw runs, so a dragged opacity slider redraws
# once per pause instead of once per pixel moved.
# 再描画の要求から実行までの待ち時間。不透明度のスライダーをドラッグしたとき、
# 動かした画素ごとではなく、止まるたびに 1 回だけ描き直すためのもの。
RENDER_DELAY_MS = 15
LAYER_PANE_WIDTH = 250
# Largest side of the overview of the whole image in the layer pane, and the
# outline of the part of the image the view shows on it.
# レイヤー欄にある画像全体の縮小図の長いほうの辺と、その上に描く、表示中の部分の枠。
MINIMAP_SIZE_PX = 220
MINIMAP_FRAME_COLORS = ("black", "white")
MINIMAP_FRAME_WIDTHS = (3, 1)
# How far from the pointer, in screen pixels, a click still reaches a fiber
# pixel or a mark, and the least that distance is in image pixels, so a click
# still reaches the pixel under it when the image is drawn very large.
# クリックが繊維の画素や印に届く、ポインタからの距離（画面のピクセル）と、その距離の
# 画像の画素での下限。画像を非常に大きく描いたときも、クリックがその下の画素に
# 届くようにするためのもの。
PICK_RADIUS_SCREEN_PX = 10.0
PICK_RADIUS_MIN_IMAGE_PX = 1.5


@dataclass
class Layer:
    """
    One layer of the stack and how it is drawn.
    重なりの中の 1 枚のレイヤーと、その描き方。

    Attributes
    ----------
    key
        One of the ``LAYER_*`` keys.
        ``LAYER_*`` キーのいずれか。
    kind
        One of the ``KIND_*`` keys.
        ``KIND_*`` キーのいずれか。
    color
        RGB in 0..1 a mask, the lines or the points are drawn in.
        マスク・線・点を描く色（0〜1 の RGB）。
    visible
        Whether the layer is drawn.
        レイヤーを描くかどうか。
    opacity
        Opacity from 0 (transparent) to 1 (opaque).
        不透明度。0（透明）から 1（不透明）。
    data
        What is drawn: display levels in 0..1 for a height layer, a boolean
        array for a mask, a list of ``(N, 2)`` vertex arrays for lines, and a
        ``{"kinks": (x, y), "unjudged": (x, y)}`` dictionary for points.
        描く内容。高さのレイヤーは 0〜1 の表示の濃淡、マスクは真偽値の配列、線は
        ``(N, 2)`` の頂点配列のリスト、点は
        ``{"kinks": (x, y), "unjudged": (x, y)}`` の辞書。
    """

    key: str
    kind: str
    color: Tuple[float, float, float]
    visible: bool
    opacity: float
    data: Any = None

    @property
    def is_raster(self) -> bool:
        """
        Whether the layer is an image composited with its raster neighbours.
        隣り合う画像のレイヤーと合成して描く画像かどうか。
        """
        return self.kind in (KIND_HEIGHT, KIND_MASK)


def layer_label(key: str) -> str:
    """
    Return the translated name of a layer.
    レイヤーの翻訳済みの名前を返す。
    """
    labels = {
        LAYER_RAW: _("元データ"),
        LAYER_CALIBRATED: _("背景補正画像"),
        LAYER_FIBER_MASK: _("背景補正マスク"),
        LAYER_BINARIZED: _("二値化画像"),
        LAYER_SKELETON: _("細線化画像"),
        LAYER_CENTERLINE: _("中心線"),
        LAYER_KINKS: _("キンク"),
    }
    return labels.get(key, key)


def height_to_levels(image: np.ndarray, mask: Optional[np.ndarray] = None) -> np.ndarray:
    """
    Scale a height image to display levels over its automatic display range.
    高さ画像を、自動で決めた表示範囲にわたる表示の濃淡へ変換する。

    Parameters
    ----------
    image
        Heights in nanometers.
        高さ（nm）。
    mask
        Skeleton of the same shape, which `ui_tools.compute_auto_vrange` reads
        the upper bound of the range from.
        同じ形状のスケルトン。`ui_tools.compute_auto_vrange` が範囲の上限を読む。

    Returns
    -------
    numpy.ndarray
        ``float32`` levels in 0..1, which `composite_rasters` colors with
        `HEIGHT_LUT`; a non-finite height becomes 0.
        0〜1 の ``float32`` の濃淡。`composite_rasters` が `HEIGHT_LUT` で色を
        付ける。有限でない高さは 0 になる。
    """
    heights = np.asarray(image, dtype=np.float64)
    vmin, vmax = compute_auto_vrange(heights, mask)
    span = float(vmax) - float(vmin)
    if not np.isfinite(span) or span <= 0:
        span = 1.0
    levels = (heights - float(vmin)) / span
    return np.clip(np.nan_to_num(levels, nan=0.0, posinf=1.0, neginf=0.0),
                   0.0, 1.0).astype(np.float32)


def composite_rasters(
    rasters: Sequence[Layer], shape: Tuple[int, int],
    region: Optional[Tuple[int, int, int, int]] = None,
) -> np.ndarray:
    """
    Composite image layers into one RGBA image.
    画像のレイヤーを 1 枚の RGBA 画像へ合成する。

    Parameters
    ----------
    rasters
        Height and mask layers from the lowest up; each is drawn over the
        result so far with its `Layer.opacity`.
        高さとマスクのレイヤー。下から順。それぞれを、そこまでの結果の上へ
        `Layer.opacity` で重ねる。
    shape
        ``(rows, columns)`` of every layer.
        すべてのレイヤーの ``(行数, 列数)``。
    region
        ``(row_start, row_stop, column_start, column_stop)`` to composite
        only that part of the layers; the result then has the region's shape.
        A brush stroke changes a few pixels, and compositing them alone keeps
        painting from lagging behind the pointer.
        レイヤーのその部分だけを合成する場合の
        ``(row_start, row_stop, column_start, column_stop)``。結果の形状は、その
        領域の形状になる。ブラシのストロークが変えるのは数画素なので、そこだけを
        合成すれば、塗る操作がポインタに遅れない。

    Returns
    -------
    numpy.ndarray
        ``uint8`` array of shape ``(rows, columns, 4)`` with straight (not
        premultiplied) alpha. A pixel no layer covers is fully transparent,
        so whatever is drawn below the image shows through it.
        形状 ``(行数, 列数, 4)`` の ``uint8`` 配列。アルファは乗算済みではない。
        どのレイヤーも覆わない画素は完全に透明で、画像の下に描いたものが透ける。
    """
    window: Tuple[slice, slice] = (slice(None), slice(None))
    rows, columns = int(shape[0]), int(shape[1])
    if region is not None:
        window = (slice(region[0], region[1]), slice(region[2], region[3]))
        rows, columns = region[1] - region[0], region[3] - region[2]
    # Accumulated with premultiplied color, which makes "over" a plain blend.
    # `covered` is False until a layer covers every pixel; from then on the
    # result is opaque everywhere and its alpha need not be tracked.
    # 色は乗算済みで累積する。こうすると「上に重ねる」が単純な混合になる。
    # `covered` は、あるレイヤーが全画素を覆うまで False。それ以降は結果がどこも
    # 不透明なので、アルファを追う必要が無い。
    #
    # The three color planes are kept as separate 2D arrays: an operation
    # broadcast over a trailing axis of length 3 runs several times slower
    # than the same operation on three contiguous planes.
    # 3 つの色の面は、別々の 2 次元配列として持つ。長さ 3 の末尾の軸へ
    # ブロードキャストする演算は、連続した 3 枚の面に対する同じ演算より数倍遅い。
    planes = [np.zeros((rows, columns), dtype=np.float32) for _ in range(3)]
    out_alpha = np.zeros((rows, columns), dtype=np.float32)
    covered = False
    for layer in rasters:
        alpha = float(min(max(layer.opacity, 0.0), 1.0))
        if alpha <= 0.0 or layer.data is None:
            continue
        if layer.kind == KIND_HEIGHT:
            # The levels index the colormap's table; the nearest of its 256
            # colors is taken.
            # 濃淡でカラーマップの表を引く。256 色のうち最も近い色を取る。
            levels = np.asarray(layer.data[window], dtype=np.float32)
            index = np.clip(levels * np.float32(255.0) + np.float32(0.5),
                            0.0, 255.0).astype(np.intp)
            colors = [table[index] for table in HEIGHT_LUT]
            if alpha >= 1.0:
                for plane, color in zip(planes, colors):
                    plane[...] = color
                covered = True
                continue
            for plane, color in zip(planes, colors):
                plane *= np.float32(1.0 - alpha)
                color *= np.float32(alpha)
                plane += color
            if not covered:
                out_alpha *= np.float32(1.0 - alpha)
                out_alpha += np.float32(alpha)
        else:
            weight = np.asarray(layer.data[window], dtype=np.float32) * np.float32(alpha)
            keep = np.float32(1.0) - weight
            for plane, channel in zip(planes, layer.color):
                plane *= keep
                plane += weight * np.float32(channel)
            if not covered:
                out_alpha *= keep
                out_alpha += weight
    rgba = np.empty((rows, columns, 4), dtype=np.uint8)
    if covered:
        rgba[..., 3] = 255
    else:
        for plane in planes:
            np.divide(plane, out_alpha, out=plane, where=out_alpha > 0.0)
        rgba[..., 3] = np.clip(out_alpha * 255.0 + 0.5, 0.0, 255.0)
    for index, plane in enumerate(planes):
        plane *= 255.0
        plane += 0.5
        np.clip(plane, 0.0, 255.0, out=plane)
        rgba[..., index] = plane
    return rgba


def _columns(pixels: Sequence[Tuple[int, int]]) -> Tuple[np.ndarray, np.ndarray]:
    """
    Split ``(x, y)`` pixels into an x array and a y array.
    ``(x, y)`` の画素の並びを、x の配列と y の配列に分ける。
    """
    array = np.array(pixels, dtype=np.int64).reshape(-1, 2)
    return array[:, 0], array[:, 1]


def kink_layer_data(
    editor: KinkEditor,
    moving_from: Optional[Tuple[int, int]] = None,
    moving_to: Optional[Tuple[int, int]] = None,
) -> Dict[str, Tuple[np.ndarray, np.ndarray]]:
    """
    Return what the kink layer draws for the marks of an editor.
    エディタの印について、キンクのレイヤーが描く内容を返す。

    Parameters
    ----------
    editor
        The kinks being edited.
        編集中のキンク。
    moving_from, moving_to
        While a kink is dragged, its pixel and the pixel under the pointer;
        the kink is drawn at the latter.
        キンクをドラッグしている間の、その画素とポインタの下の画素。キンクは後者に
        描く。

    Returns
    -------
    dict
        ``{"kinks": (x, y), "unjudged": (x, y)}`` as `Layer.data` holds it.
        `Layer.data` が持つ形の ``{"kinks": (x, y), "unjudged": (x, y)}``。
    """
    kinks = editor.kink_pixels()
    if moving_from is not None and moving_to is not None:
        kinks = [moving_to if pixel == moving_from else pixel for pixel in kinks]
    return {"kinks": _columns(kinks), "unjudged": _columns(editor.unjudged_pixels())}


def build_layers(session: EditSession) -> List[Layer]:
    """
    Build the layer stack of an opened bundle, topmost first.
    開いたバンドルのレイヤーの重なりを作る（上から順）。

    Parameters
    ----------
    session
        The opened bundle.
        開いたバンドル。

    Returns
    -------
    list of Layer
        `DEFAULT_STACK` without the layers the session has no data for: the
        raw image and the background-correction mask when no raw image was found, the ridge
        mask alone for a background method that uses none.
        `DEFAULT_STACK` から、セッションにデータの無いレイヤーを除いたもの。生の
        画像が見つからなければ生の画像と背景補正マスクを、マスクを使わない背景補正の
        方式では背景補正マスクだけを除く。
    """
    arrays = session.arrays
    skeleton = np.asarray(arrays["skeletonized"]).astype(bool)
    kinks = np.asarray(arrays["kp"])
    unjudged = np.asarray(arrays.get("up", np.zeros((2, 0), dtype=np.int64)))
    data: Dict[str, Any] = {
        LAYER_CALIBRATED: height_to_levels(arrays["calibrated"], skeleton),
        LAYER_BINARIZED: np.asarray(arrays["binarized"]).astype(bool),
        LAYER_SKELETON: skeleton,
        LAYER_CENTERLINE: [
            np.column_stack([x, y]) for x, y in session.centerlines if len(x) >= 2
        ],
        LAYER_KINKS: {
            "kinks": (kinks[0], kinks[1]),
            "unjudged": (unjudged[0], unjudged[1]),
        },
    }
    if session.raw_aligned is not None:
        data[LAYER_RAW] = height_to_levels(session.raw_aligned, skeleton)
    if session.fiber_mask is not None:
        data[LAYER_FIBER_MASK] = np.asarray(session.fiber_mask).astype(bool)
    return [
        Layer(key, kind, to_rgb(color), visible, opacity, data[key])
        for key, kind, color, visible, opacity in DEFAULT_STACK
        if key in data
    ]


def brush_footprint(
    x: float, y: float, diameter: float, shape: Tuple[int, int],
) -> Optional[Tuple[int, int, np.ndarray]]:
    """
    Return the pixels one dab of the brush paints at a pointer position.
    ポインタの位置でブラシを 1 回置いたときに塗られる画素を返す。

    Parameters
    ----------
    x, y
        Pointer position in image pixels.
        ポインタの位置（画像の画素単位）。
    diameter
        Brush diameter in pixels.
        ブラシの直径（画素）。
    shape
        ``(rows, columns)`` of the image; pixels outside it are not painted.
        画像の ``(行数, 列数)``。その外の画素は塗られない。

    Returns
    -------
    tuple or None
        ``(row_start, column_start, hit)``, where ``hit`` is a boolean window
        whose top-left pixel is ``(row_start, column_start)``; ``None`` when
        the brush lies wholly outside the image.
        ``(row_start, column_start, hit)``。``hit`` は真偽値の窓で、その左上の
        画素が ``(row_start, column_start)``。ブラシが画像の外にあれば ``None``。

    Notes
    -----
    The rule is that of `bundle_edit.BundleEditor.paint` for a segment whose
    two ends coincide: a pixel is painted when its center lies within half the
    diameter of the pointer, and the pixel the pointer is in always is. The
    outline drawn from it therefore shows exactly the pixels a click changes.
    規則は、両端が一致する線分に対する `bundle_edit.BundleEditor.paint` と同じで
    ある。中心がポインタから直径の半分以内にある画素を塗り、ポインタのある画素は
    必ず塗る。そのため、これから描く輪郭は、クリックで変わる画素をそのまま示す。
    """
    rows, columns = int(shape[0]), int(shape[1])
    radius = max(float(diameter), 1.0) / 2.0
    row_start = max(int(np.floor(y - radius)), 0)
    row_stop = min(int(np.ceil(y + radius)) + 1, rows)
    column_start = max(int(np.floor(x - radius)), 0)
    column_stop = min(int(np.ceil(x + radius)) + 1, columns)
    if row_start >= row_stop or column_start >= column_stop:
        return None
    yy, xx = np.mgrid[row_start:row_stop, column_start:column_stop].astype(np.float64)
    hit = (xx - x) ** 2 + (yy - y) ** 2 <= radius ** 2
    hit |= (xx == round(x)) & (yy == round(y))
    if not hit.any():
        return None
    return row_start, column_start, hit


def snap_brush_center(x: float, y: float, diameter: float) -> Tuple[float, float]:
    """
    Move a pointer position onto the pixel grid, where the brush is centered.
    ポインタの位置を、ブラシの中心を置く画素の格子の上へ動かす。

    Parameters
    ----------
    x, y
        Pointer position in image pixels; pixel centers sit at integers.
        ポインタの位置（画像の画素単位）。画素の中心は整数の位置にある。
    diameter
        Brush diameter in whole pixels.
        ブラシの直径（整数の画素）。

    Returns
    -------
    tuple
        ``(x, y)`` of the brush center: the center of the nearest pixel for an
        odd diameter, the nearest pixel corner for an even one.
        ブラシの中心の ``(x, y)``。直径が奇数なら最も近い画素の中心、偶数なら最も
        近い画素の角。

    Notes
    -----
    Centered so, a brush of one diameter always covers the same, symmetric
    set of pixels and moves one pixel at a time, as GIMP's pencil does: a
    mask is corrected pixel by pixel, and which pixels a click changes must
    not depend on where inside a pixel the pointer happens to be. An even
    brush is centered on a corner because centered on a pixel it would cover
    the pixels of the next odd diameter.
    このように中心を置くと、同じ直径のブラシは常に同じ、対称な画素の集まりを覆い、
    1 画素ずつ動く。GIMP の鉛筆と同じである。マスクは画素単位で直すものであり、
    クリックでどの画素が変わるかが、ポインタが画素の中のどこにあるかで変わっては
    ならない。偶数のブラシを角に置くのは、画素の中心に置くと、次の奇数の直径の
    画素を覆ってしまうためである。
    """
    if int(round(diameter)) % 2:
        return float(np.floor(x + 0.5)), float(np.floor(y + 0.5))
    return float(np.floor(x)) + 0.5, float(np.floor(y)) + 0.5


def footprint_outline(row_start: int, column_start: int,
                      hit: np.ndarray) -> np.ndarray:
    """
    Return the boundary of a set of pixels as line segments in image coordinates.
    画素の集まりの境界を、画像座標の線分として返す。

    Parameters
    ----------
    row_start, column_start
        Pixel of the top-left corner of ``hit``.
        ``hit`` の左上の画素。
    hit
        Boolean window of the pixels.
        画素を表す真偽値の窓。

    Returns
    -------
    numpy.ndarray
        Shape ``(n, 2, 2)``: each segment's two ``(x, y)`` ends, along the
        pixel edges that separate a pixel of the set from one outside it
        (pixel centers sit at integer coordinates).
        形状 ``(n, 2, 2)``。各線分の 2 つの端の ``(x, y)``。集まりの画素と、その外の
        画素とを分ける画素の辺に沿う（画素の中心は整数の座標にある）。
    """
    padded = np.pad(np.asarray(hit, dtype=bool), 1)
    segments = []
    # A vertical edge lies between two horizontally adjacent pixels that differ,
    # a horizontal edge between two vertically adjacent ones.
    # 縦の辺は横に隣り合って値の異なる 2 画素の間に、横の辺は縦に隣り合う 2 画素の
    # 間にある。
    rows, columns = np.nonzero(padded[:, 1:] != padded[:, :-1])
    for row, column in zip(rows.tolist(), columns.tolist()):
        x = column_start + column - 0.5
        y = row_start + row - 1
        segments.append(((x, y - 0.5), (x, y + 0.5)))
    rows, columns = np.nonzero(padded[1:, :] != padded[:-1, :])
    for row, column in zip(rows.tolist(), columns.tolist()):
        y = row_start + row - 0.5
        x = column_start + column - 1
        segments.append(((x - 0.5, y), (x + 0.5, y)))
    return np.asarray(segments, dtype=np.float64).reshape(-1, 2, 2)


def layer_row_note() -> str:
    """
    Return how a layer row is used, shown as the tooltip of its name.
    レイヤーの行の使い方を返す。行の名前のツールチップとして表示する。

    Built when called, so it follows the language in use.
    呼び出し時に作るので、使用中の言語に従う。
    """
    return _(
        "名前をクリックすると、編集するレイヤーを選べます"
        "（編集できるのは、キンク・細線化画像・二値化画像・背景補正マスクです）。"
        "ドラッグすると重ね順が変わります。"
        "「古い」と付いたレイヤーは、元になるレイヤーが変わったあと"
        "計算し直していません。")


def describe_change(kind: str, subject: str) -> str:
    """
    Name an undoable change of the editor for the user.
    エディタの、元に戻せる変更を、利用者向けに名指す。

    Parameters
    ----------
    kind
        One of the ``bundle_edit.CHANGE_*`` keys.
        ``bundle_edit.CHANGE_*`` のキーのいずれか。
    subject
        The painted mask, or the stage run or set; empty for a kink.
        塗ったマスク、または実行・設定した段。キンクでは空。

    Returns
    -------
    str
        The translated name, or ``kind`` itself for a key it does not know.
        翻訳した名前。知らないキーには ``kind`` をそのまま返す。
    """
    if kind == CHANGE_PAINT:
        return _("{layer} に画素を加えたこと").format(layer=layer_label(subject))
    if kind == CHANGE_ERASE:
        return _("{layer} から画素を除いたこと").format(layer=layer_label(subject))
    if kind == CHANGE_SETTINGS:
        return _("{stage} の設定の変更").format(stage=stage_label(subject))
    if kind == CHANGE_STAGE:
        return _("{stage} の再実行").format(stage=stage_label(subject))
    names = {
        CHANGE_KINK_ADD: _("キンクの追加"),
        CHANGE_KINK_REMOVE: _("キンクの消去"),
        CHANGE_KINK_MOVE: _("キンクの移動"),
        CHANGE_KINK_ARM: _("キンクの角度の設定"),
    }
    return names.get(kind, kind)


def rerun_confirmation(stage: str, edited: bool) -> str:
    """
    Return the question asked before a stage without a dialog is run again.
    ダイアログを持たない段を再実行する前に尋ねる文を返す。

    Parameters
    ----------
    stage
        `STAGE_SKELETONIZE` or `STAGE_KINKS`.
        `STAGE_SKELETONIZE` または `STAGE_KINKS`。
    edited
        Whether the result the stage replaces was changed by hand.
        段が置き換える結果が、手で変更されているかどうか。

    Returns
    -------
    str
        What the run replaces, whether hand changes are lost, which layers
        become stale, and that an undo brings the earlier state back.
        実行が何を置き換えるか、手の変更が失われるか、どのレイヤーが古くなるか、
        元に戻すで以前の状態に戻せること。
    """
    result = STAGE_RESULT[stage]
    lines = [_("{stage} を実行すると、{layer} を計算し直して置き換えます。").format(
        stage=stage_label(stage), layer=layer_label(result))]
    if edited:
        lines.append(_("手で変更した {layer} の内容は失われます。").format(
            layer=layer_label(result)))
    else:
        lines.append(_("{layer} に、手で変更した箇所はありません。").format(
            layer=layer_label(result)))
    for later in DOWNSTREAM[result]:
        lines.append(_("{layer} は「古い」になります。").format(layer=layer_label(later)))
    lines.append(_("「元に戻す」で、実行する前の状態に戻せます。"))
    lines.append(_("実行しますか？"))
    return "\n".join(lines)


def drop_slot(row_centers: Sequence[float], y: float) -> int:
    """
    Return the gap between layer rows a pointer height falls into.
    ポインタの高さが、レイヤーの行のどのすき間に当たるかを返す。

    Parameters
    ----------
    row_centers
        Vertical center of each row, top row first.
        各行の縦方向の中心。上の行から順。
    y
        Pointer height in the same coordinates.
        同じ座標でのポインタの高さ。

    Returns
    -------
    int
        Number of rows whose center lies above `y`: 0 is the gap above the
        first row, ``len(row_centers)`` the gap below the last.
        中心が `y` より上にある行の数。0 は最初の行の上のすき間、
        ``len(row_centers)`` は最後の行の下のすき間。
    """
    return sum(1 for center in row_centers if center < y)


def session_messages(session: EditSession) -> Tuple[List[str], List[str]]:
    """
    Describe what an opened bundle provides and what it lacks.
    開いたバンドルが何を持ち、何を持たないかを文章にする。

    Parameters
    ----------
    session
        The opened bundle.
        開いたバンドル。

    Returns
    -------
    tuple of list
        ``(notes, warnings)``: lines for the log, and lines the user has to
        see before reading the layers — a missing raw image, settings that
        cannot be used, a background-correction mask that is not the analysis's own.
        ``(notes, warnings)``。ログに書く行と、レイヤーを読む前に利用者が見る
        べき行（生の画像が無い、設定が使えない、背景補正マスクが解析時のものでない）。
    """
    notes: List[str] = []
    warnings: List[str] = []
    if not session.editable:
        notes.append(_(
            "このバンドルは形式 {version} のため、表示だけできます。編集して保存する"
            "には、Image Preprocessor で解析し直した形式 {current} のバンドルを"
            "開いてください。"
        ).format(version=session.format_version or "?", current=BUNDLE_FORMAT_VERSION))
    edits = session.meta.get(MANUAL_EDIT_KEY) or []
    if edits:
        notes.append(_(
            "このバンドルは手で編集されたものです（保存 {n} 回）。"
        ).format(n=len(edits)))

    raw = session.raw
    if raw.height is not None:
        if raw.source == RAW_FROM_BUNDLE:
            notes.append(_("元データ: バンドル内の {key}").format(key="original"))
        else:
            notes.append(_("元データ: {name}（バンドルと同じフォルダ）").format(
                name=raw.detail))
    else:
        reasons = {
            RAW_MISSING_NOT_RECORDED: _(
                "バンドルに元データのファイル名が記録されていません。"),
            RAW_MISSING_NOT_FOUND: _(
                "元データ {name} が、バンドルと同じフォルダにありません。"),
            RAW_MISSING_CHANGED: _(
                "バンドルと同じフォルダの {name} は、解析時の元データと内容が異なります。"),
            RAW_MISSING_UNREADABLE: _("元データを読み込めませんでした: {name}"),
            RAW_MISSING_SHAPE: _(
                "元データ {name} の大きさが、バンドルの画像と合いません。"),
        }
        reason = reasons.get(raw.problem or "", "").format(name=raw.detail)
        # An edited bundle stores its background-correction mask, which is then shown without
        # the raw image.
        # 編集したバンドルは背景補正マスクを保存しており、その場合は生の画像が
        # 無くても表示できる。
        consequence = (
            _("元データと背景補正マスクは表示できません。")
            if session.fiber_mask is None else
            _("元データは表示できず、背景補正の再実行もできません。"))
        warnings.append(reason + "\n" + consequence)
        return notes, warnings

    if session.params is None:
        warnings.append(_(
            "バンドルの解析条件を使えないため、背景補正マスクは表示できません: {reason}"
        ).format(reason=session.params_problem))
        return notes, warnings

    method = session.params.bg_method
    background = session.background
    stale_when_saved = set((edits[-1].get("stale_layers") or ()) if edits else ())
    if background is not None and not background.reproduces:
        if LAYER_CALIBRATED in stale_when_saved:
            # Saved with its heights marked stale: they are known not to
            # follow from the mask and the settings the bundle stores.
            # 高さが古いと記録して保存されたバンドルである。その高さが、バンドルの
            # 保存するマスクと設定から導かれたものでないことは、分かっている。
            notes.append(_(
                "背景補正画像は、保存時に「古い」と記録されています。保存されている"
                "背景補正マスクと設定から計算し直したものではありません。"))
        elif background.max_difference_nm is None:
            warnings.append(_(
                "記録された解析条件で背景補正をやり直しましたが、保存されている"
                "背景補正画像と大きさが一致しません。"))
        elif method in MASK_BG_METHODS:
            warnings.append(_(
                "記録された解析条件で背景補正をやり直しましたが、保存されている"
                "背景補正画像と一致しません（最大の差 {difference} {unit}）。"
                "表示する背景補正マスクは、解析時のものと異なる可能性があります。"
            ).format(difference=f"{background.max_difference_nm:.3g}", unit="nm"))
        else:
            warnings.append(_(
                "記録された解析条件で背景補正をやり直しましたが、保存されている"
                "背景補正画像と一致しません（最大の差 {difference} {unit}）。"
            ).format(difference=f"{background.max_difference_nm:.3g}", unit="nm"))
    if method not in MASK_BG_METHODS:
        notes.append(_(
            "背景補正の方式が {method} のため、背景補正マスクはありません。"
        ).format(method=method))
    return notes, warnings


def stage_label(stage: str) -> str:
    """
    Return the translated name of a stage that can be run again.
    再実行できる段の、翻訳済みの名前を返す。
    """
    labels = {
        STAGE_MASK: _("背景補正マスクの検出"),
        STAGE_BACKGROUND: _("背景補正"),
        STAGE_BINARIZE: _("二値化"),
        STAGE_SKELETONIZE: _("細線化"),
        STAGE_KINKS: _("キンク検出"),
    }
    return labels.get(stage, stage)


def stage_fields(stage: str) -> List[Tuple[str, str, Tuple[str, ...]]]:
    """
    Return the settings a stage's dialog offers.
    ある段の設定ダイアログに並べる設定を返す。

    Parameters
    ----------
    stage
        `STAGE_MASK`, `STAGE_BACKGROUND` or `STAGE_BINARIZE`.
        `STAGE_MASK`、`STAGE_BACKGROUND`、`STAGE_BINARIZE` のいずれか。

    Returns
    -------
    list of tuple
        ``(field, description, choices)`` per setting: the `ProcParams` field
        name, its translated description, and the values to choose from for a
        field that takes one of a few (empty otherwise).
        設定ごとの ``(field, description, choices)``。`ProcParams` のフィールド名、
        翻訳済みの説明、いくつかの値から 1 つを取るフィールドの選択肢（そうで
        なければ空）。

    Notes
    -----
    The settings of the background stage are split between two dialogs by
    what they act on. Those that detect the background-correction mask belong to detecting
    the mask: the background stage run again here uses the current background-correction mask
    in place of the one they would detect
    (`bg_calibrator.BGCalibrator.calibrate_with_mask`), so they change nothing
    there. The background stage offers the rest.
    背景補正の段の設定は、何に働くかで 2 つのダイアログに分ける。背景補正マスクを検出
    する設定は、マスクの検出に属する。ここで再実行する背景補正は、それらが検出する
    はずのマスクの代わりに現在の背景補正マスクを使う
    （`bg_calibrator.BGCalibrator.calibrate_with_mask`）ので、そこでは何も変えない
    ためである。背景補正の段には残りを並べる。

    The descriptions are the ones GUI01's settings dialog shows for the same
    fields, word for word, so both windows explain a setting alike and the
    translations are shared. They are built when called, so they follow the
    language in use.
    説明は、GUI01 の設定ダイアログが同じフィールドに表示するものと一字一句同じに
    してある。2 つのウィンドウが同じ設定を同じように説明し、翻訳も共有するためで
    ある。呼び出し時に作るので、使用中の言語に従う。
    """
    if stage == STAGE_MASK:
        return [
            ("threshold_factor",
             _("[trendfill, spline1d時] 背景範囲（中心±sigma*係数）を決める係数"), ()),
            ("fiber_detect_factor",
             _("[trendfill, spline1d時] [1,0,-1]の急変を繊維として除外する距離しきい値") + " (px)", ()),
            ("noise_detect_factor",
             _("[trendfill, spline1d時] [1,-1]の急変が一定以上離れている場合に構造とみなすしきい値") + " (px)", ()),
            ("mask_dilation",
             _("[trendfill, spline1d時] 繊維マスクを膨張させる画素数（0でdilationなし）"), ()),
            ("min_mask_component_area",
             _("[trendfill, spline1d時] dilation前にマスクから除外する連結成分の最小面積") + " (px^2)。"
             + _("1でフィルタ無効"), ()),
        ]
    if stage == STAGE_BACKGROUND:
        return [
            ("bg_method", _("背景補正の方式"), ("trendfill", "tophat", "spline1d")),
            ("tophat_se_size",
             _("[tophat時のみ] 構造要素直径") + " (px)。"
             + _("最大ファイバー幅の2〜3倍。奇数(偶数は+1)"), ()),
            ("spline1d_axis",
             _("[spline1d時のみ] 補間の向き。'x'=各行を横に補間し、画像の行が走査ラインのときは走査ラインごとの上下のずれ(横縞)も除去。'y'=各列を縦に補間し、横縞は除去しない"),
             ("x", "y")),
            ("spline1d_degree",
             _("[spline1d時のみ] 行/列スプライン order。実用範囲1〜3 (2=旧pandas互換)。1 はスプラインを使わず、穴の両側の背景点を直線で結んで埋める。点数不足の行は線形に自動フォールバック"), ()),
            ("savgol_window",
             _("[trendfill, spline1d時] Savitzky-Golayフィルタの窓幅（平滑化範囲）。spline1d ではライン端に保持する水準の平均本数も兼ねる") + " (px)", ()),
            ("savgol_polyorder",
             _("[trendfill, spline1d時] Savitzky-Golayフィルタの多項式次数"), ()),
            ("apply_median", _("中央値フィルタを最後にかける（点ノイズに強い）"), ()),
        ]
    return [
        ("wsize_localbin", _("局所しきい値の計算に使う窓サイズ") + " (px)", ()),
        ("global_threshold", _("全体一律の2値化しきい値") + " (nm)", ()),
        ("area_min", _("小さい連結成分を消す面積しきい値") + " (px^2)", ()),
        ("area_min_connecting", _("つながり成分を除くときの面積しきい値") + " (px^2)", ()),
        ("apply_no_connecting", _("つながり除去を実行するかどうか"), ()),
        ("h_length", _("線分検出で線分とみなす最小長さ") + " (px)", ()),
        ("h_sratio", _("線っぽさ") + " (s_ratio) " + _("のしきい値"), ()),
        ("low_threshold", _("高さが低い成分を消すしきい値") + " (nm)", ()),
        ("ridge_recovery",
         _("しきい値で拾えなかった繊維をリッジフィルタで検出して追加する。"
           "1画像あたり数秒〜30秒遅くなる"), ()),
        ("ridge_min_length_nm",
         _("[ridge_recovery時] 追加するセグメントの最小長") + " (nm)", ()),
        ("ridge_min_width_nm",
         _("[ridge_recovery時] リッジフィルタが探索する繊維半幅の下限") + " (nm)", ()),
        ("ridge_max_width_nm",
         _("[ridge_recovery時] リッジフィルタが探索する繊維半幅の上限") + " (nm)", ()),
    ]


class App(tk.Tk, LogMixin):
    """
    Window showing one bundle as a stack of layers and editing its results.
    1 つのバンドルをレイヤーの重なりとして表示し、その結果を編集するウィンドウ。

    Attributes
    ----------
    session
        The opened bundle, or ``None`` before one is opened.
        開いたバンドル。開く前は ``None``。
    layers
        The layer stack, topmost first.
        レイヤーの重なり（上から順）。
    state
        Everything of the bundle that can be changed, with its undo history,
        or ``None`` when the bundle cannot be edited.
        バンドルのうち変更できるものすべてと、その元に戻す履歴。バンドルを編集
        できないときは ``None``。
    editor
        The kinks of `state`, or ``None`` when the bundle cannot be edited.
        `state` のキンク。バンドルを編集できないときは ``None``。
    active_layer
        Key of the layer the tools act on, or ``None``.
        ツールが働くレイヤーのキー。無ければ ``None``。
    ui_queue
        Messages from the loading thread to the Tk main loop.
        読み込みスレッドから Tk メインループへのメッセージ。
    """

    def __init__(self) -> None:
        """
        Build the window.
        ウィンドウを作成する。
        """
        super().__init__()
        self.title(PLUGIN_INFO["name"])
        setup_matplotlib_style(font_size=12)
        self._clam_bg = setup_ttk_theme(self)
        apply_window_size(self, 1280, 860)

        self.session: Optional[EditSession] = None
        self.layers: List[Layer] = []
        self.state: Optional[BundleEditor] = None
        self.editor: Optional[KinkEditor] = None
        self.active_layer: Optional[str] = None
        # Set while a stage runs in the worker thread; nothing may change the
        # state meanwhile, so every editing control is switched off.
        # 段がワーカースレッドで動いている間だけ立てる。その間は状態を変更しては
        # ならないので、編集の操作はすべて無効にする。
        self._busy = False
        # Set while the fibers are traced again in a worker thread; painting
        # goes on meanwhile, on copies the worker does not read.
        # 繊維をワーカースレッドで追跡し直している間だけ立てる。その間も、ワーカーが
        # 読まない複製の上で、塗る操作は続けられる。
        self._retracing = False
        self._retrace_after: Optional[str] = None
        # The heights the display levels of the corrected image were computed
        # from, and those levels.
        # 補正画像の表示の濃淡を計算した元の高さと、その濃淡。
        self._levels_source: Optional[np.ndarray] = None
        self._levels: Optional[np.ndarray] = None
        # The image artists as last drawn, each with the layers composited
        # into it and its RGBA array, so a brush stroke can redraw the few
        # pixels it changed.
        # 最後に描いた画像の描画要素。それぞれ、合成したレイヤーと RGBA 配列を伴う。
        # ブラシのストロークが、変えた数画素だけを描き直せるようにする。
        self._raster_groups: List[Tuple[Any, List[Layer], np.ndarray]] = []
        # The pointer position a brush stroke last painted to.
        # ブラシのストロークが最後に塗った、ポインタの位置。
        self._stroke_at: Optional[Tuple[float, float]] = None
        self.ui_queue: "queue.Queue[Tuple[str, Any]]" = queue.Queue()
        # Raised for every bundle opened, so a bundle still loading when the
        # next one is chosen is dropped when it arrives.
        # バンドルを開くたびに上げる。次のバンドルを選んだ時点でまだ読み込み中
        # だったバンドルは、届いても捨てる。
        self._generation = 0
        self._loading = False
        self._last_dir: Optional[str] = None
        self._shape: Tuple[int, int] = (0, 0)
        self._artists: List[Any] = []
        # The two artists of the kink layer as last drawn (unjudged, kinks),
        # so an edit can move the marks without compositing the images again.
        # 最後に描いたキンクのレイヤーの 2 つの描画要素（判定しなかった折れ、キンク）。
        # 編集のたびに画像を合成し直さず、印だけを動かせるようにする。
        self._kink_artists: Optional[Tuple[Any, Any]] = None
        self._rows: Dict[str, "LayerRow"] = {}
        # Ids of the scheduled redraw and poll, cancelled when the window closes.
        # 予約済みの再描画とポーリングの id。ウィンドウを閉じるときに取り消す。
        self._render_job: Optional[str] = None
        self._poll_job: Optional[str] = None
        # The layer row being dragged and the gap it would be dropped into.
        # ドラッグ中のレイヤーの行と、離したときに入るすき間。
        self._drag_key: Optional[str] = None
        self._drag_slot: Optional[int] = None
        # A view drag in progress: pointer position, the inverse transform and
        # the axis limits at the press.
        # 表示を動かすドラッグの途中の状態。押した時点のポインタ位置、逆変換、軸の範囲。
        self._pan: Optional[tuple] = None
        # A rectangle being dragged with the zoom tool: the pointer position at
        # the press, on the screen and in the image.
        # ズームのツールでドラッグ中の矩形。押した時点のポインタの位置（画面と画像）。
        self._zoom_from: Optional[Tuple[float, float, float, float]] = None
        # The pointer shape set on the image, the shape each tool resolves
        # to, and the brush outline: its artists, the image they are drawn
        # over, and the screen box they last covered.
        # 画像の上に設定したポインタの形、各ツールのポインタの形、ブラシの輪郭
        # （その描画要素、その下の画像、最後に覆った画面上の範囲）。
        self._cursor_shown: Any = ""
        self._cursor_specs: Dict[str, Any] = {}
        self._cursor_blocked = CURSOR_BLOCKED[-1]
        self._tool_icons: List[tk.PhotoImage] = []
        # Set while the space bar is held over the image, which moves the
        # view with the left button whatever tool is chosen; and the last
        # pointer event on the image, to change the pointer shape when a key
        # is pressed without the pointer moving.
        # 画像の上でスペースキーを押している間だけ立てる。その間は、どのツールを
        # 選んでいても左ボタンで表示を動かす。あわせて、画像の上の最後のポインタの
        # イベントを持つ。ポインタを動かさずにキーを押したとき、ポインタの形を
        # 変えるためである。
        self._space_held = False
        self._last_pointer_event: Any = None
        self._brush_artists: List[Any] = []
        self._brush_background: Any = None
        self._brush_box: Any = None
        self._brush_at: Optional[Tuple[float, float]] = None
        self._after_draw_job: Optional[str] = None
        self._minimap_job: Optional[str] = None
        # A kink being dragged: its pixel and the fiber pixel under the pointer.
        # ドラッグ中のキンク。その画素と、ポインタの下の繊維の画素。
        self._move_source: Optional[Tuple[int, int]] = None
        self._move_target: Optional[Tuple[int, int]] = None
        # The kink chosen with the kink-editing tool, whose arm ends are drawn.
        # キンク編集のツールで選んだキンク。その腕の端を描く。
        self._selected_kink: Optional[Tuple[int, int]] = None
        # An arm end being dragged: which end, and the pixel under the pointer.
        # ドラッグ中の腕の端。どちらの端かと、ポインタの下の画素。
        self._arm_drag: Optional[Tuple[int, Tuple[int, int]]] = None
        self._arm_drag_from: Optional[Tuple[int, int]] = None
        self._arm_artists: List[Any] = []

        self._build_widgets()
        self.protocol("WM_DELETE_WINDOW", self.on_close)
        self.bind("<Control-z>", lambda _event: self.on_undo())
        self.bind("<Control-y>", lambda _event: self.on_redo())
        # Ctrl+S saves over an edited bundle and asks for a name otherwise, as
        # Save does for a document that has never been saved. Caps Lock swaps
        # the case Tk reports ("S" for Ctrl+S, "s" for Ctrl+Shift+S), so both
        # cases are bound; a binding naming Shift is the more specific one and
        # is chosen whenever Shift is held.
        # Ctrl+S は、編集済みのバンドルには上書き保存し、それ以外では名前を尋ねる。
        # 一度も保存していない文書に対する一般的な「上書き保存」と同じ動きである。
        # Caps Lock が有効だと Tk が報告する大文字・小文字が入れ替わる（Ctrl+S が
        # "S"、Ctrl+Shift+S が "s"）ため、両方に割り当てる。Shift を名指しした
        # 割り当てのほうが限定的なので、Shift を押している間はそちらが選ばれる。
        self.bind("<Control-s>", lambda _event: self.on_save_shortcut())
        self.bind("<Control-S>", lambda _event: self.on_save_shortcut())
        self.bind("<Control-Shift-S>", lambda _event: self.on_save_as_shortcut())
        self.bind("<Control-Shift-s>", lambda _event: self.on_save_as_shortcut())
        self._update_controls()
        self._log(_("バンドルを開いてください。"))

    # ----- Widgets -----

    def _build_widgets(self) -> None:
        """
        Build the top row, the image pane, the layer pane and the log.
        上段の操作欄、画像ペイン、レイヤーペイン、ログを作る。
        """
        top = ttk.Frame(self)
        top.pack(side=tk.TOP, fill=tk.X, padx=8, pady=(8, 4))
        self.open_button = ttk.Button(
            top, text=_("バンドルを開く…"), command=self.on_open)
        self.open_button.pack(side=tk.LEFT)
        self.name_var = tk.StringVar(value="")
        ttk.Label(top, textvariable=self.name_var).pack(side=tk.LEFT, padx=(10, 0))
        self.save_button = ttk.Button(
            top, text=_("名前を付けて保存…"), command=self.on_save)
        self.save_button.pack(side=tk.RIGHT)
        ToolTip(self.save_button, _(
            "編集した結果を、名前を付けてバンドルとして保存します（Ctrl+Shift+S）。\n"
            "保存したバンドルには、手で編集したことが記録されます。\n"
            "解析で書き出したバンドルには上書きしません。"
        ))
        self.overwrite_button = ttk.Button(
            top, text=_("上書き保存"), command=self.on_overwrite)
        self.overwrite_button.pack(side=tk.RIGHT, padx=(0, 4))
        ToolTip(self.overwrite_button, _(
            "開いている編集済みのバンドルに、編集を上書きして保存します（Ctrl+S）。\n"
            "解析で書き出したバンドルを開いているとき、または保存していない編集が"
            "無いときは押せません。解析で書き出したバンドルを編集しているときの"
            "Ctrl+S は「名前を付けて保存…」を開きます。"
        ))
        # Undo and redo act on every change of the bundle, as saving does:
        # brush strokes, kink edits, settings and stages run again. They sit
        # with the saving buttons, not on the row of the stages or the tools,
        # which would read as if they undid those alone.
        # 元に戻す・やり直すは、保存と同じくバンドルのあらゆる変更に働く。ブラシの
        # ストローク、キンクの編集、設定、段の再実行である。段やツールの行に置くと、
        # それだけを取り消すように読めるので、保存のボタンと並べる。
        self.redo_button = ttk.Button(top, text=_("やり直す"), command=self.on_redo)
        self.redo_button.pack(side=tk.RIGHT, padx=(0, 8))
        self.undo_button = ttk.Button(top, text=_("元に戻す"), command=self.on_undo)
        self.undo_button.pack(side=tk.RIGHT, padx=(0, 2))
        # Their tooltips also name the change each acts on next
        # (`_update_history_tips`).
        # ツールチップは、それぞれが次に働く変更も名指す（`_update_history_tips`）。
        self._undo_tip = ToolTip(self.undo_button, "")
        self._redo_tip = ToolTip(self.redo_button, "")
        self.editor_name_var = tk.StringVar(value="")
        self.editor_entry = ttk.Entry(top, textvariable=self.editor_name_var, width=14)
        self.editor_entry.pack(side=tk.RIGHT, padx=(4, 8))
        ToolTip(self.editor_entry, _(
            "保存するバンドルに、編集した人の名前として記録します。\n"
            "空欄なら記録しません。"
        ))
        ttk.Label(top, text=_("編集者（任意）")).pack(side=tk.RIGHT)

        frm_log = ttk.LabelFrame(self, text=_("ログ"))
        frm_log.pack(side=tk.BOTTOM, fill=tk.X, padx=8, pady=(2, 8))
        frm_log_buttons = ttk.Frame(frm_log)
        frm_log_buttons.pack(fill=tk.X, padx=6, pady=(4, 2))
        ttk.Button(frm_log_buttons, text=_("ログを保存"),
                   command=self.on_save_log).pack(side=tk.LEFT)
        log_body = ttk.Frame(frm_log)
        log_body.pack(fill=tk.BOTH, expand=True, padx=6, pady=(0, 6))
        self.log_text, _log_sb = create_scrolled_text(
            log_body, height=5, wrap=tk.WORD, state="disabled",
        )

        body = ttk.Frame(self)
        body.pack(side=tk.TOP, fill=tk.BOTH, expand=True, padx=8, pady=4)

        frm_layers = ttk.LabelFrame(body, text=_("レイヤー"), width=LAYER_PANE_WIDTH)
        frm_layers.pack(side=tk.RIGHT, fill=tk.Y, padx=(8, 0))
        frm_layers.pack_propagate(False)
        self.layer_rows_frame = ttk.Frame(frm_layers)
        self.layer_rows_frame.pack(side=tk.TOP, fill=tk.X, padx=4, pady=4)
        # Shows where a dragged row would be dropped.
        # ドラッグ中の行を離したときに入る位置を示す線。
        self._drop_line = tk.Frame(self.layer_rows_frame, height=2, bg="#1a73e8")
        # Packed after the rows, so it takes the height they leave and shrinks
        # in a short window rather than pushing them out. How the rows are
        # used is told by the tooltip of each layer's name (`layer_row_note`).
        # レイヤーの行のあとに詰めるので、行が残す高さを使う。低いウィンドウでは、
        # 行を押し出さずに縮む。行の使い方は、各レイヤーの名前のツールチップ
        # （`layer_row_note`）が伝える。
        self.minimap = Minimap(frm_layers, self, MINIMAP_SIZE_PX)
        self.minimap.pack(side=tk.TOP, fill=tk.BOTH, expand=True, padx=6, pady=6)

        frm_image = ttk.Frame(body)
        frm_image.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        # The stages on the top row, and the tools on the row below, next to
        # the image they act on.
        # 段の再実行を上の行に、ツールをその下の、ツールが働く画像のすぐ上の行に置く。
        stage_row = ttk.Frame(frm_image)
        stage_row.pack(side=tk.TOP, fill=tk.X, pady=(0, 4))
        ttk.Label(stage_row, text=_("再実行")).pack(side=tk.LEFT, padx=(0, 6))
        self.stage_buttons: Dict[str, ttk.Button] = {}
        stage_tips = {
            STAGE_MASK: _(
                "背景補正マスクの検出の設定画面を開きます。"
                "「実行」を押すと、その設定で元データから背景補正マスクを検出し直します。\n"
                "手で直した背景補正マスクは、検出結果で置き換わります。"),
            STAGE_BACKGROUND: _(
                "背景補正の設定画面を開きます。"
                "「実行」を押すと、その設定と現在の背景補正マスクで、元データから"
                "背景補正をやり直します。\n"
                "方式が tophat のときは、マスクを使わずに実行します。"),
            STAGE_BINARIZE: _(
                "二値化の設定画面を開きます。"
                "「実行」を押すと、その設定で、現在の背景補正画像から二値化をやり直します。"),
            STAGE_SKELETONIZE: _("現在の二値化画像から、細線化をやり直します。"),
            STAGE_KINKS: _(
                "現在の細線化画像と背景補正画像から、キンクを検出し直します。\n"
                "手で置いたキンクは、検出結果で置き換わります。"),
        }
        for stage in (STAGE_MASK, STAGE_BACKGROUND, STAGE_BINARIZE,
                      STAGE_SKELETONIZE, STAGE_KINKS):
            # The ellipsis marks a button that opens a dialog first.
            # 省略記号は、先にダイアログを開くボタンであることを示す。
            text = stage_label(stage) + ("…" if stage in DIALOG_STAGES else "")
            button = ttk.Button(
                stage_row, text=text,
                command=lambda chosen=stage: self.on_run_stage(chosen))
            button.pack(side=tk.LEFT, padx=(0, 2))
            ToolTip(button, stage_tips[stage])
            self.stage_buttons[stage] = button

        tool_row = ttk.Frame(frm_image)
        tool_row.pack(side=tk.TOP, fill=tk.X, pady=(0, 4))
        self.tool_var = tk.StringVar(value=TOOL_PAN)
        self.tool_buttons: Dict[str, ttk.Radiobutton] = {}
        tools = (
            (TOOL_PAN, _("表示移動"), _(
                "ドラッグすると、表示を動かします。画像は変更しません。\n"
                "どのツールでも、右ボタンまたは中ボタンのドラッグ、または Space キーを"
                "押しながらの左ボタンのドラッグで、表示を動かせます。")),
            (TOOL_ZOOM, _("ズーム"), _(
                "クリックすると拡大し、右クリックすると縮小します。\n"
                "左ボタンでドラッグすると、囲んだ範囲を拡大します。画像は変更しません。\n"
                "どのツールでも、マウスホイールで拡大・縮小できます。")),
            (TOOL_PENCIL, _("鉛筆"), _(
                "ドラッグした画素を、選んだマスクに加えます。\n"
                "背景補正マスクと二値化画像で使えます。細線化画像には使えません"
                "（線の太さを 1 画素に保つためです）。")),
            (TOOL_ERASER, _("消しゴム"), _(
                "ドラッグした画素を、選んだマスクから除きます。\n"
                "背景補正マスク・二値化画像・細線化画像で使えます。")),
            (TOOL_ADD_KINK, _("追加"), _(
                "繊維の上をクリックすると、最も近い細線化画素にキンクを置きます。\n"
                "角度を決める 2 つの端点は、キンクの両側に自動で置かれます。\n"
                "端点は「キンク：編集」で動かせます。")),
            (TOOL_ERASE_KINK, _("消去"), _(
                "キンク、または判定しなかった折れ（中抜きの印）をクリックすると消します。")),
            (TOOL_MOVE_KINK, _("移動"), _(
                "キンクをドラッグすると、繊維の細線化画素の上を動かせます。\n"
                "動かしたキンクの端点は、自動で置き直されます。")),
            (TOOL_EDIT_KINK, _("編集"), _(
                "キンクをクリックすると、その角度を決める 2 つの端点がキンクと同じ色で"
                "表示されます。\n"
                "端点をドラッグすると、繊維の細線化画素の上を動かせます。\n"
                "角度は、端点に向かう 2 本の線（腕）のなす角です。各腕は、キンクから見かけ幅の"
                "半分だけ離れた点から端点までで、中心線の点で測ります。\n"
                "解析が見つけたキンクは、端点を動かすまで解析の角度を保ちます"
                "（そのとき端点は破線で表示されます）。")),
        )
        # The tools are radio buttons drawn as tool buttons: the chosen one
        # stays pressed, and each shows its icon, the picture its pointer has
        # over the image, beside its name. Separators group them: moving the
        # view, painting a mask with the brush size next to the two brushes,
        # and placing kinks; "全体を表示" ends the row.
        # ツールは、ツールボタンの形で描くラジオボタンである。選んだものは押された
        # ままになり、それぞれ名前の横に、画像の上でのポインタと同じ絵のアイコンを
        # 表示する。区切り線でまとまりを分ける。表示の操作、マスクを塗る道具（2 つの
        # ブラシの隣にブラシの太さ）、キンクの道具である。行の右端には「全体を表示」を
        # 置く。
        def separator() -> None:
            ttk.Separator(tool_row, orient=tk.VERTICAL).pack(
                side=tk.LEFT, fill=tk.Y, padx=6, pady=2)

        for key, text, tip in tools:
            if key == TOOL_ADD_KINK:
                # The four kink tools share one label, so their buttons need
                # only the verb.
                # キンクの 4 つのツールは 1 つのラベルを共有するので、ボタンには
                # 動作だけを書けばよい。
                ttk.Label(tool_row, text=_("キンク：")).pack(side=tk.LEFT, padx=(0, 2))
            button = ttk.Radiobutton(
                tool_row, text=text, value=key, variable=self.tool_var,
                command=self._on_tool_chosen, style="Toolbutton",
                image=self._tool_icon(key), compound=tk.LEFT)
            button.pack(side=tk.LEFT, padx=(0, 2))
            ToolTip(button, tip)
            self.tool_buttons[key] = button
            if key == TOOL_ZOOM:
                separator()
            elif key == TOOL_ERASER:
                ttk.Label(tool_row, text=_("ブラシの太さ") + " (px)").pack(
                    side=tk.LEFT, padx=(4, 0))
                self.brush_var = tk.StringVar(value=str(DEFAULT_BRUSH_PX))
                self.brush_spin = ttk.Spinbox(
                    tool_row, from_=BRUSH_RANGE_PX[0], to=BRUSH_RANGE_PX[1], width=4,
                    textvariable=self.brush_var)
                self.brush_spin.pack(side=tk.LEFT, padx=(4, 0))
                ToolTip(self.brush_spin, _(
                    "鉛筆と消しゴムの直径（画素）。\n"
                    "画像の上で [ キーを押すと 1 画素細く、] キーを押すと 1 画素太くなります。"))
                separator()
        self.fit_button = ttk.Button(
            tool_row, text=_("全体を表示"), command=self.on_fit_view)
        self.fit_button.pack(side=tk.RIGHT)
        ToolTip(self.fit_button, _(
            "画像全体が見える表示に戻します。\n"
            "拡大・縮小はマウスホイール、またはツールの「ズーム」で行えます。\n"
            "右ボタンまたは中ボタンのドラッグで、表示を動かせます。"
        ))

        # A status bar under the image, as image editors have one: what the
        # window says on the left, the pixel under the pointer on the right.
        # It is packed before the canvas so that the canvas, which expands,
        # never takes its row.
        # 画像の下のステータスバー。画像編集ソフトと同じく、左にウィンドウからの
        # 知らせ、右にポインタの下の画素を表示する。広がるキャンバスに行を取られない
        # よう、キャンバスより先に詰める。
        status_bar = ttk.Frame(frm_image)
        status_bar.pack(side=tk.BOTTOM, fill=tk.X, pady=(2, 0))
        self.status_var = tk.StringVar(value="")
        self.status_label = ttk.Label(status_bar, textvariable=self.status_var,
                                      anchor=tk.W)
        # Any message set the ordinary way is drawn in the ordinary color;
        # `_warn` colors its own afterwards.
        # 通常の方法で設定した知らせは通常の色で描く。`_warn` はそのあとで自分の
        # 知らせに色を付ける。
        self.status_var.trace_add(
            "write", lambda *_args: self.status_label.configure(foreground=""))

        self.fig = Figure(figsize=(7, 7), dpi=100, facecolor=FIGURE_FACE_COLOR)
        self.ax = self.fig.add_axes((0.0, 0.0, 1.0, 1.0))
        self.ax.set_axis_off()
        self.ax.format_coord = self._format_coord
        self.canvas = FigureCanvasTkAgg(self.fig, master=frm_image)
        self.canvas.get_tk_widget().pack(side=tk.TOP, fill=tk.BOTH, expand=True)
        self.canvas.mpl_connect("scroll_event", self._on_scroll)
        self.canvas.mpl_connect("button_press_event", self._on_press)
        self.canvas.mpl_connect("motion_notify_event", self._on_motion)
        self.canvas.mpl_connect("button_release_event", self._on_release)
        self.canvas.mpl_connect("draw_event", self._on_draw)
        # The overview's frame follows every change of the view, whatever
        # made it: the wheel, a tool, a drag on the overview or "全体を表示".
        # 縮小図の枠は、表示のあらゆる変化に追従する。ホイール、ツール、縮小図の
        # ドラッグ、「全体を表示」のどれによるものでもよい。
        self.ax.callbacks.connect("xlim_changed", self._on_view_changed)
        self.ax.callbacks.connect("ylim_changed", self._on_view_changed)
        self.canvas.mpl_connect("axes_leave_event", self._on_leave)
        self.canvas.mpl_connect("figure_leave_event", self._on_leave)
        self._build_brush_outline()
        self._resolve_cursors()
        # Keys that act on the image are bound to the canvas, so they act only
        # while it has the focus and never while a name is being typed; the
        # canvas takes the focus when the pointer enters it. ``add`` keeps
        # matplotlib's own handler of the pointer entering.
        # 画像に働くキーはキャンバスに割り当てる。キャンバスにフォーカスがある間だけ
        # 働き、名前を入力している間には働かない。ポインタが入るとキャンバスが
        # フォーカスを取る。``add`` は、ポインタが入ったときの matplotlib 自身の
        # 処理を残すためのもの。
        widget = self.canvas.get_tk_widget()
        widget.bind("<Enter>", self._focus_image, add="+")
        widget.bind("<KeyPress-space>", self._on_space_press)
        widget.bind("<KeyRelease-space>", self._on_space_release)
        widget.bind("<FocusOut>", self._on_space_release, add="+")
        widget.bind("<KeyPress-bracketleft>", lambda _event: self._step_brush(-1))
        widget.bind("<KeyPress-bracketright>", lambda _event: self._step_brush(1))

        # Only the toolbar's coordinate readout is kept: moving and zooming
        # the view are tools of this window, so that choosing one deselects
        # the editing tool and the reverse. It is packed at the right of the
        # status bar before the message, whose label takes the rest.
        # ツールバーは座標表示だけを残す。表示の移動とズームはこのウィンドウの
        # ツールにしてあり、どちらかを選ぶと編集のツールの選択が外れ、その逆も同じ
        # になるようにするためである。ステータスバーの右に、知らせより先に詰める。
        # 知らせのラベルが残りの幅を使う。
        toolbar_frame, self._toolbar = build_pan_zoom_toolbar(
            status_bar, self.canvas, clam_bg=self._clam_bg, keep=())
        # The toolbar's Pan and Zoom are check buttons, which `keep` does not
        # reach; they are unmapped here, not destroyed, for the reason given
        # in `build_pan_zoom_toolbar`.
        # ツールバーの Pan と Zoom はチェックボタンなので、`keep` では外れない。
        # ここでレイアウトから外す。破棄しない理由は `build_pan_zoom_toolbar` の
        # とおりである。
        for child in self._toolbar.winfo_children():
            if isinstance(child, tk.Checkbutton):
                child.pack_forget()
        toolbar_frame.pack(side=tk.RIGHT)
        self.status_label.pack(side=tk.LEFT, fill=tk.X, expand=True)

    def _format_coord(self, x: float, y: float) -> str:
        """
        Format the pointer position as the pixel under it and its height.
        ポインタの位置を、その下の画素とその高さとして文字列にする。

        The height is the background-corrected one the bundle stores, which
        every measurement reads, whichever layers are shown.
        高さは、バンドルが保存する背景補正後の値である。表示しているレイヤーに
        よらず、すべての計測が読む値を示す。
        """
        column, row = int(round(x)), int(round(y))
        text = f"x={column}, y={row}"
        if self.session is not None:
            heights = self.session.arrays["calibrated"]
            if 0 <= row < heights.shape[0] and 0 <= column < heights.shape[1]:
                text += f", z={float(heights[row, column]):.2f} nm"
        return text

    def _update_history_tips(self) -> None:
        """
        Say in the tooltips of undo and redo which change each acts on next.
        元に戻す・やり直すのツールチップに、それぞれが次に働く変更を書く。
        """
        undo = _(
            "直前の変更を 1 つ取り消します（Ctrl+Z）。\n"
            "ブラシで塗ったこと、キンクの編集、設定の変更、再実行のどれも取り消せます。")
        redo = _("取り消した変更を 1 つやり直します（Ctrl+Y）。")
        state = self.state
        if state is not None and state.undo_change is not None:
            undo += "\n" + _("次に取り消すもの：{change}").format(
                change=describe_change(*state.undo_change))
        if state is not None and state.redo_change is not None:
            redo += "\n" + _("次にやり直すもの：{change}").format(
                change=describe_change(*state.redo_change))
        self._undo_tip.text = undo
        self._redo_tip.text = redo

    def _warn(self, text: str) -> None:
        """
        Show why a click did nothing, in the warning color of the status bar.
        クリックしても何も起きなかった理由を、ステータスバーに警告の色で表示する。

        The status bar is under the image, out of the way of the pointer, so
        a refusal is colored to be noticed there.
        ステータスバーは画像の下にあり、ポインタから離れているので、断った知らせは
        そこで気づかれるよう色を付ける。
        """
        self.status_var.set(text)
        self.status_label.configure(foreground=STALE_COLOR)

    def _update_controls(self) -> None:
        """
        Enable the controls that apply to the current state.
        現在の状態で使える操作だけを有効にする。
        """
        def state(enabled: bool) -> str:
            return tk.NORMAL if enabled else tk.DISABLED

        current = self.state
        free = current is not None and not self._busy and not self._loading
        self.open_button.configure(state=state(not self._loading and not self._busy))
        self.fit_button.configure(state=state(self.session is not None))
        allowed = LAYER_TOOLS.get(self.active_layer or "", ()) if free else ()
        if self.session is not None:
            allowed = VIEW_TOOLS + tuple(allowed)
        for key, button in self.tool_buttons.items():
            button.configure(state=state(key in allowed))
        if self.tool_var.get() not in allowed and self.tool_var.get() != TOOL_PAN:
            self.tool_var.set(TOOL_PAN)
            self._on_tool_chosen()
        painting = any(tool in allowed for tool in BRUSH_TOOLS)
        self.brush_spin.configure(state=state(painting))
        self.undo_button.configure(state=state(free and current.can_undo))
        self.redo_button.configure(state=state(free and current.can_redo))
        self._update_history_tips()
        for stage, button in self.stage_buttons.items():
            button.configure(state=state(free and current.can_run(stage)))
        self.save_button.configure(state=state(self._can_save_as()))
        self.overwrite_button.configure(state=state(self._can_overwrite()))
        self.editor_entry.configure(state=state(current is not None))

    # ----- Opening a bundle -----

    def _discard_allowed(self) -> bool:
        """
        Ask before unsaved edits are thrown away; ``True`` when they may be.
        保存していない編集を捨てる前に確認する。捨ててよければ ``True``。
        """
        if self.state is None or not self.state.modified:
            return True
        return bool(messagebox.askyesno(
            _("確認"), _("保存していない編集があります。破棄しますか？"),
            parent=self))

    def on_open(self) -> None:
        """
        Ask for a bundle and open it.
        バンドルを選ばせて開く。
        """
        if not self._discard_allowed():
            return
        path = filedialog.askopenfilename(
            parent=self, title=_(".b2z バンドルを選択"),
            initialdir=self._last_dir,
            filetypes=[("b2z bundle", "*" + BUNDLE_EXT), ("All files", "*.*")])
        if path:
            self.open_bundle(path)

    def open_bundle(self, path: str) -> None:
        """
        Open a bundle in a worker thread and show it when it is read.
        バンドルをワーカースレッドで開き、読み終えたら表示する。

        Parameters
        ----------
        path
            Path to a ``.b2z`` bundle.
            ``.b2z`` バンドルのパス。
        """
        self._last_dir = os.path.dirname(os.path.abspath(path))
        self._generation += 1
        self._loading = True
        self._log(_("読み込み中: {name}").format(name=os.path.basename(path)))
        self._update_controls()
        threading.Thread(
            target=self._load_job, args=(self._generation, path), daemon=True,
        ).start()
        if self._poll_job is None:
            self._poll_job = self.after(50, self._poll_ui_queue)

    def _load_job(self, generation: int, path: str) -> None:
        """
        Read a bundle and prepare its layers; runs in the worker thread.
        バンドルを読み、レイヤーを用意する。ワーカースレッドで動く。

        It never touches Tk widgets; every result goes through `ui_queue`.
        Tk のウィジェットには触れない。結果はすべて `ui_queue` を通す。
        """
        try:
            session = load_edit_session(
                path, on_step=lambda key: self.ui_queue.put(("step", (generation, key))))
            layers = build_layers(session)
            state = BundleEditor(session) if session.editable else None
        except Exception as exc:  # noqa: BLE001 - shown to the user as the reason
            self.ui_queue.put(
                ("failed", (generation, path, f"{type(exc).__name__}: {exc}")))
        else:
            self.ui_queue.put(("loaded", (generation, session, layers, state)))

    def _stage_job(self, generation: int, stage: str) -> None:
        """
        Run a stage on the current state; runs in the worker thread.
        現在の状態に対して段を実行する。ワーカースレッドで動く。

        It only reads the state (`BundleEditor.compute`); the result is taken
        over in the main thread.
        状態を読むだけである（`BundleEditor.compute`）。結果はメインスレッドで
        取り込む。
        """
        try:
            computed = self.state.compute(stage)
        except Exception as exc:  # noqa: BLE001 - shown to the user as the reason
            self.ui_queue.put(
                ("stage_failed", (generation, stage, f"{type(exc).__name__}: {exc}")))
        else:
            self.ui_queue.put(("stage_done", (generation, stage, computed)))

    def _poll_ui_queue(self) -> None:
        """
        Apply queued worker results and keep polling while a bundle loads.
        キューのワーカー結果を反映し、バンドルの読み込み中はポーリングを続ける。
        """
        self._poll_job = None
        steps = {
            "read": _("バンドルを読み込んでいます…"),
            "raw": _("元データを探しています…"),
            "background": _("背景補正をやり直しています…"),
            "centerline": _("中心線を求めています…"),
        }

        def on_step(payload) -> None:
            generation, key = payload
            if generation == self._generation:
                self.status_var.set(steps.get(key, ""))

        def on_loaded(payload) -> None:
            generation, session, layers, state = payload
            if generation != self._generation:
                return
            self._loading = False
            self._show_session(session, layers, state)

        def on_stage_done(payload) -> None:
            generation, stage, computed = payload
            if generation != self._generation or self.state is None:
                return
            self._busy = False
            self.state.apply(stage, computed)
            self._log(_("{stage} を再実行しました。").format(stage=stage_label(stage)))
            self._after_state_change()

        def on_retraced(payload) -> None:
            generation, revision, fibers = payload
            if generation != self._generation or self.state is None:
                return
            self._retracing = False
            # Fibers of a skeleton that has changed since are dropped; the
            # change scheduled another tracing.
            # その後に変わったスケルトンの繊維は捨てる。その変更が、次の追跡を
            # 予約している。
            if revision != self.state.skeleton_revision:
                self._schedule_retrace()
                return
            self.state.set_fibers(fibers)
            off_track = len(self.state.kinks.off_track)
            if off_track:
                self._log(_(
                    "{n} 個のキンクは、追跡した繊維の画素の上にありません。"
                    "これらは消去だけできます。"
                ).format(n=off_track))
            self._after_state_change()

        def on_retrace_failed(payload) -> None:
            generation, reason = payload
            if generation != self._generation:
                return
            self._retracing = False
            self.status_var.set("")
            self._log(_("繊維を追跡できませんでした: {reason}").format(reason=reason))

        def on_stage_failed(payload) -> None:
            generation, stage, reason = payload
            if generation != self._generation:
                return
            self._busy = False
            self.status_var.set("")
            self._log(_("{stage} を実行できませんでした: {reason}").format(
                stage=stage_label(stage), reason=reason))
            messagebox.showerror(
                _("実行エラー"),
                _("{stage} を実行できませんでした:\n{e}").format(
                    stage=stage_label(stage), e=reason),
                parent=self)
            self._update_controls()

        def on_failed(payload) -> None:
            generation, path, reason = payload
            if generation != self._generation:
                return
            self._loading = False
            self.status_var.set("")
            self._log(_("{name}: 読み込めませんでした ({reason})").format(
                name=os.path.basename(path), reason=reason))
            messagebox.showerror(
                _("読み込みエラー"),
                _("バンドルを読み込めませんでした:\n{e}").format(e=reason),
                parent=self)

        drain_ui_queue(self.ui_queue, {
            "step": on_step, "loaded": on_loaded, "failed": on_failed,
            "stage_done": on_stage_done, "stage_failed": on_stage_failed,
            "retraced": on_retraced, "retrace_failed": on_retrace_failed,
        })
        self._update_controls()
        if self._loading or self._busy or self._retracing:
            self._poll_job = self.after(50, self._poll_ui_queue)

    def _start_job(self, target, *args) -> None:
        """
        Run a job in a worker thread and poll for its result.
        ジョブをワーカースレッドで実行し、その結果をポーリングする。

        Editing is switched off until the result is taken over, because the
        job reads the state the whole time it runs.
        結果を取り込むまで、編集は無効にする。ジョブは、動いている間ずっと状態を
        読むためである。
        """
        self._busy = True
        self._update_controls()
        threading.Thread(
            target=target, args=(self._generation, *args), daemon=True).start()
        if self._poll_job is None:
            self._poll_job = self.after(50, self._poll_ui_queue)

    def _show_session(self, session: EditSession, layers: List[Layer],
                      state: Optional[BundleEditor]) -> None:
        """
        Show an opened bundle and report what it lacks.
        開いたバンドルを表示し、欠けているものを伝える。
        """
        self.session = session
        self.layers = layers
        self.state = state
        editor = self.editor = None if state is None else state.kinks
        self._busy = False
        if self._retrace_after is not None:
            self.after_cancel(self._retrace_after)
            self._retrace_after = None
        self.active_layer = None
        self.tool_var.set(TOOL_PAN)
        self._move_source = self._move_target = None
        self._selected_kink = None
        self._arm_drag = None
        self._pan = None
        self._zoom_from = None
        self._shape = tuple(np.asarray(session.arrays["calibrated"]).shape)
        name = os.path.basename(session.bundle_path)
        self.name_var.set(name)
        self.status_var.set("")

        rows, columns = self._shape
        self.ax.set_aspect(session.pixel_aspect)
        self.ax.set_autoscale_on(False)
        self.on_fit_view()
        self._levels_source = None
        self._bind_layers()
        self._rebuild_layer_rows()
        self._render()

        kinks = np.asarray(session.arrays["kp"]).shape[1]
        self._log(_(
            "読み込み完了: {name}（{columns} × {rows} 画素、繊維 {n_fibers} 本、"
            "キンク {n_kinks} 個）"
        ).format(name=name, columns=columns, rows=rows,
                 n_fibers=len(session.fibers), n_kinks=kinks))
        notes, warnings = session_messages(session)
        for line in notes:
            self._log(line)
        if editor is not None and editor.off_track:
            self._log(_(
                "{n} 個のキンクは、追跡した繊維の画素の上にありません。"
                "これらは消去だけできます。"
            ).format(n=len(editor.off_track)))
        for line in warnings:
            self._log(line.replace("\n", " "))
        self._update_controls()
        if warnings:
            messagebox.showwarning(
                _("警告"), "\n\n".join(warnings), parent=self)

    # ----- Following the state -----

    def _bind_layers(self) -> bool:
        """
        Point the layers at the state's results as they stand.
        レイヤーを、現在の状態の結果に結び付ける。

        Returns
        -------
        bool
            Whether a layer was added or removed: the background-correction mask layer exists
            only while there is a mask.
            レイヤーが増減したかどうか。背景補正マスクのレイヤーは、マスクがある間
            だけ存在する。

        Notes
        -----
        The mask layers hold the state's own arrays, which a brush stroke
        changes in place, so a stroke needs no rebinding. A stage that is run
        again, and an undo of it, replace the arrays, and are followed by
        this.
        マスクのレイヤーは状態の配列そのものを持つ。ブラシのストロークはそれを直接
        書き換えるので、ストロークのあとに結び直す必要は無い。段の再実行とその
        取り消しは配列を置き換えるので、そのあとにこれを呼ぶ。
        """
        state = self.state
        if state is None:
            return False
        changed = False
        mask_layer = self._layer(LAYER_FIBER_MASK)
        if state.fiber_mask is None and mask_layer is not None:
            self.layers.remove(mask_layer)
            changed = True
        elif state.fiber_mask is not None and mask_layer is None:
            spec = next(spec for spec in DEFAULT_STACK if spec[0] == LAYER_FIBER_MASK)
            keys = [layer.key for layer in self.layers]
            position = keys.index(LAYER_CALIBRATED) if LAYER_CALIBRATED in keys else len(keys)
            self.layers.insert(position, Layer(
                spec[0], spec[1], to_rgb(spec[2]), True, spec[4]))
            changed = True
        if self._levels_source is not state.calibrated:
            # The display levels follow the heights; recomputed only when the
            # background stage replaced them.
            # 表示の濃淡は高さから決まる。背景補正の段が高さを置き換えたときだけ
            # 計算し直す。
            self._levels_source = state.calibrated
            self._levels = height_to_levels(state.calibrated, state.skeleton)
        data = {
            LAYER_CALIBRATED: self._levels,
            LAYER_FIBER_MASK: state.fiber_mask,
            LAYER_BINARIZED: state.binarized,
            LAYER_SKELETON: state.skeleton,
            LAYER_CENTERLINE: [
                np.column_stack(fiber_line(fiber)) for fiber in state.fibers
                if len(fiber.xtrack) >= 2
            ],
            LAYER_KINKS: kink_layer_data(
                state.kinks, self._move_source, self._move_target),
        }
        for layer in self.layers:
            if layer.key in data:
                layer.data = data[layer.key]
        return changed

    def _refresh_rows(self) -> None:
        """
        Show on each layer row whether it is chosen and whether it is stale.
        各レイヤーの行に、選ばれているかどうかと、古いかどうかを表示する。
        """
        state = self.state
        stale = set() if state is None else set(state.stale)
        if state is not None and state.tracks_stale:
            stale.add(LAYER_CENTERLINE)
        for key, row in self._rows.items():
            row.set_selected(key == self.active_layer)
            row.set_stale(key in stale)

    def _after_state_change(self) -> None:
        """
        Redraw everything after a change that replaced results of the state.
        状態の結果を置き換えた変更のあと、すべてを描き直す。
        """
        self.status_var.set("")
        if self._bind_layers():
            self._rebuild_layer_rows()
        if self._layer(self.active_layer or "") is None:
            self.active_layer = None
        if (self._selected_kink is not None and self.editor is not None
                and self.editor.kink_values(self._selected_kink) is None):
            self._selected_kink = None
        self._refresh_rows()
        self._render()
        self._update_controls()
        self._schedule_retrace()

    def _schedule_retrace(self) -> None:
        """
        Trace the fibers again shortly, when the skeleton has changed.
        スケルトンが変わっていれば、少し後に繊維を追跡し直す。

        The fibers follow from the skeleton, so the centerline layer and the
        pixels a kink can be put on are out of date until they are traced
        again. The delay lets a series of eraser strokes be followed by one
        tracing.
        繊維はスケルトンから決まるので、追跡し直すまで、中心線のレイヤーと、キンクを
        置ける画素は古いままである。待ち時間を置くことで、消しゴムを続けて使ったとき
        追跡を 1 回で済ませる。
        """
        if self._retrace_after is not None:
            self.after_cancel(self._retrace_after)
            self._retrace_after = None
        if self.state is not None and self.state.tracks_stale:
            self._retrace_after = self.after(RETRACE_DELAY_MS, self._start_retrace)

    def _start_retrace(self) -> None:
        """
        Start tracing the fibers of the skeleton as it stands.
        現在のスケルトンの繊維の追跡を始める。

        The arrays to trace are copied here, in the main thread, and the
        worker reads only the copies, so painting can go on meanwhile. The
        result is taken over only if the skeleton has not changed since.
        追跡する配列は、ここ、メインスレッドで複製し、ワーカーはその複製だけを読む。
        その間も塗る操作を続けられる。結果は、その後スケルトンが変わっていない場合に
        だけ取り込む。
        """
        self._retrace_after = None
        state = self.state
        if state is None or not state.tracks_stale:
            return
        if self._busy or self._retracing or self._stroke_at is not None:
            self._retrace_after = self.after(RETRACE_DELAY_MS, self._start_retrace)
            return
        self._retracing = True
        self.status_var.set(_("繊維を追跡し直しています…"))
        arrays = state.current_arrays()
        revision = state.skeleton_revision
        generation = self._generation

        def job() -> None:
            try:
                fibers = state.compute_fibers(arrays)
            except Exception as exc:  # noqa: BLE001 - shown to the user as the reason
                self.ui_queue.put(
                    ("retrace_failed", (generation, f"{type(exc).__name__}: {exc}")))
            else:
                self.ui_queue.put(("retraced", (generation, revision, fibers)))

        threading.Thread(target=job, daemon=True).start()
        if self._poll_job is None:
            self._poll_job = self.after(50, self._poll_ui_queue)

    # ----- Image pane -----

    def on_fit_view(self) -> None:
        """
        Show the whole image.
        画像全体を表示する。
        """
        rows, columns = self._shape
        if rows <= 0 or columns <= 0:
            return
        # Pixel centers sit at integer coordinates, so the image spans from
        # -0.5 to the size less 0.5; row 0 is drawn at the top.
        # 画素の中心は整数の座標にあるので、画像は -0.5 から大きさ - 0.5 までを
        # 占める。行 0 が上に来る。
        self.ax.set_xlim(-0.5, columns - 0.5)
        self.ax.set_ylim(rows - 0.5, -0.5)
        self.canvas.draw_idle()

    def _on_scroll(self, event) -> None:
        """
        Zoom the view about the pointer on a wheel turn.
        ホイールを回したとき、ポインタの位置を中心に表示を拡大・縮小する。
        """
        if event.inaxes is not self.ax or event.xdata is None or event.ydata is None:
            return
        scale = 1.0 / WHEEL_ZOOM_FACTOR if event.button == "up" else WHEEL_ZOOM_FACTOR
        self._zoom_about(event.xdata, event.ydata, scale)

    def _on_view_changed(self, _axes) -> None:
        """
        Move the overview's frame once after the view changed, however many limits did.
        表示が変わったあと、縮小図の枠を 1 回だけ動かす。変わった範囲がいくつあってもよい。
        """
        if self._minimap_job is None:
            self._minimap_job = self.after_idle(self._update_minimap_frame)

    def _update_minimap_frame(self) -> None:
        """
        Frame the visible part of the image on the overview.
        縮小図の上で、画像の見えている部分を枠で示す。
        """
        self._minimap_job = None
        self.minimap.update_frame()

    def view_center(self) -> Tuple[float, float]:
        """
        Return the center of the view in image pixels.
        表示の中心を返す（画像の画素単位）。
        """
        x0, x1 = self.ax.get_xlim()
        y0, y1 = self.ax.get_ylim()
        return (x0 + x1) / 2.0, (y0 + y1) / 2.0

    def center_view(self, x: float, y: float) -> None:
        """
        Move the view, keeping its scale, so that a point of the image is at its center.
        拡大率を保ったまま、画像のある点が中心に来るように表示を動かす。

        The point is kept within the image, so a drag past the overview's edge
        cannot move the view off the image.
        点は画像の内側に収める。縮小図の端を越えてドラッグしても、表示が画像から
        外れないようにするためである。
        """
        rows, columns = self._shape
        x = min(max(float(x), -0.5), columns - 0.5)
        y = min(max(float(y), -0.5), rows - 0.5)
        x0, x1 = self.ax.get_xlim()
        y0, y1 = self.ax.get_ylim()
        self.ax.set_xlim(x - (x1 - x0) / 2.0, x + (x1 - x0) / 2.0)
        self.ax.set_ylim(y - (y1 - y0) / 2.0, y + (y1 - y0) / 2.0)
        self.canvas.draw_idle()

    def view_move_cursor(self) -> Any:
        """
        Return the pointer shape of the tool that moves the view.
        表示を動かすツールのポインタの形を返す。
        """
        return self._cursor_specs.get(TOOL_PAN, "fleur")

    def _zoom_about(self, x: float, y: float, scale: float) -> None:
        """
        Scale the view about a point of the image.
        画像のある点を中心に、表示を拡大・縮小する。

        Parameters
        ----------
        x, y
            The point, in image pixels, that stays where it is on the screen.
            画面上で動かない点（画像の画素単位）。
        scale
            Factor the visible extent is multiplied by: below 1 zooms in.
            見えている範囲に掛ける倍率。1 未満で拡大する。
        """
        x0, x1 = self.ax.get_xlim()
        y0, y1 = self.ax.get_ylim()
        self.ax.set_xlim(x + (x0 - x) * scale, x + (x1 - x) * scale)
        self.ax.set_ylim(y + (y0 - y) * scale, y + (y1 - y) * scale)
        self.canvas.draw_idle()

    def _zoom_to_rectangle(self, xa: float, ya: float, xb: float, yb: float) -> None:
        """
        Show a rectangle of the image, widened to the shape of the view.
        画像の矩形を、表示の縦横比まで広げて表示する。

        Parameters
        ----------
        xa, ya, xb, yb
            Two opposite corners in image pixels.
            向かい合う 2 つの角（画像の画素単位）。

        Notes
        -----
        The axes keep the pixel aspect of the scan, so limits of another
        shape would resize the drawn image instead of zooming it; the
        rectangle is therefore widened about its center, along whichever side
        is short, until it has the shape of the current view.
        軸は走査の画素の縦横比を保つため、別の形の範囲を与えると、拡大ではなく
        描画する画像の大きさが変わってしまう。そこで矩形を、短いほうの辺に沿って
        中心から広げ、現在の表示と同じ形にする。
        """
        x0, x1 = self.ax.get_xlim()
        y0, y1 = self.ax.get_ylim()
        view_ratio = abs(x1 - x0) / max(abs(y1 - y0), 1e-12)
        width = max(abs(xb - xa), 1.0)
        height = max(abs(yb - ya), 1.0)
        if width / height < view_ratio:
            width = height * view_ratio
        else:
            height = width / view_ratio
        cx, cy = (xa + xb) / 2.0, (ya + yb) / 2.0
        # The limits keep their present direction: row 0 stays at the top.
        # 範囲の向きは今のまま保つ。行 0 は上のままである。
        x_sign = 1.0 if x1 >= x0 else -1.0
        y_sign = 1.0 if y1 >= y0 else -1.0
        self.ax.set_xlim(cx - x_sign * width / 2.0, cx + x_sign * width / 2.0)
        self.ax.set_ylim(cy - y_sign * height / 2.0, cy + y_sign * height / 2.0)
        self.canvas.draw_idle()

    def _schedule_render(self) -> None:
        """
        Redraw the layers shortly, once for any number of requests.
        少し後にレイヤーを描き直す。要求が何度あっても 1 回だけ描く。
        """
        if self._render_job is None:
            self._render_job = self.after(RENDER_DELAY_MS, self._render)

    def _render(self) -> None:
        """
        Draw the visible layers in stack order.
        表示するレイヤーを、重なりの順に描く。

        Neighbouring image layers are composited into one image; a line or
        point layer between two of them splits the run, so it is drawn above
        the images below it and under the images above it.
        隣り合う画像のレイヤーは 1 枚の画像に合成する。その間に線や点のレイヤーが
        あれば、そこで合成を区切る。こうして線や点は、下の画像の上、上の画像の下に
        描かれる。
        """
        self._render_job = None
        for artist in self._artists:
            artist.remove()
        self._artists = []
        self._kink_artists = None
        self._raster_groups = []
        if self.session is None:
            self.minimap.show_levels(None, 1.0)
            self.canvas.draw_idle()
            return
        # The overview always shows the background-corrected image, shown or
        # hidden; it is drawn again only when that image was replaced.
        # 縮小図は、表示・非表示によらず、常に背景補正画像を示す。描き直すのは、
        # その画像が置き換わったときだけである。
        calibrated = self._layer(LAYER_CALIBRATED)
        self.minimap.show_levels(None if calibrated is None else calibrated.data,
                                 self.session.pixel_aspect)

        zorder = 1
        run: List[Layer] = []

        def flush() -> None:
            nonlocal zorder
            if not run:
                return
            rgba = composite_rasters(run, self._shape)
            image = self.ax.imshow(
                rgba, interpolation="nearest",
                aspect=self.session.pixel_aspect, zorder=zorder)
            # The toolbar would otherwise append the composited color under
            # the pointer to the coordinate readout.
            # こうしないと、ツールバーが座標表示の後ろに、ポインタの下の合成後の
            # 色を付け足してしまう。
            image.mouseover = False
            self._artists.append(image)
            self._raster_groups.append((image, list(run), rgba))
            zorder += 1
            run.clear()

        for layer in reversed(self.layers):
            if not layer.visible or layer.opacity <= 0.0:
                continue
            if layer.is_raster:
                run.append(layer)
                continue
            flush()
            if layer.kind == KIND_LINES:
                lines = LineCollection(
                    layer.data, colors=[layer.color],
                    linewidths=CENTERLINE_WIDTH_PT, alpha=layer.opacity,
                    zorder=zorder)
                self.ax.add_collection(lines, autolim=False)
                self._artists.append(lines)
            else:
                kink_x, kink_y = layer.data["kinks"]
                unjudged_x, unjudged_y = layer.data["unjudged"]
                # A kink is a filled marker; a bend that was not judged is a
                # hollow one in the same color.
                # キンクは塗りつぶした印、判定しなかった折れは同じ色の中抜きの印。
                unjudged_artist, = self.ax.plot(
                    unjudged_x, unjudged_y, linestyle="none", marker="o",
                    markersize=KINK_MARKER_PT, markerfacecolor="none",
                    markeredgecolor=layer.color, markeredgewidth=1.4,
                    alpha=layer.opacity, zorder=zorder)
                kink_artist, = self.ax.plot(
                    kink_x, kink_y, linestyle="none", marker="o",
                    markersize=KINK_MARKER_PT, markerfacecolor=layer.color,
                    markeredgecolor="black", markeredgewidth=0.8,
                    alpha=layer.opacity, zorder=zorder)
                self._artists.extend([unjudged_artist, kink_artist])
                self._kink_artists = (unjudged_artist, kink_artist)
            zorder += 1
        flush()
        self._draw_arms()

    def _repaint_region(self, key: str, region: Tuple[int, int, int, int]) -> None:
        """
        Redraw the part of the image a brush stroke changed on one layer.
        ブラシのストロークが 1 枚のレイヤーで変えた、画像の一部を描き直す。

        Parameters
        ----------
        key
            Key of the painted layer.
            塗ったレイヤーのキー。
        region
            ``(row_start, row_stop, column_start, column_stop)`` the stroke
            changed.
            ストロークが変えた
            ``(row_start, row_stop, column_start, column_stop)``。

        Notes
        -----
        Only that region of the image the layer is composited into is
        composited again, which is what lets the brush keep up with the
        pointer on a large scan. A layer that is not drawn changes nothing on
        screen.
        そのレイヤーを合成している画像の、その領域だけを合成し直す。大きな走査でも
        ブラシがポインタに遅れないのは、このためである。描いていないレイヤーは、
        画面を何も変えない。
        """
        for image, layers, rgba in self._raster_groups:
            if any(layer.key == key for layer in layers):
                rgba[region[0]:region[1], region[2]:region[3]] = composite_rasters(
                    layers, self._shape, region)
                image.set_data(rgba)
                self.canvas.draw_idle()
                return

    def _draw_arms(self) -> None:
        """
        Draw the arm ends of the chosen kink, above every layer.
        選んだキンクの腕の端を、すべてのレイヤーの上に描く。

        The two lines are the two arms: each runs between the points of the
        fiber's line it is read at, from its start beside the kink to its end,
        so what is drawn is what is measured, and the stretch next to the kink
        that no arm covers stays visible as the gap between them. Ends a
        person has not placed are drawn dashed and hollow: they are where a
        drag would start, not what the kink's angle was read with.
        2 本の線は 2 本の腕である。それぞれ、キンクのそばの始点から端まで、腕を読む
        繊維の線の点どうしを結ぶ。描いたものが、測ったものである。どちらの腕も
        覆わないキンクのすぐ隣の区間は、2 本の間のすき間として見える。人がまだ置いて
        いない端は、破線と中抜きで描く。それはドラッグの出発点であり、キンクの角度を
        読んだ位置ではない。
        """
        for artist in self._arm_artists:
            artist.remove()
        self._arm_artists = []
        shown = self._shown_arms()
        if shown is not None:
            _angle, points, by_hand = shown
            # First end, start of the first arm, a break, start of the second
            # arm, second end: one artist drawing both arms.
            # 1 つ目の端、1 本目の腕の始点、切れ目、2 本目の腕の始点、2 つ目の端。
            # 1 つの描画要素で両方の腕を描く。
            xs = [points[0][0], points[1][0], np.nan, points[2][0], points[3][0]]
            ys = [points[0][1], points[1][1], np.nan, points[2][1], points[3][1]]
            line, = self.ax.plot(
                xs, ys, color=ARM_COLOR, linewidth=ARM_LINE_WIDTH_PT,
                linestyle="-" if by_hand else "--", zorder=1000)
            ends, = self.ax.plot(
                [xs[0], xs[4]], [ys[0], ys[4]], linestyle="none", marker="o",
                markersize=ARM_END_MARKER_PT,
                markerfacecolor=ARM_COLOR if by_hand else "none",
                markeredgecolor="black" if by_hand else ARM_COLOR,
                markeredgewidth=1.0 if by_hand else 1.6, zorder=1001)
            ring, = self.ax.plot(
                [self._selected_kink[0]], [self._selected_kink[1]],
                linestyle="none", marker="o", markersize=KINK_MARKER_PT + 7.0,
                markerfacecolor="none", markeredgecolor=ARM_COLOR,
                markeredgewidth=1.4, zorder=1001)
            # A black edge sets the arms apart from the centerline they run
            # along and from the bright fibers of the height image.
            # 黒い縁取りで、腕が沿って走る中心線や、高さ画像の明るい繊維から腕を
            # 見分けられるようにする。
            line.set_path_effects([
                patheffects.Stroke(linewidth=ARM_LINE_WIDTH_PT + 2.0, foreground="black"),
                patheffects.Normal()])
            for marks in (ends, ring):
                marks.set_path_effects([
                    patheffects.Stroke(linewidth=3.4, foreground="black"),
                    patheffects.Normal()])
            self._arm_artists = [line, ends, ring]
        self.canvas.draw_idle()

    def _shown_arms(self) -> Optional[Tuple[float, List[Tuple[float, float]], bool]]:
        """
        Return what `_draw_arms` draws for the chosen kink, or ``None``.
        選んだキンクについて `_draw_arms` が描く内容を返す。無ければ ``None``。

        Returns
        -------
        tuple or None
            ``(angle, points, by_hand)``: the angle between the arms in
            radians, the four line points the arms run between (first end,
            start of the first arm, start of the second arm, second end), and
            whether the ends were placed by a person or are being dragged.
            ``None`` unless the kink-editing tool is chosen, a kink is chosen
            and the kink layer is shown.
            ``(angle, points, by_hand)``。腕の間の角度（ラジアン）、腕が結ぶ線の
            4 点（1 つ目の端、1 本目の腕の始点、2 本目の腕の始点、2 つ目の端）、端が
            人の置いたものか、ドラッグ中かどうか。キンク編集のツールが選ばれ、
            キンクが選ばれ、キンクのレイヤーが表示されている場合以外は ``None``。
        """
        layer = self._layer(LAYER_KINKS)
        if (self.editor is None or self._selected_kink is None
                or self.tool_var.get() != TOOL_EDIT_KINK
                or layer is None or not layer.visible or layer.opacity <= 0.0):
            return None
        ends = self.editor.arm_ends(self._selected_kink)
        if ends is None:
            return None
        first, second, by_hand = ends
        if self._arm_drag is not None:
            side, target = self._arm_drag
            first, second = (target, second) if side == ARM_BEFORE else (first, target)
            by_hand = True
        measured = self.editor.measure_arms(self._selected_kink, first, second)
        if measured is None:
            return None
        return measured[0], measured[1], by_hand

    def _show_selected_kink(self) -> None:
        """
        Draw the chosen kink's arms and state its angle.
        選んだキンクの腕を描き、その角度を表示する。
        """
        self._draw_arms()
        pixel = self._selected_kink
        if pixel is None or self.editor is None:
            return
        values = self.editor.kink_values(pixel)
        if values is None:
            return
        if self._arm_drag is not None:
            shown = self._shown_arms()
            if shown is not None:
                self.status_var.set(_("内角 {angle} {unit}").format(
                    angle=f"{np.degrees(shown[0]):.1f}", unit="deg"))
        elif self.editor.angle_is_set_by_hand(pixel):
            self.status_var.set(_(
                "x={x}, y={y}、内角 {angle} {unit}（端点で決めた角度）"
            ).format(x=pixel[0], y=pixel[1],
                     angle=f"{np.degrees(values[0]):.1f}", unit="deg"))
        elif self.editor.arm_ends(pixel) is None:
            self.status_var.set(_(
                "x={x}, y={y}、内角 {angle} {unit}（解析の角度。"
                "このキンクには端点を置けません）"
            ).format(x=pixel[0], y=pixel[1],
                     angle=f"{np.degrees(values[0]):.1f}", unit="deg"))
        else:
            self.status_var.set(_(
                "x={x}, y={y}、内角 {angle} {unit}（解析の角度。"
                "破線の端点を動かすと、端点で決めた角度に置き換わります）"
            ).format(x=pixel[0], y=pixel[1],
                     angle=f"{np.degrees(values[0]):.1f}", unit="deg"))

    # ----- Pointer on the image -----

    def _toolbar_idle(self) -> bool:
        """
        Whether the toolbar's own Pan or Zoom is switched off.
        ツールバー自身の Pan・Zoom が切れているかどうか。

        While one of them is on, it owns the left drag, and a click must not
        edit as well.
        どちらかが入っている間は、左ドラッグはそれが使う。クリックで編集まで
        行ってはならない。
        """
        return getattr(getattr(self._toolbar, "mode", None), "name", "NONE") == "NONE"

    # ----- Pointer shape and brush outline -----

    def _tool_icon(self, tool: str) -> Any:
        """
        Return the image option of a tool button: its icon and its disabled copy.
        ツールボタンの image オプションを返す。アイコンと、その無効な版である。

        Returns
        -------
        tuple or str
            ``(icon, "disabled", faded)`` for ttk, or ``""`` when the files
            cannot be loaded, which leaves the button with its name alone.
            ttk 用の ``(icon, "disabled", faded)``。ファイルを読めないときは
            ``""`` で、ボタンには名前だけが表示される。
        """
        try:
            icon = tk.PhotoImage(
                master=self, file=os.path.join(TOOL_IMAGE_DIR, f"{tool}.png"))
            faded = tk.PhotoImage(
                master=self, file=os.path.join(TOOL_IMAGE_DIR, f"{tool}_disabled.png"))
        except tk.TclError:
            return ""
        # Tk forgets an image whose last Python reference is dropped.
        # Python 側の最後の参照が無くなった画像は、Tk から消える。
        self._tool_icons.extend([icon, faded])
        return (icon, "disabled", faded)

    def _resolve_cursors(self) -> None:
        """
        Find the pointer shape each tool can use on this platform.
        このプラットフォームで各ツールが使えるポインタの形を決める。

        A cursor file is tried on the canvas first, and the tool falls back
        to its Tk cursor name when Tk refuses the file. The pointer for a
        tool that cannot act is the first name of `CURSOR_BLOCKED` Tk accepts.
        まずカーソルファイルをキャンバスで試し、Tk がファイルを受け付けなければ、
        そのツールの Tk のカーソル名に切り替える。ツールが働けない間のポインタは、
        `CURSOR_BLOCKED` のうち Tk が受け付けた最初の名前にする。
        """
        widget = self.canvas.get_tk_widget()
        for tool, (filename, fallback) in TOOL_CURSORS.items():
            path = os.path.join(TOOL_IMAGE_DIR, filename).replace(os.sep, "/")
            # A one-element tuple reaches Tk as a one-element list, so a
            # path with spaces stays one word.
            # 要素 1 つのタプルは Tk に要素 1 つのリストとして渡るので、空白を含む
            # パスも 1 語のままになる。
            spec: Any = ("@" + path,)
            try:
                if not os.path.isfile(path):
                    raise tk.TclError(path)
                widget.configure(cursor=spec)
            except tk.TclError:
                spec = fallback
            self._cursor_specs[tool] = spec
        for name in CURSOR_BLOCKED:
            try:
                widget.configure(cursor=name)
            except tk.TclError:
                continue
            self._cursor_blocked = name
            break
        widget.configure(cursor="")

    def _build_brush_outline(self) -> None:
        """
        Create the artists that outline the brush at the pointer.
        ポインタの位置にブラシの輪郭を描く描画要素を作る。

        They are animated: a full redraw leaves them out, and they are drawn
        over a copy of the last full drawing (`_on_draw`), so following the
        pointer does not draw the image again.
        描画要素は animated にしてある。全体の再描画には含まれず、最後の全体描画の
        写し（`_on_draw`）の上に描く。ポインタを追うたびに画像を描き直さずに済む。
        """
        artists = []
        for color, width in zip(("black", "white"), BRUSH_OUTLINE_PT):
            outline = LineCollection(
                [], colors=[color], linewidths=width, capstyle="projecting",
                animated=True, visible=False)
            outline.set_transform(self.ax.transData)
            outline.set_clip_box(self.ax.bbox)
            artists.append(outline)
        for color, width in zip(("black", "white"), BRUSH_OUTLINE_PT):
            # The crosshair is in screen pixels, so it keeps its size at any zoom.
            # 十字は画面ピクセルで描くので、どの拡大率でも大きさが変わらない。
            cross = Line2D([], [], color=color, linewidth=width,
                           solid_capstyle="projecting", animated=True,
                           visible=False, transform=IdentityTransform())
            artists.append(cross)
        for artist in artists:
            self.fig.add_artist(artist)
        self._brush_artists = artists

    def _tool_blocked(self, tool: str) -> bool:
        """
        Whether a click with an editing tool would be refused now.
        編集のツールでクリックしても、いまは受け付けられないかどうか。

        Mirrors the checks `_begin_paint` and `_kinks_editable_now` make on a
        press, without showing their messages.
        押したときに `_begin_paint` と `_kinks_editable_now` が行う検査と同じことを、
        メッセージを出さずに調べる。
        """
        if tool in VIEW_TOOLS:
            return False
        key = self.active_layer or ""
        layer = self._layer(key)
        if (self.state is None or layer is None
                or tool not in LAYER_TOOLS.get(key, ())
                or not layer.visible or layer.opacity <= 0.0):
            return True
        return key == LAYER_KINKS and self.state.tracks_stale

    def _pointer_cursor(self, event) -> Any:
        """
        Return the pointer shape for a pointer event.
        ポインタのイベントに対するポインタの形を返す。
        """
        if (self.session is None or event is None or event.inaxes is not self.ax
                or event.xdata is None):
            return ""
        if self._pan is not None or self._space_held:
            return self._cursor_specs.get(TOOL_PAN, "")
        tool = self.tool_var.get()
        if tool in VIEW_TOOLS:
            return self._cursor_specs.get(tool, "")
        if self._busy:
            return CURSOR_BUSY
        if self._tool_blocked(tool):
            return self._cursor_blocked
        if tool in BRUSH_TOOLS:
            return CURSOR_HIDDEN
        return self._cursor_specs.get(tool, "")

    def _set_cursor(self, spec: Any) -> None:
        """
        Set the pointer shape over the image when it differs from the one shown.
        画像の上のポインタの形を、表示中のものと違うときだけ設定する。
        """
        if spec == self._cursor_shown:
            return
        widget = self.canvas.get_tk_widget()
        try:
            widget.configure(cursor=spec)
        except tk.TclError:
            spec = ""
            widget.configure(cursor=spec)
        self._cursor_shown = spec

    def _update_pointer(self, event) -> None:
        """
        Show the pointer shape of the chosen tool, and the brush outline for a brush.
        選んだツールのポインタの形を表示し、ブラシならその輪郭も描く。
        """
        spec = self._pointer_cursor(event)
        self._set_cursor(spec)
        self._draw_brush((event.x, event.y) if spec == CURSOR_HIDDEN else None)

    def _draw_brush(self, position: Optional[Tuple[float, float]]) -> None:
        """
        Outline the pixels a dab of the brush would paint, or hide the outline.
        ブラシを 1 回置いたときに塗られる画素を縁取る。または輪郭を隠す。

        Parameters
        ----------
        position
            Screen position of the pointer to outline the brush at, or
            ``None`` to hide it.
            ブラシを縁取るポインタの画面上の位置。隠す場合は ``None``。
        """
        self._brush_at = position
        if not self._brush_artists:
            return
        if position is None:
            if not any(artist.get_visible() for artist in self._brush_artists):
                return
            for artist in self._brush_artists:
                artist.set_visible(False)
            self._blit_brush(None)
            return
        cx, cy = float(position[0]), float(position[1])
        # Read through the current view, which a zoom may have changed since
        # the pointer last moved.
        # 現在の表示を通して読む。ポインタが最後に動いてから、ズームで表示が
        # 変わっていることがあるためである。
        x, y = self.ax.transData.inverted().transform((cx, cy))
        diameter = self._brush_diameter()
        x, y = snap_brush_center(float(x), float(y), diameter)
        found = brush_footprint(x, y, diameter, self._shape)
        segments = (footprint_outline(*found) if found is not None
                    else np.zeros((0, 2, 2)))
        inner, outer = BRUSH_CROSS_PX
        nan = float("nan")
        cross_x = [cx - outer, cx - inner, nan, cx + inner, cx + outer, nan,
                   cx, cx, nan, cx, cx]
        cross_y = [cy, cy, nan, cy, cy, nan,
                   cy - outer, cy - inner, nan, cy + inner, cy + outer]
        for outline in self._brush_artists[:2]:
            outline.set_segments(segments)
        for cross in self._brush_artists[2:]:
            cross.set_data(cross_x, cross_y)
        for artist in self._brush_artists:
            artist.set_visible(True)
        corners = [(cx - outer, cy - outer), (cx + outer, cy + outer)]
        if len(segments):
            screen = self.ax.transData.transform(segments.reshape(-1, 2))
            corners += [tuple(screen.min(axis=0)), tuple(screen.max(axis=0))]
        corners = np.asarray(corners, dtype=np.float64)
        pad = 4.0
        self._blit_brush(Bbox.from_extents(
            corners[:, 0].min() - pad, corners[:, 1].min() - pad,
            corners[:, 0].max() + pad, corners[:, 1].max() + pad))

    def _blit_brush(self, box) -> None:
        """
        Draw the brush outline over the last full drawing, on the screen only.
        ブラシの輪郭を、最後の全体描画の上に、画面だけに描く。

        Parameters
        ----------
        box
            Screen box the outline now covers, or ``None`` when it is hidden.
            The box it covered before is redrawn too, which erases it there.
            輪郭がいま覆う画面上の範囲。隠した場合は ``None``。以前に覆っていた
            範囲も描き直し、そこにあった輪郭を消す。
        """
        background = self._brush_background
        if background is None:
            return
        boxes = [b for b in (box, self._brush_box) if b is not None]
        self._brush_box = box
        if not boxes:
            return
        region = Bbox.intersection(Bbox.union(boxes), self.fig.bbox)
        self.canvas.restore_region(background)
        for artist in self._brush_artists:
            if artist.get_visible():
                self.fig.draw_artist(artist)
        if region is not None:
            self.canvas.blit(region)

    def _on_draw(self, _event) -> None:
        """
        Keep a copy of each full drawing, and draw the brush outline over it.
        全体を描くたびにその写しを取り、その上にブラシの輪郭を描く。

        The outline is drawn again once the drawing is on the screen, from the
        pointer's screen position: a zoom or a pan changes which pixels lie
        under the pointer.
        輪郭は、全体描画が画面に出たあと、ポインタの画面上の位置から描き直す。
        ズームや表示の移動で、ポインタの下にある画素が変わるためである。
        """
        self._brush_background = self.canvas.copy_from_bbox(self.fig.bbox)
        self._brush_box = None
        if self._after_draw_job is None and (
                self._brush_at is not None or self._cursor_shown != ""):
            self._after_draw_job = self.after_idle(self._after_draw)

    def _after_draw(self) -> None:
        """
        Restore the pointer shape and redraw the brush outline after a full drawing.
        全体の描画のあと、ポインタの形を戻し、ブラシの輪郭を描き直す。

        A drawing that starts more than a second after the previous one shows
        matplotlib's wait cursor and then sets the plain arrow, whatever the
        tool, so the tool's shape is set again here.
        前回から 1 秒以上あとに始まる描画では、matplotlib が待ち状態のカーソルを
        表示し、そのあとツールによらず通常の矢印にする。そこで、ここでツールの形を
        設定し直す。
        """
        self._after_draw_job = None
        try:
            self.canvas.get_tk_widget().configure(cursor=self._cursor_shown)
        except tk.TclError:
            self._cursor_shown = ""
        if self._brush_at is not None:
            self._draw_brush(self._brush_at)

    def _focus_image(self, _event) -> None:
        """
        Give the image the keyboard focus when the pointer enters it.
        ポインタが画像に入ったとき、画像にキーボードのフォーカスを渡す。

        The focus stays where a text is being entered (the editor's name, the
        brush size), so the space bar and the brackets type there instead.
        It also keeps the space bar from pressing a button that last had the
        focus while the pointer is over the image.
        文字を入力している所（編集者の名前、ブラシの太さ）にあるフォーカスは
        動かさない。そこではスペースキーや角かっこが文字として入力される。また、
        ポインタが画像の上にある間に、最後にフォーカスを持っていたボタンを
        スペースキーが押してしまうことも防ぐ。
        """
        try:
            focus = self.focus_get()
        except (KeyError, tk.TclError):
            focus = None
        if isinstance(focus, (tk.Entry, ttk.Entry, tk.Spinbox, tk.Text)):
            return
        self.canvas.get_tk_widget().focus_set()

    def _on_space_press(self, _event) -> str:
        """
        Let the left button move the view while the space bar is held.
        スペースキーを押している間、左ボタンで表示を動かせるようにする。

        Held down, the key repeats its press, which changes nothing more.
        押し続けるとキーの押下が繰り返されるが、それ以上は何も変えない。
        """
        if not self._space_held:
            self._space_held = True
            if self._last_pointer_event is not None:
                self._update_pointer(self._last_pointer_event)
        return "break"

    def _on_space_release(self, _event) -> None:
        """
        Give the left button back to the chosen tool when the space bar is released.
        スペースキーを離したとき、左ボタンを選んだツールに戻す。

        Also called when the image loses the focus, whose release would then
        never arrive. A drag already started goes on until the button is
        released.
        画像がフォーカスを失ったときにも呼ぶ。そのときは、キーを離したことが
        届かないためである。すでに始まったドラッグは、ボタンを離すまで続く。
        """
        if self._space_held:
            self._space_held = False
            if self._last_pointer_event is not None:
                self._update_pointer(self._last_pointer_event)

    def _step_brush(self, step: int) -> str:
        """
        Make the brush one pixel thinner or thicker from the keyboard.
        キーボードから、ブラシを 1 画素細く、または太くする。

        Parameters
        ----------
        step
            -1 for the ``[`` key, +1 for the ``]`` key.
            ``[`` キーなら -1、``]`` キーなら +1。
        """
        if str(self.brush_spin.cget("state")) == tk.DISABLED:
            return "break"
        diameter = int(round(self._brush_diameter())) + int(step)
        diameter = min(max(diameter, BRUSH_RANGE_PX[0]), BRUSH_RANGE_PX[1])
        self.brush_var.set(str(diameter))
        if self._brush_at is not None:
            self._draw_brush(self._brush_at)
        return "break"

    def _on_leave(self, _event) -> None:
        """
        Hide the brush outline and restore the pointer when it leaves the image.
        ポインタが画像を離れたとき、ブラシの輪郭を隠し、ポインタの形を元に戻す。
        """
        if self._pan is None and self._zoom_from is None:
            self._set_cursor("")
            self._draw_brush(None)

    def _pick_radius(self) -> float:
        """
        Distance in image pixels within which a click reaches a pixel or a mark.
        クリックが画素や印に届く距離（画像の画素単位）。
        """
        inverse = self.ax.transData.inverted()
        left = inverse.transform((0.0, 0.0))
        right = inverse.transform((PICK_RADIUS_SCREEN_PX, 0.0))
        return max(abs(float(right[0] - left[0])), PICK_RADIUS_MIN_IMAGE_PX)

    def _kinks_editable_now(self) -> bool:
        """
        Whether a click may change the kinks, saying why not when it may not.
        クリックでキンクを変更できるかどうか。できないときは理由を表示する。
        """
        if self.editor is None or self.active_layer != LAYER_KINKS:
            return False
        layer = self._layer(LAYER_KINKS)
        if layer is None or not layer.visible or layer.opacity <= 0.0:
            self._warn(_("キンクのレイヤーが非表示です。表示してから編集してください。"))
            return False
        if self.state is not None and self.state.tracks_stale:
            # A kink sits on a fiber pixel, and the fibers of the changed
            # skeleton are not traced yet.
            # キンクは繊維の画素の上に置く。変更したスケルトンの繊維は、まだ追跡
            # されていない。
            self._warn(_(
                "細線化画像が変わったので、繊維を追跡し直しています。少し待ってください。"))
            return False
        return True

    def _brush_diameter(self) -> float:
        """
        Return the brush diameter entered, in whole pixels within its range.
        入力されたブラシの直径を、範囲内の整数の画素で返す。

        A whole number, so that it is odd or even and the brush is centered on
        the pixel grid accordingly (`snap_brush_center`).
        整数にするのは、奇数か偶数かが決まり、それに応じてブラシの中心を画素の
        格子に置けるようにするためである（`snap_brush_center`）。
        """
        try:
            diameter = float(self.brush_var.get())
        except ValueError:
            diameter = float(DEFAULT_BRUSH_PX)
        diameter = min(max(diameter, BRUSH_RANGE_PX[0]), BRUSH_RANGE_PX[1])
        return float(int(round(diameter)))

    def _begin_paint(self, tool: str, x: float, y: float) -> None:
        """
        Start a brush stroke on the chosen mask layer.
        選んだマスクのレイヤーで、ブラシのストロークを始める。
        """
        key = self.active_layer
        layer = self._layer(key or "")
        if layer is None or tool not in LAYER_TOOLS.get(key or "", ()):
            return
        if not layer.visible or layer.opacity <= 0.0:
            self._warn(_(
                "{layer} が非表示です。表示してから編集してください。"
            ).format(layer=layer_label(key)))
            return
        self.status_var.set("")
        self.state.begin_stroke(key, tool == TOOL_PENCIL)
        self._stroke_at = snap_brush_center(x, y, self._brush_diameter())
        self._paint_to(x, y)

    def _paint_to(self, x: float, y: float) -> None:
        """
        Paint from where the stroke last was to a pointer position.
        ストロークが最後にあった位置から、ポインタの位置まで塗る。

        Both ends are brush centers on the pixel grid (`snap_brush_center`),
        so a stroke paints what the outline showed along the way.
        両端は、画素の格子に置いたブラシの中心（`snap_brush_center`）である。
        ストロークは、途中で輪郭が示したとおりに塗る。
        """
        diameter = self._brush_diameter()
        x, y = snap_brush_center(x, y, diameter)
        x0, y0 = self._stroke_at
        region = self.state.paint(x0, y0, x, y, diameter)
        self._stroke_at = (x, y)
        if region is not None:
            self._repaint_region(self.active_layer, region)

    def _on_press(self, event) -> None:
        """
        Start a view drag, or apply the chosen tool where the pointer is.
        表示を動かすドラッグを始める、または選んだツールをポインタの位置で使う。
        """
        if (event.inaxes is not self.ax or self.session is None
                or event.xdata is None or event.ydata is None
                or not self._toolbar_idle()):
            return
        tool = self.tool_var.get()
        if event.button in (2, 3) or (
                event.button == 1 and (tool == TOOL_PAN or self._space_held)):
            self._pan = (event.x, event.y, self.ax.transData.inverted(),
                         self.ax.get_xlim(), self.ax.get_ylim())
            self._update_pointer(event)
            return
        if event.button == 1 and tool == TOOL_ZOOM:
            self._zoom_from = (event.x, event.y, event.xdata, event.ydata)
            return
        if event.button != 1 or tool in VIEW_TOOLS or self.state is None or self._busy:
            return
        if tool in (TOOL_PENCIL, TOOL_ERASER):
            self._begin_paint(tool, event.xdata, event.ydata)
            return
        if not self._kinks_editable_now():
            return
        if tool == TOOL_ADD_KINK:
            self.add_kink_at(event.xdata, event.ydata)
        elif tool == TOOL_ERASE_KINK:
            self.erase_mark_at(event.xdata, event.ydata)
        elif tool == TOOL_MOVE_KINK:
            found = self.editor.nearest_mark(
                event.xdata, event.ydata, self._pick_radius(), kinks_only=True)
            if found is None:
                self._warn(_("動かすキンクの上で押してください。"))
            else:
                self._move_source = self._move_target = found[1]
        elif tool == TOOL_EDIT_KINK:
            side = self._arm_end_at(event.xdata, event.ydata)
            if side is not None:
                ends = self.editor.arm_ends(self._selected_kink)
                self._arm_drag = (side, ends[side])
                self._arm_drag_from = ends[side]
                return
            found = self.editor.nearest_mark(
                event.xdata, event.ydata, self._pick_radius(), kinks_only=True)
            self._selected_kink = None if found is None else found[1]
            if found is None:
                self._warn(_("角度を決めるキンクをクリックしてください。"))
            self._show_selected_kink()

    def _arm_end_at(self, x: float, y: float) -> Optional[int]:
        """
        Return which drawn arm end of the chosen kink a position is on.
        ある位置が、選んだキンクの描かれた腕の端のどちらの上にあるかを返す。

        Returns
        -------
        int or None
            `ARM_BEFORE` or `ARM_AFTER`, or ``None`` when the position is on
            neither, or no arms are drawn.
            `ARM_BEFORE` または `ARM_AFTER`。どちらの上にも無い、または腕を描いて
            いなければ ``None``。
        """
        shown = self._shown_arms()
        if shown is None:
            return None
        points = shown[1]
        aspect = self.session.pixel_aspect
        distances = [
            float(np.hypot(points[i][0] - x, (points[i][1] - y) * aspect))
            for i in (0, 3)
        ]
        side = ARM_BEFORE if distances[0] <= distances[1] else ARM_AFTER
        return side if distances[side] <= self._pick_radius() else None

    def _on_motion(self, event) -> None:
        """
        Follow the pointer during a drag of the view, a kink or an arm end.
        表示・キンク・腕の端のいずれかのドラッグの間、ポインタを追う。
        """
        self._last_pointer_event = event
        if self._pan is not None:
            x0, y0, inverse, xlim, ylim = self._pan
            start = inverse.transform((x0, y0))
            now = inverse.transform((event.x, event.y))
            dx, dy = float(now[0] - start[0]), float(now[1] - start[1])
            self.ax.set_xlim(xlim[0] - dx, xlim[1] - dx)
            self.ax.set_ylim(ylim[0] - dy, ylim[1] - dy)
            self.canvas.draw_idle()
            return
        if self._zoom_from is not None:
            self._toolbar.draw_rubberband(
                event, self._zoom_from[0], self._zoom_from[1], event.x, event.y)
            return
        self._update_pointer(event)
        if self.editor is None or event.inaxes is not self.ax or event.xdata is None:
            return
        if self._stroke_at is not None:
            self._paint_to(event.xdata, event.ydata)
            return
        if self._arm_drag is not None and self._selected_kink is not None:
            side, target = self._arm_drag
            pixel = self.editor.nearest_arm_pixel(
                self._selected_kink, side, event.xdata, event.ydata)
            if pixel is not None and pixel != target:
                self._arm_drag = (side, pixel)
                self._show_selected_kink()
            return
        if self._move_source is None:
            return
        pixel = self.editor.nearest_track_pixel(
            event.xdata, event.ydata, self._pick_radius())
        if pixel is not None and pixel != self._move_target:
            self._move_target = pixel
            self._sync_kinks()

    def _on_release(self, event) -> None:
        """
        End a view drag or a zoom, or drop a dragged kink or arm end where it was shown.
        表示を動かすドラッグやズームを終える。または、ドラッグ中のキンクや腕の端を、
        最後に示した位置に置く。

        With the zoom tool, a left click zooms in and a right click zooms out
        about the pointer, and a left drag shows the rectangle dragged.
        ズームのツールでは、左クリックでポインタの位置を中心に拡大し、右クリックで
        縮小する。左ボタンのドラッグでは、囲んだ矩形を表示する。
        """
        if self._pan is not None:
            x0, y0 = self._pan[0], self._pan[1]
            self._pan = None
            clicked = float(np.hypot(event.x - x0, event.y - y0)) <= CLICK_TOLERANCE_PX
            if (clicked and event.button == 3 and self.tool_var.get() == TOOL_ZOOM
                    and event.inaxes is self.ax and event.xdata is not None):
                self._zoom_about(event.xdata, event.ydata, ZOOM_CLICK_FACTOR)
            self._update_pointer(event)
            return
        if self._zoom_from is not None:
            x0, y0, xa, ya = self._zoom_from
            self._zoom_from = None
            self._toolbar.remove_rubberband()
            if float(np.hypot(event.x - x0, event.y - y0)) <= CLICK_TOLERANCE_PX:
                self._zoom_about(xa, ya, 1.0 / ZOOM_CLICK_FACTOR)
            else:
                xb, yb = self.ax.transData.inverted().transform((event.x, event.y))
                self._zoom_to_rectangle(xa, ya, float(xb), float(yb))
            return
        if self.editor is None:
            return
        if self._stroke_at is not None:
            key = self.active_layer
            setting = self.tool_var.get() == TOOL_PENCIL
            self._stroke_at = None
            if self.state.end_stroke():
                message = (_("{layer} に画素を加えました。") if setting
                           else _("{layer} から画素を除きました。"))
                self._log(message.format(layer=layer_label(key)))
                self._refresh_rows()
                self._update_controls()
                self._schedule_retrace()
            return
        if self._arm_drag is not None:
            side, target = self._arm_drag
            self._arm_drag = None
            pixel = self._selected_kink
            # A press released where it began moves nothing: a kink keeps the
            # angle it has until one of its ends is actually moved.
            # 押した位置で離した場合は何も動かさない。キンクは、端のどちらかが実際に
            # 動くまで、いまの角度を保つ。
            if (pixel is not None and target != self._arm_drag_from
                    and self.state.set_arm(pixel, side, target)):
                self._log(_("キンクの角度を設定: {detail}").format(
                    detail=self._describe_kink(pixel)))
            self._after_edit()
            return
        if self._move_source is None:
            return
        source, target = self._move_source, self._move_target
        self._move_source = self._move_target = None
        if target is not None and target != source:
            if self.state.move_kink(source, target):
                self._log(_("キンクを移動: x={x}, y={y} → {detail}").format(
                    x=source[0], y=source[1], detail=self._describe_kink(target)))
                self.status_var.set("")
            else:
                self._warn(_("そこへはキンクを動かせません。"))
        self._after_edit()

    # ----- Editing kinks -----

    def _describe_kink(self, pixel: Tuple[int, int]) -> str:
        """
        Describe a kink by its pixel, its interior angle and its arm ends.
        キンクを、その画素・内角・腕の端で文章にする。
        """
        angle, _excess = self.editor.kink_values(pixel)
        text = _("x={x}, y={y}、内角 {angle} {unit}").format(
            x=pixel[0], y=pixel[1], angle=f"{np.degrees(angle):.1f}", unit="deg")
        ends = self.editor.arm_ends(pixel)
        if ends is not None and ends[2]:
            text += _("、端点 ({x1}, {y1}) と ({x2}, {y2})").format(
                x1=ends[0][0], y1=ends[0][1], x2=ends[1][0], y2=ends[1][1])
        return text

    def _sync_kinks(self) -> None:
        """
        Draw the kink layer from the editor's current marks.
        エディタの現在の印から、キンクのレイヤーを描く。
        """
        layer = self._layer(LAYER_KINKS)
        if layer is None or self.editor is None:
            return
        layer.data = kink_layer_data(self.editor, self._move_source, self._move_target)
        if self._kink_artists is None or self._render_job is not None:
            self._schedule_render()
            return
        unjudged_artist, kink_artist = self._kink_artists
        unjudged_artist.set_data(*layer.data["unjudged"])
        kink_artist.set_data(*layer.data["kinks"])
        self._draw_arms()

    def _after_edit(self) -> None:
        """
        Redraw the kinks and update the controls after a change.
        変更のあと、キンクを描き直し、操作欄を更新する。
        """
        # A change can remove the chosen kink (an erase, a move, an undo).
        # 変更によって、選んでいたキンクが無くなることがある（消去・移動・元に戻す）。
        if (self._selected_kink is not None and self.editor is not None
                and self.editor.kink_values(self._selected_kink) is None):
            self._selected_kink = None
        self._sync_kinks()
        if self._selected_kink is not None and self.tool_var.get() == TOOL_EDIT_KINK:
            self._show_selected_kink()
        self._refresh_rows()
        self._update_controls()

    def add_kink_at(self, x: float, y: float) -> bool:
        """
        Put a kink on the fiber pixel nearest an image position.
        画像上の位置に最も近い繊維の画素に、キンクを置く。

        Parameters
        ----------
        x, y
            Position in image pixels.
            画像の画素単位の位置。

        Returns
        -------
        bool
            Whether a kink was added.
            キンクを追加したかどうか。
        """
        if self.editor is None:
            return False
        pixel = self.editor.nearest_track_pixel(x, y, self._pick_radius())
        if pixel is None:
            self._warn(_("繊維（細線化画像の線）の上をクリックしてください。"))
            return False
        if not self.state.add_kink(pixel):
            self._warn(_("そこにはキンクを置けません。"))
            return False
        self.status_var.set("")
        self._log(_("キンクを追加: {detail}").format(detail=self._describe_kink(pixel)))
        self._after_edit()
        return True

    def erase_mark_at(self, x: float, y: float) -> bool:
        """
        Remove the kink, or the bend that was not judged, nearest a position.
        ある位置に最も近いキンク、または判定しなかった折れを除く。

        Parameters
        ----------
        x, y
            Position in image pixels.
            画像の画素単位の位置。

        Returns
        -------
        bool
            Whether a mark was removed.
            印を除いたかどうか。
        """
        if self.editor is None:
            return False
        found = self.editor.nearest_mark(x, y, self._pick_radius())
        if found is None:
            self._warn(_("消す印の上をクリックしてください。"))
            return False
        kind, pixel = found
        if not self.state.remove_mark(pixel):
            return False
        self.status_var.set("")
        message = (_("キンクを消去: x={x}, y={y}") if kind == MARK_KINK
                   else _("判定しなかった折れを消去: x={x}, y={y}"))
        self._log(message.format(x=pixel[0], y=pixel[1]))
        self._after_edit()
        return True

    def on_undo(self) -> None:
        """
        Take back the last change to the kinks.
        キンクへの直前の変更を取り消す。
        """
        if self.state is not None and not self._busy and self.state.undo():
            self._log(_("元に戻しました。"))
            self._after_state_change()

    def on_redo(self) -> None:
        """
        Apply the last undone change again.
        直前に取り消した変更をやり直す。
        """
        if self.state is not None and not self._busy and self.state.redo():
            self._log(_("やり直しました。"))
            self._after_state_change()

    # ----- Running stages again -----

    def on_run_stage(self, stage: str) -> None:
        """
        Open a stage's settings dialog, or run the stage after a confirmation.
        段の設定ダイアログを開く。または、確認のあとに段を実行する。

        Parameters
        ----------
        stage
            One of `bundle_edit.STAGE_RESULT`.
            `bundle_edit.STAGE_RESULT` のいずれか。

        Notes
        -----
        A stage of `DIALOG_STAGES` runs when its dialog is accepted. Any other
        stage asks first every time, saying what its result replaces
        (`rerun_confirmation`), so a click never replaces a result unseen.
        `DIALOG_STAGES` の段は、そのダイアログで実行を選ぶと動く。それ以外の段は、
        毎回先に確認し、その結果が何を置き換えるかを伝える（`rerun_confirmation`）。
        クリックしただけで、結果が知らないうちに置き換わることはない。
        """
        state = self.state
        if state is None or self._busy or not state.can_run(stage):
            return
        result = STAGE_RESULT[stage]
        if stage in DIALOG_STAGES:
            recorded = (self.session.params if self.session is not None
                        and self.session.params is not None else ProcParams())
            ParamsDialog(self, stage, state.params, recorded, result in state.edited)
            return
        if not messagebox.askokcancel(
                _("確認"), rerun_confirmation(stage, result in state.edited),
                icon=messagebox.WARNING, parent=self):
            return
        self.run_stage(stage)

    def run_stage(self, stage: str) -> None:
        """
        Run a stage again on the results as they stand.
        現在の結果に対して、段を再実行する。

        The stage runs in a worker thread and its result is taken over when it
        arrives; the caller has already asked whatever it replaces may be
        replaced.
        段はワーカースレッドで動き、結果は届いたときに取り込む。置き換えてよいかは、
        呼び出し側がすでに確認している。
        """
        state = self.state
        if state is None or self._busy or not state.can_run(stage):
            return
        self.status_var.set(_("{stage} を実行しています…").format(
            stage=stage_label(stage)))
        self._start_job(self._stage_job, stage)

    def apply_stage_settings(self, stage: str, params: ProcParams) -> Optional[str]:
        """
        Take over settings a dialog returned for a stage.
        ダイアログが返した、ある段の設定を取り込む。

        Parameters
        ----------
        stage
            The stage the settings belong to.
            設定が属する段。
        params
            The settings with the dialog's values.
            ダイアログの値を入れた設定。

        Returns
        -------
        str or None
            Why the settings were refused, or ``None`` when they were taken.
            設定を受け付けなかった理由。受け付けた場合は ``None``。
        """
        if self.state is None:
            return None
        changed = params != self.state.params
        try:
            self.state.set_params(params, stage)
        except ValueError as exc:
            return str(exc)
        if changed:
            self._log(_("{stage} の設定を変更しました。").format(stage=stage_label(stage)))
        self._refresh_rows()
        self._update_controls()
        return None

    def _on_tool_chosen(self) -> None:
        """
        Clear what belonged to the tool chosen before.
        前に選んでいたツールに属していたものを消す。

        The pointer shape and the brush outline follow the new tool when the
        pointer next moves over the image.
        ポインタの形とブラシの輪郭は、次にポインタが画像の上で動いたときに、新しい
        ツールに合わせる。
        """
        self.status_var.set("")
        self._arm_drag = None
        # The arm ends are drawn only while the kink-editing tool is chosen.
        # 腕の端を描くのは、キンク編集のツールを選んでいる間だけである。
        self._show_selected_kink()
        self._draw_brush(None)

    # ----- Saving -----

    def _can_overwrite(self) -> bool:
        """
        Whether the edits may be saved over the opened bundle.
        編集を、開いているバンドルに上書き保存してよいかどうか。

        Only an edited bundle (one with a `MANUAL_EDIT_KEY` record) is saved
        over, never the bundle the analysis wrote, and only when something
        differs from what was last opened or saved. A bundle saved under
        another name is opened afterwards (`save_to`), so after a first save
        the edited bundle is the opened one.
        上書きするのは編集済みのバンドル（`MANUAL_EDIT_KEY` の記録を持つもの）だけで、
        解析が書いたバンドルには上書きしない。最後に開いた、または保存した状態から
        違いがあるときに限る。別名で保存したバンドルは保存後に開く（`save_to`）ため、
        一度保存すれば、開いているのはその編集済みのバンドルである。
        """
        current = self.state
        return (current is not None and self.session is not None
                and not self._busy and not self._loading and current.modified
                and bool(self.session.meta.get(MANUAL_EDIT_KEY)))

    def _can_save_as(self) -> bool:
        """
        Whether the edits may be saved under a name, as the save button allows.
        「名前を付けて保存…」のボタンと同じく、編集を名前を付けて保存してよいかどうか。
        """
        current = self.state
        return (current is not None and not self._busy and not self._loading
                and current.modified)

    def on_save_shortcut(self) -> None:
        """
        Handle Ctrl+S: save over an edited bundle, otherwise ask for a name.
        Ctrl+S を処理する。編集済みのバンドルには上書き保存し、それ以外は名前を尋ねる。

        An edited bundle that has changed is saved over after a confirmation
        (`on_overwrite`). A bundle the analysis wrote is never saved over, so
        its edits are saved under a name (`on_save`), as Save does for a
        document that has never been saved. Nothing happens while nothing has
        changed.
        変更のある編集済みのバンドルは、確認のうえ上書き保存する（`on_overwrite`）。
        解析が書いたバンドルには上書きしないため、その編集は名前を付けて保存する
        （`on_save`）。一度も保存していない文書に対する一般的な「上書き保存」と同じ
        動きである。変更が無いときは何もしない。
        """
        if self._can_overwrite():
            self.on_overwrite()
        elif self._can_save_as():
            self.on_save()

    def on_save_as_shortcut(self) -> None:
        """
        Handle Ctrl+Shift+S: save the edits under a name when the button allows it.
        Ctrl+Shift+S を処理する。ボタンが押せるときに、編集を名前を付けて保存する。
        """
        if self._can_save_as():
            self.on_save()

    def on_overwrite(self) -> None:
        """
        Save the edits over the opened edited bundle, after asking.
        確認のうえ、開いている編集済みのバンドルに編集を上書き保存する。
        """
        if not self._can_overwrite():
            return
        path = self.session.bundle_path
        if not messagebox.askyesno(
                _("確認"),
                _("{name} に上書き保存しますか？").format(name=os.path.basename(path)),
                parent=self):
            return
        self.save_to(path)

    def on_save(self) -> None:
        """
        Ask where to save the edited bundle and save it.
        編集したバンドルの保存先を尋ねて、保存する。
        """
        if self.editor is None or self.session is None:
            return
        default = edited_path_for(self.session.bundle_path, self.session.meta)
        path = filedialog.asksaveasfilename(
            parent=self, title=_("編集したバンドルの保存先"),
            initialdir=os.path.dirname(os.path.abspath(default)),
            initialfile=os.path.basename(default),
            defaultextension=BUNDLE_EXT,
            filetypes=[("b2z bundle", "*" + BUNDLE_EXT), ("All files", "*.*")])
        if path:
            self.save_to(path)

    def save_to(self, path: str) -> bool:
        """
        Save the edited bundle and open the saved file.
        編集したバンドルを保存し、保存したファイルを開く。

        Parameters
        ----------
        path
            Where to write the edited bundle.
            編集したバンドルの書き込み先。

        Returns
        -------
        bool
            Whether the bundle was saved.
            バンドルを保存できたかどうか。

        Notes
        -----
        The saved file is opened afterwards, so what is on screen is what is
        on disk, and a further save adds to that file's own record.
        保存のあと、保存したファイルを開く。画面にあるものがディスクにあるものと
        同じになり、次の保存は、そのファイル自身の記録に足される。
        """
        state = self.state
        if state is None or self.session is None or self._busy:
            return False
        source = os.path.abspath(self.session.bundle_path)
        if (os.path.abspath(path) == source
                and not self.session.meta.get(MANUAL_EDIT_KEY)):
            messagebox.showerror(
                _("保存エラー"),
                _("解析で書き出したバンドルには上書きできません。"
                  "別の名前で保存してください。"),
                parent=self)
            return False
        if state.stale:
            # Saved as they are, with the record naming them: the choice of
            # which stage to run again stays with the user.
            # そのまま保存し、記録にその名前を書く。どの段を再実行するかは、
            # 利用者が決める。
            names = "、".join(
                layer_label(name) for name in RESULTS if name in state.stale)
            if not messagebox.askyesno(
                    _("確認"),
                    _("次のレイヤーは、元になるレイヤーや設定が変わったあと、計算し直して"
                      "いません:\n{layers}\n\nこのまま保存しますか？（保存するバンドルには、"
                      "これらが古いことが記録されます）").format(layers=names),
                    parent=self):
                return False
        self.status_var.set(_("保存しています…"))
        self.update_idletasks()
        try:
            param_path = state.save(path, editor_name=self.editor_name_var.get())
        except Exception as exc:  # noqa: BLE001 - shown to the user as the reason
            self.status_var.set("")
            reason = f"{type(exc).__name__}: {exc}"
            self._log(_("保存できませんでした: {reason}").format(reason=reason))
            messagebox.showerror(
                _("保存エラー"),
                _("バンドルを保存できませんでした:\n{e}").format(e=reason),
                parent=self)
            return False
        self._log(_("保存: {path}").format(path=path))
        self._log(_("保存: {path}").format(path=param_path))
        self.open_bundle(path)
        return True

    # ----- Layer pane -----

    def _layer(self, key: str) -> Optional[Layer]:
        """
        Return the layer with a key, or ``None``.
        キーに対応するレイヤーを返す。無ければ ``None``。
        """
        for layer in self.layers:
            if layer.key == key:
                return layer
        return None

    def _rebuild_layer_rows(self) -> None:
        """
        Create one row per layer, topmost layer first.
        レイヤーごとに 1 行を作る。上のレイヤーから順。
        """
        for row in self._rows.values():
            row.destroy()
        self._rows = {}
        for layer in self.layers:
            self._rows[layer.key] = LayerRow(self.layer_rows_frame, self, layer)
        self._pack_layer_rows()
        self._refresh_rows()

    def _pack_layer_rows(self) -> None:
        """
        Place the rows in the order of the layer stack.
        行を、レイヤーの重なりの順に並べる。

        A row already on screen is moved within the packing order, never
        forgotten and packed again: a row that is unmapped and mapped within
        one pass of the event loop can come back with the widgets inside it
        still unmapped, which shows as a row with no name and no check box.
        すでに表示されている行は、パックの順番の中で動かす。いったん外して置き直す
        ことはしない。イベントループの 1 回の処理の中で非表示にして再表示した行は、
        中のウィジェットが非表示のまま戻ることがあり、名前もチェックボックスも無い
        行として見えてしまう。
        """
        previous: Optional[LayerRow] = None
        for layer in self.layers:
            row = self._rows[layer.key]
            options: Dict[str, Any] = {"side": tk.TOP, "fill": tk.X, "pady": (0, 4)}
            if previous is not None:
                options["after"] = previous
            else:
                packed = self.layer_rows_frame.pack_slaves()
                if packed and packed[0] is not row:
                    options["before"] = packed[0]
            row.pack_configure(**options)
            previous = row

    def select_layer(self, key: str) -> None:
        """
        Make a layer the one the tools act on.
        あるレイヤーを、ツールが働くレイヤーにする。

        Parameters
        ----------
        key
            Key of the layer. A layer outside `EDITABLE_LAYERS` is not
            selected, and neither is any layer of a bundle that cannot be
            edited.
            レイヤーのキー。`EDITABLE_LAYERS` に無いレイヤーは選ばれない。編集
            できないバンドルでは、どのレイヤーも選ばれない。
        """
        if key not in EDITABLE_LAYERS:
            self._warn(_("このレイヤーは編集できません。"))
            return
        if self.state is None:
            self._warn(_("このバンドルは表示だけできます。"))
            return
        self.active_layer = key
        self.status_var.set("")
        self._refresh_rows()
        self._update_controls()
        # The arm ends are drawn only for the kink layer's own tool.
        # 腕の端を描くのは、キンクのレイヤーのツールを使っている間だけである。
        self._draw_arms()

    def set_layer_visible(self, key: str, visible: bool) -> None:
        """
        Show or hide a layer.
        レイヤーを表示または非表示にする。
        """
        layer = self._layer(key)
        if layer is not None and layer.visible != bool(visible):
            layer.visible = bool(visible)
            self.status_var.set("")
            self._schedule_render()

    def set_layer_opacity(self, key: str, opacity: float) -> None:
        """
        Set a layer's opacity, from 0 to 1.
        レイヤーの不透明度（0〜1）を設定する。
        """
        layer = self._layer(key)
        if layer is None:
            return
        opacity = float(min(max(opacity, 0.0), 1.0))
        if layer.opacity != opacity:
            layer.opacity = opacity
            self._schedule_render()

    def move_layer(self, key: str, slot: int) -> bool:
        """
        Move a layer into a gap of the stack.
        レイヤーを、重なりのすき間へ移す。

        Parameters
        ----------
        key
            Key of the layer to move.
            移すレイヤーのキー。
        slot
            Gap to move it into, counted from the top before the move: 0 is
            above the topmost layer, ``len(layers)`` below the lowest.
            移す先のすき間。移す前の上からの番号で、0 は最も上のレイヤーの上、
            ``len(layers)`` は最も下のレイヤーの下。

        Returns
        -------
        bool
            Whether the layer changed its place.
            レイヤーの位置が変わったかどうか。
        """
        keys = [layer.key for layer in self.layers]
        if key not in keys:
            return False
        index = keys.index(key)
        slot = min(max(int(slot), 0), len(keys))
        # The gaps on either side of the row leave it where it is.
        # 行のすぐ上とすぐ下のすき間は、行を動かさない。
        if slot in (index, index + 1):
            return False
        layer = self.layers.pop(index)
        self.layers.insert(slot if slot < index else slot - 1, layer)
        self._pack_layer_rows()
        self._schedule_render()
        return True

    def begin_row_drag(self, key: str) -> None:
        """
        Start dragging a layer row.
        レイヤーの行のドラッグを始める。
        """
        self._drag_key = key
        self._drag_slot = None

    def drag_row_to(self, y_root: int) -> None:
        """
        Show where the dragged row would be dropped for a pointer height.
        ポインタの高さに対して、ドラッグ中の行を離したときに入る位置を示す。

        Parameters
        ----------
        y_root
            Pointer height in screen coordinates.
            画面座標でのポインタの高さ。
        """
        if self._drag_key is None:
            return
        rows = [self._rows[layer.key] for layer in self.layers]
        centers = [row.winfo_rooty() + row.winfo_height() / 2.0 for row in rows]
        slot = drop_slot(centers, y_root)
        self._drag_slot = slot
        frame_top = self.layer_rows_frame.winfo_rooty()
        if slot < len(rows):
            line_y = rows[slot].winfo_rooty() - frame_top - 2
        else:
            line_y = rows[-1].winfo_rooty() + rows[-1].winfo_height() - frame_top
        self._drop_line.place(x=0, y=max(line_y, 0), relwidth=1.0)
        self._drop_line.lift()

    def end_row_drag(self) -> None:
        """
        Drop the dragged row, or select its layer when it was only clicked.
        ドラッグ中の行を置く。クリックしただけなら、そのレイヤーを選ぶ。

        A press released without the row changing its place is a click on the
        layer, which selects it.
        行の位置が変わらないまま離した押下は、レイヤーへのクリックであり、その
        レイヤーを選ぶ。
        """
        key, slot = self._drag_key, self._drag_slot
        self._drag_key = None
        self._drag_slot = None
        self._drop_line.place_forget()
        if key is None:
            return
        if slot is None or not self.move_layer(key, slot):
            self.select_layer(key)

    # ----- Log and shutdown -----

    def on_save_log(self) -> None:
        """
        Save the log text through a file dialog.
        ログ本文をファイルダイアログ経由で保存する。
        """
        save_text_widget_log(
            self, self.log_text,
            initial_dir=self._last_dir,
            initialfile="bundle_editor_log.txt",
            empty_warning=True,
            log_cb=self._log,
        )

    def on_close(self) -> None:
        """
        Close the window, asking first when edits are not saved.
        ウィンドウを閉じる。保存していない編集があれば、先に確認する。
        """
        if self._discard_allowed():
            self.destroy()

    def destroy(self) -> None:
        """
        Cancel the scheduled work and destroy the window.
        予約済みの処理を取り消して、ウィンドウを破棄する。
        """
        # A redraw or a poll still scheduled would run against the destroyed
        # window and report an unknown command.
        # 予約されたままの再描画やポーリングは、破棄されたウィンドウに対して
        # 実行され、不明なコマンドとして報告されてしまう。
        self._generation += 1
        for name in ("_render_job", "_poll_job", "_retrace_after", "_after_draw_job",
                     "_minimap_job"):
            job = getattr(self, name, None)
            if job is not None:
                try:
                    self.after_cancel(job)
                except tk.TclError:
                    pass
        super().destroy()


class LayerRow(ttk.Frame):
    """
    One row of the layer pane: handle, visibility, name and opacity.
    レイヤーペインの 1 行。つまみ、表示の切り替え、名前、不透明度。

    The handle, the color swatch and the name take a press: dragged, it moves
    the layer in the stack; released in place, it selects the layer. The check
    box and the slider do neither, so using them never reorders or selects.
    つまみ・色見本・名前は押下を受ける。ドラッグすればレイヤーを重なりの中で動かし、
    その場で離せばレイヤーを選ぶ。チェックボックスとスライダーはどちらもしないので、
    それらを使ってもレイヤーの順や選択は変わらない。
    """

    def __init__(self, parent: tk.Misc, app: App, layer: Layer) -> None:
        """
        Build the row for one layer.
        1 枚のレイヤーの行を作る。

        Parameters
        ----------
        parent
            Frame holding the rows.
            行を並べるフレーム。
        app
            Window the row reports changes to.
            変更を伝える先のウィンドウ。
        layer
            Layer the row shows.
            行が表示するレイヤー。
        """
        super().__init__(parent)
        self._app = app
        self._key = layer.key
        self.visible_var = tk.BooleanVar(value=layer.visible)
        self.opacity_var = tk.DoubleVar(value=layer.opacity)
        self.percent_var = tk.StringVar(value=self._percent(layer.opacity))

        head = ttk.Frame(self)
        head.pack(side=tk.TOP, fill=tk.X)
        handle = ttk.Label(head, text="≡", cursor="sb_v_double_arrow")
        handle.pack(side=tk.LEFT, padx=(0, 2))
        ttk.Checkbutton(
            head, variable=self.visible_var, command=self._on_visible,
        ).pack(side=tk.LEFT)
        red, green, blue = (int(round(channel * 255)) for channel in layer.color)
        swatch = tk.Frame(head, width=12, height=12,
                          bg=f"#{red:02x}{green:02x}{blue:02x}")
        swatch.pack(side=tk.LEFT, padx=(2, 4))
        self.name_label = ttk.Label(head, text=layer_label(layer.key))
        # Always in place and empty unless the layer is stale: showing and
        # hiding a widget of a row is what `App._pack_layer_rows` avoids.
        # 常に置いておき、レイヤーが古くない間は空にする。行のウィジェットを表示・
        # 非表示で切り替えることは、`App._pack_layer_rows` が避けている操作である。
        self.stale_var = tk.StringVar(value="")
        stale_label = ttk.Label(head, textvariable=self.stale_var, foreground=STALE_COLOR)
        # Packed before the name, so that when a long name and a wide font
        # leave no room the name is cut short rather than the stale mark
        # being given no width, which pack shows as an unmapped widget.
        # 名前より先にパックする。長い名前と幅の広いフォントで場所が足りないとき、
        # 「古い」の印に幅が割り当てられず非表示になるのではなく、名前の方が切れる。
        stale_label.pack(side=tk.RIGHT)
        self.name_label.pack(side=tk.LEFT, fill=tk.X, expand=True)

        tail = ttk.Frame(self)
        tail.pack(side=tk.TOP, fill=tk.X, padx=(18, 0))
        ttk.Label(tail, textvariable=self.percent_var, width=5, anchor=tk.E).pack(
            side=tk.RIGHT)
        self.scale = ttk.Scale(
            tail, from_=0.0, to=1.0, variable=self.opacity_var,
            command=self._on_opacity)
        self.scale.pack(side=tk.LEFT, fill=tk.X, expand=True)

        for widget in (handle, swatch, self.name_label):
            widget.bind("<ButtonPress-1>", self._on_press)
            widget.bind("<B1-Motion>", self._on_motion)
            widget.bind("<ButtonRelease-1>", self._on_release)
        ToolTip(handle, _("ドラッグすると、レイヤーの重ね順を変えられます。"))
        for widget in (self.name_label, stale_label):
            ToolTip(widget, layer_row_note())

    @staticmethod
    def _percent(opacity: float) -> str:
        """
        Format an opacity as a whole percentage.
        不透明度を整数の百分率の文字列にする。
        """
        return f"{int(round(float(opacity) * 100))}%"

    def set_selected(self, selected: bool) -> None:
        """
        Mark the row as the layer the tools act on, or clear the mark.
        この行を、ツールが働くレイヤーとして示す。または、その表示を消す。
        """
        self.name_label.configure(background=SELECTED_ROW_COLOR if selected else "")

    def set_stale(self, stale: bool) -> None:
        """
        Mark the layer as not computed again since its source changed, or not.
        レイヤーを、元になるものが変わってから計算し直していないものとして示す。
        または、その表示を消す。
        """
        self.stale_var.set(_("古い") if stale else "")

    def _on_visible(self) -> None:
        """
        Pass the check box's state to the window.
        チェックボックスの状態をウィンドウへ伝える。
        """
        self._app.set_layer_visible(self._key, self.visible_var.get())

    def _on_opacity(self, _value: str) -> None:
        """
        Pass the slider's value to the window.
        スライダーの値をウィンドウへ伝える。
        """
        opacity = float(self.opacity_var.get())
        self.percent_var.set(self._percent(opacity))
        self._app.set_layer_opacity(self._key, opacity)

    def _on_press(self, _event) -> None:
        """
        Start a press on this row.
        この行への押下を始める。
        """
        self._app.begin_row_drag(self._key)

    def _on_motion(self, event) -> None:
        """
        Follow the pointer while this row is dragged.
        この行のドラッグ中、ポインタを追う。
        """
        self._app.drag_row_to(event.y_root)

    def _on_release(self, _event) -> None:
        """
        Drop this row where the pointer is, or select its layer.
        ポインタの位置にこの行を入れる。または、そのレイヤーを選ぶ。
        """
        self._app.end_row_drag()


class Minimap(tk.Canvas):
    """
    Overview of the whole background-corrected image, framing the part the view shows.
    背景補正画像の全体の縮小図。表示中の部分を枠で示す。

    The overview is drawn whatever layers are shown, in the colors of the
    image pane, with the scan's pixel aspect. The frame appears once the view
    shows less than the whole image; dragging it moves the view, and a click
    outside it centers the view there.
    縮小図は、どのレイヤーを表示しているかによらず、画像ペインと同じ色で、走査の
    画素の縦横比で描く。枠は、表示が画像全体より狭くなると現れる。枠をドラッグすると
    表示が動き、枠の外をクリックすると、そこを中心に表示する。
    """

    def __init__(self, parent: tk.Misc, app: "App", size: int) -> None:
        """
        Build an empty overview.
        空の縮小図を作る。

        Parameters
        ----------
        parent
            Widget the overview is placed in.
            縮小図を置くウィジェット。
        app
            Window whose view the overview follows and moves.
            縮小図が追い、動かす表示を持つウィンドウ。
        size
            Largest side of the overview in screen pixels; it is drawn smaller
            when the space it is given is.
            縮小図の長いほうの辺の上限（画面ピクセル）。与えられた場所がそれより
            小さければ、小さく描く。
        """
        # A small requested size lets the packer give it only the space left;
        # the pane's own color around the image keeps an empty overview from
        # showing as a dark block.
        # 要求する大きさを小さくしておき、パッカーが残りの場所だけを与えるようにする。
        # 画像のまわりを欄と同じ色にし、空の縮小図が暗い塊に見えないようにする。
        super().__init__(parent, width=1, height=1, highlightthickness=0,
                         background=getattr(app, "_clam_bg", None) or FIGURE_FACE_COLOR)
        self._app = app
        self._largest = int(size)
        self._size = 0
        self._width = 0
        self._photo: Optional[tk.PhotoImage] = None
        self._source: Any = None
        self._aspect = 1.0
        # The image's shape in pixels and where it is drawn on the overview:
        # left, top, width and height in screen pixels.
        # 画像の形状（画素）と、縮小図の上で描かれる位置。左・上・幅・高さ（画面ピクセル）。
        self._shape = (0, 0)
        self._box = (0.0, 0.0, 0.0, 0.0)
        self._frame_shown = False
        self._drag_offset: Optional[Tuple[float, float]] = None
        self._frames = [
            self.create_rectangle(0, 0, 0, 0, outline=color, width=width,
                                  state=tk.HIDDEN)
            for color, width in zip(MINIMAP_FRAME_COLORS, MINIMAP_FRAME_WIDTHS)]
        self.bind("<ButtonPress-1>", self._on_press)
        self.bind("<B1-Motion>", self._on_drag)
        self.bind("<ButtonRelease-1>", self._on_release)
        self.bind("<Motion>", self._on_motion)
        self.bind("<Configure>", self._on_resize)
        ToolTip(self, _(
            "画像全体の縮小図です。枠は、いま表示している部分を示します。\n"
            "枠をドラッグすると、表示する場所が動きます。"
            "枠の外をクリックすると、そこを中心に表示します。"))

    def show_levels(self, levels: Optional[np.ndarray], aspect: float) -> None:
        """
        Draw the overview of an image, unless it already shows these levels.
        画像の縮小図を描く。すでにこの濃淡を表示していれば何もしない。

        Parameters
        ----------
        levels
            Display levels of the background-corrected image
            (`height_to_levels`), or ``None`` to clear the overview.
            背景補正画像の表示の濃淡（`height_to_levels`）。縮小図を消すときは
            ``None``。
        aspect
            Height of a pixel over its width (`EditSession.pixel_aspect`).
            画素の高さと幅の比（`EditSession.pixel_aspect`）。

        Notes
        -----
        Each overview pixel takes the level of the image pixel at its center;
        the overview only locates the view, so no averaging is needed.
        縮小図の各画素は、その中心にある画像の画素の濃淡を取る。縮小図は表示の位置を
        示すだけなので、平均は要らない。
        """
        if levels is self._source and aspect == self._aspect:
            return
        self._source, self._aspect = levels, float(aspect)
        self._draw()

    def _on_resize(self, event) -> None:
        """
        Draw the overview again at the size of the space it now has.
        いま与えられている場所の大きさで、縮小図を描き直す。
        """
        size = min(int(event.width), int(event.height), self._largest)
        if size != self._size or int(event.width) != self._width:
            self._size, self._width = size, int(event.width)
            self._draw()

    def _draw(self) -> None:
        """
        Draw the image of the overview and its frame.
        縮小図の画像とその枠を描く。
        """
        levels = self._source
        self.delete("image")
        self._photo = None
        if levels is None or levels.size == 0 or self._size < 8:
            self._shape = (0, 0)
            self.update_frame()
            return
        rows, columns = levels.shape
        physical_height = rows * self._aspect
        scale = self._size / max(columns, physical_height)
        width = max(int(round(columns * scale)), 1)
        height = max(int(round(physical_height * scale)), 1)
        picked_rows = np.minimum(((np.arange(height) + 0.5) * rows / height).astype(int),
                                 rows - 1)
        picked_columns = np.minimum(
            ((np.arange(width) + 0.5) * columns / width).astype(int), columns - 1)
        sample = np.asarray(levels)[np.ix_(picked_rows, picked_columns)]
        index = np.clip(sample * 255.0 + 0.5, 0.0, 255.0).astype(np.intp)
        rgb = (np.stack([table[index] for table in HEIGHT_LUT], axis=-1) * 255.0
               + 0.5).astype(np.uint8)
        header = f"P6 {width} {height} 255\n".encode("ascii")
        self._photo = tk.PhotoImage(master=self, data=header + rgb.tobytes(), format="PPM")
        left = (self._width - width) / 2.0
        self.create_image(left, 0, image=self._photo, anchor=tk.NW, tags="image")
        self.tag_lower("image")
        self._shape = (rows, columns)
        self._box = (left, 0.0, float(width), float(height))
        self.update_frame()

    def _to_screen(self, x: float, y: float) -> Tuple[float, float]:
        """
        Convert image coordinates to overview coordinates.
        画像の座標を縮小図の座標に変える。
        """
        rows, columns = self._shape
        left, top, width, height = self._box
        return (left + (x + 0.5) * width / columns, top + (y + 0.5) * height / rows)

    def _to_image(self, sx: float, sy: float) -> Tuple[float, float]:
        """
        Convert overview coordinates to image coordinates.
        縮小図の座標を画像の座標に変える。
        """
        rows, columns = self._shape
        left, top, width, height = self._box
        return ((sx - left) * columns / width - 0.5, (sy - top) * rows / height - 0.5)

    def update_frame(self) -> None:
        """
        Frame the part of the image the view shows, or hide the frame for the whole image.
        表示中の部分を枠で示す。画像全体を表示しているときは枠を隠す。
        """
        rows, columns = self._shape
        if rows == 0 or columns == 0:
            self._frame_shown = False
            for item in self._frames:
                self.itemconfigure(item, state=tk.HIDDEN)
            return
        xlim, ylim = self._app.ax.get_xlim(), self._app.ax.get_ylim()
        x0, x1 = min(xlim), max(xlim)
        y0, y1 = min(ylim), max(ylim)
        whole = (x0 <= -0.5 + 1e-6 and x1 >= columns - 0.5 - 1e-6
                 and y0 <= -0.5 + 1e-6 and y1 >= rows - 0.5 - 1e-6)
        self._frame_shown = not whole
        if whole:
            for item in self._frames:
                self.itemconfigure(item, state=tk.HIDDEN)
            return
        # The frame is kept inside the overview, so a view that runs past the
        # image edge still shows where it is.
        # 枠は縮小図の内側に収める。画像の端を越えた表示でも、位置が分かるように
        # するためである。
        left, top, width, height = self._box
        sx0, sy0 = self._to_screen(x0, y0)
        sx1, sy1 = self._to_screen(x1, y1)
        sx0, sx1 = max(sx0, left + 1), min(sx1, left + width - 1)
        sy0, sy1 = max(sy0, top + 1), min(sy1, top + height - 1)
        for item in self._frames:
            self.coords(item, sx0, sy0, max(sx1, sx0 + 2), max(sy1, sy0 + 2))
            self.itemconfigure(item, state=tk.NORMAL)
            self.tag_raise(item)

    def _inside_frame(self, sx: float, sy: float) -> bool:
        """
        Whether an overview position lies inside the drawn frame.
        縮小図の位置が、描いた枠の内側にあるかどうか。
        """
        if not self._frame_shown:
            return False
        x0, y0, x1, y1 = self.coords(self._frames[0])
        return x0 <= sx <= x1 and y0 <= sy <= y1

    def _on_motion(self, event) -> None:
        """
        Show a move pointer over the frame.
        枠の上では、移動のポインタを表示する。
        """
        inside = self._inside_frame(event.x, event.y)
        self.configure(cursor=self._app.view_move_cursor() if inside else "")

    def _on_press(self, event) -> None:
        """
        Start dragging the frame, or center the view where the overview was clicked.
        枠のドラッグを始める。または、クリックした位置を中心に表示する。
        """
        if not self._frame_shown:
            return
        x, y = self._to_image(event.x, event.y)
        if self._inside_frame(event.x, event.y):
            cx, cy = self._app.view_center()
            self._drag_offset = (cx - x, cy - y)
        else:
            self._drag_offset = (0.0, 0.0)
            self._app.center_view(x, y)

    def _on_drag(self, event) -> None:
        """
        Move the view with the dragged frame.
        ドラッグした枠に合わせて表示を動かす。
        """
        if self._drag_offset is None:
            return
        x, y = self._to_image(event.x, event.y)
        self._app.center_view(x + self._drag_offset[0], y + self._drag_offset[1])

    def _on_release(self, _event) -> None:
        """
        End a drag of the frame.
        枠のドラッグを終える。
        """
        self._drag_offset = None


class ParamsDialog(tk.Toplevel):
    """
    Modal dialog for the analysis settings of one stage, which runs the stage with them.
    1 つの段の解析設定を編集し、その設定で段を実行するモーダルダイアログ。

    Each row shows a `ProcParams` field by its name, the value to edit, and the
    description `stage_fields` gives. "実行" hands the settings to
    `App.apply_stage_settings`, which checks them, and runs the stage
    (`App.run_stage`); settings that are refused leave the dialog open with
    the reason shown. "キャンセル" closes it and changes nothing.
    各行は、`ProcParams` のフィールドの名前、編集する値、`stage_fields` が与える説明を
    表示する。「実行」は、設定を `App.apply_stage_settings` に渡して検査し、段を実行
    する（`App.run_stage`）。受け付けられなかった設定では、理由を表示してダイアログを
    開いたままにする。「キャンセル」は何も変えずに閉じる。

    The settings can be saved to a JSON file holding every `ProcParams`
    field, in the format GUI01 saves and reads, and read from such a file,
    which takes only this dialog's fields. "解析時の値に戻す" puts back the
    values the bundle was analyzed with.
    設定は、`ProcParams` の全フィールドを持つ JSON ファイルに、GUI01 が保存し読み込む
    形式で保存でき、そのようなファイルから読み込める。読み込むのはこのダイアログの
    フィールドだけである。「解析時の値に戻す」は、バンドルを解析したときの値に戻す。
    """

    def __init__(self, app: App, stage: str, params: ProcParams,
                 recorded: ProcParams, edited: bool) -> None:
        """
        Build the dialog for one stage.
        1 つの段のダイアログを作る。

        Parameters
        ----------
        app
            Window that takes the settings over and runs the stage.
            設定を取り込み、段を実行するウィンドウ。
        stage
            One of `DIALOG_STAGES`.
            `DIALOG_STAGES` のいずれか。
        params
            The settings as they stand.
            現在の設定。
        recorded
            The settings the bundle was analyzed with.
            バンドルを解析したときの設定。
        edited
            Whether the result the stage replaces was changed by hand, which
            the dialog then warns of.
            段が置き換える結果が手で変更されているかどうか。変更されていれば、
            ダイアログが警告する。
        """
        super().__init__(app)
        self.title(_("{stage} の設定").format(stage=stage_label(stage)))
        self.transient(app)
        self._app = app
        self._stage = stage
        self._params = params
        self._recorded = recorded
        self._vars: Dict[str, tk.Variable] = {}

        notes = []
        if stage == STAGE_BACKGROUND:
            notes.append((_(
                "マスクを使う方式（{methods}）では、現在の背景補正マスクを使います。"
                "背景補正マスクが無いときは、「背景補正マスクの検出」の設定で検出します。"
            ).format(methods=", ".join(MASK_BG_METHODS)), "#555"))
        if edited:
            notes.append((_(
                "手で変更した {layer} は、実行すると置き換わります。"
                "「元に戻す」で取り戻せます。"
            ).format(layer=layer_label(STAGE_RESULT[stage])), STALE_COLOR))
        for text, color in notes:
            ttk.Label(self, text=text, wraplength=760, justify=tk.LEFT,
                      foreground=color, padding=(10, 8, 10, 0)).pack(fill=tk.X)

        body = ttk.Frame(self, padding=10)
        body.pack(fill=tk.BOTH, expand=True)
        for row, (field, description, choices) in enumerate(stage_fields(stage)):
            value = getattr(params, field)
            # The field name is the key `_param.json` stores; it is shown as
            # it is, not translated.
            # フィールド名は `_param.json` に保存されるキーである。翻訳せず、
            # そのまま表示する。
            ttk.Label(body, text=field).grid(
                row=row, column=0, sticky=tk.W, padx=(0, 8), pady=3)
            if isinstance(value, bool):
                variable: tk.Variable = tk.BooleanVar(value=value)
                widget: tk.Widget = ttk.Checkbutton(body, variable=variable)
            elif choices:
                variable = tk.StringVar(value=str(value))
                widget = ttk.Combobox(
                    body, textvariable=variable, values=list(choices),
                    state="readonly", width=12)
            else:
                variable = tk.StringVar(value=str(value))
                widget = ttk.Entry(body, textvariable=variable, width=14)
            widget.grid(row=row, column=1, sticky=tk.W, pady=3)
            ttk.Label(
                body, text=description, wraplength=520, justify=tk.LEFT,
                foreground="#555",
            ).grid(row=row, column=2, sticky=tk.W, padx=(10, 0), pady=3)
            self._vars[field] = variable

        buttons = ttk.Frame(self, padding=(10, 0, 10, 10))
        buttons.pack(fill=tk.X)
        # The file and reset actions on the left, apart from the two that
        # close the dialog.
        # ファイルと値を戻す操作は左に置き、ダイアログを閉じる 2 つと分ける。
        ttk.Button(buttons, text=_("設定の保存"), command=self.on_save).pack(side=tk.LEFT)
        ttk.Button(buttons, text=_("設定の読み込み"), command=self.on_load).pack(
            side=tk.LEFT, padx=(6, 0))
        reset = ttk.Button(buttons, text=_("解析時の値に戻す"), command=self.on_reset)
        reset.pack(side=tk.LEFT, padx=(6, 0))
        ToolTip(reset, _(
            "この画面の設定を、バンドルを解析したときの値に戻します。\n"
            "「実行」を押すまで、何も変わりません。"))
        ttk.Button(buttons, text=_("キャンセル"), command=self.destroy).pack(side=tk.RIGHT)
        ttk.Button(buttons, text=_("実行"), command=self.on_accept).pack(
            side=tk.RIGHT, padx=(0, 6))
        self.update_idletasks()
        self.geometry("+{0}+{1}".format(app.winfo_rootx() + 60, app.winfo_rooty() + 90))
        self.grab_set()

    def values(self) -> Dict[str, Any]:
        """
        Read the entered values as the types of their fields.
        入力された値を、それぞれのフィールドの型で読む。

        Raises
        ------
        ValueError
            If a number cannot be read; the message names the field.
        """
        values: Dict[str, Any] = {}
        for field, variable in self._vars.items():
            current = getattr(self._params, field)
            entered = variable.get()
            if isinstance(current, bool):
                values[field] = bool(entered)
                continue
            text = str(entered).strip()
            try:
                if isinstance(current, int):
                    values[field] = int(text)
                elif isinstance(current, float):
                    values[field] = float(text)
                else:
                    values[field] = text
            except ValueError:
                raise ValueError(_("{field} の値を読み取れません: {value}").format(
                    field=field, value=text)) from None
        return values

    def _show_values(self, source: Dict[str, Any]) -> None:
        """
        Put the values of this dialog's fields from a mapping into the entries.
        対応表にある、このダイアログのフィールドの値を入力欄に入れる。
        """
        for field, variable in self._vars.items():
            if field not in source:
                continue
            if isinstance(variable, tk.BooleanVar):
                variable.set(bool(source[field]))
            else:
                variable.set(str(source[field]))

    def on_reset(self) -> None:
        """
        Put back the values the bundle was analyzed with.
        バンドルを解析したときの値に戻す。
        """
        self._show_values(asdict(self._recorded))

    def on_save(self) -> None:
        """
        Save every setting, with this dialog's values, to a JSON file.
        このダイアログの値を入れたすべての設定を、JSON ファイルに保存する。

        The file holds every `ProcParams` field, as GUI01 saves its settings,
        so GUI01 can read it to analyze other scans with these values.
        ファイルは GUI01 が設定を保存するのと同じく `ProcParams` の全フィールドを
        持つ。GUI01 で読み込めば、この値で別の走査を解析できる。
        """
        try:
            params = replace(self._params, **self.values())
        except ValueError as exc:
            messagebox.showerror(_("入力エラー"), str(exc), parent=self)
            return
        session = self._app.session
        folder = os.path.dirname(session.bundle_path) if session is not None else None
        stem = (os.path.splitext(os.path.basename(session.bundle_path))[0]
                if session is not None else "settings")
        path = filedialog.asksaveasfilename(
            parent=self, title=_("設定の保存（JSON）"), defaultextension=".json",
            initialdir=folder, initialfile=f"{stem}_settings.json",
            filetypes=[(_("JSON"), "*.json")])
        if not path:
            return
        try:
            with open(path, "w", encoding="utf-8") as handle:
                json.dump(asdict(params), handle, ensure_ascii=False, indent=2)
        except OSError as exc:
            messagebox.showerror(_("エラー"), _("保存に失敗しました。\n%s") % exc,
                                 parent=self)
            return
        self._app._log(_("設定を保存しました: %s") % path)

    def on_load(self) -> None:
        """
        Read this dialog's fields from a settings or parameter JSON file.
        設定またはパラメータの JSON ファイルから、このダイアログのフィールドを読み込む。

        The other fields of the file are not read, and a field the file lacks
        keeps the value shown. A retired ``bg_method`` spelling is translated
        (`canonical_bg_method`); a removed method is reported and not taken.
        Nothing changes until "実行" is pressed.
        ファイルのそれ以外のフィールドは読まず、ファイルに無いフィールドは表示中の
        値のままにする。廃止された ``bg_method`` の綴りは変換し
        （`canonical_bg_method`）、削除された方式は報告して取り込まない。「実行」を
        押すまで、何も変わらない。
        """
        path = filedialog.askopenfilename(
            parent=self, title=_("設定の読み込み（JSON）"),
            filetypes=[(_("JSON"), "*.json")])
        if not path:
            return
        try:
            with open(path, "r", encoding="utf-8") as handle:
                loaded = json.load(handle)
            if not isinstance(loaded, dict):
                raise ValueError(_("設定の JSON ファイルではありません。"))
        except (OSError, ValueError) as exc:
            messagebox.showerror(_("エラー"), _("読み込みに失敗しました。\n%s") % exc,
                                 parent=self)
            return
        taken = {field: loaded[field] for field in self._vars if field in loaded}
        if "bg_method" in taken:
            method = canonical_bg_method(str(taken["bg_method"]))
            if method in BG_METHOD_REMOVED:
                messagebox.showerror(_("エラー"), BG_METHOD_REMOVED[method], parent=self)
                del taken["bg_method"]
            else:
                taken["bg_method"] = method
        self._show_values(taken)
        self._app._log(_("設定を読み込みました: %s") % path)
        kept = [field for field in self._vars if field not in taken]
        if kept:
            self._app._log(_("ファイルに無い項目は、表示中の値のままにしました: {fields}").format(
                fields=", ".join(kept)))

    def on_accept(self) -> None:
        """
        Hand the entered settings to the window and run the stage when they are taken.
        入力された設定をウィンドウに渡し、受け付けられたら段を実行する。
        """
        try:
            params = replace(self._params, **self.values())
        except ValueError as exc:
            messagebox.showerror(_("入力エラー"), str(exc), parent=self)
            return
        problem = self._app.apply_stage_settings(self._stage, params)
        if problem:
            messagebox.showerror(_("入力エラー"), problem, parent=self)
            return
        self.destroy()
        self._app.run_stage(self._stage)


def main() -> None:
    """
    Start the bundle editor, opening the bundle named on the command line.
    Bundle Editor を起動し、コマンドラインで指定されたバンドルを開く。

    The first argument is a bundle file (`afm_nanofiber_analyzer.plugin_launch`);
    without one the window opens empty.
    最初の引数はバンドルファイル（`afm_nanofiber_analyzer.plugin_launch`）。引数が
    無ければ空のウィンドウで開く。
    """
    app = App()
    if len(sys.argv) > 1:
        # Open once the window is on screen: opening can raise a warning
        # dialog, which needs the window behind it.
        # ウィンドウの表示後に開く。開くときに警告のダイアログが出ることがあり、
        # その背後にウィンドウが要るためである。
        call_when_shown(app, app.open_bundle, sys.argv[1])
    app.mainloop()


# Run the GUI only when this module is executed directly.
if __name__ == "__main__":
    main()
