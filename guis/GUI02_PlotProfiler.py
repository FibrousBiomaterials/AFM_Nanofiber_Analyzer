"""
GUI plugin for extracting AFM height profiles.
AFM 高さプロファイルを抽出する GUI プラグイン。

The plugin loads two-dimensional AFM arrays from bundles, NumPy files,
text/CSV exports, or native Gwyddion files; it lets the user mark two or more
points on the heatmap and computes concatenated profiles along the selected
segments using `skimage.measure.profile_line`. Each sample takes the value of
the pixel that contains it (nearest neighbour, ``order=0``), so no height is
interpolated between pixels. The line width is an odd number of pixels, so one
sample lies on the line and the others whole pixels to either side; with a line
width above one, the samples across the line are combined by the selected
aggregation (max, min, or mean), leaving out the samples that lie beyond the
image edge.
バンドル、NumPy ファイル、テキスト/CSV エクスポート、または Gwyddion
ネイティブファイルから 2 次元 AFM 配列を読み込み、ヒートマップ上で 2 点以上を
指定して `skimage.measure.profile_line` により各線分のプロファイルを連結計算する。
各標本はそれを含む画素の値をとる（最近傍、``order=0``）ため、画素の間を補間した
高さは含まれない。線幅は奇数の画素数で、標本は線の上に 1 つ、その両側に整数画素ずつ
並ぶ。線幅が 1 を超えるときは、線を横切る方向の標本を選択した集計
（最大・最小・平均）でまとめ、画像の端より外にある標本は除く。

Accepted inputs are ``.b2z`` (its ``calibrated`` array), ``.npy``, ``.csv``,
``.txt``, and ``.gwy``. Nothing is written automatically: the heatmap and
profile figures, and the profile itself as CSV (``Length`` in the displayed
unit, ``Height (nm)``), are saved through file dialogs.
受け付ける入力は ``.b2z``（その ``calibrated`` 配列）、``.npy``、``.csv``、
``.txt``、``.gwy``。自動では何も書き出さない。ヒートマップ図・プロファイル図と、
プロファイル自体の CSV（``Length`` は表示単位、``Height (nm)``）をファイル
ダイアログから保存する。
"""

# ===== Plugin metadata =====
# Main.py parses this dictionary with ast.literal_eval() for the launcher.
# Main.py は ast.literal_eval() でこの辞書を読み取り、ランチャー画面に表示する。
# Values must remain string literals because literal_eval cannot parse gettext calls.
# 値は literal_eval 対象のため文字列リテラルのまま（gettext の _() は付けない）。
PLUGIN_INFO = {
    "name": "Plot Profiler",
    "description": (
        "AFMの高さプロファイルをGUIで取得します。\n"
        "高さプロファイルは skimage.measure の profile_line を用いて計算します。\n"
        "Image_Preprocessor でバックグラウンド補正済みの二次元データ配列を読み込めます。\n"
        "対応形式: .b2z バンドル（calibratedキーを自動抽出）/ .npy / csv / txt / Gwyddion .gwy。\n"
        "高さプロファイルのグラフはレイアウトを調整したうえで画像として出力することも可能です。"
    )
}

# ===== Standard library =====
import os
import sys
from typing import Iterator

# ===== Numerical / scientific libraries =====
import numpy as np
from skimage.measure import profile_line

# ===== GUI libraries =====
import tkinter as tk
import tkinter.font as tkfont
from tkinter import filedialog, messagebox, ttk

# ===== Plotting libraries =====
import matplotlib
matplotlib.use("TkAgg")
import matplotlib.pyplot as plt
from matplotlib.backend_bases import MouseEvent
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
# FigureCanvasTkAgg embeds matplotlib figures in tkinter windows.
# The pan/zoom toolbar itself comes from afm_nanofiber_analyzer.ui_tools.build_pan_zoom_toolbar.
from matplotlib.patches import Polygon
from mpl_toolkits.axes_grid1 import make_axes_locatable

# ===== Project libraries =====
# These modules provide project-level data loading, plotting defaults, and UI helpers.
# これらのモジュールは本プロジェクト共通の読み込み、描画既定値、UI 補助機能を提供する。
from afm_nanofiber_analyzer.blosc2_io import load_blosc2, load_bundle, BUNDLE_EXT
from afm_nanofiber_analyzer.afm_io import load_afm_text, read_scan_size
from afm_nanofiber_analyzer.bundle_schema import pixel_size_nm
from afm_nanofiber_analyzer.gwy_io import GWY_EXT, list_gwy_channels, load_gwy_image, select_default_channel
from afm_nanofiber_analyzer.measure import read_scan_size_from_bundle
from afm_nanofiber_analyzer.plugin_launch import call_when_shown
from afm_nanofiber_analyzer.translator import _
from afm_nanofiber_analyzer.ui_tools import (
    apply_window_size, ToolTip, setup_matplotlib_style,
    save_figure_with_dialog, PLOT_FS_DEFAULTS, setup_ttk_theme,
    UNIT_MICROMETER, extent_scale_and_unit, extent_scales_xy_and_unit,
    save_csv_with_dialog, scale_xy_um,
    rewrite_entries, mark_entry_state, refresh_entry_placeholder,
    build_pan_zoom_toolbar,
    UnconfirmedEntryMixin, localized_combobox_width,
    DEFAULT_VMIN, DEFAULT_VMAX,
)

# ===== Constants =====
# Default scan size used as the initial scale value (µm).
# 初期スケール値として用いる既定スキャンサイズ (µm)。GUI01 / GUI04 と揃える。
DEFAULT_IMAGE_SIZE_UM = 2.0


class ModalWindow(UnconfirmedEntryMixin):
    """
    Modal profile-figure editor opened from the main profiler window.
    メイン画面から開く高さプロファイル図のモーダル編集ウィンドウ。

    Attributes
    ----------
    parent
        Main `App` window that owns the profile data and controls.
        プロファイルデータと操作部を保持するメイン `App` ウィンドウ。
    modal_window
        Tkinter top-level window used for the modal editor, or None before it opens.
        モーダル編集に使う Tkinter のトップレベルウィンドウ。表示前は None。
    canvasW
        Requested profile-figure canvas width in screen pixels.
        プロファイル図キャンバスの指定幅 (画面ピクセル)。
    canvasH
        Requested profile-figure canvas height in screen pixels.
        プロファイル図キャンバスの指定高さ (画面ピクセル)。
    fontsizelabel
        Axis-label font size used in the designed profile figure.
        調整済みプロファイル図で使う軸ラベルのフォントサイズ。
    fontsizeticks
        Tick-label font size used in the designed profile figure.
        調整済みプロファイル図で使う目盛ラベルのフォントサイズ。
    """

    def __init__(self, parent) -> None:
        """
        Initialize the modal editor wrapper.
        モーダル編集ウィンドウのラッパーを初期化する。

        Parameters
        ----------
        parent
            Main `App` window that owns the profile data and controls.
            プロファイルデータと操作部を保持するメイン `App` ウィンドウ。
        """
        self.parent = parent
        self.modal_window = None

    def open(self) -> None:
        """
        Open the modal editor window.
        モーダル編集ウィンドウを開く。
        """
        # Disable the parent controls while the modal editor is active.
        self.disable_widgets()

        # Track whether a figure has already been drawn.
        self.flag = False

        # Create an independent Toplevel window.
        self.modal_window = tk.Toplevel(self.parent)
        self.modal_window.title(_("Designed graph"))
        apply_window_size(self.modal_window, 820, 640, min_w=720, min_h=520)

        # Match the parent clam theme background for visual consistency.
        # メインウィンドウと同じ clam テーマ背景色に揃える。
        try:
            clam_bg = getattr(self.parent, "_clam_bg", None)
            if clam_bg:
                self.modal_window.configure(bg=clam_bg)
        except tk.TclError:
            pass

        # Reset figure-layout parameters each time the modal window opens.
        self.canvasW = 600
        self.canvasH = 500
        self.fontsizelabel = 13
        self.fontsizeticks = 13

        # Root layout: fixed-height control row above an expandable canvas area.
        control_frame = ttk.Frame(self.modal_window, padding=(8, 8))
        control_frame.pack(side="top", fill="x")

        # Canvas area takes the remaining vertical space.
        self.canvas_frame = ttk.Frame(self.modal_window)
        self.canvas_frame.pack(side="top", fill="both", expand=True, padx=8, pady=(0, 8))

        self._build_modal_controls(control_frame)

        # Draw once immediately after the window opens.
        self.draw_graph()

        # grab_set() gives this window modal control over UI events.
        self.modal_window.grab_set()

        # Route the window-manager close button through the cleanup path.
        self.modal_window.protocol("WM_DELETE_WINDOW", self.close)

    def _build_modal_controls(self, control_frame: ttk.Frame) -> None:
        """
        Build the modal editor's control row (size, font, tick, grid, save).
        モーダル編集の操作行（サイズ・フォント・目盛り・グリッド・保存）を構築する。
        """
        # Numeric entries use Enter-to-commit; comboboxes redraw immediately.
        # 数値 Entry は Enter 確定、Combobox は選択時に即時再描画する。
        # Keep the modal registry separate from the main App registry.
        # モーダル専用の未確定 Entry 登録簿を使い、App 側とは混ぜない。
        self._init_unconfirmed_registry()

        col = 0
        ttk.Label(control_frame, text=_("幅")).grid(row=0, column=col, padx=(0, 2))
        col += 1
        self.entrycs1 = ttk.Entry(control_frame, width=5)
        self.entrycs1.insert(0, self.canvasW)
        self.entrycs1.grid(row=0, column=col, padx=(0, 8))
        self._register_unconfirmed_entry(
            self.entrycs1,
            lambda: self._fmt_num(self.canvasW),
            self._commit_entries,
        )
        col += 1

        ttk.Label(control_frame, text=_("高さ")).grid(row=0, column=col, padx=(0, 2))
        col += 1
        self.entrycs2 = ttk.Entry(control_frame, width=5)
        self.entrycs2.insert(0, self.canvasH)
        self.entrycs2.grid(row=0, column=col, padx=(0, 8))
        self._register_unconfirmed_entry(
            self.entrycs2,
            lambda: self._fmt_num(self.canvasH),
            self._commit_entries,
        )
        col += 1

        ttk.Label(control_frame, text=_("軸ラベルサイズ")).grid(row=0, column=col, padx=(0, 2))
        col += 1
        self.entryfs1 = ttk.Entry(control_frame, width=5)
        self.entryfs1.insert(0, self.fontsizelabel)
        self.entryfs1.grid(row=0, column=col, padx=(0, 8))
        self._register_unconfirmed_entry(
            self.entryfs1,
            lambda: self._fmt_num(self.fontsizelabel),
            self._commit_entries,
        )
        col += 1

        ttk.Label(control_frame, text=_("目盛りサイズ")).grid(row=0, column=col, padx=(0, 2))
        col += 1
        self.entryfs2 = ttk.Entry(control_frame, width=5)
        self.entryfs2.insert(0, self.fontsizeticks)
        self.entryfs2.grid(row=0, column=col, padx=(0, 8))
        self._register_unconfirmed_entry(
            self.entryfs2,
            lambda: self._fmt_num(self.fontsizeticks),
            self._commit_entries,
        )
        col += 1

        ttk.Label(control_frame, text=_("目盛りの向き")).grid(row=0, column=col, padx=(0, 2))
        col += 1
        # Read-only comboboxes restrict users to supported plotting options.
        optiondirect = [_("外向き"), _("内向き"), _("両方")]
        self.drbox = ttk.Combobox(
            control_frame, values=optiondirect, state="readonly",
            width=localized_combobox_width(optiondirect, min_width=6, max_width=14),
        )
        self.drbox.set(optiondirect[0])
        self.drbox.grid(row=0, column=col, padx=(0, 8))
        # Redraw immediately when the selection changes.
        self.drbox.bind("<<ComboboxSelected>>", lambda _e: self._on_combobox_change())
        col += 1

        ttk.Label(control_frame, text=_("グリッド")).grid(row=0, column=col, padx=(0, 2))
        col += 1
        optiongrid = [_("無し"), _("x軸"), _("y軸"), _("両方")]
        self.gridbox = ttk.Combobox(
            control_frame, values=optiongrid, state="readonly",
            width=localized_combobox_width(optiongrid, min_width=4, max_width=12),
        )
        self.gridbox.set(optiongrid[0])
        self.gridbox.grid(row=0, column=col, padx=(0, 8))
        # Redraw immediately when the selection changes.
        self.gridbox.bind("<<ComboboxSelected>>", lambda _e: self._on_combobox_change())
        col += 1

        # Keep the save button outside draw_graph() so redraws cannot briefly remove it.
        # 保存ボタンは draw_graph() の外に置き、再描画中に押下不能にならないようにする。
        self.save_fig_button = ttk.Button(
            control_frame, text=_("画像を保存"), command=self.save_figure)
        self.save_fig_button.grid(row=0, column=col, padx=(8, 0))

    def close(self) -> None:
        """
        Close the modal editor and re-enable the parent controls.
        モーダル編集ウィンドウを閉じ、親ウィンドウの操作を再有効化する。
        """
        if self.modal_window:
            self.modal_window.destroy()

        # Re-enable parent controls after modal teardown.
        self.enable_widgets()

    def _commit_entries(self) -> bool:
        """
        Commit the four numeric layout entries and redraw the profile figure.
        4 つの数値 Entry を内部状態へ反映し、プロファイル図を再描画する。

        Returns
        -------
        bool
            True if all values were committed; False if conversion failed.
            全値を確定できた場合は True、数値変換に失敗した場合は False。
        """
        return self._commit_float_fields(
            [
                (self.entrycs1, "canvasW",       "canvasW"),
                (self.entrycs2, "canvasH",       "canvasH"),
                (self.entryfs1, "fontsizelabel", "fontsizelabel"),
                (self.entryfs2, "fontsizeticks", "fontsizeticks"),
            ],
            on_success=self.draw_graph,
            parent=self.modal_window,
        )

    def _on_combobox_change(self) -> None:
        """
        Redraw after a tick-direction or grid combobox change.
        目盛り方向またはグリッドの Combobox 変更後に再描画する。

        Notes
        -----
        The redraw uses committed numeric state, so incomplete Entry edits are
        not accidentally committed when a combobox is changed.
        再描画は確定済みの数値状態だけを使うため、Combobox 操作で編集中の
        Entry 値が予期せず確定されることはない。
        """
        self.draw_graph()

    def draw_graph(self) -> None:
        """
        Draw the modal profile figure from committed layout settings.
        確定済みレイアウト設定からモーダル側のプロファイル図を描画する。
        """
        # Draw from committed numeric state; validation is handled by _commit_entries.
        # 数値検証は _commit_entries が担うため、ここでは確定済み内部状態を前提に描画する。

        # On redraw, destroy the previous canvas but keep the save button in control_frame.
        # 再描画時は前回キャンバスだけを破棄し、保存ボタンは control_frame 側に残す。
        if self.flag:
            self.image_widget.destroy()
            self.ax.cla()
            # Close the previous figure to avoid accumulating matplotlib objects.
            try:
                plt.close(self.fig)
            except Exception:
                pass

        # Convert the requested pixel size to inches using a 100-dpi convention.
        fig_w_in = max(self.canvasW / 100.0, 1.0)
        fig_h_in = max(self.canvasH / 100.0, 1.0)
        self.fig, self.ax = plt.subplots(1, 1, figsize=(fig_w_in, fig_h_in))

        # Embed the matplotlib Figure in the modal canvas frame.
        self.canvas = FigureCanvasTkAgg(self.fig, self.canvas_frame)
        self.image_widget = self.canvas.get_tk_widget()
        # Center the user-sized canvas instead of stretching it to fill the frame.
        self.canvas_frame.rowconfigure(0, weight=1)
        self.canvas_frame.rowconfigure(1, weight=0)
        self.canvas_frame.columnconfigure(0, weight=1)
        # Keep the canvas at the user-requested size and center it without stretching.
        # キャンバスはユーザー指定の幅・高さを尊重しつつ、
        # Center the canvas without stretching it across the whole grid cell.
        # 中央寄せで配置する（sticky="" で領域いっぱいに広げない）
        self.image_widget.configure(width=int(self.canvasW), height=int(self.canvasH))
        self.image_widget.grid(row=0, column=0, sticky="")

        # The save button is persistent in control_frame and is not recreated here.

        # Convert localized combobox labels to matplotlib tick-direction values.
        dr = self.drbox.get()
        if dr == _("外向き"):
            self.direction = 'out'
        elif dr == _("内向き"):
            self.direction = 'in'
        elif dr == _("両方"):
            self.direction = 'inout'

        # Convert localized grid labels to matplotlib grid options.
        gr = self.gridbox.get()
        if gr == _("無し"):
            grv = False
            graxis = 'both'
        elif gr == _("x軸"):
            grv = True
            graxis = 'x'
        elif gr == _("y軸"):
            grv = True
            graxis = 'y'
        elif gr == _("両方"):
            grv = True
            graxis = 'both'

        # profilex is stored in micrometers; convert only for nanometer display.
        # profilex は µm 固定で保持し、nm 表示時だけ 1000 倍する。
        scale_disp, unit_label = self.parent._get_extent_scale_and_unit()
        y = self.parent.profiley
        x = (
            self.parent.profilex * 1000.0
            if unit_label == "nm"
            else self.parent.profilex
        )
        self.ax.plot(x, y, color='black', lw=1)
        self.ax.set_xlabel("Length ({})".format(unit_label), fontsize=self.fontsizelabel)
        self.ax.set_ylabel("Height (nm)", fontsize=self.fontsizelabel)
        self.ax.tick_params(direction=self.direction, labelsize=self.fontsizeticks)
        self.ax.grid(visible=grv, which='major', axis=graxis)

        # Increase margins for larger fonts so labels are not clipped.
        base_fontsize = 10
        label_ratio = self.fontsizelabel / base_fontsize
        ticks_ratio = self.fontsizeticks / base_fontsize
        # Cap margins so the plot area does not collapse for large font sizes.
        left   = min(0.12 * label_ratio + 0.05 * ticks_ratio, 0.30)
        bottom = min(0.10 * label_ratio + 0.04 * ticks_ratio, 0.25)
        self.fig.subplots_adjust(left=left, bottom=bottom, right=0.97, top=0.97)
        self.canvas.draw()

        self.flag = True

    def save_figure(self) -> None:
        """
        Save the current designed profile figure.
        現在の調整済みプロファイル図を画像ファイルとして保存する。
        """
        if not self.flag:
            return
        try:
            base = os.path.splitext(self.parent.filename)[0] + "_profile.png"
            initial_dir = self.parent._default_save_dir()
        except AttributeError:
            base = "profile.png"
            initial_dir = os.getcwd()
        save_figure_with_dialog(
            self.modal_window, self.fig,
            initial_name=base,
            initial_dir=initial_dir,
            title=_("プロファイル画像を保存"),
        )
            
    def _walk_widgets(self, root: tk.Misc) -> Iterator[tk.Misc]:
        """
        Recursively yield widgets under `root`.
        `root` 配下のウィジェットを再帰的に列挙する。

        Parameters
        ----------
        root
            Widget whose descendants are walked.
            子孫をたどるウィジェット。

        Yields
        ------
        tk.Misc
            Every descendant of `root`, each child before its own children.
            `root` のすべての子孫。各子をその子より先に返す。
        """
        for child in root.winfo_children():
            yield child
            yield from self._walk_widgets(child)

    def disable_widgets(self) -> None:
        """
        Disable controls in the parent window while the modal editor is open.
        モーダル編集ウィンドウ表示中に親ウィンドウの操作部を無効化する。
        """
        for widget in self._walk_widgets(self.parent.labelFrame):
            # ttk widgets use state(); classic tk widgets use config(state=...).
            if isinstance(widget, (ttk.Button, ttk.Entry, ttk.Combobox, ttk.Checkbutton)):
                try:
                    widget.state(['disabled'])
                except tk.TclError:
                    pass
            elif isinstance(widget, (tk.Button, tk.Entry, tk.Text)):
                try:
                    widget.config(state='disabled')
                except tk.TclError:
                    pass
            elif isinstance(widget, ttk.Label):
                try:
                    widget.state(['disabled'])
                except tk.TclError:
                    pass
            elif isinstance(widget, tk.Label):
                try:
                    widget.config(fg='gray')
                except tk.TclError:
                    pass
    
    def enable_widgets(self) -> None:
        """
        Re-enable controls in the parent window after the modal editor closes.
        モーダル編集ウィンドウ終了後に親ウィンドウの操作部を再有効化する。
        """
        for widget in self._walk_widgets(self.parent.labelFrame):
            if isinstance(widget, ttk.Combobox):
                try:
                    widget.state(['!disabled', 'readonly'])
                except tk.TclError:
                    pass
            elif isinstance(widget, (ttk.Button, ttk.Entry, ttk.Checkbutton, ttk.Label)):
                try:
                    widget.state(['!disabled'])
                except tk.TclError:
                    pass
            elif isinstance(widget, (tk.Button, tk.Entry, tk.Text)):
                try:
                    widget.config(state='normal')
                except tk.TclError:
                    pass
            elif isinstance(widget, tk.Label):
                try:
                    widget.config(fg='black')
                except tk.TclError:
                    pass

class App(tk.Tk, UnconfirmedEntryMixin):
    """
    Main window for loading AFM images and extracting height profiles.
    AFM 画像を読み込み、高さプロファイルを抽出するメインウィンドウ。

    Attributes
    ----------
    scale_um
        Physical scan size in micrometers used to map display coordinates to pixels.
        表示座標をピクセルへ変換するための物理スキャンサイズ (µm)。
    unit
        Current length-display unit shown on the heatmap and profile axes.
        ヒートマップとプロファイル軸に表示する現在の長さ単位。
    vmin
        Lower heatmap color-limit value in nanometers.
        ヒートマップ色範囲の下限値 (nm)。
    vmax
        Upper heatmap color-limit value in nanometers.
        ヒートマップ色範囲の上限値 (nm)。
    linewidth
        Sampling width in pixels passed to `skimage.measure.profile_line`.
        `skimage.measure.profile_line` に渡すサンプリング線幅 (px)。
    reduce_func
        Aggregation function used when the sampling line covers multiple pixels.
        サンプリング線が複数ピクセルを含む場合に使う集計関数。
    xlist
        Marked point x-coordinates stored internally in micrometers.
        内部的に µm 単位で保持する打点 x 座標。
    ylist
        Marked point y-coordinates stored internally in micrometers.
        内部的に µm 単位で保持する打点 y 座標。
    profilex
        Concatenated profile-distance axis stored internally in micrometers.
        内部的に µm 単位で保持する連結済みプロファイル距離軸。
    profiley
        Concatenated AFM height profile stored in nanometers.
        nm 単位で保持する連結済み AFM 高さプロファイル。
    """

    def __init__(self) -> None:
        """
        Initialize the main profiler window and persistent plotting state.
        メインプロファイラーウィンドウと永続的な描画状態を初期化する。
        """
        super().__init__()
        self.title(PLUGIN_INFO["name"])
        setup_matplotlib_style(font_size=12)

        self._clam_bg = setup_ttk_theme(self)

        apply_window_size(self, 1280, 720, min_w=1100, min_h=580)
        self.resizable(True, True)

        # Track whether the heatmap and profile canvases currently contain data.
        self.flag1 = False
        self.flag2 = False

        # Input is always in µm. The radio button only switches the displayed
        # axis-tick unit (µm/nm) without changing this stored value.
        # 入力欄は µm 固定。ラジオボタンは軸目盛の表示単位 (µm/nm) を切り替えるだけで、
        # ここに保持する値そのものは変化させない（GUI01 / GUI04 と同仕様）。
        # scale_um is the X (width) size; scale_y_um is the optional Y (height)
        # size for rectangular scans. None means "same as X" (square scan).
        # scale_um は X（幅）サイズ、scale_y_um は矩形スキャン用の任意の Y（高さ）
        # サイズ。None は「X と同値」（正方スキャン）を意味する。
        self.scale_um = DEFAULT_IMAGE_SIZE_UM
        self.scale_y_um = None
        self.unit = UNIT_MICROMETER
        # Heatmap height range is stored in nanometers and shared with GUI01/GUI04 defaults.
        # ヒートマップ高さ範囲は nm で保持し、GUI01 / GUI04 と共通の既定値を使う。
        self.vmin = float(DEFAULT_VMIN)
        self.vmax = float(DEFAULT_VMAX)
        # Fiber mask of the loaded image, available only for GUI01 bundles.
        # It sharpens the auto vmin/vmax estimate and stays None for raw
        # text/CSV/.npy/.gwy input, where the estimate falls back to a
        # mask-free rule.
        # 読み込み中画像のファイバーマスク。GUI01 バンドルのときだけ得られ、
        # 自動 vmin/vmax の推定精度を上げる。生のテキスト/CSV/.npy/.gwy では
        # None のままとし、マスク非依存の規則にフォールバックする。
        self._fiber_mask = None
        # True while the displayed array is a bundle's `calibrated`, which the
        # background calibrator stored one row and one column smaller than the
        # scan the recorded scan size describes (see `_image_extent_um`).
        # 表示中の配列がバンドルの `calibrated` のとき True。背景補正器は、記録
        # された走査範囲が表す画像より 1 行 1 列小さく保存する（`_image_extent_um` 参照）。
        self._bundle_trimmed = False
        # Path of the last file whose array loaded successfully.
        # 配列の読み込みに最後に成功したファイルのパス。
        self._loaded_path = None
        # Scan size of the .gwy channel last loaded (None for other inputs);
        # a channel switch compares it with the new channel's.
        # 最後に読み込んだ .gwy チャンネルの走査範囲（他の入力では None）。
        # チャンネル切替時に新しいチャンネルの範囲と比べる。
        self._gwy_scan_size = None
        self.linewidth = 3
        # NaN-aware, because samples beyond the image edge are NaN (see
        # profile_between_points) and are left out of the aggregation.
        # 画像の外の標本は NaN になる（profile_between_points 参照）ので、NaN を
        # 除いて集計する関数を使う。
        self.reduce_func = np.nanmax
        # Band patches visualizing the profile_line sampling width on the heatmap.
        # Kept in data coordinates so pan/zoom rescales them automatically.
        # ヒートマップ上に profile_line のサンプリング幅を可視化する帯パッチ。
        # データ座標で保持するため、パン/ズーム時に自動で拡縮される。
        self._band_patches = []

        # Auto vmin/vmax follows each loaded image so users can inspect varied files quickly.
        # 自動 vmin/vmax は画像ごとの範囲に追随し、多様な画像を切替確認しやすくする。
        self.auto_vrange_var = tk.BooleanVar(value=True)

        # Use shared project plotting defaults for consistent GUI output.
        self.fs_title = PLOT_FS_DEFAULTS["title_fs"]
        self.fs_label = PLOT_FS_DEFAULTS["label_fs"]
        self.fs_tick  = PLOT_FS_DEFAULTS["tick_fs"]
        self.fs_cbar  = PLOT_FS_DEFAULTS["cbar_fs"]

        # Store mpl_connect ID so file_select() can disconnect stale click handlers.
        self._click_cid = None

        # Create the modal editor wrapper; it opens lazily.
        self.modal = ModalWindow(self)

        # Registry for Entry fields whose text may differ from committed state.
        # Entry 表示文字列と確定済み内部値の差分を管理する登録簿。
        self._init_unconfirmed_registry()

        # Root container for all visible content.
        self.labelFrame = ttk.Frame(self)
        self.labelFrame.pack(fill="both", expand=True, padx=4, pady=4)

        # Only the content row expands vertically.
        self.labelFrame.rowconfigure(0, weight=0)
        self.labelFrame.rowconfigure(1, weight=0)
        self.labelFrame.rowconfigure(2, weight=0)
        self.labelFrame.rowconfigure(3, weight=1)
        self.labelFrame.columnconfigure(0, weight=1)

        # Build each UI region top-to-bottom; creation order is preserved.
        self._build_file_row()
        self._build_param_row()
        self._build_action_row()
        self._build_content_area()

    def _build_file_row(self) -> None:
        """
        Build the file-selection row (Row 0).
        ファイル選択行（Row 0）を構築する。
        """
        # Row 0: file selection.
        file_row = ttk.Frame(self.labelFrame)
        file_row.grid(row=0, column=0, sticky="ew", padx=6, pady=(6, 2))

        load_button = ttk.Button(
            file_row, text=_("参照"), command=self.load_image)
        load_button.grid(row=0, column=0, padx=(0, 8))

        # Placeholder text is replaced with the selected filename after loading.
        self.label2 = ttk.Label(
            file_row, text=_('←このボタンを押してファイルを選んで下さい'),
        )
        self.label2.grid(row=0, column=1, sticky="w")
        self.showfilename = None
        file_row.columnconfigure(1, weight=1)

        # Channel selector for multi-channel Gwyddion .gwy inputs. Hidden until a
        # .gwy with more than one channel is loaded; the topography channel is
        # auto-selected, and changing this dropdown reloads another channel.
        # 複数チャンネルの Gwyddion .gwy 入力用チャンネル選択。チャンネルが複数
        # ある .gwy を読むまで非表示。地形チャンネルを自動選択し、このドロップ
        # ダウンを変更すると別チャンネルを読み込む。
        self.gwy_channel_label = ttk.Label(file_row, text=_("チャンネル"))
        self.gwy_channel_box = ttk.Combobox(file_row, state="readonly", width=22)
        self.gwy_channel_box.bind(
            "<<ComboboxSelected>>", lambda _e: self._on_gwy_channel_change()
        )
        self.gwy_channel_label.grid(row=0, column=2, padx=(8, 2))
        self.gwy_channel_box.grid(row=0, column=3, padx=(0, 4))
        self.gwy_channel_label.grid_remove()
        self.gwy_channel_box.grid_remove()
        # Channels of the current .gwy and the chosen id (None = text / auto).
        # 現在の .gwy のチャンネルと選択中の id（None = テキスト / 自動）。
        self._gwy_channels = []
        self._gwy_channel_id = None

    def _build_param_row(self) -> None:
        """
        Build the parameter row (Row 1).
        パラメータ行（Row 1）を構築する。

        It holds the scale, height range, line width, aggregation method, and
        font sizes.
        スケール・高さ範囲・線幅・計算方法・フォントサイズを並べる。
        """
        # Numeric Entry values are committed only by Enter; unit radios apply immediately.
        # 数値 Entry は Enter でのみ確定し、単位ラジオは選択時に即時反映する。
        param_row = ttk.Frame(self.labelFrame)
        param_row.grid(row=1, column=0, sticky="ew", padx=6, pady=2)

        # Physical-size input stays in micrometers; radios only change displayed tick units.
        # 実寸入力は µm 固定で、ラジオは軸目盛の表示単位だけを切り替える。
        c = 0
        ttk.Label(param_row, text=_("スケール") + " (µm)").grid(row=0, column=c, padx=(0, 4))
        c += 1
        # "X" / "Y" labels mark each axis so first-time users can tell the two
        # fields apart (width vs. height).
        # "X" / "Y" ラベルで各軸を示し、初見のユーザーが 2 つの欄（幅・高さ）を
        # 区別できるようにする。
        ttk.Label(param_row, text="X").grid(row=0, column=c, padx=(0, 2))
        c += 1
        self.entryas = ttk.Entry(param_row, width=6)
        self.entryas.insert(0, self._fmt_num(self.scale_um))
        self.entryas.grid(row=0, column=c, padx=(0, 4))
        self._register_unconfirmed_entry(
            self.entryas,
            lambda: self._fmt_num(self.scale_um),
            self.validate_input1,
        )
        ToolTip(self.entryas, _("AFM 画像の X（幅）方向の実寸") + " (µm)。")
        c += 1
        # Optional Y (height) size for rectangular scans. The "X" / "Y" labels
        # mark which field is which; an empty Y means a square scan (Y = X),
        # reinforced by the "= X" ghost placeholder shown while Y is blank.
        # 矩形スキャン用の任意の Y（高さ）サイズ。"X" / "Y" ラベルでどちらの欄か
        # を示す。Y 空欄は正方スキャン（Y = X）を意味し、Y が空のときに表示する
        # "= X" ゴーストプレースホルダでもそれを補強する。
        ttk.Label(param_row, text="×").grid(row=0, column=c, padx=(0, 2))
        c += 1
        ttk.Label(param_row, text="Y").grid(row=0, column=c, padx=(0, 2))
        c += 1
        self.entry_scale_y = ttk.Entry(param_row, width=6)
        self.entry_scale_y.grid(row=0, column=c, padx=(0, 4))
        self._register_unconfirmed_entry(
            self.entry_scale_y,
            lambda: "" if self.scale_y_um is None
            else self._fmt_num(self.scale_y_um),
            self.validate_scale_y,
        )
        ToolTip(
            self.entry_scale_y,
            _("AFM 画像の Y（高さ）方向の実寸") + " (µm)。\n"
            + _("空欄なら X（幅）と同じ（正方スキャン）。"),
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
            self.entry_scale_y, text="= X", fg="#8a8a8a", bg=field_bg,
            bd=0, padx=0, pady=0, highlightthickness=0,
        )
        # Clicking the ghost text focuses the underlying Entry.
        # ゴーストテキストのクリックで下の Entry にフォーカスを移す。
        self._scale_y_ph.bind(
            "<Button-1>", lambda _e: self.entry_scale_y.focus_set()
        )
        self.entry_scale_y.bind(
            "<FocusIn>", self._refresh_scale_y_placeholder, add="+"
        )
        self.entry_scale_y.bind(
            "<FocusOut>", self._refresh_scale_y_placeholder, add="+"
        )
        self._refresh_scale_y_placeholder()
        c += 1
        # Use the shared U+00B5 micrometer symbol constant for label consistency.
        # µm 表記は UNIT_MICROMETER (U+00B5) に統一する。
        self.unit_var = tk.StringVar(value=self.unit)
        ttk.Radiobutton(
            param_row, text=UNIT_MICROMETER, value=UNIT_MICROMETER,
            variable=self.unit_var, command=self.unit_selected,
        ).grid(row=0, column=c, padx=(0, 2))
        c += 1
        ttk.Radiobutton(
            param_row, text="nm", value="nm",
            variable=self.unit_var, command=self.unit_selected,
        ).grid(row=0, column=c, padx=(0, 12))
        c += 1

        # Height-range controls. Auto mode recalculates vmin/vmax from the current image.
        # 高さ範囲の自動モードでは、現在画像から vmin/vmax を再計算する。
        self.chk_auto_vrange = ttk.Checkbutton(
            param_row, text=_("自動"),
            variable=self.auto_vrange_var,
            command=self._on_auto_vrange_toggle,
        )
        self.chk_auto_vrange.grid(row=0, column=c, padx=(0, 4))
        ToolTip(self.chk_auto_vrange, _(
            "ON時: 画像ごとに vmin/vmax を自動計算。\n"
            "  vmin = 画像最小値 を切り下げ\n"
            "  vmax = 画像最大値 + 1 を切り上げ\n"
            "OFF時: 入力欄の vmin / vmax を固定使用。"
        ))
        c += 1

        ttk.Label(param_row, text="vmin").grid(row=0, column=c, padx=(0, 4))
        c += 1
        self.ent_vmin = ttk.Entry(param_row, width=5)
        self.ent_vmin.insert(0, self._fmt_num(self.vmin))
        self.ent_vmin.grid(row=0, column=c, padx=(0, 2))
        self._register_unconfirmed_entry(
            self.ent_vmin,
            lambda: self._fmt_num(self.vmin),
            self._commit_vrange,
        )
        c += 1
        ttk.Label(param_row, text="vmax").grid(row=0, column=c, padx=(0, 2))
        c += 1
        self.ent_vmax = ttk.Entry(param_row, width=5)
        self.ent_vmax.insert(0, self._fmt_num(self.vmax))
        self.ent_vmax.grid(row=0, column=c, padx=(0, 12))
        self._register_unconfirmed_entry(
            self.ent_vmax,
            lambda: self._fmt_num(self.vmax),
            self._commit_vrange,
        )
        c += 1

        # Put the tooltip on the label; the Entry is mainly keyboard-operated.
        lw_label = ttk.Label(param_row, text=_("線幅（ピクセル）:"))
        lw_label.grid(row=0, column=c, padx=(0, 4))
        ToolTip(lw_label, _(
            "高さプロファイルを取得する線分の垂直方向の幅（ピクセル数）。\n"
            "1 にすると線分の真上のみ、3 以上にすると周囲数ピクセルも含めて\n"
            "下の「計算方法」で集計した値が高さとして使われます。\n"
            "ナノファイバーの場合、3〜5 程度に設定するとノイズの影響を抑えられます。\n"
            "設定した幅は左のヒートマップ上に青い帯として表示され、"
            "表示を拡大・縮小すると、帯の幅も合わせて変わります。"
        ))
        c += 1
        self.entrylw = ttk.Entry(param_row, width=4)
        self.entrylw.insert(0, self.linewidth)
        self.entrylw.grid(row=0, column=c, padx=(0, 12))
        self._register_unconfirmed_entry(
            self.entrylw,
            lambda: self._fmt_num(self.linewidth),
            self.input_lw,
        )
        c += 1

        # Aggregation method for profile_line when line width covers multiple pixels.
        # 線幅が複数ピクセルを含む場合の profile_line 集計方法。
        rf_label = ttk.Label(param_row, text=_("計算方法"))
        rf_label.grid(row=0, column=c, padx=(0, 4))
        ToolTip(rf_label, _(
            "上の「線幅」が 2 以上のとき、線分垂直方向の複数ピクセルから\n"
            "1 つの高さ値を決める集計方法。\n"
            "「最大」: 最も高い値を採用（ファイバー本体の高さを拾いやすい）\n"
            "「最小」: 最も低い値を採用（背景レベルの確認に有用）\n"
            "「平均」: 平均値を採用（ノイズを平滑化したいとき）"
        ))
        c += 1
        optionrf = [_("最大"), _("最小"), _("平均")]
        self.rfbox = ttk.Combobox(
            param_row, values=optionrf, state="readonly",
            width=localized_combobox_width(optionrf, min_width=4, max_width=12),
        )
        self.rfbox.set(optionrf[0])
        self.rfbox.bind("<<ComboboxSelected>>", self.rf_selected)
        self.rfbox.grid(row=0, column=c, padx=(0, 12))
        c += 1

        # Heatmap font-size controls use shared defaults and Enter-to-commit behavior.
        # ヒートマップのフォントサイズは共通既定値を使い、Enter で確定する。
        ttk.Label(param_row, text=_("フォントサイズ：タイトル")).grid(
            row=0, column=c, padx=(0, 2))
        c += 1
        self.entry_fs_title = ttk.Entry(param_row, width=4)
        self.entry_fs_title.insert(0, self.fs_title)
        self.entry_fs_title.grid(row=0, column=c, padx=(0, 6))
        self._register_unconfirmed_entry(
            self.entry_fs_title,
            lambda: self._fmt_num(self.fs_title),
            self.validate_font_sizes,
        )
        c += 1

        ttk.Label(param_row, text=_("軸ラベル")).grid(row=0, column=c, padx=(0, 2))
        c += 1
        self.entry_fs_label = ttk.Entry(param_row, width=4)
        self.entry_fs_label.insert(0, self.fs_label)
        self.entry_fs_label.grid(row=0, column=c, padx=(0, 6))
        self._register_unconfirmed_entry(
            self.entry_fs_label,
            lambda: self._fmt_num(self.fs_label),
            self.validate_font_sizes,
        )
        c += 1

        ttk.Label(param_row, text=_("軸目盛")).grid(row=0, column=c, padx=(0, 2))
        c += 1
        self.entry_fs_tick = ttk.Entry(param_row, width=4)
        self.entry_fs_tick.insert(0, self.fs_tick)
        self.entry_fs_tick.grid(row=0, column=c, padx=(0, 6))
        self._register_unconfirmed_entry(
            self.entry_fs_tick,
            lambda: self._fmt_num(self.fs_tick),
            self.validate_font_sizes,
        )
        c += 1

        ttk.Label(param_row, text=_("カラーバー")).grid(row=0, column=c, padx=(0, 2))
        c += 1
        self.entry_fs_cbar = ttk.Entry(param_row, width=4)
        self.entry_fs_cbar.insert(0, self.fs_cbar)
        self.entry_fs_cbar.grid(row=0, column=c, padx=(0, 0))
        self._register_unconfirmed_entry(
            self.entry_fs_cbar,
            lambda: self._fmt_num(self.fs_cbar),
            self.validate_font_sizes,
        )
        c += 1

    def _build_action_row(self) -> None:
        """
        Build the point-cancel action row (Row 2).
        打点取り消し操作行（Row 2）を構築する。
        """
        # Row 2: point-cancel actions and operation guide.
        action_row = ttk.Frame(self.labelFrame)
        action_row.grid(row=2, column=0, sticky="ew", padx=6, pady=2)

        # Remove the most recently marked point.
        buttoncl = ttk.Button(
            action_row, text=_("一点取り消し"), command=self.cancel_plot)
        buttoncl.grid(row=0, column=0, padx=(0, 6))

        # Remove all marked points.
        buttoncl2 = ttk.Button(
            action_row, text=_("全点取り消し"), command=self.clear_all_points)
        buttoncl2.grid(row=0, column=1, padx=(0, 16))

        # Reserve guide-label space; text is filled after a file is loaded.
        self.guide_label = ttk.Label(action_row, text="", anchor="w")
        self.guide_label.grid(row=0, column=2, sticky="w")
        action_row.columnconfigure(2, weight=1)

    def _build_content_area(self) -> None:
        """
        Build the content area (Row 3): heatmap panel, separator, profile panel.
        コンテンツ領域（Row 3）: ヒートマップ・セパレータ・プロファイルを構築する。
        """
        # Row 3: content area with heatmap panel, separator, and profile panel.
        content_row = ttk.Frame(self.labelFrame)
        content_row.grid(row=3, column=0, sticky="nsew", padx=6, pady=(2, 6))
        # Left and right panels expand equally; the center separator stays fixed.
        content_row.columnconfigure(0, weight=1, uniform="panels")
        content_row.columnconfigure(1, weight=0)  # Separator
        content_row.columnconfigure(2, weight=1, uniform="panels")
        content_row.rowconfigure(0, weight=1)

        # -- Center separator: visually separates heatmap and profile workflows. --
        # Grid placement is order-independent, so the separator is created here.
        ttk.Separator(content_row, orient="vertical").grid(
            row=0, column=1, sticky="ns", padx=4,
        )

        self._build_heatmap_panel(content_row)
        self._build_profile_panel(content_row)

    def _build_heatmap_panel(self, content_row) -> None:
        """
        Build the left heatmap panel with its toolbar and action buttons.
        左側のヒートマップパネル（ツールバー・操作ボタン付き）を構築する。
        """
        # -- Left panel: heatmap --
        self.heatmap_panel = ttk.Frame(content_row)
        self.heatmap_panel.grid(row=0, column=0, sticky="nsew", padx=(0, 4))
        # Canvas above, toolbar and buttons below.
        self.heatmap_panel.rowconfigure(0, weight=1)
        self.heatmap_panel.rowconfigure(1, weight=0)
        self.heatmap_panel.columnconfigure(0, weight=1)

        # Create the heatmap figure; figure inches are independent of screen pixels.
        self.fig, self.ax = plt.subplots(figsize=(5, 4.5))
        self.canvas = FigureCanvasTkAgg(self.fig, self.heatmap_panel)
        # Let the heatmap canvas expand with the panel.
        self.canvas.get_tk_widget().grid(row=0, column=0, sticky="nsew")

        # Toolbar plus whole-view and image-save buttons, kept on a single row.
        heatmap_tb_row = ttk.Frame(self.heatmap_panel)
        heatmap_tb_row.grid(row=1, column=0, sticky="ew", pady=(4, 0))

        # Pack the custom save button (side="right") BEFORE the toolbar so the
        # toolbar's growable coordinate readout can never squeeze it on hover.
        # ツールバーの座標表示はホバー時に横へ伸びるため、独自ボタンを先に右側へ確保し、
        # 押し潰されないようにする。
        # Custom image-save button exports the current heatmap figure.
        button_save_img = ttk.Button(
            heatmap_tb_row, text=_("画像を保存"), command=self.save_heatmap_image)
        button_save_img.pack(side="right", padx=(8, 0))

        # Keep only Pan/Zoom from the matplotlib toolbar; custom buttons handle
        # the whole view and saving.
        # matplotlib ツールバーは Pan/Zoom だけ残し、全体表示/保存は独自ボタンで扱う。
        # The shared helper also folds in the pack-propagation, clam-background,
        # and do-not-destroy-Back/Forward workarounds (see afm_nanofiber_analyzer/ui_tools.py).
        # 共通ヘルパーが pack 伝播・clam 背景・Back/Forward を破棄しない回避策も
        # まとめて適用する（afm_nanofiber_analyzer/ui_tools.py 参照）。
        toolbar_frame, toolbar = build_pan_zoom_toolbar(
            heatmap_tb_row, self.canvas, clam_bg=self._clam_bg)

        # The whole-view button goes inside the toolbar, right of Zoom. The
        # toolbar packs its coordinate readout with side="right", so a button
        # packed with side="left" now lands between Zoom and the readout, and
        # the readout grows to the right without moving any button.
        # 全体表示ボタンはツールバー内のズームの右に置く。ツールバーは座標表示を
        # side="right" で配置済みなので、side="left" で追加したボタンはズームと
        # 座標表示の間に入り、座標表示が伸びてもボタンは動かない。
        button_whole_view = ttk.Button(
            toolbar, text=_("全体表示"), command=self.home)
        button_whole_view.pack(side="left", padx=(4, 8))

        # Place the toolbar last (side="left", no fill/expand) so it occupies only its own
        # width and leaves the rest of the row for the custom buttons packed above.
        # ツールバーは最後に左寄せ（fill/expand なし）で配置し、自分の幅だけ占有して
        # 残りを上で確保した独自ボタンへ渡す。
        toolbar_frame.pack(side="left")

        self.canvas.draw()

    def _build_profile_panel(self, content_row) -> None:
        """
        Build the right profile panel and lazy-canvas placeholders.
        右側のプロファイルパネルと遅延生成キャンバスのプレースホルダを構築する。
        """
        # -- Right panel: height profile --
        self.profile_panel = ttk.Frame(content_row)
        self.profile_panel.grid(row=0, column=2, sticky="nsew", padx=(4, 0))
        self.profile_panel.rowconfigure(0, weight=1)
        self.profile_panel.rowconfigure(1, weight=0)
        self.profile_panel.columnconfigure(0, weight=1)

        # The profile canvas is created lazily by make_profile(); show a guide initially.
        # プロファイル描画用キャンバスは make_profile() で遅延作成し、初期状態では操作ガイドを表示する。
        self.profile_canvas_container = ttk.Frame(self.profile_panel)
        self.profile_canvas_container.grid(row=0, column=0, sticky="nsew")
        self.profile_canvas_container.rowconfigure(0, weight=1)
        self.profile_canvas_container.columnconfigure(0, weight=1)

        # Placeholder shown while no profile is drawn. Right-clicking is the one
        # action a first-time user has to discover, so it is set large and bold.
        # 初めての利用者が見つけるべき操作は右クリックの打点なので、大きく太字で示す。
        self.profile_placeholder = ttk.Frame(self.profile_canvas_container)
        self.profile_placeholder.grid(row=0, column=0, sticky="nsew")
        self.profile_placeholder.rowconfigure(0, weight=1)
        self.profile_placeholder.rowconfigure(3, weight=1)
        self.profile_placeholder.columnconfigure(0, weight=1)
        base_font = tkfont.nametofont("TkDefaultFont")
        self._placeholder_font = base_font.copy()
        self._placeholder_font.configure(
            size=round(base_font.cget("size") * 1.5), weight="bold")
        ttk.Label(
            self.profile_placeholder,
            text=_("ヒートマップ上を右クリックして打点"),
            font=self._placeholder_font,
            anchor="center",
            justify="center",
        ).grid(row=1, column=0, pady=(0, 6))
        ttk.Label(
            self.profile_placeholder,
            text=_("2点以上打つと、その間の高さプロファイルを表示します。"),
            anchor="center",
            justify="center",
            foreground="gray",
        ).grid(row=2, column=0)

        # Button row for profile export/layout actions, initially empty.
        self.profile_button_row = ttk.Frame(self.profile_panel)
        self.profile_button_row.grid(row=1, column=0, sticky="ew", pady=(4, 0))
        # Buttons are created by make_profile() and hidden by hide_profile_canvas().
        self.buttonsavecsv = None
        self.button_save_profile_img = None
        self.open_button = None
        # Matplotlib objects for the profile panel, set by make_profile().
        self.image_widget2 = None
        self.canvas2 = None
        self.fig2 = None
        self.ax2 = None

    # ---------- Callbacks and logic ----------
    # Unconfirmed-entry behavior is implemented by ui_tools.UnconfirmedEntryMixin.
    # 未確定 Entry の共通処理は ui_tools.UnconfirmedEntryMixin に集約している。

    def validate_font_sizes(self) -> bool:
        """
        Validate and commit heatmap/profile font-size entries together.
        ヒートマップ・プロファイル用フォントサイズをまとめて検証・確定する。

        Returns
        -------
        bool
            True if all font sizes were committed; False if validation failed.
            全フォントサイズを確定できた場合は True、不正値なら False。
        """
        keys = ("fs_title", "fs_label", "fs_tick", "fs_cbar")

        def _on_success():
            if self.flag1:
                # Font size only — reuse the cached image array.
                # フォントサイズの変更だけなのでキャッシュ済み画像を再利用する。
                self.image_showing(reload=False)
                self.line_redraw()
            # Profile axes also use fs_label/fs_tick, so redraw if visible.
            if self.flag2:
                self.make_profile()

        return self._commit_float_fields(
            [
                (self.entry_fs_title, "fs_title", "title"),
                (self.entry_fs_label, "fs_label", "label"),
                (self.entry_fs_tick,  "fs_tick",  "tick"),
                (self.entry_fs_cbar,  "fs_cbar",  "cbar"),
            ],
            # Limit values that would not error in matplotlib but would break layout.
            validator=lambda v: None if all(1 <= v[k] <= 60 for k in keys)
            else _("フォントサイズは 1〜60 の範囲で入力してください"),
            on_success=_on_success,
        )

    def validate_input1(self) -> bool:
        """
        Validate and commit the physical image scale in micrometers.
        画像実寸スケール (µm) を検証・確定する。

        Returns
        -------
        bool
            True if the scale was committed; False if validation failed.
            スケール値を確定できた場合は True、不正値なら False。
        """
        # Capture the effective per-axis scales before the commit so stored
        # points can be rescaled by each axis's own ratio (Y follows X when
        # the Y entry is empty, so changing X then rescales Y as well).
        # コミット前に軸別の実効スケールを控え、各軸の比率で打点を再変換する
        # （Y 欄が空なら Y は X に従うので、X 変更時は Y も再変換される）。
        old_x, old_y = self._scale_xy_um()

        def _on_success():
            if self.flag1:
                # Scale value only changes the axis extent, not the pixel data
                # itself — keep using the cached image array.
                # スケール値の変更は軸の extent を変えるだけで画素データ自体は変わらない。
                # キャッシュ済み画像を使い回す。
                self.image_showing(reload=False)
                new_x, new_y = self._scale_xy_um()
                self._rescale_points(old_x, new_x, old_y, new_y)

        return self._commit_float_fields(
            [(self.entryas, "scale_um", "scale_um")],
            validator=lambda v: None if v["scale_um"] > 0
            else _("スケール") + " (µm) " + _("は正の数を入力してください"),
            on_success=_on_success,
        )

    def validate_scale_y(self) -> bool:
        """
        Validate and commit the optional Y (height) scale in micrometers.
        任意の Y（高さ）スケール (µm) の入力欄を検証・確定する。

        An empty field commits ``None`` (Y follows X, square scan); a non-empty
        field must be positive. Stored points are rescaled along Y by the
        change in the effective Y scale.
        空欄は ``None`` を確定し（Y は X に従う＝正方スキャン）、非空欄は正の数で
        あること。実効 Y スケールの変化分だけ打点を Y 方向に再変換する。

        Returns
        -------
        bool
            True when the field was committed; False after an error dialog for
            a non-numeric or non-positive value.
            確定できたら True。数値でないか正でない値なら、エラーダイアログを出して
            False。
        """
        old_x, old_y = self._scale_xy_um()
        raw = self.entry_scale_y.get().strip()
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
                    _("スケール") + " (µm) " + _("は正の数を入力してください"),
                )
                return False
            self.scale_y_um = value
            committed = self._fmt_num(value)
        rewrite_entries(((self.entry_scale_y, committed),))
        mark_entry_state(self.entry_scale_y, committed)
        # Re-show the "= X" ghost when the field committed back to empty.
        # 空欄に確定した場合は "= X" ゴーストを再表示する。
        self._refresh_scale_y_placeholder()
        if self.flag1:
            self.image_showing(reload=False)
            new_x, new_y = self._scale_xy_um()
            self._rescale_points(old_x, new_x, old_y, new_y)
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
        refresh_entry_placeholder(self.entry_scale_y, self._scale_y_ph)

    def _scale_xy_um(self) -> tuple:
        """
        Return the (X, Y) scan size in micrometers; Y falls back to X when unset.
        走査範囲 (X, Y) を µm で返す。Y 未設定時は X にフォールバックする。
        """
        return scale_xy_um(self.scale_um, self.scale_y_um)

    def _image_extent_um(self) -> tuple:
        """
        Return the (X, Y) physical extent of the displayed array in micrometers.
        表示中の配列が占める物理範囲 (X, Y) を µm で返す。

        For a GUI01 bundle the scale entries hold the recorded scan size, which
        spans one pixel more per axis than the stored ``calibrated`` array,
        because the background calibrator trims the first row and column.
        `afm_nanofiber_analyzer.bundle_schema.pixel_size_nm` converts it, as `afm_nanofiber_analyzer.measure` does, so
        a profile measures distances with the same pixel size as GUI03 and
        GUI04. Other inputs are not trimmed, and their scan size is the extent
        of the array itself.
        GUI01 バンドルでは、スケール欄は記録された走査範囲を保持する。背景補正器が
        先頭の 1 行 1 列を削るため、走査範囲は保存された ``calibrated`` 配列より
        各軸 1 画素分広い。`afm_nanofiber_analyzer.measure` と同じく `afm_nanofiber_analyzer.bundle_schema.pixel_size_nm`
        で換算し、プロファイルの距離を GUI03・GUI04 と同じサンプリング間隔（nm/px）で測る。
        その他の入力は削られていないため、走査範囲がそのまま配列の範囲になる。
        """
        x_um, y_um = self._scale_xy_um()
        if not self._bundle_trimmed:
            return x_um, y_um
        return (
            pixel_size_nm(x_um, self.image_w) * self.image_w / 1000.0,
            pixel_size_nm(y_um, self.image_h) * self.image_h / 1000.0,
        )

    def _rescale_points(self, old_x: float, new_x: float,
                        old_y: float, new_y: float) -> None:
        """
        Rescale stored micrometer points when the physical scale changes.
        実寸スケール変更時に、µm 単位で保持した打点を再変換する。

        Points are kept at the same pixel location, so each axis is scaled by
        its own new/old ratio.
        打点は同じ画素位置に保つため、各軸を自身の new/old 比で拡縮する。
        """
        if not self.xlist:
            return
        self.xlist = (np.array(self.xlist) * new_x / old_x).tolist()
        self.ylist = (np.array(self.ylist) * new_y / old_y).tolist()
        self.line_redraw()
        if self.flag2:
            self.make_profile()

    def _get_extent_scale_xy_and_unit(self) -> tuple:
        """
        Return per-axis extent scales and the shared unit label.
        軸別の extent スケールと共通の単位ラベルを返す。

        X uses the width scale and Y the height scale, so rectangular scans draw
        with the correct physical aspect. Both come from `_image_extent_um`, the
        extent of the displayed array. Nanometer display multiplies by 1000.
        X は幅スケール、Y は高さスケールを使い、矩形スキャンを正しい物理アスペクト
        で描画する。どちらも表示中の配列の範囲（`_image_extent_um`）から取る。
        nm 表示では 1000 倍する。
        """
        return extent_scales_xy_and_unit(*self._image_extent_um(), self.unit_var.get())

    def _default_save_dir(self) -> str:
        """
        Return the directory of the loaded input file for save dialogs.
        保存ダイアログ用に、読み込んだ入力ファイルのフォルダを返す。
        """
        path = getattr(self, "path", "")
        if path:
            return os.path.dirname(path) or os.getcwd()
        return os.getcwd()

    def home(self) -> None:
        """
        Reset the heatmap view without reloading image data.
        画像データを再読込せずにヒートマップ表示をリセットする。
        """
        if self.flag1:
            # Zoom reset only — no need to re-read the file.
            # ズームを元に戻すだけなのでファイル再読込は不要。
            self.image_showing(reload=False)
            self.line_redraw()
            
    def save_heatmap_image(self) -> None:
        """
        Save the current heatmap figure as an image file.
        現在のヒートマップ図を画像ファイルとして保存する。
        """
        if not self.flag1:
            messagebox.showinfo(_("情報"), _("先にファイルを読み込んでください。"))
            return
        save_figure_with_dialog(
            self, self.fig,
            initial_name=os.path.splitext(self.filename)[0] + ".png",
            initial_dir=self._default_save_dir(),
            title=_("ヒートマップを保存"),
        )

    def save_profile_image(self) -> None:
        """
        Save the current profile figure as an image file.
        現在のプロファイル図を画像ファイルとして保存する。
        """
        if not self.flag2:
            messagebox.showinfo(_("情報"), _("先に高さプロファイルを描画してください。"))
            return
        try:
            base = os.path.splitext(self.filename)[0] + "_profile.png"
        except AttributeError:
            base = "profile.png"
        save_figure_with_dialog(
            self, self.fig2,
            initial_name=base,
            initial_dir=self._default_save_dir(),
            title=_("プロファイル画像を保存"),
        )

    def unit_selected(self) -> None:
        """
        Apply the selected length display unit to heatmap and profile axes.
        選択された長さ表示単位をヒートマップとプロファイル軸に反映する。
        """
        self.unit = self.unit_var.get()
        if self.flag1:
            # Unit switch updates axis ticks/labels only; cached image is reused.
            # 単位切替は軸目盛とラベルだけを更新する。キャッシュ済み画像をそのまま使う。
            self.image_showing(reload=False)
            self.line_redraw()
        if self.flag2:
            self.make_profile()

    def _get_extent_scale_and_unit(self) -> tuple:
        """
        Return display-side scale and unit label for axis ticks.
        軸目盛表示用のスケール値と単位ラベルを返す。
        """
        return extent_scale_and_unit(self.scale_um, self.unit_var.get())

    def _commit_vrange(self) -> bool:
        """
        Validate and commit heatmap vmin/vmax entries together.
        ヒートマップの vmin/vmax 入力欄をまとめて検証・確定する。
        """
        def _on_success():
            if self.flag1:
                # Only vmin/vmax change — reuse the cached image data.
                # vmin/vmax の変更だけなのでキャッシュ済み画像を再利用する。
                self.image_showing(reload=False)
                self.line_redraw()

        return self._commit_float_fields(
            [
                (self.ent_vmin, "vmin", "vmin"),
                (self.ent_vmax, "vmax", "vmax"),
            ],
            validator=lambda v: None if v["vmax"] >= v["vmin"]
            else _("左側に最小値を入力してください"),
            on_success=_on_success,
        )

    def _on_auto_vrange_toggle(self) -> None:
        """
        Recompute vmin/vmax when auto range is enabled.
        自動レンジが有効化されたときに vmin/vmax を再計算する。
        """
        if not self.auto_vrange_var.get():
            return
        # Nothing to recompute until an image has been loaded.
        if not self.flag1 or getattr(self, "img", None) is None:
            return
        self._apply_auto_vrange(self.img, mask=self._fiber_mask, log=False)
        # Redraw using cached image data with updated vmin/vmax.
        self.image_showing(reload=False)
        self.line_redraw()

    def input_lw(self) -> bool:
        """
        Validate and commit the profile sampling line width.
        プロファイル取得線幅を検証・確定する。

        Returns
        -------
        bool
            True if the line width was committed; False if validation failed.
            線幅を確定できた場合は True、不正値なら False。
        """
        def _on_success():
            # Update only the band patches in place so the current pan/zoom
            # view is kept (image_showing would reset the view limits).
            # 帯パッチだけをその場で更新し、現在のパン/ズーム表示を保持する
            # （image_showing を呼ぶと表示範囲がリセットされるため）。
            if self.flag1:
                self._redraw_bands()
                self.canvas.draw_idle()
            if self.flag2:
                self.make_profile()

        # profile_line places the samples across the line at offsets
        # -(w - 1)/2 ... (w - 1)/2 pixels, one pixel apart. An odd width w
        # puts one sample on the line and whole pixels to either side; an even
        # width puts the samples half a pixel off the line on either side and
        # none on the line itself. A width below one would be committed and
        # then fail inside the redraw.
        # profile_line は線を横切る標本を、中心から -(w - 1)/2 〜 (w - 1)/2 画素の
        # 位置に 1 画素間隔で置く。奇数の w では線の上に 1 つ、両側に整数画素ずつ
        # 並ぶが、偶数では線から半画素ずれた両側に並び、線の上には標本が無い。
        # 1 未満の幅は確定された後、再描画の中で失敗する。
        return self._commit_float_fields(
            [(self.entrylw, "linewidth", "linewidth", int)],
            validator=lambda v: None
            if v["linewidth"] >= 1 and v["linewidth"] % 2 == 1
            else _("1 以上の奇数を入力してください。"),
            on_success=_on_success,
        )

    def rf_selected(self, event: tk.Event) -> None:
        """
        Update the profile aggregation function from the combobox selection.
        Combobox の選択からプロファイル集計関数を更新する。

        Parameters
        ----------
        event
            Tkinter combobox selection event. The value is read from `self.rfbox`.
            Tkinter の Combobox 選択イベント。値は `self.rfbox` から読み取る。
        """
        rf = self.rfbox.get()
        if rf == _("最大"):
            self.reduce_func = np.nanmax
        elif rf == _("最小"):
            self.reduce_func = np.nanmin
        elif rf == _("平均"):
            self.reduce_func = np.nanmean
        if self.flag2:
            self.make_profile()

    def load_array_file(self, path: str) -> np.ndarray | None:
        """
        Load a 2D AFM height array from bundle, NumPy, text, CSV, or .gwy input.
        バンドル、NumPy、テキスト、CSV、.gwy 入力から 2D AFM 高さ配列を読み込む。

        Parameters
        ----------
        path
            File path selected by the user.
            ユーザーが選択したファイルパス。

        Returns
        -------
        ndarray or None
            Loaded 2D height array, or None after showing an error dialog.
            読み込んだ 2D 高さ配列。失敗時はエラーダイアログ表示後に None。
        """
        data = None
        err_detail = ""
        gwy_scan_size = None
        # Only a bundle carries a fiber mask; clear the previous one first so a
        # later load cannot reuse the mask of the file loaded before it.
        # ファイバーマスクを持つのはバンドルだけなので、先に前回分を捨てる。
        # そうしないと後続の読み込みが前ファイルのマスクを使い回してしまう。
        self._fiber_mask = None

        try:
            if path.endswith(BUNDLE_EXT):
                # For GUI01 .b2z bundles, use the background-corrected calibrated image.
                # GUI01 の .b2z バンドルでは、BG 補正済みの calibrated 画像を使う。
                bundle = load_bundle(path, keys=["calibrated"])
                data = bundle["calibrated"]
                # The skeleton is read separately and its absence tolerated:
                # a bundle without it must stay loadable, so a failure here
                # only costs the sharper auto vmin/vmax estimate.
                # スケルトンは別途読み、欠落を許容する。スケルトンを持たない
                # バンドルも従来どおり開ける必要があるため、ここで失敗しても
                # 失うのは自動 vmin/vmax の推定精度だけに留める。
                try:
                    self._fiber_mask = load_bundle(
                        path, keys=["skeletonized"],
                    )["skeletonized"]
                except Exception:
                    self._fiber_mask = None
            elif path.endswith(".npy"):
                # load_blosc2 dispatches on the file's magic bytes, so both a
                # real .npy and a Blosc2 payload saved under a .npy name load
                # here. User-selected files may be untrusted, so it never
                # executes pickled object payloads and rejects a header that
                # declares an oversized array before allocating it.
                # load_blosc2 はマジックバイトで振り分けるため、本物の .npy と
                # .npy 名で保存された Blosc2 payload の双方をここで読み込める。
                # ユーザー選択ファイルは信頼できないため、pickle 化オブジェクトを
                # 実行せず、巨大配列を宣言するヘッダを確保前に拒否する。
                data = load_blosc2(path)
            elif path.lower().endswith(GWY_EXT):
                # Gwyddion native .gwy: load the channel chosen via the channel
                # dropdown (self._gwy_channel_id), defaulting to the
                # auto-selected topography channel when unset.
                # Gwyddion ネイティブ .gwy：チャンネルドロップダウンで選んだ
                # チャンネル（self._gwy_channel_id）を読み込む。未設定時は自動
                # 選択された地形チャンネルを既定とする。
                gwy = load_gwy_image(path, channel=self._gwy_channel_id)
                # The automatic choice falls back to a channel without a length
                # unit when the file holds no height; its values (volts,
                # degrees, or values whose unit was not recorded) would then be
                # shown and saved as Height (nm). Refuse it, as
                # afm_nanofiber_analyzer.pipeline.process_file does; a channel picked in the
                # dropdown is let through.
                # 自動選択は、ファイルに高さが無いとき長さの単位を持たないチャンネル
                # へ落ちる。その値（ボルト、度、単位が記録されていない値）が
                # Height (nm) として表示・保存されてしまうため、
                # afm_nanofiber_analyzer.pipeline.process_file と同じく拒否する。ドロップダウンで
                # 選んだチャンネルは通す。
                selected = gwy.channel
                if (self._gwy_channel_id is None
                        and not selected.is_length_channel):
                    raise ValueError(
                        f"{os.path.basename(path)} has no channel with a length "
                        f"unit, so no height channel could be selected "
                        f"automatically (selected: {selected.display_label} "
                        f"({selected.z_unit or 'no unit'}))"
                    )
                data = gwy.data
                gwy_scan_size = gwy.scan_size
            else:
                # Text / CSV — delegate to the AFM text loader, which auto-detects
                # the header layout (Shimadzu multi-column, Bruker single-column),
                # column count, and file encoding.
                # テキスト / CSV は AFM テキストローダに委譲する。ヘッダ構成
                # （島津多列形式 / Bruker 1 列形式）・列数・エンコーディングを
                # 自動判定する。
                data = load_afm_text(path)
        except Exception as e:
            err_detail = str(e)

        if data is None:
            messagebox.showerror(
                _("エラー"),
                _("ファイルを読み込めませんでした。\n"
                  "サポートしていない形式か、ファイルが壊れている可能性があります。\n"
                  "詳細: {0}").format(err_detail or _("不明なエラー")),
            )
            return None

        # Pixel-to-physical conversion uses per-axis pixel counts, so both
        # non-square pixel arrays and rectangular scans are supported; only a
        # non-2D array is rejected.
        # 画素→物理変換は軸別の画素数を用いるため、非正方形の画素配列と矩形
        # スキャンの双方に対応する。拒否するのは 2 次元でない配列のみ。
        if data.ndim != 2:
            messagebox.showerror(
                _("エラー"),
                _("2 次元配列ではありません (shape={0})。").format(data.shape),
            )
            return None

        # Pixel-grid extents: image_h rows (Y), image_w columns (X).
        # 画素格子の大きさ：image_h 行（Y）、image_w 列（X）。
        self.image_h, self.image_w = data.shape[:2]
        self._bundle_trimmed = path.endswith(BUNDLE_EXT)
        self._loaded_path = path
        self._gwy_scan_size = gwy_scan_size
        return data

    def _apply_loaded_scan_size(self, path: str, scan_size=None) -> bool:
        """
        Default the scale to a file's recorded or header scan size, if any.
        ファイルの記録走査範囲またはヘッダ走査範囲があればスケールを既定化する。

        For `.b2z` bundles the values come from the recorded
        ``spatial_calibration``; text/CSV inputs use instrument-header values,
        and native `.gwy` inputs use the default channel extents. Both axes are
        applied: a distinct Y size keeps a rectangular scan, an equal one
        leaves the Y entry empty (square scan). Inputs without a known scan
        size (e.g. `.npy`) keep the current scale.
        `.b2z` は記録された ``spatial_calibration``、テキスト/CSV は装置ヘッダ、
        ネイティブ `.gwy` は既定チャンネルの範囲から取得する。両軸を適用し、
        Y が異なれば矩形スキャン、等しければ Y 欄は空（正方スキャン）とする。
        走査範囲が不明な入力（`.npy` 等）は現在のスケールを保持する。

        Parameters
        ----------
        path
            Input file whose scan size is read.
            走査範囲を読み取る入力ファイル。
        scan_size
            A scan size (`afm_nanofiber_analyzer.afm_io.ScanSize`) already read, applied instead of
            reading `path`; a channel switch passes the new channel's.
            読み取り済みの走査範囲（`afm_nanofiber_analyzer.afm_io.ScanSize`）。指定時は `path` を
            読まずにこれを適用する。チャンネル切替は新しいチャンネルの値を渡す。

        Returns
        -------
        bool
            True when a scan size was found and applied to the scale entry.
            走査範囲が見つかりスケール入力欄へ適用された場合に True。
        """
        size_um = None
        size_y_um = None
        try:
            if scan_size is not None:
                size_um, size_y_um = scan_size.x_um, scan_size.y_um
            elif path.endswith(BUNDLE_EXT):
                recorded = read_scan_size_from_bundle(path)
                if recorded is not None:
                    size_um, size_y_um = recorded
            elif not path.endswith(".npy"):
                header = read_scan_size(path)
                if header is not None:
                    size_um, size_y_um = header.x_um, header.y_um
        except Exception:
            # A metadata/header read failure must not block loading the image.
            # メタデータ/ヘッダ読み取り失敗で画像読み込みを妨げない。
            size_um = None
            size_y_um = None
        if size_um is None or size_um <= 0:
            return False
        self.scale_um = size_um
        # A distinct Y size keeps a rectangular scan; an equal one leaves the
        # Y entry empty (square scan).
        # Y が異なれば矩形スキャン、等しければ Y 欄は空（正方スキャン）とする。
        if size_y_um is not None and size_y_um > 0 and abs(size_y_um - size_um) > 1e-9:
            self.scale_y_um = size_y_um
        else:
            self.scale_y_um = None
        # Mirror the committed values into the entries and clear the unconfirmed
        # styling so the fields read as confirmed.
        # 確定値を入力欄へ反映し、未確定スタイルを解除して確定表示にする。
        self.entryas.delete(0, "end")
        self.entryas.insert(0, self._fmt_num(self.scale_um))
        self.entry_scale_y.delete(0, "end")
        if self.scale_y_um is not None:
            self.entry_scale_y.insert(0, self._fmt_num(self.scale_y_um))
        # Refresh the "= X" ghost after mirroring the loaded Y size.
        # 読み込んだ Y サイズを反映した後に "= X" ゴーストを更新する。
        self._refresh_scale_y_placeholder()
        try:
            self._refresh_all_entry_states()
        except Exception:
            pass
        return True

    def _setup_gwy_channel_selector(self, path: str) -> None:
        """
        Prepare the channel dropdown for a newly selected input file.
        新しく選択された入力ファイル向けにチャンネルドロップダウンを準備する。

        Resets to auto-selection for every file. For a Gwyddion ``.gwy`` with
        more than one channel, the dropdown is populated and shown with the
        auto-selected topography channel preselected; for single-channel ``.gwy``
        and all other formats it is hidden, since there is nothing to choose.
        ファイルごとに自動選択へリセットする。チャンネルが複数ある Gwyddion
        ``.gwy`` ではドロップダウンを生成・表示し、自動選択された地形チャンネルを
        初期選択にする。単一チャンネルの ``.gwy`` やその他の形式では選ぶ対象が
        無いため非表示にする。
        """
        # New file: start from auto-selection (topography), regardless of format.
        # 新しいファイル：形式によらず自動選択（地形）から始める。
        self._gwy_channels = []
        self._gwy_channel_id = None

        if not path.lower().endswith(GWY_EXT):
            self.gwy_channel_label.grid_remove()
            self.gwy_channel_box.grid_remove()
            return

        try:
            channels = list_gwy_channels(path)
        except Exception:
            # A channel-listing failure must not block loading; load_array_file
            # surfaces the real error when it tries to read the image.
            # チャンネル列挙の失敗で読み込みを止めない。実際のエラーは
            # load_array_file が画像読込時に表示する。
            channels = []

        self._gwy_channels = channels
        if len(channels) <= 1:
            self.gwy_channel_label.grid_remove()
            self.gwy_channel_box.grid_remove()
            return

        default = select_default_channel(channels)
        self._gwy_channel_id = default.channel_id
        self.gwy_channel_box.configure(
            values=[c.display_label for c in channels]
        )
        self.gwy_channel_box.current(channels.index(default))
        self.gwy_channel_label.grid()
        self.gwy_channel_box.grid()

    def _on_gwy_channel_change(self) -> None:
        """
        Reload the image with the channel chosen in the dropdown.
        ドロップダウンで選んだチャンネルで画像を再読み込みする。

        A channel is another image, so the points and the profile of the
        previous one are cleared, and the scale takes the new channel's extent
        when it differs from the previous channel's. A channel that cannot be
        read leaves the previous one selected and on screen.
        チャンネルは別の画像なので、前のチャンネルの打点とプロファイルは消去し、
        新しいチャンネルの範囲が前のチャンネルと違えばスケールをその範囲にする。
        読めないチャンネルでは、前のチャンネルを選択・表示したままにする。
        """
        index = self.gwy_channel_box.current()
        if index < 0 or index >= len(self._gwy_channels):
            return
        previous_id = self._gwy_channel_id
        previous_size = self._gwy_scan_size
        self._gwy_channel_id = self._gwy_channels[index].channel_id
        # Reload from disk with the new channel. load_array_file sets
        # _loaded_path again only when the array was read, which tells a failed
        # load apart.
        # 新しいチャンネルでディスクから再読み込みする。load_array_file は配列を
        # 読めたときだけ _loaded_path を設定し直すので、失敗を見分けられる。
        self._loaded_path = None
        self.image_showing(reload=True)
        if self._loaded_path != self.path:
            self._loaded_path = self.path
            self._gwy_channel_id = previous_id
            for i, channel in enumerate(self._gwy_channels):
                if channel.channel_id == previous_id:
                    self.gwy_channel_box.current(i)
                    break
            return
        if self.flag2:
            self.hide_profile_canvas()
        self.xlist = []
        self.ylist = []
        # Channels of one file can span different extents. The new extent is
        # taken only when it differs, so a scale typed for the file survives a
        # switch between channels of the same extent.
        # 1 つのファイルのチャンネルが異なる範囲を持つことがある。範囲が違うときだけ
        # 新しい範囲を採り、同じ範囲のチャンネル間の切替では手入力のスケールを残す。
        new_size = self._gwy_scan_size
        if (new_size is not None and previous_size is not None
                and (new_size.x_um, new_size.y_um)
                != (previous_size.x_um, previous_size.y_um)):
            self._apply_loaded_scan_size(self.path, scan_size=new_size)
            self.image_showing(reload=False)

    def load_image(self) -> None:
        """
        Open a file dialog and load the selected AFM data file.
        ファイル選択ダイアログを開き、選択された AFM データファイルを読み込む。
        """
        # Initial directory is intentionally omitted so Tk/OS can reuse the
        # process-local file-dialog location. This matches GUI01 / GUI03 / GUI04.
        # 初期ディレクトリは敢えて指定しない。``initialdir`` を渡さないと
        # Tk/OS がプロセス内で直前に開いたダイアログのディレクトリを記憶して
        # 再オープン時にそこを開く。GUI01 / GUI03 / GUI04 と同じ挙動。
        # File-type filter: keep "all files" as the last (most permissive) entry
        # so users can still open arbitrarily named exports. Specific entries
        # mirror the formats accepted by load_array_file.
        # 拡張子フィルタ: load_array_file が受け付ける形式を明示しつつ、最後に「すべて」を
        # 残して任意のエクスポートも開けるようにする。
        filetype = [
            (_("AFMデータ"), ("*" + BUNDLE_EXT, "*.npy", "*.csv", "*.txt", "*" + GWY_EXT)),
            (_("バンドル"),   "*" + BUNDLE_EXT),
            (_(".npy"),       "*.npy"),
            (_("テキスト/CSV"), ("*.csv", "*.txt")),
            (_("Gwyddion"),   "*" + GWY_EXT),
            (_("すべて"),     "*"),
        ]

        path = filedialog.askopenfilename(filetypes=filetype)
        if not path:
            return
        self.open_path(path)

    def open_path(self, path: str) -> None:
        """
        Load one AFM data file, as chosen in the dialog or handed over by GUI01.
        ダイアログで選んだ、または GUI01 から渡された AFM データファイルを 1 つ読み込む。

        Parameters
        ----------
        path
            File to load, of any format `load_array_file` accepts.
            読み込むファイル。`load_array_file` が受け付ける形式であればよい。
        """
        # Guard against rare cases where the dialog returns a non-existent path,
        # and against a file removed after GUI01 handed it over.
        # ダイアログが稀に存在しないパスを返すケースと、GUI01 から渡された後に
        # ファイルが消されたケースに備える。
        if not os.path.isfile(path):
            messagebox.showerror(
                _("エラー"),
                _("ファイルが見つかりません: {0}").format(path),
            )
            return
        self.path = path
        self.file_select(self.path)

    def image_showing(self, reload: bool = False) -> None:
        """
        Draw or update the heatmap canvas.
        ヒートマップキャンバスを描画または更新する。

        Parameters
        ----------
        reload
            If True, reload the image from disk; otherwise reuse cached image data.
            True の場合はディスクから再読込し、False の場合はキャッシュ画像を再利用する。

        Notes
        -----
        The first render creates the AxesImage and colorbar. Later updates reuse
        them and adjust properties such as extent, clim, labels, and font sizes.
        初回描画で AxesImage とカラーバーを作成し、以降は extent、clim、
        ラベル、フォントサイズなどの属性更新だけで再描画する。
        """
        self.filename = os.path.basename(self.path)

        if reload or getattr(self, "img", None) is None:
            # Load (or reload) the file from disk. load_array_file returns None and
            # shows an error dialog if anything fails.
            # ディスクから読み込み（または再読み込み）する。load_array_file は失敗時に
            # None を返し、エラーダイアログ自体は load_array_file 側で表示済み。
            img = self.load_array_file(self.path)
            if img is None:
                # Keep the existing display if loading fails.
                return
            self.img = img

            # Auto vmin/vmax is recomputed only after a successful file load.
            # 自動 vmin/vmax はファイル読込成功時だけ再計算する。
            if self.auto_vrange_var.get():
                self._apply_auto_vrange(self.img, mask=self._fiber_mask, log=False)
        # else: keep using the cached self.img — no disk I/O.
        # else 節: キャッシュ済み self.img をそのまま使う（ディスク I/O なし）。

        # Axis extent uses the display-side scale (µm or nm×1000) selected via
        # the unit radio; the stored value self.scale_um (µm) is unchanged.
        # 軸の extent は単位ラジオに応じた表示用スケール (µm or nm×1000) を使う。
        # 保持値 self.scale_um (µm) はラジオで変化しない。
        x_disp, y_disp, unit_label = self._get_extent_scale_xy_and_unit()
        extent = [0, x_disp, 0, y_disp]

        if not self.flag1 or getattr(self, "aximg", None) is None:
            # First render creates the image artist and colorbar.
            self.ax.cla()
            # cla() already detached any band patches; reset the registry.
            # cla() が帯パッチを外し済みなので、登録リストだけ初期化する。
            self._band_patches = []
            # afmhot is retained as the AFM-oriented heatmap colormap.
            # afmhot は AFM 画像向けのヒートマップとして維持する。
            self.aximg = self.ax.imshow(
                self.img, interpolation=None, cmap="afmhot",
                extent=extent, vmin=self.vmin, vmax=self.vmax,
            )
            self.ax.set_title(self.filename, fontsize=self.fs_title)

            # The intended length-valued .gwy channels and all other supported
            # height inputs are normalized to nm, so the colorbar label is
            # fixed. An explicitly selected non-length .gwy channel retains
            # native values and is outside this height-profile convention.
            # 通常対象とする長さ単位の .gwy チャンネルと他の高さ入力は nm へ正規化
            # するため、カラーバーラベルは固定する。長さ以外の .gwy チャンネルを
            # 明示選択した場合は元単位のままで、高さプロファイル規約の対象外となる。
            # unit_var controls only the horizontal scale (µm/nm).
            # unit_var は横方向スケール (µm/nm) だけを切り替える。
            divider = make_axes_locatable(self.ax)
            self.cax = divider.append_axes("right", size="5%", pad=0.1)
            self.cbar = self.fig.colorbar(
                self.aximg, cax=self.cax, label="Height (nm)",
            )
            self.cbar.ax.yaxis.label.set_fontsize(self.fs_cbar)
            self.cbar.ax.tick_params(labelsize=self.fs_cbar)

            self.ax.set_xlabel("({})".format(unit_label), fontsize=self.fs_label)
            self.ax.set_ylabel("({})".format(unit_label), fontsize=self.fs_label)
            self.ax.tick_params(labelsize=self.fs_tick)

            # Run tight_layout only once to establish initial label spacing.
            plt.tight_layout()
        else:
            # Later redraws reuse AxesImage and remove only point/line overlays.
            for line in list(self.ax.lines):
                line.remove()
            # Sampling-width bands are patches, so remove them separately.
            # サンプリング幅の帯は patch なので、線とは別に削除する。
            self._clear_band_patches()

            # Replace pixel data only on reload; display-only changes avoid set_data().
            # reload 時だけ画素データを入れ替え、表示設定変更では set_data() を避ける。
            if reload:
                self.aximg.set_data(self.img)
            self.aximg.set_extent(extent)
            self.aximg.set_clim(self.vmin, self.vmax)
            # Explicit limits keep future set_xlim/set_ylim changes from desynchronizing extent.
            self.ax.set_xlim(extent[0], extent[1])
            self.ax.set_ylim(extent[2], extent[3])

            # Update text and colorbar font sizes without recreating artists.
            self.ax.set_title(self.filename, fontsize=self.fs_title)
            self.ax.set_xlabel("({})".format(unit_label), fontsize=self.fs_label)
            self.ax.set_ylabel("({})".format(unit_label), fontsize=self.fs_label)
            self.ax.tick_params(labelsize=self.fs_tick)
            self.cbar.ax.yaxis.label.set_fontsize(self.fs_cbar)
            self.cbar.ax.tick_params(labelsize=self.fs_cbar)

        self.canvas.draw_idle()
        # Only mark "heatmap drawn" after a successful render. The early
        # return for img is None above prevents flag1 from being set on failure.
        # 描画に成功した場合のみ flag1 を立てる。読み込み失敗時は上の early return
        # により、flag1 は前回の状態のまま維持される。
        self.flag1 = True

    def file_select(self, path: str) -> None:
        """
        Handle a selected file path and refresh the heatmap workflow.
        選択されたファイルパスを処理し、ヒートマップ操作を更新する。

        Parameters
        ----------
        path
            File path selected by the user.
            ユーザーが選択したファイルパス。
        """
        loadable = bool(path) and os.path.isfile(path)
        if loadable:
            # Keep what describes the image on screen: a file that cannot be
            # loaded leaves that image displayed, and it must stay measured
            # with its own scale and named as itself.
            # 画面上の画像を表す状態を控える。読めないファイルでは画像がそのまま
            # 表示されるので、その画像自身のスケールと名前で測り続ける必要がある。
            previous = (
                self._loaded_path, self.scale_um, self.scale_y_um,
                self.entryas.get(), self.entry_scale_y.get(),
                self._gwy_channel_id,
            )
            # Load with the automatic channel choice, which is the channel the
            # dropdown preselects; the dropdown is set up after the load.
            # 自動選択（ドロップダウンが初期選択するチャンネル）で読み込む。
            # ドロップダウンは読み込みの後に準備する。
            self._gwy_channel_id = None

            # Default the scale to this file's recorded/header scan size so
            # profile distances are reproducible; the user can still override.
            # Done before the first draw so the axis extent uses the new scale.
            # プロファイル距離を再現可能にするため、スケールをこのファイルの記録/
            # ヘッダ走査範囲で既定化する（ユーザーは上書き可能）。初回描画前に
            # 行い、軸 extent に新スケールを反映する。
            found_scan_size = self._apply_loaded_scan_size(path)

            # New file selected — force a fresh load.
            # 新しいファイルが選ばれたので必ずディスクから読み込む。
            self._loaded_path = None
            self.image_showing(reload=True)

            if self._loaded_path != path:
                # The load failed and image_showing returned before drawing.
                # 読み込みに失敗し、image_showing は描画前に戻った。
                (self._loaded_path, self.scale_um, self.scale_y_um,
                 entry_x, entry_y, self._gwy_channel_id) = previous
                for entry, text in ((self.entryas, entry_x),
                                    (self.entry_scale_y, entry_y)):
                    entry.delete(0, "end")
                    entry.insert(0, text)
                self._refresh_scale_y_placeholder()
                try:
                    self._refresh_all_entry_states()
                except Exception:
                    pass
                if self._loaded_path is not None:
                    self.path = self._loaded_path
                    self.filename = os.path.basename(self.path)
                return

            # Prepare the .gwy channel dropdown (shown only for multi-channel
            # .gwy) for the file now on screen.
            # 表示中のファイル向けに .gwy のチャンネルドロップダウン（複数チャンネルの
            # .gwy でのみ表示）を準備する。
            self._setup_gwy_channel_selector(path)

        # Clear any existing profile so it cannot be mixed with a newly loaded file.
        if self.flag2:
            self.hide_profile_canvas()
        # Start each file with a blank point list.
        self.xlist = []
        self.ylist = []

        # Replace the initial prompt with the selected file path.
        if self.label2 is not None:
            try:
                self.label2.destroy()
            except Exception:
                pass
            self.label2 = None
        if self.showfilename is not None:
            try:
                self.showfilename.destroy()
            except Exception:
                pass
        # file_row is local to __init__, so recover the row frame from grid_slaves.
        # file_row は __init__ のローカル変数なので、grid_slaves から行フレームを取得する。
        slaves = self.labelFrame.grid_slaves(row=0, column=0)
        if slaves:
            file_row_widget = slaves[0]
            self.showfilename = ttk.Label(
                file_row_widget,
                text=_("ファイルパス：{}").format(path),
            )
            self.showfilename.grid(row=0, column=1, sticky="w")

        # If the file was loaded, enable profile picking.
        if loadable:
            # Without a recorded scan size the scale entries keep whatever the
            # previous file (or the default) set, and every profile distance is
            # computed from it, so say so. Only after a successful load, so a
            # file that cannot be read gets its own error and not this warning.
            # 走査範囲の記録が無いとスケール欄は前のファイル（または既定値）の値の
            # ままで、プロファイルの距離はすべてそれから計算されるため、その旨を
            # 知らせる。読めないファイルには別のエラーが出るので、読み込みに成功
            # した場合に限る。
            if not found_scan_size and self._loaded_path == path:
                x_um, y_um = self._scale_xy_um()
                messagebox.showwarning(
                    _("注意"),
                    _("このファイルには走査範囲が記録されていません。\n"
                      "現在のスケール（X {x} µm、Y {y} µm）をそのまま使います。"
                      "距離を測る前にスケールを確認してください。").format(
                        x=self._fmt_num(x_um), y=self._fmt_num(y_um),
                    ),
                )

            # Update the operation guide after a valid file is selected.
            self.guide_label.config(
                text=_("ヒートマップ上を右クリックで打点して下さい。各点を結ぶ線分の高さプロファイルが計算されます。"),
            )

            # Disconnect stale handlers so each click is processed exactly once.
            if self._click_cid is not None:
                try:
                    self.fig.canvas.mpl_disconnect(self._click_cid)
                except Exception:
                    pass
            self._click_cid = self.fig.canvas.mpl_connect(
                "button_press_event", self.click1)

    def click1(self, event: MouseEvent) -> None:
        """
        Add a right-clicked point on the heatmap and update the profile.
        ヒートマップ上の右クリック点を追加し、プロファイルを更新する。

        Parameters
        ----------
        event
            Matplotlib mouse event whose `xdata` and `ydata` are display-unit coordinates.
            `xdata` と `ydata` が表示単位座標を表す Matplotlib マウスイベント。
        """
        # Ignore clicks outside the image axes (the colorbar is an axes of its
        # own) and off the image, where there is no pixel to read. The right
        # border x == x_extent belongs to no pixel (a column holds
        # [c, c + 1) of the extent), so it is excluded too.
        # 画像の軸の外（カラーバーは別の軸）と画像の外のクリックは無視する。
        # 画像の外には読む画素が無い。右の境界 x == x_extent はどの画素にも
        # 含まれない（各列は範囲の [c, c + 1) を占める）ので、これも除く。
        x_extent, y_extent, _unit = self._get_extent_scale_xy_and_unit()
        if (event.inaxes is self.ax and event.xdata and event.ydata
                and 0 <= event.xdata < x_extent
                and 0 <= event.ydata <= y_extent):
            # Use right-click so point picking does not conflict with pan/zoom interactions.
            if event.button == 3:
                # event.xdata / event.ydata are in the heatmap's display unit
                # (µm or nm) because they correspond to the imshow extent. We
                # store the points in µm internally so profile_between_points can apply the
                # fixed scale_um→pixel conversion regardless of the radio state.
                # event.xdata / event.ydata は imshow の extent に対応した
                # 「表示単位」座標 (µm or nm) として返ってくる。内部表現は µm 固定
                # にしておけば、ラジオ切替に関係なく profile_between_points が
                # scale_um→ピクセル変換をそのまま使える。
                x_disp, y_disp = (event.xdata, event.ydata)
                unit_now = self.unit_var.get()
                if unit_now == "nm":
                    x_val, y_val = (x_disp / 1000.0, y_disp / 1000.0)
                else:
                    x_val, y_val = (x_disp, y_disp)
                if self.xlist == []:
                    # First point: draw only a blue marker in display coordinates.
                    self.ax.plot(x_disp, y_disp, marker='.', color='b')
                    self.canvas.draw()
                else:
                    # Later points: connect to the previous point and mark the new endpoint.
                    # 2 点目以降は前点と破線で結び、新しい終点を赤で示す。
                    prev_disp_x = (
                        self.xlist[-1] * 1000.0 if unit_now == "nm" else self.xlist[-1]
                    )
                    prev_disp_y = (
                        self.ylist[-1] * 1000.0 if unit_now == "nm" else self.ylist[-1]
                    )
                    linelistx = [x_disp, prev_disp_x]
                    linelisty = [y_disp, prev_disp_y]
                    self.ax.plot(
                        linelistx, linelisty, "--", linewidth=2.0, color='b', alpha=0.5,
                    )
                    self.ax.plot(x_disp, y_disp, marker='.', color='r')
                    # Show the profile_line sampling width for the new segment.
                    # The point is not appended yet, so xlist[-1] is the previous point.
                    # 新しい区間の profile_line サンプリング幅を帯で表示する。
                    # この時点では打点が未追加なので xlist[-1] は前点を指す。
                    self._draw_segment_band(
                        self.xlist[-1], self.ylist[-1], x_val, y_val,
                    )
                    self.canvas.draw()
                # Store normalized micrometer coordinates.
                self.xlist.append(x_val)
                self.ylist.append(y_val)
                if len(self.xlist) > 1:
                    self.make_profile()

    def _clear_band_patches(self) -> None:
        """
        Remove all sampling-width band patches from the heatmap.
        ヒートマップからサンプリング幅の帯パッチをすべて取り除く。
        """
        for patch in self._band_patches:
            try:
                patch.remove()
            except Exception:
                # Already detached (e.g. by ax.cla()) — nothing left to remove.
                pass
        self._band_patches = []

    def _draw_segment_band(self, x1, y1, x2, y2) -> None:
        """
        Draw the profile_line sampling band for one segment on the heatmap.
        1 区間分の profile_line サンプリング帯をヒートマップに描画する。

        Parameters
        ----------
        x1
            Segment start-point x-coordinate in micrometers.
            区間始点の x 座標 (µm)。
        y1
            Segment start-point y-coordinate in micrometers.
            区間始点の y 座標 (µm)。
        x2
            Segment end-point x-coordinate in micrometers.
            区間終点の x 座標 (µm)。
        y2
            Segment end-point y-coordinate in micrometers.
            区間終点の y 座標 (µm)。

        Notes
        -----
        profile_line samples in pixel space, so the perpendicular offset is
        computed in pixel coordinates first and converted to display units
        afterwards. With non-square pixels (rectangular scans) the band can
        look skewed on screen; that skew is the true sampled region.
        profile_line は画素空間でサンプリングするため、垂直方向のオフセットを
        まず画素座標で計算し、その後に表示単位へ変換する。非正方形画素（矩形
        スキャン）では帯が画面上で歪んで見えるが、それが実際のサンプリング
        領域である。
        """
        # µm → pixel (col, row); the same mapping as profile_between_points,
        # including the y flip between imshow (lower-left) and ndarray rows and
        # the -0.5 that undoes imshow's pixel-center placement (column c is
        # drawn centered at (c + 0.5) * x_um / image_w). Using the same mapping
        # is what makes the band mark the pixels profile_line actually samples.
        # µm → 画素 (列, 行)。profile_between_points と同一の変換式で、imshow
        # （左下原点）と ndarray 行（左上原点）の y 反転に加え、imshow の画素中心
        # 配置を打ち消す -0.5 も含む（列 c は (c + 0.5) * x_um / image_w を中心に
        # 描かれる）。同一の変換式を使うことで、帯が profile_line の実サンプリング
        # 画素を示すようになる。
        x_um, y_um = self._image_extent_um()
        c1 = x1 * self.image_w / x_um - 0.5
        c2 = x2 * self.image_w / x_um - 0.5
        r1 = self.image_h - y1 * self.image_h / y_um - 0.5
        r2 = self.image_h - y2 * self.image_h / y_um - 0.5
        dc = c2 - c1
        dr = r2 - r1
        norm = float(np.hypot(dc, dr))
        if norm == 0.0:
            # Zero-length segment has no direction, so there is no band to draw.
            return
        # Unit normal to the segment in pixel space.
        nc = -dr / norm
        nr = dc / norm
        # profile_line places sample centers across (linewidth - 1) px and each
        # sampled pixel extends ±0.5 px, so the covered band is linewidth px wide.
        # profile_line はサンプル中心を (linewidth - 1) px にわたって配置し、
        # 各画素が ±0.5 px を占めるため、カバーされる帯の全幅は linewidth px になる。
        half = self.linewidth / 2.0
        corners_px = (
            (c1 + nc * half, r1 + nr * half),
            (c2 + nc * half, r2 + nr * half),
            (c2 - nc * half, r2 - nr * half),
            (c1 - nc * half, r1 - nr * half),
        )
        # Pixel → display units (µm or nm), re-applying the +0.5 pixel-center
        # offset removed above so the polygon lands where imshow draws those
        # pixels. Keeping the polygon in data coordinates lets matplotlib
        # rescale it automatically on pan/zoom.
        # 画素 → 表示単位 (µm or nm)。上で外した画素中心分の +0.5 を戻し、
        # imshow がそれらの画素を描く位置にポリゴンを合わせる。ポリゴンをデータ
        # 座標に置くことで、パン/ズーム時に matplotlib が自動で拡縮する。
        x_disp, y_disp, _unit = self._get_extent_scale_xy_and_unit()
        corners = [
            ((c + 0.5) * x_disp / self.image_w,
             (self.image_h - r - 0.5) * y_disp / self.image_h)
            for c, r in corners_px
        ]
        # zorder=1 places the band above the image (0) but below lines/markers (2).
        patch = Polygon(
            corners, closed=True, facecolor="b", edgecolor="none",
            alpha=0.25, zorder=1,
        )
        self.ax.add_patch(patch)
        self._band_patches.append(patch)

    def _redraw_bands(self) -> None:
        """
        Rebuild the sampling-width bands for every stored segment.
        保持済みの全区間についてサンプリング幅の帯を再構築する。
        """
        self._clear_band_patches()
        if len(getattr(self, "xlist", [])) < 2:
            return
        for i in range(len(self.xlist) - 1):
            self._draw_segment_band(
                self.xlist[i], self.ylist[i],
                self.xlist[i + 1], self.ylist[i + 1],
            )

    def line_redraw(self) -> None:
        """
        Redraw stored points and connecting lines on the heatmap.
        ヒートマップ上に保持済み打点と接続線を再描画する。
        """
        if not self.flag1:
            return
        if self.xlist == []:
            return
        # Convert stored µm coordinates to the current display unit.
        # 保持している µm 座標を現在の表示単位に変換する。
        if self.unit_var.get() == "nm":
            xs = [v * 1000.0 for v in self.xlist]
            ys = [v * 1000.0 for v in self.ylist]
        else:
            xs = list(self.xlist)
            ys = list(self.ylist)

        # Rebuild the sampling-width bands beneath the dashed segment lines.
        # 破線の区間線の下にサンプリング幅の帯を再構築する。
        self._redraw_bands()

        if len(xs) == 1:
            self.ax.plot(xs[0], ys[0], marker='.', color='b')
            self.canvas.draw()
        elif len(xs) == 2:
            self.ax.plot(xs[0], ys[0], marker='.', color='b')
            self.ax.plot(
                [xs[0], xs[1]], [ys[0], ys[1]],
                "--", linewidth=2.0, color='b', alpha=0.5,
            )
            self.ax.plot(xs[1], ys[1], marker='.', color='r')
            self.canvas.draw()
        else:  # len(xs) > 2
            self.ax.plot(xs[0], ys[0], marker='.', color='b')
            for i in range(len(xs) - 1):
                self.ax.plot(
                    [xs[i], xs[i + 1]], [ys[i], ys[i + 1]],
                    "--", linewidth=2.0, color='b', alpha=0.5,
                )
                self.ax.plot(xs[i + 1], ys[i + 1], marker='.', color='r')
            self.canvas.draw()

    def cancel_plot(self) -> None:
        """
        Remove the most recently marked point.
        最後に追加した打点を 1 点だけ削除する。
        """
        if not hasattr(self, 'xlist') or self.xlist == []:
            messagebox.showerror(_("エラー"), _("打点されていません"))
        elif len(self.xlist) == 1:
            self.xlist = []
            self.ylist = []
            # Removing a point doesn't touch the image array — reuse cache.
            # 打点を消すだけなので画像配列は無関係。キャッシュ済みデータを使う。
            self.image_showing(reload=False)
        elif len(self.xlist) > 1:
            del self.xlist[-1]
            del self.ylist[-1]
            self.image_showing(reload=False)
            self.line_redraw()
            if self.flag2:
                if len(self.xlist) > 1:
                    self.make_profile()
                else:
                    self.hide_profile_canvas()

        if not self.flag1:
            messagebox.showerror(_("エラー"), _("画像を開いてください"))

    def clear_all_points(self) -> None:
        """
        Remove all marked points and any displayed profile.
        すべての打点と表示中のプロファイルを削除する。
        """
        if self.flag2:
            self.hide_profile_canvas()
        if self.flag1:
            if not hasattr(self, 'xlist') or self.xlist == []:
                messagebox.showerror(_("エラー"), _("打点されていません"))
            else:
                self.xlist = []
                self.ylist = []
                # Clearing all points doesn't touch the image array.
                # 全打点クリアでも画像配列は無関係。
                self.image_showing(reload=False)
        else:
            messagebox.showerror(_("エラー"), _("画像を開いてください"))

    def profile_between_points(self, x1: float, x2: float, y1: float,
                               y2: float) -> tuple[np.ndarray, np.ndarray]:
        """
        Compute a height profile between two points stored in micrometers.
        µm 単位で保持された 2 点間の高さプロファイルを計算する。

        Parameters
        ----------
        x1
            Start-point x-coordinate in micrometers.
            始点の x 座標 (µm)。
        x2
            End-point x-coordinate in micrometers.
            終点の x 座標 (µm)。
        y1
            Start-point y-coordinate in micrometers.
            始点の y 座標 (µm)。
        y2
            End-point y-coordinate in micrometers.
            終点の y 座標 (µm)。

        Returns
        -------
        tuple of ndarray
            Distance axis in micrometers and sampled height values in nanometers.
            µm 単位の距離軸と nm 単位のサンプリング済み高さ値。
        """

        # Convert micrometer coordinates to ndarray pixel coordinates per axis
        # (X from the width scale, Y from the height scale), so rectangular
        # scans map correctly. imshow uses a lower-left displayed origin while
        # ndarray indexing uses upper-left rows, so y is flipped.
        # µm 座標を軸別に画素座標へ変換する（X は幅スケール、Y は高さスケール）。
        # これで矩形スキャンも正しく対応づく。imshow は表示上は左下原点、ndarray は
        # 左上原点なので y 方向を反転する。
        x_um, y_um = self._image_extent_um()
        # Columns map X via image_w, rows map Y via image_h, so non-square pixel
        # grids convert correctly. The extent is that of the displayed array,
        # which for a bundle is one trimmed pixel smaller than the scan size.
        # 列は image_w で X、行は image_h で Y に対応づけ、非正方形の画素格子も
        # 正しく変換する。範囲は表示中の配列のもので、バンドルでは削られた
        # 1 画素分だけ走査範囲より小さい。
        # The -0.5 inverts imshow's pixel-center placement: column c is drawn
        # centered at (c + 0.5) * x_um / image_w, so a clicked coordinate maps
        # back to index x * image_w / x_um - 0.5. Without it the profile was
        # sampled half a pixel down and right of the point the user clicked.
        # -0.5 は imshow の画素中心配置の逆変換。列 c は
        # (c + 0.5) * x_um / image_w を中心に描かれるため、クリック座標は
        # x * image_w / x_um - 0.5 のインデックスへ戻る。これが無いと
        # プロファイルはクリック位置の半画素だけ右下からサンプリングされていた。
        tx1 = x1 * self.image_w / x_um - 0.5
        tx2 = x2 * self.image_w / x_um - 0.5
        ty1 = self.image_h - y1 * self.image_h / y_um - 0.5
        ty2 = self.image_h - y2 * self.image_h / y_um - 0.5
        # profile_line expects coordinates as (row, col) = (y, x).
        start = np.array([ty1, tx1])
        end = np.array([ty2, tx2])
        # order=0 reads each sample from the pixel that contains it, so no
        # height is interpolated between pixels. Bilinear interpolation, the
        # default for float images, averages neighbouring pixels and reads a
        # crest crossed between pixel centres below its highest pixel.
        # A sample of a wide band that lies beyond the image edge is NaN
        # (skimage passes mode='constant' to SciPy as 'grid-constant', so only
        # samples outside every pixel are), and the NaN-aware reduce_func
        # leaves it out instead of counting the edge pixel again.
        # order=0 は各標本をそれを含む画素から読むため、画素の間を補間した高さは
        # 生じない。浮動小数画像の既定である双線形補間は隣接画素を平均し、
        # 画素中心の間で横切った山を、その最も高い画素より低く読む。
        # 幅のある帯の標本のうち画像の外にあるものは NaN になり（skimage は
        # mode='constant' を SciPy の 'grid-constant' として渡すので、どの画素にも
        # 含まれない標本だけが NaN になる）、NaN を除く reduce_func が端の画素を
        # 重ねて数えずに除外する。
        profile = profile_line(
            self.img, start, end, order=0, mode='constant', cval=np.nan,
            linewidth=self.linewidth, reduce_func=self.reduce_func,
        )
        # The points are already stored in micrometers per axis, so their plain
        # Euclidean separation is the true physical segment length.
        # 打点は軸別に µm で保持済みなので、そのユークリッド距離が物理的な
        # 区間長そのものになる。
        d = ((x1 - x2) ** 2 + (y1 - y2) ** 2) ** 0.5
        profilex = np.linspace(0, d, len(profile))
        return profilex, profile

    def make_profile(self) -> None:
        """
        Concatenate segment profiles and draw the profile graph.
        区間ごとのプロファイルを連結し、プロファイルグラフを描画する。
        """
        error = False

        # Draw the latest endpoint in the current display unit.
        if len(self.xlist) >= 2:
            if self.unit_var.get() == "nm":
                last_disp_x = self.xlist[-1] * 1000.0
                last_disp_y = self.ylist[-1] * 1000.0
            else:
                last_disp_x = self.xlist[-1]
                last_disp_y = self.ylist[-1]
            self.ax.plot(last_disp_x, last_disp_y, marker='.', color='r')
            self.canvas.draw()

        if len(self.xlist) == 2:
            # Two points produce one profile segment.
            x1 = self.xlist[0]
            x2 = self.xlist[1]
            y1 = self.ylist[0]
            y2 = self.ylist[1]
            self.profilex, self.profiley = self.profile_between_points(x1, x2, y1, y2)
            dotlist = None
        elif len(self.xlist) > 2:
            # Concatenate profiles across all adjacent point pairs.
            profilexlist = []
            profileylist = []
            dotlist = []
            for i in range(len(self.xlist) - 1):
                x1 = self.xlist[i]
                x2 = self.xlist[i + 1]
                y1 = self.ylist[i]
                y2 = self.ylist[i + 1]

                # Compute the i-th segment profile.
                addprofilex, addprofiley = self.profile_between_points(x1, x2, y1, y2)

                if i == 0:
                    # Keep the first segment unchanged.
                    profilexlist.extend(addprofilex)
                    profileylist.extend(addprofiley)
                    dotlist.append(addprofilex.shape[0])
                else:
                    # Skip the duplicated first point of later segments and offset distance.
                    # 後続区間は前区間の終点と始点が重複するため、2 点目以降だけ追加する。
                    addprofilex = addprofilex + profilexlist[-1]
                    profilexlist.extend(addprofilex[1:])
                    profileylist.extend(addprofiley[1:])
                    adddot = dotlist[-1] + addprofilex.shape[0] - 1
                    dotlist.append(adddot)

            self.profilex = np.array(profilexlist)
            self.profiley = np.array(profileylist)
        else:
            error = True
            messagebox.showerror(_("エラー"), _("線を引いてください"))
            dotlist = None

        if error:
            return

        # Create Figure/Canvas/buttons only once; later calls reuse them.
        if self.fig2 is None:
            self.fig2, self.ax2 = plt.subplots(1, 1, figsize=(5, 4.5))
            self.canvas2 = FigureCanvasTkAgg(self.fig2, self.profile_canvas_container)
            self.image_widget2 = self.canvas2.get_tk_widget()
            self.image_widget2.grid(row=0, column=0, sticky="nsew")
            # subplots_adjust is computed below from current font sizes.

            # Create CSV, image-save, and layout-editor buttons.
            self.buttonsavecsv = ttk.Button(
                self.profile_button_row, text=_("csvで保存"),
                command=self.save_csv)
            self.buttonsavecsv.pack(side="left", padx=(0, 8))

            # Place image-save between CSV export and layout adjustment.
            self.button_save_profile_img = ttk.Button(
                self.profile_button_row, text=_("画像を保存"),
                command=self.save_profile_image)
            self.button_save_profile_img.pack(side="left", padx=(0, 8))

            # Open the modal layout-adjustment window.
            self.open_button = ttk.Button(
                self.profile_button_row, text=_("レイアウト調整してグラフ作成"),
                command=self.modal.open)
            self.open_button.pack(side="left")
        else:
            # Later redraws reuse the same Figure and clear only the Axes contents.
            self.ax2.cla()

        # Hide placeholder without losing its grid placement.
        if self.profile_placeholder is not None:
            try:
                self.profile_placeholder.grid_remove()
            except tk.TclError:
                pass
        # Re-show the canvas if hide_profile_canvas previously hid it.
        try:
            self.image_widget2.grid()
        except tk.TclError:
            pass

        # Compute the display-side horizontal axis values. profilex is stored
        # in µm; in nm mode multiply by 1000 so the plotted x-axis matches the
        # unit shown by the radio. profiley (height in nm) is unaffected.
        # 表示用の横軸値を計算する。profilex は µm 単位で保管しており、nm 表示時のみ
        # 1000 倍して描画する。profiley (nm 単位の高さ) は変換不要。
        scale_disp, unit_label = self._get_extent_scale_and_unit()
        display_x = (
            self.profilex * 1000.0 if unit_label == "nm" else self.profilex
        )

        # Draw the full concatenated profile.
        self.ax2.plot(display_x, self.profiley, color='dimgrey', lw=2)

        if dotlist is not None and len(self.xlist) > 2:
            # Mark intermediate segment boundaries.
            for i in range(len(dotlist)):
                d = dotlist[i] - 1
                self.ax2.plot(
                    display_x[d], self.profiley[d], marker='.', color='r',
                )

        # Highlight start and end points.
        self.ax2.plot(
            display_x[0], self.profiley[0], marker='.', color='b',
        )
        self.ax2.plot(
            display_x[-1], self.profiley[-1], marker='.', color='r',
        )
        # Apply the shared label/tick font sizes used by the heatmap.
        self.ax2.set_xlabel("Length ({})".format(unit_label), fontsize=self.fs_label)
        self.ax2.set_ylabel("Height (nm)", fontsize=self.fs_label)
        self.ax2.tick_params(labelsize=self.fs_tick)

        # Adjust margins from font sizes, with caps to preserve plot area.
        left   = min(0.12 * (self.fs_label / 10) + 0.05 * (self.fs_tick / 10), 0.30)
        bottom = min(0.10 * (self.fs_label / 10) + 0.04 * (self.fs_tick / 10), 0.25)
        self.fig2.subplots_adjust(left=left, bottom=bottom, right=0.97, top=0.97)
        self.canvas2.draw()

        # Re-show buttons if hide_profile_canvas hid them.
        for btn in (self.buttonsavecsv, self.button_save_profile_img, self.open_button):
            if btn is not None and not btn.winfo_ismapped():
                btn.pack(side="left", padx=(0, 8))

        self.flag2 = True

    def hide_profile_canvas(self) -> None:
        """
        Hide the profile graph while keeping reusable Figure/Canvas objects.
        再利用可能な Figure/Canvas を保持したままプロファイルグラフを隠す。
        """
        if self.ax2 is not None:
            try:
                self.ax2.cla()
            except Exception:
                pass
            if self.canvas2 is not None:
                try:
                    self.canvas2.draw()
                except Exception:
                    pass
        # Hide canvas and buttons without destroying them.
        if self.image_widget2 is not None:
            try:
                self.image_widget2.grid_remove()
            except tk.TclError:
                pass
        for btn in (self.buttonsavecsv, self.button_save_profile_img, self.open_button):
            if btn is not None:
                try:
                    btn.pack_forget()
                except tk.TclError:
                    pass
        # Restore the placeholder.
        if self.profile_placeholder is not None:
            try:
                self.profile_placeholder.grid()
            except tk.TclError:
                pass
        self.flag2 = False

    def save_csv(self) -> None:
        """
        Export the current height profile to CSV.
        現在の高さプロファイルを CSV に出力する。
        """
        # Local import: pandas is used only for this CSV export and costs
        # about 1 s to import, so it is kept out of GUI startup.
        import pandas as pd

        filename = os.path.splitext(os.path.basename(self.path))[0]
        def _write_csv(path):
            # CSV is exported with the displayed unit so the file contents match
            # what the user sees on screen. Height stays in nm (AFM convention).
            # CSV の横軸は画面表示と同じ単位で出力する。高さは AFM の慣例どおり nm 固定。
            _scale_disp, unit_label = self._get_extent_scale_and_unit()
            x_out = (
                self.profilex * 1000.0 if unit_label == "nm" else self.profilex
            )
            df = pd.DataFrame({
                "Length ({})".format(unit_label): x_out,
                "Height (nm)":                    self.profiley,
            })
            # Write a header row so downstream tools can identify the displayed units.
            # 表示単位を下流ツールで判別できるよう、ヘッダー行を書き出す。
            df.to_csv(path, index=False, encoding="utf_8")

        save_csv_with_dialog(
            self,
            _write_csv,
            initial_dir=os.path.dirname(self.path),
            initial_name=str(filename) + "_profile.csv",
            title=_("保存先を選んで下さい"),
        )


def main() -> None:
    """
    Start the plot-profiler GUI, opening the file named on the command line.
    Plot Profiler GUI を起動し、コマンドラインで指定されたファイルを開く。

    GUI01's "GUI02で開く" passes the bundle it is showing as the first
    argument (`afm_nanofiber_analyzer.plugin_launch`); without one the window opens empty.
    GUI01 の「GUI02で開く」は表示中のバンドルを第 1 引数として渡す
    （`afm_nanofiber_analyzer.plugin_launch`）。引数が無ければ空のウインドウで開く。
    """
    app = App()
    if len(sys.argv) > 1:
        # Load once the window is on screen, so a warning or error dialog
        # appears over it.
        # 警告やエラーのダイアログがウインドウの上に出るよう、ウインドウの表示後に
        # 読み込む。
        call_when_shown(app, app.open_path, sys.argv[1])
    app.mainloop()


# Run the GUI only when this module is executed directly.
if __name__ == "__main__":
    main()
