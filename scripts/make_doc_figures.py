# -*- coding: utf-8 -*-
"""
Generate the figures embedded in the algorithm documents.
アルゴリズム解説文書に載せる図を生成する。

Each figure is drawn from a synthetic height image or line run through the
code the document explains, so it can be regenerated whenever that code
changes::

    .venv\\Scripts\\python.exe scripts\\make_doc_figures.py

Four figures (``kink_point_angles``, ``kink_real_fiber``,
``pipeline_overview`` and ``track_preparation``) instead show a bundled scan, analyzed with the default
settings into the kink reference's cache; they check the statements the text
makes about it and fail to build when they no longer hold.

The PNG files are written to ``docs/images/``. Every figure is drawn once in
each language, ``<name>.png`` for ``docs/algorithms.md`` and ``<name>.ja.png``
for ``docs/algorithms.ja.md``, because the figures carry reading instructions
and legends that the text refers to; the Japanese ones need a Japanese font.
各図は、文書が説明するコードに合成の高さ画像や線を通して描くため、そのコードが
変わったときはいつでも作り直せる。

4 つの図（``kink_point_angles``・``kink_real_fiber``・``pipeline_overview``・
``track_preparation``）だけは、
既定の設定で解析した同梱スキャンを描く。解析結果はキンク基準のキャッシュに置く。
これらの図は、本文がそれについて述べることを確かめ、成り立たなくなれば作れない。

PNG は ``docs/images/`` に書き出す。図には本文が参照する読み方の文や凡例が
入るので、どの図も言語ごとに描く（``docs/algorithms.md`` 用に ``<name>.png``、
``docs/algorithms.ja.md`` 用に ``<name>.ja.png``）。日本語版には日本語フォントが要る。
"""

# ===== Standard library =====
import os
import sys

# ===== Numerical / scientific libraries =====
import cv2
import numpy as np
from skimage.morphology import thin

# ===== Plotting libraries =====
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, PROJECT_ROOT)

# ===== Project libraries =====
from afm_nanofiber_analyzer import imp_tools  # noqa: E402
from afm_nanofiber_analyzer import kink_detector as kd  # noqa: E402
from afm_nanofiber_analyzer.skeletonizer import (  # noqa: E402
    DEFAULT_BORDER_PAD,
    prune_terminal_hooks,
    thin_ignoring_image_border,
)

OUT_DIR = os.path.join(PROJECT_ROOT, "docs", "images")

# Ridge amplitude in nm; the mask keeps everything above half of it, so the
# mask edge sits at the ridge's half maximum.
# 尾根の高さ (nm)。マスクはその半分より高い画素とするので、マスクの縁は
# 尾根の半値の位置にくる。
RIDGE_HEIGHT_NM = 2.0


def _ridge(shape, p0, p1, sigma):
    """
    Height image of a straight Gaussian-profile ridge along a segment.
    線分に沿った、断面がガウス形の直線の尾根の高さ画像。

    Parameters
    ----------
    shape
        Image shape ``(rows, cols)``.
        画像の形 ``(行, 列)``。
    p0, p1
        Segment end points ``(row, col)``; they may lie outside the image.
        線分の両端 ``(行, 列)``。画像の外にあってもよい。
    sigma
        Standard deviation of the cross-section, in pixels.
        断面の標準偏差 (画素)。

    Returns
    -------
    numpy.ndarray
        Height in nm, zero far from the ridge.
        高さ (nm)。尾根から離れた所では 0。
    """
    rr, cc = np.mgrid[0:shape[0], 0:shape[1]].astype(float)
    p0 = np.asarray(p0, float)
    d = np.asarray(p1, float) - p0
    t = np.clip(((rr - p0[0]) * d[0] + (cc - p0[1]) * d[1]) / (d @ d), 0.0, 1.0)
    dist2 = (rr - (p0[0] + t * d[0])) ** 2 + (cc - (p0[1] + t * d[1])) ** 2
    return RIDGE_HEIGHT_NM * np.exp(-dist2 / (2.0 * sigma ** 2))


def _plain_and_padded(mask):
    """
    Return the two skeletons `thin_ignoring_image_border` chooses between.
    `thin_ignoring_image_border` が選ぶ 2 つのスケルトンを返す。

    Notes
    -----
    The function returns only its final choice, so the two candidates are
    recomputed here with the same calls, and the final choice is checked
    against the function itself so the figure cannot drift from the code.
    関数は最終結果しか返さないため、2 つの候補を同じ呼び出しで作り直し、
    最終結果を関数そのものと照合して、図がコードからずれないようにする。
    """
    m = mask.astype(np.uint8)
    pad = DEFAULT_BORDER_PAD
    plain = thin(m).astype(np.uint8)
    padded = thin(np.pad(m, pad, mode="edge")).astype(np.uint8)[pad:-pad, pad:-pad]
    # Step 3: a component whose skeleton the padded pass lost gets the plain one.
    # 手順 3: 拡張した版でスケルトンを失った成分には plain のスケルトンを使う。
    _, labels = cv2.connectedComponents(m)
    expected = padded.copy()
    for label in range(1, labels.max() + 1):
        part = labels == label
        if plain[part].any() and not padded[part].any():
            expected[part] = plain[part]
    actual = thin_ignoring_image_border(m)
    if not np.array_equal(actual, expected):
        raise RuntimeError("figure no longer matches thin_ignoring_image_border")
    return plain, padded


# The labels the thinning figures share, in each language.
# 細線化の図に共通するラベル（言語ごと）。
_THIN_TEXT = {
    "en": dict(height="height and mask edge", empty="no skeleton left"),
    "ja": dict(height="高さとマスクの縁", empty="スケルトンが残らない"),
}


def _draw(height, mask, skeletons, titles, rows, cols, path, note, lang="en"):
    """
    Draw the height image with each skeleton overlaid, one panel per skeleton.
    スケルトンごとに 1 枚ずつ、高さ画像に重ねて描く。
    """
    with plt.rc_context(_font_context(lang)):
        _draw_panels(height, mask, skeletons, titles, rows, cols, path, note, _THIN_TEXT[lang])


def _draw_panels(height, mask, skeletons, titles, rows, cols, path, note, text):
    """
    Draw the panels of `_draw` under the font settings it chose.
    `_draw` が選んだフォント設定のもとで、そのパネルを描く。
    """
    crop = (slice(*rows), slice(*cols))
    n = len(skeletons) + 1
    aspect = (rows[1] - rows[0]) / (cols[1] - cols[0])
    fig, axes = plt.subplots(1, n, figsize=(3.2 * n, 3.2 * aspect + 0.5))
    panels = [(None, text["height"])] + list(zip(skeletons, titles))
    for ax, (skel, title) in zip(axes, panels):
        ax.imshow(height[crop], cmap="gray", interpolation="nearest", vmin=0, vmax=RIDGE_HEIGHT_NM)
        ax.contour(mask[crop].astype(float), levels=[0.5], colors="#4fd06a", linewidths=0.8)
        if skel is not None:
            overlay = np.zeros(skel[crop].shape + (4,))
            overlay[skel[crop] > 0] = (0.95, 0.2, 0.2, 1.0)
            ax.imshow(overlay, interpolation="nearest")
            if skel.sum() == 0:
                ax.text(0.5, 0.2, text["empty"], color="#e05050", ha="center",
                        va="center", transform=ax.transAxes, fontsize=9)
        # Mark only the sides of the panel that are image edges; a cropped
        # side is not one, and the fiber continues past it.
        # パネルの辺のうち画像の端であるものだけに印を付ける。切り出しの辺は
        # 画像の端ではなく、繊維はその先へ続く。
        h, w = height[crop].shape
        if rows[0] == 0:
            ax.plot([-0.5, w - 0.5], [-0.5, -0.5], color="#4aa3ff", linewidth=2.5)
        if rows[1] == height.shape[0]:
            ax.plot([-0.5, w - 0.5], [h - 0.5, h - 0.5], color="#4aa3ff", linewidth=2.5)
        if cols[0] == 0:
            ax.plot([-0.5, -0.5], [-0.5, h - 0.5], color="#4aa3ff", linewidth=2.5)
        if cols[1] == height.shape[1]:
            ax.plot([w - 0.5, w - 0.5], [-0.5, h - 0.5], color="#4aa3ff", linewidth=2.5)
        ax.set_xlim(-0.5, w - 0.5)
        ax.set_ylim(h - 0.5, -0.5)
        ax.set_title(title, fontsize=9)
        ax.set_xticks([])
        ax.set_yticks([])
    fig.tight_layout()
    fig.text(0.5, 0.0, note, ha="center", va="top", fontsize=8)
    fig.savefig(path, dpi=150, bbox_inches="tight", pad_inches=0.05)
    plt.close(fig)


_PADDING_TITLES = {
    "en": ("a  original image\nmask",
           "b  padded image, thinned (step 2)\nnp.pad(mask, pad, mode='edge') → extended\n"
           "thin(extended)",
           "c  padding cropped off (step 2)\nthin(extended)[pad:-pad, pad:-pad]\n→ padded",
           "d  after restoring (step 3; returned)\npadded, with the lost components\n"
           "replaced by plain"),
    "ja": ("a：元の画像\nmask",
           "b：拡張した画像を細線化（手順 2）\nnp.pad(mask, pad, mode='edge') → extended\n"
           "thin(extended)",
           "c：拡張部分を切り落とした結果（手順 2）\nthin(extended)[pad:-pad, pad:-pad]\n→ padded",
           "d：元に戻した後（手順 3。返す結果）\npadded の lost のかたまりだけを\n"
           "plain に置き換えたもの"),
}


def _draw_padding(height, mask, rows, cols, path, note, lang="en"):
    """
    Draw `_draw_padding_panels` under the font settings of the language.
    言語のフォント設定のもとで `_draw_padding_panels` を描く。
    """
    with plt.rc_context(_font_context(lang)):
        _draw_padding_panels(height, mask, rows, cols, path, note, lang)


def _draw_padding_panels(height, mask, rows, cols, path, note, lang):
    """
    Draw how padding loses a fiber along the edge and how the last step restores it.
    拡張すると端に沿った繊維の線が消え、手順 3 でそれを戻す様子を描く。

    Notes
    -----
    Only the top of the image is shown, so the top side is the only image edge.
    Panel b shows the padded image with its top padding, before the
    padding is cropped off.
    画像の上端付近だけを表示するので、画像の端は上の辺だけである。b は、
    拡張した画像を、拡張した上の部分ごと、切り落とす前の状態で示す。
    """
    pad = DEFAULT_BORDER_PAD
    wide_height = np.pad(height, pad, mode="edge")
    wide_mask = np.pad(mask.astype(np.uint8), pad, mode="edge")
    wide_skel = thin(wide_mask).astype(np.uint8)
    _, padded = _plain_and_padded(mask)
    final = thin_ignoring_image_border(mask.astype(np.uint8))

    r0, r1 = rows
    c0, c1 = cols
    no_skel = np.zeros_like(final)
    titles = _PADDING_TITLES[lang]
    panels = [
        (titles[0], height[r0:r1, c0:c1], mask[r0:r1, c0:c1],
         no_skel[r0:r1, c0:c1], 0),
        (titles[1], wide_height[r0:pad + r1, pad + c0:pad + c1],
         wide_mask[r0:pad + r1, pad + c0:pad + c1], wide_skel[r0:pad + r1, pad + c0:pad + c1], pad),
        (titles[2], height[r0:r1, c0:c1], mask[r0:r1, c0:c1],
         padded[r0:r1, c0:c1], 0),
        (titles[3], height[r0:r1, c0:c1], mask[r0:r1, c0:c1],
         final[r0:r1, c0:c1], 0),
    ]
    width = c1 - c0
    fig, axes = plt.subplots(1, 4, figsize=(3.2 * 4, 3.2 * (pad + r1 - r0) / width + 0.5))
    for ax, (title, h, m, skel, edge_row) in zip(axes, panels):
        # Every panel spans the padded rows, so the image edge sits at the
        # same height in all four; the unpadded panels leave the padding blank.
        # どのパネルも拡張した行の範囲を描き、画像の端を 4 枚で同じ高さにそろえる。
        # 拡張していないパネルでは、拡張した部分を空白にする。
        top = -edge_row
        extent = (-0.5, width - 0.5, top + len(h) - 0.5, top - 0.5)
        ax.imshow(h, cmap="gray", interpolation="nearest", vmin=0, vmax=RIDGE_HEIGHT_NM,
                  extent=extent)
        yy, xx = np.mgrid[0:len(h), 0:width]
        ax.contour(xx, yy + top, m.astype(float), levels=[0.5], colors="#4fd06a",
                   linewidths=0.8)
        overlay = np.zeros(skel.shape + (4,))
        overlay[skel > 0] = (0.95, 0.2, 0.2, 1.0)
        ax.imshow(overlay, interpolation="nearest", extent=extent)
        ax.plot([-0.5, width - 0.5], [-0.5, -0.5], color="#4aa3ff",
                linewidth=2.0 if edge_row else 2.5, linestyle="--" if edge_row else "-")
        ax.set_xlim(-0.5, width - 0.5)
        ax.set_ylim(r1 - 0.5, -pad - 0.5)
        ax.set_title(title, fontsize=9)
        ax.axis("off")
    fig.tight_layout()
    fig.text(0.5, 0.0, note, ha="center", va="top", fontsize=8)
    fig.savefig(path, dpi=150, bbox_inches="tight", pad_inches=0.05)
    plt.close(fig)


def _hook_scene():
    """
    Build the synthetic fiber whose tip skirt makes a hook, and thin it.
    先端の裾がフックを作る合成の繊維を作り、細線化する。

    Returns the height, the mask cut low enough to include the skirt, and the
    real `thin_ignoring_image_border` skeleton.
    高さ、裾まで含むよう低く切ったマスク、実際の `thin_ignoring_image_border` の
    スケルトンを返す。
    """
    shape = (40, 60)
    rr, cc = np.mgrid[0:shape[0], 0:shape[1]].astype(float)
    fiber = _ridge(shape, (20, -10), (20, 38), sigma=1.6)
    skirt = 0.5 * np.exp(-((rr - 12) ** 2 / (2 * 7.0 ** 2) + (cc - 40) ** 2 / (2 * 5.0 ** 2)))
    height = np.maximum(fiber, skirt)
    mask = height > 0.3
    return height, mask, thin_ignoring_image_border(mask.astype(np.uint8))


_HOOK_TEXT = {
    "en": dict(titles=["thinned", "after prune_terminal_hooks"],
               note="blue line: image edge   green: mask edge (cut low, so the skirt is "
                    "inside)   red: skeleton"),
    "ja": dict(titles=["細線化した結果", "prune_terminal_hooks の後"],
               note="青線：画像の端　緑：マスクの縁（裾まで含むよう低く切った）　"
                    "赤：スケルトン"),
}


def _draw_hook(path, lang="en"):
    """
    Draw how a low skirt at a fiber tip makes a hook and how it is trimmed.
    繊維の先端の低い裾がフックを作り、それが切り取られる様子を描く。

    Notes
    -----
    The mask is cut at a low height so that it includes the skirt, which is
    the situation `prune_terminal_hooks` exists for. The skeleton is the real
    `thin_ignoring_image_border` output and the trimmed one the real
    `prune_terminal_hooks` output.
    マスクは裾まで含むよう低い高さで切る。これが `prune_terminal_hooks` の扱う
    状況である。スケルトンは実際の `thin_ignoring_image_border` の出力、切除後は
    実際の `prune_terminal_hooks` の出力である。
    """
    height, mask, skeleton = _hook_scene()
    trimmed = prune_terminal_hooks(skeleton.copy(), height)
    if trimmed.sum() >= skeleton.sum():
        raise RuntimeError("the synthetic hook is no longer trimmed by prune_terminal_hooks")
    text = _HOOK_TEXT[lang]
    _draw(height, mask, [skeleton, trimmed], text["titles"], (0, 40), (0, 60), path,
          text["note"], lang)


def _excess_curve(sm, heading, length, width):
    """
    Turning T and excess E at every heading sample, by the formula of `KinkDetector.judge_line`.
    `KinkDetector.judge_line` の式で、向きの各標本での回転 T と超過回転 E を求める。

    Returns ``(p, core, excess, background)``, the positions at least ``c``
    from both ends and the window turning, the excess turning and the
    subtracted flank rate there.
    両端から ``c`` 以上離れた位置と、そこでの折れの区間の回転・超過回転・差し引いた前後の区間の
    回転率を返す。
    """
    c = kd._CORE_WIDTHS * width
    f = kd._FLANK_WIDTHS * width
    p = sm[(sm >= c) & (sm <= length - c)]
    core = np.interp(p + c, sm, heading) - np.interp(p - c, sm, heading)
    sense = np.sign(core)
    left = (np.interp(p - c, sm, heading)
            - np.interp(np.maximum(sm[0], p - c - f), sm, heading)) / f
    right = (np.interp(np.minimum(sm[-1], p + c + f), sm, heading)
             - np.interp(p + c, sm, heading)) / f
    background = np.maximum(0.0, np.minimum(sense * left, sense * right))
    return p, core, np.abs(core) - 2.0 * c * background, background


def _judged_positions(x, y, width, p, excess):
    """
    Arc positions of the kinks `KinkDetector.judge_line` finds on a line.
    `KinkDetector.judge_line` が線の上に見つけるキンクの弧長位置。

    Notes
    -----
    Each stored excess has to occur in the curve recomputed here, which checks
    that the figure's formula is still the detector's.
    保存された超過回転はどれも、ここで計算し直した曲線の中に現れなければ
    ならない。これで、図の式が検出器の式のままであることを確かめる。
    """
    judged = kd.KinkDetector().judge_line(x, y, width)
    orig, s = kd._heading_profile(x, y, width)[:2]
    positions = []
    for index, value in zip(judged.kink_indices, judged.kink_excess):
        # Bends of equal excess are told apart by where the stored index lies.
        # 超過回転が等しい折れは、保存されたインデックスの位置で見分ける。
        near = s[int(np.searchsorted(orig, index))]
        same = np.nonzero(np.abs(excess - value) <= 1e-9)[0]
        if same.size == 0:
            raise RuntimeError("figure no longer matches KinkDetector.judge_line")
        positions.append(float(p[same[np.argmin(np.abs(p[same] - near))]]))
    return positions, judged


def _polyline(headings_deg, lengths):
    """
    A line of unit steps made of straight runs with the given headings.
    指定した向きのまっすぐな区間をつないだ、1 画素刻みの線。
    """
    pts = [np.zeros(2)]
    for heading, run in zip(headings_deg, lengths):
        step = np.array([np.cos(np.radians(heading)), np.sin(np.radians(heading))])
        for _ in range(int(run)):
            pts.append(pts[-1] + step)
    pts = np.array(pts)
    return pts[:, 0], pts[:, 1]


def _arc_line(radius, total_deg, lead):
    """
    A straight run, an arc of the given radius and turn, and another straight run.
    まっすぐな区間・指定した半径と回転角の円弧・まっすぐな区間をつないだ線。
    """
    xs = list(np.arange(0.0, lead))
    ys = [0.0] * len(xs)
    for t in np.arange(0.0, np.radians(total_deg), 1.0 / radius):
        xs.append(lead + radius * np.sin(t))
        ys.append(radius * (1.0 - np.cos(t)))
    t = np.radians(total_deg)
    x0, y0 = lead + radius * np.sin(t), radius * (1.0 - np.cos(t))
    for s in np.arange(1.0, lead):
        xs.append(x0 + s * np.cos(t))
        ys.append(y0 + s * np.sin(t))
    return np.array(xs), np.array(ys)


def _corner_on_arc(radius, corner_deg, length):
    """
    A line that curves with the given radius and turns by a corner halfway along.
    指定した半径で曲がり、途中で角の分だけ向きを変える線。
    """
    step = 0.05
    s = np.arange(0.0, length + step / 2, step)
    heading = s / radius + np.where(s >= length / 2, np.radians(corner_deg), 0.0)
    x = np.concatenate([[0.0], np.cumsum(step * np.cos(heading[:-1]))])
    y = np.concatenate([[0.0], np.cumsum(step * np.sin(heading[:-1]))])
    return x[::10], y[::10]


def _corner_between_arcs(front_radius, back_radius, corner_deg, length):
    """
    A line that curves with one radius, turns by a corner halfway, then curves with another.
    ある半径で曲がり、途中で角の分だけ向きを変え、その先は別の半径で曲がる線。
    """
    step = 0.05
    s = np.arange(0.0, length + step / 2, step)
    half = length / 2
    heading = (np.where(s < half, s / front_radius, half / front_radius + (s - half) / back_radius)
               + np.where(s >= half, np.radians(corner_deg), 0.0))
    x = np.concatenate([[0.0], np.cumsum(step * np.cos(heading[:-1]))])
    y = np.concatenate([[0.0], np.cumsum(step * np.sin(heading[:-1]))])
    return x[::10], y[::10]


def _ramped_arc(radius, straight, ramp, flat):
    """
    A curve whose curvature rises evenly to 1/radius, stays there, and falls again.
    曲率が 1/radius まで一様に増え、しばらく保たれ、また減っていく曲線。

    Notes
    -----
    An arc joined straight onto straight runs ends where one flank turns and the
    other does not, which the rule reads as a corner where a curve ends; the
    gradual change keeps the figure about a curve that only curves.
    まっすぐな部分にいきなりつないだ円弧は、端で片側の前後の区間だけが回るため、
    規則はそこを「曲線が終わる所にある角」と読む。曲率を徐々に変えて、曲がって
    いるだけのカーブの図にする。
    """
    step = 0.05
    total = 2 * straight + 2 * ramp + flat
    s = np.arange(0.0, total, step)
    kappa = np.interp(s, [0.0, straight, straight + ramp, straight + ramp + flat,
                          straight + 2 * ramp + flat, total],
                      [0.0, 0.0, 1.0 / radius, 1.0 / radius, 0.0, 0.0])
    heading = np.concatenate([[0.0], np.cumsum(kappa[:-1] * step)])
    x = np.concatenate([[0.0], np.cumsum(step * np.cos(heading[:-1]))])
    y = np.concatenate([[0.0], np.cumsum(step * np.sin(heading[:-1]))])
    return x[::10], y[::10]


_HEADING_TEXT = {
    "en": dict(
        names=("A corner between\nstraight parts", "A corner partway\nalong a curve",
               "A part that curves at\na steady rate (radius 2W)"),
        notes=("The centerline's heading does not change on the flanks:\nthe angle subtracted from T is 0° (E = T).",
               "On the flanks the centerline curves to\nthe same side as the window: the angle it\n"
               "would turn over 1.5W from the front end\nat the smaller flank rate is subtracted from T.",
               "The centerline curves at the window's rate on the flanks:\n"
               "the angle subtracted becomes equal to T (E = 0°)."),
        fiber="fiber (one width W wide)",
        line="centerline (the line through the middle of the fiber's width; upper); its heading θ (lower)",
        sdir="s: position along the centerline, increasing towards the arrowhead",
        window="window: the part 1.5W long centred on a kink candidate",
        ends="front end of the window (the side of smaller s; upper)",
        back_bar="back end of the window (upper)",
        flank="flanks: the parts just before and after the window (hatched, W long each)",
        front="tangent to the centerline at the front end (upper); the heading there (lower)",
        back="tangent to the centerline at the back end, drawn to both sides (upper); the heading there (lower)",
        ghost=("assumed centerline: the centerline taken to keep turning from the front end at the "
               "smaller of the two flank rates (upper), and its heading (lower)"),
        end="tangent to the assumed centerline at its end, one window length on (upper); the heading there (lower)",
        tarc="T: angle between the tangents to the centerline at the front and back ends",
        earc=("E: angle between the tangent to the assumed centerline at its end and the tangent to the "
              "centerline at the back end"),
        kink="candidate judged a kink",
        same_flat="the black dash-dot and dotted lines lie on\nthe pink dashed line, the orange one on\nthe centerline",
        same_front="the black dash-dot and black dotted\nlines lie on the pink dashed line",
        same_back="the black dash-dot and dotted lines lie on\nthe pink dashed line, the orange one on\nthe centerline",
        zero="E = 0° (the black dash-dot line\nlies on the centerline, the dotted\none on the orange dashed line)",
        low_flat="the black dash-dot and\ndotted lines lie on the\npink dashed line",
        low_curve="the dash-dot line lies\non the black solid line\n(heading θ), the dotted\none on the orange\ndashed line",
        none="no kink",
        kink_verdict=": E is %.0f° or more, so judged a kink",
        no_verdict=": E is below %.0f°, so not judged a kink",
        values="T = %.0f°, E = %.0f°",
        key=("For each kink candidate, T and E are measured over the window centred on it; "
             "the candidate is judged a kink when E is %.0f° or more.\n"
             "T (turning across the window): the angle by which the centerline's heading changes from "
             "the front end to the back end of the window, positive whichever way it turns.\n"
             "Flank rate: the angle the centerline's heading turns per unit length, measured on each flank; "
             "a flank turning to the other side than the window has its rate taken as 0, and the smaller of "
             "the front and back flanks' rates is used.\n"
             "E (excess turning): T less the angle turned on 1.5W (the window length) at this rate "
             "(it can be negative)."),
        code=("In the code (kink_detector): heading θ: _heading_profile; T, E and the verdict: "
              "KinkDetector.judge_line, where T = |core| and E = |core| − 2c × background.\n"
              "c = _CORE_WIDTHS × W (the window is 2c long), flank length = _FLANK_WIDTHS × W, "
              "threshold = 180° − kinkangle_deg."),
        xlabel="position along the centerline s (in units of the fiber width W)",
        ylabel="heading θ of the centerline (degrees)\n0° at s = 0"),
    "ja": dict(
        names=("まっすぐな部分に\nはさまれた曲がり角", "カーブの途中にある\n曲がり角",
               "一定の回転率で曲がる部分\n（半径 2W）"),
        notes=("前後の区間では中心線の向きが変わらない\n→ T から差し引く角度は 0°（E = T）",
               "前後の区間でも中心線が折れの区間と同じ側へ曲がる\n→ 前の端から、前の区間と後ろの区間の回転率のうち、\n"
               "小さいほうの値のまま 1.5W 進んだと仮定したときに\n曲がる角度を、T から差し引く",
               "前後の区間でも中心線が折れの区間と同じ回転率で曲がる\n→ 差し引く角度が T と等しくなる（E = 0°）"),
        fiber="繊維（幅 W）",
        line="中心線（繊維の幅の中央を通る線。上段）、中心線の向き θ（下段）",
        sdir="s：中心線に沿った位置。矢じりの方向に大きくなる",
        window="折れの区間：キンクの候補を中心とする長さ 1.5W の区間",
        ends="折れの区間の前の端（s が小さい側。上段）",
        back_bar="折れの区間の後ろの端（上段）",
        flank="前後の区間：折れの区間の前と後ろに続く区間（斜線。それぞれ長さ W）",
        front="前の端での中心線の接線（上段）、前の端での向き（下段）",
        back="後ろの端での中心線の接線（両側へ延ばしてある。上段）、後ろの端での向き（下段）",
        ghost="仮定した中心線：前の端から、前の区間と後ろの区間の回転率のうち、小さいほうの値のまま曲がり続けると仮定した中心線（上段）と、その向き（下段）",
        end="仮定した中心線の終わり（折れの区間と同じ長さだけ進んだ所）での接線（上段）、そこでの向き（下段）",
        tarc="T：前の端での中心線の接線と後ろの端での中心線の接線がなす角",
        earc="E：仮定した中心線の終わりでの接線と後ろの端での中心線の接線がなす角",
        kink="キンクと判定された候補",
        same_flat="黒の一点鎖線と黒の点線はピンクの破線に、\nオレンジの破線は中心線に重なる",
        same_front="黒の一点鎖線と黒の点線は、\nピンクの破線に重なる",
        same_back="黒の一点鎖線と黒の点線はピンクの破線に、\nオレンジの破線は中心線に重なる",
        zero="E = 0°（黒の一点鎖線は中心線に、\n黒の点線はオレンジの破線に重なる）",
        low_flat="黒の一点鎖線と黒の点線は、\nピンクの破線に重なる",
        low_curve="黒の一点鎖線は\n黒の実線（向き θ）に、\n黒の点線は\nオレンジの破線に重なる",
        none="キンクなし",
        kink_verdict="。E が %.0f° 以上なのでキンクと判定",
        no_verdict="。E が %.0f° 未満なのでキンクと判定しない",
        values="T = %.0f°、E = %.0f°",
        key=("キンクの候補ごとに、それを中心とする折れの区間で T と E を測り、E が %.0f° 以上の候補を"
             "キンクと判定する。\n"
             "T（折れの区間での回転）：折れの区間の前の端から後ろの端までに中心線の向きが変わる角度。"
             "左右どちらに曲がっても正の値で表す。\n"
             "回転率：単位長さあたりに中心線の向きが変わる角度。前後の区間それぞれで測り、折れの区間と"
             "反対側へ曲がっている区間の回転率は 0 とみなして、前の区間と後ろの区間のうち回転率が小さいほうの値を使う。\n"
             "E（超過回転）：この回転率のまま 1.5W（折れの区間の長さ）進んだときに曲がる角度を、"
             "T から差し引いた値（負の値になることもある）。"),
        code=("コードでは（kink_detector）：向き θ は _heading_profile、T・E と判定は KinkDetector.judge_line で、"
              "T = |core|、E = |core| − 2c × background。\n"
              "c = _CORE_WIDTHS × W（折れの区間の長さは 2c）、"
              "前後の区間の長さ = _FLANK_WIDTHS × W、しきい値 = 180° − kinkangle_deg。"),
        xlabel="中心線に沿った位置 s（繊維の幅 W を単位とする）", ylabel="中心線の向き θ（度）\ns = 0 での向きを 0° とする"),
}

# Text of the figure of corners whose two flanks turn at different rates;
# everything not named here is the text of the heading figure.
# 前後の区間が異なる回転率で曲がる角の図の文言。ここに無いものは向きの図の文言を
# そのまま使う。
_RATES_TEXT = {
    "en": dict(
        _HEADING_TEXT["en"],
        names=("Assumed at the front flank's rate\n(the larger: not used)",
               "Assumed at the back flank's rate\n(the smaller: used)",
               "Only the front flank curves\n(a corner where a curve ends)"),
        notes=("The front flank turns {front:.0f}°, the back flank {back:.0f}° (over W):\n"
               "at the front flank's rate, {sub:.0f}° would be subtracted.",
               "The same line at the smaller rate, the back flank's,\n"
               "drawn from the back end: {sub:.0f}° is subtracted from T.",
               "The front flank turns {front:.0f}°, the back flank is straight (over W):\n"
               "the smaller rate is 0, so the angle subtracted is 0° (E = T)."),
        unused_verdict=": not used for the judgement",
        marks=("\u2298", "\u2713", None),
        ghost=("assumed centerline: drawn from the end beside the flank whose rate it keeps "
               "turning at (upper); its heading (lower)"),
        earc=("E: angle between the tangent to the assumed centerline at its end and the tangent "
              "to the centerline at the other end"),
        on_orange="the black dash-dot and dotted\nlines lie on the orange dashed line",
        low_on_orange="the black dash-dot and dotted\nlines lie on the orange dashed line",
        key=_HEADING_TEXT["en"]["key"] + (
            "\nThe assumed centerline is drawn from the end beside the flank whose rate is used; "
            "drawn from either end, it gives the same E.")),
    "ja": dict(
        _HEADING_TEXT["ja"],
        names=("前の区間の回転率で仮定した場合\n（大きいほう：使わない）",
               "後ろの区間の回転率で仮定した場合\n（小さいほう：使う）",
               "前の区間だけが曲がる\n（曲線が終わる所の角）"),
        notes=("前の区間は {front:.0f}°、後ろの区間は {back:.0f}° 曲がる（W の間に）\n"
               "→ 前の区間の回転率なら、{sub:.0f}° を差し引くことになる",
               "同じ線で、小さいほうの後ろの区間の回転率を使い、後ろの端から延ばす\n"
               "→ {sub:.0f}° を T から差し引く",
               "前の区間は {front:.0f}° 曲がり、後ろの区間はまっすぐ（W の間に）\n"
               "→ 小さいほうの回転率は 0 なので、差し引く角度は 0°（E = T）"),
        unused_verdict="。この E は判定に使わない",
        marks=("\u2298", "\u2713", None),
        ghost=("仮定した中心線：回転率を使う区間の側の端から、その回転率のまま曲がり続けると仮定した"
               "中心線（上段）と、その向き（下段）"),
        earc="E：仮定した中心線の終わりでの接線と、反対側の端での中心線の接線がなす角",
        on_orange="黒の一点鎖線と黒の点線は、\nオレンジの破線に重なる",
        low_on_orange="黒の一点鎖線と黒の点線は、\nオレンジの破線に重なる",
        key=_HEADING_TEXT["ja"]["key"] + (
            "\n仮定した中心線は、回転率を使う区間の側の端から延ばしてある。どちらの端から延ばしても E は同じである。")),
}


def _rates_cases(width):
    """
    Corners of 40 degrees between flanks that curve at different rates.
    異なる回転率で曲がる前後の区間にはさまれた、40 度の角。

    Notes
    -----
    The first line, drawn twice, curves with radius 3 W before the corner and
    8 W after it, both the same way: first with the assumed centerline from the
    front flank's rate, which the rule does not use, then from the back flank's,
    the smaller, which it does. The second line curves with radius 3 W before
    the corner and runs straight after it, so the back flank's rate, 0, is the
    one used. Where the back flank's rate is used, the assumed centerline is
    drawn back from the back end. The window is drawn at the
    corner itself, so each flank holds only its own curving.
    1 本目は角の前を半径 3 W、後ろを半径 8 W で、どちらも同じ側へ曲がる。これを 2 回
    描き、仮定した中心線を、まず規則が使わない前の区間の回転率から、次に規則が使う
    小さいほうの後ろの区間の回転率から作る。2 本目は角の前を半径 3 W で曲がり、後ろは
    まっすぐに進むので、使うのは後ろの区間の回転率 0 である。後ろの区間の回転率を使う
    列では、仮定した中心線を後ろの端から戻る向きに描く。折れの区間は角そのものの位置に
    置き、前後の区間にはそれぞれの曲がりだけが入るようにする。
    """
    corner = ("at", 4 * width)
    curving = _corner_between_arcs(3 * width, 8 * width, 40, 8 * width)
    return [(curving, corner, 1, "front"), (curving, corner, 1, "back", "back"),
            (_corner_between_arcs(3 * width, np.inf, 40, 8 * width), corner, 1, "back", "back")]


# Text of the figure of corners with neighbouring corners inside their flanks;
# everything not named here is the text of the heading figure.
# 前後の区間の中に隣の角がある角の図の文言。ここに無いものは向きの図の文言をそのまま使う。
_NEIGHBOUR_TEXT = {
    "en": dict(
        _HEADING_TEXT["en"],
        names=("Neighbouring corners turning the same way\nin the middle of both flanks",),
        notes=("The front flank turns {front:.0f}°, the back flank {back:.0f}°,\n"
               "both the same way (over W): the smaller is taken\n"
               "as an even curving and {sub:.0f}° is subtracted from T.",),
        flank_notes=("the turning of both flanks is the corner (×) in\n"
                     "the middle of each, yet each rate reads it as an\n"
                     "average over W, and the smaller is subtracted\nas an even curving",)),
    "ja": dict(
        _HEADING_TEXT["ja"],
        names=("前後の区間の両方の中央に、\n同じ側へ折れる隣の角がある",),
        notes=("前の区間は {front:.0f}°、後ろの区間は {back:.0f}°、\n"
               "どちらも同じ側へ曲がる（W の間に）\n"
               "→ 小さいほうを一様な曲がりとみなし、{sub:.0f}° を T から差し引く",),
        flank_notes=("前後の区間の回転は、どちらもその中央の角（×）の分。\n"
                     "それでも回転率は W で割った平均として読まれ、\n"
                     "小さいほうが一様な曲がりとして差し引かれる",)),
}


def _neighbour_cases(width):
    """
    Corners of 60 degrees with a neighbouring corner in the middle of both flanks.
    前後の区間の両方の中央に隣の角がある、60 度ずつ折れる角。

    Notes
    -----
    The neighbouring corners are 1.25 W from the middle corner, which is the
    middle of a flank (the window reaches 0.75 W, the flank W beyond it), and
    the window is drawn at the middle corner. All three corners turn the same
    way, so both flanks hold a corner turning the same way. A neighbouring
    corner in one flank only, with the other flank straight, is not drawn: the
    smaller rate is then the straight flank's, as at the corner where a curve
    ends in the figure of flanks curving at different rates.
    隣の角は真ん中の角から 1.25 W の所、つまり前後の区間の中央にある（折れの区間は
    0.75 W、前後の区間はその先 W）。折れの区間は真ん中の角に置く。3 つの角はどれも
    同じ側へ折れるので、前後の区間の両方に同じ側へ折れる角がある。片方の区間にだけ隣の
    角があり、もう一方がまっすぐな場合は描かない。そのとき小さいほうの回転率はまっすぐな
    区間のものになり、回転率の違う区間の図で曲線が終わる所の角と同じだからである。
    """
    middle = ("at", 7.25 * width)
    return [(_polyline([0, 60, 120, 180], [6 * width, 1.25 * width, 1.25 * width, 6 * width]),
             middle, 2)]


# One colour per kind of element in this figure, chosen so that elements that
# touch (T's arc and the two direction lines, E's arc and the dash-dot and
# back-end lines) differ clearly. The centerline, the centerline the fiber
# would follow at the flank rate, and their heading graphs are one kind of
# object and share black, told apart by the line style; a kink is marked by
# the shape ×, the flanks by a hatch pattern.
# この図では要素の種類ごとに色を 1 つだけ使い、接する要素どうし（T の円弧と 2 本の
# 向きの線、E の円弧と一点鎖線・後ろの端の線）がはっきり違うように選ぶ。中心線、
# 前後の区間の回転率で進んだ場合の中心線、それらの向きのグラフは同じ種類のもので、
# 黒を共有し、線の種類で区別する。キンクは × の形、前後の区間は斜線の模様で示す。
_FIBER_COLOUR = "#dcdcdc"
_WINDOW_COLOUR = "#b5dd8f"
_FLANK_HATCH = "///"
_HATCH_COLOUR = "#7a7a7a"
_FRONT_COLOUR = "#d81b60"
_KINK_COLOUR = "#0072b2"
_BACK_COLOUR = "#d99100"
_GHOST_STYLE = (0, (6, 2, 1.2, 2))
_END_STYLE = (0, (1.2, 2.2))
_TANGENT_STYLE = (0, (4.0, 2.0))
_T_COLOUR = "#6a3d9a"
_E_COLOUR = "#00796b"


def _draw_heading(path, width, lang, cases=None, text=None):
    """
    Draw lines, their heading theta(s), the window, the flanks, T and E.
    線の形と向き theta(s) に、折れの区間・前後の区間・T・E を重ねて描く。

    Notes
    -----
    Each column shows the fiber as a band one width wide above its heading
    graph. T and E are drawn on the shape as angles between lines (the front
    end's direction continued, the back end's direction continued, and the
    end direction of the centerline the fiber would follow at the flank rate)
    and in the graph as arrows at the back end of the window. Every element
    has its own colour, the kinks `KinkDetector.judge_line` finds are marked
    with ×, and the number found on each line is checked.
    各列は、幅 1 本分の帯で描いた繊維を向きのグラフの上に置く。T と E は、線の形の
    上では線どうしの角度（前の端の向きの延長、後ろの端の向きの延長、前後の区間の
    回転率で進んだ場合の中心線の終わりの向き）として、グラフでは折れの区間の後ろの
    端の矢印として描く。要素ごとに色を分け、`KinkDetector.judge_line` が見つける
    キンクを × で示し、各線で見つかる数を確かめる。
    """
    import matplotlib.patheffects as pe
    from matplotlib import font_manager
    from matplotlib.lines import Line2D
    from matplotlib.patches import Arc, Patch

    text = _HEADING_TEXT[lang] if text is None else text
    family = None
    if lang == "ja":
        available = {f.name for f in font_manager.fontManager.ttflist}
        family = next((name for name in _JAPANESE_FONTS if name in available), None)
        if family is None:
            raise RuntimeError("no Japanese font found for the Japanese figure")
    c = kd._CORE_WIDTHS * width
    f = kd._FLANK_WIDTHS * width
    threshold = 180.0 - float(np.degrees(kd.KinkDetector().threshold_angle_from_decomposed_indices))
    # Line, where the window is drawn (the first kink, the middle of the line,
    # or a given arc position), and how many kinks the detector must find.
    # 線、折れの区間を描く場所（最初のキンク、線の中央、指定した弧長）、検出器が
    # 見つけるべきキンクの数。
    if cases is None:
        cases = [
            (_polyline([0, 50], [6 * width, 6 * width]), "kink", 1),
            (_corner_on_arc(4 * width, 40, 8 * width), "kink", 1),
            (_ramped_arc(2 * width, 3 * width, 3 * width, 4 * width), "middle", 0),
        ]
    ncol = len(cases)
    outline = [pe.withStroke(linewidth=4, foreground="white")]
    # The arrows below get a white edge so they stand out on the green window;
    # they are drawn under the heading curve, so the edge never hides it.
    # 下段の矢印には白い縁を付け、緑の折れの区間の上でも目立つようにする。矢印は
    # 向きの曲線の下に描くので、縁が曲線を隠すことはない。
    arrow_edge = [pe.withStroke(linewidth=4.4, foreground="white")]
    context = {"font.family": family} if family else {}
    with plt.rc_context(context):
        # The two rows get their own grids: the upper shapes have no axis
        # labels, so they can span the whole column width, while the lower
        # graphs keep room for theirs.
        # 上下の段はそれぞれ別の格子に置く。上段の形には軸ラベルが無いので列幅いっぱいに
        # 広げ、下段のグラフには軸ラベルの余地を残す。
        # The width is set for three columns and narrows with fewer, down to a
        # floor that leaves room for the legend and the key below.
        # 幅は 3 列に合わせてあり、列が少ないときは狭める。ただし下の凡例と説明が収まる
        # 幅を下限とする。
        fig = plt.figure(figsize=(max(9.0, 17.0 * ncol / 3), 17.0))
        upper_grid = fig.add_gridspec(1, ncol, left=0.005, right=0.995, top=0.955, bottom=0.625,
                                      wspace=0.03)
        lower_grid = fig.add_gridspec(1, ncol, left=0.075, right=0.985, top=0.53, bottom=0.26,
                                      wspace=0.33)
        for col, case in enumerate(cases):
            (x, y), where, n_kinks = case[:3]
            # An optional fourth item draws the assumed centerline from one
            # flank's rate ("front" or "back") instead of the smaller one.
            # 4 つ目の項目があれば、仮定した中心線を小さいほうではなく、指定した
            # 区間（"front" か "back"）の回転率から作る。
            rate_from = case[3] if len(case) > 3 else None
            # An optional fifth item draws the assumed centerline from the back
            # end, backwards, when the rate used is the back flank's; E is the
            # same either way.
            # 5 つ目の項目があれば、使う回転率が後ろの区間のものであるとき、仮定した
            # 中心線を後ろの端から後ろ向きに描く。E はどちらでも同じである。
            from_back = len(case) > 4 and case[4] == "back"
            _, s, length, sm, heading = kd._heading_profile(x, y, width)
            p, core, excess, background = _excess_curve(sm, heading, length, width)
            positions, _ = _judged_positions(x, y, width, p, excess)
            if len(positions) != n_kinks:
                raise RuntimeError("figure no longer matches KinkDetector.judge_line")
            if where == "middle":
                p0 = float(p[np.argmin(np.abs(p - length / 2))])
            elif where == "kink":
                p0 = positions[0]
            else:
                p0 = float(p[np.argmin(np.abs(p - where[1]))])
            i = int(np.argmin(np.abs(p - p0)))
            th0 = float(np.interp(p0 - c, sm, heading))
            th1 = float(np.interp(p0 + c, sm, heading))
            rate = float(np.sign(core[i]) * background[i])

            # Numbers a column may state, from the same computation: how much
            # each flank turns over its length W in the window's sense, the
            # turning subtracted over the window, and T.
            # 列に書く数値を同じ計算から求める。前後の区間がそれぞれ長さ W の間に折れの
            # 区間と同じ向きに曲がる角度、折れの区間で差し引く回転、T。
            sense_i = np.sign(core[i])
            numbers = dict(
                front=float(np.degrees(sense_i * (th0 - np.interp(p0 - c - f, sm, heading)))),
                back=float(np.degrees(sense_i * (np.interp(p0 + c + f, sm, heading) - th1))),
                sub=float(np.degrees(abs(rate) * 2 * c)),
                T=float(np.degrees(abs(core[i]))))
            numbers["back_other"] = -numbers["back"]
            if rate_from is not None:
                rate = float(sense_i * np.radians(numbers[rate_from]) / f)
                numbers["sub"] = float(np.degrees(abs(rate) * 2 * c))
            col_note = text["notes"][col].format(**numbers)
            th_exp = th0 + rate * 2 * c
            t_deg, e_deg = float(np.degrees(abs(core[i]))), float(np.degrees(excess[i]))
            if rate_from is not None:
                e_deg = t_deg - numbers["sub"]

            # ---- Upper panel: the fiber, the window, and T and E as angles.
            # ---- 上段: 繊維、折れの区間、角度としての T と E。
            ax = fig.add_subplot(upper_grid[0, col])
            xs, ys = np.interp(sm, s, x), np.interp(sm, s, y)
            nx, ny = -np.sin(heading), np.cos(heading)

            def band(lo, hi, colour):
                # One quadrilateral per step: a single outline would cross
                # itself on the inside of a sharp corner.
                # 1 歩ごとに四角形を塗る。1 つの輪郭にすると鋭い角の内側で輪郭が自分と交わる。
                idx = np.flatnonzero((sm >= lo) & (sm <= hi))
                lx, ly = xs + nx * width / 2, ys + ny * width / 2
                rx, ry = xs - nx * width / 2, ys - ny * width / 2
                for k0, k1 in zip(idx[:-1], idx[1:]):
                    ax.fill([lx[k0], lx[k1], rx[k1], rx[k0]], [ly[k0], ly[k1], ry[k1], ry[k0]],
                            color=colour, lw=1.2, ec=colour, zorder=1)

            def hatch(lo, hi):
                # The flanks are marked by hatching over the fiber, not by a
                # colour, so that blue can mean only the front end's direction.
                # 前後の区間は色ではなく繊維の上の斜線で示し、青を前の端の向きだけに使う。
                keep = (sm >= lo) & (sm <= hi)
                lx, ly = (xs + nx * width / 2)[keep], (ys + ny * width / 2)[keep]
                rx, ry = (xs - nx * width / 2)[keep], (ys - ny * width / 2)[keep]
                ax.fill(np.r_[lx, rx[::-1]], np.r_[ly, ry[::-1]], facecolor="none",
                        hatch=_FLANK_HATCH, edgecolor=_HATCH_COLOUR, lw=0, zorder=1.5)

            band(0.0, length, _FIBER_COLOUR)
            band(p0 - c, p0 + c, _WINDOW_COLOUR)
            hatch(p0 - c - f, p0 - c)
            hatch(p0 + c, p0 + c + f)
            # The centerline is thick, white-edged and drawn over the black
            # construction lines, so that it can be found at a glance wherever
            # they cross it. The two dashed tangents go on top, translucent: past
            # a corner between straight parts they lie along the centerline and
            # would vanish under it, and seen through them the centerline still
            # shows. The front end is pink rather than blue because translucent
            # blue over the green window turns teal, the colour of E.
            # 中心線は太くして白い縁を付け、黒の作図用の線の上に描き、それらが横切る所でも
            # ひと目で分かるようにする。2 本の接線の破線は半透明にして上に描く。まっすぐな
            # 部分にはさまれた角の先では中心線に重なり、下に描くと消えてしまうためで、透けて
            # 中心線も見える。前の端を青ではなくピンクにするのは、半透明の青が緑の折れの区間の
            # 上で E の色の青緑に見えるためである。
            ax.plot(x, y, color="black", lw=2.6, zorder=6.5,
                    path_effects=[pe.withStroke(linewidth=5.0, foreground="white")])
            # s runs towards a black arrowhead on the centerline itself, just
            # before the front flank.
            # s は、前の区間のすぐ手前の中心線上に描いた黒い矢じりの向きに増える。
            sa, sb = p0 - c - f - 1.1 * width, p0 - c - f - 0.3 * width
            ax.annotate("", xy=(np.interp(sb, s, x), np.interp(sb, s, y)),
                        xytext=(np.interp(sa, s, x), np.interp(sa, s, y)), zorder=6.6,
                        arrowprops=dict(arrowstyle="-|>", color="black", lw=1.4,
                                        mutation_scale=18))
            # The letter sits right beside the arrowhead, just outside the band.
            # 文字は矢じりのすぐ横、帯のすぐ外に置く。
            na = float(np.interp(sb, sm, heading))
            sxl = np.interp(sb, s, x) + np.sin(na) * 0.85 * width
            syl = np.interp(sb, s, y) - np.cos(na) * 0.85 * width
            ax.text(sxl, syl, "s", fontsize=15, fontstyle="italic", color="black", ha="center",
                    va="center", zorder=6, path_effects=outline)
            # A kink is marked in blue, so that it cannot be taken for part of the
            # black centerline, and translucent, so that the centerline under it
            # still shows. Everything drawn over the centerline is translucent for
            # the same reason.
            # キンクは青で示し、黒の中心線の一部と取り違えられないようにする。また半透明に
            # して、下の中心線が見えるようにする。中心線の上に描くものは、同じ理由ですべて
            # 半透明にする。
            for q in positions:
                ax.plot(np.interp(q, s, x), np.interp(q, s, y), marker="x", color=_KINK_COLOUR,
                        mew=3.0, ms=1.6 * width, zorder=7, alpha=0.75)

            # T and E as angles between lines, drawn on the shape:
            # - the tangent at the front end (pink dashed);
            # - the tangent at the back end, drawn to both sides (orange dashed);
            #   T is the angle where it meets the pink line;
            # - the centerline assumed to keep turning at the flank rate from the
            #   front end (black dash-dot), and its tangent at the end (black
            #   dotted); E is the angle where that line meets the orange one.
            # 線の形の上に、線どうしの角度として T と E を描く。
            # - 前の端での接線（ピンクの破線）
            # - 後ろの端での接線。両側へ延ばす（オレンジの破線）。ピンクの線と交わる所の角が T
            # - 前の端から前後の区間の回転率で曲がり続けたと仮定した中心線（黒の一点鎖線）と、
            #   その終わりでの接線（黒の点線）。それがオレンジの線と交わる所の角が E
            fx, fy = float(np.interp(p0 - c, s, x)), float(np.interp(p0 - c, s, y))
            bx, by = float(np.interp(p0 + c, s, x)), float(np.interp(p0 + c, s, y))
            half = c + f + 1.5 * width
            tt = np.linspace(0.0, 2 * c, 121)
            if from_back:
                # Walking back from the back end, the heading (in the forward
                # sense) falls by the rate: the end heading is th1 - 2c * rate,
                # compared with the front end's.
                # 後ろの端から戻ると、（進む向きで見た）向きは回転率の分だけ減る。終わりの
                # 向きは th1 - 2c * rate で、前の端の向きと比べる。
                ga = th1 - rate * tt
                gx = bx - np.concatenate([[0.0], np.cumsum(np.cos(ga[:-1]) * np.diff(tt))])
                gy = by - np.concatenate([[0.0], np.cumsum(np.sin(ga[:-1]) * np.diff(tt))])
                th_exp = th1 - rate * 2 * c
            else:
                ga = th0 + rate * tt
                gx = fx + np.concatenate([[0.0], np.cumsum(np.cos(ga[:-1]) * np.diff(tt))])
                gy = fy + np.concatenate([[0.0], np.cumsum(np.sin(ga[:-1]) * np.diff(tt))])

            def meet(px, py, a, qx, qy, b):
                det = np.sin(b - a)
                if abs(det) < np.sin(np.radians(2.0)):
                    return None
                u = ((qx - px) * np.sin(b) - (qy - py) * np.cos(b)) / det
                return px + u * np.cos(a), py + u * np.sin(a)

            reach = 0.45 * half
            t_at = meet(fx, fy, th0, bx, by, th1)
            if from_back:
                e_at = meet(gx[-1], gy[-1], th_exp, fx, fy, th0)
            else:
                e_at = meet(gx[-1], gy[-1], th_exp, bx, by, th1)
            # The two tangents are one kind of line, drawn alike: dashed, of one
            # width, over the centerline (whose white edge shows in the gaps),
            # and told apart only by colour, the colour of the bar at their end.
            # 2 本の接線は同じ種類の線なので同じに描く。同じ太さの破線で中心線の上に描き
            # （すき間から中心線の白い縁が見える）、色だけで区別する。色は、それぞれの端の
            # 棒と同じにする。
            # The tangent E is measured against reaches back past the point where
            # the assumed centerline's tangent meets it.
            # E を測る相手の接線は、仮定した中心線の接線と交わる点より手前まで延ばす。
            front_start = (fx, fy)
            if from_back and e_at is not None:
                along = (e_at[0] - fx) * np.cos(th0) + (e_at[1] - fy) * np.sin(th0)
                if along < 0:
                    front_start = (e_at[0] - 0.1 * half * np.cos(th0),
                                   e_at[1] - 0.1 * half * np.sin(th0))
            ax.plot([front_start[0], t_at[0] + reach * np.cos(th0)],
                    [front_start[1], t_at[1] + reach * np.sin(th0)],
                    color=_FRONT_COLOUR, lw=3.0, ls=_TANGENT_STYLE, zorder=6.55, alpha=0.5)
            start = t_at if (e_at is None or from_back) else min(
                (t_at, e_at), key=lambda q: (q[0] - bx) * np.cos(th1) + (q[1] - by) * np.sin(th1))
            ax.plot([start[0] - 0.1 * half * np.cos(th1), bx + reach * np.cos(th1)],
                    [start[1] - 0.1 * half * np.sin(th1), by + reach * np.sin(th1)],
                    color=_BACK_COLOUR, lw=3.0, ls=_TANGENT_STYLE, zorder=6.55, alpha=0.5)
            # The centerline the fiber would follow at the flank rate is a black
            # dash-dot line and its direction at the end a black dotted line, so
            # the two are told apart; both are translucent and drawn without an
            # edge, so the lines they cross still show.
            # 前後の区間の回転率で進んだ場合の中心線は黒の一点鎖線、その終わりでの向きは
            # 黒の点線にして区別する。どちらも半透明にして縁を付けず、交わる線が見えるように
            # する。
            ax.plot(gx, gy, color="black", lw=1.8, ls=_GHOST_STYLE, zorder=6, alpha=0.8)
            # The end direction runs well past the point where it meets the
            # back-end line, so that it can be seen even when that point is close.
            # Where it lies on a tangent, it stops where that tangent stops, so
            # that it reads as lying on it: on the pink one when the flanks do not
            # turn, on the orange one when E is 0.
            # 終わりでの向きの線は、後ろの端の線と交わる点の先まで十分に延ばし、交点が
            # 近くても見えるようにする。接線に重なる場合は、その接線と同じ所で止め、重なって
            # いると読めるようにする。前後の区間が回らないときはピンクの線、E が 0 のときは
            # オレンジの線である。
            tip = e_at if e_at is not None else (gx[-1], gy[-1])
            # Drawn from the back end, the tangent at the end runs on backwards.
            # 後ろの端から描いた場合、終わりでの接線は後ろ向きに延ばす。
            way = -1.0 if from_back else 1.0
            if e_at is None:
                stop = ((fx - reach * np.cos(th0), fy - reach * np.sin(th0)) if from_back
                        else (bx + reach * np.cos(th1), by + reach * np.sin(th1)))
            else:
                run = (1.0 if abs(rate) < 1e-9 else 1.4) * reach
                stop = (tip[0] + way * run * np.cos(th_exp), tip[1] + way * run * np.sin(th_exp))
            # Drawn from the back end, the tangent also runs from the point where
            # it meets the front end's tangent, so that E opens between the two
            # on the front end's side.
            # 後ろの端から描いた場合、接線は前の端の接線と交わる点からも引き、E が前の端の
            # 側で 2 本の間に開くようにする。
            first = (gx[-1], gy[-1])
            if from_back and e_at is not None:
                first = (e_at[0] + 0.1 * half * np.cos(th_exp), e_at[1] + 0.1 * half * np.sin(th_exp))
            ax.plot([first[0], stop[0]], [first[1], stop[1]],
                    color="black", lw=2.0, ls=_END_STYLE, zorder=6, alpha=0.8)
            # A short bar across the fiber marks each end of the window, in the
            # colour of the tangent drawn there; the legend names the two, so the
            # crowded shape carries no labels for them.
            # 折れの区間の両端を、繊維を横切る短い棒で、そこで引く接線と同じ色で示す。
            # 2 つの名前は凡例に書き、混み合った形の上には書かない。
            end_bars = []
            for at in (p0 - c, p0 + c):
                ha_ = float(np.interp(at, sm, heading))
                ex, ey = float(np.interp(at, s, x)), float(np.interp(at, s, y))
                ux_, uy_ = -np.sin(ha_), np.cos(ha_)
                ax.plot([ex - ux_ * 0.75 * width, ex + ux_ * 0.75 * width],
                        [ey - uy_ * 0.75 * width, ey + uy_ * 0.75 * width],
                        color=_FRONT_COLOUR if at < p0 else _BACK_COLOUR, lw=2.6, zorder=6.6,
                        alpha=0.7)
                end_bars.append(np.c_[ex + ux_ * np.linspace(-0.75, 0.75, 7) * width,
                                      ey + uy_ * np.linspace(-0.75, 0.75, 7) * width])
            # The view takes in the window, both ends, the s arrow and the points
            # where the lines meet.
            # 表示範囲には、折れの区間、両端、s の矢印、線どうしが交わる点を含める。
            keyx = [fx, bx, gx[-1], t_at[0], sxl] + ([e_at[0]] if e_at is not None else [])
            keyy = [fy, by, gy[-1], t_at[1], syl] + ([e_at[1]] if e_at is not None else [])
            vx, vy = 0.5 * (min(keyx) + max(keyx)), 0.5 * (min(keyy) + max(keyy))
            view = max(0.5 * (max(keyx) - min(keyx)), 0.5 * (max(keyy) - min(keyy))) + 2.0 * width
            ax.set_xlim(vx - view, vx + view)
            ax.set_ylim(vy - view, vy + view)
            # Labels are placed in the free spot of the panel farthest from
            # everything drawn, and point at what they name with a thin leader
            # in their own colour, so no label sits on a line or on the fiber.
            # ラベルは、描いたものから最も離れた空き場所に置き、名前を付ける対象へ同じ色の
            # 細い引き出し線を引く。ラベルが線や繊維の上に乗らないようにする。
            drawn = [np.c_[xs, ys]]
            for xa, ya in (([fx, t_at[0] + reach * np.cos(th0)], [fy, t_at[1] + reach * np.sin(th0)]),
                           ([start[0], bx + reach * np.cos(th1)], [start[1], by + reach * np.sin(th1)]),
                           ([gx[-1], tip[0] + reach * np.cos(th_exp)],
                            [gy[-1], tip[1] + reach * np.sin(th_exp)])):
                drawn.append(np.c_[np.linspace(xa[0], xa[1], 40), np.linspace(ya[0], ya[1], 40)])
            drawn.append(np.c_[gx, gy])
            drawn.append(np.array([[sxl, syl]]))
            drawn.extend(end_bars)
            occupied = np.vstack(drawn)
            occupied_list = []
            # A 4 x 4 grid of spots, so that a crowded panel still has room.
            # 混み合ったパネルでも余地が残るよう、置き場所は 4 x 4 の格子にする。
            slots = [(fx_, fy_) for fy_ in (0.92, 0.64, 0.36, 0.08)
                     for fx_ in (0.06, 0.36, 0.64, 0.94)]

            def box(label, size, ux, uy):
                # Points covering the box a label anchored at (ux, uy) takes, in
                # data coordinates.
                # (ux, uy) を起点に置いたラベルが覆う範囲を、データ座標の点で表す。
                lines = label.split("\n") if label else [""]
                # A full-width (Japanese) character is about twice as wide.
                # 全角（日本語）の文字はおよそ 2 倍の幅がある。
                wide = max(sum(1.9 if ord(ch) > 0x2E80 else 1.0 for ch in line)
                           for line in lines) * 0.021 * size / 12.0
                tall = len(lines) * 0.055 * size / 12.0
                x0 = ux if ux < 0.3 else (ux - wide if ux > 0.7 else ux - wide / 2)
                y0 = uy if uy < 0.3 else (uy - tall if uy > 0.7 else uy - tall / 2)
                gxs, gys = np.meshgrid(np.linspace(x0, x0 + wide, 6),
                                       np.linspace(y0, y0 + tall, 3))
                return (vx - view + 2 * view * gxs.ravel(), vy - view + 2 * view * gys.ravel())

            def occupy(label, size, ux, uy):
                # A placed label takes its whole box, so the next one keeps clear of it.
                # 置いたラベルは範囲全体を占め、次のラベルがそこを避けるようにする。
                occupied_list.extend(zip(*box(label, size, ux, uy)))

            def free_spot(label="", size=14, target=None):
                # The whole box the text will cover is scored, not only its
                # anchor: a long note anchored at the edge runs inwards. A spot
                # near what the label names is preferred, to keep leaders short.
                # 文字の起点だけでなく、文字が覆う範囲全体で空き具合を測る。端に置いた
                # 長い注記は内側へ伸びるためである。引き出し線が短くなるよう、名前を
                # 付ける対象に近い場所を優先する。
                taken = np.vstack([occupied] + [np.array([q]) for q in occupied_list])
                # Spots whose text box keeps clear of everything drawn come
                # first, the one with the shortest leader among them; only when
                # none is clear is the least crowded spot taken.
                # 文字の範囲が描いたものから十分に離れる場所を先に考え、その中で引き出し線が
                # 最も短い場所を選ぶ。そういう場所が無いときだけ、最も空いている場所を取る。
                clear_by = 0.9 * width
                best_clear, best_open = None, None
                for ux, uy in slots:
                    px, py = box(label, size, ux, uy)
                    d = float(np.min(np.hypot(taken[:, 0][:, None] - px[None, :],
                                              taken[:, 1][:, None] - py[None, :])))
                    lead = (0.0 if target is None
                            else float(np.min(np.hypot(px - target[0], py - target[1]))))
                    # A leader may cross lines, but not a label already placed.
                    # 引き出し線は線を横切ってよいが、置いたラベルの上は通さない。
                    crosses = False
                    if target is not None and occupied_list:
                        ax_, ay_ = vx - view + 2 * view * ux, vy - view + 2 * view * uy
                        lx_ = np.linspace(ax_, target[0], 25)
                        ly_ = np.linspace(ay_, target[1], 25)
                        placed = np.array(occupied_list)
                        crosses = float(np.min(np.hypot(
                            placed[:, 0][:, None] - lx_[None, :],
                            placed[:, 1][:, None] - ly_[None, :]))) < 0.4 * width
                    if d >= clear_by and not crosses and (
                            best_clear is None or lead < best_clear[1]):
                        best_clear = ((ux, uy), lead)
                    if best_open is None or d > best_open[1]:
                        best_open = ((ux, uy), d)
                best = best_clear[0] if best_clear is not None else best_open[0]
                slots.remove(best)
                return best

            def place(label, colour, target, size=14, weight="bold", leader=True):
                # A leader is a thin dotted line, so it cannot be read as one of
                # the direction lines; a note about overlapping lines needs none.
                # 引き出し線は細い点線にし、向きの線と読み違えられないようにする。線の重なり
                # についての注記には引き出し線を付けない。
                ux, uy = free_spot(label, size, target)
                ha = "left" if ux < 0.3 else ("right" if ux > 0.7 else "center")
                va = "bottom" if uy < 0.3 else ("top" if uy > 0.7 else "center")
                ax.annotate(label, xy=target, xytext=(ux, uy), textcoords="axes fraction",
                            color=colour, fontsize=size, fontweight=weight, ha=ha, va=va,
                            zorder=8, path_effects=outline,
                            arrowprops=(dict(arrowstyle="-", color=colour, lw=1.0, ls=":",
                                             shrinkA=2, shrinkB=2) if leader else None))
                occupy(label, size, ux, uy)

            # E's arc is small and close to the point where its lines meet, so
            # it cannot be taken for an angle at a neighbouring bend; when both
            # angles sit at one point, it lies inside T's.
            # E の円弧は小さくし、線が交わる点の近くに描いて、隣の折れの角と取り違え
            # ないようにする。2 つの角が同じ点にあるときは、T の円弧の内側になる。
            arc_labels = []
            for centre, a0, a1, r, colour, label, value in (
                    (t_at, th0, th1, 0.42 * half, _T_COLOUR, "T", t_deg),
                    (e_at, th_exp, th0 if from_back else th1, 0.28 * half, _E_COLOUR, "E", e_deg)):
                if centre is None:
                    continue
                lo, hi = sorted((np.degrees(a0), np.degrees(a1)))
                if from_back and label == "E":
                    # Drawn from the back end, E opens towards the front end: the
                    # sector between the two tangents on that side.
                    # 後ろの端から描いた場合、E は前の端の側、つまり 2 本の接線の間のその側に開く。
                    lo, hi = lo + 180.0, hi + 180.0
                # Each arc crosses the centerline, so it is translucent like
                # everything else drawn over it, and thick enough to stand out on
                # the green window.
                # 円弧は中心線を横切るので、その上に描くほかのものと同じく半透明にし、緑の
                # 折れの区間の上でも目立つ太さにする。
                ax.add_patch(Arc(centre, 2 * r, 2 * r, theta1=lo, theta2=hi, color=colour,
                                 lw=3.4, zorder=7, alpha=0.75))
                mid = np.radians(0.5 * (lo + hi))
                arc_labels.append(("%s = %.0f°" % (label, value), colour,
                                   (centre[0] + r * np.cos(mid), centre[1] + r * np.sin(mid))))
            # Where lines lie on one another, say so with a leader line.
            # 線が重なる所には、引き出し線でそのことを書く。
            if abs(rate) < 1e-9 and "flank_notes" not in text:
                # The note names the flank whose rate made the subtraction zero:
                # both flat, the one that does not turn, or the one that turns the
                # other way. A case none of these explains stops the figure, so
                # the note can never name the wrong reason.
                # 注記は、差し引く量を 0 にした前後の区間を書く。両方がまっすぐか、回らない
                # 側か、逆側へ曲がる側か。どれでも説明できない場合は図を止めるので、注記が
                # 誤った理由を書くことはない。
                r_left = (th0 - float(np.interp(p0 - c - f, sm, heading))) / f
                r_right = (float(np.interp(p0 + c + f, sm, heading)) - th1) / f
                still = np.radians(1.0) / f
                if abs(r_left) < still and abs(r_right) < still:
                    note = text["same_flat"]
                elif abs(r_left) < still:
                    note = text["same_front"]
                elif abs(r_right) < still:
                    note = text["on_orange"] if from_back else text["same_back"]
                elif np.sign(core[i]) * r_right < -still:
                    note = text["same_opp_back"]
                elif np.sign(core[i]) * r_left < -still:
                    note = text["same_opp_front"]
                else:
                    raise RuntimeError("the figure has no note for this case")
                place(note, "black",
                      (t_at[0] + 0.7 * reach * np.cos(th0), t_at[1] + 0.7 * reach * np.sin(th0)),
                      size=12, weight="normal", leader=False)
            if "flank_notes" in text:
                # How the flanks read here, stated on the shape.
                # ここで前後の区間がどう読まれるかを、形の上に書く。
                place(text["flank_notes"][col].format(**numbers), "black",
                      (gx[len(gx) // 2], gy[len(gy) // 2]), size=12, weight="normal",
                      leader=False)
            if e_at is None:
                place(text["zero"], _E_COLOUR,
                      (bx + 0.6 * reach * np.cos(th1), by + 0.6 * reach * np.sin(th1)),
                      size=13, weight="bold", leader=False)
            # The angle labels go last, so that their leaders keep clear of the
            # notes placed above.
            # 角度のラベルは最後に置き、引き出し線が上で置いた注記を避けるようにする。
            for label, colour, target in arc_labels:
                place(label, colour, target)
            if not positions:
                ux, uy = free_spot(text["none"], 13)
                ax.text(ux, uy, text["none"], transform=ax.transAxes, color="black",
                        fontsize=13, fontweight="bold",
                        ha="left" if ux < 0.3 else ("right" if ux > 0.7 else "center"),
                        va="bottom" if uy < 0.3 else ("top" if uy > 0.7 else "center"),
                        zorder=8, path_effects=outline)
            ax.set_aspect("equal")
            ax.set_xticks([])
            ax.set_yticks([])
            for spine in ax.spines.values():
                spine.set_color("0.85")
            ax.set_title(text["names"][col], fontsize=14)
            # A figure comparing two choices marks the one used and the one not
            # used, in the empty bottom right corner; DejaVu Sans has both signs.
            # 2 つの選び方を比べる図では、使うほうと使わないほうに印を付け、空いている
            # 右下に置く。2 つの記号はどちらも DejaVu Sans にある。
            mark = text.get("marks", [None] * len(cases))[col]
            if mark:
                ax.text(0.92, 0.08, mark, transform=ax.transAxes, fontsize=44,
                        fontfamily="DejaVu Sans", fontweight="bold", color="black",
                        ha="right", va="bottom", zorder=8)

            # ---- Lower panel: the heading, with T and E as arrows.
            # ---- 下段: 向きと、矢印としての T と E。
            ax = fig.add_subplot(lower_grid[0, col])
            deg = np.degrees(heading - heading[0])
            for lo, hi in ((p0 - c - f, p0 - c), (p0 + c, p0 + c + f)):
                ax.axvspan(lo / width, hi / width, facecolor="none", hatch=_FLANK_HATCH,
                           edgecolor=_HATCH_COLOUR, lw=0, zorder=0)
            ax.axvspan((p0 - c) / width, (p0 + c) / width, color=_WINDOW_COLOUR, lw=0, zorder=0)
            ax.plot(sm / width, deg, color="black", lw=2.6, zorder=4.5,
                    path_effects=[pe.withStroke(linewidth=5.0, foreground="white")])
            th_l = float(np.interp(p0 - c, sm, deg))
            th_r = float(np.interp(p0 + c, sm, deg))
            ext = th_l + float(np.degrees(rate) * 2 * c)
            xb = (p0 + c) / width
            # A straight line keeps one heading, so each tangent of the upper
            # panel is a horizontal line here, drawn exactly as there: the pink
            # and orange dashed tangents at the heading of the front and back
            # ends, and the dotted tangent of the assumed centerline at the
            # heading it ends with. T and E are then the gaps between these
            # lines, as they are the angles between them above. Like the upper
            # tangents they are translucent and drawn over the heading curve.
            # 直線は向きが一定なので、上段の接線はここでは水平線になり、上段と同じ見た目で
            # 描く。ピンクとオレンジの破線は前の端と後ろの端の向きの高さ、黒の点線は仮定した
            # 中心線が終わるときの向きの高さに引く。T と E は、上段でこれらの線がなす角で
            # あるのと同じく、ここではこれらの線の高さの差になる。上段の接線と同じく半透明に
            # して、向きの曲線の上に描く。
            xf = (p0 - c) / width
            ax.plot([xf - 0.5, xb + 0.5], [th_l, th_l], color=_FRONT_COLOUR, lw=3.0,
                    ls=_TANGENT_STYLE, zorder=4.6, alpha=0.5)
            ax.plot([xf - 0.5, xb + 0.8], [th_r, th_r], color=_BACK_COLOUR, lw=3.0,
                    ls=_TANGENT_STYLE, zorder=4.6, alpha=0.5)
            # E stands where it is measured: at the back end when the assumed
            # centerline runs forward from the front end, at the front end when
            # it runs back from the back end. T stands at the other end.
            # E はそれを測る端に立てる。仮定した中心線が前の端から進むときは後ろの端、
            # 後ろの端から戻るときは前の端である。T はもう一方の端に立てる。
            if from_back:
                ext = th_r - float(np.degrees(rate) * 2 * c)
                ghost_seg, end_seg = ([xb, xf], [th_r, ext]), ([xf - 0.8, xf], [ext, ext])
                xt, xe, e_ref = xb, xf, th_l
            else:
                ghost_seg, end_seg = ([xf, xb], [th_l, ext]), ([xb, xb + 0.8], [ext, ext])
                xt, xe, e_ref = xf, xb, th_r
            ax.plot(*ghost_seg, color="black", lw=2.8, ls=_GHOST_STYLE, zorder=4, alpha=0.8)
            ax.plot(*end_seg, color="black", lw=2.0, ls=_END_STYLE, zorder=4, alpha=0.8)
            ax.annotate("", xy=(xt, th_r), xytext=(xt, th_l), zorder=4.4,
                        arrowprops=dict(arrowstyle="<|-|>", color=_T_COLOUR, lw=2.4,
                                        mutation_scale=16, path_effects=arrow_edge))
            # T is labelled left of its arrow, at the height farthest from the
            # ×, the heading curve and the construction lines, so it sits
            # on none of them. Distances are measured in approximate pixels of the
            # panel (about 320 x 300), over the whole box the letter covers; the ×
            # counts as a disc of its marker's size.
            # T は矢印の左に、×、向きの曲線、作図用の線から最も離れる高さに書き、
            # どれの上にも乗らないようにする。距離はパネル（およそ 320 x 300）上の
            # おおよその画素で、文字が覆う範囲全体について測る。× はマーカーの大きさの
            # 円として数える。
            span = float(deg.max() - deg.min())
            x_right = max(length / width, p0 / width + 3.0)
            px_w, px_d = 320.0 / x_right, 300.0 / (1.1 * span)
            lines_at = np.vstack(
                [np.c_[sm / width, deg],
                 np.c_[np.linspace(xf - 0.5, xb + 0.5, 30), np.full(30, th_l)],
                 np.c_[np.linspace(xf - 0.5, xb + 0.8, 30), np.full(30, th_r)],
                 np.c_[np.linspace(*ghost_seg[0], 30), np.linspace(*ghost_seg[1], 30)]])
            marks_at = np.array([[q / width, float(np.interp(q, sm, deg))] for q in positions]
                                ).reshape(-1, 2)
            best_level, best_gap = 0.5, -np.inf
            for t_level in np.linspace(0.1, 0.9, 17):
                ly = th_l + t_level * (th_r - th_l)
                bx_, by_ = np.meshgrid(xt - 0.12 - np.linspace(0.0, 13.0, 4) / px_w,
                                       ly + np.linspace(-8.0, 8.0, 3) / px_d)
                bx_, by_ = bx_.ravel(), by_.ravel()
                gap = float(np.min(np.hypot((lines_at[:, 0][:, None] - bx_) * px_w,
                                            (lines_at[:, 1][:, None] - by_) * px_d)))
                if len(marks_at):
                    gap = min(gap, float(np.min(np.hypot(
                        (marks_at[:, 0][:, None] - bx_) * px_w,
                        (marks_at[:, 1][:, None] - by_) * px_d))) - 7.0)
                if gap > best_gap:
                    best_level, best_gap = t_level, gap
            ax.text(xt - 0.12, th_l + best_level * (th_r - th_l), "T", color=_T_COLOUR, fontsize=16,
                    fontweight="bold", ha="right", va="center", zorder=6, path_effects=outline)
            if abs(e_ref - ext) > 2.0:
                ax.annotate("", xy=(xe, e_ref), xytext=(xe, ext), zorder=4.4,
                            arrowprops=dict(arrowstyle="<|-|>", color=_E_COLOUR, lw=2.4,
                                            mutation_scale=16, path_effects=arrow_edge))
                ax.text(xe + (-0.15 if from_back else 0.15), ext + 0.75 * (e_ref - ext), "E",
                        color=_E_COLOUR, fontsize=16, fontweight="bold", va="center",
                        ha="right" if from_back else "left", zorder=6, path_effects=outline)
            else:
                # With no arrow to label, the value stands well away from T's arrow.
                # 名前を付ける矢印が無いので、値は T の矢印から十分離して書く。
                ax.text(xb + 0.7, th_r - 0.04 * span, "E = 0°", color=_E_COLOUR, fontsize=15,
                        fontweight="bold", ha="left", va="top", zorder=6, path_effects=outline)
            # Where the dash-dot heading is hidden under another line, say so, as
            # the upper panel does.
            # 一点鎖線の向きが別の線の下に隠れる所では、上段と同じくそのことを書く。
            if abs(rate) < 1e-9 and from_back:
                # Drawn from the back end, it lies on the orange line instead.
                # 後ろの端から描いた場合は、オレンジの線に重なる。
                ax.text(xb + f / width + 0.2, th_r - 0.08 * span, text["low_on_orange"],
                        fontsize=12, ha="left", va="top", zorder=6, path_effects=outline)
            elif abs(rate) < 1e-9:
                # Below the pink line when there is room there, clear of any
                # kink beside it; otherwise just above it.
                # 余地があればピンクの線の下に書き、横のキンクから離す。無ければすぐ上に書く。
                below = th_l - 0.25 * span > float(deg.min())
                ax.text(xb + f / width + 0.2, th_l + (-0.05 if below else 0.05) * span,
                        text["low_flat"], fontsize=12, ha="left",
                        va="top" if below else "bottom", zorder=6, path_effects=outline)
            elif abs(e_ref - ext) <= 2.0:
                # Bottom right, below the curve, where the panel is empty.
                # 曲線より下の、空いている右下に書く。
                ax.text(x_right - 0.3, 0.05 * span, text["low_curve"],
                        fontsize=10.5, ha="right", va="bottom", zorder=6, path_effects=outline)
            for q in positions:
                ax.plot(q / width, float(np.interp(q, sm, deg)), marker="x", color=_KINK_COLOUR,
                        mew=3.0, ms=13, zorder=7, alpha=0.75)
            # Every graph starts where the fiber starts, so that 0° on the
            # vertical axis is the heading at the left end.
            # どのグラフも繊維の始まりから描き、縦軸の 0° が左端の向きになるようにする。
            ax.set_xlim(0.0, x_right)
            ax.tick_params(labelsize=11)
            verdict = (text["kink_verdict"] if e_deg >= threshold else text["no_verdict"]) % threshold
            if rate_from is not None and rate_from != min(("front", "back"), key=numbers.get):
                # A column drawn at the larger rate shows what is not used.
                # 大きいほうの回転率で描いた列は、使わないものを示す。
                verdict = text["unused_verdict"]
            values = text["values"] % (t_deg, e_deg) + verdict
            ax.set_title("%s\n%s" % (col_note, values), fontsize=12.5)
            ax.set_xlabel(text["xlabel"], fontsize=12)
            ax.set_ylabel(text["ylabel"], fontsize=12)
        # One legend for both rows, and the meaning of T and E, below the figure.
        # 上下段に共通の凡例と、T と E の意味を図の下に置く。
        handles = [Patch(color=_FIBER_COLOUR, label=text["fiber"]),
                   Patch(color=_WINDOW_COLOUR, label=text["window"]),
                   Line2D([], [], color=_FRONT_COLOUR, lw=0, marker="|", mew=2.6, ms=14,
                          label=text["ends"]),
                   Line2D([], [], color=_BACK_COLOUR, lw=0, marker="|", mew=2.6, ms=14,
                          label=text["back_bar"]),
                   Patch(facecolor="white", hatch=_FLANK_HATCH, edgecolor=_HATCH_COLOUR,
                         label=text["flank"]),
                   Line2D([], [], color="black", lw=2.6, label=text["line"]),
                   Line2D([], [], color="black", lw=0, marker=">", ms=9, label=text["sdir"]),
                   Line2D([], [], color=_KINK_COLOUR, lw=0, marker="x", mew=3, ms=11,
                          label=text["kink"]),
                   Line2D([], [], color=_FRONT_COLOUR, lw=3.0, ls=_TANGENT_STYLE,
                          label=text["front"]),
                   Line2D([], [], color=_BACK_COLOUR, lw=3.0, ls=_TANGENT_STYLE,
                          label=text["back"]),
                   Line2D([], [], color="black", lw=1.8, ls=_GHOST_STYLE, label=text["ghost"]),
                   Line2D([], [], color="black", lw=2.0, ls=_END_STYLE, label=text["end"]),
                   Line2D([], [], color=_T_COLOUR, lw=2.4, label=text["tarc"]),
                   Line2D([], [], color=_E_COLOUR, lw=2.4, label=text["earc"])]
        # The legend sits below the graphs and the bottom text below the
        # legend, growing downward, so a longer text never pushes the legend
        # into the graphs; the saved figure is cropped to what is drawn.
        # 凡例はグラフの下に、説明文は凡例の下に置き、説明文は下へ伸ばす。説明文が
        # 長くても凡例がグラフに食い込まない。保存する図は描いた範囲に切り詰める。
        key = text["key"] + "\n" + text["code"]
        fig.legend(handles=handles, loc="lower center", bbox_to_anchor=(0.5, 0.075), ncol=2,
                   fontsize=12, frameon=False)
        fig.text(0.5, 0.062, key % threshold, ha="center", va="top", fontsize=12)
        fig.savefig(path, dpi=75, bbox_inches="tight", pad_inches=0.05)
        plt.close(fig)


_ARMS_TEXT = {
    "en": dict(bends=("bend 1", "bend 2"),
               title="corner drawn: 135 deg   stored angle of bend 1: %.0f deg   "
                     "with the uncut right arm: %.0f deg",
               note="grey: centerline   blue: left arm   orange: right arm, cut "
                    "short before bend 2   dotted orange: the right arm without the cut"),
    "ja": dict(bends=("折れ 1", "折れ 2"),
               title="描いた角：135°　折れ 1 で保存する角度：%.0f°　"
                     "右の腕を打ち切らなければ：%.0f°",
               note="灰色：中心線　青：左の腕　橙：右の腕（折れ 2 の手前で打ち切る）　"
                    "橙の点線：打ち切らない場合の右の腕"),
}


def _draw_arms(path, width, lang="en"):
    """
    Draw the arms of the first bend of a jog, cut short at the second bend.
    段差をつくる 2 つの折れのうち 1 つ目の腕を、2 つ目の折れの手前で打ち切って描く。

    Notes
    -----
    The arm intervals follow the formula of `_arm_interior_angle`, and the
    angle read from them is checked against the angle `KinkDetector.judge_line`
    stores.
    腕の区間は `_arm_interior_angle` の式に従い、そこから読んだ角度を
    `KinkDetector.judge_line` が保存する角度と照合する。
    """
    x, y = _polyline([0, 45, 0], [6 * width, 1.375 * width, 6 * width])
    _, s, length, sm, heading = kd._heading_profile(x, y, width)
    p, _, excess, _ = _excess_curve(sm, heading, length, width)
    positions, judged = _judged_positions(x, y, width, p, excess)
    p1, p2 = sorted(positions)[:2]
    gap = kd._ARM_GAP_WIDTHS * width
    arm = kd._ARM_LENGTH_WIDTHS * width
    left = (max(float(sm[0]), p1 - gap - arm), p1 - gap)
    right = (p1 + gap, min(float(sm[-1]), p1 + gap + arm, p2 - gap))
    uncut = (p1 + gap, min(float(sm[-1]), p1 + gap + arm))

    def mean_heading(lo, hi):
        return float(np.mean(np.interp(np.linspace(lo, hi, 16), sm, heading)))

    def angle(r):
        return np.degrees(max(np.pi - abs(mean_heading(*r) - mean_heading(*left)), 0.0))

    stored = np.degrees(judged.kink_angles[0])
    if abs(angle(right) - stored) > 1e-6:
        raise RuntimeError("figure no longer matches _arm_interior_angle")

    def xy(lo, hi):
        t = np.linspace(lo, hi, 50)
        return np.interp(t, s, x), np.interp(t, s, y)

    text = _ARMS_TEXT[lang]
    with plt.rc_context(_font_context(lang)):
        fig, ax = plt.subplots(figsize=(7.5, 3.2))
        ax.plot(x, y, color="#bbbbbb", lw=6, solid_capstyle="round")
        ax.plot(*xy(*uncut), color="#e6550d", lw=2.0, ls=":")
        ax.plot(*xy(*left), color="#3182bd", lw=3.0)
        ax.plot(*xy(*right), color="#e6550d", lw=3.0)
        for q, name in zip((p1, p2), text["bends"]):
            qx, qy = np.interp(q, s, x), np.interp(q, s, y)
            ax.plot(qx, qy, "o", color="black", ms=5)
            ax.text(qx + 1.5, qy - 1.5, name, ha="left", va="bottom", fontsize=8)
        ax.set_aspect("equal")
        ax.set_xlim(p1 - 2.5 * width, p1 + 3.0 * width)
        ax.set_ylim(-0.6 * width, 1.3 * width)
        ax.invert_yaxis()
        ax.axis("off")
        ax.set_title(text["title"] % (stored, angle(uncut)), fontsize=9)
        fig.text(0.5, 0.02, text["note"], ha="center", va="top", fontsize=8)
        fig.savefig(path, dpi=150, bbox_inches="tight", pad_inches=0.05)
        plt.close(fig)


# Meiryo first: Yu Gothic sets the degree sign with a full-width gap after it.
# Meiryo を先にする。Yu Gothic は度記号の後ろに全角幅の空きを入れる。
_JAPANESE_FONTS = ("Meiryo", "Yu Gothic", "MS Gothic", "Noto Sans CJK JP", "IPAexGothic")

# The fiber of the real-scan kink figure: a bundled scan and a point next to the
# corner on it.
# 実データのキンクの図に使う繊維。同梱スキャンと、その繊維の角のそばの点。
REAL_FIBER_SCAN = "tunicate"
REAL_FIBER_CORNER_XY = (49.0, 788.0)

_REAL_TEXT = {
    "en": dict(
        a="a  Calibrated height and the fiber's centerline\ncalibrated_image; Fiber.xtrack, Fiber.ytrack",
        b="b  Around the kink: the window and the flanks on the centerline\n"
          "c = _CORE_WIDTHS × W, f = _FLANK_WIDTHS × W",
        c="c  Heading θ(s) along the centerline\n_heading_profile → heading",
        d="d  Turning T and excess E at every position p along the centerline\n"
          "KinkDetector.judge_line: excess_profile → |core| (T), excess (E)",
        line="centerline", window="window (p ± c)", flank="flanks (length f)",
        width="W", kink="kink\nE = %.0f°", kink_short="kink", zoom="b",
        heading="heading θ(s)", expected="flank rate continued",
        t_curve="|T(p)|", e_curve="E(p)", threshold="threshold %.0f° = 180° − kinkangle_deg",
        unjudged="not judged (within 1.5W of an end: END_MARGIN_WIDTHS)",
        xlabel="position along the centerline s (px)", ylabel="heading (°)",
        ylabel_c="turning (°)", t_label="T = %.0f°", e_label="E = %.0f°"),
    "ja": dict(
        a="a  補正後の高さ像と、この繊維の中心線\ncalibrated_image、Fiber.xtrack・Fiber.ytrack",
        b="b  キンクのまわり：中心線上の折れの区間と前後の区間\n"
          "c = _CORE_WIDTHS × W、f = _FLANK_WIDTHS × W",
        c="c  中心線に沿った向き θ(s)\n_heading_profile → heading",
        d="d  中心線上の各位置 p での回転 T と超過回転 E\n"
          "KinkDetector.judge_line：excess_profile → |core|（T）、excess（E）",
        line="中心線", window="折れの区間（p ± c）", flank="前後の区間（長さ f）",
        width="W", kink="キンク\nE = %.0f°", kink_short="キンク", zoom="b",
        heading="向き θ(s)", expected="前後の区間の回転率を延ばした線",
        t_curve="|T(p)|", e_curve="E(p)", threshold="しきい値 %.0f° ＝ 180° − kinkangle_deg",
        unjudged="判定しない範囲（端から 1.5W 以内：END_MARGIN_WIDTHS）",
        xlabel="中心線に沿った位置 s（画素）", ylabel="向き（°）",
        ylabel_c="回転（°）", t_label="T = %.0f°", e_label="E = %.0f°"),
}


def _real_fiber(scan, point):
    """
    Trace a bundled scan and return its calibrated image and the fiber line through a point.
    同梱スキャンを追跡し、補正後の画像と、ある点を通る繊維の線を返す。

    Notes
    -----
    The scan is analyzed with the default `ProcParams` into the kink reference's
    cache (`bundle_cache`), and the fiber is the one whose centerline passes
    within 2 px of `point`, so the figure does not depend on the order the
    fibers are listed in.
    スキャンは既定の `ProcParams` で解析し、キンク基準と同じキャッシュ
    （`bundle_cache`）に置く。繊維は中心線が `point` から 2 px 以内を通るものとし、
    繊維の並び順に図が左右されないようにする。
    """
    # Imported here: they pull in the whole pipeline, which the synthetic
    # figures do not need.
    # ここで読み込む。パイプライン全体を読み込むが、合成の図には要らない。
    from pathlib import Path

    import bundle_cache
    import kink_reference_score as krs
    from afm_nanofiber_analyzer.pipeline import ProcParams

    cache = str(bundle_cache.cache_root(Path(PROJECT_ROOT) / ".tmp" / "kink_reference_cache"))
    image, fibers = krs.prepare_scan(scan, cache, ProcParams())
    cx, cy = point
    for fiber in fibers:
        x = np.asarray(fiber.xtrack, float) + float(fiber.data[0])
        y = np.asarray(fiber.ytrack, float) + float(fiber.data[1])
        if np.hypot(x - cx, y - cy).min() <= 2.0:
            return image.calibrated_image, x, y, float(fiber.width_px)
    raise RuntimeError("no fiber passes %s of %s any more; choose the fiber again"
                       % (point, scan))


def _draw_real_fiber(path, lang):
    """
    Draw the kink rule applied to one fiber of a bundled scan.
    同梱スキャンの繊維 1 本にキンク規則を当てはめた様子を描く。

    Notes
    -----
    The window, flanks, T and E are recomputed with `_excess_curve`, and the
    kink drawn is the one `KinkDetector.judge_line` finds next to
    `REAL_FIBER_CORNER_XY`; the figure fails to build when that kink is no
    longer found.
    折れの区間・前後の区間・T・E は `_excess_curve` で計算し直し、描くキンクは
    `KinkDetector.judge_line` が `REAL_FIBER_CORNER_XY` のそばに見つけるものとする。
    そのキンクが見つからなくなれば図は作れない。
    """
    import matplotlib.patheffects as pe
    from matplotlib import font_manager

    text = _REAL_TEXT[lang]
    family = None
    if lang == "ja":
        available = {f.name for f in font_manager.fontManager.ttflist}
        family = next((name for name in _JAPANESE_FONTS if name in available), None)
        if family is None:
            raise RuntimeError("no Japanese font found for the Japanese figure")
    cal, x, y, width = _real_fiber(REAL_FIBER_SCAN, REAL_FIBER_CORNER_XY)
    c = kd._CORE_WIDTHS * width
    f = kd._FLANK_WIDTHS * width
    margin = kd.END_MARGIN_WIDTHS * width
    _, s, length, sm, heading = kd._heading_profile(x, y, width)
    p, core, excess, background = _excess_curve(sm, heading, length, width)
    positions, judged = _judged_positions(x, y, width, p, excess)
    cx, cy = REAL_FIBER_CORNER_XY
    near = [q for q in positions
            if np.hypot(np.interp(q, s, x) - cx, np.interp(q, s, y) - cy) <= width]
    if len(near) != 1:
        raise RuntimeError("figure no longer matches KinkDetector.judge_line")
    p0 = near[0]
    # The text says this is the fiber's only kink.
    # 本文は、これがこの繊維の唯一のキンクだと述べる。
    if len(positions) != 1:
        raise RuntimeError("the text on the real-fiber figure no longer matches the fiber")
    kx, ky = float(np.interp(p0, s, x)), float(np.interp(p0, s, y))
    i0 = int(np.argmin(np.abs(p - p0)))
    threshold = 180.0 - float(np.degrees(kd.KinkDetector().threshold_angle_from_decomposed_indices))
    outline = [pe.withStroke(linewidth=4, foreground="white")]

    def stretch(lo, hi):
        u = np.linspace(max(lo, 0.0), min(hi, length), 60)
        return np.interp(u, s, x), np.interp(u, s, y)

    # The text says nothing is subtracted at this kink because its left flank
    # turns the other way; check that it still does.
    # 本文は、左の前後の区間が逆向きに回るためこのキンクでは何も差し引かないと述べる。
    # それが今も成り立つことを確かめる。
    left = np.interp(p0 - c, sm, heading) - np.interp(p0 - c - f, sm, heading)
    if background[i0] != 0.0 or np.sign(left) == np.sign(core[i0]):
        raise RuntimeError("the text on the real-fiber figure no longer matches the fiber")

    context = {"font.family": family} if family else {}
    with plt.rc_context(context):
        fig = plt.figure(figsize=(13.5, 14.0))
        grid = fig.add_gridspec(3, 2, height_ratios=(1.25, 0.9, 0.9))
        half = c + f + 1.5 * width

        def show(ax, x0, x1, y0, y1):
            x0, x1 = int(max(0, x0)), int(min(cal.shape[1], x1))
            y0, y1 = int(max(0, y0)), int(min(cal.shape[0], y1))
            crop = cal[y0:y1, x0:x1]
            ax.imshow(crop, cmap="gray", interpolation="nearest",
                      extent=(x0 - 0.5, x1 - 0.5, y1 - 0.5, y0 - 0.5),
                      vmin=np.percentile(crop, 1), vmax=np.percentile(crop, 99.5))
            ax.set_xlim(x0 - 0.5, x1 - 0.5)
            ax.set_ylim(y1 - 0.5, y0 - 0.5)
            ax.set_xticks([])
            ax.set_yticks([])

        ax = fig.add_subplot(grid[0, 0])
        pad = 3.0 * width
        show(ax, x.min() - pad, x.max() + pad, y.min() - pad, y.max() + pad)
        ax.plot(x, y, color="#00c8ff", lw=1.6, label=text["line"])
        ax.plot(kx, ky, "o", mfc="none", mec="#d7191c", mew=2.5, ms=18)
        ax.add_patch(plt.Rectangle((kx - half, ky - half), 2 * half, 2 * half, fill=False,
                                   ec="#ffd400", lw=2, ls="--"))
        ax.text(kx, ky + half + 2, text["zoom"], color="#7a5c00", fontsize=13,
                fontweight="bold", ha="center", va="top", path_effects=outline)
        ax.legend(fontsize=11, loc="upper right", framealpha=0.9)
        ax.set_title(text["a"], fontsize=13)

        ax = fig.add_subplot(grid[0, 1])
        show(ax, kx - half, kx + half, ky - half, ky + half)
        for lo, hi in ((p0 - c - f, p0 - c), (p0 + c, p0 + c + f)):
            ax.plot(*stretch(lo, hi), color="#3182bd", lw=14, alpha=0.8, solid_capstyle="butt")
        ax.plot(*stretch(p0 - c, p0 + c), color="#6cbf4a", lw=14, alpha=0.85,
                solid_capstyle="butt")
        ax.plot([], [], color="#3182bd", lw=8, label=text["flank"])
        ax.plot([], [], color="#6cbf4a", lw=8, label=text["window"])
        ax.plot(x, y, color="#00c8ff", lw=2, label=text["line"])
        # W drawn across the fiber just beyond the flank on the longer side.
        # W は長い側の前後の区間のすぐ先で、繊維を横切る向きに描く。
        pw = p0 + c + f + 0.75 * width if length - p0 > p0 else p0 - c - f - 0.75 * width
        hw = np.interp(pw, sm, heading)
        wx, wy = np.interp(pw, s, x), np.interp(pw, s, y)
        nx, ny = -np.sin(hw), np.cos(hw)
        ax.plot([wx - nx * width / 2, wx + nx * width / 2],
                [wy - ny * width / 2, wy + ny * width / 2], color="#ffd400", lw=5,
                solid_capstyle="butt")
        ax.text(wx + nx * (width / 2 + 2.5), wy + ny * (width / 2 + 2.5), text["width"],
                color="#7a5c00", fontsize=14, fontweight="bold", ha="center", va="center",
                path_effects=outline)
        ax.plot(kx, ky, "o", mfc="none", mec="#d7191c", mew=3, ms=30)
        ax.text(kx, ky + 0.6 * half, text["kink"] % np.degrees(excess[i0]), color="#d7191c",
                fontsize=14, fontweight="bold", ha="center", va="top", path_effects=outline)
        ax.legend(fontsize=11, loc="upper left", framealpha=0.9)
        ax.set_title(text["b"], fontsize=13)

        deg = np.degrees(heading)
        ax = fig.add_subplot(grid[1, :])
        for lo, hi in ((0.0, margin), (length - margin, length)):
            ax.axvspan(lo, hi, color="0.88", lw=0)
        ax.axvspan(p0 - c - f, p0 - c, color="#9ecae1", alpha=0.45, lw=0, label=text["flank"])
        ax.axvspan(p0 + c, p0 + c + f, color="#9ecae1", alpha=0.45, lw=0)
        ax.axvspan(p0 - c, p0 + c, color="#b5dd8f", alpha=0.8, lw=0, label=text["window"])
        ax.plot(sm, deg, color="black", lw=2.0, label=text["heading"])
        th_l = float(np.interp(p0 - c, sm, deg))
        th_r = float(np.interp(p0 + c, sm, deg))
        sense = np.sign(core[i0])
        ext = th_l + sense * np.degrees(background[i0]) * 2 * c
        ax.plot([p0 - c, p0 + c], [th_l, ext], "--", color="#3182bd", lw=2,
                label=text["expected"])
        # T on the left of the window and E on the right, so their labels
        # never overlap when nothing is subtracted.
        # T は折れの区間の左、E は右に描き、何も差し引かないときもラベルが重ならないようにする。
        xb = p0 - c - f - 1.5
        ax.annotate("", xy=(xb, th_r), xytext=(xb, th_l),
                    arrowprops=dict(arrowstyle="<->", color=_T_COLOUR, lw=2))
        ax.plot([xb, p0 - c], [th_l, th_l], ":", color=_T_COLOUR, lw=1.2)
        ax.plot([xb, p0 + c], [th_r, th_r], ":", color=_T_COLOUR, lw=1.2)
        ax.text(xb - 1.5, (th_l + th_r) / 2, text["t_label"] % np.degrees(abs(core[i0])),
                color=_T_COLOUR, fontsize=13, fontweight="bold", ha="right", va="center",
                path_effects=outline)
        xe = p0 + c + f + 1.5
        ax.annotate("", xy=(xe, th_r), xytext=(xe, ext),
                    arrowprops=dict(arrowstyle="<->", color=_E_COLOUR, lw=2))
        ax.plot([p0 + c, xe], [ext, ext], ":", color=_E_COLOUR, lw=1.2)
        ax.plot([p0 + c, xe], [th_r, th_r], ":", color=_E_COLOUR, lw=1.2)
        ax.text(xe + 1.5, (ext + th_r) / 2, text["e_label"] % np.degrees(excess[i0]),
                color=_E_COLOUR, fontsize=13, fontweight="bold", va="center",
                path_effects=outline)
        ax.set_xlim(0, length)
        ax.set_xlabel(text["xlabel"], fontsize=12)
        ax.set_ylabel(text["ylabel"], fontsize=12)
        ax.legend(fontsize=10, loc="best", framealpha=0.9)
        ax.set_title(text["c"], fontsize=13)

        ax = fig.add_subplot(grid[2, :])
        for k, (lo, hi) in enumerate(((0.0, margin), (length - margin, length))):
            ax.axvspan(lo, hi, color="0.88", lw=0, label=text["unjudged"] if k == 0 else None)
        ax.plot(p, np.degrees(np.abs(core)), color=_T_COLOUR, lw=1.8, label=text["t_curve"])
        ax.plot(p, np.degrees(excess), color=_E_COLOUR, lw=2.4, label=text["e_curve"])
        ax.axhline(threshold, color="0.3", ls=":", lw=1.8)
        ax.text(length - 1, threshold - 1.5, text["threshold"] % threshold,
                ha="right", va="top", fontsize=12, color="0.25")
        for q in positions:
            j = int(np.argmin(np.abs(p - q)))
            ax.plot(q, np.degrees(excess[j]), "o", mfc="none", mec="#d7191c", mew=2.5, ms=14)
            ax.text(q + 2.5, np.degrees(excess[j]), text["kink_short"], color="#d7191c",
                    fontsize=13, fontweight="bold", va="center", path_effects=outline)
        ax.set_xlim(0, length)
        ax.set_ylim(bottom=min(0.0, float(np.degrees(excess).min())) - 2)
        ax.set_xlabel(text["xlabel"], fontsize=12)
        ax.set_ylabel(text["ylabel_c"], fontsize=12)
        ax.legend(fontsize=11, loc="upper left", framealpha=0.9)
        ax.set_title(text["d"], fontsize=13)

        fig.tight_layout()
        fig.savefig(path, dpi=90, bbox_inches="tight", pad_inches=0.05)
        plt.close(fig)
    return judged


_POINT_TEXT = {
    "en": dict(
        a="a  The centerline's points around the corner\nFiber.xtrack, Fiber.ytrack",
        b="b  Angle at each point, and the turning across the window\n"
          "|T(p)|: |core| of KinkDetector.judge_line; the angle at each point is not used there",
        points="centerline points", pair="segments to the neighbours",
        window="window (p ± c)", neigh="angle between the segments to the neighbours",
        turn="|T(p)| across the window", threshold="threshold %.0f° = 180° − kinkangle_deg",
        neigh_max="largest: %.0f°", xlabel="position along the centerline s (px)",
        ylabel="angle (°)"),
    "ja": dict(
        a="a  角のまわりの中心線の点\nFiber.xtrack、Fiber.ytrack",
        b="b  各点での角度と、折れの区間での回転\n"
          "|T(p)|：KinkDetector.judge_line の |core|。各点での角度はそこでは使わない",
        points="中心線の点", pair="隣の点との線分",
        window="折れの区間（p ± c）", neigh="隣の点との線分がなす角度",
        turn="折れの区間での回転 |T(p)|", threshold="しきい値 %.0f° ＝ 180° − kinkangle_deg",
        neigh_max="最大 %.0f°", xlabel="中心線に沿った位置 s（画素）",
        ylabel="角度（°）"),
}


def _draw_point_angles(path, lang):
    """
    Draw the angle at each point of a real centerline beside the turning across the window.
    実在の中心線の各点での角度を、折れの区間での回転と並べて描く。

    Notes
    -----
    The fiber is the one of `_draw_real_fiber`. The text says that along this
    fiber the angle between the segments to the neighbouring points stays below
    the threshold, at the corner as well, while the turning across the window
    at the corner reaches it; the figure fails to build when either no longer
    holds.
    繊維は `_draw_real_fiber` と同じもの。本文は、この繊維では隣の点との線分が
    なす角度が角でもしきい値に届かず、角での折れの区間の回転はしきい値に届くと
    述べる。どちらかが成り立たなくなれば図は作れない。
    """
    import matplotlib.patheffects as pe
    from matplotlib import font_manager

    text = _POINT_TEXT[lang]
    family = None
    if lang == "ja":
        available = {f.name for f in font_manager.fontManager.ttflist}
        family = next((name for name in _JAPANESE_FONTS if name in available), None)
        if family is None:
            raise RuntimeError("no Japanese font found for the Japanese figure")
    cal, x, y, width = _real_fiber(REAL_FIBER_SCAN, REAL_FIBER_CORNER_XY)
    c = kd._CORE_WIDTHS * width
    margin = kd.END_MARGIN_WIDTHS * width
    _, s, length, sm, heading = kd._heading_profile(x, y, width)
    p, core, excess, _ = _excess_curve(sm, heading, length, width)
    positions, _ = _judged_positions(x, y, width, p, excess)
    threshold = 180.0 - float(np.degrees(kd.KinkDetector().threshold_angle_from_decomposed_indices))

    # Angle between the segments from each centerline point to its two
    # neighbours, at the arc length of that point.
    # 中心線の各点から両隣の点への線分がなす角度を、その点の弧長に置く。
    arc = np.concatenate([[0.0], np.cumsum(np.hypot(np.diff(x), np.diff(y)))])
    step = np.arctan2(np.diff(y), np.diff(x))
    neigh = np.degrees(np.abs((np.diff(step) + np.pi) % (2.0 * np.pi) - np.pi))
    neigh_s = arc[1:-1]
    judged = (neigh_s >= margin) & (neigh_s <= length - margin)
    cx, cy = REAL_FIBER_CORNER_XY
    near = [q for q in positions
            if np.hypot(np.interp(q, arc, x) - cx, np.interp(q, arc, y) - cy) <= width]
    if len(near) != 1:
        raise RuntimeError("figure no longer matches KinkDetector.judge_line")
    p0 = near[0]
    i0 = int(np.argmin(np.abs(p - p0)))
    if neigh[judged].max() >= threshold or np.degrees(abs(core[i0])) < threshold:
        raise RuntimeError("the text on the point-angle figure no longer matches the fiber")
    around = judged & (np.abs(neigh_s - p0) <= width)
    k0 = int(np.flatnonzero(around)[np.argmax(neigh[around])]) + 1
    outline = [pe.withStroke(linewidth=4, foreground="white")]

    context = {"font.family": family} if family else {}
    with plt.rc_context(context):
        fig, axs = plt.subplots(1, 2, figsize=(14.0, 5.8),
                                gridspec_kw=dict(width_ratios=(1.0, 1.7)))
        ax = axs[0]
        kx, ky = float(np.interp(p0, arc, x)), float(np.interp(p0, arc, y))
        half = 2.0 * width
        x0, x1 = int(max(0, kx - half)), int(min(cal.shape[1], kx + half))
        y0, y1 = int(max(0, ky - half)), int(min(cal.shape[0], ky + half))
        crop = cal[y0:y1, x0:x1]
        ax.imshow(crop, cmap="gray", interpolation="nearest",
                  extent=(x0 - 0.5, x1 - 0.5, y1 - 0.5, y0 - 0.5),
                  vmin=np.percentile(crop, 1), vmax=np.percentile(crop, 99.5))
        u = np.linspace(p0 - c, p0 + c, 60)
        # Green is the window, purple its turning T (the colour of T in every
        # kink figure), blue the segments to the neighbours and their angle; no
        # warm colour is drawn over another.
        # 緑は折れの区間、紫はその回転 T（どのキンクの図でも T の色）、青は隣の点との
        # 線分とその角度。暖色の上に暖色を重ねない。
        ax.plot(np.interp(u, arc, x), np.interp(u, arc, y), color="#6cbf4a", lw=16, alpha=0.8,
                solid_capstyle="butt", label=text["window"])
        ax.plot(x, y, "-o", color="#ffd400", lw=1.2, ms=4, label=text["points"])
        ax.plot(x[k0 - 1:k0 + 2], y[k0 - 1:k0 + 2], "-o", color="#1f5fbf", lw=3.5, ms=8,
                label=text["pair"])
        ax.set_xlim(x0 - 0.5, x1 - 0.5)
        ax.set_ylim(y1 - 0.5, y0 - 0.5)
        ax.set_xticks([])
        ax.set_yticks([])
        ax.legend(fontsize=10, loc="lower right", framealpha=0.9)
        ax.set_title(text["a"], fontsize=13)

        ax = axs[1]
        for lo, hi in ((0.0, margin), (length - margin, length)):
            ax.axvspan(lo, hi, color="0.88", lw=0)
        ax.axvspan(p0 - c, p0 + c, color="#b5dd8f", alpha=0.6, lw=0)
        ax.plot(neigh_s, neigh, "-o", color="#1f5fbf", lw=1.2, ms=3, label=text["neigh"])
        ax.plot(p, np.degrees(np.abs(core)), color=_T_COLOUR, lw=2.6, label=text["turn"])
        ax.axhline(threshold, color="0.3", ls=":", lw=1.8)
        ax.text(margin + 1, threshold + 1.0, text["threshold"] % threshold, ha="left",
                va="bottom", fontsize=12, color="0.25")
        ax.annotate(text["neigh_max"] % neigh[k0 - 1], xy=(neigh_s[k0 - 1], neigh[k0 - 1]),
                    xytext=(neigh_s[k0 - 1] - 4.0 * width, neigh[k0 - 1] + 8.0),
                    color="#1f5fbf", fontsize=12, fontweight="bold", path_effects=outline,
                    arrowprops=dict(arrowstyle="->", color="#1f5fbf", lw=1.5))
        ax.set_xlim(0, length)
        ax.set_ylim(bottom=0)
        ax.set_xlabel(text["xlabel"], fontsize=12)
        ax.set_ylabel(text["ylabel"], fontsize=12)
        ax.legend(fontsize=10, loc="upper left", framealpha=0.9)
        ax.set_title(text["b"], fontsize=13)
        fig.tight_layout()
        fig.savefig(path, dpi=90, bbox_inches="tight", pad_inches=0.05)
        plt.close(fig)


def _font_context(lang):
    """
    Matplotlib settings that give a Japanese figure a Japanese font.
    日本語の図に日本語フォントを与える Matplotlib の設定。
    """
    if lang != "ja":
        return {}
    from matplotlib import font_manager
    available = {f.name for f in font_manager.fontManager.ttflist}
    family = next((name for name in _JAPANESE_FONTS if name in available), None)
    if family is None:
        raise RuntimeError("no Japanese font found for the Japanese figure")
    return {"font.family": family}


def _polyline_rule_track():
    """
    Trace a synthetic skeleton and judge it by the polyline rule.
    合成のスケルトンをたどり、折れ線規則で判定する。

    The skeleton is thinned from a band drawn along a hand-made path: a short
    hook at one end, a straight run, an arc of radius 18 px, a straight run, a
    corner and a straight run. It is traced with the `imp_tools` steps that
    precede the rule and judged by `KinkDetector.kinks_and_decomposed_from_track`
    with the detector's default thresholds.
    スケルトンは、手で決めた経路に沿った帯を細線化して作る。経路は、一方の端の
    短い折れ返し、直線、半径 18 px の円弧、直線、角、直線である。規則の前に
    行う `imp_tools` の手順でたどり、検出器の既定のしきい値で
    `KinkDetector.kinks_and_decomposed_from_track` が判定する。

    Returns
    -------
    dict
        ``x`` / ``y`` (the track), ``kinks`` and ``decomposed`` (indices into
        the track), ``detector``, and ``arc`` (points of the arc, used to check
        that a vertex lies on it).
        ``x`` / ``y``（トラック）、``kinks`` と ``decomposed``（トラックの
        インデックス）、``detector``、``arc``（円弧の点。頂点が円弧の上に
        あることの確認に使う）。
    """
    corner = np.array([6.0, 66.0])
    p1 = np.array([56.0, 57.0])
    h0 = np.deg2rad(-75.0)
    p2 = p1 + 30.0 * np.array([np.cos(h0), np.sin(h0)])
    h1 = np.deg2rad(-5.0)
    hs = np.linspace(h0, h1, 300)
    step = 18.0 * (h1 - h0) / (hs.size - 1)
    arc = p2 + np.cumsum(step * np.stack([np.cos(hs), np.sin(hs)], axis=1), axis=0)
    tail_end = arc[-1] + 26.0 * np.array([np.cos(h1), np.sin(h1)])
    h2 = h1 + np.deg2rad(60.0)
    hook_end = tail_end + 6.0 * np.array([np.cos(h2), np.sin(h2)])
    path = np.concatenate([np.linspace(corner, p1, 300), np.linspace(p1, p2, 200), arc,
                           np.linspace(arc[-1], tail_end, 150),
                           np.linspace(tail_end, hook_end, 80)])
    yy, xx = np.mgrid[0:80, 0:124]
    d2 = (xx[..., None] - path[:, 0]) ** 2 + (yy[..., None] - path[:, 1]) ** 2
    skeleton = thin(d2.min(axis=2) < 2.3 ** 2).astype(np.uint8)
    traceable = imp_tools.remove_Lcorner(imp_tools.remove_bp(skeleton))
    if cv2.connectedComponents(traceable)[0] != 2:
        raise RuntimeError("the polyline figure's skeleton is no longer one line")
    x, y = imp_tools.tracking(traceable)
    detector = kd.KinkDetector()
    kinks, _, decomposed = detector.kinks_and_decomposed_from_track(x, y)
    return dict(x=np.asarray(x, float), y=np.asarray(y, float), kinks=kinks,
                decomposed=decomposed, detector=detector, arc=arc)


def _polyline_steps(x, y, distance, decomposed):
    """
    Record each vertex `KinkDetector._binary_decompose_simple` inserts.
    `KinkDetector._binary_decompose_simple` が加える頂点を 1 つずつ記録する。

    Notes
    -----
    The function returns only the final vertices, so its loop is repeated here
    with the steps kept, and the result is checked against the vertices the
    function returned, so the figure cannot drift from the code.
    関数は最終的な頂点しか返さないため、ここで同じループを手順を残して繰り返し、
    結果を関数が返した頂点と照合して、図がコードからずれないようにする。

    Returns
    -------
    tuple
        ``(steps, final)``: for each insertion the vertices before it, the
        chord tested and the farthest point with its distance; and for the
        final polyline each chord with its farthest point and distance.
        ``(steps, final)``。各挿入について、その前の頂点、調べた弦、いちばん遠い
        点とその距離。最終の折れ線について、各弦といちばん遠い点とその距離。
    """
    vertices = [0, x.size - 1]
    steps = []
    while True:
        chords = []
        inserted = False
        for n, (i, j) in enumerate(zip(vertices[:-1], vertices[1:])):
            if j - i < 2:
                continue
            ab = np.array([x[j] - x[i], y[j] - y[i]])
            length = float(np.hypot(*ab))
            if length == 0.0:
                continue
            dist = np.abs(ab[0] * (y[i + 1:j] - y[i]) - ab[1] * (x[i + 1:j] - x[i])) / length
            k = int(dist.argmax())
            if dist[k] == 0:
                continue
            if dist[k] >= distance:
                steps.append(dict(before=list(vertices), chord=(i, j), far=k + i + 1,
                                  distance=float(dist[k])))
                vertices = vertices[:n + 1] + [k + i + 1] + vertices[n + 1:]
                inserted = True
                break
            chords.append((i, j, k + i + 1, float(dist[k])))
        if not inserted:
            break
    if not np.array_equal(np.array(sorted(vertices)), decomposed):
        raise RuntimeError("figure no longer matches KinkDetector._binary_decompose_simple")
    return steps, chords


_POLYLINE_TEXT = {
    "en": dict(
        step="Step %d: the pixel farthest from the thick chord (indices %d–%d) lies %.1f px away;\n"
             "that is %g px or more, so index %d becomes a vertex",
        done="Done: on every chord the farthest pixel lies less than %g px away;\n"
             "%d vertices (indices %s)",
        index="index %d", far="max %.1f px",
        steps_key="grey: skeleton track   blue: polyline and its vertices   "
                  "orange: the farthest pixel of a chord and its distance to the chord",
        angles_title="At each interior vertex: the interior angle φ between the edges to its "
                     "neighbouring vertices",
        vertex="index %d:  φ = %.0f°\n180° − φ = %.0f°,  2d/A = %.0f°",
        kink="→ kink", by_angle="→ not a kink: φ > %g°",
        by_error="→ not a kink: 180° − φ ≤ 2d/A",
        end=" (end; no angle is measured)",
        angles_key="A kink needs both φ ≤ %g° (kinkangle_deg) and 180° − φ > 2d/A.  Red: kink\n"
                   "d = %g px (kink_decompose_px);  A: the shorter of the two edges at the "
                   "vertex"),
    "ja": dict(
        step="手順 %d：太い弦（番号 %d–%d）からいちばん遠い画素は %.1f px\n"
             "%g px 以上なので、番号 %d を頂点に加える",
        done="終了：どの弦でも、いちばん遠い画素が %g px 未満\n頂点は %d 個（番号 %s）",
        index="番号 %d", far="最大 %.1f px",
        steps_key="灰：スケルトントラック   青：折れ線とその頂点   "
                  "橙：弦からいちばん遠い画素と、弦までの距離",
        angles_title="内側の各頂点で、両隣の頂点へ向かう 2 本の辺のなす内角 φ を測る",
        vertex="番号 %d：φ = %.0f°\n180° − φ = %.0f°、2d/A = %.0f°",
        kink="→ キンク", by_angle="→ キンクでない（φ が %g° より大きい）",
        by_error="→ キンクでない（180° − φ が 2d/A 以下）",
        end="（端。角度は測らない）",
        angles_key="キンクとするのは、φ ≤ %g°（kinkangle_deg）と 180° − φ > 2d/A の両方を満たす頂点。"
                   "赤：キンク\n"
                   "d = %g px（kink_decompose_px）、A：頂点の前後の辺のうち短いほうの長さ"),
}

# One colour, one meaning, in both polyline figures.
# 2 つの折れ線の図で、1 つの色は 1 つの意味だけを持つ。
_TRACK_COLOUR = "#c9c9c9"
_POLY_COLOUR = "#1f5fbf"
_FAR_COLOUR = "#e07b00"
_POLY_KINK_COLOUR = "#d1001f"


def _draw_track_pixels(ax, x, y):
    """
    Draw the track's pixels as grey squares.
    トラックの画素を灰色の正方形で描く。
    """
    image = np.zeros((int(y.max()) + 1, int(x.max()) + 1))
    image[y.astype(int), x.astype(int)] = 1.0
    ax.imshow(np.ma.masked_where(image == 0, image), interpolation="nearest",
              cmap=matplotlib.colors.ListedColormap([_TRACK_COLOUR]), zorder=1)


def _label_track_ends(ax, x, y, label, outline):
    """
    Write ``label % index`` beyond each end of the track, along its direction.
    トラックの両端の先に、トラックの向きに沿って ``label % index`` を書く。
    """
    for i, inner in ((0, min(5, x.size - 1)), (x.size - 1, max(x.size - 6, 0))):
        out = np.array([x[i] - x[inner], y[i] - y[inner]])
        out = out / max(float(np.hypot(*out)), 1e-9)
        t = np.array([x[i], y[i]]) + 3.0 * out
        ax.text(t[0], t[1], label % i, color=_POLY_COLOUR, fontsize=13,
                ha="left" if out[0] > 0.3 else "right" if out[0] < -0.3 else "center",
                va="top" if out[1] > 0.3 else "bottom" if out[1] < -0.3 else "center",
                path_effects=outline, zorder=10)


def _foot(a, b, p):
    """
    Foot of the perpendicular from ``p`` on the line through ``a`` and ``b``.
    ``p`` から ``a`` と ``b`` を通る直線へ下ろした垂線の足。
    """
    t = np.dot(p - a, b - a) / np.dot(b - a, b - a)
    return a + t * (b - a)


def _draw_polyline_steps(path, lang):
    """
    Draw how the polyline rule simplifies a skeleton track, one inserted vertex per panel.
    折れ線規則がスケルトントラックを単純化する様子を、加える頂点 1 つごとに 1 枚で描く。

    Notes
    -----
    The steps come from `_polyline_steps`, which checks them against
    `KinkDetector._binary_decompose_simple`.
    手順は `_polyline_steps` が作り、`KinkDetector._binary_decompose_simple` と照合する。
    """
    import matplotlib.patheffects as pe

    text = _POLYLINE_TEXT[lang]
    rule = _polyline_rule_track()
    x, y = rule["x"], rule["y"]
    d = rule["detector"].threshold_distance
    steps, final = _polyline_steps(x, y, d, rule["decomposed"])
    outline = [pe.withStroke(linewidth=4, foreground="white")]

    with plt.rc_context(_font_context(lang)):
        panels = steps + [None]
        ncol = 2
        nrow = int(np.ceil(len(panels) / ncol))
        fig, axes = plt.subplots(nrow, ncol, figsize=(9.0 * ncol, 6.2 * nrow))
        axes = np.atleast_1d(axes).ravel()
        for ax in axes[len(panels):]:
            ax.axis("off")
        for n, (ax, step) in enumerate(zip(axes, panels)):
            _draw_track_pixels(ax, x, y)
            vertices = step["before"] if step else list(rule["decomposed"])
            ax.plot(x[vertices], y[vertices], "-o", color=_POLY_COLOUR, lw=2.2, ms=9, zorder=4)
            _label_track_ends(ax, x, y, text["index"], outline)
            if step:
                i, j = step["chord"]
                k = step["far"]
                a, b, p = (np.array([x[q], y[q]]) for q in (i, j, k))
                f = _foot(a, b, p)
                ax.plot([a[0], b[0]], [a[1], b[1]], color=_POLY_COLOUR, lw=5.5, zorder=5,
                        solid_capstyle="round")
                ax.plot([p[0], f[0]], [p[1], f[1]], color=_FAR_COLOUR, lw=3.5, zorder=7)
                ax.plot(p[0], p[1], "o", color=_FAR_COLOUR, ms=13, mec="white", mew=1.5,
                        zorder=8)
                away = (p - f) / np.hypot(*(p - f))
                t = p + 5.0 * away
                ax.text(t[0], t[1], (text["index"] % k) + "\n" + "%.1f px" % step["distance"],
                        color=_FAR_COLOUR, fontsize=14, ha="right" if away[0] < 0 else "left",
                        va="center", path_effects=outline, zorder=10)
                ax.set_title(text["step"] % (n + 1, i, j, step["distance"], d, k), fontsize=14)
            else:
                for i, j, k, dist in final:
                    a, b, p = (np.array([x[q], y[q]]) for q in (i, j, k))
                    f = _foot(a, b, p)
                    ax.plot([p[0], f[0]], [p[1], f[1]], color=_FAR_COLOUR, lw=3.5, zorder=7)
                    normal = np.array([-(b - a)[1], (b - a)[0]]) / np.hypot(*(b - a))
                    # Distances right of (or below) each chord, vertex numbers left of it.
                    # 距離は弦の右（または下）に、頂点の番号は左に置く。
                    if normal[0] < 0 or (abs(normal[0]) < 0.35 and normal[1] < 0):
                        normal = -normal
                    t = (a + b) / 2 + 8.0 * normal
                    ax.text(t[0], t[1], text["far"] % dist, color=_FAR_COLOUR, fontsize=14,
                            ha="center", va="center", path_effects=outline, zorder=10)
                for v in vertices[1:-1]:
                    ax.text(x[v] - 2.5, y[v] - 2.5, text["index"] % v, color=_POLY_COLOUR,
                            fontsize=13, ha="right", va="bottom", path_effects=outline,
                            zorder=10)
                ax.set_title(text["done"] % (d, len(vertices),
                                             ", ".join(str(v) for v in vertices)), fontsize=14)
            ax.set_xlim(x.min() - 12, x.max() + 16)
            ax.set_ylim(y.max() + 10, y.min() - 9)
            ax.set_aspect("equal")
            ax.set_xticks([])
            ax.set_yticks([])
        fig.tight_layout(rect=(0, 0.03, 1, 1), h_pad=3.0)
        fig.text(0.5, 0.01, text["steps_key"], ha="center", va="bottom", fontsize=13)
        fig.savefig(path, dpi=75, bbox_inches="tight", pad_inches=0.05)
        plt.close(fig)


def _draw_polyline_angles(path, lang):
    """
    Draw the angle test of the polyline rule at each interior vertex.
    折れ線規則の角度の判定を、内側の各頂点で描く。

    Notes
    -----
    The text says that on this track the arc carries two vertices, one reported
    as a kink and one dropped because its angle is above the threshold, and
    that the vertex of the short hook at the end is dropped by the error
    condition alone; the figure fails to build when any of these no longer
    holds, or when its verdicts differ from
    `KinkDetector.kinks_and_decomposed_from_track`.
    本文は、このトラックで円弧の上に頂点が 2 つでき、1 つはキンクとされ、1 つは
    角度がしきい値より大きいために落ちること、端の短い折れ返しの頂点が誤差の
    条件だけで落ちることを述べる。どれかが成り立たなくなるか、判定が
    `KinkDetector.kinks_and_decomposed_from_track` と食い違えば図は作れない。
    """
    import matplotlib.patheffects as pe

    text = _POLYLINE_TEXT[lang]
    rule = _polyline_rule_track()
    x, y = rule["x"], rule["y"]
    detector = rule["detector"]
    d = detector.threshold_distance
    limit = float(detector.threshold_angle_from_decomposed_indices)
    vertices = rule["decomposed"]
    outline = [pe.withStroke(linewidth=4, foreground="white")]

    judged = []
    for m in range(1, vertices.size - 1):
        a, v, b = vertices[m - 1], vertices[m], vertices[m + 1]
        pv = np.array([x[v], y[v]])
        v1 = np.array([x[a], y[a]]) - pv
        v2 = np.array([x[b], y[b]]) - pv
        n1, n2 = float(np.hypot(*v1)), float(np.hypot(*v2))
        phi = float(np.arccos(np.dot(v1, v2) / (n1 * n2)))
        error = 2.0 * d / min(n1, n2)
        reason = ("kink" if phi <= limit and np.pi - phi > error
                  else "by_angle" if phi > limit else "by_error")
        on_arc = float(np.min(np.hypot(*(rule["arc"] - pv).T))) <= 1.5
        judged.append(dict(v=int(v), pv=pv, v1=v1, v2=v2, n1=n1, n2=n2, phi=phi, error=error,
                           reason=reason, on_arc=on_arc))
    if sorted(j["v"] for j in judged if j["reason"] == "kink") != sorted(rule["kinks"].tolist()):
        raise RuntimeError("figure no longer matches KinkDetector.kinks_and_decomposed_from_track")
    on_arc = sorted(j["reason"] for j in judged if j["on_arc"])
    hook = judged[0] if judged[0]["v"] < judged[-1]["v"] else judged[-1]
    hook_end = min(hook["v"], x.size - 1 - hook["v"])
    if (on_arc != ["by_angle", "kink"]
            or hook["reason"] != "by_error" or hook["phi"] > limit or hook_end > 10):
        raise RuntimeError("the text on the polyline figure no longer matches the track")

    with plt.rc_context(_font_context(lang)):
        fig, (ax, listing) = plt.subplots(1, 2, figsize=(19.0, 8.2),
                                          gridspec_kw=dict(width_ratios=(2.5, 1.0)))
        _draw_track_pixels(ax, x, y)
        ax.plot(x[vertices], y[vertices], "-o", color=_POLY_COLOUR, lw=2.4, ms=10, zorder=4)
        # Each vertex carries only its index; what was measured there is
        # listed beside the drawing, in the same colour.
        # 各頂点には番号だけを書き、そこで測った値は図の横に同じ色で並べる。
        listing.axis("off")
        row = 0.98
        for j in judged:
            colour = _POLY_KINK_COLOUR if j["reason"] == "kink" else _POLY_COLOUR
            t1 = np.arctan2(j["v1"][1], j["v1"][0])
            t2 = np.arctan2(j["v2"][1], j["v2"][0])
            ts = t1 + np.linspace(0.0, (t2 - t1 + np.pi) % (2.0 * np.pi) - np.pi, 60)
            r = min(6.0, 0.45 * min(j["n1"], j["n2"]))
            ax.plot(j["pv"][0] + r * np.cos(ts), j["pv"][1] + r * np.sin(ts), color=colour,
                    lw=3, zorder=7)
            if j["reason"] == "kink":
                ax.plot(*j["pv"], "o", ms=24, mfc="none", mec=_POLY_KINK_COLOUR, mew=3.5,
                        zorder=8)
            verdict = text[j["reason"]] % ((np.degrees(limit),) if j["reason"] == "by_angle"
                                           else ())
            label = (text["vertex"] % (j["v"], np.degrees(j["phi"]), np.degrees(np.pi - j["phi"]),
                                       np.degrees(j["error"])) + "\n" + verdict)
            # The index goes on the outer side of the bend.
            # 番号は折れの外側に置く。
            out = -(j["v1"] / j["n1"] + j["v2"] / j["n2"])
            out = out / np.hypot(*out)
            t = j["pv"] + 4.0 * out
            ax.text(t[0], t[1], text["index"] % j["v"], color=colour, fontsize=15,
                    fontweight="bold", path_effects=outline, zorder=10,
                    ha="left" if out[0] > 0.3 else "right" if out[0] < -0.3 else "center",
                    va="top" if out[1] > 0.3 else "bottom" if out[1] < -0.3 else "center")
            listing.text(0.0, row, label, color=colour, fontsize=15, ha="left", va="top",
                         transform=listing.transAxes)
            row -= 0.25
        _label_track_ends(ax, x, y, text["index"] + text["end"], outline)
        ax.set_xlim(x.min() - 4, x.max() + 26)
        ax.set_ylim(y.max() + 8, y.min() - 7)
        ax.set_aspect("equal")
        ax.set_xticks([])
        ax.set_yticks([])
        fig.suptitle(text["angles_title"], fontsize=16)
        fig.tight_layout(rect=(0, 0.07, 1, 1))
        fig.text(0.5, 0.01, text["angles_key"] % (np.degrees(limit), d), ha="center",
                 va="bottom", fontsize=13)
        fig.savefig(path, dpi=75, bbox_inches="tight", pad_inches=0.05)
        plt.close(fig)


def _tophat_element():
    """
    Return the structuring element `BGCalibrator._call_tophat` builds by default.
    `BGCalibrator._call_tophat` が既定で作る構造要素を返す。

    Notes
    -----
    The element is built with the same call as the code, at the default
    `ProcParams.tophat_se_size`, so the figures follow a change of either.
    コードと同じ呼び出しで、既定の `ProcParams.tophat_se_size` の大きさに作る。
    どちらが変わっても図が追従する。
    """
    from afm_nanofiber_analyzer.pipeline import ProcParams
    size = ProcParams().tophat_se_size
    se = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (size, size))
    return se, size


def _tophat_open(height, se):
    """
    Open a height image with the call `BGCalibrator._call_tophat` makes.
    `BGCalibrator._call_tophat` と同じ呼び出しで高さ画像をオープニングする。
    """
    return cv2.morphologyEx(height.astype(np.float32), cv2.MORPH_OPEN, se).astype(np.float64)


def _band(xx, centre, half, edge, height):
    """
    Height of a flat-topped band with soft edges (a wide aggregate).
    縁がなだらかな平らな帯（幅の広い凝集体）の高さ。
    """
    return height / (1.0 + np.exp((np.abs(xx - centre) - half) / edge))


_TOPHAT_BG_COLOUR = "#1f5fbf"
_TOPHAT_RAW_COLOUR = "#d95f02"

# Height images of the background figures are drawn in afmhot, as AFM images
# usually are. Anything drawn over them is a cool colour, never warm or white,
# so it stays visible on every part of the scale: cyan for a mask or the disk,
# green for the row or column a cross-section is taken along. A figure that
# uses a row and a column draws the column in violet.
# 背景補正の図の高さ画像は、AFM 像で一般的な afmhot で描く。その上に重ねるものは
# 寒色にし、暖色や白は使わない。どの明るさの上でも見えるようにするためである。
# マスクや円盤は水色、断面を取る行や列は緑にする。緑は、白地の断面図でも同じ色で
# 使えるよう濃いめにする。行と列の両方を使う図は、列を紫にする。
_HEIGHT_CMAP = "afmhot"
_MASK_COLOUR = "#00c8ff"
_SECTION_COLOUR = "#1fa84f"
_SPLINE_COLUMN_COLOUR = "#a070ff"


def _section_style(colour=_SECTION_COLOUR):
    """
    Line style of the row or column a cross-section is taken along.
    断面を取る行や列の線の書式。

    A dark edge keeps the line visible over the bright end of afmhot.
    暗い縁取りで、afmhot の明るい部分の上でも線が見えるようにする。
    """
    import matplotlib.patheffects as pe
    return dict(color=colour, lw=2.0,
                path_effects=[pe.withStroke(linewidth=4.0, foreground="black")])

_TOPHAT_TEXT = {
    "en": dict(
        s_title="tophat: each step as an image (left) and along its dashed row (right)",
        s_a="a  Original height\noriginal in _call_tophat",
        s_b=("b  Trend: a smooth quadratic surface\nfitted to every pixel, fibers included\n"
             "_fit_trend_surface → bg_trend"),
        s_c=("c  Original − trend\ncyan circles: the disk at the same scale (diameter %d px)\n"
             "original − bg_trend in _call_tophat"),
        s_d=("d  Minimum filter (erosion) of c: each pixel\ntakes the lowest value in the "
             "disk around it\n(cyan circles in c); first half of cv2.MORPH_OPEN"),
        s_e=("e  Maximum filter (dilation) of d: each pixel\ntakes the highest value in the "
             "disk around it\n= opening; _call_tophat → opened_detrended"),
        s_f="f  Background: e with the\ntrend put back\n_call_tophat → bg_open",
        s_g=("g  Original − background\n− median of the whole image\n"
             "_call_tophat → calibrated_image"),
        s_a_plot="along the dashed row",
        s_b_plot="along the dashed row (grey: the original height of a)",
        s_c_plot=("along the dashed row; cyan: at each circle, the height the disk pushed up "
                  "from below leaves as background"),
        s_d_plot=("along the dashed row (grey: c): the narrow fiber is gone;\nthe fiber close "
                  "to the disk's width loses its top, the aggregate its edges"),
        s_e_plot=("along the dashed row (grey: c): the aggregate's edges come back; what d "
                  "removed of the fibers does not"),
        s_f_plot="along the dashed row (grey: the original height of a)",
        s_g_plot=("along the dashed row: the narrow fiber keeps nearly its height, the fiber "
                  "close to the disk's width comes out lower;\nthe aggregate is almost "
                  "gone, its edges included"),
        s_grey_a="original height of a", s_grey_c="c",
        s_eroded="after the minimum filter", s_opened="after the maximum filter (opening)",
        s_background="background",
        s_fiber="narrow\nfiber", s_thick="fiber close to\nthe disk's width",
        s_blob="aggregate wider\nthan the disk",
        trend="trend", xlabel_row="position along the row (px)",
        height="height (nm)", xlabel="position across the fibers (px)",
        original="original height", opening="opening (background)",
        tilt_title="Opening a tilted image as it is: fibers come out lower, "
                   "and a band is left along the uphill edge",
        tilt_a="a  Opened as it is\n(original − opening)\nnot done by the code; drawn to compare with b",
        tilt_b=("b  Trend removed first, as the code does\n(original − opening)\n"
                "original − bg_open in _call_tophat"),
        tilt_c="c  Opened as it is, along the dashed row: around a fiber",
        tilt_d="d  The same row at the uphill edge",
        tilt_e="e  Height left after subtraction, along the dashed row",
        uphill="uphill →", band="band", no_detrend="opened as it is",
        edge_zone="within the disk's\nradius of the edge", lower_fiber="fibers come out lower",
        detrend="trend removed first",
        residual="height left (nm)",
        slope_bar="on the slope: stops\nwhere its downhill end\ntouches",
        fiber_bar="under the fiber: stops above\nthe substrate below it",
        substrate="substrate continued", image_edge="image edge",
        edge_bar="centre at the edge: the outer\nhalf is outside the image",
        gap="gap = band"),
    "ja": dict(
        s_title="tophat：各工程を画像（左）と、その破線の行に沿ったグラフ（右）で見る",
        s_a="a  元の高さ\n_call_tophat の original",
        s_b=("b  トレンド：繊維も含めた全部の画素に\n当てはめたなめらかな 2 次曲面\n"
             "_fit_trend_surface → bg_trend"),
        s_c=("c  元の高さ − トレンド\n水色の円は同じ縮尺の円盤（直径 %d 画素）\n"
             "_call_tophat の original − bg_trend"),
        s_d=("d  c に最小値フィルタ（収縮）：各画素を、\n周りの円盤（c の水色の円）の中の"
             "最低値にする\ncv2.MORPH_OPEN の前半（変数は無い）"),
        s_e=("e  d に最大値フィルタ（膨張）：各画素を、\n周りの円盤の中の最高値にする ＝ "
             "オープニング\n_call_tophat → opened_detrended"),
        s_f="f  背景：e にトレンドを\n戻したもの\n_call_tophat → bg_open",
        s_g="g  元の高さ − 背景 −\n画像全体の中央値\n_call_tophat → calibrated_image",
        s_a_plot="破線の行に沿って",
        s_b_plot="破線の行に沿って（灰色は a の元の高さ）",
        s_c_plot="破線の行に沿って。水色の線は、画像の円の位置で円盤を下から当てたときに背景として引かれる高さ（オープニング）",
        s_d_plot=("破線の行に沿って（灰色は c）：細い繊維は消え、円盤に近い太さの繊維は上の部分が、"
                  "凝集体は縁が削られる"),
        s_e_plot="破線の行に沿って（灰色は c）：凝集体の縁は戻り、d で削られた繊維の部分は戻らない",
        s_f_plot="破線の行に沿って（灰色は a の元の高さ）",
        s_g_plot=("破線の行に沿って：細い繊維はほぼ元の高さで残り、円盤に近い太さの繊維は低くなって"
                  "残る。\n凝集体は縁も含めてほぼ消える"),
        s_grey_a="a の元の高さ", s_grey_c="c",
        s_eroded="最小値フィルタの後", s_opened="最大値フィルタの後（オープニング）",
        s_background="背景",
        s_fiber="細い繊維", s_thick="円盤に近い\n太さの繊維", s_blob="円盤より太い\n凝集体",
        trend="トレンド", xlabel_row="行に沿った位置（画素）",
        height="高さ（nm）", xlabel="繊維を横切る方向の位置（画素）",
        original="元の高さ", opening="オープニング（背景）",
        tilt_title="傾いたままオープニングすると：繊維が低く出て、上り側の縁に帯が残る",
        tilt_a="a  傾いたままオープニングした場合\n（元の高さ − オープニング）\nコードは行わない。b と比べるために描く",
        tilt_b=("b  先にトレンドを引いた場合（コードの処理）\n（元の高さ − オープニング）\n"
                "_call_tophat の original − bg_open"),
        tilt_c="c  傾いたままの破線の行の断面：繊維のまわり",
        tilt_d="d  同じ行の上り側の縁",
        tilt_e="e  破線の行で、引いた後に残る高さ",
        uphill="上り →", band="帯", no_detrend="傾いたままオープニング",
        edge_zone="縁から円盤の\n半径までの範囲", lower_fiber="繊維も低く出る",
        detrend="先にトレンドを引く",
        residual="残る高さ（nm）",
        slope_bar="坂の上：下側の端が\n当たって止まる",
        fiber_bar="繊維の下：真下の基板より\n高い位置で止まる",
        substrate="基板の延長", image_edge="画像の端",
        edge_bar="中心が縁にある円盤：\n外側の半分は画像の外",
        gap="すき間 ＝ 帯"),
}

_FILL_COLOUR = "#d95f02"

_FILL_TEXT = {
    "en": dict(
        c_title="trendfill: each step as an image (left) and along its dashed row (right)",
        c_a=("a  Original height; between the cyan\nlines: the background-correction mask "
             "(holes)\n_bg_generate → crop, fiber_mask"),
        c_b="b  Trend: a smooth quadratic\nsurface fitted to the background\n"
            "_fit_trend_surface → bg_trend",
        c_c=("c  Original − trend, each hole filled\nwith the nearest background value\n"
             "_bg_generate → bg_int"),
        c_d=("d  c smoothed along X (Savitzky–Golay\nfilter, %d px window)\n"
             "signal.savgol_filter(bg_int, …) in _bg_generate"),
        c_e="e  Background: d with the\ntrend added back\n_bg_generate → bg_sm",
        c_f="f  Original − background\n_bg_calibrate → height_bgcalib",
        c_a_plot="Along the dashed row",
        c_b_plot="Along the dashed row (grey: the original height of a)",
        c_c_plot="Along the dashed row: the background pixels and the filled holes",
        c_d_plot="Along the dashed row (grey: c)",
        c_e_plot="Along the dashed row (grey: the original height of a)",
        c_f_plot="Along the dashed row",
        original_a="original height of a", filled_c="c (holes filled)",
        trend_note=("trend = the gentle tilt and bow of the whole image,\n"
                    "fitted as a quadratic surface to the background pixels only"),
        original="original height", trend="trend",
        samples="background pixels", nearest="filled from the nearest background pixel",
        smoothed="smoothed along X", background="background", hole="hole",
        halves="left half: the left edge's value\nright half: the right edge's value",
        height="height (nm)", xlabel="position along the row (px)",
        p_title=("spline1d: each step as an image (left) and along its dashed row (right), "
                 "and the same holes filled by trendfill"),
        p_a=("a  Original height; cyan lines: the edges\nof the background-correction mask "
             "(holes)\n_call_spline1d → crop, valid_mask"),
        p_b="b  Trend: a smooth quadratic\nsurface fitted to the background\n"
            "_fit_trend_surface → bg_trend",
        p_c=("c  Original − trend, each hole filled\nrow by row from that row's own values\n"
             "_spline1d_fill → bg_int"),
        p_d=("d  c smoothed along X (Savitzky–Golay\nfilter, %d px window)\n"
             "signal.savgol_filter(bg_int, …) in _call_spline1d"),
        p_e="e  Background: d with the\ntrend added back\n_call_spline1d → bg_sm",
        p_f="f  Original − background\n_call_spline1d → calibrated_image",
        p_g="g  spline1d: original − background\n_call_spline1d → calibrated_image",
        p_h="h  trendfill: original − background\n_call_trendfill → calibrated_image",
        p_i=("i  Along the green dashed row, trend removed: how each method fills the holes\n"
             "green: detrended; filled holes: bg_int of each method "
             "(_call_spline1d for spline1d, _bg_generate for trendfill)"),
        p_j=("j  Down the violet column, under the aggregate: each method's background "
             "(trend removed), scan line by scan line\nbg_sm − bg_trend of each method"),
        p_c_plot="Along the dashed row: the background pixels and the holes spline1d filled",
        p_fill="holes filled by spline1d",
        p_inner="inside the row:\nsmoothing spline of this row",
        tf_fill="trendfill: nearest background pixel",
        sp_fill="spline1d: values of this row",
        end_window="the %d background values\naveraged for the end",
        truth="true background in this column (known: the image is synthetic)",
        tf_bg="trendfill", sp_bg="spline1d",
        other_line="values of edge pixels\nof other rows",
        row="scan line (row) number", level="background − trend (nm)"),
    "ja": dict(
        c_title="trendfill：各工程を画像（左）と、その破線の行に沿ったグラフ（右）で見る",
        c_a="a  元の高さ。\n水色の線の間が背景補正マスク（穴）\n_bg_generate → crop、fiber_mask",
        c_b="b  トレンド：背景に当てはめた\nなめらかな 2 次曲面\n_fit_trend_surface → bg_trend",
        c_c="c  元の高さ − トレンド。穴は\nいちばん近い背景の値で埋める\n_bg_generate → bg_int",
        c_d=("d  c を X 方向になめらかにしたもの\n（Savitzky–Golay フィルタ、窓 %d 画素）\n"
             "_bg_generate の signal.savgol_filter(bg_int, …)"),
        c_e="e  背景：d にトレンドを\n戻したもの\n_bg_generate → bg_sm",
        c_f="f  元の高さ − 背景\n_bg_calibrate → height_bgcalib",
        c_a_plot="破線の行に沿って",
        c_b_plot="破線の行に沿って（灰色は a の元の高さ）",
        c_c_plot="破線の行に沿って：背景の画素と、埋めた穴",
        c_d_plot="破線の行に沿って（灰色は c）",
        c_e_plot="破線の行に沿って（灰色は a の元の高さ）",
        c_f_plot="破線の行に沿って",
        original_a="a の元の高さ", filled_c="c（穴を埋めたもの）",
        trend_note=("トレンド ＝ 画像全体のゆるやかな傾きやたわみ。\n"
                    "背景の画素だけに 2 次曲面を当てはめて求める"),
        original="元の高さ", trend="トレンド",
        samples="背景の画素", nearest="いちばん近い背景の画素の値で埋めたもの",
        smoothed="X 方向になめらかにしたもの", background="背景", hole="穴",
        halves="左半分：左の縁の値\n右半分：右の縁の値",
        height="高さ（nm）", xlabel="行に沿った位置（画素）",
        p_title="spline1d：各工程を画像（左）と、その破線の行に沿ったグラフ（右）で見る。同じ穴を trendfill で埋めた場合と比べる",
        p_a="a  元の高さ。水色の線は\n背景補正マスク（穴）の縁\n_call_spline1d → crop、valid_mask",
        p_b="b  トレンド：背景に当てはめた\nなめらかな 2 次曲面\n_fit_trend_surface → bg_trend",
        p_c="c  元の高さ − トレンド。穴は行ごとに\nその行の値だけから埋める\n_spline1d_fill → bg_int",
        p_d=("d  c を X 方向になめらかにしたもの\n（Savitzky–Golay フィルタ、窓 %d 画素）\n"
             "_call_spline1d の signal.savgol_filter(bg_int, …)"),
        p_e="e  背景：d にトレンドを\n戻したもの\n_call_spline1d → bg_sm",
        p_f="f  元の高さ − 背景\n_call_spline1d → calibrated_image",
        p_g="g  spline1d：元の高さ − 背景\n_call_spline1d → calibrated_image",
        p_h="h  trendfill：元の高さ − 背景\n_call_trendfill → calibrated_image",
        p_i=("i  緑の破線の行に沿って（トレンドを引いた後）：各方式の穴の埋め方\n"
             "緑の線は detrended、埋めた値は各方式の bg_int"
             "（spline1d は _call_spline1d、trendfill は _bg_generate）"),
        p_j=("j  紫の線の列（凝集体の下）で、各方式が作った背景（トレンドを引いた値）を"
             "走査ラインごとに並べる\n各方式の bg_sm − bg_trend"),
        p_c_plot="破線の行に沿って：背景の画素と、spline1d が埋めた穴",
        p_fill="spline1d が埋めた穴",
        p_inner="行の中の穴：\nこの行の平滑化スプライン",
        tf_fill="trendfill：いちばん近い背景の画素",
        sp_fill="spline1d：この行の値",
        end_window="端の高さに平均する\n背景の値 %d 個",
        truth="この列の正しい背景（作った画像なので分かる）",
        tf_bg="trendfill", sp_bg="spline1d",
        other_line="別の行の\n縁の画素の値",
        row="走査ライン（行）の番号", level="背景 − トレンド（nm）"),
}


def _masked_background(height, mask, method):
    """
    Run the real `BGCalibrator` with a given fiber mask.
    与えた繊維マスクで、実際の `BGCalibrator` を実行する。

    Notes
    -----
    `BGCalibrator.calibrate_with_mask` replaces the detected mask with the
    given one and runs the rest of the method unchanged, so the figures of the
    filling step do not depend on what the mask detection picks up in the
    synthetic noise.
    `BGCalibrator.calibrate_with_mask` は検出したマスクを与えたマスクに置き換え、
    方式の残りをそのまま実行する。そのため穴埋めの図は、合成ノイズの中でマスク検出が
    何を拾うかに左右されない。
    """
    from afm_nanofiber_analyzer.pipeline import ProcParams, build_stages
    from afm_nanofiber_analyzer.processed_image import ProcessedImage
    calibrator = build_stages(ProcParams(bg_method=method)).bg_calibrator
    image = ProcessedImage(original_AFM=height, name=method)
    calibrator.calibrate_with_mask(image, mask)
    return calibrator, image.calibrated_image


def _nearest_fill(calibrator, crop, mask):
    """
    Repeat the nearest-background fill of `BGCalibrator._bg_generate`.
    `BGCalibrator._bg_generate` の最近傍の背景による穴埋めを繰り返す。

    Returns the trend, the filled detrended image and the row each pixel took
    its value from, and checks that they give the background the calibrator
    stored, so the figure shows the code's own intermediate values.
    トレンド、埋めたトレンド除去後の画像、各画素が値を取った行を返す。それらが
    calibrator の保存した背景を与えることを確かめるので、図はコード自身の途中の値を
    示す。
    """
    from scipy import signal
    from scipy.ndimage import distance_transform_edt
    trend = calibrator._fit_trend_surface(crop, ~mask)
    detrended = crop - trend
    nearest = distance_transform_edt(mask, return_distances=False, return_indices=True)
    filled = detrended[tuple(nearest)]
    background = signal.savgol_filter(filled, calibrator.savgol_window,
                                      calibrator.savgol_polyorder) + trend
    if not np.array_equal(background, calibrator.bg_sm):
        raise RuntimeError("figure no longer matches BGCalibrator._bg_generate")
    return trend, filled, nearest[0]


def _runs(flags):
    """
    Return the ``(start, stop)`` index pairs of the True runs of a 1D array.
    1 次元配列の True が続く区間の ``(開始, 終了)`` の組を返す。
    """
    edges = np.flatnonzero(np.diff(np.r_[0, flags.astype(int), 0]))
    return list(zip(edges[0::2], edges[1::2]))


def _draw_trendfill_fill(path, lang):
    """
    Draw how `trendfill` fills the fiber holes and builds the background.
    `trendfill` が繊維の穴を埋めて背景を作る様子を描く。

    Notes
    -----
    The fibers run exactly along Y, so the nearest background pixel of a hole
    pixel lies on its own row and each half of a hole takes the value of the
    edge beside it; the figure checks this on the row it draws.
    繊維は Y 方向にまっすぐなので、穴の画素にいちばん近い背景の画素は同じ行にあり、
    穴の左右の半分はそれぞれ隣の縁の値になる。図は描く行でこれを確かめる。
    """
    from scipy import signal
    text = _FILL_TEXT[lang]
    rng = np.random.default_rng(0)
    shape = (160, 300)
    rr, cc = np.mgrid[0:shape[0], 0:shape[1]].astype(float)
    substrate = 0.03 * cc + 0.02 * rr + 1.5 * ((cc - 150.0) / 150.0) ** 2
    fibers = (2.0 * np.exp(-(cc - 100.0) ** 2 / (2 * 3.0 ** 2))
              + 2.0 * np.exp(-(cc - 205.0) ** 2 / (2 * 4.5 ** 2)))
    height = substrate + fibers + rng.normal(0.0, 0.05, shape)
    mask = (fibers > 0.02)[1:, 1:]
    calibrator, calibrated = _masked_background(height, mask, "trendfill")
    crop = height[1:, 1:]
    trend, filled, _ = _nearest_fill(calibrator, crop, mask)
    row = shape[0] // 2
    x = np.arange(crop.shape[1])
    holes = _runs(mask[row])
    detrended = crop[row] - trend[row]
    for start, stop in holes:
        values = filled[row, start:stop]
        left, right = detrended[start - 1], detrended[stop]
        if not np.all((values == left) | (values == right)):
            raise RuntimeError("the trendfill figure no longer matches its labels")
    smoothed_image = signal.savgol_filter(filled, calibrator.savgol_window,
                                          calibrator.savgol_polyorder)
    if not np.allclose(smoothed_image + trend, calibrator.bg_sm):
        raise RuntimeError("the trendfill figure no longer matches its labels")
    smoothed = smoothed_image[row]

    with plt.rc_context(_font_context(lang)):
        fig = plt.figure(figsize=(16.0, 21.5))
        grid = fig.add_gridspec(6, 2, width_ratios=(1.0, 2.4), wspace=0.12, hspace=0.45,
                                left=0.03, right=0.99, top=0.94, bottom=0.035)
        # One row per step: the image on the left, and on the right that image
        # read along its dashed row, in the green of the row. Grey is the
        # previous image drawn for comparison, and orange marks the filled
        # holes. The original, the trend and the background share one colour
        # scale, so the trend is seen to be the shading of the original
        # without the fibers; c and d, a tenth of a nanometre high, get a
        # narrow scale of their own.
        # 1 行が 1 工程で、左が画像、右がその画像を破線の行に沿って読んだもので、行と
        # 同じ緑で描く。灰色は比べるために重ねた前の画像、オレンジは埋めた穴である。
        # 元の高さ・トレンド・背景は同じ色の目盛りで描き、トレンドが繊維を除いた
        # 元の高さの濃淡であることが見えるようにする。高さが 0.1 nm 程度の c と d には
        # 狭い目盛りを使う。
        shading = dict(cmap=_HEIGHT_CMAP, vmin=float(crop.min()), vmax=float(crop.max()))
        residual = dict(cmap=_HEIGHT_CMAP, vmin=-0.3, vmax=2.3)
        flat = dict(cmap=_HEIGHT_CMAP, vmin=-0.2, vmax=0.5)
        steps = (
            (crop, shading, "c_a"), (trend, shading, "c_b"), (filled, flat, "c_c"),
            (smoothed_image, flat, "c_d"), (calibrator.bg_sm, shading, "c_e"),
            (calibrated, residual, "c_f"),
        )
        plots = []
        for i, (image_, kind, key) in enumerate(steps):
            ax = fig.add_subplot(grid[i, 0])
            ax.imshow(image_, aspect="auto", **kind)
            ax.contour(mask, levels=[0.5], colors=_MASK_COLOUR, linewidths=1.6)
            ax.axhline(row, ls="--", color=_SECTION_COLOUR, lw=2.0)
            ax.set_xticks([])
            ax.set_yticks([])
            title = text[key] % calibrator.savgol_window if key == "c_d" else text[key]
            ax.set_title(title, fontsize=12, loc="left")
            ax = fig.add_subplot(grid[i, 1], sharex=plots[0] if plots else None)
            for start, stop in holes:
                ax.axvspan(start - 0.5, stop - 0.5, color=_MASK_COLOUR, alpha=0.15, lw=0)
            ax.set_title(text[key + "_plot"], fontsize=12, loc="left")
            ax.set_ylabel(text["height"], fontsize=12)
            plots.append(ax)
        ax = plots[0]
        ax.plot(x, crop[row], color=_SECTION_COLOUR, lw=1.5, label=text["original"])
        for start, stop in holes:
            ax.text((start + stop) / 2.0, 3.0, text["hole"], color="#0086b3", fontsize=11,
                    ha="center", va="bottom")
        ax.set_ylim(2.8, 12.8)
        ax.legend(fontsize=11, loc="upper left")
        ax = plots[1]
        ax.plot(x, crop[row], color="0.65", lw=1.2, label=text["original_a"])
        ax.plot(x, trend[row], color=_SECTION_COLOUR, lw=2.2, label=text["trend"])
        ax.set_ylim(2.8, 12.8)
        ax.legend(fontsize=11, loc="upper left")
        ax.text(0.5, 0.95, text["trend_note"], transform=ax.transAxes, fontsize=11,
                ha="center", va="top", multialignment="left",
                bbox=dict(boxstyle="round", fc="white", ec="0.5"))
        ax = plots[2]
        ax.plot(x, np.where(mask[row], np.nan, detrended), color=_SECTION_COLOUR, lw=1.2,
                label=text["samples"])
        ax.plot(x, np.where(mask[row], filled[row], np.nan), color=_FILL_COLOUR, lw=3.0,
                label=text["nearest"])
        start, stop = holes[0]
        ax.annotate(text["halves"], xy=((start + stop) / 2.0, filled[row, start] + 0.02),
                    xytext=(start - 60, 0.45), fontsize=11, color=_FILL_COLOUR,
                    arrowprops=dict(arrowstyle="-|>", color=_FILL_COLOUR, lw=1.8))
        ax.set_ylim(-0.4, 0.7)
        ax.legend(fontsize=11, loc="upper right")
        ax = plots[3]
        ax.plot(x, filled[row], color="0.65", lw=1.2, label=text["filled_c"])
        ax.plot(x, smoothed, color=_SECTION_COLOUR, lw=2.2, label=text["smoothed"])
        ax.set_ylim(-0.4, 0.7)
        ax.legend(fontsize=11, loc="upper right")
        ax = plots[4]
        ax.plot(x, crop[row], color="0.65", lw=1.2, label=text["original_a"])
        ax.plot(x, calibrator.bg_sm[row], color=_SECTION_COLOUR, lw=2.2,
                label=text["background"])
        ax.set_ylim(2.8, 12.8)
        ax.legend(fontsize=11, loc="upper left")
        ax = plots[5]
        ax.plot(x, calibrated[row], color=_SECTION_COLOUR, lw=1.5)
        ax.axhline(0.0, color="0.6", lw=1.0)
        ax.set_xlabel(text["xlabel"], fontsize=12)
        ax.set_xlim(0, x[-1])
        fig.suptitle(text["c_title"], fontsize=14, y=0.985)
        fig.savefig(path, dpi=80, bbox_inches="tight", pad_inches=0.05)
        plt.close(fig)


def _spline1d_scene():
    """
    Build the synthetic height image of the `spline1d` figure.
    `spline1d` の図の合成の高さ画像を作る。

    Returns
    -------
    tuple
        The height image, the background-correction mask given to the method
        (on the cropped grid), the per-scan-line offsets, the row and column
        coordinate grids, and the true height of the objects.
        高さ画像、方式に与える背景補正マスク（切り落とした後の格子）、走査ライン
        ごとの高さのずれ、行と列の座標の格子、物体の正しい高さ。

    Notes
    -----
    Each scan line (row) has a constant height offset, and an aggregate runs
    off the left end of every line beside a straight fiber along Y.
    走査ライン（行）ごとに一定の高さのずれがあり、Y 方向にまっすぐな繊維のほかに、
    どの行でも左端まで続く凝集体がある。
    """
    rng = np.random.default_rng(2)
    shape = (160, 300)
    rr, cc = np.mgrid[0:shape[0], 0:shape[1]].astype(float)
    offsets = rng.normal(0.0, 0.1, shape[0])[:, None]
    aggregate = 2.0 / (1.0 + np.exp((cc - (15.0 + 0.2 * rr)) / 1.5))
    fiber = 2.0 * np.exp(-(cc - 170.0) ** 2 / (2 * 4.0 ** 2))
    objects = np.maximum(aggregate, fiber)
    height = 0.03 * cc + 0.02 * rr + offsets + objects + rng.normal(0.0, 0.05, shape)
    mask = (objects > 0.02)[1:, 1:]
    return height, mask, offsets, rr, cc, objects


def _draw_spline1d_fill(path, lang):
    """
    Draw each step of `spline1d`, and how `trendfill` fills the same holes.
    `spline1d` の各工程と、同じ穴を `trendfill` がどう埋めるかを描く。

    Notes
    -----
    The steps are those of `BGCalibrator._call_spline1d`, repeated from the
    trend and `BGCalibrator._spline1d_fill` and checked against the background
    the calibrator stored, so the figure shows the code's own intermediate
    values; the layout of the steps follows the `trendfill` figure. Both
    methods are then given the same mask, so they share the trend and differ
    only in the filling: `trendfill` copies the edge pixel of the end run along
    the row, `spline1d` holds the mean of the row's nearest ``savgol_window``
    background values.
    工程は `BGCalibrator._call_spline1d` のもので、トレンドと
    `BGCalibrator._spline1d_fill` から繰り返し、calibrator が保存した背景と一致する
    ことを確かめる。そのため図はコード自身の途中の値を示す。工程の配置は `trendfill`
    の図にそろえる。続いて両方式に同じマスクを与えるので、トレンドは共通で、違いは
    穴埋めだけである。`trendfill` は端の区間に縁の画素を写し、`spline1d` はその行の
    端に近い ``savgol_window`` 個の背景の値の平均を置く。
    """
    from scipy import signal
    text = _FILL_TEXT[lang]
    height, mask, offsets, rr, cc, objects = _spline1d_scene()
    crop = height[1:, 1:]
    sp, calibrated = _masked_background(height, mask, "spline1d")
    tf, tf_image = _masked_background(height, mask, "trendfill")
    trend = sp._fit_trend_surface(crop, ~mask)
    tf_trend, tf_filled, source_row = _nearest_fill(tf, crop, mask)
    detrended = np.where(mask, np.nan, crop - trend)
    bg_int = sp._spline1d_fill(detrended, axis=sp.spline1d_axis, order=sp.spline1d_degree,
                               end_window=sp.savgol_window)
    smoothed_image = signal.savgol_filter(bg_int, sp.savgol_window, sp.savgol_polyorder)
    row = 66
    column = 10
    window = sp.savgol_window
    holes = _runs(mask[row])
    first = int(np.flatnonzero(~mask[row])[0])
    end_level = np.mean(detrended[row, first:first + window])
    # The image is synthetic, so the true background under the aggregate is
    # known: the tilt plus the row's offset, without the noise.
    # 作った画像なので、凝集体の下の正しい背景が分かる。傾きとその行のずれの和で、
    # ノイズを含まない。
    truth = (0.03 * cc + 0.02 * rr + offsets)[1:, 1:][:, column] - trend[:, column]
    tf_error = np.std(tf.bg_sm[:, column] - trend[:, column] - truth)
    sp_error = np.std(sp.bg_sm[:, column] - trend[:, column] - truth)
    # The labels say: every hole is filled by _spline1d_fill alone (no 2D
    # fallback here), the background pixels keep their values, the row's left
    # end run holds the mean of its nearest values and its inner hole is a
    # spline; the steps give the background and the corrected image the
    # calibrator stored; the two methods share the trend; trendfill copies
    # pixels of other rows into the end run; and down the column, which lies
    # under the aggregate on every row, spline1d follows the true background
    # while trendfill does not.
    # 図の文は、どの穴も _spline1d_fill だけで埋まり（ここでは二次元の埋め方は
    # 使われない）、背景の画素は値を保ち、この行の左端の区間は端に近い値の平均、
    # 行の中の穴はスプラインであることを述べる。また、各工程が calibrator の保存した
    # 背景と補正後の画像を与えること、2 方式のトレンドが共通であること、trendfill が
    # 端の区間に別の行の画素を写すこと、どの行でも凝集体の下にある列で spline1d は
    # 正しい背景に沿い trendfill は沿わないことを確かめる。
    n_valid = int((~mask[row]).sum())
    if not (sp.spline1d_axis == "x"
            and not np.isnan(bg_int).any()
            and np.array_equal(bg_int[~mask], (crop - trend)[~mask])
            and np.array_equal(bg_int + trend, sp.bg_spline1d)
            and np.array_equal(smoothed_image + trend, sp.bg_sm)
            and np.array_equal(calibrated, crop - sp.bg_sm)
            and np.array_equal(trend, tf_trend)
            and len(holes) == 2 and holes[0][0] == 0 and holes[0][1] == first
            and np.allclose(bg_int[row, :first], end_level)
            and n_valid >= sp.spline1d_degree + 1 and sp.spline1d_degree >= 2
            and np.any(source_row[row, :first] != row)
            and mask[:, column].all()
            and sp_error < 0.5 * tf_error):
        raise RuntimeError("the spline1d figure no longer matches its labels")
    # What each method leaves on the aggregate: the corrected image minus the
    # true height of the objects, averaged over the aggregate's pixels of each
    # row. The labels say trendfill leaves a stripe on every row there and
    # spline1d does not.
    # 各方式が凝集体の上に残すもの：補正後の画像 − 物体の正しい高さを、各行の
    # 凝集体の画素で平均したもの。図の文は、trendfill はそこに行ごとの横縞を残し、
    # spline1d は残さないことを述べる。
    aggregate_px = mask & (cc[1:, 1:] < 100)
    stripes = [np.array([(image_ - objects[1:, 1:])[r, aggregate_px[r]].mean()
                         for r in np.flatnonzero(aggregate_px.any(axis=1))])
               for image_ in (calibrated, tf_image)]
    if not np.std(stripes[0]) < 0.5 * np.std(stripes[1]):
        raise RuntimeError("the spline1d figure no longer matches its labels")
    x = np.arange(crop.shape[1])

    with plt.rc_context(_font_context(lang)):
        fig = plt.figure(figsize=(16.0, 31.0))
        grid = fig.add_gridspec(9, 2, width_ratios=(1.0, 2.4),
                                height_ratios=(1.0,) * 6 + (1.25, 1.1, 1.0),
                                wspace=0.12, hspace=0.45,
                                left=0.03, right=0.99, top=0.96, bottom=0.022)
        # The steps keep the layout and colours of the trendfill figure: one
        # row per step, the image on the left and the same image along its
        # dashed row on the right, grey for the previous image, cyan for the
        # mask. g to j compare the two methods: the two corrected images side
        # by side, so the stripes trendfill leaves on the aggregate are seen
        # against spline1d's image, then the fills along the dashed row and
        # the backgrounds down the violet column, which is drawn on g and h
        # only, the images it is read from. Every corrected image (f, g, h)
        # has one colour scale, reaching well above the aggregate's height so
        # that its top stays below the white end of afmhot, where the stripes
        # would vanish. In the plots spline1d is blue and trendfill orange.
        # 工程は trendfill の図と同じ配置と色にする。1 行が 1 工程で、左が画像、右が
        # その画像を破線の行に沿って読んだもの、灰色は前の画像、水色はマスク。g〜j は
        # 2 方式を比べる。2 枚の補正後の画像を横に並べ、trendfill が凝集体の上に残す
        # 横縞を spline1d の画像と見比べられるようにする。続いて破線の行で埋め方を、
        # 紫の列で背景を比べる。紫の列は、それを読む画像である g と h にだけ引く。
        # 補正後の画像（f、g、h）は 1 つの色の目盛りにそろえ、上端を凝集体の高さより
        # 十分上に取る。凝集体の上が afmhot の白い端に入ると、横縞が見えなくなるため。
        # グラフでは spline1d を青、trendfill をオレンジにする。
        shading = dict(cmap=_HEIGHT_CMAP, vmin=float(crop.min()), vmax=float(crop.max()))
        residual = dict(cmap=_HEIGHT_CMAP, vmin=-0.5, vmax=3.5)
        flat = dict(cmap=_HEIGHT_CMAP, vmin=-0.4, vmax=0.4)
        steps = (
            (crop, shading, "p_a"), (trend, shading, "p_b"), (bg_int, flat, "p_c"),
            (smoothed_image, flat, "p_d"), (sp.bg_sm, shading, "p_e"),
            (calibrated, residual, "p_f"),
        )
        plot_titles = ("c_a_plot", "c_b_plot", "p_c_plot", "c_d_plot", "c_e_plot", "c_f_plot")
        plots = []
        for i, (image_, kind, key) in enumerate(steps):
            ax = fig.add_subplot(grid[i, 0])
            ax.imshow(image_, aspect="auto", **kind)
            ax.contour(mask, levels=[0.5], colors=_MASK_COLOUR, linewidths=1.6)
            ax.axhline(row, ls="--", color=_SECTION_COLOUR, lw=2.0)
            ax.set_xticks([])
            ax.set_yticks([])
            title = text[key] % window if key == "p_d" else text[key]
            ax.set_title(title, fontsize=12, loc="left")
            ax = fig.add_subplot(grid[i, 1], sharex=plots[0] if plots else None)
            for start, stop in holes:
                ax.axvspan(start - 0.5, stop - 0.5, color=_MASK_COLOUR, alpha=0.15, lw=0)
            ax.set_title(text[plot_titles[i]], fontsize=12, loc="left")
            ax.set_ylabel(text["height"], fontsize=12)
            plots.append(ax)
        ax = plots[0]
        ax.plot(x, crop[row], color=_SECTION_COLOUR, lw=1.5, label=text["original"])
        for start, stop in holes:
            ax.text((start + stop) / 2.0, 0.04, text["hole"], color="#0086b3", fontsize=11,
                    ha="center", va="bottom", transform=ax.get_xaxis_transform())
        ax.legend(fontsize=11, loc="upper left")
        ax = plots[1]
        ax.plot(x, crop[row], color="0.65", lw=1.2, label=text["original_a"])
        ax.plot(x, trend[row], color=_SECTION_COLOUR, lw=2.2, label=text["trend"])
        ax.legend(fontsize=11, loc="upper left")
        ax = plots[2]
        ax.plot(x, detrended[row], color=_SECTION_COLOUR, lw=1.2, label=text["samples"])
        ax.plot(x, np.where(mask[row], bg_int[row], np.nan), color=_TOPHAT_BG_COLOUR, lw=3.0,
                label=text["p_fill"])
        start, stop = holes[1]
        ax.annotate(text["p_inner"], xy=((start + stop) / 2.0, bg_int[row, start] + 0.02),
                    xytext=(start - 70, 0.12), fontsize=11, color=_TOPHAT_BG_COLOUR,
                    arrowprops=dict(arrowstyle="-|>", color=_TOPHAT_BG_COLOUR, lw=1.8))
        ax.plot([first, first + window - 1], [end_level - 0.25] * 2, color=_TOPHAT_BG_COLOUR,
                lw=2.0, marker="|", ms=12)
        ax.text(first + window / 2.0, end_level - 0.3, text["end_window"] % window,
                color=_TOPHAT_BG_COLOUR, fontsize=11, ha="center", va="top")
        ax.axhline(0.0, color="0.6", lw=1.0)
        ax.set_ylim(-0.85, 0.45)
        ax.legend(fontsize=11, loc="upper right")
        ax = plots[3]
        ax.plot(x, bg_int[row], color="0.65", lw=1.2, label=text["filled_c"])
        ax.plot(x, smoothed_image[row], color=_SECTION_COLOUR, lw=2.2, label=text["smoothed"])
        ax.axhline(0.0, color="0.6", lw=1.0)
        ax.set_ylim(-0.85, 0.45)
        ax.legend(fontsize=11, loc="upper right")
        ax = plots[4]
        ax.plot(x, crop[row], color="0.65", lw=1.2, label=text["original_a"])
        ax.plot(x, sp.bg_sm[row], color=_SECTION_COLOUR, lw=2.2, label=text["background"])
        ax.legend(fontsize=11, loc="upper left")
        ax = plots[5]
        ax.plot(x, calibrated[row], color=_SECTION_COLOUR, lw=1.5)
        ax.axhline(0.0, color="0.6", lw=1.0)
        ax.set_xlabel(text["xlabel"], fontsize=12)
        ax.set_xlim(0, x[-1])
        # g and h: each method's corrected image, side by side on the scale
        # of f.
        # g と h：各方式の補正後の画像を、f と同じ目盛りで横に並べる。
        pair = grid[6, :].subgridspec(1, 2, wspace=0.04)
        for k, (image_, key) in enumerate(((calibrated, "p_g"), (tf_image, "p_h"))):
            ax = fig.add_subplot(pair[0, k])
            ax.imshow(image_, aspect="auto", **residual)
            ax.axhline(row, ls="--", color=_SECTION_COLOUR, lw=2.0)
            ax.axvline(column, ls="--", color=_SPLINE_COLUMN_COLOUR, lw=2.0)
            ax.set_xticks([])
            ax.set_yticks([])
            ax.set_title(text[key], fontsize=12, loc="left")
        ax = fig.add_subplot(grid[7, :])
        for start, stop in holes:
            ax.axvspan(start - 0.5, stop - 0.5, color=_MASK_COLOUR, alpha=0.15, lw=0)
        ax.plot(x, detrended[row], color=_SECTION_COLOUR, lw=1.3, label=text["samples"])
        ax.plot(x, np.where(mask[row], tf_filled[row], np.nan), color=_FILL_COLOUR, lw=3.0,
                label=text["tf_fill"])
        ax.plot(x, np.where(mask[row], bg_int[row], np.nan), color=_TOPHAT_BG_COLOUR,
                lw=3.0, label=text["sp_fill"])
        # The arrow points at the middle of the end-run pixels copied from the
        # other row whose value departs most from this row's own level.
        # 矢印は、端の区間のうち、この行の水準から最も離れた値を写した別の行から
        # 取った画素の、まん中を指す。
        copied = np.flatnonzero(source_row[row, :first] != row)
        farthest = copied[np.argmax(np.abs(tf_filled[row, copied] - end_level))]
        same = np.flatnonzero(source_row[row, :first] == source_row[row, farthest])
        pointed = int(same[same.size // 2])
        ax.annotate(text["other_line"], xy=(pointed, tf_filled[row, pointed]),
                    xytext=(first + window + 25, 0.2), fontsize=11, color=_FILL_COLOUR,
                    arrowprops=dict(arrowstyle="-|>", color=_FILL_COLOUR, lw=1.8))
        ax.plot([first, first + window - 1], [end_level - 0.25] * 2, color=_TOPHAT_BG_COLOUR,
                lw=2.0, marker="|", ms=12)
        ax.text(first + window / 2.0, end_level - 0.3, text["end_window"] % window,
                color=_TOPHAT_BG_COLOUR, fontsize=11, ha="center", va="top")
        ax.axhline(0.0, color="0.6", lw=1.0)
        ax.set_ylim(-0.85, 0.45)
        ax.set_xlabel(text["xlabel"], fontsize=12)
        ax.set_ylabel(text["level"], fontsize=12)
        ax.set_xlim(0, x[-1])
        ax.set_title(text["p_i"], fontsize=12, loc="left")
        # The legend lists spline1d before trendfill, as g and h do.
        # 凡例は、g と h と同じく spline1d を trendfill より先に並べる。
        handles, labels = ax.get_legend_handles_labels()
        ax.legend([handles[k] for k in (0, 2, 1)], [labels[k] for k in (0, 2, 1)],
                  fontsize=11, loc="upper right")
        ax = fig.add_subplot(grid[8, :])
        rows = np.arange(crop.shape[0])
        # The true background is dots in the colour of the column's line, and
        # the methods are lines, so a method that finds it is seen as a line
        # through the dots.
        # 正しい背景は列の線と同じ色の点、方式は線で描き、正しい背景を求められた方式は
        # 点を通る線として見える。
        ax.plot(rows, tf.bg_sm[:, column] - trend[:, column], color=_FILL_COLOUR, lw=2.0,
                label=text["tf_bg"])
        ax.plot(rows, sp.bg_sm[:, column] - trend[:, column], color=_TOPHAT_BG_COLOUR, lw=2.0,
                label=text["sp_bg"])
        ax.plot(rows, truth, "o", color=_SPLINE_COLUMN_COLOUR, ms=6,
                label=text["truth"], zorder=5)
        ax.set_xlim(0, rows[-1])
        ax.set_ylim(-0.35, 0.45)
        ax.set_xlabel(text["row"], fontsize=12)
        ax.set_ylabel(text["level"], fontsize=12)
        ax.set_title(text["p_j"], fontsize=12, loc="left")
        handles, labels = ax.get_legend_handles_labels()
        ax.legend([handles[k] for k in (1, 0, 2)], [labels[k] for k in (1, 0, 2)],
                  fontsize=11, loc="upper right", ncol=3)
        fig.suptitle(text["p_title"], fontsize=14, y=0.99)
        fig.savefig(path, dpi=80, bbox_inches="tight", pad_inches=0.05)
        plt.close(fig)


def _draw_tophat_steps(path, lang):
    """
    Draw each step of `tophat`, as an image and along its dashed row.
    `tophat` の各工程を、画像と、その破線の行に沿ったグラフで描く。

    Notes
    -----
    The background is the real `BGCalibrator` with ``bg_method='tophat'``.
    The steps it keeps no variable for (the detrended image and the minimum
    filter) are computed with the same calls, and the figure stops if they no
    longer give the background and the calibrated image the code stored.
    背景は ``bg_method='tophat'`` の実際の `BGCalibrator` で作る。コードが変数に
    残さない工程（トレンドを引いた画像と最小値フィルタ）は同じ呼び出しで計算し、
    それらがコードの保存した背景と補正後の画像を与えなくなれば図は作れない。
    """
    from matplotlib.patches import Circle
    from afm_nanofiber_analyzer.pipeline import ProcParams, build_stages
    from afm_nanofiber_analyzer.processed_image import ProcessedImage
    text = _TOPHAT_TEXT[lang]
    se, size = _tophat_element()
    rng = np.random.default_rng(0)
    shape = (160, 360)
    rr, cc = np.mgrid[0:shape[0], 0:shape[1]].astype(float)
    thin_x = 90
    mid_x, mid_sigma = 170, 7.0
    blob_x, blob_half = 275, 30
    row = shape[0] // 2
    substrate = 0.03 * cc + 0.02 * rr + 1.5 * ((cc - 180.0) / 180.0) ** 2
    # A narrow fiber, a fiber close to the disk's width (both of the same
    # height and the same Gaussian form), and a round aggregate on the dashed
    # row, wider than the disk.
    # 細い繊維、円盤に近い太さの繊維（高さも形も同じガウス形）、破線の行の上にある
    # 円盤より広い丸い凝集体。
    blob = np.hypot((rr - row) / 32.0, (cc - blob_x) / float(blob_half))
    objects = (2.0 * np.exp(-(cc - thin_x) ** 2 / (2 * 3.0 ** 2))
               + 2.0 * np.exp(-(cc - mid_x) ** 2 / (2 * mid_sigma ** 2))
               + 3.0 / (1.0 + np.exp((blob - 1.0) * 15.0)))
    height = substrate + objects + rng.normal(0.0, 0.05, shape)
    calibrator = build_stages(ProcParams(bg_method="tophat")).bg_calibrator
    image = ProcessedImage(original_AFM=height, name="tophat")
    calibrator(image)
    trend = calibrator._fit_trend_surface(height, np.ones(shape, dtype=bool))
    detrended = height - trend
    eroded = cv2.erode(detrended.astype(np.float32), se).astype(np.float64)
    opened = cv2.dilate(eroded.astype(np.float32), se).astype(np.float64)
    calibrated = height[1:, 1:] - calibrator.bg_sm[1:, 1:]
    calibrated -= np.median(calibrated)
    # The panels are the code's own steps: the minimum then the maximum filter
    # is the opening the code makes, and the steps give its background and
    # calibrated image.
    # 各パネルはコード自身の工程である。最小値フィルタの後に最大値フィルタをかけたものが
    # コードのオープニングで、各工程はコードの背景と補正後の画像を与える。
    if not (np.array_equal(opened, _tophat_open(detrended, se))
            and np.allclose(opened + trend, calibrator.bg_open)
            and np.allclose(calibrated, image.calibrated_image)):
        raise RuntimeError("the tophat step figure no longer matches BGCalibrator._call_tophat")
    x = np.arange(shape[1])
    # The plot titles state: the minimum filter removes the narrow fiber, cuts
    # the top of the fiber close to the disk's width and the edges of the
    # aggregate; the maximum filter restores the aggregate's edges but neither
    # the narrow fiber nor that top. In the result the narrow fiber keeps
    # nearly its height, the other fiber comes out lower, and the aggregate is
    # almost gone, its edges included.
    # グラフの題が述べること：最小値フィルタは細い繊維を消し、円盤に近い太さの繊維の上の部分と
    # 凝集体の縁を削る。最大値フィルタは凝集体の縁を戻すが、細い繊維もその上の部分も戻さない。
    # 結果では細い繊維はほぼ元の高さで残り、もう 1 本は低くなって残り、凝集体は縁も含めてほぼ消える。
    def above_beside(values, cx, offset, shift=0):
        # Height at an object's centre above the substrate `offset` away.
        # 物体の中心の高さの、offset だけ離れた基板からの高さ。
        line = values[row - shift]
        return line[cx - shift] - np.median(line[[cx - shift - offset, cx - shift + offset]])
    mid_off = int(3 * mid_sigma) + size
    mid_height = above_beside(detrended, mid_x, mid_off)
    interior = np.abs(x - blob_x) < blob_half - 15
    edge = blob_x - blob_half + 5
    rim = ((np.abs(x - blob_x) >= blob_half - 15) & (np.abs(x - blob_x) <= blob_half + 20))[1:]
    if not (above_beside(eroded, thin_x, size) < 0.15
            and above_beside(opened, thin_x, size) < 0.2
            and calibrated[row - 1, thin_x - 1] > 1.6
            and 0.1 < above_beside(eroded, mid_x, mid_off) / mid_height < 0.5
            and 0.1 < above_beside(opened, mid_x, mid_off) / mid_height < 0.5
            and 0.5 < above_beside(calibrated, mid_x, mid_off, shift=1) / mid_height < 0.9
            and detrended[row, edge] - eroded[row, edge] > 1.5
            and opened[row, edge] - eroded[row, edge] > 1.5
            and above_beside(opened, blob_x, blob_half + size) > 1.5
            and np.abs(calibrated[row - 1, interior[1:]]).max() < 0.3
            and np.abs(calibrated[row - 1, rim]).max() < 0.25):
        raise RuntimeError("the tophat step figure no longer matches its labels")
    # The three cyan circles of c are the disk at the image's scale: the one
    # on the narrow fiber reaches the substrate beside it, the one on the
    # fiber close to the disk's width rests on its flanks above the substrate,
    # and the one in the aggregate lies wholly on it.
    # c の水色の円 3 つは画像と同じ縮尺の円盤である。細い繊維の上の円は横の基板まで届き、
    # 円盤に近い太さの繊維の上の円は基板より上の裾に乗り、凝集体の中の円は全体が凝集体に乗る。
    half = size // 2
    disk = se.astype(bool)
    circle_x = (thin_x, mid_x, blob_x)

    def under_disk(cx):
        return objects[row - half:row + half + 1, cx - half:cx + half + 1][disk]
    if not (disk.shape == (size, size) and under_disk(thin_x).min() < 0.1
            and under_disk(mid_x).min() > 0.3 and under_disk(blob_x).min() > 1.5):
        raise RuntimeError("the tophat step figure no longer matches its labels")

    with plt.rc_context(_font_context(lang)):
        fig = plt.figure(figsize=(16.0, 25.0))
        grid = fig.add_gridspec(7, 2, width_ratios=(1.0, 2.4), wspace=0.12, hspace=0.5,
                                left=0.03, right=0.99, top=0.955, bottom=0.025)
        # One row per step, as in the trendfill figure: the image on the left,
        # and that image read along its dashed row on the right, in green.
        # Grey is the earlier step the row is compared with. The original, the
        # trend and the background share one colour scale; the detrended steps
        # share another.
        # trendfill の図と同じく 1 行が 1 工程で、左が画像、右がその画像を破線の行に
        # 沿って読んだもの（緑）である。灰色は比べる前の工程である。元の高さ・トレンド・
        # 背景は同じ色の目盛りで、トレンドを引いた後の工程は別の同じ目盛りで描く。
        shading = dict(cmap=_HEIGHT_CMAP, vmin=float(height.min()), vmax=float(height.max()))
        flat = dict(cmap=_HEIGHT_CMAP, vmin=-0.4, vmax=3.4)
        steps = (
            (height, shading, "s_a"), (trend, shading, "s_b"), (detrended, flat, "s_c"),
            (eroded, flat, "s_d"), (opened, flat, "s_e"),
            (calibrator.bg_open, shading, "s_f"), (calibrated, flat, "s_g"),
        )
        plots = []
        for i, (image_, kind, key) in enumerate(steps):
            ax = fig.add_subplot(grid[i, 0])
            # Square pixels, so the disk's circles in c stay round.
            # 画素を正方形にして、c の円盤の円が丸く見えるようにする。
            ax.imshow(image_, aspect="equal", **kind)
            ax.axhline(row - (1 if key == "s_g" else 0), ls="--", color=_SECTION_COLOUR,
                       lw=2.0)
            ax.set_xticks([])
            ax.set_yticks([])
            title = text[key]
            if key == "s_c":
                title = title % size
                for cx in circle_x:
                    ax.add_patch(Circle((cx, row), size / 2.0, fill=False,
                                        ec=_MASK_COLOUR, lw=2.5))
            ax.set_title(title, fontsize=12, loc="left")
            ax = fig.add_subplot(grid[i, 1], sharex=plots[0] if plots else None)
            ax.set_title(text[key + "_plot"], fontsize=12, loc="left")
            ax.set_ylabel(text["height"], fontsize=12)
            plots.append(ax)
        level_range = (float(height.min()) - 0.5, float(height.max()) + 0.5)
        pairs = (
            (None, height[row], text["original"], level_range),
            (height[row], trend[row], text["trend"], level_range),
            (None, detrended[row], None, (-1.1, 3.9)),
            (detrended[row], eroded[row], text["s_eroded"], (-1.1, 3.9)),
            (detrended[row], opened[row], text["s_opened"], (-1.1, 3.9)),
            (height[row], calibrator.bg_open[row], text["s_background"], level_range),
            (None, calibrated[row - 1], None, (-1.1, 3.9)),
        )
        grey_labels = (None, text["s_grey_a"], None, text["s_grey_c"], text["s_grey_c"],
                       text["s_grey_a"], None)
        for ax, (grey, green, label, ylim), grey_label in zip(plots, pairs, grey_labels):
            xs = x if green.size == x.size else x[1:]
            if grey is not None:
                ax.plot(x, grey, color="0.65", lw=1.2, label=grey_label)
            ax.plot(xs, green, color=_SECTION_COLOUR, lw=1.8, label=label)
            ax.set_ylim(*ylim)
            if label is not None:
                ax.legend(fontsize=11, loc="upper left")
        # Name the objects once, on the first detrended row, and draw at each
        # circle of the image a line as wide as the circle at the opening there:
        # the height the disk pushed up from below leaves as background. The disk centred on the circle can stop a little
        # lower than that, where noise lets another disk covering the point
        # stop higher, so the line takes the opening, not the erosion.
        # 物体の名前はトレンドを引いた最初の行に一度だけ書く。画像の各円の位置には、円と同じ
        # 幅の線を、そこでのオープニングの高さに描く。これは、下から当てた円盤が背景として
        # 残す高さである。円を中心にした円盤は、それより少し低く止まることが
        # ある。その点を覆う別の円盤がノイズのせいで高く止まる場合で、そのため線は収縮ではなく
        # オープニングの値を取る。
        ax = plots[2]
        for c, key, y in ((thin_x, "s_fiber", 2.3), (mid_x, "s_thick", 2.3),
                          (blob_x, "s_blob", 2.85)):
            ax.text(c, y, text[key], fontsize=11, ha="center", va="bottom")
        for cx in circle_x:
            ax.plot([cx - size / 2.0, cx + size / 2.0], [opened[row, cx]] * 2,
                    color=_MASK_COLOUR, lw=5.0, solid_capstyle="butt", zorder=5)
        plots[-1].axhline(0.0, color="0.6", lw=1.0)
        plots[-1].set_xlabel(text["xlabel_row"], fontsize=12)
        plots[-1].set_xlim(0, x[-1])
        fig.suptitle(text["s_title"], fontsize=14, y=0.99)
        fig.savefig(path, dpi=80, bbox_inches="tight", pad_inches=0.05)
        plt.close(fig)


def _draw_tophat_tilt(path, lang):
    """
    Draw what opening a tilted image as it is does to fibers and the uphill edge.
    傾いた画像をそのままオープニングしたとき、繊維と上り側の縁に起きることを描く。

    Notes
    -----
    Panel a opens the tilted image as it is; panel b is the real
    `BGCalibrator` with ``bg_method='tophat'``, which removes the trend before
    opening. Both subtract the opened background before smoothing
    (`BGCalibrator.bg_open`), so the panels differ only in the trend removal.
    The image is constant along Y, so on the dashed row each disk is a flat
    bar of its diameter, at the height of the OpenCV erosion at its centre;
    the bars drawn in panels c and d are the ones that set the opening there.
    パネル a は傾いた画像をそのままオープニングし、パネル b は ``bg_method='tophat'``
    の実際の `BGCalibrator` で、オープニングの前にトレンドを引く。どちらも平滑化の前の
    背景（`BGCalibrator.bg_open`）を引くので、違いはトレンドの除去だけである。
    画像は Y 方向に一定なので、破線の行では各円盤は直径の長さの平らな板になり、
    その高さは中心での OpenCV の収縮の値である。パネル c と d に描く板は、その位置の
    オープニングを決める板である。
    """
    import matplotlib.patheffects as pe
    from afm_nanofiber_analyzer.pipeline import ProcParams, build_stages
    from afm_nanofiber_analyzer.processed_image import ProcessedImage
    text = _TOPHAT_TEXT[lang]
    se, size = _tophat_element()
    radius = size // 2
    shape = (160, 256)
    slope = 0.1
    fiber_x = (85, 165)
    xx = np.tile(np.arange(shape[1], dtype=float), (shape[0], 1))
    height = slope * xx
    for c in fiber_x:
        height = height + 2.0 * np.exp(-(xx - c) ** 2 / (2 * 3.0 ** 2))
    as_is = height - _tophat_open(height, se)
    image = ProcessedImage(original_AFM=height, name="tilt")
    calibrator = build_stages(ProcParams(bg_method="tophat")).bg_calibrator
    calibrator(image)
    code = height - calibrator.bg_open
    row = shape[0] // 2
    z = height[row]
    opening = _tophat_open(height, se)[row]
    erosion = cv2.erode(height.astype(np.float32), se).astype(np.float64)[row]
    end = shape[1] - 1
    x0 = fiber_x[0]
    # The bar that sets the opening at the fiber's top: the highest of the bars
    # covering it.
    # 繊維の頂上でオープニングを決める板。そこを覆う板のうちいちばん高いもの。
    covering = np.arange(x0 - radius, x0 + radius + 1)
    fiber_bar = int(covering[np.argmax(erosion[covering])])
    # The figure states: the opening reproduces the slope away from fibers and
    # edges; under a fiber it stops above the substrate below it; at the uphill
    # edge the highest bar is centred on the edge and sits at the slope's height
    # one radius inside, so a band is left there; removing the trend first, as
    # the code does, leaves neither the band nor the lower fibers.
    # 図が述べること：繊維と縁から離れた所ではオープニングは坂を再現する。繊維の
    # 下では真下の基板より高い位置で止まる。上り側の縁では、いちばん高い板は中心が
    # 縁にあり、縁から半径だけ内側の坂の高さにあるので、そこに帯が残る。コードの
    # ように先にトレンドを引けば、帯も繊維が低く出ることも無い。
    edge = slice(end - radius + 1, end + 1)
    peaks = slice(60, 190)
    if not (np.abs(opening[20:60] - slope * np.arange(20, 60)).max() < 1e-3
            and opening[x0] == erosion[fiber_bar] and opening[x0] > slope * x0 + 0.5
            and abs(opening[end] - erosion[end]) < 1e-6
            and abs(opening[end] - slope * (end - radius)) < 1e-3
            and as_is[row, edge].max() > 0.8 and np.abs(code[row, edge]).max() < 0.1
            and as_is[row, peaks].max() < 0.8 * code[row, peaks].max()):
        raise RuntimeError("the tophat tilt figure no longer matches its labels")

    outline = [pe.withStroke(linewidth=4, foreground="white")]
    x = np.arange(shape[1])

    def bar(ax, centre, label, xy_text, ha):
        level = erosion[centre]
        lo, hi = centre - radius, centre + radius
        inside_hi = min(hi, end)
        ax.plot([lo, inside_hi], [level, level], color=_TOPHAT_BG_COLOUR, lw=7,
                solid_capstyle="butt", zorder=5)
        if hi > end:
            ax.plot([end, hi], [level, level], color=_TOPHAT_BG_COLOUR, lw=3, ls=(0, (3, 2)),
                    zorder=5)
        ax.annotate("", xy=(centre, level - 0.05), xytext=(centre, level - 0.9),
                    arrowprops=dict(arrowstyle="-|>", color=_TOPHAT_BG_COLOUR, lw=2.2))
        ax.text(*xy_text, label, color=_TOPHAT_BG_COLOUR, fontsize=12, ha=ha, va="center",
                path_effects=outline, zorder=6)

    with plt.rc_context(_font_context(lang)):
        fig = plt.figure(figsize=(15.0, 14.0))
        grid = fig.add_gridspec(3, 2, height_ratios=(1.0, 1.0, 0.8))
        for col, (image_, title) in enumerate(((as_is, "tilt_a"), (code, "tilt_b"))):
            ax = fig.add_subplot(grid[0, col])
            ax.imshow(image_, cmap=_HEIGHT_CMAP, vmin=-0.3, vmax=2.3)
            ax.axhline(row, ls="--", **_section_style())
            ax.set_title(text[title], fontsize=13, loc="left")
            ax.text(shape[1] - 4, 8, text["uphill"], color="black", fontsize=12, ha="right",
                    va="top", path_effects=outline)
            ax.set_xticks([])
            ax.set_yticks([])
        fig.axes[0].annotate(text["band"], xy=(end - radius / 2.0, row + 30),
                             xytext=(end - size * 1.6, row + 55), fontsize=13,
                             color="black", fontweight="bold", path_effects=outline,
                             arrowprops=dict(arrowstyle="-|>", color=_MASK_COLOUR, lw=2.4))

        # c: around the first fiber.
        # c: 1 本目の繊維のまわり。
        ax = fig.add_subplot(grid[1, 0])
        window = slice(48, 126)
        bottom = slope * window.start - 1.2
        ax.fill_between(x[window], bottom, z[window], color="0.85")
        ax.plot(x[window], z[window], color="black", lw=2.0, label=text["original"])
        ax.plot(x[window], slope * x[window], color="0.45", lw=1.5, ls=":",
                label=text["substrate"])
        ax.plot(x[window], opening[window], color=_TOPHAT_BG_COLOUR, lw=2.5,
                label=text["opening"])
        bar(ax, 62, text["slope_bar"], (50, slope * 62 + 1.6), "left")
        bar(ax, fiber_bar, text["fiber_bar"], (fiber_bar + radius + 2, erosion[fiber_bar] - 0.6),
            "left")
        ax.set_xlim(window.start, window.stop - 1)
        ax.set_ylim(bottom, slope * window.stop + 2.6)
        ax.set_title(text["tilt_c"], fontsize=13, loc="left")
        ax.set_xlabel(text["xlabel"], fontsize=12)
        ax.set_ylabel(text["height"], fontsize=12)
        ax.legend(fontsize=11, loc="upper left")

        # d: the uphill edge; the disk centred on the edge reaches outside.
        # d: 上り側の縁。中心が縁にある円盤は画像の外へはみ出す。
        ax = fig.add_subplot(grid[1, 1])
        lo = end - 2 * size
        window = slice(lo, end + 1)
        bottom = slope * lo - 1.2
        ax.fill_between(x[window], bottom, z[window], color="0.85")
        ax.plot(x[window], z[window], color="black", lw=2.0)
        ax.plot(x[window], opening[window], color=_TOPHAT_BG_COLOUR, lw=2.5)
        ax.fill_between(x[edge], opening[edge], z[edge], color=_TOPHAT_RAW_COLOUR, alpha=0.35,
                        lw=0)
        ax.axvline(end + 0.5, color="black", lw=1.5, ls="--")
        ax.text(end + 1.5, slope * lo + 0.2, text["image_edge"], fontsize=12, ha="left",
                va="bottom")
        bar(ax, end, text["edge_bar"], (end - radius - 2, erosion[end] - 2.2), "right")
        ax.annotate(text["gap"], xy=(end - 3, (opening[end] + z[end]) / 2.0),
                    xytext=(end - size - 6, z[end] + 1.2), fontsize=12,
                    color=_TOPHAT_RAW_COLOUR, fontweight="bold", path_effects=outline,
                    arrowprops=dict(arrowstyle="-|>", color=_TOPHAT_RAW_COLOUR, lw=2.0))
        ax.set_xlim(lo, end + radius + 14)
        ax.set_ylim(bottom, slope * end + 2.6)
        ax.set_title(text["tilt_d"], fontsize=13, loc="left")
        ax.set_xlabel(text["xlabel"], fontsize=12)

        # e: what is left after subtraction, both ways.
        # e: 引いた後に残る高さを両方の場合で。
        ax = fig.add_subplot(grid[2, :])
        ax.plot(x, as_is[row], color=_TOPHAT_RAW_COLOUR, lw=2.5, label=text["no_detrend"])
        ax.plot(x, code[row], color=_TOPHAT_BG_COLOUR, lw=2.5, ls="--", label=text["detrend"])
        ax.axvspan(end - radius + 0.5, end, color="0.88", zorder=0)
        ax.text(end - radius - 3, 1.6, text["edge_zone"], fontsize=11, ha="right",
                va="center")
        peak = int(np.argmax(as_is[row, peaks])) + peaks.start
        ax.annotate(text["lower_fiber"], xy=(peak + 2, as_is[row, peak]),
                    xytext=(peak + 18, 1.05), fontsize=12, color=_TOPHAT_RAW_COLOUR,
                    fontweight="bold",
                    arrowprops=dict(arrowstyle="-|>", color=_TOPHAT_RAW_COLOUR, lw=2.0))
        ax.set_xlim(0, end)
        ax.set_xlabel(text["xlabel"], fontsize=12)
        ax.set_ylabel(text["residual"], fontsize=12)
        ax.set_title(text["tilt_e"], fontsize=13, loc="left")
        ax.legend(fontsize=12, loc="upper left")
        fig.suptitle(text["tilt_title"], fontsize=14)
        fig.tight_layout(rect=(0, 0, 1, 0.97))
        fig.savefig(path, dpi=80, bbox_inches="tight", pad_inches=0.05)
        plt.close(fig)


# Colours of the skeleton-cleanup figures (§3.3-§3.8). Each keeps one meaning
# within a figure: blue a skeleton pixel, magenta a pixel the step removes,
# cyan a region the skeleton encloses. The height images under them are grey,
# so no overlay colour has to compete with a warm colour scale.
# 細線化の掃除の図（§3.3〜§3.8）の色。1 つの図の中では 1 つの意味だけを持たせる。
# 青はスケルトンの画素、マゼンタはその処理が取り除く画素、水色はスケルトンが
# 囲む領域。下に敷く高さ画像は灰色なので、重ねる色が暖色の目盛りと競合しない。
_SKEL_COLOUR = "#1f5fbf"
_CUT_COLOUR = "#d81b60"
_LOW_BP_COLOUR = "#e07b00"
_HIGH_BP_COLOUR = "#1fa84f"
_ENCLOSED_COLOUR = "#00c8ff"
_RING_COLOUR = "#ffd400"
_END_COLOUR = "#e07b00"
_BRANCH_COLOUR = "#1fa84f"
_THIN_MASK_COLOUR = "#c4c4c4"

_THIN_EXAMPLE_TEXT = {
    "en": dict(
        title="skimage.morphology.thin peels the mask one layer per iteration",
        a="a  The mask: a band %d px wide,\na hole of %d px, a bump %d px long",
        b="b  After iteration 1: one layer peeled from\nthe top and bottom edges and both ends",
        c="c  After iteration 2:\none more layer peeled",
        d="d  After iteration 3 = the skeleton (iteration 4 removes nothing, and thinning stops)",
        middle="runs along the middle row\n(the medial axis)",
        bump="bump → a line sticking out\npruned in §3.3 and §3.5",
        hole="hole → a ring around it\ncollapsed in §3.4",
        ends="each end shrinks by %d px and stops at 1 px wide",
        legend="light grey: the mask   blue: pixels still there   "
               "magenta outline: pixels peeled in that iteration"),
    "ja": dict(
        title="skimage.morphology.thin は、反復 1 回ごとにマスクを外側から 1 層ずつはがす",
        a="a  元のマスク：幅 %d 画素の帯、%d 画素の穴、%d 画素の出っ張り",
        b="b  反復 1 の後：上下の縁と両端から 1 層ずつはがれる",
        c="c  反復 2 の後：さらに 1 層はがれる",
        d="d  反復 3 の後 ＝ スケルトン（反復 4 では何も消えず、終わる）",
        middle="帯の真ん中の行を通る\n（中心軸）",
        bump="出っ張り → 突き出た線\n§3.3・§3.5 で刈る",
        hole="穴 → 囲む輪\n§3.4 でつぶす",
        ends="両端は %d 画素ずつ縮み、幅 1 画素で止まる",
        legend="薄い灰：元のマスク　　青：残っている画素　　マゼンタの枠：その反復ではがれた画素"),
}


def _thin_example_scene():
    """
    The mask of the thinning example of §3.2 and the positions its labels name.
    §3.2 の細線化の例のマスクと、図の文が指す位置。

    Returns ``(mask, band_rows, band_cols, bump, hole)``: a band five pixels
    wide with a one-pixel hole, and a bump two pixels long on its upper edge,
    set away from the image border so there is room for the labels.
    ``(mask, band_rows, band_cols, bump, hole)`` を返す。幅 5 画素の帯に 1 画素の
    穴と、上の辺から 2 画素突き出た出っ張りを付けたもの。図の文を置く余白が
    できるよう、画像の縁から離して置く。
    """
    mask = np.zeros((16, 32), dtype=bool)
    band_rows, band_cols = (6, 11), (6, 26)
    mask[band_rows[0]:band_rows[1], band_cols[0]:band_cols[1]] = True
    bump = (slice(4, 6), 11)
    mask[bump] = True
    hole = (8, 18)
    mask[hole] = False
    return mask, band_rows, band_cols, bump, hole


def _draw_thin_example(path, lang):
    """
    Draw `skimage.morphology.thin` peeling a band with a hole and a bump, iteration by iteration.
    穴と出っ張りのある帯を `skimage.morphology.thin` がはがしていく様子を、反復ごとに描く。

    Notes
    -----
    The intermediate states are `skimage.morphology.thin` stopped after 1, 2
    and 3 iterations with ``max_num_iter``. The figure is built only when they
    show what the panel titles say (one layer from the top and bottom edges and
    both ends in iteration 1, the skeleton after iteration 3 and nothing removed
    in iteration 4) and the skeleton shows the four properties the text of §3.2
    reads from it.
    途中の状態は、`skimage.morphology.thin` を ``max_num_iter`` で 1・2・3 回の反復で
    止めたものである。各コマの題が述べること（反復 1 で上下の縁と両端から 1 層、
    反復 3 の後がスケルトン、反復 4 では何も消えない）と、§3.2 の本文がこの例から
    読み取る 4 つの性質がスケルトンに表れているときだけ図を作る。
    """
    from matplotlib.patches import Rectangle
    text = _THIN_EXAMPLE_TEXT[lang]
    mask, band_rows, band_cols, bump, hole = _thin_example_scene()
    steps = [mask] + [thin(mask, max_num_iter=k) for k in (1, 2, 3, 4)]
    skel = steps[3]
    middle = (band_rows[0] + band_rows[1] - 1) // 2
    hr, hc = hole
    ring = [(hr - 1, hc), (hr + 1, hc), (hr, hc - 1), (hr, hc + 1)]
    bump_rows = range(bump[0].start, bump[0].stop)
    bump_col = bump[1]
    hole_size = int((~mask[band_rows[0]:band_rows[1], band_cols[0]:band_cols[1]]).sum())
    ends = imp_tools.endPoints(skel.astype(np.uint8)) > 0
    line_cols = np.flatnonzero(skel[middle])
    left_shrink = int(line_cols[0] - band_cols[0])
    right_shrink = int(band_cols[1] - 1 - line_cols[-1])
    elsewhere = skel.copy()
    elsewhere[middle] = False
    for pixel in ring:
        elsewhere[pixel] = False
    elsewhere[bump_rows[0]:middle, bump_col] = False
    # Iteration 1 peels one layer from the top and bottom edges and both ends of
    # the band, leaving the bump; iteration 2 leaves the skeleton and one pixel
    # below and to the right of the hole, which iteration 3 peels; iteration 4
    # changes nothing.
    # 反復 1 は、帯の上下の縁と両端から 1 層ずつはがし、出っ張りは残す。反復 2 の後
    # には、スケルトンと、穴の右下の 1 画素が残り、反復 3 がその画素をはがす。
    # 反復 4 は何も変えない。
    peeled_once = np.zeros_like(mask)
    peeled_once[band_rows[0] + 1:band_rows[1] - 1, band_cols[0] + 1:band_cols[1] - 1] = True
    peeled_once[bump_rows[0]:band_rows[0] + 1, bump_col] = True
    peeled_once[hole] = False
    peeled_twice = steps[3].copy()
    peeled_twice[hr + 1, hc + 1] = True
    if not (np.array_equal(steps[1], peeled_once)
            and not steps[3][hr + 1, hc + 1] and np.array_equal(steps[2], peeled_twice)
            and np.array_equal(steps[3], steps[4]) and np.array_equal(steps[3], thin(mask))):
        raise RuntimeError("the thinning example no longer matches its panel titles")
    # The text of §3.2 says: the line runs along the middle row of the band; the
    # one component stays one and the hole becomes a ring around it; the bump
    # leaves a line from its tip to the middle row; and both ends of the band
    # shrink until the line is one pixel wide.
    # §3.2 の本文：線は帯の真ん中の行を通る。1 つのかたまりは 1 つのまま残り、穴は
    # それを囲む輪になる。出っ張りは、その先端から真ん中の行まで線を残す。帯の
    # 両端は、線が幅 1 画素になるまで縮む。
    if not (cv2.connectedComponents(skel.astype(np.uint8))[0] == 2
            and not skel[hole] and all(skel[pixel] for pixel in ring)
            and skel[bump_rows[0]:middle, bump_col].all()
            and not elsewhere.any()
            and set(map(tuple, np.argwhere(ends))) == {
                (bump_rows[0], bump_col), (middle, int(line_cols[0])),
                (middle, int(line_cols[-1]))}
            and left_shrink == right_shrink > 0):
        raise RuntimeError("the thinning example no longer matches the text of §3.2")

    shape = mask.shape
    titles = (text["a"] % (band_rows[1] - band_rows[0], hole_size, len(bump_rows)),
              text["b"], text["c"], text["d"])
    with plt.rc_context(_font_context(lang)):
        # The last panel carries the labels, so it spans the width of the
        # three panels above it.
        # 文を書き込む最後のコマは、上の 3 つのコマの幅いっぱいに描く。
        fig = plt.figure(figsize=(21.0, 15.6))
        grid = fig.add_gridspec(2, 3, height_ratios=(1.0, 3.0), hspace=0.12, wspace=0.04)
        axes = [fig.add_subplot(grid[0, k]) for k in range(3)] + [fig.add_subplot(grid[1, :])]
        for k, (ax, title) in enumerate(zip(axes, titles)):
            ax.imshow(np.ones(shape), cmap="gray", vmin=0, vmax=1)
            _pixels(ax, mask, _THIN_MASK_COLOUR)
            _pixels(ax, steps[k], _SKEL_COLOUR)
            if k > 0:
                for r, c in np.argwhere(steps[k - 1] & ~steps[k]):
                    ax.add_patch(Rectangle((c - 0.42, r - 0.42), 0.84, 0.84, fill=False,
                                           ec=_CUT_COLOUR, lw=2.4))
            _pixel_panel(ax, shape, title, grid_colour="0.4")
            ax.title.set_fontsize(14 if k < 3 else 16)
        ax = axes[3]
        _label(ax, (0.3, 1.6), text["middle"], fontsize=16)
        _arrow(ax, (3.5, 2.6), (line_cols[0] + 1.0, middle - 0.4))
        _label(ax, (bump_col + 2.0, 1.6), text["bump"], fontsize=16)
        _arrow(ax, (bump_col + 1.8, 2.6), (bump_col + 0.3, bump_rows[0] - 0.4))
        _label(ax, (hc + 3.0, 1.6), text["hole"], fontsize=16)
        _arrow(ax, (hc + 2.8, 2.6), (hc + 0.4, hr - 1.5))
        centre = (band_cols[0] + band_cols[1] - 1) / 2.0
        _label(ax, (centre, 13.8), text["ends"] % left_shrink, ha="center", fontsize=16)
        _arrow(ax, (centre - 6.0, 13.2), (band_cols[0] + (left_shrink - 1) / 2.0, middle + 0.4))
        _arrow(ax, (centre + 6.0, 13.2),
               (band_cols[1] - 1 - (right_shrink - 1) / 2.0, middle + 0.4))
        fig.suptitle(text["title"], fontsize=18, y=0.95)
        fig.text(0.5, 0.08, text["legend"], ha="center", va="top", fontsize=15)
        fig.savefig(path, dpi=70, bbox_inches="tight", pad_inches=0.05)
        plt.close(fig)


_SKELETON_TEXT = {
    "en": dict(
        br_title="Branch pruning decided by branch-point height (§3.3)",
        br_a="a  Branch points split by height\n(bp_height = %g nm)\nset_low_bp_coor → _coor_low_bps, _coor_high_bps",
        br_b="b  From each endpoint inside a range,\nwalk at most %d steps (branch_length)\n"
             "get_close_eps → the endpoints; track_branches → the walks",
        br_c="c  Branches removed, then thinned again\nprune_branches → nobranch_image\n"
             "skeletonize(nobranch_image) → _nobranch_skeleton_image",
        low_bp="low branch point\n%.1f nm < %g nm", high_bp="high branch point\n%.1f nm ≥ %g nm",
        box="endpoints are searched for only\ninside this range (about %d px\naround the low branch point)",
        reach_low="reaches the low\nbranch point\n→ removed",
        dead_end="dead end before any\nbranch point → removed",
        touch_high="touches the high\nbranch point\n→ kept",
        crossing="crossing of\n2 fibers\n(heights\nadd up)",
        legend_skel="skeleton", legend_cut="removed",
        sl_title="Why loops are collapsed (§3.4): a loop splits one fiber into several "
                 "(part of %s)",
        sl_height="Height after background correction\n(nothing drawn)",
        sl_colorbar="height (nm)",
        sl_mask="Mask from binarization (white: fiber)\nwith a hole inside the fiber",
        sl_a="a  Skeleton with the loop kept\n(max_loop_area = 0): %d branch points",
        sl_b="b  a cut at the branch points and\ntraced (§4.1): %d separate fibers",
        sl_c="c  Loop collapsed (default settings):\none line, %d fiber",
        sl_piece="fiber %d",
        sl_legend="green line: mask edge\nblue: skeleton\nblack box: branch point\n"
                  "magenta: pixels removed when cutting\n"
                  "other colours: pieces traced as\nseparate fibers (one colour each)\n\n"
                  "a–c are drawn over the height in grey",
        cn_title="Finding the hole a skeleton loop encloses (§3.4): "
                 "why the background is joined only up, down, left and right",
        cn_a="a  Up/down/left/right only (4-connected, what the code does):\n"
             "the inside is a region of its own and is found as a hole",
        cn_b="b  If diagonals were joined too (8-connected):\n"
             "the inside joins the outside and no hole is found",
        inside="inside", outside="outside",
        inside_joined="inside\n(same region\nas the outside)",
        leak="the two boxed background\npixels (one inside, one\noutside) touch at a corner\n"
             "between two blue pixels:\nhere the inside joins\nthe outside",
        cn_legend="blue: skeleton (one loop of diagonal steps)   "
                  "cyan: background region not touching the image edge (a hole)   "
                  "grey: background region touching the image edge",
        lp_title="Collapsing false loops (§3.4): the loop is filled only when its inside is "
                 "not far below the ridge",
        lp_a="A  A hole in the mask\ninside one fiber",
        lp_b="B  Two thin fibers crossing twice;\nthe enclosed inside is low",
        lp_c="C  Two fibers that touch twice\nwith a narrow gap between them",
        lp_before="before", lp_after="after",
        lp_ratio="inside median %.2f nm\nridge median %.2f nm\nratio %.2f %s %g\n→ %s",
        lp_fill="filled, thinned again", lp_keep="left as it is",
        lp_one="one line", lp_merged="the two fibers become one line\ndown the gap",
        lp_unchanged="unchanged",
        lp_legend="green: mask edge   blue: skeleton   cyan: enclosed region "
                  "(%d px or less)   yellow: the ridge around it",
        sp_title="Pruning short spurs (§3.5): decided by length only, heights are not used",
        sp_a="a  Walk from each endpoint to a junction",
        sp_b="b  After pruning",
        sp_short="%d px to a junction\n→ removed",
        sp_long="more than %d px\nwithout a junction\n→ kept",
        sp_border="endpoint within %d px\nof the image edge\n→ not walked, kept",
        sp_legend="grey: mask   blue: skeleton   magenta: removed   "
                  "the frame is the image edge",
        sm_title="Removing small components and rings (§3.7)",
        sm_a="a  Before", sm_b="b  After",
        sm_line="has endpoints,\n%d px → kept",
        sm_small="%d px < min_area = %d\n→ removed",
        sm_ring="no endpoint (closed ring)\n→ removed",
        sm_tail="a ring with a tail\nhas an endpoint → kept",
        sm_legend="blue: skeleton   orange: endpoint   magenta: removed",
        pt_title="Finding endpoints and branch points (§3.8): 3×3 templates",
        pt_end="Endpoint templates", pt_branch="Branch-point templates",
        pt_rot="×4: also turned by 90°, 180° and 270°",
        pt_key_1="skeleton pixel (1)", pt_key_0="background (0)", pt_key_2="either (2)",
        pt_key_c="the pixel being classified (centre)",
        pt_names=dict(endpoint1="continues straight down", endpoint2="continues diagonally",
                      endpoint_single="isolated pixel", vh_ybranch="Y shape",
                      diagonal_ybranch="Y shape, diagonal", vh_tbranch="T shape",
                      diagonal_tbranch="T shape, diagonal", vh_xbranch="cross",
                      diagonal_xbranch="cross, diagonal", square_branch="2×2 block"),
        pt_example="Applied to a skeleton (imp_tools.endPoints and imp_tools.branchedPoints)",
        pt_ep="endpoint", pt_bp="branch point"),
    "ja": dict(
        br_title="分岐点の高さで決める枝刈り（§3.3）",
        br_a="a  分岐点を高さで分ける\n（bp_height = %g nm）\nset_low_bp_coor → _coor_low_bps、_coor_high_bps",
        br_b="b  範囲の中の端点から、\n最大 %d 歩（branch_length）たどる\n"
             "get_close_eps → 範囲の中の端点、track_branches → 探索",
        br_c="c  刈った枝を引き、細線化し直した結果\nprune_branches → nobranch_image\n"
             "skeletonize(nobranch_image) → _nobranch_skeleton_image",
        low_bp="低い分岐点\n%.1f nm < %g nm", high_bp="高い分岐点\n%.1f nm ≥ %g nm",
        box="端点はこの範囲の中だけで\n探す（低い分岐点の\nまわり約 %d 画素）",
        reach_low="低い分岐点に\n着いた → 刈る",
        dead_end="分岐点に着く前に\n行き止まり → 刈る",
        touch_high="高い分岐点に触れた\n→ 残す",
        crossing="2 本の繊維の交差\n（高さが足される）",
        legend_skel="スケルトン", legend_cut="刈った画素",
        sl_title="輪をつぶす理由（§3.4）：輪があると 1 本の繊維がいくつにも分かれる"
                 "（%s の一部）",
        sl_height="背景補正後の高さ\n（何も描いていない）",
        sl_colorbar="高さ（nm）",
        sl_mask="二値化のマスク（白が繊維）\n繊維の中に穴がある",
        sl_a="a  輪を残したとき（max_loop_area = 0）の\nスケルトン：分岐点 %d 個",
        sl_b="b  a を分岐点で切ってたどると（§4.1）：\n別々の繊維 %d 本",
        sl_c="c  輪をつぶしたとき（既定の設定）：\n1 本の線、繊維 %d 本",
        sl_piece="繊維 %d",
        sl_legend="緑の線：マスクの縁\n青：スケルトン\n黒枠：分岐点\nマゼンタ：切ったときに消えた画素\n"
                  "ほかの色：別々の繊維として\nたどられる断片（1 色が 1 本）\n\n"
                  "a〜c は灰色の高さの上に描く",
        cn_title="スケルトンの輪が囲む穴の見つけ方（§3.4）：背景を上下左右だけでつなぐ理由",
        cn_a="a  上下左右だけでつなぐ（4 連結。コードの分け方）：\n"
             "内側が別のかたまりになり、穴として見つかる",
        cn_b="b  斜めもつないだとすると（8 連結）：\n"
             "内側が外側と同じかたまりになり、穴が見つからない",
        inside="内側", outside="外側",
        inside_joined="内側\n（外側と\n同じかたまり）",
        leak="黒枠の背景の 2 画素\n（内側と外側）が、\n青の 2 画素の間で\n"
             "角どうし触れる。\nここで内側と外側が\nつながる",
        cn_legend="青：スケルトン（斜めの段でつながった 1 本の輪）　"
                  "水色：画像の端に触れない背景のかたまり（穴）　"
                  "灰色：画像の端に触れる背景のかたまり",
        lp_title="偽物の輪をつぶす（§3.4）：内側が尾根より十分低くなければ塗りつぶす",
        lp_a="A  1 本の繊維の中の\nマスクの穴",
        lp_b="B  2 か所で交差する細い 2 本の繊維。\n囲まれた内側は低い",
        lp_c="C  2 か所で触れる 2 本の繊維。\n間に細い隙間がある",
        lp_before="前", lp_after="後",
        lp_ratio="内側の中央値 %.2f nm\n尾根の中央値 %.2f nm\n比 %.2f %s %g\n→ %s",
        lp_fill="塗りつぶして細線化し直す", lp_keep="そのまま残す",
        lp_one="1 本の線に戻る", lp_merged="2 本の繊維が、隙間の中を通る\n1 本の線にまとめられる",
        lp_unchanged="変わらない",
        lp_legend="緑：マスクの縁　青：スケルトン　水色：囲まれた領域（%d 画素以下）　"
                  "黄：そのまわりの尾根",
        sp_title="短いとげを刈る（§3.5）：長さだけで決め、高さは使わない",
        sp_a="a  端点から合流点までたどる",
        sp_b="b  刈った後",
        sp_short="%d 画素で合流点に着く\n→ 刈る",
        sp_long="%d 画素を超えても\n合流点に着かない\n→ 残す",
        sp_border="端点が画像の端から\n%d 画素以内\n→ たどらずに残す",
        sp_legend="灰色：マスク　青：スケルトン　マゼンタ：刈った画素　枠が画像の端",
        sm_title="小さなかたまりと輪を取り除く（§3.7）",
        sm_a="a  前", sm_b="b  後",
        sm_line="端点があり %d 画素\n→ 残る",
        sm_small="%d 画素 < min_area = %d\n→ 取り除く",
        sm_ring="端点が無い（閉じた輪）\n→ 取り除く",
        sm_tail="尾の付いた輪には\n端点がある → 残る",
        sm_legend="青：スケルトン　オレンジ：端点　マゼンタ：取り除いた画素",
        pt_title="端点と分岐点を見つける（§3.8）：3×3 のひな形",
        pt_end="端点のひな形", pt_branch="分岐点のひな形",
        pt_rot="×4：90 度・180 度・270 度回したものも使う",
        pt_key_1="スケルトンの画素（1）", pt_key_0="背景（0）", pt_key_2="どちらでもよい（2）",
        pt_key_c="調べる画素（中央）",
        pt_names=dict(endpoint1="真下に続く", endpoint2="斜めに続く",
                      endpoint_single="孤立した画素", vh_ybranch="Y 字形",
                      diagonal_ybranch="Y 字形（斜め）", vh_tbranch="T 字形",
                      diagonal_tbranch="T 字形（斜め）", vh_xbranch="十字形",
                      diagonal_xbranch="十字形（斜め）", square_branch="2×2 のかたまり"),
        pt_example="スケルトンに当てはめた例（imp_tools.endPoints と imp_tools.branchedPoints）",
        pt_ep="端点", pt_bp="分岐点"),
}


def _outline():
    """
    Path effect that keeps a label readable over any pixel.
    どの画素の上でも文字が読めるようにする縁取り。
    """
    import matplotlib.patheffects as pe
    return [pe.withStroke(linewidth=4, foreground="white")]


def _pixels(ax, pixels, colour, alpha=1.0):
    """
    Paint the nonzero pixels of an image in one colour.
    画像の非ゼロの画素を 1 色で塗る。
    """
    from matplotlib.colors import to_rgba
    layer = np.zeros(pixels.shape + (4,))
    layer[np.asarray(pixels) > 0] = to_rgba(colour, alpha)
    ax.imshow(layer, interpolation="nearest")


def _pixel_boxes(ax, pixels, colour, lw=2.0):
    """
    Outline the nonzero pixels of an image as squares.
    画像の非ゼロの画素を四角の枠で囲む。
    """
    from matplotlib.patches import Rectangle
    for r, c in np.argwhere(np.asarray(pixels) > 0):
        ax.add_patch(Rectangle((c - 0.5, r - 0.5), 1.0, 1.0, fill=False, ec=colour, lw=lw))


def _pixel_panel(ax, shape, title, grid_colour="0.6"):
    """
    Frame a panel that shows an image pixel by pixel, with a faint pixel grid.
    画像を画素ごとに見せるパネルを、薄い画素の格子とともに整える。
    """
    rows, cols = shape
    ax.vlines(np.arange(-0.5, cols), -0.5, rows - 0.5, color=grid_colour, lw=0.3, alpha=0.5)
    ax.hlines(np.arange(-0.5, rows), -0.5, cols - 0.5, color=grid_colour, lw=0.3, alpha=0.5)
    ax.set_xlim(-0.5, cols - 0.5)
    ax.set_ylim(rows - 0.5, -0.5)
    ax.set_xticks([])
    ax.set_yticks([])
    ax.set_title(title, fontsize=13, loc="left")


def _label(ax, xy, text, colour="black", ha="left", va="center", fontsize=12):
    """
    Write an outlined label at a data position.
    データ座標の位置に縁取りした文字を書く。
    """
    ax.text(xy[0], xy[1], text, color=colour, fontsize=fontsize, ha=ha, va=va,
            path_effects=_outline(), zorder=8)


def _arrow(ax, start, stop, colour="black"):
    """
    Draw an outlined arrow between two ``(col, row)`` positions.
    2 つの ``(列, 行)`` の位置の間に縁取りした矢印を描く。
    """
    import matplotlib.patheffects as pe
    ax.annotate("", xy=stop, xytext=start, zorder=7,
                arrowprops=dict(arrowstyle="-|>", color=colour, lw=2.4, mutation_scale=18,
                                path_effects=[pe.withStroke(linewidth=5, foreground="white")]))


def _run_skeletonizer(height, mask):
    """
    Run the real `Skeletonizer` at the default settings on a synthetic mask.
    合成のマスクに、既定の設定の実際の `Skeletonizer` をかける。

    The calibrated image is the synthetic height itself, so the heights the
    stage compares are the ones drawn.
    背景補正後の画像は合成の高さそのものなので、この処理が比べる高さは図に描く
    高さと同じである。
    """
    from afm_nanofiber_analyzer.pipeline import ProcParams, build_stages
    from afm_nanofiber_analyzer.processed_image import ProcessedImage
    skeletonizer = build_stages(ProcParams()).skeletonizer
    image = ProcessedImage(original_AFM=height, name="figure")
    image.calibrated_image = height
    image.binarized_image = mask.astype(np.uint8)
    skeletonizer(image)
    return skeletonizer, image


def _branch_walks(skeletonizer):
    """
    Repeat the walks of `Skeletonizer.track_branches`, keeping each walk's end.
    `Skeletonizer.track_branches` の探索を繰り返し、各探索の終わり方も残す。

    Returns one ``(rows, cols, outcome)`` per walked endpoint, with outcome
    ``"dead"``, ``"low"``, ``"high"`` or ``"long"``, and checks that the
    pruned walks give exactly the pixels the method returns.
    たどった端点ごとに ``(行, 列, 終わり方)`` を返す。終わり方は ``"dead"``・
    ``"low"``・``"high"``・``"long"`` のどれか。刈る探索の画素が、メソッドの返す
    画素とちょうど一致することを確かめる。
    """
    skeleton = skeletonizer._init_skeleton_image
    height, width = skeleton.shape
    low = np.zeros(skeleton.shape, dtype=bool)
    low[skeletonizer._coor_low_bps] = True
    high = np.zeros(skeleton.shape, dtype=bool)
    high[skeletonizer._coor_high_bps] = True
    bl = skeletonizer.branch_length

    def touches(mask, row, col):
        return bool(mask[max(0, row - 1): row + 2, max(0, col - 1): col + 2].any())

    walks = []
    for start_x, start_y in zip(*skeletonizer._coor_close_eps):
        if not (bl <= start_x <= height - bl and bl <= start_y <= width - bl):
            continue
        x, y = int(start_x), int(start_y)
        xtrack, ytrack, visited = [x], [y], {(x, y)}
        outcome = "long"
        for _ in range(bl):
            next_pixels = [
                (x + dx, y + dy)
                for dx in (-1, 0, 1) for dy in (-1, 0, 1)
                if (dx, dy) != (0, 0)
                and 0 <= x + dx < height and 0 <= y + dy < width
                and skeleton[x + dx, y + dy]
                and (x + dx, y + dy) not in visited
            ]
            if not next_pixels:
                outcome = "dead"
                break
            if touches(low, x, y):
                outcome = "low"
                break
            if touches(high, x, y):
                outcome = "high"
                break
            x, y = next_pixels[0]
            visited.add((x, y))
            xtrack.append(x)
            ytrack.append(y)
        walks.append((np.array(xtrack), np.array(ytrack), outcome))
    pruned = {(r, c) for xs, ys, how in walks if how in ("dead", "low") for r, c in zip(xs, ys)}
    returned = set(zip(*(a.tolist() for a in skeletonizer.track_branches())))
    if pruned != returned:
        raise RuntimeError("figure no longer matches Skeletonizer.track_branches")
    return walks


def _draw_branch_pruning(path, lang):
    """
    Draw how `Skeletonizer.track_branches` prunes branches by branch-point height.
    `Skeletonizer.track_branches` が分岐点の高さで枝を刈る様子を描く。

    Notes
    -----
    Two 6 nm fibers cross, so the crossing is higher than ``bp_height``; a low
    side ridge leaves a short branch at a low branch point, and a short
    isolated fragment lies near it. The stage is the real `Skeletonizer` at
    the default settings; the walks are repeated only to draw where each one
    ends (`_branch_walks`).
    高さ 6 nm の 2 本の繊維が交差するので、交差は ``bp_height`` より高い。低い
    わきの尾根が低い分岐点に短い枝を残し、その近くに短い切れ端がある。処理は既定の
    設定の実際の `Skeletonizer` で、探索は各探索の終わる所を描くためだけに繰り返す
    （`_branch_walks`）。
    """
    from matplotlib.patches import Rectangle
    from scipy.ndimage import maximum_filter
    text = _SKELETON_TEXT[lang]
    shape = (64, 72)
    height = (3.0 * _ridge(shape, (34, -10), (34, 82), 1.8)
              + 3.0 * _ridge(shape, (-10, 33), (42, 39), 1.8)
              + _ridge(shape, (34, 46), (26, 46), 1.2)
              + 3.0 * _ridge(shape, (43, 50), (43, 55), 1.2))
    mask = height > 1.0
    skeletonizer, _ = _run_skeletonizer(height, mask)
    init = skeletonizer._init_skeleton_image
    after = skeletonizer._nobranch_skeleton_image
    walks = _branch_walks(skeletonizer)
    outcomes = sorted(how for _, _, how in walks)
    low = list(zip(*skeletonizer._coor_low_bps))
    high = list(zip(*skeletonizer._coor_high_bps))
    # The labels name one low branch point, a crossing of high branch points,
    # one walk of each outcome drawn, and the dead-end fragment walked from
    # both of its ends.
    # 図の文は、低い分岐点 1 つ、高い分岐点からなる交差、描く各終わり方の探索、
    # 両端からたどられる行き止まりの切れ端を述べる。
    if not (len(low) == 1 and high and outcomes == ["dead", "dead", "high", "low"]):
        raise RuntimeError("the branch-pruning figure no longer matches its labels")
    k = skeletonizer.branch_length
    low_image = np.zeros(shape)
    low_image[skeletonizer._coor_low_bps] = 1.0
    reach = np.argwhere(maximum_filter(low_image, size=2 * k, mode="constant", cval=0) > 0)
    (r0, c0), (r1, c1) = reach.min(axis=0), reach.max(axis=0)
    removed = (init > 0) & (after == 0)

    rows, cols = slice(12, 52), slice(22, 66)
    view = (rows.stop - rows.start, cols.stop - cols.start)
    dr, dc = rows.start, cols.start
    shown = dict(cmap="gray", vmin=0.0, vmax=1.1 * float(height.max()), interpolation="nearest")
    with plt.rc_context(_font_context(lang)):
        fig, axes = plt.subplots(1, 3, figsize=(18.0, 6.6))
        for ax, title in zip(axes, (text["br_a"] % skeletonizer.bp_height, text["br_b"] % k,
                                    text["br_c"])):
            ax.imshow(height[rows, cols], **shown)
            _pixel_panel(ax, view, title)

        ax = axes[0]
        _pixels(ax, init[rows, cols], _SKEL_COLOUR)
        for (r, c), colour in [(p, _LOW_BP_COLOUR) for p in low] + [(p, _HIGH_BP_COLOUR)
                                                                    for p in high]:
            ax.add_patch(Rectangle((c - dc - 0.5, r - dr - 0.5), 1, 1, color=colour, zorder=5))
        ax.add_patch(Rectangle((c0 - dc - 0.5, r0 - dr - 0.5), c1 - c0 + 1, r1 - r0 + 1,
                               fill=False, ec=_LOW_BP_COLOUR, lw=2.2, ls="--", zorder=6))
        (lr, lc), (hr, hc) = low[0], high[0]
        _label(ax, (lc - dc + 1.5, lr - dr - 2.5),
               text["low_bp"] % (height[lr, lc], skeletonizer.bp_height), _LOW_BP_COLOUR,
               va="bottom")
        _label(ax, (hc - dc - 2.0, hr - dr + 3.0),
               text["high_bp"] % (height[hr, hc], skeletonizer.bp_height), _HIGH_BP_COLOUR,
               ha="right", va="top")
        _label(ax, (hc - dc - 2.0, hr - dr - 6.0), text["crossing"], ha="right")
        _label(ax, (c1 - dc + 0.5, r0 - dr - 1.0), text["box"] % k, _LOW_BP_COLOUR,
               ha="right", va="bottom", fontsize=11)

        ax = axes[1]
        _pixels(ax, init[rows, cols] & ~removed[rows, cols], _SKEL_COLOUR)
        _pixels(ax, removed[rows, cols], _CUT_COLOUR)
        ax.add_patch(Rectangle((c0 - dc - 0.5, r0 - dr - 0.5), c1 - c0 + 1, r1 - r0 + 1,
                               fill=False, ec=_LOW_BP_COLOUR, lw=2.2, ls="--", zorder=6))
        labelled = set()
        for xs, ys, how in walks:
            if how in labelled:
                continue
            labelled.add(how)
            start = (ys[0] - dc, xs[0] - dr)
            stop = (ys[-1] - dc, xs[-1] - dr)
            _arrow(ax, start, stop)
            if how == "dead":
                _label(ax, (min(start[0], stop[0]) - 0.5, start[1] + 2.0), text["dead_end"],
                       _CUT_COLOUR, va="top")
            elif how == "low":
                _label(ax, (start[0] + 1.5, start[1] - 0.5), text["reach_low"], _CUT_COLOUR,
                       va="top")
            else:
                _label(ax, (start[0] - 1.5, start[1] + 1.0), text["touch_high"],
                       _SKEL_COLOUR, ha="right", va="top")

        ax = axes[2]
        _pixels(ax, after[rows, cols], _SKEL_COLOUR)
        _pixel_boxes(ax, removed[rows, cols], _CUT_COLOUR)
        handles = [Rectangle((0, 0), 1, 1, color=_SKEL_COLOUR),
                   Rectangle((0, 0), 1, 1, fill=False, ec=_CUT_COLOUR, lw=2.0)]
        ax.legend(handles, [text["legend_skel"], text["legend_cut"]], fontsize=11,
                  loc="lower left")
        fig.suptitle(text["br_title"], fontsize=15)
        fig.tight_layout(rect=(0, 0, 1, 0.92))
        fig.savefig(path, dpi=80, bbox_inches="tight", pad_inches=0.05)
        plt.close(fig)


# One colour per traced piece in the loop-split figure; none of them is the
# blue, green, magenta or cyan the other skeleton figures give a meaning.
# 輪で分かれる図の、たどった断片ごとの色。どれも、ほかの細線化の図が意味を
# 持たせる青・緑・マゼンタ・水色ではない。
_PIECE_COLOURS = ("#e07b00", "#7b3fbf", "#009e8f", "#8c5a2b")

# The loop of the loop-split figure: one fiber of the bundled Bruker scan whose
# mask has a hole, listed as "fiber" in LOOP_LABELS of scripts/measure_docs.py,
# drawn as the window ``(x0, x1, y0, y1)`` of the analysis image.
# 輪で分かれる図の輪。マスクに穴のある、同梱の Bruker スキャンの繊維 1 本で、
# scripts/measure_docs.py の LOOP_LABELS に "fiber" として載っている。解析画像の
# ``(x0, x1, y0, y1)`` の範囲を描く。
LOOP_SPLIT_SCAN = "NDTOC"
LOOP_SPLIT_WINDOW = (739, 783, 334, 378)


def _traced_pieces(skeleton, window):
    """
    Cut a skeleton at its branch points and trace the pieces in a window, as GUI04 and kink detection do.
    GUI04 とキンク検出と同じく、スケルトンを分岐点で切り、範囲の中の断片をたどる。

    Returns the image `imp_tools.remove_bp` and `imp_tools.remove_Lcorner`
    leave, and one boolean image per piece that reaches into the window,
    ordered by the column of its first pixel there. Each piece is traced
    inside its bounding box, as `FiberTrackingImage` traces it; a piece
    `imp_tools.tracking` refuses raises, because the figure would then no
    longer show what its labels say.
    `imp_tools.remove_bp` と `imp_tools.remove_Lcorner` が残す画像と、範囲の中に
    入る断片ごとの真偽値画像を返す。断片は範囲の中の最初の画素の列の順に並べる。
    各断片は `FiberTrackingImage` と同じく外接矩形の中でたどる。たどれない断片が
    あれば、図が文のとおりでなくなるので例外にする。
    """
    x0, x1, y0, y1 = window
    cut = imp_tools.remove_Lcorner(imp_tools.remove_bp(skeleton.astype(np.uint8)))
    _n, labels, stats, _centres = cv2.connectedComponentsWithStats(cut)
    inside = labels[y0:y1, x0:x1]
    pieces = []
    for i in np.unique(inside[inside > 0]):
        x, y, w, h, _area = stats[i]
        box = (slice(max(y - 1, 0), y + h + 1), slice(max(x - 1, 0), x + w + 1))
        imp_tools.tracking((labels[box] == i).astype(np.uint8))
        pieces.append(labels == i)
    pieces.sort(key=lambda p: np.argwhere(p[y0:y1, x0:x1])[:, 1].min())
    return cut, pieces


def _draw_loop_split(path, lang):
    """
    Draw how a skeleton loop splits one fiber of a bundled scan into several traced fibers.
    スケルトンの輪が、同梱スキャンの繊維 1 本を、たどられる何本もの繊維に分ける様子を描く。

    Notes
    -----
    The scan is calibrated and binarized with the defaults, and the mask is
    thinned twice by the real `Skeletonizer`: with ``max_loop_area`` = 0,
    which keeps every loop, and at the default settings. The first skeleton
    is then cut at its branch points and traced as `FiberTrackingImage`
    traces a bundle's skeleton. The height and the mask are drawn first with
    nothing over them, so the hole can be seen where the loop forms.
    スキャンを既定の設定で背景補正・二値化し、そのマスクを実際の `Skeletonizer` で
    2 回細線化する。すべての輪を残す ``max_loop_area`` = 0 と、既定の設定である。
    最初のスケルトンを、`FiberTrackingImage` がバンドルのスケルトンをたどるのと同じく、
    分岐点で切ってたどる。輪のできる所に穴があることが見えるように、高さとマスクを
    まず何も重ねずに描く。
    """
    import kink_reference_score as krs
    from afm_nanofiber_analyzer.afm_io import load_afm_image
    from afm_nanofiber_analyzer.pipeline import ProcParams, build_stages
    from afm_nanofiber_analyzer.processed_image import ProcessedImage

    text = _SKELETON_TEXT[lang]
    raw = np.asarray(load_afm_image(os.path.join(PROJECT_ROOT, krs.SCANS[LOOP_SPLIT_SCAN])),
                     dtype=float)
    stages = build_stages(ProcParams())
    image = ProcessedImage(raw, LOOP_SPLIT_SCAN)
    stages.bg_calibrator(image)
    stages.segmenter(image)
    height = np.asarray(image.calibrated_image, dtype=float)
    mask = np.asarray(image.binarized_image) > 0

    def skeleton(params):
        thinned = ProcessedImage(raw, LOOP_SPLIT_SCAN)
        thinned.calibrated_image = image.calibrated_image
        thinned.binarized_image = image.binarized_image
        build_stages(params).skeletonizer(thinned)
        return np.asarray(thinned.skeleton_image) > 0

    looped = skeleton(ProcParams(max_loop_area=0))
    collapsed = skeleton(ProcParams())
    x0, x1, y0, y1 = LOOP_SPLIT_WINDOW
    crop = (slice(y0, y1), slice(x0, x1))
    branch = imp_tools.branchedPoints(looped.astype(np.uint8)) > 0
    cut, pieces = _traced_pieces(looped, LOOP_SPLIT_WINDOW)
    _cut_c, pieces_c = _traced_pieces(collapsed, LOOP_SPLIT_WINDOW)
    # In the window the loop gives two branch points and four fibers;
    # collapsed, the same fiber is one line without branch points.
    # 範囲の中では、輪があると分岐点 2 つと繊維 4 本、つぶすと分岐点の無い 1 本の
    # 線になる。
    if (int(branch[crop].sum()) != 2 or len(pieces) != 4 or len(pieces_c) != 1
            or (imp_tools.branchedPoints(collapsed.astype(np.uint8))[crop] > 0).any()):
        raise RuntimeError("the loop-split figure no longer matches its labels")
    part = height[crop]
    scale = dict(vmin=float(np.percentile(part, 1)), vmax=float(np.percentile(part, 99.5)))
    shape = part.shape

    def grey(ax):
        ax.imshow(part, cmap="gray", interpolation="nearest", **scale)
        ax.contour(mask[crop].astype(float), levels=[0.5], colors="#4fd06a", linewidths=1.2)

    def piece_labels(ax, traced):
        # The fiber rises to the right, so a label above and left of a piece's
        # middle pixel stays off the line.
        # 繊維は右上がりなので、断片の真ん中の画素の左上に置いた文字は線に重ならない。
        for number, piece in enumerate(traced, start=1):
            rows, cols = np.nonzero(piece[crop])
            k = np.argsort(cols, kind="stable")[len(cols) // 2]
            _label(ax, (cols[k] - 1.0, rows[k] - 1.0), text["sl_piece"] % number,
                   ha="right", va="bottom", fontsize=13)

    with plt.rc_context(_font_context(lang)):
        fig, axes = plt.subplots(2, 3, figsize=(17.0, 12.4), layout="constrained")
        fig.get_layout_engine().set(w_pad=0.25, h_pad=0.12)
        axes = axes.ravel()
        shown = axes[0].imshow(part, cmap="afmhot", interpolation="nearest", **scale)
        _pixel_panel(axes[0], shape, text["sl_height"], grid_colour="none")
        # The colour bar sits outside the panel, so all panels keep one size.
        # カラーバーは枠の外に置き、どのパネルも同じ大きさに保つ。
        bar = fig.colorbar(shown, cax=axes[0].inset_axes([1.03, 0.0, 0.045, 1.0]))
        bar.set_label(text["sl_colorbar"])
        axes[1].imshow(mask[crop], cmap="gray", interpolation="nearest", vmin=0, vmax=1)
        _pixel_panel(axes[1], shape, text["sl_mask"], grid_colour="none")
        ax = axes[2]
        grey(ax)
        _pixels(ax, looped[crop], _SKEL_COLOUR)
        _pixel_boxes(ax, branch[crop], "black", lw=2.5)
        _pixel_panel(ax, shape, text["sl_a"] % int(branch[crop].sum()))
        ax = axes[3]
        grey(ax)
        _pixels(ax, (looped & (cut == 0))[crop], _CUT_COLOUR)
        for piece, colour in zip(pieces, _PIECE_COLOURS):
            _pixels(ax, piece[crop], colour)
        _pixel_boxes(ax, branch[crop], "black", lw=2.5)
        piece_labels(ax, pieces)
        _pixel_panel(ax, shape, text["sl_b"] % len(pieces))
        ax = axes[4]
        grey(ax)
        for piece, colour in zip(pieces_c, _PIECE_COLOURS):
            _pixels(ax, piece[crop], colour)
        piece_labels(ax, pieces_c)
        _pixel_panel(ax, shape, text["sl_c"] % len(pieces_c))
        axes[5].axis("off")
        axes[5].text(0.0, 0.5, text["sl_legend"], ha="left", va="center", fontsize=13,
                     transform=axes[5].transAxes)
        fig.suptitle(text["sl_title"] % krs.SCANS[LOOP_SPLIT_SCAN].replace(os.sep, "/"),
                     fontsize=15)
        fig.savefig(path, dpi=80, bbox_inches="tight", pad_inches=0.05)
        plt.close(fig)


def _draw_loop_connectivity(path, lang):
    """
    Draw why `collapse_skeleton_loops` labels the background with 4-connectivity.
    `collapse_skeleton_loops` が背景を 4 連結で分ける理由を描く。

    Notes
    -----
    The loop is a diamond of diagonal steps, the shape in which an 8-connected
    background passes between two skeleton pixels that touch at a corner. Both
    labelings are the OpenCV call the function makes, with the connectivity
    changed.
    輪は斜めの段からなるひし形で、8 連結の背景が角で触れる 2 つのスケルトンの画素の
    間を通り抜ける形である。どちらのラベル付けも関数と同じ OpenCV の呼び出しで、
    連結の仕方だけを変える。
    """
    text = _SKELETON_TEXT[lang]
    size, centre, radius = 13, 6, 4
    rr, cc = np.mgrid[0:size, 0:size]
    skel = (np.abs(rr - centre) + np.abs(cc - centre) == radius).astype(np.uint8)
    inv = (skel == 0).astype(np.uint8)
    n4, labels4 = cv2.connectedComponents(inv, connectivity=4)
    n8, labels8 = cv2.connectedComponents(inv, connectivity=8)
    # 4-connected: the skeleton, the outside and the inside; 8-connected: the
    # inside has joined the outside.
    # 4 連結ではスケルトン・外側・内側の 3 つ、8 連結では内側が外側に加わる。
    if not (n4 == 3 and labels4[centre, centre] != labels4[0, 0]
            and n8 == 2 and labels8[centre, centre] == labels8[0, 0]):
        raise RuntimeError("the connectivity figure no longer matches its labels")
    # A corner where an inside pixel and an outside pixel touch diagonally
    # between two skeleton pixels.
    # 内側の画素と外側の画素が、2 つのスケルトンの画素の間で斜めに触れる角。
    inner = (centre, centre + radius - 1)
    outer = (centre - 1, centre + radius)

    with plt.rc_context(_font_context(lang)):
        fig, axes = plt.subplots(1, 2, figsize=(15.0, 6.4))
        for ax, labels, title in ((axes[0], labels4, text["cn_a"]),
                                  (axes[1], labels8, text["cn_b"])):
            outside = (labels == labels[0, 0]) & (skel == 0)
            ax.imshow(np.ones((size, size)), cmap="gray", vmin=0, vmax=1)
            _pixels(ax, outside, "0.8")
            _pixels(ax, (skel == 0) & ~outside, _ENCLOSED_COLOUR, 0.6)
            _pixels(ax, skel, _SKEL_COLOUR)
            _pixel_panel(ax, (size, size), title, grid_colour="0.3")
            _label(ax, (0.0, 0.0), text["outside"], fontsize=13, va="top")
        _label(axes[0], (centre, centre), text["inside"], fontsize=13, ha="center")
        ax = axes[1]
        _label(ax, (centre, centre), text["inside_joined"], fontsize=13, ha="center")
        pair = np.zeros((size, size), dtype=bool)
        pair[inner] = pair[outer] = True
        _pixel_boxes(ax, pair, "black", lw=3.0)
        ax.plot([inner[1], outer[1]], [inner[0], outer[0]], color="black", lw=2.5, zorder=7)
        mid = ((inner[1] + outer[1]) / 2.0, (inner[0] + outer[0]) / 2.0)
        # The note sits right of the panel: inside it, any place wide enough
        # for it covers part of the loop.
        # 説明は枠の右の外に置く。枠の中では、収まる幅のどこに置いても輪の一部を隠す。
        ax.annotate(text["leak"], xy=mid, xytext=(size + 0.6, mid[1]), fontsize=12, ha="left",
                    va="center", annotation_clip=False, zorder=8,
                    arrowprops=dict(arrowstyle="-|>", color="black", lw=2.0))
        fig.suptitle(text["cn_title"], fontsize=15)
        fig.text(0.5, 0.0, text["cn_legend"], ha="center", va="top", fontsize=12)
        fig.tight_layout(rect=(0, 0, 1, 0.95))
        fig.savefig(path, dpi=80, bbox_inches="tight", pad_inches=0.05)
        plt.close(fig)


def _loop_enclosures(skel, height, max_loop_area):
    """
    Return the enclosed regions `collapse_skeleton_loops` examines, with their heights.
    `collapse_skeleton_loops` が調べる囲まれた領域を、その高さとともに返す。

    Each entry is ``(region, ring, inside median, ridge median)``, found with
    the same calls as the function.
    各要素は ``(領域, 尾根, 内側の中央値, 尾根の中央値)`` で、関数と同じ呼び出しで
    求める。
    """
    inv = (skel == 0).astype(np.uint8)
    n_labels, labels, stats, _ = cv2.connectedComponentsWithStats(inv, connectivity=4)
    rows, cols = skel.shape
    found = []
    for i in range(1, n_labels):
        x, y, cw, ch, area = stats[i]
        if not (area <= max_loop_area and x > 0 and y > 0 and x + cw < cols and y + ch < rows):
            continue
        region = labels == i
        dilated = cv2.dilate(region.astype(np.uint8), np.ones((5, 5), np.uint8)) > 0
        ring = dilated & ~region & (skel > 0)
        found.append((region, ring, float(np.median(height[region])),
                      float(np.median(height[ring]))))
    return found


def _draw_loop_collapse(path, lang):
    """
    Draw how `collapse_skeleton_loops` fills an enclosure, or leaves it, by height.
    `collapse_skeleton_loops` が囲みを高さで塗りつぶす、または残す様子を描く。

    Notes
    -----
    Three synthetic cases go through the real `Skeletonizer` at the default
    settings: a hole in the mask inside one fiber, an enclosure between two
    thin fibers that cross twice, and the narrow gap between two fibers that
    touch twice, the case §3.4 says the height check does not stop. The
    "before" skeleton is the one the function receives, and "after" its
    output.
    合成の 3 つの場合を、既定の設定の実際の `Skeletonizer` に通す。1 本の繊維の中の
    マスクの穴、2 か所で交差する細い 2 本の繊維の間の囲み、2 か所で触れる 2 本の
    繊維の間の細い隙間（§3.4 が高さのチェックでは止まらないと述べる場合）である。
    「前」は関数が受け取るスケルトン、「後」はその出力である。
    """
    from afm_nanofiber_analyzer.skeletonizer import (
        DEFAULT_LOOP_HEIGHT_RATIO,
        collapse_skeleton_loops,
    )
    text = _SKELETON_TEXT[lang]
    shape = (40, 60)
    rr, cc = np.mgrid[0:shape[0], 0:shape[1]].astype(float)

    wide = 2.0 * _ridge(shape, (20, -10), (20, 70), 3.0)
    hole = ((rr - 20) / 1.6) ** 2 + ((cc - 30) / 4.0) ** 2 <= 1
    line = 4.0 * np.exp(-(rr - 28.0) ** 2 / (2 * 0.8 ** 2))
    arc = np.abs(np.hypot(rr - 44.0, cc - 30.0) - 22.0)
    crossing = line + 4.0 * np.exp(-arc ** 2 / (2 * 0.8 ** 2))
    gap = 3.0
    lens = np.zeros(shape)
    for side in (-1.0, 1.0):
        points = [(20, -10), (20, 18), (20 + side * gap, 26), (20 + side * gap, 34), (20, 42),
                  (20, 70)]
        for p0, p1 in zip(points[:-1], points[1:]):
            lens = np.maximum(lens, 2.0 * _ridge(shape, p0, p1, 1.5))
    cases = (("lp_a", wide, (wide > 1.0) & ~hole, True),
             ("lp_b", crossing, crossing > 1.0, False),
             ("lp_c", lens, lens > 1.0, True))

    with plt.rc_context(_font_context(lang)):
        fig, axes = plt.subplots(2, 3, figsize=(18.0, 10.6))
        for col, (key, height, mask, fills) in enumerate(cases):
            skeletonizer, _ = _run_skeletonizer(height, mask)
            before = skeletonizer._nobranch_skeleton_image
            after = collapse_skeleton_loops(before, skeletonizer.max_loop_area, height)
            found = _loop_enclosures(before, height, skeletonizer.max_loop_area)
            # Each case has one enclosure, filled exactly when the labels say
            # so; a filled case ends as one line without branch points.
            # どの場合も囲みは 1 つで、図の文のとおりのときだけ塗りつぶされる。
            # 塗りつぶした場合は、分岐点の無い 1 本の線になる。
            if len(found) != 1:
                raise RuntimeError("the loop figure no longer matches its labels")
            region, ring, inside, ridge = found[0]
            ratio = inside / ridge
            changed = not np.array_equal(after, before)
            if (changed != fills or (ratio >= DEFAULT_LOOP_HEIGHT_RATIO) != fills
                    or (fills and imp_tools.branchedPoints(after).any())):
                raise RuntimeError("the loop figure no longer matches its labels")
            shown = dict(cmap="gray", vmin=0.0, vmax=1.1 * float(height.max()),
                         interpolation="nearest")
            ax = axes[0, col]
            ax.imshow(height, **shown)
            ax.contour(mask.astype(float), levels=[0.5], colors="#4fd06a", linewidths=1.2)
            _pixels(ax, region, _ENCLOSED_COLOUR, 0.7)
            _pixels(ax, before & ~ring, _SKEL_COLOUR)
            _pixels(ax, ring, _RING_COLOUR)
            _pixel_panel(ax, shape, text[key] + "  — " + text["lp_before"])
            sign = "≥" if fills else "<"
            verdict = text["lp_fill"] if fills else text["lp_keep"]
            ax.text(0.5, 0.03, text["lp_ratio"] % (inside, ridge, ratio, sign,
                                                    DEFAULT_LOOP_HEIGHT_RATIO, verdict),
                    transform=ax.transAxes, ha="center", va="bottom", fontsize=11,
                    bbox=dict(boxstyle="round", fc="white", ec="0.5"), zorder=9)
            ax = axes[1, col]
            ax.imshow(height, **shown)
            _pixels(ax, after, _SKEL_COLOUR)
            _pixel_panel(ax, shape, text[key].split()[0] + "  — " + text["lp_after"])
            note = {"lp_a": "lp_one", "lp_b": "lp_unchanged", "lp_c": "lp_merged"}[key]
            ax.text(0.5, 0.03, text[note], transform=ax.transAxes, ha="center", va="bottom",
                    fontsize=12, bbox=dict(boxstyle="round", fc="white", ec="0.5"), zorder=9)
        fig.suptitle(text["lp_title"], fontsize=15)
        fig.text(0.5, 0.005, text["lp_legend"] % skeletonizer.max_loop_area, ha="center",
                 va="bottom", fontsize=12)
        fig.tight_layout(rect=(0, 0.03, 1, 0.95))
        fig.savefig(path, dpi=80, bbox_inches="tight", pad_inches=0.05)
        plt.close(fig)


def _spur_walks(skel, max_length, border_margin):
    """
    Repeat the first pass of `prune_short_spurs`, keeping each walk's end.
    `prune_short_spurs` の最初の 1 回を繰り返し、各探索の終わり方も残す。

    Returns one ``(path, outcome)`` per endpoint, with outcome ``"border"``
    (not walked), ``"junction"`` (removed), ``"long"`` or ``"split"``.
    端点ごとに ``(経路, 終わり方)`` を返す。終わり方は ``"border"``（たどらない）・
    ``"junction"``（刈る）・``"long"``・``"split"`` のどれか。
    """
    from afm_nanofiber_analyzer.skeletonizer import _junction_degree
    height, width = skel.shape
    bp = imp_tools.branchedPoints(skel).astype(bool)
    ep_mask = imp_tools.endPoints(skel).astype(bool) & (skel > 0)
    walks = []
    for sy, sx in zip(*np.where(ep_mask)):
        path = [(int(sy), int(sx))]
        if (sy < border_margin or sx < border_margin or sy >= height - border_margin
                or sx >= width - border_margin):
            walks.append((path, "border"))
            continue
        cy, cx = int(sy), int(sx)
        outcome = "long"
        while len(path) <= max_length:
            candidates = []
            hit_junction = False
            for dy in (-1, 0, 1):
                for dx in (-1, 0, 1):
                    if dy == 0 and dx == 0:
                        continue
                    ny, nx = cy + dy, cx + dx
                    if not (0 <= ny < height and 0 <= nx < width):
                        continue
                    if not skel[ny, nx] or (ny, nx) in path:
                        continue
                    if bp[ny, nx] and _junction_degree(skel, ny, nx) >= 3:
                        hit_junction = True
                    else:
                        candidates.append((ny, nx))
            if hit_junction:
                outcome = "junction"
                break
            if len(candidates) != 1:
                outcome = "split"
                break
            cy, cx = candidates[0]
            path.append((cy, cx))
        walks.append((path, outcome))
    return walks


def _draw_spur_pruning(path, lang):
    """
    Draw how `prune_short_spurs` removes short spurs by length alone.
    `prune_short_spurs` が長さだけで短いとげを刈る様子を描く。

    Notes
    -----
    The mask is a fiber running across the whole image with three branches: a
    short spur, a long branch, and a short branch reaching the bottom edge. The
    skeleton is the real `thin_ignoring_image_border` output and the pruned
    one the real `prune_short_spurs` output at the default length; the walks
    are repeated only to draw where each ends (`_spur_walks`).
    マスクは画像全体を横切る繊維で、短いとげ、長い枝、下端に届く短い枝の 3 本の枝を
    持つ。スケルトンは実際の `thin_ignoring_image_border` の出力、刈った後は既定の
    長さでの実際の `prune_short_spurs` の出力である。探索は各探索の終わる所を描く
    ためだけに繰り返す（`_spur_walks`）。
    """
    import inspect
    from afm_nanofiber_analyzer.pipeline import ProcParams
    from afm_nanofiber_analyzer.skeletonizer import prune_short_spurs
    text = _SKELETON_TEXT[lang]
    shape = (34, 64)
    mask = np.zeros(shape, dtype=np.uint8)
    mask[27:30, :] = 1
    mask[21:27, 11:14] = 1
    mask[6:27, 33:36] = 1
    mask[30:, 51:54] = 1
    skel = thin_ignoring_image_border(mask)
    max_length = ProcParams().spur_length
    margin = inspect.signature(prune_short_spurs).parameters["border_margin"].default
    pruned = prune_short_spurs(skel, max_length)
    walks = _spur_walks(skel, max_length, margin)
    removed = (skel > 0) & (pruned == 0)
    cut = {p for steps, how in walks if how == "junction" for p in steps}
    outcomes = sorted(how for _, how in walks)
    # The labels name one removed spur, one long branch and three endpoints at
    # the edge (both ends of the fiber and the short branch), and nothing else
    # is removed.
    # 図の文は、刈られるとげ 1 本、長い枝 1 本、端にある端点 3 つ（繊維の両端と
    # 短い枝）を述べ、ほかに刈られる画素は無い。
    if not (outcomes == ["border", "border", "border", "junction", "long"]
            and cut == set(map(tuple, np.argwhere(removed)))):
        raise RuntimeError("the spur figure no longer matches its labels")

    with plt.rc_context(_font_context(lang)):
        fig, axes = plt.subplots(1, 2, figsize=(17.0, 5.6))
        for ax, title in zip(axes, (text["sp_a"], text["sp_b"])):
            ax.imshow(np.ones(shape), cmap="gray", vmin=0, vmax=1)
            _pixels(ax, mask, "0.82")
            _pixel_panel(ax, shape, title, grid_colour="0.4")
            for side in ("top", "bottom", "left", "right"):
                ax.spines[side].set_linewidth(2.5)
        ax = axes[0]
        _pixels(ax, skel & ~removed, _SKEL_COLOUR)
        _pixels(ax, removed, _CUT_COLOUR)
        for steps, how in walks:
            (r0, c0), (r1, c1) = steps[0], steps[-1]
            if how == "junction":
                _arrow(ax, (c0, r0), (c1, r1))
                _label(ax, (c0 + 2.0, r0), text["sp_short"] % len(steps), _CUT_COLOUR,
                       va="top")
            elif how == "long":
                _arrow(ax, (c0, r0), (c1, r1))
                _label(ax, (c0 + 2.0, r0), text["sp_long"] % max_length, _SKEL_COLOUR,
                       va="top")
            elif r0 >= shape[0] - margin:
                ax.annotate(text["sp_border"] % margin, xy=(c0 + 0.6, r0), xytext=(c0 + 3.0, 17.0),
                            fontsize=12, color=_SKEL_COLOUR, va="bottom",
                            path_effects=_outline(), zorder=8,
                            arrowprops=dict(arrowstyle="-|>", color=_SKEL_COLOUR, lw=2.0))
        ax = axes[1]
        _pixels(ax, pruned, _SKEL_COLOUR)
        _pixel_boxes(ax, removed, _CUT_COLOUR)
        fig.suptitle(text["sp_title"], fontsize=15)
        fig.text(0.5, 0.0, text["sp_legend"], ha="center", va="top", fontsize=12)
        fig.tight_layout(rect=(0, 0, 1, 0.92))
        fig.savefig(path, dpi=80, bbox_inches="tight", pad_inches=0.05)
        plt.close(fig)


def _draw_small_and_ring(path, lang):
    """
    Draw what `Skeletonizer.remove_small_and_ring` removes.
    `Skeletonizer.remove_small_and_ring` が取り除くものを描く。

    Notes
    -----
    Four synthetic components are thinned with `thin_ignoring_image_border`
    and given to the real method at the default ``min_area``: a line, a piece
    smaller than ``min_area``, a closed ring, and a ring with a tail. The tail
    is longer than ``spur_length`` and ``branch_length``, so the passes that run
    before this method do not prune it; the figure is refused unless the whole
    `Skeletonizer`, given the mask as the height, leaves the same skeleton.
    合成の 4 つのかたまりを `thin_ignoring_image_border` で細線化し、既定の
    ``min_area`` の実際のメソッドに渡す。線、``min_area`` より小さい切れ端、閉じた
    輪、尾の付いた輪である。尾は ``spur_length`` と ``branch_length`` より長く、
    このメソッドの前に走る処理では刈られない。マスクを高さとして与えた
    `Skeletonizer` 全体が同じスケルトンを残さなければ、図は作らない。
    """
    from afm_nanofiber_analyzer.pipeline import ProcParams, build_stages
    text = _SKELETON_TEXT[lang]
    skeletonizer = build_stages(ProcParams()).skeletonizer
    shape = (32, 96)
    rr, cc = np.mgrid[0:shape[0], 0:shape[1]].astype(float)
    mask = np.zeros(shape, dtype=bool)
    mask[4:7, 4:30] = True
    mask[20:23, 6:12] = True
    ring = np.hypot(rr - 18.0, cc - 36.0)
    mask |= (ring >= 4.0) & (ring <= 6.5)
    tailed = np.hypot(rr - 15.0, cc - 64.0)
    mask |= (tailed >= 4.0) & (tailed <= 6.5)
    mask[14:17, 69:89] = True
    skel = thin_ignoring_image_border(mask.astype(np.uint8))
    kept = skeletonizer.remove_small_and_ring(skel)
    # The figure shows this method alone; the passes before it must leave the
    # same result, or the figure would show a skeleton the analysis never makes.
    # 図はこのメソッドだけを示す。前の処理を通しても同じ結果でなければ、解析が
    # 作らないスケルトンを示すことになる。
    _, whole = _run_skeletonizer(mask.astype(float), mask)
    if not np.array_equal(kept > 0, whole.skeleton_image > 0):
        raise RuntimeError("the small-and-ring figure no longer matches the whole Skeletonizer")
    ends = imp_tools.endPoints(skel) > 0
    n, labels = cv2.connectedComponents(skel)
    parts = {name: labels[point] for name, point in
             (("line", (5, 10)), ("small", (21, 8)), ("ring", (18, 31)), ("tail", (15, 85)))}
    sizes = {name: int((labels == label).sum()) for name, label in parts.items()}
    stays = {name: bool(kept[labels == label].any()) for name, label in parts.items()}
    # The labels say: the line and the tailed ring stay, the small piece goes
    # for its size and the closed ring for having no endpoint.
    # 図の文：線と尾の付いた輪は残り、小さな切れ端は大きさで、閉じた輪は端点が
    # 無いことで取り除かれる。
    if not (n == 5 and len(set(parts.values())) == 4 and 0 not in parts.values()
            and stays == dict(line=True, small=False, ring=False, tail=True)
            and sizes["small"] < skeletonizer.min_area <= sizes["ring"]
            and not ends[labels == parts["ring"]].any()
            and ends[labels == parts["tail"]].any()):
        raise RuntimeError("the small-and-ring figure no longer matches its labels")
    removed = (skel > 0) & (kept == 0)

    with plt.rc_context(_font_context(lang)):
        fig, axes = plt.subplots(1, 2, figsize=(17.0, 5.0))
        for ax, title in zip(axes, (text["sm_a"], text["sm_b"])):
            ax.imshow(np.ones(shape), cmap="gray", vmin=0, vmax=1)
            _pixel_panel(ax, shape, title, grid_colour="0.4")
        ax = axes[0]
        _pixels(ax, skel, _SKEL_COLOUR)
        _pixel_boxes(ax, ends, _END_COLOUR, lw=3.0)
        _label(ax, (31.0, 5.0), text["sm_line"] % sizes["line"])
        _label(ax, (3.0, 18.5), text["sm_small"] % (sizes["small"], skeletonizer.min_area),
               va="bottom")
        _label(ax, (36.0, 24.5), text["sm_ring"], ha="center", va="top")
        _label(ax, (64.0, 21.5), text["sm_tail"], ha="center", va="top")
        ax = axes[1]
        _pixels(ax, kept, _SKEL_COLOUR)
        _pixel_boxes(ax, removed, _CUT_COLOUR)
        fig.suptitle(text["sm_title"], fontsize=15)
        fig.text(0.5, 0.0, text["sm_legend"], ha="center", va="top", fontsize=12)
        fig.tight_layout(rect=(0, 0, 1, 0.93))
        fig.savefig(path, dpi=80, bbox_inches="tight", pad_inches=0.05)
        plt.close(fig)


def _pattern_from_kernel(kernel):
    """
    Turn an OpenCV hit-or-miss kernel back into the 0/1/2 table it was built from.
    OpenCV の hit-or-miss カーネルを、元の 0/1/2 の表に戻す。

    Inverts `imp_tools._to_cv2_hitmiss_kernel` (1 stays 1, -1 is 0, 0 is 2),
    so the drawn templates are the ones the code matches.
    `imp_tools._to_cv2_hitmiss_kernel` の逆（1 は 1、-1 は 0、0 は 2）なので、
    描くひな形はコードが照らし合わせるものそのものである。
    """
    table = np.where(kernel == 1, 1, np.where(kernel == -1, 0, 2))
    if not np.array_equal(imp_tools._to_cv2_hitmiss_kernel(table), kernel):
        raise RuntimeError("figure no longer matches imp_tools._to_cv2_hitmiss_kernel")
    return table


def _draw_point_patterns(path, lang):
    """
    Draw the 3×3 templates of `imp_tools.endPoints` and `imp_tools.branchedPoints`.
    `imp_tools.endPoints` と `imp_tools.branchedPoints` の 3×3 のひな形を描く。

    Notes
    -----
    The templates are read back from the kernels the module builds
    (`imp_tools._END_PATTERNS`, `imp_tools._BRANCH_PATTERNS`); the rotated
    copies are represented by their first rotation, after checking that the
    lists hold the four rotations in the order `_build_end_patterns` and
    `_build_branch_patterns` add them. The example skeleton is a thinned
    synthetic mask classified by the two real functions.
    ひな形は、モジュールが作るカーネル（`imp_tools._END_PATTERNS`、
    `imp_tools._BRANCH_PATTERNS`）から読み戻す。回したものは最初の向きで代表させ、
    リストが `_build_end_patterns` と `_build_branch_patterns` の加える順に 4 つの
    向きを持つことを先に確かめる。例のスケルトンは、合成のマスクを細線化し、
    実際の 2 つの関数で分類したものである。
    """
    from matplotlib.patches import Rectangle
    text = _SKELETON_TEXT[lang]
    end_names = ("endpoint1", "endpoint2")
    branch_names = ("vh_ybranch", "diagonal_ybranch", "vh_tbranch", "diagonal_tbranch")
    ends = [_pattern_from_kernel(k) for k in imp_tools._END_PATTERNS]
    branches = [_pattern_from_kernel(k) for k in imp_tools._BRANCH_PATTERNS]
    for tables, names, fixed in ((ends, end_names, 1), (branches, branch_names, 3)):
        n = len(names)
        if len(tables) != 4 * n + fixed:
            raise RuntimeError("figure no longer matches the imp_tools template lists")
        for rot in range(4):
            for i in range(n):
                if not np.array_equal(tables[rot * n + i], np.rot90(tables[i], k=rot)):
                    raise RuntimeError("figure no longer matches the imp_tools template lists")
    end_rows = [(name, ends[i], True) for i, name in enumerate(end_names)]
    end_rows.append(("endpoint_single", ends[-1], False))
    branch_rows = [(name, branches[i], True) for i, name in enumerate(branch_names)]
    branch_rows += [(name, branches[-3 + i], False)
                    for i, name in enumerate(("vh_xbranch", "diagonal_xbranch", "square_branch"))]

    shape = (24, 52)
    mask = np.zeros(shape, dtype=bool)
    mask[10:13, 3:48] = True
    height = np.maximum(_ridge(shape, (2, 12), (21, 26), 1.3), _ridge(shape, (11, 36), (21, 44),
                                                                       1.3))
    mask |= height > RIDGE_HEIGHT_NM / 2
    skel = thin_ignoring_image_border(mask.astype(np.uint8))
    ep = imp_tools.endPoints(skel) > 0
    bp = imp_tools.branchedPoints(skel) > 0
    # The caption says the crossing on the left is found as two branch points
    # and the junction on the right as one.
    # 説明文は、左の交差が 2 つの分岐点として、右の合流が 1 つとして見つかると述べる。
    crossing = bp[:, :28].sum()
    if not (ep.sum() == 5 and crossing == 2 and bp[:, 28:].sum() == 1):
        raise RuntimeError("the template figure no longer matches its example")

    def draw_table(ax, table, x0, y0, cell):
        for r in range(3):
            for c in range(3):
                value = table[r, c]
                face = {1: _SKEL_COLOUR, 0: "white", 2: "0.88"}[value]
                ax.add_patch(Rectangle((x0 + c * cell, y0 + r * cell), cell, cell, fc=face,
                                       ec="0.35", lw=1.0, hatch="//" if value == 2 else None))
        ax.add_patch(Rectangle((x0 + cell, y0 + cell), cell, cell, fill=False, ec="black",
                               lw=3.0))

    with plt.rc_context(_font_context(lang)):
        fig = plt.figure(figsize=(16.0, 15.0))
        grid = fig.add_gridspec(2, 1, height_ratios=(6.6, 7.4), hspace=0.08, top=0.94,
                                bottom=0.02, left=0.02, right=0.98)
        ax = fig.add_subplot(grid[0])
        cell, step = 1.0, 5.6
        for row, (title, entries) in enumerate(((text["pt_end"], end_rows),
                                                (text["pt_branch"], branch_rows))):
            top = row * 6.4
            ax.text(0.0, top, title, fontsize=14, fontweight="bold", va="bottom")
            for i, (name, table, rotated) in enumerate(entries):
                x0 = i * step
                draw_table(ax, table, x0, top + 0.4, cell)
                caption = (name + "\n" + text["pt_names"][name]
                           + ("  ×4" if rotated else ""))
                ax.text(x0 + 1.5 * cell, top + 0.4 + 3 * cell + 0.25, caption, fontsize=11,
                        ha="center", va="top")
        legend_y = 13.0
        for i, (face, key, hatch) in enumerate(((_SKEL_COLOUR, "pt_key_1", None),
                                                ("white", "pt_key_0", None),
                                                ("0.88", "pt_key_2", "//"))):
            x0 = i * 9.0
            ax.add_patch(Rectangle((x0, legend_y), 0.8, 0.8, fc=face, ec="0.35", hatch=hatch))
            ax.text(x0 + 1.1, legend_y + 0.4, text[key], fontsize=12, va="center")
        ax.add_patch(Rectangle((27.0, legend_y), 0.8, 0.8, fill=False, ec="black", lw=3.0))
        ax.text(28.1, legend_y + 0.4, text["pt_key_c"], fontsize=12, va="center")
        ax.text(0.0, legend_y + 1.8, text["pt_rot"], fontsize=12, va="center")
        ax.set_xlim(-0.3, 7 * step - 1.4)
        ax.set_ylim(legend_y + 2.5, -0.9)
        ax.set_aspect("equal")
        ax.axis("off")

        ax = fig.add_subplot(grid[1])
        ax.imshow(np.ones(shape), cmap="gray", vmin=0, vmax=1)
        _pixels(ax, skel, _SKEL_COLOUR)
        _pixel_boxes(ax, ep, _END_COLOUR, lw=3.5)
        _pixel_boxes(ax, bp, _BRANCH_COLOUR, lw=3.5)
        _pixel_panel(ax, shape, text["pt_example"], grid_colour="0.4")
        handles = [Rectangle((0, 0), 1, 1, fill=False, ec=_END_COLOUR, lw=3.0),
                   Rectangle((0, 0), 1, 1, fill=False, ec=_BRANCH_COLOUR, lw=3.0)]
        ax.legend(handles, [text["pt_ep"], text["pt_bp"]], fontsize=12, loc="upper right")
        fig.suptitle(text["pt_title"], fontsize=15, y=0.985)
        fig.savefig(path, dpi=80, bbox_inches="tight", pad_inches=0.05)
        plt.close(fig)


# ===== Figures of the overview, the background mask, binarization and the centerline =====
# 全体図、背景のマスク、二値化、中心線の図。

_RISE_COLOUR = "#d95f02"
_FALL_COLOUR = "#1f78b4"
_MARK_COLOUR = "#7b3294"
_KEPT_COLOUR = "#1fa84f"
_DROPPED_COLOUR = "#d81b60"
_ROW_COLOUR = "#ffd400"

_GRADIENT_TEXT = {
    "en": dict(
        a="a  Raw height (synthetic)\noriginal (the input)",
        b="b  Histogram of the row differences Δx\n_bg_fit → histx, outx",
        c="c  The row marked in a: height, ternary value and marks\nthis row of tri_difx and tri_difx_fill",
        d="d  Ternary map of the rows\n_dif_sep → tri_difx",
        e="e  Marks from the rows\n_extract_fiber → tri_difx_fill",
        f="f  Marks from the columns\n_extract_fiber → tri_dify_fill",
        g="g  Union of the two\n_bg_generate (Step 2) → raw_mask",
        row="row read in c", fiber="fiber", narrow="narrow fiber\nalong the rows",
        particle="particle",
        counts="pixel pairs", diff="Δx (nm)", fit="Gaussian + line fitted",
        band="μ ± κσ: 0", rise="+1 (rise)", fall="−1 (fall)",
        height="height (nm)", column="column (px)", ternary="ternary",
        mark="marked", p1="pattern 1\n[+1, 0, −1]", p2="pattern 2\n[+1, −1]",
        short_kept="short, kept\n(lined up)", short_dropped="short, dropped",
        marks="marks"),
    "ja": dict(
        a="a  生の高さ（合成）\noriginal（入力）",
        b="b  行方向の差 Δx のヒストグラム\n_bg_fit → histx、outx",
        c="c  a で示した行：高さ、3 値、印\ntri_difx と tri_difx_fill のこの行",
        d="d  行方向の 3 値の地図\n_dif_sep → tri_difx",
        e="e  行ごとの走査でついた印\n_extract_fiber → tri_difx_fill",
        f="f  列ごとの走査でついた印\n_extract_fiber → tri_dify_fill",
        g="g  両者の和集合\n_bg_generate（手順 2）→ raw_mask",
        row="c で読む行", fiber="繊維", narrow="行に沿った\n細い繊維",
        particle="粒子",
        counts="画素の組の数", diff="Δx（nm）", fit="当てはめたガウス関数＋直線",
        band="μ ± κσ の内側：0", rise="+1（上り）", fall="−1（下り）",
        height="高さ（nm）", column="列（画素）", ternary="3 値",
        mark="印", p1="パターン 1\n[+1, 0, −1]", p2="パターン 2\n[+1, −1]",
        short_kept="短い印、残す\n（並んでいる）", short_dropped="短い印、捨てる",
        marks="印"),
}


def _segment_distance(shape, p0, p1):
    """
    Distance of every pixel from a segment given by two ``(row, col)`` points.
    2 つの ``(行, 列)`` の点で決まる線分から各画素までの距離。
    """
    yy, xx = np.mgrid[0:shape[0], 0:shape[1]].astype(float)
    d = np.subtract(p1, p0).astype(float)
    length = float(np.hypot(*d))
    u = d / max(length, 1e-9)
    t = np.clip((yy - p0[0]) * u[0] + (xx - p0[1]) * u[1], 0.0, length)
    return np.hypot(yy - (p0[0] + t * u[0]), xx - (p0[1] + t * u[1]))


def _gradient_scene():
    """
    A tilted, noisy synthetic scan with a fiber, a narrow fiber along the rows and a particle.
    傾いた雑音のある合成スキャン。繊維、行に沿った細い繊維、粒子を含む。
    """
    shape = (72, 96)
    rng = np.random.default_rng(3)
    yy, xx = np.mgrid[0:shape[0], 0:shape[1]].astype(float)
    height = 0.004 * xx + 0.003 * yy + rng.normal(0.0, 0.06, shape)
    height += 2.0 * np.exp(-_segment_distance(shape, (70, 4), (4, 58)) ** 2 / (2 * 2.0 ** 2))
    # The narrow fiber's crest lies on pixel row 50, so a column crossing it
    # rises and falls with no flat run between: pattern 2 with a short span.
    # 細い繊維の頂は画素の行 50 にあるので、それを横切る列は平らな区間なしに上って
    # 下る。スパンの短いパターン 2 になる。
    height += 1.2 * np.exp(-_segment_distance(shape, (50, 56), (50, 92)) ** 2 / (2 * 0.9 ** 2))
    height += 1.0 * np.exp(-_segment_distance(shape, (18, 80), (18, 80)) ** 2 / (2 * 1.2 ** 2))
    return height


def _row_runs(row, fiber_detect_factor, noise_detect_factor):
    """
    Repeat the run-length tests of `BGCalibrator._extract_fiber` on one row.
    `BGCalibrator._extract_fiber` の連長の判定を 1 行について繰り返す。

    Returns ``(start, stop, pattern, accepted)`` for every match, with the same
    half-open range the code marks.
    一致ごとに ``(始まり, 終わり, パターン, 採用か)`` を返す。範囲はコードが印を
    つけるのと同じ半開区間。
    """
    change = np.where(np.diff(row) != 0)[0]
    values = np.concatenate([[row[0]], row[change + 1]])
    starts = np.concatenate([[0], change + 1])
    runs = []
    n = len(values)
    for vi in range(n - 3):
        if (values[vi], values[vi + 1], values[vi + 2]) == (1, 0, -1):
            ok = starts[vi + 2] - starts[vi + 1] < fiber_detect_factor
            if ok:
                runs.append((int(starts[vi]), int(starts[vi + 3] - 1), 1, True))
    for vi in range(n - 2):
        if (values[vi], values[vi + 1]) == (1, -1):
            ok = starts[vi + 2] - starts[vi] > noise_detect_factor
            runs.append((int(starts[vi]), int(starts[vi + 2] - 1), 2, bool(ok)))
    return runs


def _draw_gradient_marks(path, lang):
    """
    Draw how `BGCalibrator._detect_fiber_mask` marks fiber pixels from gradient statistics.
    `BGCalibrator._detect_fiber_mask` が勾配の統計から繊維画素に印をつける様子を描く。

    Notes
    -----
    The scene runs through the real `BGCalibrator` at the default settings;
    the short marks are read by wrapping `BGCalibrator._lined_up_marks`, and
    the marks of the row drawn in c are repeated by `_row_runs` and compared
    with the code's. The figure fails to build when the statements of the
    caption no longer hold.
    場面は既定の設定の実際の `BGCalibrator` に通す。短い印は
    `BGCalibrator._lined_up_marks` を包んで読み、c に描く行の印は `_row_runs` で
    繰り返してコードの印と比べる。キャプションの記述が成り立たなくなれば図は作れない。
    """
    import matplotlib.patheffects as pe
    from matplotlib.colors import ListedColormap
    from afm_nanofiber_analyzer.pipeline import ProcParams, build_stages

    text = _GRADIENT_TEXT[lang]
    params = ProcParams()
    height = _gradient_scene()
    calibrator = build_stages(params).bg_calibrator
    captured = []
    lined_up = calibrator._lined_up_marks

    def spy(fill, short):
        keep = lined_up(fill, short)
        captured.append((short.copy(), keep.copy()))
        return keep

    calibrator._lined_up_marks = spy
    calibrator._detect_fiber_mask(height)
    (short_x, kept_x), (short_y, kept_y) = captured
    # Everything is drawn on the grid of the analysis image, the raw scan with
    # its first row and column cut off, as `_bg_generate` aligns the two maps.
    # すべて解析画像の格子（生のスキャンの最初の行と列を除いたもの）で描く。
    # `_bg_generate` が 2 つのマップを揃えるのと同じ揃え方である。
    shown = height[1:, 1:]
    tri_x = calibrator.tri_difx[1:, :]
    fill_x = calibrator.tri_difx_fill[1:, :] > 0
    fill_y = calibrator.tri_dify_fill[:, 1:] > 0
    short_x, kept_x = short_x[1:, :], kept_x[1:, :]
    short_y, kept_y = short_y[:, 1:], kept_y[:, 1:]
    union = fill_x | fill_y
    row = 17

    # The caption's statements: the narrow fiber along the rows is marked by
    # the columns only, through short marks kept because they line up; the
    # row read in c holds a pattern-1 mark on the fiber and the code's marks on
    # it are the ones `_row_runs` finds.
    # キャプションの記述：行に沿った細い繊維には列の走査だけが印をつけ、それは
    # 並んでいるために残る短い印である。c で読む行は繊維の上にパターン 1 の印を持ち、
    # コードがその行につける印は `_row_runs` が見つけるものと同じである。
    narrow = (slice(48, 50), slice(58, 90))
    if fill_x[narrow].any() or not kept_y[narrow].any(axis=0).all():
        raise RuntimeError("the narrow fiber is no longer marked as the caption says")
    runs = _row_runs(calibrator.tri_difx[row + 1, :], params.fiber_detect_factor,
                     params.noise_detect_factor)
    marked = np.zeros(tri_x.shape[1], dtype=bool)
    for start, stop, _, ok in runs:
        if ok:
            marked[start:stop] = True
    if not np.array_equal(marked | kept_x[row], fill_x[row]):
        raise RuntimeError("_row_runs no longer repeats BGCalibrator._extract_fiber")
    if not any(p == 1 and ok and 35 <= start <= 55 for start, _, p, ok in runs):
        raise RuntimeError("the row read in c no longer crosses the fiber with pattern 1")
    if not (short_x.any() and (short_x & ~kept_x).any() and (short_y & ~kept_y).any()):
        raise RuntimeError("the figure no longer shows dropped short marks")
    # The caption says the short mark dropped on the row read in c is the particle's.
    # キャプションは、c で読む行で捨てる短い印が粒子のものだと述べる。
    dropped = [(start, stop) for start, stop, p, ok in runs
               if not ok and not kept_x[row, start:stop].any()]
    if not any(start <= 79 < stop for start, stop in dropped):
        raise RuntimeError("the row read in c no longer drops a short mark on the particle")

    outline = [pe.withStroke(linewidth=4, foreground="white")]
    with plt.rc_context(_font_context(lang)):
        fig = plt.figure(figsize=(20.0, 9.2))
        grid = fig.add_gridspec(2, 4, height_ratios=(1.0, 1.0), hspace=0.36, wspace=0.2)

        def image_panel(ax, title):
            ax.set_xticks([])
            ax.set_yticks([])
            ax.set_xlim(-0.5, shown.shape[1] - 0.5)
            ax.set_ylim(shown.shape[0] - 0.5, -0.5)
            ax.set_title(title, fontsize=13, loc="left")

        # a draws the heights in afmhot, as GUI01 does. The row is a white dashed
        # line with a black edge, as uncoloured as its grey lines in d and e: every
        # colour of this figure already means something, and a warm one would
        # vanish into afmhot.
        # a は GUI01 と同じく高さを afmhot で描く。行は d と e の灰色の線と同じく色を
        # 持たない、黒い縁の白い破線にする。この図の色はどれもすでに意味を持ち、
        # 暖色は afmhot に紛れるからである。
        ax = fig.add_subplot(grid[0, 0])
        ax.imshow(shown, cmap="afmhot", interpolation="nearest",
                  vmin=np.percentile(shown, 1), vmax=np.percentile(shown, 99.8))
        ax.axhline(row, color="white", lw=2.0, ls="--",
                   path_effects=[pe.withStroke(linewidth=4, foreground="black")])
        _label(ax, (2, row + 2.5), text["row"], va="top", fontsize=12)
        _label(ax, (40, 40), text["fiber"], fontsize=12)
        _label(ax, (74, 42), text["narrow"], ha="center", va="bottom", fontsize=12)
        _label(ax, (79, 12), text["particle"], ha="center", va="bottom", fontsize=12)
        image_panel(ax, text["a"])

        ax = fig.add_subplot(grid[0, 1])
        counts, edges = calibrator.histx[0], calibrator.histx[1]
        centres = (edges[1:] + edges[:-1]) / 2
        best = calibrator.outx.best_values
        mu, sigma = best["pv1_center"], best["pv1_sigma"]
        lo, hi = mu - params.threshold_factor * sigma, mu + params.threshold_factor * sigma
        colours = np.where(centres > hi, _RISE_COLOUR, np.where(centres < lo, _FALL_COLOUR, "0.75"))
        ax.bar(centres, counts, width=edges[1] - edges[0], color=colours, lw=0)
        fine = np.linspace(edges[0], edges[-1], 400)
        ax.plot(fine, calibrator.outx.eval(x=fine), color="black", lw=2.0, label=text["fit"])
        for v in (lo, hi):
            ax.axvline(v, color="0.25", ls=":", lw=1.6)
        handles, labels = ax.get_legend_handles_labels()
        for colour, key in (("0.75", "band"), (_RISE_COLOUR, "rise"), (_FALL_COLOUR, "fall")):
            handles.append(plt.Rectangle((0, 0), 1, 1, color=colour))
            labels.append(text[key])
        ax.set_xlim(edges[0], edges[-1])
        ax.set_xlabel(text["diff"], fontsize=12)
        ax.set_ylabel(text["counts"], fontsize=12)
        ax.legend(handles, labels, fontsize=10, loc="upper right", framealpha=0.9)
        ax.set_title(text["b"], fontsize=13, loc="left")

        inner = grid[0, 2:].subgridspec(2, 1, height_ratios=(2.2, 1.0), hspace=0.08)
        ax = fig.add_subplot(inner[0])
        cols = np.arange(shown.shape[1])
        ax.plot(cols, shown[row], color="black", lw=1.8, marker="o", ms=3)
        top = float(shown[row].max())
        ax.set_ylim(float(shown[row].min()) - 0.1, top * 1.45)
        for start, stop, pattern, ok in runs:
            if ok:
                colour = _MARK_COLOUR
            elif kept_x[row, start:stop].any():
                colour = _KEPT_COLOUR
            else:
                colour = _DROPPED_COLOUR
            ax.axvspan(start - 0.5, stop - 0.5, color=colour, alpha=0.25, lw=0)
            ax.text((start + stop - 1) / 2, top * 1.42, text["p%d" % pattern],
                    ha="center", va="top", fontsize=11, color=colour, path_effects=outline)
        ax.set_xlim(-0.5, shown.shape[1] - 0.5)
        ax.set_ylabel(text["height"], fontsize=12)
        ax.tick_params(labelbottom=False)
        ax.set_title(text["c"], fontsize=13, loc="left")
        ax = fig.add_subplot(inner[1])
        strip = tri_x[row][None, :] + 1
        ax.imshow(strip, cmap=ListedColormap([_FALL_COLOUR, "white", _RISE_COLOUR]),
                  vmin=0, vmax=2, aspect="auto", interpolation="nearest",
                  extent=(-0.5, shown.shape[1] - 0.5, 0.5, -0.5))
        ax.vlines(np.arange(-0.5, shown.shape[1]), -0.5, 0.5, color="0.7", lw=0.4)
        # An axis label like the height's above, not a tick label, which would
        # reach into b in English.
        # 上の高さと同じく軸ラベルにする。目盛りの文字にすると英語では b にはみ出す。
        ax.set_yticks([])
        ax.set_ylabel(text["ternary"], fontsize=12)
        ax.set_xlabel(text["column"], fontsize=12)
        fig.align_ylabels([fig.axes[-2], ax])

        ax = fig.add_subplot(grid[1, 0])
        _pixels(ax, np.ones_like(tri_x), "white")
        _pixels(ax, tri_x > 0, _RISE_COLOUR)
        _pixels(ax, tri_x < 0, _FALL_COLOUR)
        ax.axhline(row, color="0.3", lw=1.2, ls="--")
        image_panel(ax, text["d"])

        def marks(ax, fill, short, kept, title):
            _pixels(ax, np.ones_like(fill), "white")
            _pixels(ax, fill & ~kept, _MARK_COLOUR)
            _pixels(ax, kept, _KEPT_COLOUR)
            _pixels(ax, short & ~kept, _DROPPED_COLOUR)
            image_panel(ax, title)

        ax = fig.add_subplot(grid[1, 1])
        marks(ax, fill_x, short_x, kept_x, text["e"])
        ax.axhline(row, color="0.3", lw=1.2, ls="--")
        ax = fig.add_subplot(grid[1, 2])
        marks(ax, fill_y, short_y, kept_y, text["f"])
        # g: raw_mask itself, in black and white as GUI01 shows a mask.
        # g：raw_mask そのものを、GUI01 がマスクを表示するのと同じく白黒で描く。
        ax = fig.add_subplot(grid[1, 3])
        ax.imshow(union, cmap="gray", vmin=0, vmax=1, interpolation="nearest")
        image_panel(ax, text["g"])

        handles = [plt.Rectangle((0, 0), 1, 1, color=c) for c in
                   (_MARK_COLOUR, _KEPT_COLOUR, _DROPPED_COLOUR)]
        fig.legend(handles, [text["marks"], text["short_kept"].replace("\n", " "),
                             text["short_dropped"]],
                   loc="lower center", ncol=3, fontsize=12, frameon=False,
                   bbox_to_anchor=(0.5, 0.0))
        fig.savefig(path, dpi=80, bbox_inches="tight", pad_inches=0.1)
        plt.close(fig)


_ROW_EXAMPLE_HEIGHT = (0, 0, 3, 6, 6, 3, 0, 0)

_ROW_EXAMPLE_TEXT = {
    "en": dict(
        pixel="pixel index", height="height", diff="difference (at the right pixel)",
        ternary="ternary", mark="mark", rise="rise", flat="flat", fall="fall",
        pattern="pattern 1  [+1, 0, −1]",
        after="after the descent:\nnot marked"),
    "ja": dict(
        pixel="画素番号", height="高さ", diff="差（右の画素に置く）",
        ternary="3 値", mark="印", rise="上り", flat="平ら", fall="下り",
        pattern="パターン 1　[+1, 0, −1]",
        after="下りきった後の画素：\n印を付けない"),
}


def _draw_row_example(path, lang):
    """
    Draw how `BGCalibrator._extract_fiber` marks one row crossing a fiber.
    繊維を横切る 1 行に `BGCalibrator._extract_fiber` が印を付ける様子を描く。

    Notes
    -----
    The row runs through the real `BGCalibrator._difXY` and
    `BGCalibrator._extract_fiber`; as the document states, every nonzero
    difference is taken to exceed the noise width, so the ternary value is its
    sign. The figure fails to build when the marks are no longer the ones the
    document describes.
    行は実際の `BGCalibrator._difXY` と `BGCalibrator._extract_fiber` に通す。文書の
    とおり 0 でない差はどれもノイズの幅を超えるものとし、3 値はその符号とする。印が
    文書の述べるものでなくなれば図は作れない。
    """
    from matplotlib.patches import Rectangle
    from afm_nanofiber_analyzer.pipeline import ProcParams, build_stages

    text = _ROW_EXAMPLE_TEXT[lang]
    params = ProcParams()
    calibrator = build_stages(params).bg_calibrator
    height = np.array([_ROW_EXAMPLE_HEIGHT], dtype=float)
    dif_x, _ = calibrator._difXY(height)
    tri = np.sign(dif_x).astype(int)
    fill, _ = calibrator._extract_fiber(tri, np.zeros_like(tri))
    # A difference of index k is h[k + 1] - h[k]; `_bg_generate` places it,
    # and the mark at index k, on pixel k + 1.
    # 添字 k の差は h[k + 1] - h[k] であり、`_bg_generate` はそれと添字 k の印を
    # 画素 k + 1 に置く。
    h = height[0]
    n = h.size
    diff = np.full(n, np.nan)
    diff[1:] = dif_x[0]
    ternary = np.zeros(n, dtype=int)
    ternary[1:] = tri[0]
    marked = np.zeros(n, dtype=bool)
    marked[1:] = fill[0] > 0
    runs = _row_runs(tri[0], params.fiber_detect_factor, params.noise_detect_factor)

    # The document's statements: pattern 1 is the only match, it marks pixels
    # 2-5, and pixel 6, the last of the fall, is back at height 0 and unmarked.
    # 文書の記述：一致はパターン 1 だけで、画素 2〜5 に印を付け、下りの最後の画素 6
    # は高さ 0 に戻っていて印が付かない。
    if [(start + 1, stop + 1, p, ok) for start, stop, p, ok in runs] != [(2, 6, 1, True)]:
        raise RuntimeError("the example row no longer matches pattern 1 alone")
    if np.nonzero(marked)[0].tolist() != [2, 3, 4, 5]:
        raise RuntimeError("_extract_fiber no longer marks pixels 2-5 of the example row")
    if not (ternary[6] == -1 and h[6] == 0 and not marked[6]):
        raise RuntimeError("pixel 6 is no longer the unmarked end of the fall")

    # Runs of equal ternary value on the pixel grid, from the run-length code.
    # 画素の格子上で 3 値が等しい区間（ランレングス符号から）。
    change = np.where(np.diff(ternary[1:]) != 0)[0]
    starts = np.concatenate([[0], change + 1]) + 1
    stops = np.concatenate([starts[1:], [n]])
    segments = {}
    for start, stop in zip(starts, stops):
        value = ternary[start]
        if start >= 2 and stop <= 7:
            segments[{1: "rise", 0: "flat", -1: "fall"}[value]] = (start, stop)
    if sorted(segments) != ["fall", "flat", "rise"]:
        raise RuntimeError("the example row no longer has one rise, flat and fall run")

    colour_of = {1: _RISE_COLOUR, 0: "white", -1: _FALL_COLOUR}
    with plt.rc_context(_font_context(lang)):
        fig, (top, table) = plt.subplots(
            2, 1, figsize=(11.0, 7.6), sharex=True,
            gridspec_kw=dict(height_ratios=(1.5, 1.6), hspace=0.04))

        # Heights as bars, and each difference as an arrow from the left
        # pixel's top to the right one's, coloured by its ternary value.
        # 高さを棒で描き、各差を左の画素の頂から右の画素の頂への矢印として、3 値の
        # 色で描く。
        top.bar(np.arange(n), h, width=0.62, color="#c9c9c9", ec="0.35", lw=1.0)
        for k in range(1, n):
            if ternary[k] != 0:
                _arrow(top, (k - 1, h[k - 1]), (k, h[k]), colour=colour_of[ternary[k]])
        top.set_ylim(0, h.max() * 1.12)
        top.set_yticks([])
        for side in ("top", "right", "left"):
            top.spines[side].set_visible(False)
        top.text(-0.75, h.max() * 0.5, text["height"], ha="right", va="center", fontsize=15)

        # One row of cells per quantity, aligned with the pixels above; the
        # pixel index has no cell, since it is a position, not a value.
        # 量ごとに 1 行のセルを並べ、上の画素にそろえる。画素番号は値ではなく位置
        # なので、セルにしない。
        def signed(value):
            return ("%+d" % value).replace("-", "−") if value else "0"

        rows = ("pixel", "height", "diff", "ternary", "mark")
        for r, key in enumerate(rows):
            table.text(-0.75, r, text[key], ha="right", va="center", fontsize=15)
            for k in range(n):
                face, label = "white", ""
                if key == "pixel":
                    label = str(k)
                elif key == "height":
                    label = "%g" % h[k]
                elif key == "diff":
                    if np.isnan(diff[k]):
                        face = "0.88"
                    else:
                        label = signed(diff[k])
                elif key == "ternary":
                    if k == 0:
                        face = "0.88"
                    else:
                        face = colour_of[ternary[k]]
                        label = signed(ternary[k])
                elif marked[k]:
                    face, label = _MARK_COLOUR, "#"
                if key != "pixel":
                    table.add_patch(Rectangle((k - 0.45, r - 0.42), 0.9, 0.84, fc=face,
                                              ec="0.35", lw=1.0))
                light = face in (_RISE_COLOUR, _FALL_COLOUR, _MARK_COLOUR)
                table.text(k, r, label, ha="center", va="center", fontsize=15,
                           color="white" if light else "black",
                           fontweight="normal")

        # The runs of the ternary row and the pattern they form, under the table.
        # 3 値の行の区間と、それがなすパターンを表の下に示す。
        def bracket(start, stop, y, label, colour):
            left, right = start - 0.42, stop - 1 + 0.42
            table.plot([left, left, right, right], [y - 0.12, y, y, y - 0.12],
                       color=colour, lw=2.4, solid_capstyle="butt")
            _label(table, ((left + right) / 2, y + 0.1), label, colour=colour,
                   ha="center", va="top", fontsize=15)

        y_runs = len(rows) - 0.3
        bracket(*segments["rise"], y_runs, text["rise"], _RISE_COLOUR)
        bracket(*segments["flat"], y_runs, text["flat"], "0.25")
        bracket(*segments["fall"], y_runs, text["fall"], _FALL_COLOUR)
        bracket(segments["rise"][0], segments["fall"][1], y_runs + 0.85, text["pattern"],
                "black")

        # The last pixel of the fall, left unmarked.
        # 印を付けない下りの最後の画素。
        mark_row = rows.index("mark")
        table.add_patch(Rectangle((6 - 0.45, mark_row - 0.42), 0.9, 0.84, fill=False,
                                  ec=_DROPPED_COLOUR, lw=3.0, zorder=6))
        table.annotate(text["after"], xy=(6.45, mark_row), xytext=(7.75, mark_row + 1.1),
                       fontsize=14, color=_DROPPED_COLOUR, ha="left", va="center",
                       arrowprops=dict(arrowstyle="-|>", color=_DROPPED_COLOUR, lw=2.0))

        table.set_xlim(-0.6, n - 0.4)
        table.set_ylim(y_runs + 1.25, -0.6)
        table.axis("off")
        fig.savefig(path, dpi=80, bbox_inches="tight", pad_inches=0.1)
        plt.close(fig)


_CLEANUP_TEXT = {
    "en": dict(
        a="a  Height\ncrop = original[1:, 1:]",
        b="b  Marks of Step 1 (cyan)\n_bg_generate → raw_mask",
        c="c  After removing the small components\n_bg_generate → raw_mask (overwritten)",
        d="d  Dilated without removing them\n_bg_generate → fiber_mask",
        e="e  Removed, then dilated (default)\n_bg_generate → fiber_mask",
        f="f  Corrected height: not removed − default\ndifference of calibrated_image",
        g="g  Corrected height without dilation\n_bg_calibrate → calibrated_image",
        h="h  Corrected height with dilation (default)\n_bg_calibrate → calibrated_image",
        i="i  Corrected height along the green row\nthis row of calibrated_image in g and h",
        no_dilation="without dilation", dilation="with dilation (default)",
        height="height (nm)", diff="difference (nm)", column="column (pixels)"),
    "ja": dict(
        a="a  高さ\ncrop = original[1:, 1:]",
        b="b  手順 1 の印（水色）\n_bg_generate → raw_mask",
        c="c  小さなかたまりを消した後\n_bg_generate → raw_mask（上書き）",
        d="d  消さずに膨張させたマスク\n_bg_generate → fiber_mask",
        e="e  消してから膨張させたマスク（既定）\n_bg_generate → fiber_mask",
        f="f  補正後の高さの差：消さない − 既定\ncalibrated_image の差",
        g="g  膨張させずに補正した高さ\n_bg_calibrate → calibrated_image",
        h="h  膨張させて補正した高さ（既定）\n_bg_calibrate → calibrated_image",
        i="i  緑の行に沿った補正後の高さ\ng と h の calibrated_image のこの行",
        no_dilation="膨張なし", dilation="膨張あり（既定）",
        height="高さ（nm）", diff="差（nm）", column="列（画素）"),
}


# Opacity of the cyan mask over the afmhot heights in the cleanup figure.
# 小さなかたまりの削除の図で、afmhot の高さに重ねる水色のマスクの不透明度。
_CLEANUP_MASK_ALPHA = 0.55


def _cleanup_scene():
    """
    A tilted, noisy synthetic scan with two straight fibers crossing it obliquely.
    傾いた雑音のある合成スキャン。2 本のまっすぐな繊維が斜めに横切る。
    """
    shape = (160, 240)
    rng = np.random.default_rng(3)
    yy, xx = np.mgrid[0:shape[0], 0:shape[1]].astype(float)
    height = 0.004 * xx + 0.003 * yy + rng.normal(0.0, 0.06, shape)
    height += 2.0 * np.exp(-_segment_distance(shape, (150, 20), (10, 120)) ** 2 / (2 * 2.0 ** 2))
    height += 2.0 * np.exp(-_segment_distance(shape, (20, 140), (140, 220)) ** 2 / (2 * 2.5 ** 2))
    return height


def _draw_mask_cleanup(path, lang):
    """
    Draw how `BGCalibrator._bg_generate` removes small components from the mask and dilates it.
    `BGCalibrator._bg_generate` がマスクから小さなかたまりを消して膨張させる様子を描く。

    Notes
    -----
    The scene runs through the real `BGCalibrator` three times: with the
    defaults, with ``min_mask_component_area`` = 1 (nothing removed) and with
    ``mask_dilation`` = 0. The marks of Step 1 are read from the input of
    `BGCalibrator._bg_generate`; the masks drawn from them are checked against
    the holes the calibrator left in ``bg_only``, and the statements of the
    caption are checked, so the figure fails to build when they no longer hold.
    場面は実際の `BGCalibrator` に 3 回通す。既定の設定、``min_mask_component_area``
    = 1（何も消さない）、``mask_dilation`` = 0 である。手順 1 の印は
    `BGCalibrator._bg_generate` の入力から読む。それから描くマスクは calibrator が
    ``bg_only`` に残した穴と照らし合わせ、キャプションの記述も確かめるので、
    成り立たなくなれば図は作れない。
    """
    from afm_nanofiber_analyzer.pipeline import ProcParams, build_stages
    from afm_nanofiber_analyzer.processed_image import ProcessedImage

    text = _CLEANUP_TEXT[lang]
    params = ProcParams()
    height = _cleanup_scene()
    shown = height[1:, 1:]

    def run(**changes):
        calibrator = build_stages(ProcParams(**changes)).bg_calibrator
        captured = []
        generate = calibrator._bg_generate

        def spy(original, fill_x, fill_y):
            captured.append((np.abs(fill_x[1:, :]) + np.abs(fill_y[:, 1:])) > 0)
            return generate(original, fill_x, fill_y)

        calibrator._bg_generate = spy
        image = ProcessedImage(original_AFM=height, name="cleanup")
        calibrator(image)
        return calibrator, image.calibrated_image, captured[0]

    default, corrected, marks = run()
    kept_all, corrected_kept, _ = run(min_mask_component_area=1)
    _, corrected_bare, _ = run(mask_dilation=0)

    n_cc, labels, stats, _centroids = cv2.connectedComponentsWithStats(
        marks.astype(np.uint8), connectivity=8)
    keep = np.zeros(n_cc, dtype=bool)
    keep[1:] = stats[1:, cv2.CC_STAT_AREA] >= params.min_mask_component_area
    cleaned = keep[labels]
    side = 2 * params.mask_dilation + 1
    kernel = np.ones((side, side), dtype=np.uint8)
    dilated_raw = cv2.dilate(marks.astype(np.uint8), kernel).astype(bool)
    dilated = cv2.dilate(cleaned.astype(np.uint8), kernel).astype(bool)
    # The masks drawn are the holes the calibrator left in the background.
    # 描くマスクは、calibrator が背景に残した穴そのものである。
    if not (np.array_equal(dilated, np.isnan(default.bg_only))
            and np.array_equal(dilated_raw, np.isnan(kept_all.bg_only))):
        raise RuntimeError("the masks no longer repeat BGCalibrator._bg_generate")
    small = int((~keep[1:]).sum())
    if small < 20:
        raise RuntimeError("the scene no longer scatters small marks")

    # The caption's statement on f: the corrected heights differ where an
    # enlarged hole lies, in every quarter of the image.
    # f についてのキャプションの記述：広がった穴の部分で補正後の高さが変わり、
    # それは画像の 4 つの区画のどれにもある。
    diff = corrected_kept - corrected
    changed = np.abs(diff) > 1e-6
    rows, cols = changed.shape
    for quarter in ((slice(0, rows // 2), slice(0, cols // 2)),
                    (slice(0, rows // 2), slice(cols // 2, None)),
                    (slice(rows // 2, None), slice(0, cols // 2)),
                    (slice(rows // 2, None), slice(cols // 2, None))):
        if not changed[quarter].any():
            raise RuntimeError("the difference no longer spreads over the image")

    # The row drawn in i: where leaving out the dilation lowers the corrected
    # height beside a fiber the most, outside the dilated mask of the default.
    # i に描く行：膨張しないことで繊維の脇の補正後の高さがいちばん下がる行。
    # 既定の膨張したマスクの外で測る。
    lowered = np.where(dilated | ~cv2.dilate(cleaned.astype(np.uint8),
                                             np.ones((15, 15), np.uint8)).astype(bool),
                       0.0, corrected_bare - corrected)
    row = int(np.argmin(lowered.min(axis=1)))
    if lowered[row].min() > -0.2:
        raise RuntimeError("leaving out the dilation no longer darkens a fiber's side")

    from matplotlib.colors import Normalize, to_rgb

    with plt.rc_context(_font_context(lang)):
        fig = plt.figure(figsize=(24.0, 8.8))
        outer = fig.add_gridspec(2, 1, hspace=0.22)
        top = outer[0].subgridspec(1, 5, wspace=0.42)
        bottom = outer[1].subgridspec(1, 4, wspace=0.4)
        # The mask is blended into the RGB of the height image, so no
        # resampling of a transparent layer can tint its edges, and it is
        # translucent so the heights under it stay readable.
        # マスクは高さ画像の RGB に混ぜて塗り込む。透明な層の拡大縮小で縁に色が
        # 付くことがないようにするためである。半透明にして、下の高さも読めるようにする。
        shading = plt.get_cmap(_HEIGHT_CMAP)(
            Normalize(float(np.percentile(shown, 0.5)), float(np.percentile(shown, 99.5)),
                      clip=True)(shown))[..., :3]
        flat = dict(cmap=_HEIGHT_CMAP, vmin=-0.3, vmax=0.6)

        def image_panel(ax, title):
            ax.set_xticks([])
            ax.set_yticks([])
            ax.set_title(title, fontsize=13, loc="left")

        def colour_bar(ax, im, label):
            bar = fig.colorbar(im, cax=ax.inset_axes([1.03, 0.0, 0.05, 1.0]))
            bar.set_label(label, fontsize=11)

        # a: the heights alone, which b to e cover with the mask.
        # a：高さだけ。b〜e ではマスクがこれを覆う。
        ax = fig.add_subplot(top[0, 0])
        im = ax.imshow(shown, cmap=_HEIGHT_CMAP, interpolation="nearest",
                       vmin=float(np.percentile(shown, 0.5)),
                       vmax=float(np.percentile(shown, 99.5)))
        image_panel(ax, text["a"])
        colour_bar(ax, im, text["height"])

        for i, (mask, key) in enumerate(((marks, "b"), (cleaned, "c"),
                                         (dilated_raw, "d"), (dilated, "e"))):
            ax = fig.add_subplot(top[0, 1 + i])
            painted = shading.copy()
            painted[mask] = ((1.0 - _CLEANUP_MASK_ALPHA) * shading[mask]
                             + _CLEANUP_MASK_ALPHA * np.array(to_rgb(_MASK_COLOUR)))
            ax.imshow(painted, interpolation="nearest")
            image_panel(ax, text[key])

        ax = fig.add_subplot(bottom[0, 0])
        v = float(np.percentile(np.abs(diff), 99.9))
        im = ax.imshow(diff, cmap="RdBu_r", vmin=-v, vmax=v, interpolation="nearest")
        image_panel(ax, text["f"])
        colour_bar(ax, im, text["diff"])

        for i, (image_, key) in enumerate(((corrected_bare, "g"), (corrected, "h"))):
            ax = fig.add_subplot(bottom[0, 1 + i])
            im = ax.imshow(image_, interpolation="nearest", **flat)
            ax.axhline(row, ls="--", **_section_style())
            image_panel(ax, text[key])
            colour_bar(ax, im, text["height"])

        ax = fig.add_subplot(bottom[0, 3])
        x = np.arange(shown.shape[1])
        ax.plot(x, corrected_bare[row], color=_FALL_COLOUR, lw=1.8, label=text["no_dilation"])
        ax.plot(x, corrected[row], color="0.35", lw=1.4, label=text["dilation"])
        ax.axhline(0.0, color="0.6", lw=1.0)
        ax.set_ylim(-0.8, 2.4)
        ax.set_xlim(0, x[-1])
        ax.set_xlabel(text["column"], fontsize=12)
        # The height axis goes on the right, clear of the colour bar of h.
        # 高さの軸は右に置き、h の色の目盛りと重ならないようにする。
        ax.yaxis.tick_right()
        ax.yaxis.set_label_position("right")
        ax.set_ylabel(text["height"], fontsize=12)
        ax.legend(fontsize=11, loc="upper right")
        ax.set_title(text["i"], fontsize=13, loc="left")
        fig.savefig(path, dpi=80, bbox_inches="tight", pad_inches=0.1)
        plt.close(fig)


# The part of the bundled tunicate scan drawn in the overview, as
# ``(x0, x1, y0, y1)`` of the analysis image, and the part enlarged in its last
# panel.
# 全体図に描く同梱 tunicate スキャンの部分（解析画像の ``(x0, x1, y0, y1)``）と、
# 最後のパネルで拡大する部分。
OVERVIEW_SCAN = "tunicate"
OVERVIEW_CROP = (96, 352, 608, 864)
OVERVIEW_ZOOM = (136, 200, 650, 714)

_CENTERLINE_COLOUR = "#6a3d9a"
_KINK_MARK_COLOUR = "#d81b60"
# The overview draws d to f on the black-and-white skeleton image, as GUI01
# shows it, where the dark purple of the centerline disappears into the black;
# this purple reads on both the black background and the white skeleton.
# 全体図の d〜f は GUI01 と同じ白黒のスケルトン画像の上に描く。そこでは中心線の
# 濃い紫が黒に沈むので、黒い背景と白いスケルトンのどちらの上でも見える紫を使う。
_OVERVIEW_CENTERLINE_COLOUR = "#a259e6"

_OVERVIEW_TEXT = {
    "en": dict(
        a="a  Raw height\noriginal_image[1:, 1:]",
        b="b  1. Background correction\nBGCalibrator → calibrated_image",
        c="c  2. Binarization (the mask)\nSegmenter → binarized_image",
        d="d  3. Skeletonization\nSkeletonizer → skeleton_image, ep, bp",
        e="e  4. Kink detection: centerline and kinks\n"
          "KinkDetector → all_kink_coordinates\ncenterline: place_centerline → Fiber.xtrack, Fiber.ytrack",
        f="f  Part of d and e enlarged",
        height="height (nm)", end="endpoint (ep)", branch="branch point (bp)",
        centerline="centerline", kink="kink", zoom="f"),
    "ja": dict(
        a="a  生の高さ\noriginal_image[1:, 1:]",
        b="b  1. 背景補正\nBGCalibrator → calibrated_image",
        c="c  2. 二値化（マスク）\nSegmenter → binarized_image",
        d="d  3. 細線化\nSkeletonizer → skeleton_image、ep、bp",
        e="e  4. キンク検出：中心線とキンク\n"
          "KinkDetector → all_kink_coordinates\n中心線：place_centerline → Fiber.xtrack、Fiber.ytrack",
        f="f  d と e の一部を拡大",
        height="高さ (nm)", end="端点（ep）", branch="分岐点（bp）",
        centerline="中心線", kink="キンク", zoom="f"),
}


def _bundled_scan(scan):
    """
    Analyze a bundled scan with the defaults (cached) and return its bundle path and fibers.
    同梱スキャンを既定の設定で解析し（キャッシュ）、バンドルのパスと繊維を返す。
    """
    from pathlib import Path

    import bundle_cache
    import kink_reference_score as krs
    from afm_nanofiber_analyzer.pipeline import ProcParams

    cache = str(bundle_cache.cache_root(Path(PROJECT_ROOT) / ".tmp" / "kink_reference_cache"))
    _image, fibers = krs.prepare_scan(scan, cache, ProcParams())
    stem = os.path.splitext(os.path.basename(krs.SCANS[scan]))[0]
    return os.path.join(cache, stem + ".b2z"), os.path.join(PROJECT_ROOT, krs.SCANS[scan]), fibers


def _draw_pipeline_overview(path, lang):
    """
    Draw what each of the four stages writes, on one part of a bundled scan.
    同梱スキャンの一部について、4 つの段階がそれぞれ書き出すものを描く。

    Notes
    -----
    The arrays are those the default analysis stores in the bundle; the raw
    height is the input file with its first row and column cut off, on the grid
    of the analysis image. The figure fails to build when the part drawn no
    longer holds an endpoint, a branch point and a kink, which its legends name.
    The panels are drawn as GUI01 previews the stages: heights in afmhot, the
    mask and the skeleton in black and white, and the points in colour on the
    skeleton.
    配列は既定の解析がバンドルに保存したもの。生の高さは入力ファイルから最初の行と
    列を除いたもので、解析画像の格子に合う。描く部分に端点・分岐点・キンクが
    なくなれば（凡例がそれらを挙げている）図は作れない。
    各パネルは GUI01 が各段階を表示するのと同じに描く。高さは afmhot、マスクと
    スケルトンは白黒、点はスケルトンの上に色で重ねる。
    """
    from afm_nanofiber_analyzer.afm_io import load_afm_image
    from afm_nanofiber_analyzer.blosc2_io import load_bundle

    text = _OVERVIEW_TEXT[lang]
    bundle_path, input_path, fibers = _bundled_scan(OVERVIEW_SCAN)
    bundle = load_bundle(bundle_path)
    raw = np.asarray(load_afm_image(input_path), dtype=float)[1:, 1:]
    x0, x1, y0, y1 = OVERVIEW_CROP
    crop = (slice(y0, y1), slice(x0, x1))
    calibrated = np.asarray(bundle["calibrated"], dtype=float)
    kx, ky = np.asarray(bundle["kp"], dtype=float)
    inside = (kx >= x0) & (kx < x1) & (ky >= y0) & (ky < y1)
    ends = np.argwhere(np.asarray(bundle["ep"])[crop] > 0)
    branches = np.argwhere(np.asarray(bundle["bp"])[crop] > 0)
    zx0, zx1, zy0, zy1 = OVERVIEW_ZOOM
    in_zoom = (kx >= zx0) & (kx < zx1) & (ky >= zy0) & (ky < zy1)
    if not (inside.any() and len(ends) and len(branches) and in_zoom.any()):
        raise RuntimeError("the part of the scan drawn in the overview no longer holds "
                           "an endpoint, a branch point and a kink")
    lines = [(np.asarray(f.xtrack, float) + float(f.data[0]),
              np.asarray(f.ytrack, float) + float(f.data[1])) for f in fibers]

    with plt.rc_context(_font_context(lang)):
        fig, axes = plt.subplots(2, 3, figsize=(19.5, 13.6))
        axes = axes.ravel()

        def show(ax, part, window, **style):
            a0, a1, b0, b1 = window
            im = ax.imshow(part, interpolation="nearest",
                           extent=(a0 - 0.5, a1 - 0.5, b1 - 0.5, b0 - 0.5), **style)
            ax.set_xlim(a0 - 0.5, a1 - 0.5)
            ax.set_ylim(b1 - 0.5, b0 - 0.5)
            ax.set_xticks([])
            ax.set_yticks([])
            return im

        # a and b: heights in afmhot, as GUI01's Original and Calibrated panels.
        # a と b：GUI01 の Original と Calibrated のパネルと同じく、高さを afmhot で描く。
        def height(ax, image):
            part = image[crop]
            im = show(ax, part, OVERVIEW_CROP, cmap="afmhot",
                      vmin=np.percentile(part, 1), vmax=np.percentile(part, 99.5))
            bar = fig.colorbar(im, cax=ax.inset_axes([1.02, 0.0, 0.04, 1.0]))
            bar.set_label(text["height"], fontsize=12)

        # c to f: the stored binary images in black and white, as GUI01's
        # Binarized and Skeletonized panels.
        # c〜f：GUI01 の Binarized と Skeletonized のパネルと同じく、保存された二値画像を白黒で描く。
        def binary(ax, key, window):
            a0, a1, b0, b1 = window
            show(ax, np.asarray(bundle[key])[b0:b1, a0:a1] > 0, window, cmap="gray",
                 vmin=0, vmax=1)

        height(axes[0], raw)
        axes[0].set_title(text["a"], fontsize=14, loc="left")
        height(axes[1], calibrated)
        axes[1].set_title(text["b"], fontsize=14, loc="left")
        binary(axes[2], "binarized", OVERVIEW_CROP)
        axes[2].set_title(text["c"], fontsize=14, loc="left")

        def points(ax, key, window, colour, size, width):
            a0, a1, b0, b1 = window
            found = np.argwhere(np.asarray(bundle[key])[b0:b1, a0:a1] > 0)
            ax.plot(found[:, 1] + a0, found[:, 0] + b0, "o", ms=size, mfc="none", mec=colour,
                    mew=width)

        def centerlines(ax, lw):
            for x, y in lines:
                ax.plot(x, y, color=_OVERVIEW_CENTERLINE_COLOUR, lw=lw)

        binary(axes[3], "skeletonized", OVERVIEW_CROP)
        points(axes[3], "ep", OVERVIEW_CROP, _END_COLOUR, 13, 3)
        points(axes[3], "bp", OVERVIEW_CROP, _BRANCH_COLOUR, 13, 3)
        axes[3].set_title(text["d"], fontsize=14, loc="left")

        binary(axes[4], "skeletonized", OVERVIEW_CROP)
        centerlines(axes[4], 1.8)
        axes[4].plot(kx[inside], ky[inside], "o", ms=14, mfc="none", mec=_KINK_MARK_COLOUR,
                     mew=2.8)
        for ax in axes[3:5]:
            ax.add_patch(plt.Rectangle((zx0 - 0.5, zy0 - 0.5), zx1 - zx0, zy1 - zy0, fill=False,
                                       ec="white", lw=1.8, ls="--"))
            _label(ax, (zx1 + 1, zy0), text["zoom"], va="top", fontsize=16)
        axes[4].set_title(text["e"], fontsize=14, loc="left")

        binary(axes[5], "skeletonized", OVERVIEW_ZOOM)
        centerlines(axes[5], 3.0)
        points(axes[5], "ep", OVERVIEW_ZOOM, _END_COLOUR, 26, 3.5)
        points(axes[5], "bp", OVERVIEW_ZOOM, _BRANCH_COLOUR, 26, 3.5)
        axes[5].plot(kx[in_zoom], ky[in_zoom], "o", ms=30, mfc="none", mec=_KINK_MARK_COLOUR,
                     mew=3.5)
        axes[5].set_title(text["f"], fontsize=14, loc="left")

        handles = [plt.Line2D([], [], ls="none", marker="o", ms=13, mfc="none", mec=_END_COLOUR,
                              mew=3),
                   plt.Line2D([], [], ls="none", marker="o", ms=13, mfc="none",
                              mec=_BRANCH_COLOUR, mew=3),
                   plt.Line2D([], [], color=_OVERVIEW_CENTERLINE_COLOUR, lw=3),
                   plt.Line2D([], [], ls="none", marker="o", ms=14, mfc="none",
                              mec=_KINK_MARK_COLOUR, mew=3)]
        names = [text[k] for k in ("end", "branch", "centerline", "kink")]
        fig.tight_layout(rect=(0, 0.04, 1, 1), h_pad=2.5, w_pad=4.0)
        fig.legend(handles, names, loc="lower center", ncol=4, fontsize=14, frameon=False)
        fig.savefig(path, dpi=70, bbox_inches="tight", pad_inches=0.05)
        plt.close(fig)


_GLOBAL_COLOUR = "#e07b00"
_LOCAL_COLOUR = "#7b3294"
# Figure 8 draws the height in afmhot, so the global test is blue there, not
# orange, and the row is green, not yellow: no warm colour over a warm one.
# 図 8 は高さを afmhot で描くので、暖色の上に暖色を重ねないよう、全体の判定は橙
# ではなく青、読む行は黄ではなく緑にする。
_GLOBAL_TEST_COLOUR = "#2f6bff"
_ROW_LINE_COLOUR = "#1fa84f"

_THRESHOLD_TEXT = {
    "en": dict(
        a="a  Height (synthetic)\nand the row read in b\nimage of _binaryzation",
        cbar="height (nm)",
        b="b  The row: height and the two thresholds\nthreshold_local → local_threshold",
        c="c  Global test alone:  h > global_threshold\nimage > global_threshold → binary_global",
        d="d  Local test alone:  h > local threshold\nimage > local_threshold → binary_local",
        e="e  Both (the mask of §2.1)\nSegmenter._binaryzation → binary_final",
        row="row read in b", pair="two fibers\nclose together", lone="single fiber",
        empty="empty substrate",
        height="height", global_t="global_threshold", local_t="local threshold",
        column="column (px)", ylabel="height (nm)",
        s_global="h > global", s_local="h > local", s_both="both",
        joined="joined", apart="kept apart", noise="noise marked",
        legend=("pixels above global_threshold", "pixels above the local threshold",
                "pixels above both (the mask)", "the row read in b")),
    "ja": dict(
        a="a  高さ（合成）と b で読む行\n_binaryzation の image",
        cbar="高さ (nm)",
        b="b  その行：高さと 2 つのしきい値\nthreshold_local → local_threshold",
        c="c  全体のしきい値だけ：h > 全体しきい値\nimage > global_threshold → binary_global",
        d="d  局所のしきい値だけ：h > 局所しきい値\nimage > local_threshold → binary_local",
        e="e  両方（§2.1 のマスク）\nSegmenter._binaryzation → binary_final",
        row="b で読む行", pair="近接した\n2 本の繊維", lone="1 本の繊維",
        empty="何もない基板",
        height="高さ", global_t="全体しきい値", local_t="局所しきい値",
        column="列（画素）", ylabel="高さ（nm）",
        s_global="h > 全体", s_local="h > 局所", s_both="両方",
        joined="つながる", apart="分かれる", noise="ノイズに印",
        legend=("全体しきい値を超える画素", "局所しきい値を超える画素",
                "両方を超える画素（マスク）", "b で読む行")),
}


def _threshold_scene():
    """
    A corrected synthetic scan: two fibers close together, a single fiber and empty substrate.
    補正後の合成スキャン。近接した 2 本の繊維、1 本の繊維、何もない基板を含む。
    """
    shape = (60, 100)
    rng = np.random.default_rng(5)
    height = rng.normal(0.0, 0.06, shape)
    for (c0, c1), amp in (((26, 29), 2.0), ((34, 37), 1.6), ((60, 63), 1.8)):
        height += amp * np.exp(-_segment_distance(shape, (-5, c0), (65, c1)) ** 2 / (2 * 2.0 ** 2))
    return height


def _draw_two_thresholds(path, lang):
    """
    Draw the global and the local height test of `Segmenter._binaryzation`, and their AND.
    `Segmenter._binaryzation` の全体と局所の高さの判定と、その AND を描く。

    Notes
    -----
    The two tests are repeated with the code's arguments and their AND is
    compared with `Segmenter._binaryzation` itself. The figure fails to build
    when the global test alone no longer joins the two close fibers, the AND no
    longer keeps them apart, or the local test alone no longer marks the empty
    substrate that the AND leaves empty.
    2 つの判定はコードと同じ引数で繰り返し、その AND を `Segmenter._binaryzation`
    自体の出力と比べる。全体の判定だけでは近接した 2 本がつながる、AND では分かれる、
    局所の判定だけでは何もない基板に印がつき AND では空のまま、のいずれかが
    成り立たなくなれば図は作れない。
    """
    from skimage.filters import threshold_local

    from afm_nanofiber_analyzer.pipeline import ProcParams
    from afm_nanofiber_analyzer.segmenter import Segmenter

    text = _THRESHOLD_TEXT[lang]
    params = ProcParams()
    height = _threshold_scene()
    local = threshold_local(height, params.wsize_localbin)
    above_global = height > params.global_threshold
    above_local = height > local
    both = Segmenter._binaryzation(height, params.global_threshold, params.wsize_localbin)
    if not np.array_equal(both, above_global & above_local):
        raise RuntimeError("the figure no longer repeats Segmenter._binaryzation")
    row = 30
    pair = (slice(None), slice(18, 46))
    n_global = cv2.connectedComponents(above_global[pair].astype(np.uint8), connectivity=8)[0] - 1
    n_both = cv2.connectedComponents(both[pair].astype(np.uint8), connectivity=8)[0] - 1
    empty = (slice(None), slice(76, 100))
    if n_global != 1 or n_both != 2:
        raise RuntimeError("the two close fibers are no longer joined by the global test "
                           "alone and kept apart by both")
    if not above_local[empty].any() or both[empty].any() or above_global[empty].any():
        raise RuntimeError("the empty substrate is no longer marked by the local test alone only")
    # The caption says the mask of the single fiber is narrower than the
    # global test alone makes it, in every row.
    # キャプションは、1 本の繊維のマスクが、どの行でも全体の判定だけのものより細いと述べる。
    lone = (slice(None), slice(46, 76))
    if not np.all(both[lone].sum(1) < above_global[lone].sum(1)):
        raise RuntimeError("the mask of the single fiber is no longer narrower than the "
                           "global test alone makes it")

    with plt.rc_context(_font_context(lang)):
        fig = plt.figure(figsize=(19.0, 9.0))
        grid = fig.add_gridspec(2, 3, height_ratios=(1.0, 1.0), hspace=0.22, wspace=0.5)

        ax = fig.add_subplot(grid[0, 0])
        image = ax.imshow(height, cmap="afmhot", interpolation="nearest",
                          vmin=np.percentile(height, 1), vmax=np.percentile(height, 99.8))
        ax.set_xticks([])
        ax.set_yticks([])
        ax.set_title(text["a"], fontsize=13, loc="left")
        _threshold_colourbar(fig, image, ax, params.global_threshold, text["cbar"],
                             name=text["global_t"], colour=_GLOBAL_TEST_COLOUR, ls="--")
        ax.axhline(row, color=_ROW_LINE_COLOUR, lw=2.4, ls="--")
        _label(ax, (97, row - 2), text["row"], colour="#137a3a", ha="right", va="bottom",
               fontsize=12)
        _label(ax, (31.5, 8), text["pair"], ha="center", fontsize=12)
        _label(ax, (61, 52), text["lone"], ha="center", fontsize=12)
        _label(ax, (98, 44), text["empty"], ha="right", fontsize=12)

        inner = grid[0, 1:].subgridspec(2, 1, height_ratios=(2.6, 1.0), hspace=0.06)
        ax = fig.add_subplot(inner[0])
        cols = np.arange(height.shape[1])
        ax.plot(cols, height[row], color="black", lw=2.0, marker="o", ms=3, label=text["height"])
        ax.axhline(params.global_threshold, color=_GLOBAL_TEST_COLOUR, lw=2.2, ls="--",
                   label=text["global_t"])
        ax.plot(cols, local[row], color=_LOCAL_COLOUR, lw=2.2, label=text["local_t"])
        ax.set_xlim(-0.5, height.shape[1] - 0.5)
        ax.set_ylabel(text["ylabel"], fontsize=12)
        ax.tick_params(labelbottom=False)
        ax.legend(fontsize=11, loc="upper right", framealpha=0.9)
        ax.set_title(text["b"], fontsize=13, loc="left")
        ax = fig.add_subplot(inner[1])
        strips = np.stack([above_global[row], above_local[row], both[row]])
        from matplotlib.colors import to_rgba
        layer = np.ones(strips.shape + (4,))
        for k, colour in enumerate((_GLOBAL_TEST_COLOUR, _LOCAL_COLOUR, _MASK_COLOUR)):
            layer[k, strips[k]] = to_rgba(colour)
        ax.imshow(layer, aspect="auto", interpolation="nearest",
                  extent=(-0.5, height.shape[1] - 0.5, 2.5, -0.5))
        ax.vlines(np.arange(-0.5, height.shape[1]), -0.5, 2.5, color="0.75", lw=0.4)
        ax.hlines([0.5, 1.5], -0.5, height.shape[1] - 0.5, color="0.4", lw=0.8)
        ax.set_yticks([0, 1, 2])
        ax.set_yticklabels([text["s_global"], text["s_local"], text["s_both"]], fontsize=11)
        ax.set_xlabel(text["column"], fontsize=12)

        for k, (mask, colour, key) in enumerate(((above_global, _GLOBAL_TEST_COLOUR, "c"),
                                                  (above_local, _LOCAL_COLOUR, "d"),
                                                  (both, _MASK_COLOUR, "e"))):
            ax = fig.add_subplot(grid[1, k])
            ax.imshow(np.ones(height.shape), cmap="gray", vmin=0, vmax=1)
            ax.set_xticks([])
            ax.set_yticks([])
            ax.set_title(text[key], fontsize=13, loc="left")
            _pixels(ax, mask, colour, alpha=0.85)
            ax.axhline(row, color=_ROW_LINE_COLOUR, lw=1.4, ls="--")
        axes = fig.axes
        _label(axes[-3], (31.5, 6), text["joined"], ha="center", fontsize=13)
        _label(axes[-1], (31.5, 6), text["apart"], ha="center", fontsize=13)
        _label(axes[-2], (88, 6), text["noise"], ha="center", fontsize=13)
        _swatch_legend(fig, [list(zip(("fill", "fill", "fill", "dash"),
                                      (_GLOBAL_TEST_COLOUR, _LOCAL_COLOUR, _MASK_COLOUR,
                                       _ROW_LINE_COLOUR), text["legend"]))], top=0.07,
                       fontsize=13)
        fig.savefig(path, dpi=80, bbox_inches="tight", pad_inches=0.1)
        plt.close(fig)


_EDGE_COLOUR = "#1f5fbf"
_HOUGH_COLOUR = "#e07b00"
_KEEP_COLOUR = "#1fa84f"
_REMOVE_COLOUR = "#d81b60"

_LINEARITY_TEXT = {
    "en": dict(
        head_extent="Feret test: a component whose maximum Feret diameter\n"
                    "is shorter than h_length is removed\n"
                    "_max_extent_px",
        head_score="Score test: a component whose s_ratio is below h_sratio\n"
                   "is removed (panels in descending order of the score)\n"
                   "canny, hough_line, hough_line_peaks → s_ratio",
        diagonal="%s  Diagonal piece: its bounding box is\n    "
                 "short, but its maximum Feret\n    diameter is long enough",
        short="%s  Short piece: its maximum Feret\n    diameter is shorter than h_length",
        rod="%s  Straight piece: the highest score;\n    "
            "lines at slightly other angles\n    count too (%d lines)",
        gentle="%s  Gently bent piece", bent="%s  Tightly bent piece",
        blob="%s  Blob: not one line\n    longer than h_length",
        verdict_extent="Feret %.1f < h_length %d\n→ removed",
        verdict_score="s_ratio %s %s h_sratio %.1f\n→ %s",
        kept="kept", removed="removed",
        bbox="bounding box %d × %d px: used only for the\ncrop, not in the length test",
        extent_ok="Feret %.1f px ≥ h_length\n→ on to the score test",
        no_score="no Hough test, no score",
        ratio="s_ratio = votes %d (total_length)\n÷ outline pixels %d (np.sum(target_edge))",
        none="no line longer than h_length\n→ s_ratio = 0",
        pixels="component pixels: target", edges="outline pixels: canny → target_edge",
        lines="lines taken (longer than h_length):\nhough_line_peaks → accums[long_enough]",
        feret="maximum Feret diameter: _max_extent_px",
        box="bounding box: left, top, width, height",
        frame="frame and verdict: green kept, magenta removed"),
    "ja": dict(
        head_extent="最大フェレ径の検査：最大フェレ径が h_length より短いかたまりを消す\n"
                    "_max_extent_px",
        head_score="点数の検査：s_ratio が h_sratio より小さいかたまりを消す（点数の高い順に並べた）\n"
                   "canny、hough_line、hough_line_peaks → s_ratio",
        diagonal="%s  斜めの断片：囲む長方形は短いが、\n    最大フェレ径は足りる",
        short="%s  短い断片：最大フェレ径が\n    h_length より短い",
        rod="%s  まっすぐな断片：点数が最も高い。\n    傾きの少し違う直線も別に数える（%d 本）",
        gentle="%s  緩やかに曲がった断片", bent="%s  急に曲がった断片",
        blob="%s  塊：h_length より長い直線が\n    1 本もない",
        verdict_extent="最大フェレ径 %.1f < h_length %d\n→ 消す",
        verdict_score="s_ratio %s %s h_sratio %.1f\n→ %s",
        kept="残す", removed="消す",
        bbox="囲む長方形 %d × %d px：切り出しにだけ使い、\n長さの検査には使わない",
        extent_ok="最大フェレ径 %.1f px ≥ h_length\n→ 点数の検査へ",
        no_score="Hough をかけず、点数は求めない",
        ratio="s_ratio = 乗る画素数の合計 %d（total_length）\n÷ 輪郭の画素数 %d（np.sum(target_edge)）",
        none="h_length より長い直線がない\n→ s_ratio = 0",
        pixels="かたまりの画素：target", edges="輪郭の画素：canny → target_edge",
        lines="採用した直線（h_length より長い）：\nhough_line_peaks → accums[long_enough]",
        feret="最大フェレ径：_max_extent_px",
        box="囲む長方形：left, top, width, height",
        frame="枠と判定の色：緑は残す、マゼンタは消す"),
}

# The panels of the linearity figure: the Feret test, then the score test in
# descending order of the score.
# 直線性の図のパネル。最大フェレ径の検査、次に点数の検査を点数の高い順に。
_LINEARITY_ROWS = (("diagonal", "short"), ("rod", "gentle", "bent", "blob"))


def _thick_polyline(shape, points, width):
    """
    A binary image of a polyline of ``(col, row)`` points drawn ``width`` pixels thick.
    ``(列, 行)`` の点を結ぶ折れ線を太さ ``width`` 画素で描いた二値画像。
    """
    image = np.zeros(shape, np.uint8)
    cv2.polylines(image, [np.asarray(points, np.int32)], False, 1, thickness=width)
    return image.astype(bool)


def _linearity_tiles():
    """
    The six components of the linearity figure, each on a tile of its own.
    直線性の図の 6 つの成分。それぞれ別のタイルに置く。
    """
    tile = (64, 64)
    yy, xx = np.mgrid[0:tile[0], 0:tile[1]].astype(float)
    radius = np.hypot(yy - 24, xx - 30)
    angle = np.arctan2(yy - 24, xx - 30)
    return [
        ("rod", _thick_polyline(tile, [(8, 54), (54, 12)], 5)),
        ("diagonal", _thick_polyline(tile, [(22, 22), (36, 36)], 4)),
        ("short", _thick_polyline(tile, [(26, 32), (38, 32)], 5)),
        ("blob", (yy - 32) ** 2 + (xx - 32) ** 2 <= 12 ** 2),
        ("bent", (np.abs(np.hypot(yy - 32, xx - 26) - 14) <= 2.0)
         & (np.abs(np.arctan2(yy - 32, xx - 26)) < np.pi / 2)),
        ("gentle", (np.abs(radius - 20) <= 2.5) & (angle > -0.1 * np.pi) & (angle < 0.9 * np.pi)),
    ]


def _hough_lines_taken(target, h_length, linegap=1):
    """
    Repeat the edge map and the Hough lines of `Segmenter._remove_nonlinear_objects`.
    `Segmenter._remove_nonlinear_objects` の輪郭と Hough 直線を繰り返す。

    Returns the edge map of the padded crop, the ``(votes, angle, distance)`` of
    every line taken, and `s_ratio`.
    余白をつけた切り出しの輪郭、採用した各直線の ``(票, 角度, 距離)``、`s_ratio` を返す。
    """
    from skimage.feature import canny
    from skimage.transform import hough_line, hough_line_peaks

    from afm_nanofiber_analyzer.segmenter import _DENOM_EPS

    edge = canny(np.pad(target, 1), sigma=0, low_threshold=0, high_threshold=1)
    h, theta, d = hough_line(edge)
    accums, angles, dists = hough_line_peaks(h, theta, d, min_distance=max(1, linegap),
                                             min_angle=1, threshold=h_length / np.sqrt(2))
    pixels_per_length = np.maximum(np.abs(np.cos(angles)), np.abs(np.sin(angles)))
    long_enough = accums > h_length * pixels_per_length
    taken = list(zip(accums[long_enough], angles[long_enough], dists[long_enough]))
    s_ratio = float(np.sum(accums[long_enough])) / (np.sum(edge) + _DENOM_EPS)
    return edge, taken, s_ratio


def _draw_linearity(path, lang):
    """
    Draw the maximum Feret diameter and the Hough score of `Segmenter._remove_nonlinear_objects`.
    `Segmenter._remove_nonlinear_objects` の最大フェレ径と Hough のスコアを描く。

    Notes
    -----
    The six tiles are joined into one mask and run through the real method at
    the default settings; each tile's verdict is read from its output, and the
    edge map, the lines taken and `s_ratio` are repeated by
    `_hough_lines_taken` and compared with the scores the method records. The
    figure fails to build when a verdict or a box size stated in the panels no
    longer holds.
    6 つのタイルを 1 つのマスクにつなぎ、既定の設定の実際のメソッドに通す。各タイルの
    判定はその出力から読み、輪郭・採用した直線・`s_ratio` は `_hough_lines_taken` で
    繰り返して、メソッドが記録するスコアと比べる。パネルに書く判定や矩形の大きさが
    成り立たなくなれば図は作れない。
    """
    from afm_nanofiber_analyzer.pipeline import ProcParams, build_stages
    from afm_nanofiber_analyzer.segmenter import _max_extent_px

    text = _LINEARITY_TEXT[lang]
    params = ProcParams()
    tiles = _linearity_tiles()
    scene = np.concatenate([t for _, t in tiles], axis=1)
    segmenter = build_stages(params).segmenter
    kept_scene = segmenter._remove_nonlinear_objects(scene, params.h_length, params.h_sratio)
    width = tiles[0][1].shape[1]
    expected = dict(rod=True, diagonal=True, short=False, blob=False, bent=False, gentle=True)
    results = []
    for k, (name, target) in enumerate(tiles):
        kept = bool(kept_scene[:, k * width:(k + 1) * width].any())
        ys, xs = np.nonzero(target)
        top, left = ys.min(), xs.min()
        crop = target[top:ys.max() + 1, left:xs.max() + 1]
        extent = _max_extent_px(crop)
        edge, taken, s_ratio = (None, [], None)
        if extent >= params.h_length:
            edge, taken, s_ratio = _hough_lines_taken(crop, params.h_length)
        results.append((name, target, kept, (left, top), crop, extent, edge, taken, s_ratio))
        if kept != expected[name]:
            raise RuntimeError("the verdict on the %s piece no longer matches the figure" % name)
    # The method records a score for every component it tests, in label order,
    # which follows the rows, not the tiles; the scores are compared as sets.
    # メソッドは判定した成分ごとにスコアを記録する。順はラベル順で、タイルの順ではなく
    # 行の順に従うので、スコアは集合として比べる。
    scores = sorted(r[8] for r in results if r[8] is not None)
    if not np.allclose(scores, sorted(segmenter.h_sratio_list)):
        raise RuntimeError("_hough_lines_taken no longer repeats the scores of the method")
    diagonal = results[1][4]
    if max(diagonal.shape) >= params.h_length or results[1][5] <= params.h_length:
        raise RuntimeError("the diagonal piece no longer has a box shorter than h_length "
                           "and an extent longer than it")
    if results[2][5] >= params.h_length:
        raise RuntimeError("the short piece is no longer shorter than h_length")
    # The caption says s_ratio exceeds 1 on the straight and the diagonal piece
    # and that no line on the blob is long enough.
    # キャプションは、まっすぐな断片と斜めの断片で s_ratio が 1 を超え、塊には十分に
    # 長い直線がないと述べる。
    if not (results[0][8] > 1.0 and results[1][8] > 1.0 and not results[3][7]):
        raise RuntimeError("the scores no longer match the caption of the linearity figure")

    # The bottom row is in descending order of the score, as its heading says.
    # 下段は、見出しが言うとおり点数の高い順に並ぶ。
    by_name = {r[0]: r for r in results}
    bottom = [by_name[name][8] or 0.0 for name in _LINEARITY_ROWS[1]]
    if bottom != sorted(bottom, reverse=True):
        raise RuntimeError("the Hough-score row is no longer in descending order of the score")

    with plt.rc_context(_font_context(lang)):
        fig = plt.figure(figsize=(13.0, 29.0))
        # The Feret test and the score test are grids of their own, so that the
        # room for the heading between them does not widen the gap between the
        # two rows of the score test.
        # 最大フェレ径の検査と点数の検査を別の格子にし、間の見出しの分の空きが、
        # 点数の検査の 2 段の間を広げないようにする。
        outer = fig.add_gridspec(2, 1, height_ratios=(1.0, 2.25), left=0.02, right=0.98,
                                 top=0.955, bottom=0.135, hspace=0.54)
        feret_grid = outer[0].subgridspec(1, 2, wspace=0.10)
        score_grid = outer[1].subgridspec(2, 2, wspace=0.10, hspace=0.56)
        # Two columns: the Feret test in the top row, the score test in the two
        # rows below it, read left to right and top to bottom.
        # 2 列に並べる。上段は最大フェレ径の検査、その下の 2 段は点数の検査で、
        # 左から右、上から下に読む。
        positions = [(0, 0), (0, 1), (1, 0), (1, 1), (2, 0), (2, 1)]
        names_in_order = [name for names in _LINEARITY_ROWS for name in names]
        slots = [(row, col, name) for (row, col), name in zip(positions, names_in_order)]
        for letter, (row, col, name) in zip("abcdef", slots):
            _, target, kept, (left, top), crop, extent, edge, taken, s_ratio = by_name[name]
            verdict_colour = _KEEP_COLOUR if kept else _REMOVE_COLOUR
            ax = fig.add_subplot(feret_grid[0, col] if row == 0 else score_grid[row - 1, col])
            title = (text[name] % (letter, len(taken)) if name == "rod"
                     else text[name] % letter)
            _pixel_panel(ax, target.shape, "")
            ax.set_title(title, fontsize=19, loc="left")
            _pixels(ax, target, "#c8c8c8")
            ys, xs = np.nonzero(target)
            if edge is not None:
                # The edge map is of the crop padded by one pixel.
                # 輪郭は 1 画素の余白をつけた切り出しのもの。
                er, ec = np.nonzero(edge)
                ax.plot(ec - 1 + left, er - 1 + top, "s", ms=4.6, color=_EDGE_COLOUR, mew=0)
                x0, x1 = left - 1.5, left + crop.shape[1] + 0.5
                y0, y1 = top - 1.5, top + crop.shape[0] + 0.5
                clip = plt.Rectangle((x0, y0), x1 - x0, y1 - y0, fill=False, lw=0)
                ax.add_patch(clip)
                for _, theta, dist in taken:
                    c, s = np.cos(theta), np.sin(theta)
                    if abs(s) > abs(c):
                        px = np.array([x0, x1])
                        py = (dist - (px - left + 1) * c) / s + top - 1
                    else:
                        py = np.array([y0, y1])
                        px = (dist - (py - top + 1) * s) / c + left - 1
                    line, = ax.plot(px, py, color=_HOUGH_COLOUR, lw=2.0, alpha=0.85)
                    line.set_clip_path(clip)
            # The maximum Feret diameter joins the two farthest pixel corners.
            # 最大フェレ径は、最も離れた 2 つの画素の角を結ぶ。
            corners = np.concatenate([np.column_stack((xs + dx, ys + dy))
                                      for dx in (-0.5, 0.5) for dy in (-0.5, 0.5)])
            hull = cv2.convexHull(corners.astype(np.float32)).reshape(-1, 2)
            gaps = np.hypot(*(hull[:, None, :] - hull[None, :, :]).transpose(2, 0, 1))
            i, j = np.unravel_index(int(np.argmax(gaps)), gaps.shape)
            ax.plot(hull[[i, j], 0], hull[[i, j], 1], color="black", lw=2.6, ls="--")
            # The verdict, inside the panel in its top-left corner, which no
            # component reaches.
            # 判定は、どのかたまりも届かないパネルの左上に、パネルの中に書く。
            if extent < params.h_length:
                verdict = text["verdict_extent"] % (extent, params.h_length)
            else:
                score = "%.2f" % s_ratio if taken else "0"
                verdict = text["verdict_score"] % (score, "≥" if kept else "<",
                                                   params.h_sratio,
                                                   text["kept"] if kept else text["removed"])
            ax.text(0.03, 0.97, verdict, transform=ax.transAxes, fontsize=20,
                    fontweight="bold", va="top", ha="left", color=verdict_colour, zorder=8,
                    bbox=dict(boxstyle="round", fc="white", ec=verdict_colour, lw=2.0))
            # Below the panel, the values the verdict was computed from.
            # パネルの下は、判定のもとになった値。
            lines = []
            if name == "diagonal":
                ax.add_patch(plt.Rectangle((left - 0.5, top - 0.5), crop.shape[1], crop.shape[0],
                                           fill=False, ec="0.35", lw=1.6, ls=":"))
                lines.append(text["bbox"] % (crop.shape[1], crop.shape[0]))
            if extent < params.h_length:
                lines.append(text["no_score"])
            else:
                lines.append(text["extent_ok"] % extent)
                votes = int(sum(v for v, _, _ in taken))
                lines.append(text["ratio"] % (votes, int(edge.sum())) if taken
                             else text["none"])
            ax.text(0.0, -0.03, "\n".join(lines), transform=ax.transAxes, fontsize=17,
                    va="top", ha="left", color="black", linespacing=1.4)
            for spine in ax.spines.values():
                spine.set_color(verdict_colour)
                spine.set_linewidth(3.0)
        # Row headings, above the titles of each row.
        # 各段の見出し。パネルの題の上に置く。
        # Each heading sits just above the tallest title of its row.
        # 見出しは、その段でいちばん高い題のすぐ上に置く。
        fig.canvas.draw()
        renderer = fig.canvas.get_renderer()
        to_figure = fig.transFigure.inverted()
        for row, heading in enumerate((text["head_extent"], text["head_score"])):
            row_axes = [ax for ax, (r, _, _) in zip(fig.axes, slots) if r == (0 if row == 0 else 1)]
            title_top = max(to_figure.transform(ax.get_tightbbox(renderer))[1, 1]
                            for ax in row_axes)
            fig.text(0.02, title_top + 0.006, heading, fontsize=20, fontweight="bold",
                     ha="left", va="bottom")
        handles = [plt.Rectangle((0, 0), 1, 1, color="#c8c8c8"),
                   plt.Rectangle((0, 0), 1, 1, color=_EDGE_COLOUR),
                   plt.Line2D([], [], color=_HOUGH_COLOUR, lw=2),
                   plt.Line2D([], [], color="black", lw=2.2, ls="--"),
                   plt.Line2D([], [], color="0.35", lw=1.6, ls=":"),
                   plt.Rectangle((0, 0), 1, 1, fill=False, ec=_KEEP_COLOUR, lw=2.5)]
        names = [text[k] for k in ("pixels", "edges", "lines", "feret", "box", "frame")]
        # The legend, below all the panels.
        # 凡例は、すべてのパネルの下に置く。
        fig.legend(handles, names, loc="lower left", bbox_to_anchor=(0.02, 0.0), ncol=2,
                   fontsize=18, frameon=False, handlelength=2.8, columnspacing=2.0)
        fig.savefig(path, dpi=70, bbox_inches="tight", pad_inches=0.05)
        plt.close(fig)


_LINEARITY_TERMS_TEXT = {
    "en": dict(
        a="a  Maximum Feret diameter\n_max_extent_px",
        b="b  Outline\ncanny → target_edge",
        c="c  Trying lines and counting votes\nhough_line → h",
        d="d  A line taken\nhough_line_peaks → accums[long_enough]",
        e="e  s_ratio (how line-like the outline is)\n"
          "total_length ÷ (np.sum(target_edge) + _DENOM_EPS) → s_ratio",
        a_text="The segment joining the two points\nfarthest apart (●): %.1f px here.\n"
               "Not shorter than h_length (%d px),\nso on to the next test.",
        b_text="The pixels on the component's edge\n(Canny's method): %d here.",
        c_text="For lines of every angle and position,\nthe outline pixels on each are counted\n"
               "(Hough transform): its votes. Only the\nline along the edge has many.",
        d_text="Taken when its votes, read as a length,\nexceed h_length (%d px). Of lines within\n"
               "%d px and %d° of one another, one is taken.\nShown: the most votes, %d (%.1f px long).",
        numerator="summed votes of the lines taken",
        denominator="outline pixels + _DENOM_EPS",
        e_text="= %d ÷ (%d + %g) = %.2f\nNot below h_sratio (%.1f): kept.\n"
               "_DENOM_EPS keeps an empty outline\nfrom dividing by zero.",
        votes="%d votes",
        note="h_length and h_sratio are\nsettings (thresholds) chosen\nby the user."),
    "ja": dict(
        a="a  最大フェレ径\n_max_extent_px",
        b="b  輪郭\ncanny → target_edge",
        c="c  直線を試し、乗る画素を数える\nhough_line → h",
        d="d  採用した直線\nhough_line_peaks → accums[long_enough]",
        e="e  s_ratio（直線らしさの点数）\n"
          "total_length ÷ (np.sum(target_edge) + _DENOM_EPS) → s_ratio",
        a_text="最も離れた 2 点（●）を結ぶ線分の長さ。\nここでは %.1f px。\n"
               "h_length（%d px）以上なので次の検査へ。",
        b_text="かたまりの縁の画素（Canny 法）。\nここでは %d 個。",
        c_text="あらゆる向きと位置の直線について、\n乗る輪郭の画素を数える（Hough 変換）。\n"
               "縁に沿う直線だけ、乗る画素数が多い。",
        d_text="長さに直して h_length（%d px）より長い\n直線を採用する。位置 %d px・傾き %d° 以内の\n"
               "直線どうしからは 1 本だけ採る。\n図は最も多い 1 本：%d 画素、長さ %.1f px。",
        numerator="採用した直線に乗る画素数の合計",
        denominator="輪郭の画素数 + _DENOM_EPS",
        e_text="= %d ÷ (%d + %g) = %.2f\nh_sratio（%.1f）以上なので残す。\n"
               "_DENOM_EPS は、輪郭が無いときに\n0 で割らないための小さな数。",
        votes="%d 画素",
        note="h_length と h_sratio は\n利用者が決める設定値\n（しきい値）である。"),
}
_TRIED_LINE_COLOUR = "#00897b"


def _draw_linearity_terms(path, lang):
    """
    Draw the quantities the linearity filter uses, on the gently bent piece.
    直線性フィルタが使う量を、緩やかに曲がった断片で描く。

    Notes
    -----
    The piece is the one of `_linearity_tiles` the linearity figure shows as
    gently bent. The outline, the lines taken and `s_ratio` come from
    `_hough_lines_taken`, and `s_ratio` is compared with the score
    `Segmenter._remove_nonlinear_objects` records for the piece. The votes
    written beside the lines tried in panel c are read from the accumulator of
    `skimage.transform.hough_line` on the same outline. The orange pixels of
    panel d are the outline pixels whose rounded distance along the line's
    normal is the line's distance, the bin the accumulator counts them in; the
    figure is built only when their number equals the line's votes.
    断片は、直線性の図が緩やかに曲がった断片として示す `_linearity_tiles` の
    ものである。輪郭、採用した直線、`s_ratio` は `_hough_lines_taken` から得て、
    `s_ratio` は `Segmenter._remove_nonlinear_objects` がこの断片に記録する点数と
    比べる。パネル c で試した直線の横に書く乗る画素数は、同じ輪郭に対する
    `skimage.transform.hough_line` の集計から読む。パネル d の橙の画素は、直線の
    法線方向の距離を丸めた値がその直線の距離に等しい輪郭の画素で、集計が数える
    区分である。その数が集計の値に等しいときだけ図を作る。
    """
    import matplotlib.patheffects as pe
    from skimage.transform import hough_line

    from afm_nanofiber_analyzer.pipeline import ProcParams, build_stages
    from afm_nanofiber_analyzer.segmenter import _DENOM_EPS, _max_extent_px

    text = _LINEARITY_TERMS_TEXT[lang]
    params = ProcParams()
    target = dict(_linearity_tiles())["gentle"]
    segmenter = build_stages(params).segmenter
    kept = segmenter._remove_nonlinear_objects(target, params.h_length, params.h_sratio).any()
    ys, xs = np.nonzero(target)
    top, left = ys.min(), xs.min()
    crop = target[top:ys.max() + 1, left:xs.max() + 1]
    extent = _max_extent_px(crop)
    edge, taken, s_ratio = _hough_lines_taken(crop, params.h_length)
    if not (kept and extent >= params.h_length and taken and s_ratio >= params.h_sratio):
        raise RuntimeError("the gently bent piece is no longer kept by the score test")
    if not np.allclose([s_ratio], segmenter.h_sratio_list):
        raise RuntimeError("_hough_lines_taken no longer repeats the score of the method")
    er, ec = np.nonzero(edge)
    votes, theta, dist = max(taken, key=lambda line: line[0])
    on_line = np.round(ec * np.cos(theta) + er * np.sin(theta)) == np.round(dist)
    if int(on_line.sum()) != int(votes):
        raise RuntimeError("the orange pixels no longer count the votes of the line")
    length = votes / max(abs(np.cos(theta)), abs(np.sin(theta)))
    if not length > params.h_length:
        raise RuntimeError("the line shown is no longer longer than h_length")

    # Panel c: the line taken, the same angle moved by a few pixels, and the
    # angle at right angles crossing the piece at the middle of the orange
    # pixels, each with the votes the accumulator gives it.
    # パネル c：採用した直線、同じ向きで数画素ずらした直線、橙の画素の中ほどで
    # 断片を横切る直角の向きの直線。それぞれ集計が与える乗る画素数を添える。
    accumulator, thetas, dists = hough_line(edge)
    # The grid steps of the accumulator, which panel d states in px and degrees.
    # パネル d が px と度で述べる、集計の目盛り。
    dist_step = int(round(float(np.median(np.diff(dists)))))
    angle_step = int(round(float(np.degrees(np.median(np.diff(thetas))))))
    if not (np.allclose(np.diff(dists), dist_step)
            and np.allclose(np.degrees(np.diff(thetas)), angle_step)):
        raise RuntimeError("the Hough grid is no longer uniform in whole px and degrees")
    centre_r, centre_c = er[on_line].mean(), ec[on_line].mean()
    t_main = int(np.argmin(np.abs(thetas - theta)))
    t_cross = int(np.argmin(np.abs(np.abs(thetas - theta) - np.pi / 2)))
    cross_dist = centre_c * np.cos(thetas[t_cross]) + centre_r * np.sin(thetas[t_cross])
    tried = []
    for t, d in ((t_main, dist), (t_main, dist + 8), (t_cross, cross_dist)):
        k = int(np.argmin(np.abs(dists - d)))
        tried.append((thetas[t], dists[k], int(accumulator[k, t])))
    if tried[0][2] != int(votes) or not tried[0][2] > 2 * max(v for _, _, v in tried[1:]):
        raise RuntimeError("the line along the edge no longer has far more votes than the "
                           "other lines tried")

    def line_ends(line_theta, line_dist, box):
        """The ends of a line clipped to ``box`` = (x0, x1, y0, y1), in panel coordinates."""
        c, s = np.cos(line_theta), np.sin(line_theta)
        foot = np.array([c, s]) * line_dist + (left - 1, top - 1)
        direction = np.array([-s, c])
        x0, x1, y0, y1 = box
        limits = []
        for k, (low, high) in enumerate(((x0, x1), (y0, y1))):
            if abs(direction[k]) > 1e-9:
                limits.append(sorted(((low - foot[k]) / direction[k],
                                      (high - foot[k]) / direction[k])))
        lo = max(lim[0] for lim in limits)
        hi = min(lim[1] for lim in limits)
        return foot + lo * direction, foot + hi * direction

    panel_box = (-0.5, target.shape[1] - 0.5, -0.5, target.shape[0] - 0.5)
    crop_box = (left - 1.5, left + crop.shape[1] + 0.5, top - 1.5, top + crop.shape[0] + 0.5)
    effect = [pe.withStroke(linewidth=4, foreground="white")]

    with plt.rc_context(_font_context(lang)):
        fig = plt.figure(figsize=(19.0, 17.0))
        grid = fig.add_gridspec(2, 3, left=0.01, right=0.99, top=0.96, bottom=0.10,
                                wspace=0.08, hspace=0.42)
        axes = [fig.add_subplot(grid[k // 3, k % 3]) for k in range(5)]
        for ax, key in zip(axes, "abcde"):
            _pixel_panel(ax, target.shape, "")
            ax.set_title(text[key], fontsize=19, loc="left")
            _pixels(ax, target, "#c8c8c8")
        # a: the two farthest pixel corners and the segment joining them.
        # a: 最も離れた 2 つの画素の角と、それを結ぶ線分。
        corners = np.concatenate([np.column_stack((xs + dx, ys + dy))
                                  for dx in (-0.5, 0.5) for dy in (-0.5, 0.5)])
        hull = cv2.convexHull(corners.astype(np.float32)).reshape(-1, 2)
        gaps = np.hypot(*(hull[:, None, :] - hull[None, :, :]).transpose(2, 0, 1))
        i, j = np.unravel_index(int(np.argmax(gaps)), gaps.shape)
        axes[0].plot(hull[[i, j], 0], hull[[i, j], 1], color="black", lw=2.6, ls="--")
        axes[0].plot(hull[[i, j], 0], hull[[i, j], 1], "o", color="black", ms=12,
                     mec="white", mew=1.5)
        # The outline is of the crop padded by one pixel.
        # 輪郭は 1 画素の余白をつけた切り出しのもの。
        for ax in axes[1:]:
            ax.plot(ec - 1 + left, er - 1 + top, "s", ms=4.6, color=_EDGE_COLOUR, mew=0)
        # c: lines tried across the whole panel, each labelled with what it counts.
        # c: パネル全体に引いた、試す直線。それぞれに数えた値を書く。
        for line_theta, line_dist, line_votes in tried:
            start, end = line_ends(line_theta, line_dist, panel_box)
            axes[2].plot([start[0], end[0]], [start[1], end[1]], color=_TRIED_LINE_COLOUR,
                         lw=2.4)
            spot = start + 0.13 * (end - start)
            axes[2].text(spot[0], spot[1], text["votes"] % line_votes, fontsize=18,
                         fontweight="bold", color=_TRIED_LINE_COLOUR, ha="center",
                         va="center", path_effects=effect, zorder=6)
        # d: the line taken with the most votes and the outline pixels on it.
        # d: 乗る画素数が最も多い採用した直線と、その上の輪郭の画素。
        start, end = line_ends(theta, dist, crop_box)
        axes[3].plot([start[0], end[0]], [start[1], end[1]], color=_HOUGH_COLOUR, lw=2.2)
        axes[3].plot(ec[on_line] - 1 + left, er[on_line] - 1 + top, "s", ms=7.5,
                     color=_HOUGH_COLOUR, mec="black", mew=0.6)
        for _, line_theta, line_dist in taken:
            start, end = line_ends(line_theta, line_dist, crop_box)
            axes[4].plot([start[0], end[0]], [start[1], end[1]], color=_HOUGH_COLOUR, lw=2.2)
        summed = int(sum(v for v, _, _ in taken))
        texts = (text["a_text"] % (extent, params.h_length),
                 text["b_text"] % int(edge.sum()),
                 text["c_text"],
                 text["d_text"] % (params.h_length, dist_step, angle_step, int(votes), length))
        for ax, body in zip(axes, texts):
            ax.text(0.0, -0.03, body, transform=ax.transAxes, fontsize=17, va="top",
                    ha="left", linespacing=1.4)
        # e: the score as a fraction, then the numbers put into it.
        # e: 点数を分数で書き、その下に数を当てはめる。
        ax = axes[4]
        size = 17
        lead = ax.text(0.0, -0.13, "s_ratio  =", transform=ax.transAxes, fontsize=size,
                       va="center", ha="left")
        top_text = ax.text(0.0, -0.085, text["numerator"], transform=ax.transAxes,
                           fontsize=size, va="center", ha="center")
        bottom_text = ax.text(0.0, -0.175, text["denominator"], transform=ax.transAxes,
                              fontsize=size, va="center", ha="center")
        fig.canvas.draw()
        to_axes = ax.transAxes.inverted()
        lead_box = to_axes.transform(lead.get_window_extent())
        widths = [np.diff(to_axes.transform(t.get_window_extent())[:, 0])[0]
                  for t in (top_text, bottom_text)]
        bar_left = lead_box[1, 0] + 0.03
        bar_right = bar_left + max(widths) + 0.02
        centre = (bar_left + bar_right) / 2
        top_text.set_x(centre)
        bottom_text.set_x(centre)
        ax.plot([bar_left, bar_right], [-0.13, -0.13], transform=ax.transAxes, color="black",
                lw=1.5, clip_on=False)
        ax.text(lead_box[1, 0] + 0.03 - 0.0, -0.215, text["e_text"]
                % (summed, int(edge.sum()), _DENOM_EPS, s_ratio, params.h_sratio),
                transform=ax.transAxes, fontsize=size, va="top", ha="left", linespacing=1.4)
        # The note fills the free slot at the end of the bottom row.
        # 注は、下段の最後の空きに置く。
        side = fig.add_subplot(grid[1, 2])
        side.axis("off")
        side.text(0.04, 0.95, text["note"], transform=side.transAxes, fontsize=20,
                  fontweight="bold", va="top", ha="left", linespacing=1.5)
        fig.savefig(path, dpi=70, bbox_inches="tight", pad_inches=0.05)
        plt.close(fig)


_MASK_GREY = "#8c8c8c"
_DILATED_COLOUR = "#e07b00"
_FILLED_COLOUR = "#1f5fbf"

_CLOSING_TEXT = {
    "en": dict(
        title="A closing: a dilation, then an erosion of its result (window: the pixel and its "
              "neighbours above, below, left and right)",
        a="a  The mask: a band with a narrow crack and a small hole\n(as recovered_union)",
        b="b  After the dilation\n(first half of skimage.morphology.closing)",
        c="c  After the erosion = the closing\nclosing(recovered_union) → binarized_image",
        d="d  A break in a line 1 px thick\n(as recovered_union)",
        e="e  After the dilation\n(first half of skimage.morphology.closing)",
        f="f  After the erosion = the closing\nclosing(recovered_union) → binarized_image",
        made="fiber beside it in the window\n→ made fiber",
        stays="window all fiber\n→ stays fiber",
        edge="background in the window\n→ removed",
        notch="background in the window\n→ removed: a notch remains",
        broken="background above and below\n→ removed",
        filled="filled", open="still open",
        legend="grey: pixels of the mask   orange: pixels the dilation added   "
               "blue: pixels the closing filled\n"
               "outline: the window at one pixel (green: the pixel becomes or stays fiber, "
               "magenta: it is removed)"),
    "ja": dict(
        title="クロージング：膨張し、その結果を収縮する（窓は、画素とその上下左右）",
        a="a  元のマスク：細い割れ目と小さな穴のある帯\n（recovered_union にあたる）",
        b="b  膨張の後\n（skimage.morphology.closing の前半）",
        c="c  収縮の後 ＝ クロージングの結果\nclosing(recovered_union) → binarized_image",
        d="d  太さ 1 画素の線の切れ目\n（recovered_union にあたる）",
        e="e  膨張の後\n（skimage.morphology.closing の前半）",
        f="f  収縮の後 ＝ クロージングの結果\nclosing(recovered_union) → binarized_image",
        made="窓に繊維がある\n→ 繊維にする",
        stays="窓がすべて繊維\n→ 繊維のまま残る",
        edge="窓に背景がある\n→ 消える",
        notch="窓に背景がある\n→ 消える：欠けが残る",
        broken="窓の上下が背景\n→ 消える",
        filled="埋まった", open="開いたまま",
        legend="灰：元のマスクの画素　　橙：膨張で増えた画素　　青：クロージングで埋まった画素\n"
               "枠：ある画素での窓（緑：その画素は繊維になる・繊維のまま残る、マゼンタ：消える）"),
}


def _cross_window(ax, row, col, colour):
    """
    Outline the 3 x 3 cross window centred on one pixel, and mark its centre.
    1 つの画素を中心とする 3×3 の十字形の窓を枠で囲み、中心に印を付ける。
    """
    import matplotlib.patheffects as pe
    from matplotlib.patches import Polygon
    x, y = col, row
    corners = [(x - 0.5, y - 1.5), (x + 0.5, y - 1.5), (x + 0.5, y - 0.5), (x + 1.5, y - 0.5),
               (x + 1.5, y + 0.5), (x + 0.5, y + 0.5), (x + 0.5, y + 1.5), (x - 0.5, y + 1.5),
               (x - 0.5, y + 0.5), (x - 1.5, y + 0.5), (x - 1.5, y - 0.5), (x - 0.5, y - 0.5)]
    ax.add_patch(Polygon(corners, closed=True, fill=False, ec=colour, lw=2.6, zorder=6,
                         path_effects=[pe.withStroke(linewidth=4.5, foreground="white")]))
    ax.plot([x], [y], "o", color=colour, ms=6, mec="white", mew=1.2, zorder=7)


def _closing_scenes():
    """
    The two synthetic masks of the closing figure.
    クロージングの図の 2 つの合成マスク。

    Returns ``(band, line)``. ``band`` is a band five pixels thick with a
    one-pixel crack across it and a one-pixel hole; ``line`` is a line one pixel
    thick with a one-pixel break. Both stay away from the image border, where
    `skimage.morphology.closing` behaves differently.
    ``(band, line)`` を返す。``band`` は太さ 5 画素の帯で、幅 1 画素の割れ目が横切り、
    1 画素の穴がある。``line`` は太さ 1 画素の線で、1 画素の切れ目がある。どちらも、
    `skimage.morphology.closing` のふるまいが変わる画像の縁から離して置く。
    """
    band = np.zeros((14, 26), dtype=bool)
    band[5:10, 2:24] = True
    band[5:10, 11] = False
    band[7, 18] = False
    line = np.zeros((9, 26), dtype=bool)
    line[4, 2:24] = True
    line[4, 11] = False
    return band, line


def _draw_closing(path, lang):
    """
    Draw why a closing fills narrow gaps, with the window of the dilation and the erosion.
    クロージングが細い隙間を埋める理由を、膨張と収縮の窓とともに描く。

    Notes
    -----
    The two masks of `_closing_scenes` are closed with
    `skimage.morphology.closing`, the call `Segmenter.__call__` makes, and with
    its dilation and erosion run one after the other; the figure is built only
    when the two agree and every outcome its labels state holds.
    `_closing_scenes` の 2 つのマスクを、`Segmenter.__call__` と同じ
    `skimage.morphology.closing` と、その膨張と収縮を続けてかけたものとで閉じる。
    両者が一致し、図の文が述べる結果がすべて成り立つときだけ図を作る。
    """
    from skimage.morphology import closing, dilation, erosion
    text = _CLOSING_TEXT[lang]
    band, line = _closing_scenes()
    crack, inside, hole, top_mouth = (7, 11), (8, 11), (7, 18), (5, 11)
    outer_edge, gap = (4, 5), (4, 11)
    results = []
    for mask in (band, line):
        dilated = dilation(mask)
        closed = closing(mask)
        if not np.array_equal(closed, erosion(dilated)):
            raise RuntimeError("closing is no longer the erosion of the dilation")
        results.append((mask, dilated, closed))
    (_, band_dilated, band_closed), (_, line_dilated, line_closed) = results
    filled = band_closed & ~band
    expected = np.zeros_like(band)
    expected[6:9, 11] = True
    expected[hole] = True

    def window(image, centre):
        r, c = centre
        return [image[r, c], image[r - 1, c], image[r + 1, c], image[r, c - 1], image[r, c + 1]]

    # The labels say: a crack pixel has fiber beside it in its window and is
    # made fiber; inside the crack the window is all fiber after the dilation
    # and the pixel stays; at the crack's mouth and at the outer edge the
    # dilation added, the window holds background and the pixel is removed, so
    # the crack is filled inside and notched at both mouths, and the hole is
    # filled; the break in the thin line is closed by the dilation and, with
    # background above and below it, opened again.
    # 図の文：割れ目の画素は窓に繊維があるので繊維になる。割れ目の内側では膨張の後の
    # 窓がすべて繊維で、その画素は残る。割れ目の口と、膨張で増えた外側の縁では窓に
    # 背景があり、その画素は消える。そのため割れ目は内側が埋まって両端の口に欠けが
    # 残り、穴は埋まる。細い線の切れ目は膨張でふさがり、上下が背景なので再び開く。
    if not (np.array_equal(filled, expected)
            and not band[crack] and any(window(band, crack)) and band_dilated[crack]
            and all(window(band_dilated, inside)) and band_closed[inside]
            and band_dilated[top_mouth] and not all(window(band_dilated, top_mouth))
            and not band_closed[top_mouth]
            and band_dilated[outer_edge] and not band[outer_edge]
            and not all(window(band_dilated, outer_edge)) and not band_closed[outer_edge]
            and line_dilated[gap] and not line_dilated[gap[0] - 1, gap[1]]
            and not line_dilated[gap[0] + 1, gap[1]] and not line_closed[gap]
            and np.array_equal(line_closed, line)):
        raise RuntimeError("the closing figure no longer matches its labels")
    # The text of §2.7 also says: at the image border the closing reads the
    # outside as the image mirrored at the border, so it is the closing of the
    # mirror-extended image; a fiber with one row of background between it and
    # the border is extended to the border except at both ends of that row,
    # and one with two rows is unchanged.
    # §2.7 の本文はさらに次を述べる：画像の縁では、クロージングは画像の外を縁で鏡に
    # 映した画像として読むので、鏡に映して広げた画像のクロージングと同じになる。
    # 縁との間に背景が 1 列しかない繊維は、その列の両端を除いて縁まで伸び、2 列ある
    # 繊維は変わらない。
    for mask in (band, line):
        if not np.array_equal(closing(mask), closing(np.pad(mask, 4, mode="symmetric"))[4:-4, 4:-4]):
            raise RuntimeError("the closing no longer reads the outside as the mirrored image")
    for rows_between in (1, 2):
        near = np.zeros((8, 16), dtype=bool)
        near[rows_between:rows_between + 3, 3:13] = True
        grown = closing(near) & ~near
        expected = np.zeros_like(near)
        if rows_between == 1:
            expected[0, 4:12] = True
        if not np.array_equal(grown, expected):
            raise RuntimeError("the closing at the image border no longer matches §2.7")

    rows = (band.shape[0], line.shape[0])
    with plt.rc_context(_font_context(lang)):
        fig, axes = plt.subplots(2, 3, figsize=(24.0, 8.4),
                                 gridspec_kw=dict(height_ratios=rows, hspace=0.25, wspace=0.05))
        for row_axes, (mask, dilated, closed), titles in zip(
                axes, results, (("a", "b", "c"), ("d", "e", "f"))):
            for ax, title in zip(row_axes, titles):
                ax.imshow(np.ones(mask.shape), cmap="gray", vmin=0, vmax=1)
                _pixel_panel(ax, mask.shape, text[title], grid_colour="0.4")
            _pixels(row_axes[0], mask, _MASK_GREY)
            _pixels(row_axes[1], mask, _MASK_GREY)
            _pixels(row_axes[1], dilated & ~mask, _DILATED_COLOUR)
            _pixels(row_axes[2], mask, _MASK_GREY)
            _pixels(row_axes[2], closed & ~mask, _FILLED_COLOUR)

        ax_a, ax_b, ax_c = axes[0]
        _cross_window(ax_a, *crack, _KEEP_COLOUR)
        _label(ax_a, (crack[1] + 2.0, 2.4), text["made"], fontsize=14)
        _arrow(ax_a, (crack[1] + 1.8, 3.0), (crack[1] + 0.6, 5.3))
        _cross_window(ax_b, *inside, _KEEP_COLOUR)
        _label(ax_b, (inside[1] + 2.6, 12.0), text["stays"], fontsize=14)
        _arrow(ax_b, (inside[1] + 2.4, 11.6), (inside[1] + 0.6, 9.7))
        _cross_window(ax_b, *top_mouth, _REMOVE_COLOUR)
        _label(ax_b, (top_mouth[1] + 2.0, 1.6), text["notch"], fontsize=14)
        _arrow(ax_b, (top_mouth[1] + 1.8, 2.2), (top_mouth[1] + 0.6, 3.4))
        _cross_window(ax_b, *outer_edge, _REMOVE_COLOUR)
        _label(ax_b, (0.0, 1.4), text["edge"], fontsize=14)
        _arrow(ax_b, (outer_edge[1] - 3.0, 2.4), (outer_edge[1] - 1.4, 3.7))
        _label(ax_c, (crack[1] + 1.8, 12.2), text["filled"], fontsize=14)
        _arrow(ax_c, (crack[1] + 1.6, 11.8), (crack[1] + 0.3, 8.7))
        _label(ax_c, (hole[1] + 1.8, 12.2), text["filled"], fontsize=14)
        _arrow(ax_c, (hole[1] + 1.6, 11.8), (hole[1] + 0.2, 7.6))

        ax_d, ax_e, ax_f = axes[1]
        _cross_window(ax_d, *gap, _KEEP_COLOUR)
        _label(ax_d, (gap[1] + 2.0, 1.2), text["made"], fontsize=14)
        _cross_window(ax_e, *gap, _REMOVE_COLOUR)
        _label(ax_e, (gap[1] + 1.6, 1.2), text["broken"], fontsize=14)
        _label(ax_f, (gap[1] + 1.8, 7.2), text["open"], fontsize=14)
        _arrow(ax_f, (gap[1] + 1.6, 6.9), (gap[1] + 0.2, 4.6))

        fig.suptitle(text["title"], fontsize=17)
        fig.text(0.5, 0.06, text["legend"], ha="center", va="top", fontsize=14)
        fig.savefig(path, dpi=70, bbox_inches="tight", pad_inches=0.05)
        plt.close(fig)


_AREA_TEXT = {
    "en": dict(
        title="Area filter: remove the small specks of noise, then smooth the edge of the mask",
        a="a  Background-corrected height (synthetic)",
        b="b  The mask of §2.1: specks of noise are scattered\nand the edge is ragged\n"
          "Segmenter._binaryzation → binary_image",
        c="c  Components of area_min = %d px or fewer removed\n(magenta)\n"
          "Segmenter._remove_small_fragments (cv2.connectedComponentsWithStats)",
        d="d  Then the 3 × 3 median filter: bumps on the edge go (magenta),\ndents are filled "
          "(blue)\nSegmenter._remove_small_fragments (cv2.medianBlur) → no_small_binary_image",
        e="e  The square in d, enlarged, before the median: a pixel is decided by\n"
          "a majority vote of the 9 pixels of its window (outline: the outcome)",
        speck="specks of noise\n(%d components)",
        fiber="fibers: one component\nof %d px → stays",
        vote_off="%d of 9 pixels are fiber\n→ removed",
        vote_on="%d of 9 pixels are fiber\n→ filled",
        cbar="height (nm)",
        legend=(("the mask", "pixels the step removed", "pixels the median added"),
                ("e: pixel the median removes", "e: pixel the median fills",
                 "e: the 3 × 3 window of one pixel"))),
    "ja": dict(
        title="面積フィルタ：ノイズの小さな点を消し、マスクの縁をならす",
        a="a  背景補正後の高さ（合成）",
        b="b  §2.1 の二値化のマスク：ノイズの点が散らばり、\n縁がギザギザ\n"
          "Segmenter._binaryzation → binary_image",
        c="c  面積が area_min = %d 画素以下のかたまりを消す\n（マゼンタ）\n"
          "Segmenter._remove_small_fragments（cv2.connectedComponentsWithStats）",
        d="d  続けて 3×3 の中央値フィルタ：縁の出っ張りが消え（マゼンタ）、\nへこみが埋まる（青）\n"
          "Segmenter._remove_small_fragments（cv2.medianBlur）→ no_small_binary_image",
        e="e  d の四角の部分の拡大（中央値をかける前）：画素は、\n窓の 9 画素の多数決で決まる（枠：その結果）",
        speck="ノイズの点\n（%d 個のかたまり）",
        fiber="繊維：%d 画素の\n1 つのかたまり → 残る",
        vote_off="9 画素中 %d 画素が繊維\n→ 消える",
        vote_on="9 画素中 %d 画素が繊維\n→ 埋まる",
        cbar="高さ (nm)",
        legend=(("マスク", "その手順で消えた画素", "中央値で増えた画素"),
                ("e：中央値で消える画素", "e：中央値で埋まる画素", "e：ある画素の 3×3 の窓"))),
}


def _area_scene():
    """
    The synthetic height image of the area-filter figure.
    面積フィルタの図の合成の高さ画像。

    Two crossing fibers on a substrate with Gaussian noise of 0.12 nm and four
    small specks of dust 0.7 nm high, so that the binarization of §2.1 leaves
    specks of noise and a ragged edge for the area filter to act on.
    0.12 nm のガウス雑音のある基板に、交差する 2 本の繊維と、高さ 0.7 nm の
    小さなごみ 4 つを置く。§2.1 の二値化が、面積フィルタの相手になる雑音の点と
    ギザギザの縁を残すようにするためである。
    """
    shape = (64, 128)
    height = np.random.default_rng(1).normal(0.0, 0.12, shape)
    for start, stop, amp in (((-5, 20), (70, 60), 1.8), ((10, -5), (40, 135), 1.5)):
        height += amp * np.exp(-_segment_distance(shape, start, stop) ** 2 / (2 * 1.8 ** 2))
    rows, cols = np.mgrid[:shape[0], :shape[1]]
    for r, c in ((50, 100), (18, 100), (55, 20), (30, 115)):
        height += 0.7 * np.exp(-((rows - r) ** 2 + (cols - c) ** 2) / (2 * 0.9 ** 2))
    return height


def _square_window(ax, row, col, colour="black"):
    """
    Outline the 3 x 3 window centred on one pixel, and mark its centre.
    1 つの画素を中心とする 3×3 の窓を枠で囲み、中心に印を付ける。
    """
    import matplotlib.patheffects as pe
    from matplotlib.patches import Rectangle
    ax.add_patch(Rectangle((col - 1.5, row - 1.5), 3.0, 3.0, fill=False, ec=colour, lw=3.0,
                           zorder=6,
                           path_effects=[pe.withStroke(linewidth=5.5, foreground="white")]))
    ax.plot([col], [row], "o", color=colour, ms=7, mec="white", mew=1.4, zorder=7)


def _draw_area_filter(path, lang):
    """
    Draw what `Segmenter._remove_small_fragments` removes and what its median filter changes.
    `Segmenter._remove_small_fragments` が消すものと、その中央値フィルタが変えるものを描く。

    Notes
    -----
    The mask is made from `_area_scene` by the real binarization of §2.1
    (`Segmenter._binaryzation` at the defaults) and given to the real method
    at the default ``area_min``; its first step is repeated here only to draw
    the mask between the two steps. The figure is built only when the method's
    output equals the 3 x 3 median of that mask, the fibers are one component
    that stays and every other component is removed, and the two enlarged
    windows have the counts and outcomes their labels state.
    `_area_scene` から、§2.1 の実際の二値化（既定の `Segmenter._binaryzation`）で
    マスクを作り、既定の ``area_min`` の実際のメソッドに渡す。2 つの手順の間の
    マスクを描くためだけに、最初の手順をここでくり返す。メソッドの出力がそのマスクの
    3×3 の中央値と一致し、繊維が残る 1 つのかたまりで、ほかのかたまりがすべて消え、
    拡大した 2 つの窓が図の文の数と結果になるときだけ図を作る。
    """
    from matplotlib.patches import Rectangle
    from scipy.ndimage import median_filter
    from afm_nanofiber_analyzer.pipeline import ProcParams
    from afm_nanofiber_analyzer.segmenter import Segmenter
    text = _AREA_TEXT[lang]
    params = ProcParams()
    area_min = params.area_min
    height = _area_scene()
    mask = Segmenter._binaryzation(height, params.global_threshold, params.wsize_localbin)
    result = Segmenter._remove_small_fragments(mask, area_min)
    n, labels, stats, _ = cv2.connectedComponentsWithStats(mask.astype(np.uint8), 8)
    areas = stats[1:, cv2.CC_STAT_AREA]
    big = [k + 1 for k, a in enumerate(areas) if a > area_min]
    kept = mask & np.isin(labels, big)
    removed_small = mask & ~kept
    off, on = kept & ~result, result & ~kept
    padded = np.pad(kept, 1)

    def count(r, c):
        return int(padded[r:r + 3, c:c + 3].sum())

    # The enlarged crop: a removed and a filled pixel 6 to 12 columns apart on
    # the same edge, far enough from the border for the crop to fit.
    # 拡大する範囲：同じ縁の上で 6〜12 列離れた、消えた画素と埋まった画素。範囲が
    # 画像の端にかからない所を選ぶ。
    ch, cw = 15, 25
    pairs = [(abs(r0 - r1), (r0, c0), (r1, c1))
             for r0, c0 in np.argwhere(off) for r1, c1 in np.argwhere(on)
             if abs(r0 - r1) <= 3 and 6 <= abs(c0 - c1) <= 12
             and ch < min(r0, r1) and max(r0, r1) < mask.shape[0] - ch
             and cw < min(c0, c1) and max(c0, c1) < mask.shape[1] - cw]
    _, p_off, p_on = min(pairs)
    top = (p_off[0] + p_on[0]) // 2 - ch // 2
    left = (p_off[1] + p_on[1]) // 2 - cw // 2
    crop_rows, crop_cols = slice(top, top + ch), slice(left, left + cw)
    # The labels say: the fibers are one component larger than area_min and
    # stay, every other component is a speck of at most area_min pixels and
    # is removed; the median is a majority of the 9 pixels of the window, so
    # the enlarged edge pixel with 4 or fewer fiber pixels goes and the dent
    # pixel with 5 or more is filled.
    # 図の文：繊維は area_min より大きい 1 つのかたまりで残り、ほかのかたまりは
    # すべて area_min 画素以下の点で消える。中央値は窓の 9 画素の多数決なので、拡大した
    # 縁の画素は繊維の画素が 4 以下で消え、へこみの画素は 5 以上で埋まる。
    if not (len(big) == 1 and len(areas) > 10
            and np.array_equal(result, median_filter(kept.astype(np.uint8), 3,
                                                     mode="nearest") > 0)
            and count(*p_off) <= 4 and count(*p_on) >= 5
            and off.any() and on.any()):
        raise RuntimeError("the area-filter figure no longer matches its labels")

    with plt.rc_context(_font_context(lang)):
        fig = plt.figure(figsize=(22.0, 24.0))
        grid = fig.add_gridspec(3, 2, height_ratios=(1.0, 1.0, 1.25), hspace=0.32, wspace=0.08)
        bottom = grid[2, :].subgridspec(1, 3, width_ratios=(0.2, 1.0, 0.2))
        axes = [fig.add_subplot(grid[0, 0]), fig.add_subplot(grid[0, 1]),
                fig.add_subplot(grid[1, 0]), fig.add_subplot(grid[1, 1]),
                fig.add_subplot(bottom[0, 1])]
        ax = axes[0]
        image = ax.imshow(height, cmap="afmhot", interpolation="nearest",
                          vmin=np.percentile(height, 1), vmax=np.percentile(height, 99.8))
        ax.set_xticks([])
        ax.set_yticks([])
        ax.set_title(text["a"], fontsize=14, loc="left")
        bar = fig.colorbar(image, ax=ax, fraction=0.046, pad=0.02, shrink=0.8)
        bar.set_label(text["cbar"], fontsize=13)
        for ax, title in zip(axes[1:4], (text["b"], text["c"] % area_min, text["d"])):
            ax.imshow(np.ones(height.shape), cmap="gray", vmin=0, vmax=1)
            ax.set_xticks([])
            ax.set_yticks([])
            ax.set_title(title, fontsize=14, loc="left")
        _pixels(axes[1], mask, _MASK_GREY)
        _pixels(axes[2], kept, _MASK_GREY)
        _pixels(axes[2], removed_small, _CUT_COLOUR)
        _pixels(axes[3], result & kept, _MASK_GREY)
        _pixels(axes[3], on, _FILLED_COLOUR)
        _pixels(axes[3], off, _CUT_COLOUR)
        _label(axes[1], (100.0, 58.0), text["speck"] % (len(areas) - 1), ha="center",
               va="bottom", fontsize=15)
        _label(axes[2], (4.0, 58.0), text["fiber"] % areas[big[0] - 1], va="bottom",
               fontsize=15)
        axes[3].add_patch(Rectangle((crop_cols.start - 0.5, crop_rows.start - 0.5),
                                    crop_cols.stop - crop_cols.start,
                                    crop_rows.stop - crop_rows.start,
                                    fill=False, ec="black", lw=2.6))
        ax = axes[4]
        shape = (crop_rows.stop - crop_rows.start, crop_cols.stop - crop_cols.start)
        ax.imshow(np.ones(shape), cmap="gray", vmin=0, vmax=1)
        _pixel_panel(ax, shape, text["e"], grid_colour="0.4")
        ax.title.set_fontsize(14)
        # The mask before the median, which the vote counts; the outcome is
        # drawn as outlines so every counted pixel stays visible.
        # 多数決が数える、中央値をかける前のマスクを塗り、結果は枠で描く。数える画素が
        # すべて見えるようにするためである。
        _pixels(ax, kept[crop_rows, crop_cols], _MASK_GREY)
        _pixel_boxes(ax, on[crop_rows, crop_cols], _FILLED_COLOUR, lw=3.4)
        _pixel_boxes(ax, off[crop_rows, crop_cols], _CUT_COLOUR, lw=3.4)
        # Both labels go on the side of the edge where the crop is background.
        # 2 つの文は、拡大した範囲のうち背景の側に置く。
        crop_mask = result[crop_rows, crop_cols]
        upper = crop_mask[:shape[0] // 2].sum() < crop_mask[shape[0] // 2:].sum()
        y_text = 0.3 if upper else shape[0] - 1.3
        for (r, c), key in ((p_off, "vote_off"), (p_on, "vote_on")):
            rr, cc = r - crop_rows.start, c - crop_cols.start
            _square_window(ax, rr, cc)
            left_side = cc < shape[1] / 2
            x_text = 0.5 if left_side else shape[1] - 1.5
            _label(ax, (x_text, y_text), text[key] % count(r, c),
                   ha="left" if left_side else "right",
                   va="top" if upper else "bottom", fontsize=16)
            _arrow(ax, (x_text + (4.0 if left_side else -4.0), y_text + (2.4 if upper else -2.4)),
                   (cc, rr + (-1.7 if upper else 1.7)))
        fig.suptitle(text["title"], fontsize=19, y=0.93)
        first, second = text["legend"]
        _swatch_legend(fig, [list(zip(("fill",) * 3, (_MASK_GREY, _CUT_COLOUR, _FILLED_COLOUR),
                                      first)),
                             list(zip(("outline",) * 3, (_CUT_COLOUR, _FILLED_COLOUR, "black"),
                                      second))], top=0.1)
        fig.savefig(path, dpi=70, bbox_inches="tight", pad_inches=0.05)
        plt.close(fig)


_CONNECT_TEXT = {
    "en": dict(
        title="Cutting thin bridges (apply_no_connecting; off by default): pieces joined by a "
              "bridge 1 px wide become separate components",
        a="a  Before: one component (one colour)\ninput of Segmenter._remove_connecting_fragments",
        b="b  After: two components (one colour each)\nSegmenter._remove_connecting_fragments → no_connecting_binary_image",
        one="one component",
        two="two components",
        c="c  Step 1: erosion (the pixel and its\nneighbours above, below, left and right)\n(scipy.ndimage.binary_erosion)",
        d="d  Step 2: components of\narea_min_connecting = %d px or fewer removed\n(cv2.connectedComponentsWithStats)",
        e="e  Step 3: dilation (same window)\nand closing\n(scipy.ndimage.binary_dilation, skimage.morphology.closing)",
        bridge="the bridge 1 px wide\n→ removed",
        lump="%d px left of the lump\n→ removed",
        back="the bridge does\nnot come back",
        legend=(("a, b:", "first component", "second component"),
                ("c–e:", "the mask going into the step", "pixels the step removed",
                 "pixels the step added"))),
    "ja": dict(
        title="細い橋の切り離し（apply_no_connecting。既定では無効）："
              "幅 1 画素の橋でつながったかたまりを 2 つに分ける",
        a="a  前：1 つのかたまり（1 色）\nSegmenter._remove_connecting_fragments の入力",
        b="b  後：2 つのかたまり（かたまりごとに 1 色）\nSegmenter._remove_connecting_fragments → no_connecting_binary_image",
        one="1 つのかたまり",
        two="2 つのかたまり",
        c="c  手順 1：収縮\n（窓は、画素とその上下左右）\nscipy.ndimage.binary_erosion",
        d="d  手順 2：面積が area_min_connecting =\n%d 画素以下のかたまりを消す\ncv2.connectedComponentsWithStats",
        e="e  手順 3：膨張（同じ窓）と\nクロージング\nscipy.ndimage.binary_dilation、skimage.morphology.closing",
        bridge="幅 1 画素の橋\n→ 消える",
        lump="かたまりの残り %d 画素\n→ 消える",
        back="橋は戻らない",
        legend=(("a・b：", "1 つめのかたまり", "2 つめのかたまり"),
                ("c〜e：", "その手順に入るマスク", "その手順で消えた画素", "その手順で増えた画素"))),
}

_PIECE_COLOURS = ("#e07b00", "#7b3294")


def _connect_scene():
    """
    The synthetic mask of the bridge-cutting figure.
    細い橋を切り離す図の合成マスク。

    Returns ``(mask, bridge, lump)``: two pieces joined by a bridge one pixel
    wide, with a 3 x 3 lump on the bridge; the other two are the pixel sets
    of the bridge outside the lump and of the lump.
    ``(mask, bridge, lump)`` を返す。幅 1 画素の橋でつながった 2 つの破片で、橋の
    途中に 3×3 のかたまりがある。残りの 2 つは、かたまりを除いた橋と、かたまりの画素である。
    """
    mask = np.zeros((20, 50), dtype=bool)
    mask[8:14, 3:18] = True
    mask[7:15, 30:46] = True
    bridge = np.zeros_like(mask)
    bridge[11, 18:30] = True
    lump = np.zeros_like(mask)
    lump[10:13, 22:25] = True
    bridge &= ~lump
    return mask | bridge | lump, bridge, lump


def _draw_connecting(path, lang):
    """
    Draw what `Segmenter._remove_connecting_fragments` does to two pieces joined by a thin bridge.
    `Segmenter._remove_connecting_fragments` が細い橋でつながった 2 つの破片をどうするかを描く。

    Notes
    -----
    The steps are repeated here with the calls the method makes, to draw the
    mask between them; the figure is built only when their result equals the
    real method's output at the default ``area_min_connecting``, the mask is
    one component before and two after, and every outcome the labels state
    holds.
    手順の間のマスクを描くため、メソッドと同じ呼び出しでここでくり返す。その結果が、
    既定の ``area_min_connecting`` の実際のメソッドの出力と一致し、マスクが前は 1 つ、
    後は 2 つのかたまりで、図の文が述べる結果がすべて成り立つときだけ図を作る。
    """
    from scipy.ndimage import binary_dilation, binary_erosion
    from skimage.morphology import closing
    from afm_nanofiber_analyzer.pipeline import ProcParams, build_stages
    from afm_nanofiber_analyzer.segmenter import _CROSS_FOOTPRINT
    text = _CONNECT_TEXT[lang]
    segmenter = build_stages(ProcParams(apply_no_connecting=True)).segmenter
    limit = segmenter.area_min_connecting
    mask, bridge, lump = _connect_scene()
    eroded = binary_erosion(mask, structure=_CROSS_FOOTPRINT, border_value=1)
    n, labels, stats, _ = cv2.connectedComponentsWithStats(eroded.astype(np.uint8), 8)
    cleaned = eroded.copy()
    for label in range(1, n):
        if stats[label, cv2.CC_STAT_AREA] <= limit:
            cleaned[labels == label] = False
    dilated = binary_dilation(cleaned, structure=_CROSS_FOOTPRINT)
    result = closing(dilated).astype(bool)
    lump_left = eroded & lump
    n_before = cv2.connectedComponents(mask.astype(np.uint8), connectivity=8)[0] - 1
    n_after, pieces = cv2.connectedComponents(result.astype(np.uint8), connectivity=8)
    # The labels say: the mask is one component before and two after; the
    # erosion removes the bridge; of the lump only a piece of at most
    # area_min_connecting pixels is left, which step 2 removes; and the middle
    # of the bridge does not come back. The caption adds that the closing
    # changes nothing here and that the corner pixels of both pieces are lost.
    # 図の文：マスクは前は 1 つ、後は 2 つのかたまり。収縮は橋を消す。かたまりは
    # area_min_connecting 画素以下の破片だけが残り、手順 2 がそれを消す。橋の真ん中は
    # 戻らない。キャプションはさらに、ここではクロージングが何も変えず、2 つの破片の角の
    # 画素が失われると述べる。
    if not (np.array_equal(result, segmenter._remove_connecting_fragments(mask))
            and n_before == 1 and n_after - 1 == 2
            and not (eroded & bridge).any()
            and 0 < lump_left.sum() <= limit and not (cleaned & lump).any()
            and not (result & lump).any() and (result & bridge).sum() == 2
            and np.array_equal(result, dilated)
            and not any(result[r, c] for r, c in ((8, 3), (8, 17), (13, 3), (13, 17), (7, 30),
                                                  (7, 45), (14, 30), (14, 45)))):
        raise RuntimeError("the bridge-cutting figure no longer matches its labels")
    shape = mask.shape

    with plt.rc_context(_font_context(lang)):
        fig = plt.figure(figsize=(21.0, 10.5))
        grid = fig.add_gridspec(2, 6, height_ratios=(1.25, 1.0), hspace=0.05, wspace=0.12)
        ax_a, ax_b = fig.add_subplot(grid[0, :3]), fig.add_subplot(grid[0, 3:])
        for ax, title in ((ax_a, text["a"]), (ax_b, text["b"])):
            ax.imshow(np.ones(shape), cmap="gray", vmin=0, vmax=1)
            _pixel_panel(ax, shape, title, grid_colour="0.4")
            ax.title.set_fontsize(16)
        _pixels(ax_a, mask, _PIECE_COLOURS[0])
        _label(ax_a, (24.0, 17.5), text["one"], ha="center", fontsize=18)
        # Colour the pieces from left to right, so the left one keeps the colour of a.
        # 破片を左から順に塗り、左の破片が a と同じ色になるようにする。
        order = sorted((1, 2), key=lambda k: np.nonzero(pieces == k)[1].mean())
        for colour, k in zip(_PIECE_COLOURS, order):
            _pixels(ax_b, pieces == k, colour)
        _label(ax_b, (24.0, 17.5), text["two"], ha="center", fontsize=18)
        steps = ((text["c"], mask, eroded), (text["d"] % limit, eroded, cleaned),
                 (text["e"], cleaned, result))
        axes = [fig.add_subplot(grid[1, 2 * k:2 * k + 2]) for k in range(3)]
        for ax, (title, before, after) in zip(axes, steps):
            ax.imshow(np.ones(shape), cmap="gray", vmin=0, vmax=1)
            _pixel_panel(ax, shape, title, grid_colour="0.4")
            ax.title.set_fontsize(14)
            _pixels(ax, before, _MASK_GREY)
            _pixels(ax, after & ~before, _FILLED_COLOUR)
            _pixel_boxes(ax, before & ~after, _CUT_COLOUR, lw=1.8)
        _label(axes[0], (20.0, 17.0), text["bridge"], ha="center", fontsize=14)
        _arrow(axes[0], (20.0, 15.4), (20.0, 12.0))
        rows, cols = np.nonzero(lump_left)
        _label(axes[1], (cols.mean(), 17.0), text["lump"] % lump_left.sum(), ha="center",
               fontsize=14)
        _arrow(axes[1], (cols.mean(), 15.4), (cols.mean(), rows.max() + 0.7))
        _label(axes[2], (24.0, 16.5), text["back"], ha="center", fontsize=14)
        fig.suptitle(text["title"], fontsize=18, y=0.97)
        first, second = text["legend"]
        _swatch_legend(fig, [list(zip(("header", "fill", "fill"),
                                      (None,) + _PIECE_COLOURS, first)),
                             list(zip(("header", "fill", "outline", "fill"),
                                      (None, _MASK_GREY, _CUT_COLOUR, _FILLED_COLOUR), second))],
                       top=0.08)
        fig.savefig(path, dpi=70, bbox_inches="tight", pad_inches=0.05)
        plt.close(fig)


def _threshold_colourbar(fig, image, ax, threshold, label, name="low_threshold",
                         colour="black", ls="-"):
    """
    Add a colour bar with a height threshold marked as a line and a tick.
    高さのしきい値を線と目盛りで示したカラーバーを付ける。
    """
    import matplotlib.patheffects as pe
    bar = fig.colorbar(image, ax=ax, fraction=0.03, pad=0.01)
    bar.ax.set_title(label, fontsize=12, loc="left")
    bar.ax.axhline(threshold, color=colour, lw=3.0, ls=(0, (1.2, 0.8)) if ls == "--" else ls,
                   path_effects=[pe.withStroke(linewidth=5.0, foreground="white")])
    from matplotlib.ticker import MaxNLocator
    bar.locator = MaxNLocator(5, steps=[1, 2, 5, 10])
    bar.update_ticks()
    low, high = image.get_clim()
    gap = 0.12 * (high - low)
    ticks = [t for t in bar.get_ticks() if low <= t <= high and abs(t - threshold) > gap]
    bar.set_ticks(ticks + [threshold])
    bar.set_ticklabels(["%g" % t for t in ticks] + ["%s\n= %g" % (name, threshold)])
    bar.ax.tick_params(labelsize=11)
    return bar


def _swatch_legend(fig, rows, top, fontsize=15):
    """
    Draw a legend of colour swatches below the panels, one line per row.
    パネルの下に、色見本の凡例を 1 行ずつ描く。

    Each row is a list of ``(kind, colour, label)``. ``kind`` is how the
    meaning is drawn in the figure: ``"fill"`` (painted pixels), ``"outline"``
    (an outlined pixel or window), ``"line"`` / ``"dash"`` (a line), ``"ring"``
    (a ring marker) or ``"header"`` (no swatch, a lead such as "a, b:").
    各行は ``(kind, colour, label)`` のリスト。``kind`` は、その意味を図でどう
    描いているか：``"fill"``（塗った画素）、``"outline"``（枠で囲んだ画素や窓）、
    ``"line"`` / ``"dash"``（線）、``"ring"``（丸の印）、``"header"``（見本なしの
    見出し。「a・b：」など）。
    """
    from matplotlib.lines import Line2D
    from matplotlib.patches import Patch

    def handle(kind, colour):
        if kind == "fill":
            return Patch(fc=colour, ec="0.35", lw=0.8)
        if kind == "outline":
            return Patch(fc="white", ec=colour, lw=3.0)
        if kind in ("line", "dash"):
            return Line2D([], [], color=colour, lw=3.0, ls="--" if kind == "dash" else "-")
        if kind == "ring":
            return Line2D([], [], ls="none", marker="o", ms=13, mfc="none", mec=colour, mew=2.6)
        return Patch(fc="none", ec="none")

    gap = fontsize * 2.2 / 72 / fig.get_size_inches()[1]
    for k, entries in enumerate(rows):
        fig.legend([handle(kind, colour) for kind, colour, _ in entries],
                   [label for _, _, label in entries],
                   loc="upper center", bbox_to_anchor=(0.5, top - k * gap),
                   ncol=len(entries), frameon=False, fontsize=fontsize, handlelength=1.8,
                   handleheight=1.1, columnspacing=2.2, handletextpad=0.6)


_LOW_TEXT = {
    "en": dict(
        title="Height filter: a component whose highest pixel reaches low_threshold is kept "
              "whole, the others are removed",
        a="a  Background-corrected height (synthetic):\ntwo fibers whose height rises and falls "
          "along them,\nand a low lump",
        b="b  Result: the mask after the filter, in black and white (white: fiber),\n"
          "as GUI01 shows a mask\nSegmenter.remove_low_component → no_low_binary_image",
        c="c  The mask split into components (one colour each; here the mask\nis height > %g nm), "
          "and the highest pixel of each (ring)\nSegmenter.remove_low_component "
          "(cv2.connectedComponentsWithStats)",
        d="d  Height along each fiber (crest); the component is judged by its highest pixel\n"
          "Segmenter.remove_low_component",
        names=("fiber 1", "fiber 2", "low lump"),
        top="highest %.1f nm",
        dips="below low_threshold here, but in the same\ncomponent as the highest "
             "pixel → kept with it",
        verdict_keep="highest %.1f nm ≥ low_threshold\n→ kept",
        verdict_remove="highest %.1f nm < low_threshold\n→ removed",
        gone="removed",
        xlabel="position along the fiber (px)",
        ylabel="height (nm)",
        threshold="low_threshold = %g nm",
        cbar="height (nm)",
        legend=(("c, d:", "fiber 1", "fiber 2", "low lump (c only)",
                 "highest pixel of the component"),
                ("low_threshold (colour bar of a, and d)", "b: outline of a removed component"))),
    "ja": dict(
        title="高さフィルタ：いちばん高い画素が low_threshold に届くかたまりは丸ごと残し、"
              "届かないかたまりは消す",
        a="a  背景補正後の高さ（合成）：繊維に沿って高さが上下する\n2 本の繊維と、低いかたまり",
        b="b  結果：フィルタの後のマスクを白黒で表したもの（白が繊維。\nGUI01 がマスクを見せる配色）\n"
          "Segmenter.remove_low_component → no_low_binary_image",
        c="c  マスクをかたまりに分けたもの（かたまりごとに 1 色。ここでは\nマスクを高さ > %g nm とした）"
          "と、各かたまりのいちばん高い画素（丸）\n"
          "Segmenter.remove_low_component（cv2.connectedComponentsWithStats）",
        d="d  繊維に沿った頂上の高さ。かたまりは、いちばん高い画素で判定する\n"
          "Segmenter.remove_low_component",
        names=("繊維 1", "繊維 2", "低いかたまり"),
        top="最高 %.1f nm",
        dips="ここは low_threshold より低いが、いちばん高い\n画素と同じかたまりなので、一緒に残る",
        verdict_keep="最高 %.1f nm ≥ low_threshold\n→ 残す",
        verdict_remove="最高 %.1f nm < low_threshold\n→ 消す",
        gone="消えた",
        xlabel="繊維に沿った位置（画素）",
        ylabel="高さ（nm）",
        threshold="low_threshold = %g nm",
        cbar="高さ (nm)",
        legend=(("c・d：", "繊維 1", "繊維 2", "低いかたまり（c のみ）", "かたまりのいちばん高い画素"),
                ("low_threshold（a のカラーバーと d）", "b：消えたかたまりの輪郭"))),
}

_COMPONENT_COLOURS = ("#e07b00", "#7b3294", "#00a6a6")
_GONE_OUTLINE = "#9a9a9a"


def _low_scene():
    """
    The synthetic height image of the height-filter figure.
    高さフィルタの図の合成の高さ画像。

    Returns ``(height, parts)``. Two horizontal fibers whose crest rises and
    falls along them, as the sum of two waves of different period, and a low,
    wide lump, on a background with Gaussian noise of 0.05 nm. Fiber 1 rises
    above the default ``low_threshold`` and dips below it; fiber 2 and the
    lump stay below it. ``parts`` maps each object to ``(row, cols)``: the row
    of its crest and the columns it spans.
    ``(height, parts)`` を返す。頂上の高さが、周期の違う 2 つの波の和で上下する
    横向きの繊維 2 本と、低く広いかたまりを、0.05 nm のガウス雑音のある背景に置く。
    繊維 1 は既定の ``low_threshold`` を超える所と下回る所があり、繊維 2 と
    かたまりはずっと下回る。``parts`` は、それぞれの頂上の行と、かかる列の範囲を返す。
    """
    shape = (100, 200)
    cols = np.arange(shape[1], dtype=float)
    scale = 1.0 / RIDGE_HEIGHT_NM

    def wave(mean, a1, p1, f1, a2, p2, f2):
        return mean + a1 * np.sin(2 * np.pi * cols / p1 + f1) + a2 * np.sin(2 * np.pi * cols / p2 + f2)

    height = np.maximum.reduce([
        scale * _ridge(shape, (22, 10), (22, 189), sigma=1.6) * wave(2.2, 0.45, 37, 0.4, 0.25, 23, 1.3),
        scale * _ridge(shape, (55, 10), (55, 189), sigma=1.6) * wave(1.15, 0.2, 41, 2.0, 0.12, 19, 0.7),
        1.3 * scale * _ridge(shape, (84, 150), (84, 150.01), sigma=7.0),
    ])
    height = height + np.random.default_rng(4).normal(0.0, 0.05, shape)
    parts = dict(fiber1=(22, slice(10, 190)), fiber2=(55, slice(10, 190)),
                 lump=(84, slice(140, 161)))
    return height, parts


def _draw_height_filter(path, lang):
    """
    Draw which components `Segmenter.remove_low_component` keeps and removes.
    `Segmenter.remove_low_component` が残すかたまりと消すかたまりを描く。

    Notes
    -----
    The mask is the synthetic height above a fixed level, so that the low
    fiber and the lump are in it; the real method at the default
    ``low_threshold`` then decides each component. The figure is built only
    when each object is one component, the method keeps exactly the component
    whose highest pixel reaches the threshold, and the crest of the kept fiber
    dips below the threshold at pixels the method keeps, as the labels state.
    マスクは、低い繊維やかたまりも入るよう、合成の高さを一定の高さで切ったもの
    である。既定の ``low_threshold`` の実際のメソッドが各かたまりを判定する。それぞれの
    ものが 1 つのかたまりで、最も高い画素がしきい値に届くかたまりだけをメソッドが残し、
    残る繊維の頂上がしきい値を下回る所の画素も残る、と図の文のとおりになるときだけ図を作る。
    """
    from matplotlib.colors import to_rgba
    from afm_nanofiber_analyzer.pipeline import ProcParams, build_stages
    text = _LOW_TEXT[lang]
    segmenter = build_stages(ProcParams()).segmenter
    threshold = segmenter.low_threshold
    height, parts = _low_scene()
    level = 0.5
    mask = height > level
    result = segmenter.remove_low_component(height, mask)
    n, labels = cv2.connectedComponents(mask.astype(np.uint8), connectivity=8)
    order = ("fiber1", "fiber2", "lump")
    info = {}
    for name in order:
        row, span = parts[name]
        component = labels == labels[row, span.start + (span.stop - span.start) // 2]
        flat = np.argmax(np.where(component, height, -np.inf))
        # The crest: the highest pixel of the component in each column.
        # 頂上：各列で、かたまりのいちばん高い画素。
        # Only the columns between the end points of the fiber's segment, so the
        # rounded ends of the synthetic fiber do not show as dips.
        # 合成の繊維の丸い端がくぼみに見えないよう、繊維の線分の端点の間の列だけを使う。
        crest_rows = np.argmax(np.where(component, height, -np.inf), axis=0)
        columns = np.arange(span.start, span.stop)
        info[name] = dict(component=component, columns=columns,
                          crest=height[crest_rows[columns], columns],
                          crest_rows=crest_rows[columns],
                          top=np.unravel_index(flat, height.shape),
                          highest=float(height.flat[flat]),
                          kept=bool(result[component].all()),
                          removed=not result[component].any())
    fiber1 = info["fiber1"]
    dips = fiber1["crest"] < threshold
    # The labels say: each object is one component of the mask; fiber 1
    # reaches low_threshold and is kept whole, including the crest pixels that
    # are below it; fiber 2 and the lump do not reach it and are removed.
    # 図の文：それぞれのものはマスクの 1 つのかたまりである。繊維 1 は low_threshold に
    # 届き、それを下回る頂上の画素も含めて丸ごと残る。繊維 2 とかたまりは届かず、消える。
    if not (n == 4 and len({labels[r, s.start + 5] for r, s in parts.values()}) == 3
            and fiber1["highest"] >= threshold and fiber1["kept"] and dips.any()
            and result[fiber1["crest_rows"][dips], fiber1["columns"][dips]].all()
            and all(info[k]["highest"] < threshold and info[k]["removed"]
                    for k in ("fiber2", "lump"))
            and np.array_equal(result, mask & fiber1["component"])):
        raise RuntimeError("the height-filter figure no longer matches its labels")

    with plt.rc_context(_font_context(lang)):
        fig = plt.figure(figsize=(21.0, 14.0))
        grid = fig.add_gridspec(2, 2, width_ratios=(1.0, 1.0), hspace=0.26, wspace=0.22)
        axes = [fig.add_subplot(grid[0, 0]), fig.add_subplot(grid[0, 1]),
                fig.add_subplot(grid[1, 0]), fig.add_subplot(grid[1, 1])]
        for ax in (axes[0], axes[1], axes[2]):
            ax.set_xticks([])
            ax.set_yticks([])
        ax = axes[0]
        image = ax.imshow(height, cmap="afmhot", vmin=-0.2, vmax=3.2)
        ax.set_title(text["a"], fontsize=15, loc="left")
        _threshold_colourbar(fig, image, ax, threshold, text["cbar"], ls="--")
        # b: the result as GUI01 shows a mask, white fiber on black, with the
        # removed components outlined where they were.
        # b：GUI01 がマスクを見せるのと同じく黒地に白で結果を描き、消えたかたまりは
        # あった場所に輪郭で示す。
        ax = axes[1]
        ax.imshow(result, cmap="gray", vmin=0, vmax=1, interpolation="nearest")
        ax.set_title(text["b"], fontsize=15, loc="left")
        for name in ("fiber2", "lump"):
            component = info[name]["component"]
            ax.contour(component.astype(float), levels=[0.5], colors=[_GONE_OUTLINE],
                       linewidths=1.8, linestyles="--")
            rows, cols = np.nonzero(component)
            _label(ax, (cols.mean(), rows.min() - 3.0), text["gone"], ha="center", va="bottom",
                   fontsize=15)
        ax = axes[2]
        ax.imshow(np.ones(height.shape), cmap="gray", vmin=0, vmax=1)
        ax.set_title(text["c"] % level, fontsize=15, loc="left")
        for name, colour in zip(order, _COMPONENT_COLOURS):
            item = info[name]
            layer = np.zeros(height.shape + (4,))
            layer[item["component"]] = to_rgba(colour, 0.85)
            ax.imshow(layer, interpolation="nearest")
            r, c = item["top"]
            ax.plot([c], [r], "o", ms=16, mfc="none", mec="black", mew=2.8, zorder=7,
                    path_effects=_outline())
            _label(ax, (c, r - 5.0 if name != "lump" else r - 12.0),
                   text["top"] % item["highest"], ha="center", va="bottom", fontsize=15)
        ax = axes[3]
        right = len(fiber1["columns"]) + 4.0
        for name, colour in zip(order[:2], _COMPONENT_COLOURS):
            item = info[name]
            x = np.arange(len(item["columns"]))
            ax.plot(x, item["crest"], color=colour, lw=2.6)
            peak = int(np.argmax(item["crest"]))
            ax.plot([peak], [item["crest"][peak]], "o", ms=15, mfc="none", mec="black", mew=2.6,
                    zorder=6)
            kept = item["kept"]
            message = (text["verdict_keep"] if kept else text["verdict_remove"]) % item["highest"]
            _label(ax, (right, item["crest"][-12:].mean()), message, fontsize=14,
                   colour=_KEEP_COLOUR if kept else _REMOVE_COLOUR)
        ax.axhline(threshold, color="black", ls="--", lw=2.0)
        ax.text(right, threshold + 0.05, text["threshold"] % threshold, ha="left", va="bottom",
                fontsize=14)
        # Point at the deepest dip of fiber 1 below the threshold, from above.
        # 繊維 1 がしきい値を最も深く下回る所を、上から指す。
        low = int(np.argmin(fiber1["crest"]))
        _label(ax, (max(low, 45.0), 3.38), text["dips"], ha="center", va="top", fontsize=14)
        _arrow(ax, (low, 2.75), (low, fiber1["crest"][low] + 0.08))
        ax.set_xlim(-2, len(fiber1["columns"]) + 125)
        ax.set_ylim(0, 3.45)
        ax.set_xlabel(text["xlabel"], fontsize=13)
        ax.set_ylabel(text["ylabel"], fontsize=13)
        ax.set_title(text["d"], fontsize=15, loc="left")
        fig.suptitle(text["title"], fontsize=18, y=0.97)
        first, second = text["legend"]
        _swatch_legend(fig, [list(zip(("header", "fill", "fill", "fill", "ring"),
                                      (None,) + _COMPONENT_COLOURS + ("black",), first)),
                             list(zip(("dash", "dash"), ("black", _GONE_OUTLINE), second))],
                       top=0.07)
        fig.savefig(path, dpi=70, bbox_inches="tight", pad_inches=0.05)
        plt.close(fig)


_RIDGE_TEXT = {
    "en": dict(
        title="Ridge recovery (ridge_recovery; off by default): faint fibers the thresholds "
              "missed are found again as long, thin structures",
        a="a  Background-corrected height (synthetic): a tall fiber\nand three faint fibers "
          "below low_threshold",
        b="b  Steps 1–4: the candidates outside the mask after §2.5 (cyan);\n"
          "a component is recovered when its skeleton (black)\n"
          "is at least ridge_min_length_nm = %g nm long\n"
          "Segmenter._recover_missed_ridges → ridge_recovered_image\n"
          "(the code of each step: below the legend)",
        c="c  Result: the final mask of the binarization, in black\nand white (white: fiber), "
          "as GUI01 shows a mask\nSegmenter.__call__ (skimage.morphology.closing)\n"
          "→ image.binarized_image",
        faint="faint fibers (%g nm)\nbelow low_threshold",
        touch="touched the mask, but is a\ncomponent of its own once\nthe mask is removed",
        edge="small pieces along\nthe tall fiber",
        long="%.0f nm → recovered",
        short="%.0f nm\n→ too short",
        found="faint fibers recovered",
        left_out="too short:\nnot in the mask",
        cbar="height (nm)",
        legend=(("b:", "the mask after §2.5: no_low_binary_image", "recovered: recovered",
                 "too short, not recovered", "pieces along the tall fiber (too short as well)"),
                ("b: skeleton of each faint fiber: thin", "low_threshold (colour bar of a)",
                 "c: outline of the candidate left out")),
        code="The code of each step in b (inside Segmenter._recover_missed_ridges):\n"
             "step 1  frangi → response;    "
             "step 2  threshold_otsu, threshold_triangle, apply_hysteresis_threshold → candidate\n"
             "step 3  candidate & ~binary_image → outside (binary_image: the caller's "
             "no_low_binary_image; outside: green, blue and purple together)\n"
             "step 4  thin, _skeleton_path_length_px → the long ones: recovered (green)",
        note="Synthetic height image, sampling interval %g nm/px"),
    "ja": dict(
        title="リッジ回収（ridge_recovery。既定では無効）：しきい値で抜けた薄い繊維を、"
              "細長い構造として探し直して拾う",
        a="a  背景補正後の高さ（合成）：高い繊維 1 本と、\nlow_threshold より低い薄い繊維 3 本",
        b="b  手順 1〜4：§2.5 までのマスク（水色）の外に残る候補のうち、\n"
          "スケルトン（黒）の長さが\nridge_min_length_nm = %g nm 以上のかたまりだけを拾う\n"
          "Segmenter._recover_missed_ridges → ridge_recovered_image\n"
          "（各手順のコードは凡例の下）",
        c="c  結果：二値化の最終マスクを白黒で表したもの（白が繊維。\nGUI01 がマスクを見せる配色）\n"
          "Segmenter.__call__（skimage.morphology.closing）\n→ image.binarized_image",
        faint="薄い繊維（%g nm）。\nlow_threshold より低い",
        touch="マスクに触れていたが、\nマスクを除くと別の\nかたまりになる",
        edge="高い繊維の縁に\n残った小さなかけら",
        long="%.0f nm → 拾う",
        short="%.0f nm →\n短いので拾わない",
        found="拾い直した薄い繊維",
        left_out="短いので入らない",
        cbar="高さ (nm)",
        legend=(("b：", "§2.5 までのマスク：no_low_binary_image", "拾い直した画素：recovered",
                 "短いので拾わない画素", "高い繊維の縁のかけら（これも短い）"),
                ("b：薄い繊維ごとのスケルトン：thin", "low_threshold（a のカラーバー）",
                 "c：入らなかった候補の輪郭")),
        code="b の各手順のコード（Segmenter._recover_missed_ridges の中）：\n"
             "手順 1　frangi → response　　"
             "手順 2　threshold_otsu、threshold_triangle、apply_hysteresis_threshold → candidate\n"
             "手順 3　candidate & ~binary_image → outside（binary_image は呼び出し側の "
             "no_low_binary_image。outside は緑・青・紫を合わせたもの）\n"
             "手順 4　thin、_skeleton_path_length_px → 長いものだけ recovered（緑）",
        note="合成の高さ画像。サンプリング間隔 %g nm/px"),
}

_CANDIDATE_COLOUR = "#b366ff"
_SHORT_COLOUR = "#2f6bff"

RIDGE_NM_PER_PX = 2.0


def _ridge_scene():
    """
    The synthetic height image of the ridge-recovery figure.
    リッジ回収の図の合成の高さ画像。

    Returns ``(height, points)``. A fiber 2.2 nm high crosses the image; three
    faint fibers 1.5 nm high, below the default ``low_threshold``, lie under
    it: a long one ending a few pixels short of the tall fiber, a long one on
    its own, and a short one. ``points`` maps each faint fiber to a pixel on
    it, and the image carries Gaussian noise of 0.08 nm.
    ``(height, points)`` を返す。高さ 2.2 nm の繊維が画像を横切り、その下に、既定の
    ``low_threshold`` より低い高さ 1.5 nm の薄い繊維が 3 本ある。高い繊維の数画素
    手前で終わる長い繊維、離れた長い繊維、短い繊維である。``points`` は、薄い繊維
    ごとにその上の画素を返す。画像には 0.08 nm のガウス雑音を加える。
    """
    shape = (150, 200)
    scale = 1.0 / RIDGE_HEIGHT_NM
    faint = 1.5
    height = np.maximum.reduce([
        2.2 * scale * _ridge(shape, (30, 10), (30, 190), sigma=1.6),
        faint * scale * _ridge(shape, (35, 130), (135, 175), sigma=1.6),
        faint * scale * _ridge(shape, (65, 15), (135, 90), sigma=1.6),
        faint * scale * _ridge(shape, (110, 115), (118, 135), sigma=1.6),
    ])
    height = height + np.random.default_rng(3).normal(0.0, 0.08, shape)
    points = dict(touch=(85, 152), alone=(100, 52), short=(114, 125))
    return height, points, faint


def _draw_ridge_recovery(path, lang):
    """
    Draw the four steps of `Segmenter._recover_missed_ridges`.
    `Segmenter._recover_missed_ridges` の 4 つの手順を描く。

    Notes
    -----
    The real `Segmenter` with ``ridge_recovery`` on runs on the synthetic
    height; the steps are repeated here with the calls the method makes, to
    draw the result of each, and the figure is built only when their result
    equals the method's and every outcome the labels state holds.
    ``ridge_recovery`` を有効にした実際の `Segmenter` を合成の高さに通す。各手順の
    結果を描くため、メソッドと同じ呼び出しでここでくり返し、その結果がメソッドの
    結果と一致し、図の文が述べる結果がすべて成り立つときだけ図を作る。
    """
    from matplotlib.colors import to_rgba
    from skimage.filters import (apply_hysteresis_threshold, frangi, threshold_otsu,
                                 threshold_triangle)
    from afm_nanofiber_analyzer.pipeline import ProcParams, build_stages
    from afm_nanofiber_analyzer.processed_image import ProcessedImage
    from scipy.ndimage import binary_dilation
    from afm_nanofiber_analyzer.segmenter import _skeleton_path_length_px
    text = _RIDGE_TEXT[lang]
    nm = RIDGE_NM_PER_PX
    height, points, faint = _ridge_scene()
    segmenter = build_stages(ProcParams(ridge_recovery=True)).segmenter
    image = ProcessedImage(height, "ridge")
    image.calibrated_image = height
    segmenter(image, nm_per_px=nm)
    final = np.asarray(image.binarized_image, dtype=bool)
    mask = np.asarray(segmenter.no_low_binary_image, dtype=bool)
    lo = max(0.6, segmenter.ridge_min_width_nm / nm)
    hi = max(lo * 1.5, segmenter.ridge_max_width_nm / nm)
    response = np.nan_to_num(frangi(height, sigmas=np.geomspace(lo, hi, 5), black_ridges=False))
    high, low = threshold_otsu(response), threshold_triangle(response)
    if not low < high:
        low = high * 0.3
    candidate = apply_hysteresis_threshold(response, low, high)
    outside = candidate & ~mask
    n, labels, boxes, _ = cv2.connectedComponentsWithStats(outside.astype(np.uint8),
                                                           connectivity=8)
    skeleton = np.zeros_like(mask)
    lengths = {}
    for label in range(1, n):
        x, y, w, h = boxes[label, :4]
        component = np.pad(labels[y:y + h, x:x + w] == label, 1)
        thinned = thin(component)
        skeleton[y:y + h, x:x + w] |= thinned[1:-1, 1:-1]
        lengths[label] = _skeleton_path_length_px(thinned) * nm
    limit = segmenter.ridge_min_length_nm
    keep = [label for label, length in lengths.items() if length >= limit]
    recovered = np.isin(labels, keep)
    whole_candidate = cv2.connectedComponents(candidate.astype(np.uint8), connectivity=8)[1]
    touch = points["touch"]
    # The labels say: no faint fiber is in the mask after §2.5; the candidate
    # of the fiber ending near the tall one touches the mask, and removing the
    # mask first leaves it as a component of its own; the two long faint
    # fibers are at least ridge_min_length_nm long and recovered, the short
    # one is shorter and is not, nor is any other piece; and these steps give
    # the method's result.
    # 図の文：§2.5 までのマスクに薄い繊維は入っていない。高い繊維の近くで終わる
    # 繊維の候補はマスクに触れ、マスクを先に除くと別のかたまりとして残る。長い 2 本の
    # 薄い繊維は ridge_min_length_nm 以上で拾い直され、短い 1 本は短く拾われない。
    # ほかのかけらも拾われない。これらの手順がメソッドの結果を与える。
    # The caption adds that the other pieces lie along the tall fiber: within
    # 3 px of the mask after §2.5.
    # キャプションはさらに、ほかのかけらが高い繊維の縁にある（§2.5 までのマスクから
    # 3 画素以内）と述べる。
    on = {name: labels[p] for name, p in points.items()}
    pieces = [k for k in range(1, n) if k not in on.values()]
    if not (np.array_equal(recovered, segmenter.ridge_recovered_image)
            and not any(mask[p] for p in points.values())
            and faint < segmenter.low_threshold
            and (mask & (whole_candidate == whole_candidate[touch])).any()
            and all(on.values()) and len(set(on.values())) == 3
            and lengths[on["touch"]] >= limit and lengths[on["alone"]] >= limit
            and lengths[on["short"]] < limit
            and recovered[touch] and recovered[points["alone"]]
            and not recovered[points["short"]]
            and set(keep) == {on["touch"], on["alone"]} and n - 1 > 3
            and final[touch] and final[points["alone"]]
            and not (final & (labels == on["short"])).any()
            and not ((mask | recovered) & ~final).any()
            and all(lengths[k] < limit for k in pieces)
            and not (np.isin(labels, pieces) & ~binary_dilation(mask, iterations=3)).any()):
        raise RuntimeError("the ridge-recovery figure no longer matches its labels")

    def overlay(ax, pixels, colour, alpha=0.75):
        layer = np.zeros(height.shape + (4,))
        layer[pixels] = to_rgba(colour, alpha)
        ax.imshow(layer, interpolation="nearest")

    with plt.rc_context(_font_context(lang)):
        fig, axes = plt.subplots(1, 3, figsize=(30.0, 9.5),
                                 gridspec_kw=dict(wspace=0.2))
        for ax, title in zip(axes, (text["a"], text["b"] % limit, text["c"])):
            if ax is axes[2]:
                ax.imshow(final, cmap="gray", vmin=0, vmax=1, interpolation="nearest")
            else:
                image = ax.imshow(height, cmap="afmhot", vmin=-0.3, vmax=2.4)
                if ax is axes[0]:
                    _threshold_colourbar(fig, image, ax, segmenter.low_threshold,
                                         text["cbar"], ls="--")
            ax.set_xticks([])
            ax.set_yticks([])
            ax.set_title(title, fontsize=14, loc="left")
        # The colour bar takes its room from a; b and c get the size a is left
        # with, so the three images are drawn at one scale.
        # カラーバーは a から場所をとるので、b と c を a に残った大きさにそろえ、3 枚を
        # 同じ縮尺で描く。
        box = axes[0].get_position()
        for ax in axes[1:]:
            ax.set_position([ax.get_position().x0, box.y0, box.width, box.height])
        ax = axes[0]
        _label(ax, (80.0, 52.0), text["faint"] % faint, ha="center", fontsize=15)
        _arrow(ax, (62.0, 62.0), (points["alone"][1] + 4, points["alone"][0] - 6))
        _arrow(ax, (112.0, 62.0), (points["touch"][1] - 5, points["touch"][0] - 4))
        _arrow(ax, (96.0, 64.0), (points["short"][1] - 4, points["short"][0] - 4))
        # b: steps 1-4 in one panel. The candidates are coloured by the verdict
        # of step 4, and the faint fibers carry their skeleton and length.
        # b：手順 1〜4 を 1 枚に描く。候補は手順 4 の判定で色分けし、薄い繊維には
        # スケルトンと長さを付ける。
        ax = axes[1]
        overlay(ax, mask, _MASK_COLOUR, 0.8)
        overlay(ax, outside & recovered, _KEEP_COLOUR, 0.8)
        overlay(ax, np.isin(labels, [on["short"]]), _SHORT_COLOUR, 0.95)
        overlay(ax, np.isin(labels, pieces), _CANDIDATE_COLOUR, 0.95)
        overlay(ax, skeleton & np.isin(labels, list(on.values())), "black", 1.0)
        _label(ax, (196.0, 62.0), text["touch"], ha="right", fontsize=14)
        _arrow(ax, (168.0, 50.0), (137.0, 40.0))
        # Point at the largest of the small pieces along the tall fiber.
        # 高い繊維の縁のかけらのうち、いちばん大きいものを指す。
        piece = max(pieces, key=lambda k: (labels == k).sum())
        rows, cols = np.nonzero(labels == piece)
        _label(ax, (max(cols.mean(), 30.0), 62.0), text["edge"], ha="center", fontsize=14)
        _arrow(ax, (max(cols.mean(), 30.0), 54.0), (cols.mean(), rows.max() + 1.5))
        places = dict(touch=((196.0, 100.0), "right", "center"),
                      alone=((6.0, 112.0), "left", "center"),
                      short=((125.0, 122.0), "center", "top"))
        for name, ((x, y), ha, va) in places.items():
            length = lengths[on[name]]
            message = (text["long"] if length >= limit else text["short"]) % length
            _label(ax, (x, y), message, ha=ha, va=va, fontsize=15)
        # c: the final mask as GUI01 shows it, with the candidate left out
        # outlined where it was.
        # c：GUI01 と同じ見せ方の最終マスク。入らなかった候補は、あった場所に輪郭で示す。
        ax = axes[2]
        short_piece = labels == on["short"]
        ax.contour(short_piece.astype(float), levels=[0.5], colors=[_GONE_OUTLINE],
                   linewidths=1.8, linestyles="--")
        rows, cols = np.nonzero(short_piece)
        _label(ax, (cols.mean(), rows.max() + 5.0), text["left_out"], ha="center", va="top",
               fontsize=15)
        _label(ax, (80.0, 70.0), text["found"], ha="center", fontsize=15)
        _arrow(ax, (64.0, 76.0), (points["alone"][1] + 4, points["alone"][0] - 6))
        _arrow(ax, (100.0, 64.0), (points["touch"][1] - 5, points["touch"][0] - 4))
        fig.suptitle(text["title"], fontsize=18, y=1.02)
        first, second = text["legend"]
        _swatch_legend(fig, [list(zip(("header",) + ("fill",) * 4,
                                      (None, _MASK_COLOUR, _KEEP_COLOUR, _SHORT_COLOUR,
                                       _CANDIDATE_COLOUR), first)),
                             list(zip(("line", "dash", "dash"),
                                      ("black", "black", _GONE_OUTLINE), second))],
                       top=0.19)
        fig.text(0.5, 0.075, text["code"], ha="center", va="top", fontsize=14,
                 linespacing=1.5)
        fig.text(0.5, -0.07, text["note"] % nm, ha="center", va="top", fontsize=14)
        fig.savefig(path, dpi=70, bbox_inches="tight", pad_inches=0.05)
        plt.close(fig)


_GUO_HALL_TEXT = {
    "en": dict(
        title="Thinning: which pixels the first half of one pass removes, and why the others "
              "stay",
        flow="a  Every fiber pixel P answers three questions in turn, from the 3 × 3 pixels "
             "around it",
        start="fiber pixel P",
        questions=(
            "question 1\nRemoving P, does the fiber\naround it stay in one piece?\n(G1: X_H = 1)",
            "question 2\nDoes P have neither too few nor\ntoo many fiber neighbours?\n"
            "(G2: 2 ≤ min(N₁, N₂) ≤ 3)",
            "question 3\nIs P on the edge this half\nremoves?\n(G3)"),
        yes="yes", no="no",
        remove="removed",
        outcomes=(
            "kept: removing P\nwould split the fiber\n(inside pixels also stay here)",
            "kept: the end of a line\nor the bottom of a dent",
            "kept: the edge the\nother half removes"),
        halves="One pass of thinning is split into a first and a second half, each removing "
               "the edges on one side only: removed from both sides at once, a line 2 px "
               "wide would vanish entirely.\nIn this mask the first half removes the top "
               "edge (b), the second half the bottom edge (h).",
        func1="skimage.morphology.thin (table G123_LUT)",
        func2="skimage.morphology.thin (table G123P_LUT)",
        sub1="b  First half: every fiber pixel coloured by its answer",
        sub2="h  Second half, on what b leaves: the bottom edge kept in b goes now",
        sub3="i  Final result: the passes repeated until nothing changes (%d passes here)",
        func3="skimage.morphology.thin (until nothing changes)",
        connected="still one piece",
        end_kept="the end of the line stays",
        middle="runs along the middle row of the band (1 px lower beside the notch)",
        examples=dict(
            removed=("c  Top edge", "yes to all three questions\n→ removed"),
            g1=("d  Middle of a line 1 px wide", "no to question 1:\nthe fiber around P is in "
                                                 "two pieces,\nleft and right (X_H = %d)\n"
                                                 "→ kept, as removing P\nwould split it"),
            g2_end=("e  End of a line", "no to question 2:\nonly 1 fiber neighbour\n"
                                         "(min(N₁, N₂) = %d)\n→ kept, as removing P\n"
                                         "would shorten the line"),
            g2_notch=("f  Bottom of a notch 1 px wide", "no to question 2:\n7 of the 8 "
                                                        "neighbours are fiber\n(min(N₁, N₂) = "
                                                        "%d)\n→ kept, as removing P\n"
                                                        "would deepen the notch"),
            g3=("g  Bottom edge", "yes to questions 1 and 2,\nno to question 3:\nnot the edge the "
                                  "first half removes\n→ removed in the second half (h)")),
        legend=(("removed", "kept: removing P would split the fiber (question 1)",
                 "kept: end of a line or bottom of a dent (question 2)",
                 "kept: the edge the other half removes (question 3)"),
                ("kept: inside pixel (fiber above, below, left and right; question 1)",
                 "c–g, i: fiber pixels of the mask", "the pixel P being judged",
                 "h: pixels removed in b"),
                ("i: the line 1 px wide that remains",))),
    "ja": dict(
        title="細線化：1 回分の前半で消える画素と、残る画素が残る理由",
        flow="a  どの繊維画素 P も、周りの 3×3 の画素から 3 つの問いに順に答える",
        start="繊維の画素 P",
        questions=(
            "問い 1\nP を消しても、周りの繊維は\n切れずにひと続きか？\n（式 G1：X_H = 1）",
            "問い 2\n周りの繊維画素の数は\n少なすぎも多すぎもしないか？\n"
            "（式 G2：2 ≤ min(N₁, N₂) ≤ 3）",
            "問い 3\nP は、今回の半分で\n削る側の縁か？\n（式 G3）"),
        yes="はい", no="いいえ",
        remove="消える",
        outcomes=(
            "残る：消すと\n繊維が切れる\n（内側の画素もここで残る）",
            "残る：線の端か、\nへこみの底",
            "残る：もう半分で\n削る側の縁"),
        halves="細線化の 1 回分は前半と後半に分かれ、それぞれ片側の縁だけを削る。"
               "両側を同時に削ると、幅 2 画素の線は丸ごと消えてしまうからである。\n"
               "このマスクでは、前半（b）で上の縁が、後半（h）で下の縁が消える。",
        func1="skimage.morphology.thin（一覧表 G123_LUT）",
        func2="skimage.morphology.thin（一覧表 G123P_LUT）",
        sub1="b  前半：すべての繊維画素を、答えの結果で色分けしたもの",
        sub2="h  後半（b で消えた画素を除いた後）：b で残った下の縁が、ここで消える",
        sub3="i  最終結果：変化がなくなるまでくり返したもの（この図では %d 回分で止まる）",
        func3="skimage.morphology.thin（変化がなくなるまで）",
        connected="1 本につながったまま",
        end_kept="線の端は残る",
        middle="帯の真ん中の行を通る（切り込みの横だけ 1 画素下にずれる）",
        examples=dict(
            removed=("c  上の縁", "3 つの問いすべてに「はい」\n→ 消える"),
            g1=("d  幅 1 画素の線の途中", "問い 1 が「いいえ」：\n周りの繊維が左右の\n"
                                        "2 か所に分かれている（X_H = %d）\n"
                                        "→ 消すと切れるので残る"),
            g2_end=("e  線の端", "問い 2 が「いいえ」：\n周りの繊維は 1 画素だけ\n"
                                "（min(N₁, N₂) = %d）\n→ 消すと線が縮むので残る"),
            g2_notch=("f  幅 1 画素の切り込みの底", "問い 2 が「いいえ」：\n周りの 8 画素中 7 画素が"
                                                 "繊維\n（min(N₁, N₂) = %d）\n"
                                                 "→ 消すと切り込みが深くなるので残る"),
            g3=("g  下の縁", "問い 1・2 は「はい」、\n問い 3 が「いいえ」：\n前半で削る側の縁ではない\n"
                            "→ 後半（h）で消える")),
        legend=(("消える", "残る：消すと繊維が切れる（問い 1）", "残る：線の端か、へこみの底（問い 2）",
                 "残る：もう半分で削る側の縁（問い 3）"),
                ("残る：内側の画素（上下左右がすべて繊維。問い 1 で残る）",
                 "c〜g・i：マスクの繊維の画素", "判定する画素 P", "h：b で消えた画素"),
                ("i：最後に残る幅 1 画素の線",))),
}

# Neighbour weights of `skimage.morphology.thin`: x1 (east) = 1, then
# counter-clockwise, x2 (north-east) = 2, ..., x8 (south-east) = 128.
# `skimage.morphology.thin` の近傍の重み。x1（東）が 1 で、そこから反時計回りに
# x2（北東）が 2、…、x8（南東）が 128。
_GUO_HALL_WEIGHTS = np.array([[8, 4, 2], [16, 0, 1], [32, 64, 128]], dtype=np.uint8)
_GUO_HALL_OFFSETS = ((0, 1), (-1, 1), (-1, 0), (-1, -1), (0, -1), (1, -1), (1, 0), (1, 1))


def _guo_hall_terms(x):
    """
    X_H, min(N1, N2) and the G3 term of each sub-iteration for neighbours x1..x8.
    近傍 x1..x8 の X_H、min(N1, N2)、サブ反復ごとの G3 の式の値。
    """
    x = [None] + [bool(v) for v in x] + [bool(x[0])]
    xh = sum(1 for k in range(1, 5) if not x[2 * k - 1] and (x[2 * k] or x[2 * k + 1]))
    n1 = sum(1 for k in range(1, 5) if x[2 * k - 1] or x[2 * k])
    n2 = sum(1 for k in range(1, 5) if x[2 * k] or x[2 * k + 1])
    g3 = ((x[2] or x[3] or not x[8]) and x[1], (x[6] or x[7] or not x[4]) and x[5])
    return xh, min(n1, n2), g3


_NEIGHBOUR_NAMES = {
    "en": {(0, 1): "E", (-1, 1): "NE", (-1, 0): "N", (-1, -1): "NW",
           (0, -1): "W", (1, -1): "SW", (1, 0): "S", (1, 1): "SE"},
    "ja": {(0, 1): "東", (-1, 1): "北東", (-1, 0): "北", (-1, -1): "北西",
           (0, -1): "西", (1, -1): "南西", (1, 0): "南", (1, 1): "南東"},
}
_NEIGHBOUR_ORDER_TEXT = {"en": "numbering order\n(counterclockwise)",
                         "ja": "番号の順\n（反時計回り）"}


def _draw_thin_neighbours(path, lang):
    """
    Draw the numbering of the eight neighbours x1..x8 of a pixel P used in §3.2.
    §3.2 で使う、画素 P の周りの 8 画素 x1..x8 の番号の付け方を描く。

    Notes
    -----
    The positions come from `_GUO_HALL_OFFSETS`. The figure is built only when
    x_i is bit i - 1 of the neighbourhood code `_GUO_HALL_WEIGHTS` gives, and
    the formulas of §3.2 written with that numbering reproduce the lookup
    tables of `skimage.morphology.thin`.
    位置は `_GUO_HALL_OFFSETS` から取る。x_i が `_GUO_HALL_WEIGHTS` の与える近傍の
    符号のビット i - 1 であり、その番号で書いた §3.2 の式が
    `skimage.morphology.thin` の判定表を再現するときだけ図を作る。
    """
    from matplotlib.patches import FancyArrowPatch, Rectangle
    from skimage.morphology._skeletonize import G123_LUT, G123P_LUT

    for i, (dr, dc) in enumerate(_GUO_HALL_OFFSETS):
        if _GUO_HALL_WEIGHTS[1 + dr, 1 + dc] != 2 ** i:
            raise RuntimeError("x%d is no longer bit %d of the neighbourhood code" % (i + 1, i))
    for code in range(256):
        xh, nmin, g3 = _guo_hall_terms([(code >> k) & 1 for k in range(8)])
        for sub, table in enumerate((G123_LUT, G123P_LUT)):
            if bool(table[code]) != (xh == 1 and 2 <= nmin <= 3 and not g3[sub]):
                raise RuntimeError("the numbering no longer matches the tables of thin")

    names = _NEIGHBOUR_NAMES[lang]
    with plt.rc_context(_font_context(lang)):
        fig, ax = plt.subplots(figsize=(8.6, 6.4))
        for dr in (-1, 0, 1):
            for dc in (-1, 0, 1):
                centre = (dr, dc) == (0, 0)
                ax.add_patch(Rectangle((dc - 0.5, dr - 0.5), 1.0, 1.0, lw=1.5, ec="0.3",
                                       fc="#c9c9c9" if centre else "white"))
        ax.text(0, 0, "$P$", ha="center", va="center", fontsize=24)
        for i, (dr, dc) in enumerate(_GUO_HALL_OFFSETS):
            ax.text(dc, dr - 0.1, "$x_{%d}$" % (i + 1), ha="center", va="center", fontsize=22)
            ax.text(dc, dr + 0.27, names[(dr, dc)], ha="center", va="center", fontsize=14,
                    color="0.3")
        # The order of the numbers, drawn as an arc outside the grid from x1
        # counterclockwise (upward on the screen, since rows grow downward).
        # 番号の順を、格子の外の弧として x1 から反時計回りに描く（行は下へ増えるので、
        # 画面では上向き）。
        radius = 2.3
        theta = np.radians(np.linspace(8, 318, 200))
        ax.plot(radius * np.cos(theta[:-3]), -radius * np.sin(theta[:-3]), color=_EDGE_COLOUR,
                lw=2.4, solid_capstyle="round")
        ax.add_patch(FancyArrowPatch(
            (radius * np.cos(theta[-4]), -radius * np.sin(theta[-4])),
            (radius * np.cos(theta[-1]), -radius * np.sin(theta[-1])),
            arrowstyle="-|>", mutation_scale=24, lw=2.4, color=_EDGE_COLOUR))
        ax.text(2.5, 0.0, _NEIGHBOUR_ORDER_TEXT[lang], ha="left", va="center", fontsize=13,
                color=_EDGE_COLOUR)
        ax.set_xlim(-2.5, 4.3)
        ax.set_ylim(2.5, -2.5)
        ax.set_aspect("equal")
        ax.axis("off")
        fig.savefig(path, dpi=80, bbox_inches="tight", pad_inches=0.1)
        plt.close(fig)


# Inside pixels are grey-blue, not the grey of _MASK_GREY, which marks the
# neighbours in the enlarged examples.
# 内側の画素は灰青にする。拡大した例で周りの画素を示す _MASK_GREY の灰色と分けるため。
_VERDICT_COLOURS = dict(removed="#d81b60", g1="#e07b00", g2="#7b3294", g3="#00a6a6",
                        inside="#9fb3cc")


def _guo_hall_scene():
    """
    The mask of the G1-G3 figure and the pixels its examples enlarge.
    G1〜G3 の図のマスクと、例として拡大する画素。

    Returns ``(mask, examples)``. The mask is a band five pixels thick with a
    notch one pixel wide cut into its top edge and a line one pixel wide
    leaving its right end. ``examples`` maps each example to its pixel
    ``(row, col)``.
    ``(mask, examples)`` を返す。マスクは太さ 5 画素の帯で、上の縁に幅 1 画素の
    切り込みがあり、右端から幅 1 画素の線が伸びる。``examples`` は、例ごとに
    その画素 ``(行, 列)`` を返す。
    """
    mask = np.zeros((9, 35), dtype=bool)
    mask[2:7, 2:24] = True
    mask[4, 24:32] = True
    mask[2:4, 9] = False
    examples = dict(removed=(2, 5), g1=(4, 27), g2_end=(4, 31), g2_notch=(4, 9), g3=(6, 14))
    return mask, examples


def _guo_hall_verdicts(mask, sub):
    """
    The verdict of one sub-iteration on every fiber pixel, from the formulas of §3.2.
    §3.2 の式で求めた、サブ反復 1 回の各繊維画素の判定。

    Returns an array of ``"inside"``, ``"g1"``, ``"g2"``, ``"g3"`` or
    ``"removed"`` (empty for background): the first condition the pixel
    fails, in the order G1, G2, G3, with the pixels that have no background
    above, below, left or right (``X_H = 0``) apart as ``"inside"``.
    ``"inside"``・``"g1"``・``"g2"``・``"g3"``・``"removed"`` の配列（背景は空）を
    返す。画素が最初に満たさない条件を G1・G2・G3 の順に調べたもので、上下左右に
    背景のない画素（``X_H = 0``）は ``"inside"`` として分ける。
    """
    verdict = np.full(mask.shape, "", dtype=object)
    padded = np.pad(mask, 1)
    for r, c in np.argwhere(mask):
        x = [padded[1 + r + dr, 1 + c + dc] for dr, dc in _GUO_HALL_OFFSETS]
        xh, nmin, g3 = _guo_hall_terms(x)
        if all(x[k] for k in (0, 2, 4, 6)):
            verdict[r, c] = "inside"
        elif xh != 1:
            verdict[r, c] = "g1"
        elif not 2 <= nmin <= 3:
            verdict[r, c] = "g2"
        elif g3[sub]:
            verdict[r, c] = "g3"
        else:
            verdict[r, c] = "removed"
    return verdict


def _draw_guo_hall(path, lang):
    """
    Draw which pixels one sub-iteration of thinning removes and which condition keeps the rest.
    細線化のサブ反復 1 回で消える画素と、残る画素を残す条件を描く。

    Notes
    -----
    The conditions are computed with the formulas of §3.2 and compared, for all
    256 neighbourhoods, with the two tables `skimage.morphology.thin` uses. The
    figure is built only when they agree; when the pixels the formulas remove
    in each sub-iteration are exactly those the tables remove; when two sub-
    iterations give `skimage.morphology.thin` stopped after one iteration; when
    each enlarged example has the verdict, the values and the neighbour count
    its label states; when this mask loses its top and right edges in the
    first sub-iteration and its bottom and left edges in the second; and when removing both
    sides at once, as the label says, would erase a line 2 px wide that
    `skimage.morphology.thin` keeps.
    §3.2 の式で条件を計算し、256 通りすべての近傍で `skimage.morphology.thin` が
    使う 2 つの表と比べる。一致し、各サブ反復で式が消す画素が表の消す画素と同じで、
    2 つのサブ反復の結果が反復 1 回で止めた `skimage.morphology.thin` と一致し、
    拡大した例が図の文の判定・値・周りの繊維画素の数になり、このマスクが前半で上と右の縁を、
    後半で下と左の縁を失い、図の文のとおり両側を同時に削ると `skimage.morphology.thin` なら
    残る幅 2 画素の線が消える、ときだけ図を作る。
    """
    from matplotlib.colors import to_rgb
    from matplotlib.patches import Rectangle
    from scipy import ndimage as ndi
    from skimage.morphology._skeletonize import G123_LUT, G123P_LUT
    text = _GUO_HALL_TEXT[lang]
    tables = (G123_LUT, G123P_LUT)
    for code in range(256):
        x = [(code >> k) & 1 for k in range(8)]
        xh, nmin, g3 = _guo_hall_terms(x)
        for sub in (0, 1):
            expected = xh == 1 and 2 <= nmin <= 3 and not g3[sub]
            if bool(tables[sub][code]) != expected:
                raise RuntimeError("the formulas of §3.2 no longer match the tables of thin")
    mask, examples = _guo_hall_scene()
    states, verdicts = [mask], []
    for sub, table in enumerate(tables):
        current = states[-1]
        verdict = _guo_hall_verdicts(current, sub)
        code = ndi.correlate(current.astype(np.uint8), _GUO_HALL_WEIGHTS, mode="constant")
        removed = np.take(table, code).astype(bool) & current
        if not np.array_equal(removed, verdict == "removed"):
            raise RuntimeError("the verdicts of the figure no longer match the tables of thin")
        verdicts.append(verdict)
        states.append(current & ~removed)
    padded = np.pad(mask, 1)
    values, neighbours = {}, {}
    for name, (r, c) in examples.items():
        x = [padded[1 + r + dr, 1 + c + dc] for dr, dc in _GUO_HALL_OFFSETS]
        xh, nmin, _ = _guo_hall_terms(x)
        values[name] = dict(g1=xh, g2_end=nmin, g2_notch=nmin).get(name)
        neighbours[name] = int(sum(x))
    # Removing both sides at once: every pixel that meets G1 and G2, whichever
    # side it is on, from a line 2 px wide.
    # 両側を同時に削る：幅 2 画素の線から、どちら側かに関係なく G1 と G2 を満たす
    # 画素をすべて消す。
    line = np.zeros((6, 16), dtype=bool)
    line[2:4, 2:14] = True
    line_padded = np.pad(line, 1)
    both_sides = line.copy()
    for r, c in np.argwhere(line):
        xh, nmin, _ = _guo_hall_terms([line_padded[1 + r + dr, 1 + c + dc]
                                       for dr, dc in _GUO_HALL_OFFSETS])
        if xh == 1 and 2 <= nmin <= 3:
            both_sides[r, c] = False
    # The labels say: the top and right edges go in the first half and the
    # bottom and left edges, kept there by G3, in the second; the middle of the line fails G1 with
    # X_H = 2 and has 2 fiber neighbours, left and right; the line end fails
    # G2 with min(N1, N2) = 1 and 1 neighbour, the notch bottom with 4 and 7
    # of 8 neighbours; and a line 2 px wide vanishes when both sides are
    # removed at once, while thin keeps it as one piece.
    # 図の文：上と右の縁は前半で、前半では G3 で残る下と左の縁は後半で消える。線の途中は
    # X_H = 2 で G1 を満たさず、周りの繊維は左右の 2 画素。線の端は min(N1, N2) = 1
    # で周りの繊維は 1 画素、切り込みの底は 4 で 8 画素中 7 画素。幅 2 画素の線は、
    # 両側を同時に削ると消え、thin なら 1 本で残る。
    # The final result: thin repeated until nothing changes, and the number of
    # passes that takes.
    # 最終結果：変化がなくなるまでくり返した thin と、それにかかる回数。
    final = thin(mask)
    passes = 1
    while not np.array_equal(thin(mask, max_num_iter=passes), final):
        passes += 1
    end = examples["g2_end"]
    notch_col = examples["g2_notch"][1]
    band_rows, band_cols = np.nonzero(final[:, 2:24])
    band_cols = band_cols + 2
    # The labels of i say: the passes stop after 2, the line is one piece,
    # 1 px wide (no 2 x 2 block), keeps the end of the line, and runs along the
    # middle row of the band (row 4), 1 px lower only within 3 columns of the
    # notch.
    # i の文：2 回分で止まり、線は 1 本で、幅 1 画素（2×2 のかたまりがない）、線の端が
    # 残り、帯の真ん中の行（行 4）を通り、切り込みから 3 列以内でだけ 1 画素下にずれる。
    middle_row = 4
    final_ok = (passes == 2 and ndi.label(final, np.ones((3, 3)))[1] == 1 and final[end]
                and not any(final[r:r + 2, c:c + 2].all()
                            for r in range(final.shape[0] - 1)
                            for c in range(final.shape[1] - 1))
                and set(band_rows) <= {middle_row, middle_row + 1}
                and all(abs(c - notch_col) <= 3
                        for r, c in zip(band_rows, band_cols) if r == middle_row + 1))
    expected = dict(removed="removed", g1="g1", g2_end="g2", g2_notch="g2", g3="g3")
    top = [(2, c) for c in range(2, 24) if c != 9] + [(r, 23) for r in (3, 5, 6)]
    bottom = [(6, c) for c in range(2, 23)] + [(r, 2) for r in (3, 4, 5)]
    r1 = examples["g1"]
    if not (np.array_equal(states[2], thin(mask, max_num_iter=1))
            and all(verdicts[0][p] == expected[k] for k, p in examples.items())
            and values["g1"] == 2 and values["g2_end"] == 1 and values["g2_notch"] == 4
            and neighbours["g1"] == 2 and mask[r1[0], r1[1] - 1] and mask[r1[0], r1[1] + 1]
            and neighbours["g2_end"] == 1 and neighbours["g2_notch"] == 7
            and all(verdicts[0][p] == "removed" for p in top)
            and all(verdicts[0][p] == "g3" and verdicts[1][p] == "removed" for p in bottom)
            and not both_sides.any() and final_ok
            and ndi.label(thin(line), np.ones((3, 3)))[1] == 1):
        raise RuntimeError("the examples of the G1-G3 figure no longer match their labels")

    def paint(ax, verdict):
        for name, colour in _VERDICT_COLOURS.items():
            _pixels(ax, verdict == name, colour)

    def flow_box(ax, xy, label, edge, face="white", fontsize=14):
        ax.text(xy[0], xy[1], label, ha="center", va="center", fontsize=fontsize, zorder=3,
                bbox=dict(boxstyle="round,pad=0.6", fc=face, ec=edge, lw=2.6))

    def flow_arrow(ax, start, stop, label=None):
        ax.annotate("", xy=stop, xytext=start, zorder=2,
                    arrowprops=dict(arrowstyle="-|>", color="black", lw=2.0, mutation_scale=20))
        if label:
            ax.text((start[0] + stop[0]) / 2 + (0.8 if start[0] == stop[0] else 0.0),
                    (start[1] + stop[1]) / 2 + (0.0 if start[0] == stop[0] else 2.4),
                    label, ha="left" if start[0] == stop[0] else "center", va="center",
                    fontsize=13)

    shape = mask.shape
    order = ("removed", "g1", "g2_end", "g2_notch", "g3")
    with plt.rc_context(_font_context(lang)):
        fig = plt.figure(figsize=(22.0, 28.5))
        # The empty fourth row leaves room for the texts under the enlarged examples.
        # 4 行目は空けて、拡大した例の下の文の場所にする。
        grid = fig.add_gridspec(6, 5, height_ratios=(1.45, 1.1, 1.05, 0.42, 1.1, 1.1),
                                hspace=0.5, wspace=0.35)
        # a: the three questions.
        # a：3 つの問い。
        ax = fig.add_subplot(grid[0, :])
        ax.set_xlim(0, 100)
        ax.set_ylim(-9, 30)
        ax.axis("off")
        ax.set_title(text["flow"], fontsize=16, loc="left")
        xs = (8.0, 29.0, 52.0, 75.0, 94.0)
        flow_box(ax, (xs[0], 21.0), text["start"], "black")
        for k, question in enumerate(text["questions"]):
            flow_box(ax, (xs[k + 1], 21.0), question, "black", fontsize=13)
        flow_box(ax, (xs[4], 21.0), text["remove"], _VERDICT_COLOURS["removed"],
                 face=tuple(np.array(to_rgb(_VERDICT_COLOURS["removed"])) * 0.28 + 0.72),
                 fontsize=16)
        flow_arrow(ax, (xs[0] + 5.5, 21.0), (xs[1] - 9.5, 21.0))
        for k in range(1, 4):
            stop = xs[k + 1] - (9.5 if k < 3 else 4.5)
            flow_arrow(ax, (xs[k] + 9.5, 21.0), (stop, 21.0), text["yes"])
        for k, (outcome, colour) in enumerate(zip(text["outcomes"], ("g1", "g2", "g3"))):
            flow_arrow(ax, (xs[k + 1], 13.4), (xs[k + 1], 8.6), text["no"])
            # The box is tinted with the colour its pixels have in b and h.
            # 箱は、その画素が b と h で塗られる色を薄くして塗る。
            face = tuple(np.array(to_rgb(_VERDICT_COLOURS[colour])) * 0.28 + 0.72)
            flow_box(ax, (xs[k + 1], 4.0), outcome, _VERDICT_COLOURS[colour], face=face,
                     fontsize=13)
        ax.text(0.0, -6.5, text["halves"], ha="left", va="center", fontsize=13.5,
                linespacing=1.5)
        # b: the first half.
        # b：前半。
        ax = fig.add_subplot(grid[1, :])
        ax.imshow(np.ones(shape), cmap="gray", vmin=0, vmax=1)
        _pixel_panel(ax, shape, text["sub1"] + "\n" + text["func1"], grid_colour="0.4")
        ax.title.set_fontsize(16)
        paint(ax, verdicts[0])
        for k, name in enumerate(order):
            r, c = examples[name]
            ax.add_patch(Rectangle((c - 0.5, r - 0.5), 1.0, 1.0, fill=False, ec="black", lw=3.0))
            above = name in ("removed", "g2_notch")
            _label(ax, (c, r - 1.3 if above else r + 1.3), "cdefg"[k], ha="center",
                   va="bottom" if above else "top", fontsize=18)
        # c-g: the enlarged examples.
        # c〜g：拡大した例。
        for k, name in enumerate(order):
            ax = fig.add_subplot(grid[2, k])
            r, c = examples[name]
            window = padded[r:r + 3, c:c + 3]
            ax.imshow(np.ones((3, 3)), cmap="gray", vmin=0, vmax=1)
            title, label = text["examples"][name]
            _pixel_panel(ax, (3, 3), title, grid_colour="0.2")
            ax.title.set_fontsize(14)
            _pixels(ax, window, _MASK_GREY)
            colour = _VERDICT_COLOURS[expected[name]]
            ax.add_patch(Rectangle((0.5, 0.5), 1.0, 1.0, color=colour))
            ax.add_patch(Rectangle((0.5, 0.5), 1.0, 1.0, fill=False, ec="black", lw=4.0))
            ax.text(1.0, 1.0, "P", ha="center", va="center", fontsize=18, path_effects=_outline())
            message = label % values[name] if values[name] is not None else label
            ax.text(1.0, 2.75, message, ha="center", va="top", fontsize=13)
        # h: the second half.
        # h：後半。
        ax = fig.add_subplot(grid[4, :])
        ax.imshow(np.ones(shape), cmap="gray", vmin=0, vmax=1)
        _pixel_panel(ax, shape, text["sub2"] + "\n" + text["func2"], grid_colour="0.4")
        ax.title.set_fontsize(16)
        _pixel_boxes(ax, mask & ~states[1], _VERDICT_COLOURS["removed"], lw=1.2)
        paint(ax, verdicts[1])
        # i: the final result over the mask.
        # i：マスクの上に重ねた最終結果。
        ax = fig.add_subplot(grid[5, :])
        ax.imshow(np.ones(shape), cmap="gray", vmin=0, vmax=1)
        _pixel_panel(ax, shape, text["sub3"] % passes + "\n" + text["func3"], grid_colour="0.4")
        ax.title.set_fontsize(16)
        _pixels(ax, mask, _MASK_GREY)
        _pixels(ax, final, "black")
        _label(ax, (15.5, 0.8), text["middle"], ha="center", va="center", fontsize=14)
        _arrow(ax, (15.5, 1.4), (15.5, middle_row - 0.6))
        _label(ax, (27.5, 6.9), text["connected"], ha="center", va="center", fontsize=14)
        _arrow(ax, (27.5, 6.2), (27.0, middle_row + 0.6))
        _label(ax, (end[1] + 1.0, 1.6), text["end_kept"], ha="center", va="center", fontsize=14)
        _arrow(ax, (end[1] + 0.6, 2.3), (end[1], end[0] - 0.6))
        fig.suptitle(text["title"], fontsize=19, y=0.93)
        first, second = text["legend"][:2]
        _swatch_legend(fig, [list(zip(("fill",) * 4,
                                      [_VERDICT_COLOURS[k] for k in ("removed", "g1", "g2", "g3")],
                                      first)),
                             list(zip(("fill", "fill", "outline", "outline"),
                                      (_VERDICT_COLOURS["inside"], _MASK_GREY, "black",
                                       _VERDICT_COLOURS["removed"]), second)),
                             list(zip(("fill",), ("black",), text["legend"][2]))],
                       top=0.085, fontsize=14)
        fig.savefig(path, dpi=70, bbox_inches="tight", pad_inches=0.05)
        plt.close(fig)


_CREST_COLOUR = "#e07b00"
_HALF_COLOUR = "#1fa84f"
_REFERENCE_STYLE = (0, (5, 3))

_CENTERLINE_TEXT = {
    "en": dict(
        a="a  Skeleton track, reference line and centerline (W = %.1f px)\n"
          "reference line: _smooth_extrapolated → fx, fy; centerline: place_centerline",
        b="b  Section b: the point is placed at the half-maximum midpoint\n"
          "_refine: _climb_to_maximum → k; crossings' midpoint → offset",
        c="c  Section c: no half-maximum crossing on one side, so the section is not used\n"
          "_refine: resolved is False, so weight is 0",
        d="d  Lateral offset along the track (step 3 measures it, step 4 joins it)\n"
          "np.clip(_whittaker_first_order(offset, weight, lam), -reach, reach) → lateral",
        track="skeleton track", reference="reference line", centerline="centerline",
        section="sections b, c", neighbour="taller fiber nearby", fiber="this fiber",
        s="position across the fiber, along the normal (px)", height="height (nm)",
        ref_point="reference-line point (s = 0)", climb="climb to the first crest",
        crest="crest", base="base", half="half maximum", crossing="half-maximum crossings",
        midpoint="midpoint: the centerline point",
        missing="no crossing within\n1.5 W of the crest",
        taller="crest of the taller fiber:\nnot climbed to",
        window="within 1.5 W of the crest (_HALF_MAX_REACH_WIDTHS)",
        index="track point", offset="lateral offset (px)", measured="measured (step 3)",
        unused="section not used (interpolated)", joined="after Whittaker smoothing (step 4)",
        clip="± 0.75 W (reach: _CREST_REACH_WIDTHS)"),
    "ja": dict(
        a="a  スケルトントラック・基準線・中心線（W = %.1f px）\n"
          "基準線：_smooth_extrapolated → fx、fy　中心線：place_centerline",
        b="b  断面 b：点を半値の中点に置く\n"
          "_refine：_climb_to_maximum → k、交点の中点 → offset",
        c="c  断面 c：片側に半値の交点がないので、この断面は使わない\n"
          "_refine：resolved が偽になり、weight が 0",
        d="d  トラックに沿ったオフセット（手順 3 で測り、手順 4 でつなぐ）\n"
          "np.clip(_whittaker_first_order(offset, weight, lam), -reach, reach) → lateral",
        track="スケルトントラック", reference="基準線", centerline="中心線",
        section="断面 b・c", neighbour="近くの高い繊維", fiber="この繊維",
        s="繊維を横切る位置（法線方向、画素）", height="高さ（nm）",
        ref_point="基準線の点（s = 0）", climb="最初の頂点へ登る",
        crest="頂点", base="ふもと", half="半値", crossing="半値の交点",
        midpoint="中点：中心線の点",
        missing="頂点から 1.5 W 以内に\n交点がない",
        taller="高い繊維の頂点：\nここへは登らない",
        window="頂点から 1.5 W 以内（_HALF_MAX_REACH_WIDTHS）",
        index="トラックの点", offset="オフセット（画素）", measured="測った値（手順 3）",
        unused="使わない断面（補間する）", joined="Whittaker 平滑化の後（手順 4）",
        clip="± 0.75 W（reach：_CREST_REACH_WIDTHS）"),
}


def _centerline_scene():
    """
    A fiber with a taller one nearby, and a skeleton track pulled toward the taller one.
    近くに高い繊維がある繊維と、高い繊維の側へ引き寄せられたスケルトントラック。

    The track is the fiber's crest shifted toward the taller fiber where the two
    come close, as a skeleton is where the mask of the two widens on that side.
    トラックは、2 本が近づく所で繊維の頂の線を高い繊維の側へずらしたもの。2 本の
    マスクがその側に広がると、スケルトンはそのように動く。
    """
    from scipy.spatial import cKDTree

    shape = (64, 120)
    yy, xx = np.mgrid[0:shape[0], 0:shape[1]].astype(float)
    along = np.linspace(-5.0, 125.0, 2000)
    crest = 26.0 + 5.0 * np.sin(along / 120.0 * np.pi * 1.4)
    other = crest + 18.0 - 11.0 * np.exp(-((along - 60.0) / 22.0) ** 2)

    def ridge(cy, amplitude):
        d, _ = cKDTree(np.column_stack((along, cy))).query(
            np.column_stack((xx.ravel(), yy.ravel())))
        return amplitude * np.exp(-d.reshape(shape) ** 2 / (2 * 2.2 ** 2))

    rng = np.random.default_rng(1)
    height = ridge(crest, 2.0) + ridge(other, 2.8) + rng.normal(0.0, 0.04, shape)
    tx = along[(along >= 3.0) & (along <= 116.0)]
    ty = 26.0 + 5.0 * np.sin(tx / 120.0 * np.pi * 1.4) + 2.6 * np.exp(-((tx - 60.0) / 16.0) ** 2)
    px, py = np.round(tx).astype(int), np.round(ty).astype(int)
    keep = np.concatenate([[True], (np.diff(px) != 0) | (np.diff(py) != 0)])
    return height, px[keep], py[keep]


def _centerline_sections(height, x, y, width):
    """
    Repeat the cross-sections of `centerline._refine` for the default centerline.
    既定の中心線について `centerline._refine` の断面を繰り返す。

    Returns a dict of the per-point arrays the figure draws: the reference line
    and its normals, the samples ``s`` and sections, the crest index, base,
    half level, crossings, measured offset, whether each section was used, and
    the joined lateral offset.
    図が描く点ごとの配列の辞書を返す。基準線とその法線、標本 ``s`` と断面、頂上の
    添字、裾、半値、交点、測った横ずれ、各断面を使ったか、つないだ横ずれ。
    """
    from afm_nanofiber_analyzer import centerline as cl

    x = np.asarray(x, float)
    y = np.asarray(y, float)
    mean_step = max(float(np.hypot(np.diff(x), np.diff(y)).mean()), 1e-9)
    sigma = cl._FRAME_SIGMA_WIDTHS * width / mean_step
    fx, fy = cl._smooth_extrapolated(x, sigma), cl._smooth_extrapolated(y, sigma)
    tx, ty = np.gradient(fx), np.gradient(fy)
    norm = np.hypot(tx, ty)
    nx, ny = -ty / norm, tx / norm
    reach = cl._CREST_REACH_WIDTHS * width
    half_reach = cl._HALF_MAX_REACH_WIDTHS * width
    half_grid = np.arange(0.0, reach + half_reach + 1e-9, cl._WIDTH_STEP_PX)
    s = np.concatenate((-half_grid[:0:-1], half_grid))
    prof = cl._bilinear(height, fy[:, None] + ny[:, None] * s[None, :],
                        fx[:, None] + nx[:, None] * s[None, :])
    n, ns = prof.shape
    rows = np.arange(n)
    col = np.arange(ns)[None, :]
    k = cl._climb_to_maximum(prof, int(np.argmin(np.abs(s))), True)
    peak = prof[rows, k]
    within_reach = np.abs(s[k]) < reach - 0.5 * cl._WIDTH_STEP_PX
    window = np.abs(s[None, :] - s[k][:, None]) <= half_reach
    left = window & (col < k[:, None])
    right = window & (col > k[:, None])
    left_min = np.where(left, prof, np.inf).min(1)
    right_min = np.where(right, prof, np.inf).min(1)
    base = np.minimum(np.where(np.isfinite(left_min), left_min, peak),
                      np.where(np.isfinite(right_min), right_min, peak))
    level = base + 0.5 * (peak - base)
    xl, xr, ok = cl._level_crossings(prof, s, left, right, level)
    below = prof < level[:, None]
    has_left = (left & below).any(1)
    has_right = (right & below).any(1)
    resolved = within_reach & ok & (peak > base)
    offset = np.where(resolved, 0.5 * (xl + xr), s[k])
    resolved &= (xl <= 0.0) & (xr >= 0.0) & ((xr - xl) <= cl._MAX_SECTION_WIDTHS * width)
    amplitude = peak - base
    typical = float(np.median(amplitude[resolved]))
    used = resolved & (amplitude >= cl._MIN_CREST_AMPLITUDE_FRAC * typical)
    lam = (cl._OFFSET_SMOOTH_WIDTHS * width / mean_step) ** 2
    lateral = np.clip(cl._whittaker_first_order(offset, used.astype(float), lam), -reach, reach)
    return dict(fx=fx, fy=fy, nx=nx, ny=ny, s=s, prof=prof, k=k, peak=peak, base=base,
                level=level, xl=xl, xr=xr, has_left=has_left, has_right=has_right,
                offset=offset, used=used, lateral=lateral,
                reach=reach, half_reach=half_reach)


def _draw_centerline(path, lang):
    """
    Draw how `centerline.place_centerline` places the default centerline.
    `centerline.place_centerline` が既定の中心線を置く様子を描く。

    Notes
    -----
    The centerline drawn is the one `place_centerline` returns; the sections,
    crossings and offsets are repeated by `_centerline_sections`, which must
    give the same centerline, and the figure fails to build when it does not,
    or when section b is no longer used and section c no longer left out for
    a half-maximum run wider than 1.5 W.
    描く中心線は `place_centerline` が返すもの。断面・交点・横ずれは
    `_centerline_sections` で繰り返し、それが同じ中心線を与えなければ図は作れない。
    断面 b が使われなくなったとき、断面 c が 1.5 W より広い半値の区間のために
    外されなくなったときも図は作れない。
    """
    from afm_nanofiber_analyzer import centerline as cl

    text = _CENTERLINE_TEXT[lang]
    height, x, y = _centerline_scene()
    placed = cl.place_centerline(height, x, y)
    width = placed.width_px
    sec = _centerline_sections(height, x, y, width)
    line_x = sec["fx"] + sec["nx"] * sec["lateral"]
    line_y = sec["fy"] + sec["ny"] * sec["lateral"]
    if not (np.allclose(line_x, placed.x) and np.allclose(line_y, placed.y)
            and np.array_equal(sec["used"], placed.reliable)):
        raise RuntimeError("_centerline_sections no longer repeats place_centerline")
    ib = int(np.argmin(np.abs(x - 47)))
    ic = int(np.argmin(np.abs(x - 58)))
    s = sec["s"]
    # Section c is left out because its half-maximum crossing on the taller
    # fiber's side is missing within 1.5 W of the crest.
    # 断面 c は、頂上から 1.5 W 以内で高い繊維の側の半値の交点がないために外される。
    if not (sec["used"][ib] and not sec["used"][ic]
            and sec["has_left"][ic] and not sec["has_right"][ic]):
        raise RuntimeError("sections b and c no longer show what the caption says")
    # Section b climbs from the reference point to a crest that is lower than
    # the taller fiber's, which the section also reaches.
    # 断面 b は基準点から頂上へ登り、その頂上は断面が届く高い繊維の頂上より低い。
    if not sec["prof"][ib].max() > sec["peak"][ib] + 0.3:
        raise RuntimeError("section b no longer reaches the taller fiber")

    with plt.rc_context(_font_context(lang)):
        fig = plt.figure(figsize=(19.0, 15.0))
        grid = fig.add_gridspec(3, 2, height_ratios=(1.1, 1.0, 0.85), hspace=0.32, wspace=0.16,
                                right=0.78)

        ax = fig.add_subplot(grid[0, :])
        ax.imshow(height, cmap="gray", interpolation="nearest", alpha=0.75)
        _pixels(ax, np.isin(np.arange(height.size).reshape(height.shape),
                            np.ravel_multi_index((y, x), height.shape)), _SKEL_COLOUR, alpha=0.9)
        ax.plot(sec["fx"], sec["fy"], color="black", lw=1.6, ls=_REFERENCE_STYLE)
        ax.plot(placed.x, placed.y, color=_CENTERLINE_COLOUR, lw=2.6)
        for i, key in ((ib, "b"), (ic, "c")):
            ends = np.array([s[0], s[-1]])
            ax.plot(sec["fx"][i] + sec["nx"][i] * ends, sec["fy"][i] + sec["ny"][i] * ends,
                    color=_ROW_COLOUR, lw=2.6)
            _label(ax, (sec["fx"][i] + sec["nx"][i] * s[0], sec["fy"][i] + sec["ny"][i] * s[0] - 0.8),
                   key, ha="center", va="bottom", fontsize=15)
        _label(ax, (100, 17), text["fiber"], fontsize=13)
        _label(ax, (100, 47), text["neighbour"], fontsize=13)
        ax.set_xticks([])
        ax.set_yticks([])
        ax.set_ylim(56.5, 9.5)
        ax.set_title(text["a"] % width, fontsize=14, loc="left")
        ax.legend([plt.Rectangle((0, 0), 1, 1, color=_SKEL_COLOUR),
                   plt.Line2D([], [], color="black", lw=1.6, ls=_REFERENCE_STYLE),
                   plt.Line2D([], [], color=_CENTERLINE_COLOUR, lw=2.6),
                   plt.Line2D([], [], color=_ROW_COLOUR, lw=2.6)],
                  [text["track"], text["reference"], text["centerline"], text["section"]],
                  loc="upper left", fontsize=12, framealpha=0.95, bbox_to_anchor=(1.01, 1.0))

        def section(ax, i, title, used):
            prof = sec["prof"][i]
            k = sec["k"][i]
            ax.plot(s, prof, color="black", lw=2.0)
            ax.axvspan(s[k] - sec["half_reach"], s[k] + sec["half_reach"], color="0.92", lw=0,
                       label=text["window"])
            ax.axvline(0.0, color="black", lw=1.4, ls=_REFERENCE_STYLE, label=text["ref_point"])
            ax.annotate("", xy=(s[k], sec["peak"][i]), xytext=(0.0, prof[np.argmin(np.abs(s))]),
                        arrowprops=dict(arrowstyle="-|>", color=_CREST_COLOUR, lw=2.4,
                                        mutation_scale=18))
            ax.plot(s[k], sec["peak"][i], "o", ms=11, color=_CREST_COLOUR, label=text["crest"])
            ax.plot([], [], color=_CREST_COLOUR, lw=2.4, label=text["climb"])
            ax.axhline(sec["base"][i], color="0.45", lw=1.4, label=text["base"])
            ax.axhline(sec["level"][i], color=_HALF_COLOUR, lw=1.8, ls="--", label=text["half"])
            found = [v for v, has in ((sec["xl"][i], sec["has_left"][i]),
                                      (sec["xr"][i], sec["has_right"][i])) if has]
            ax.plot(found, [sec["level"][i]] * len(found), "o", ms=9,
                    mfc="white", mec=_HALF_COLOUR, mew=2.4, label=text["crossing"])
            if used:
                mid = 0.5 * (sec["xl"][i] + sec["xr"][i])
                ax.plot(mid, sec["level"][i], "D", ms=12, color=_CENTERLINE_COLOUR,
                        label=text["midpoint"])
                far = int(np.argmax(sec["prof"][i]))
                _label(ax, (s[far] - 0.8, prof[far]), text["taller"], ha="right",
                       va="center", fontsize=12)
            else:
                edge = s[k] + sec["half_reach"]
                ax.annotate("", xy=(edge, sec["level"][i]), xytext=(s[k], sec["level"][i]),
                            arrowprops=dict(arrowstyle="-|>", color=_REMOVE_COLOUR, lw=2.2,
                                            mutation_scale=16))
                _label(ax, (edge - 0.2, sec["level"][i] - 0.12), text["missing"],
                       colour=_REMOVE_COLOUR, ha="right", va="top", fontsize=12)
            ax.set_xlim(s[0], s[-1])
            ax.set_xlabel(text["s"], fontsize=12)
            ax.set_ylabel(text["height"], fontsize=12)
            ax.set_title(title, fontsize=13, loc="left")

        ax = fig.add_subplot(grid[1, 0])
        section(ax, ib, text["b"], True)
        handles, labels = ax.get_legend_handles_labels()
        ax = fig.add_subplot(grid[1, 1])
        section(ax, ic, text["c"], False)
        ax.legend(handles, labels, fontsize=11.5, loc="upper left", framealpha=0.95,
                  bbox_to_anchor=(1.02, 1.0))

        ax = fig.add_subplot(grid[2, :])
        idx = np.arange(x.size)
        used = sec["used"]
        for start, stop in _runs(~used):
            ax.axvspan(start - 0.5, stop - 0.5, color="0.88", lw=0)
        ax.axhspan(-sec["reach"], sec["reach"], color=_CENTERLINE_COLOUR, alpha=0.06, lw=0)
        ax.axhline(sec["reach"], color="0.5", lw=1.0, ls=":")
        ax.axhline(-sec["reach"], color="0.5", lw=1.0, ls=":")
        ax.plot(idx[used], sec["offset"][used], "o", ms=4.5, color="black", label=text["measured"])
        ax.plot(sec["lateral"], color=_CENTERLINE_COLOUR, lw=2.6, label=text["joined"])
        ax.axvspan(0, 0, color="0.88", label=text["unused"])
        for i, key in ((ib, "b"), (ic, "c")):
            ax.axvline(i, color=_ROW_COLOUR, lw=2.4)
            _label(ax, (i, sec["reach"] * 1.05), key, ha="center", va="bottom", fontsize=14)
        ax.text(x.size - 1, sec["reach"], text["clip"], ha="right", va="bottom", fontsize=11,
                color="0.35")
        ax.set_xlim(-0.5, x.size - 0.5)
        ax.set_ylim(-sec["reach"] * 1.15, sec["reach"] * 1.45)
        ax.set_xlabel(text["index"], fontsize=12)
        ax.set_ylabel(text["offset"], fontsize=12)
        ax.legend(fontsize=11, loc="lower left", framealpha=0.92, ncol=3)
        ax.set_title(text["d"], fontsize=13, loc="left")
        fig.savefig(path, dpi=70, bbox_inches="tight", pad_inches=0.08)
        plt.close(fig)


_BODY_COLOUR = "#1fa84f"

_HOOK_APEX_TEXT = {
    "en": dict(
        title="How prune_terminal_hooks finds the apex of a hook and how far it trims (§3.6)",
        a="a  The path walked from the endpoint\n(the tip of the previous figure, enlarged)\n_walk_from_endpoint → path",
        b="b  Interior angle at each step j\nangle (from cos_apex) → apex",
        c="c  Height of each pixel on the path\ncalibrated_image[path[i]] < threshold → run",
        endpoint="endpoint (step 0)",
        apex="apex (step %d)",
        angle="interior angle\n%.0f° < %.0f°",
        to_body="to step %d\n(%d steps on)",
        body="body pixels\n(steps %d–%d)",
        j_axis="step j from the endpoint", angle_axis="interior angle (degrees)",
        limit="limit %.0f°: max_apex_angle_deg",
        deepest="apex: the deepest step\nbelow the limit (j = %d)",
        step_axis="step from the endpoint", height_axis="height after background correction (nm)",
        median="body height (median) %.1f nm",
        threshold="trimming limit %.1f nm\n(%.1f × body height)",
        stop="first pixel above the limit:\ntrimming stops (steps %d–%d removed)",
        legend="grey: height   blue: skeleton   magenta box: removed   "
               "green box: body pixels   black box: apex",
        code="Names in prune_terminal_hooks:  steps on to the body arm: _HOOK_DIRECTION_WINDOW   "
             "body pixels: body_px (_HOOK_BODY_WINDOW of them)\n"
             "angle limit: max_apex_angle_deg   body height: body_median   "
             "trimming limit: threshold = max_height_ratio × body_median"),
    "ja": dict(
        title="prune_terminal_hooks がフックの折り返し点を見つけ、どこまで切るかを決める（§3.6）",
        a="a  端点からたどった道\n（前の図の先端を拡大）\n_walk_from_endpoint → path",
        b="b  各歩 j での内角\nangle（cos_apex から）→ apex",
        c="c  道の各画素の高さ\ncalibrated_image[path[i]] < threshold → run",
        endpoint="端点（0 歩目）",
        apex="折り返し点（%d 歩目）",
        angle="内角\n%.0f° < %.0f°",
        to_body="%d 歩目へ\n（%d 歩先）",
        body="本体の画素\n（%d〜%d 歩目）",
        j_axis="端点からの歩数 j", angle_axis="内角（度）",
        limit="上限 %.0f°：max_apex_angle_deg",
        deepest="折り返し点：上限より小さい\nうちいちばん奥（j = %d）",
        step_axis="端点からの歩数", height_axis="背景補正後の高さ (nm)",
        median="本体の高さ（中央値）%.1f nm",
        threshold="切る高さの上限 %.1f nm\n（本体の高さの %.1f 倍）",
        stop="上限を超える最初の画素で\n切るのを止める（%d〜%d 歩目を除去）",
        legend="灰色：高さ　青：スケルトン　マゼンタの枠：取り除いた画素　"
               "緑の枠：本体の画素　黒の枠：折り返し点",
        code="prune_terminal_hooks の中の名前：　本体側の腕の歩数：_HOOK_DIRECTION_WINDOW　"
             "本体の画素：body_px（_HOOK_BODY_WINDOW 個）\n"
             "内角の上限：max_apex_angle_deg　本体の高さ：body_median　"
             "切る高さの上限：threshold ＝ max_height_ratio × body_median"),
}


def _draw_hook_apex(path, lang):
    """
    Draw the steps of `prune_terminal_hooks` on the hook of `_hook_scene`.
    `_hook_scene` のフックに対する `prune_terminal_hooks` の手順を描く。

    Notes
    -----
    The walk, the interior angles, the apex, the body median and the trimmed
    run are recomputed with the function's own helper and constants, and the
    figure is refused when the trimmed pixels differ from those the real
    function removes.
    道、内角、折り返し点、本体の中央値、切る範囲は、関数自身の補助関数と定数で
    計算し直す。取り除く画素が実際の関数のものと違えば、図は作らない。
    """
    from matplotlib.patches import Arc, Rectangle

    from afm_nanofiber_analyzer import skeletonizer as skl
    text = _HOOK_APEX_TEXT[lang]
    height, _mask, skel = _hook_scene()
    trimmed = prune_terminal_hooks(skel.copy(), height)
    window = skl._HOOK_DIRECTION_WINDOW
    body_window = skl._HOOK_BODY_WINDOW
    limit = skl.DEFAULT_HOOK_APEX_ANGLE_DEG
    ratio = skl.DEFAULT_HOOK_HEIGHT_RATIO
    ends = [tuple(int(v) for v in p) for p in np.argwhere(imp_tools.endPoints(skel) > 0)]
    inner = [p for p in ends if min(p[0], p[1], skel.shape[0] - 1 - p[0],
                                    skel.shape[1] - 1 - p[1]) >= 2]
    if len(inner) != 1:
        raise RuntimeError("the hook figure expects one endpoint away from the image edge")
    cap = skl.DEFAULT_HOOK_LENGTH + window + body_window
    walk = skl._walk_from_endpoint(skel, inner[0][0], inner[0][1], cap)
    py = np.array([p[0] for p in walk], dtype=float)
    px = np.array([p[1] for p in walk], dtype=float)
    steps, angles = [], []
    for j in range(1, min(skl.DEFAULT_HOOK_LENGTH, len(walk) - window - 1) + 1):
        body = np.array([py[j + window] - py[j], px[j + window] - px[j]])
        back = np.array([py[0] - py[j], px[0] - px[j]])
        cos = body @ back / (np.hypot(*body) * np.hypot(*back))
        steps.append(j)
        angles.append(float(np.degrees(np.arccos(np.clip(cos, -1.0, 1.0)))))
    below = [j for j, a in zip(steps, angles) if a < limit]
    apex = max(below)
    body_px = walk[apex + 1: apex + 1 + body_window]
    body_median = float(np.median([height[p] for p in body_px]))
    threshold = ratio * body_median
    heights = np.array([height[p] for p in walk])
    run = 0
    while run < apex and heights[run] < threshold:
        run += 1
    removed = {tuple(int(v) for v in p) for p in np.argwhere((skel > 0) & (trimmed == 0))}
    # The labels say: some steps before the apex are above the limit, the
    # apex is the deepest step below it, and trimming stops before the apex.
    # 図の文：折り返し点より手前に上限以上の歩があり、折り返し点は上限より小さい
    # うちいちばん奥で、切るのは折り返し点の手前で止まる。
    if not (removed == set(walk[:run]) and 0 < run < apex
            and any(a >= limit for a in angles) and heights[run] >= threshold):
        raise RuntimeError("the hook-apex figure no longer matches prune_terminal_hooks")
    apex_angle = angles[steps.index(apex)]

    r0, r1, c0, c1 = 6, 26, 20, 46
    crop = (slice(r0, r1), slice(c0, c1))
    shape = (r1 - r0, c1 - c0)

    def local(p):
        return p[1] - c0, p[0] - r0

    with plt.rc_context(_font_context(lang)):
        fig = plt.figure(figsize=(20.0, 7.0))
        grid = fig.add_gridspec(1, 3, width_ratios=(1.35, 1.0, 1.1), wspace=0.25)
        ax = fig.add_subplot(grid[0])
        ax.imshow(height[crop], cmap="gray", vmin=0.0, vmax=2.4)
        _pixel_panel(ax, shape, text["a"], grid_colour="0.4")
        _pixels(ax, skel[crop], _SKEL_COLOUR)
        _pixel_boxes(ax, ((skel > 0) & (trimmed == 0))[crop], _CUT_COLOUR, lw=2.5)
        for p in body_px:
            x, y = local(p)
            ax.add_patch(Rectangle((x - 0.5, y - 0.5), 1.0, 1.0, fill=False,
                                   ec=_BODY_COLOUR, lw=2.5))
        ax_x, ax_y = local(walk[apex])
        ax.add_patch(Rectangle((ax_x - 0.5, ax_y - 0.5), 1.0, 1.0, fill=False, ec="black", lw=3.5))
        target = walk[apex + window]
        _arrow(ax, (ax_x, ax_y), local(target))
        _arrow(ax, (ax_x, ax_y), local(walk[0]))
        t_body = np.degrees(np.arctan2(target[0] - walk[apex][0], target[1] - walk[apex][1]))
        t_end = np.degrees(np.arctan2(walk[0][0] - walk[apex][0], walk[0][1] - walk[apex][1]))
        t1, t2 = (t_body, t_end) if (t_end - t_body) % 360 < 180 else (t_end, t_body)
        ax.add_patch(Arc((ax_x, ax_y), 5.0, 5.0, theta1=t1, theta2=t2, color="black", lw=2.0,
                         zorder=7))
        ex, ey = local(walk[0])
        _label(ax, (ex + 1.0, ey), text["endpoint"])
        _label(ax, (ax_x + 0.8, ax_y + 1.0), text["apex"] % apex, va="top")
        _label(ax, (ax_x - 2.0, ax_y - 4.2), text["angle"] % (apex_angle, limit), ha="center",
               va="bottom")
        tx, ty = local(target)
        _label(ax, (tx, ty - 1.0), text["to_body"] % (apex + window, window), ha="center",
               va="bottom")
        first_x, _fy = local(body_px[0])
        last_x, _ly = local(body_px[-1])
        _label(ax, ((first_x + last_x) / 2.0, ty + 1.0),
               text["body"] % (apex + 1, apex + len(body_px)), colour=_BODY_COLOUR,
               ha="center", va="top")

        ax = fig.add_subplot(grid[1])
        ax.plot(steps, angles, "o-", color="black", lw=1.6, ms=6)
        ax.axhline(limit, color="0.4", ls="--", lw=1.4)
        ax.text(steps[0], limit - 2.0, text["limit"] % limit, color="0.3", fontsize=12, va="top")
        ax.plot([apex], [apex_angle], "s", ms=14, mfc="none", mec="black", mew=2.5)
        ax.annotate(text["deepest"] % apex, xy=(apex, apex_angle),
                    xytext=(apex + 0.3, apex_angle + 52.0), ha="right", fontsize=12,
                    arrowprops=dict(arrowstyle="-|>", color="black", lw=1.4))
        ax.set_xlabel(text["j_axis"], fontsize=12)
        ax.set_ylabel(text["angle_axis"], fontsize=12)
        ax.set_xticks(steps)
        ax.set_title(text["b"], fontsize=13, loc="left")

        ax = fig.add_subplot(grid[2])
        idx = np.arange(len(walk))
        ax.axvspan(apex + 0.5, apex + len(body_px) + 0.5, color=_BODY_COLOUR, alpha=0.15, lw=0)
        kept_idx = idx[run:]
        ax.plot(kept_idx, heights[run:], "o", color=_SKEL_COLOUR, ms=6)
        ax.plot(idx[:run], heights[:run], "o", color=_CUT_COLOUR, ms=7)
        ax.plot([apex], [heights[apex]], "s", ms=14, mfc="none", mec="black", mew=2.5)
        ax.axhline(body_median, color=_BODY_COLOUR, lw=1.8)
        ax.axhline(threshold, color="black", ls="--", lw=1.4)
        ax.text(len(walk) - 0.5, body_median - 0.06, text["median"] % body_median,
                color=_BODY_COLOUR, fontsize=12, ha="right", va="top")
        ax.text(len(walk) - 0.5, threshold - 0.06, text["threshold"] % (threshold, ratio),
                fontsize=12, ha="right", va="top")
        ax.annotate(text["stop"] % (0, run - 1), xy=(run, heights[run]),
                    xytext=(run - 9.5, heights[run] + 0.45), fontsize=12,
                    arrowprops=dict(arrowstyle="-|>", color="black", lw=1.4))
        ax.set_xlabel(text["step_axis"], fontsize=12)
        ax.set_ylabel(text["height_axis"], fontsize=12)
        ax.set_ylim(0.0, body_median * 1.35)
        ax.set_title(text["c"], fontsize=13, loc="left")

        fig.suptitle(text["title"], fontsize=15, y=1.04)
        fig.text(0.5, 0.0, text["legend"], ha="center", va="top", fontsize=12)
        fig.text(0.5, -0.05, text["code"], ha="center", va="top", fontsize=12,
                 linespacing=1.5)
        fig.savefig(path, dpi=80, bbox_inches="tight", pad_inches=0.05)
        plt.close(fig)


_TRACK_PREP_TEXT = {
    "en": dict(
        title="Preparing traceable lines (§4.1), on the bundled scan %s",
        a="a  remove_bp: erase the 3×3 square\naround each branch point",
        b="b  remove_Lcorner: remove the corner\npixel of an L",
        c="c  tracking: walk each component\nfrom one endpoint to the other",
        bp="branch point",
        erased="erased (%d px)",
        small="piece of %d px < min_area = %d\n→ dropped",
        corner="L corner: neighbours\nonly up and left\n→ removed",
        edge="image edge",
        start="start", end="end",
        zoom="area of a and b",
        legend="grey: height after background correction   blue: skeleton   "
               "magenta box: erased around a branch point   orange box: small piece dropped\n"
               "green box: L corner   black box: branch point   "
               "numbers in c: pixels walked from the start "
               "(pieces running out of c are not marked)"),
    "ja": dict(
        title="たどれる線を用意する（§4.1）：同梱スキャン %s",
        a="a  remove_bp：各分岐点のまわりの\n3×3 の正方形を消す",
        b="b  remove_Lcorner：L 字の角の画素を\n取り除く",
        c="c  tracking：かたまりごとに、一方の\n端点からもう一方までたどる",
        bp="分岐点",
        erased="消した画素（%d 画素）",
        small="%d 画素 < min_area = %d の\n切れ端 → 捨てる",
        corner="L 字の角：隣の画素が\n上と左にだけある\n→ 取り除く",
        edge="画像の端",
        start="始点", end="終点",
        zoom="a・b の範囲",
        legend="灰色：背景補正後の高さ　青：スケルトン　マゼンタの枠：分岐点のまわりで消した画素　"
               "オレンジの枠：捨てた小さな切れ端\n緑の枠：L 字の角　黒の枠：分岐点　"
               "c の数字：始点からたどった画素の数（c の範囲からはみ出すかたまりには印を付けない）"),
}


def _draw_track_preparation(path, lang):
    """
    Draw the three steps of §4.1 on the part of a bundled scan where they all act.
    §4.1 の 3 つの処理を、どれもが働く同梱スキャンの一部で描く。

    Notes
    -----
    The bundled NDTOC scan is analyzed with the defaults; the figure looks for
    an L corner that `imp_tools.remove_Lcorner` removes next to a branch point
    and a piece `imp_tools.remove_bp` drops for its size, and is refused when
    there is none. The tracks are the real `imp_tools.tracking` output on each
    component's bounding box, as `KinkDetector.__call__` calls it.
    同梱の NDTOC スキャンを既定の設定で解析する。分岐点のそばで
    `imp_tools.remove_Lcorner` が取り除く L 字の角と、`imp_tools.remove_bp` が
    大きさで捨てる切れ端を探し、無ければ図は作らない。トラックは、
    `KinkDetector.__call__` と同じく、各かたまりの外接矩形に実際の
    `imp_tools.tracking` をかけたものである。
    """
    from matplotlib.patches import Rectangle

    from afm_nanofiber_analyzer.blosc2_io import load_bundle
    text = _TRACK_PREP_TEXT[lang]
    bundle_path, input_path, _fibers = _bundled_scan("NDTOC")
    bundle = load_bundle(bundle_path)
    skel = (np.asarray(bundle["skeletonized"]) > 0).astype(np.uint8)
    calibrated = np.asarray(bundle["calibrated"], dtype=float)
    rows, cols = skel.shape
    bp = imp_tools.branchedPoints(skel) > 0
    no_bp_all = imp_tools.remove_bp(skel, min_area=0)
    no_bp = imp_tools.remove_bp(skel)
    no_corner = imp_tools.remove_Lcorner(no_bp)
    erased = (skel > 0) & (no_bp_all == 0)
    small = (no_bp_all > 0) & (no_bp == 0)
    corners = (no_bp > 0) & (no_corner == 0)

    zoom = None
    for r, c in np.argwhere(corners):
        z = (max(r - 17, 0), min(r + 10, rows), max(c - 22, 0), min(c + 15, cols))
        win = (slice(z[0], z[1]), slice(z[2], z[3]))
        if bp[win].sum() == 1 and small[win].any():
            zoom = z
            break
    if zoom is None:
        raise RuntimeError("no L corner beside a branch point and a dropped piece was found")
    zwin = (slice(zoom[0], zoom[1]), slice(zoom[2], zoom[3]))

    n_cc, labels, stats, _centroids = cv2.connectedComponentsWithStats(no_corner)
    near = sorted(set(np.unique(labels[zwin])) - {0})
    lo_r = min(stats[k, cv2.CC_STAT_TOP] for k in near)
    hi_r = max(stats[k, cv2.CC_STAT_TOP] + stats[k, cv2.CC_STAT_HEIGHT] for k in near)
    lo_c = min(stats[k, cv2.CC_STAT_LEFT] for k in near)
    hi_c = max(stats[k, cv2.CC_STAT_LEFT] + stats[k, cv2.CC_STAT_WIDTH] for k in near)
    big = (max(lo_r - 3, 0), min(hi_r + 3, rows), max(lo_c - 3, 0), min(hi_c + 3, cols))
    bwin = (slice(big[0], big[1]), slice(big[2], big[3]))
    tracks = []
    for k in near:
        x, y, w, h, _area = stats[k]
        ty, tx = imp_tools.tracking((labels[y:y + h, x:x + w] == k).astype(np.uint8))[::-1]
        ends = np.argwhere(imp_tools.endPoints((labels == k).astype(np.uint8)) > 0)
        start = (int(ty[0]) + y, int(tx[0]) + x)
        # The text says the walk starts at the endpoint met first reading the
        # image row by row from the top left.
        # 本文：たどり始めるのは、画像を左上から行ごとに読んで先に来る端点である。
        if len(ends) != 2 or start != tuple(int(v) for v in ends[0]):
            raise RuntimeError("tracking no longer starts at the first endpoint in raster order")
        tracks.append((np.asarray(ty) + y, np.asarray(tx) + x))
    import inspect
    min_area = inspect.signature(imp_tools.remove_bp).parameters["min_area"].default
    n_small = int(small[zwin].sum())
    if not 0 < n_small < min_area:
        raise RuntimeError("the dropped piece no longer matches its label")
    n_erased = int(erased[zwin].sum())

    def show(ax, window, title):
        r0, c0 = window[0].start, window[1].start
        part = calibrated[window]
        lo, hi = np.percentile(calibrated[bwin], (1, 99.5))
        ax.imshow(part, cmap="gray", vmin=lo, vmax=hi)
        _pixel_panel(ax, part.shape, title, grid_colour="0.4")
        if window[1].stop == cols:
            ax.axvline(part.shape[1] - 0.5, color="black", lw=3.0)
        return r0, c0

    with plt.rc_context(_font_context(lang)):
        fig = plt.figure(figsize=(17.0, 13.0))
        grid = fig.add_gridspec(2, 2, width_ratios=(1.0, 1.25), hspace=0.18, wspace=0.08)

        ax = fig.add_subplot(grid[0, 0])
        r0, c0 = show(ax, zwin, text["a"])
        _pixels(ax, skel[zwin], _SKEL_COLOUR)
        _pixel_boxes(ax, erased[zwin], _CUT_COLOUR, lw=2.5)
        _pixel_boxes(ax, small[zwin], _LOW_BP_COLOUR, lw=2.5)
        for r, c in np.argwhere(bp[zwin]):
            ax.add_patch(Rectangle((c - 1.5, r - 1.5), 3.0, 3.0, fill=False, ec="black",
                                   lw=1.6, ls="--"))
            ax.add_patch(Rectangle((c - 0.5, r - 0.5), 1.0, 1.0, fill=False, ec="black", lw=3.5))
            _label(ax, (c - 2.0, r - 2.2), text["bp"], ha="right", va="bottom")
            _label(ax, (c - 2.0, r + 1.0), text["erased"] % n_erased, colour=_CUT_COLOUR,
                   ha="right", va="top")
        sr, sc = np.argwhere(small[zwin]).mean(axis=0)
        _label(ax, (sc - 1.0, sr + 2.5), text["small"] % (n_small, min_area), colour="black",
               ha="center", va="top")
        _label(ax, (zwin[1].stop - c0 - 1.0, 1.0), text["edge"], ha="right", va="top")

        ax = fig.add_subplot(grid[1, 0])
        show(ax, zwin, text["b"])
        _pixels(ax, no_bp[zwin], _SKEL_COLOUR)
        _pixel_boxes(ax, corners[zwin], _BODY_COLOUR, lw=3.5)
        cr, cc = np.argwhere(corners[zwin])[0]
        _label(ax, (cc + 1.5, cr + 2.0), text["corner"], va="top")

        ax = fig.add_subplot(grid[:, 1])
        r0, c0 = show(ax, bwin, text["c"])
        _pixels(ax, no_corner[bwin], _SKEL_COLOUR)
        ax.add_patch(Rectangle((zwin[1].start - c0 - 0.5, zwin[0].start - r0 - 0.5),
                               zwin[1].stop - zwin[1].start, zwin[0].stop - zwin[0].start,
                               fill=False, ec="black", lw=1.8, ls="--"))
        _label(ax, (zwin[1].start - c0 - 1.0, zwin[0].start - r0 - 1.0), text["zoom"],
               ha="right", va="bottom")
        for ty, tx in tracks:
            ax.plot(tx[0] - c0, ty[0] - r0, "o", ms=13, mfc="black", mec="white", mew=2.0,
                    zorder=9)
            ax.plot(tx[-1] - c0, ty[-1] - r0, "s", ms=13, mfc="white", mec="black", mew=2.5,
                    zorder=9)
            _label(ax, (tx[0] - c0 + 1.5, ty[0] - r0), text["start"], fontsize=13)
            _label(ax, (tx[-1] - c0 - 1.5, ty[-1] - r0), text["end"], ha="right", fontsize=13)
            for i in range(10, len(tx) - 5, 10):
                _label(ax, (tx[i] - c0 - 1.2, ty[i] - r0), str(i), ha="right", fontsize=11)
        fig.suptitle(text["title"] % os.path.basename(input_path), fontsize=15)
        fig.text(0.5, 0.07, text["legend"], ha="center", va="top", fontsize=12)
        fig.savefig(path, dpi=80, bbox_inches="tight", pad_inches=0.05)
        plt.close(fig)


def main() -> None:
    os.makedirs(OUT_DIR, exist_ok=True)
    notes = {
        "en": dict(
            oblique="blue line: image edge   green: mask edge (half maximum)   red: skeleton",
            oblique_titles=["plain (not padded)", "padded"],
            along="solid blue: image edge   dashed blue: image edge inside the padded image   "
                  "green: mask edge   red: skeleton"),
        "ja": dict(
            oblique="青線：画像の端　緑：マスクの縁（半値）　赤：スケルトン",
            oblique_titles=["拡張せずに細線化（plain）", "拡張して細線化（padded）"],
            along="青の実線：画像の端　青の破線：拡張した画像の中での元の画像の端　"
                  "緑：マスクの縁　赤：スケルトン"),
    }

    # A fiber crossing the whole image at an angle, leaving through the top and
    # the bottom edge: unpadded thinning bends both ends of the line toward a
    # corner of the cut.
    # 画像全体を斜めに横切り、上端と下端から外へ出る繊維。拡張せずに細線化すると、
    # 線の両端が切り口の角へ曲がる。
    shape = (48, 48)
    height = _ridge(shape, (-20, 4), (68, 40), sigma=3.4)
    mask = height > RIDGE_HEIGHT_NM / 2
    plain, padded = _plain_and_padded(mask)
    for suffix, lang in (("", "en"), (".ja", "ja")):
        _draw(height, mask, [plain, padded], notes[lang]["oblique_titles"],
              (0, 48), (0, 48), os.path.join(OUT_DIR, "thin_border_oblique%s.png" % suffix),
              notes[lang]["oblique"], lang)

    # A narrow fiber lying along the top edge beside one crossing it: padding
    # pushes the first one's line out of the image, so step 3 returns only that
    # component to the plain result, while the crossing fiber keeps the padded one.
    # 上端に沿って横たわる細い繊維と、上端を横切る繊維。拡張すると前者の線は画像の
    # 外へ出るので、手順 3 はその成分だけを plain に戻し、横切る繊維は padded の
    # 結果を保つ。
    height = np.maximum(_ridge(shape, (1, 4), (1, 22), sigma=1.3),
                        _ridge(shape, (-20, 26), (60, 50), sigma=3.4))
    mask = height > RIDGE_HEIGHT_NM / 2
    for suffix, lang in (("", "en"), (".ja", "ja")):
        _draw_padding(height, mask, (0, 14), (0, 48),
                      os.path.join(OUT_DIR, "thin_border_along_edge%s.png" % suffix),
                      notes[lang]["along"], lang)
        _draw_hook(os.path.join(OUT_DIR, "terminal_hook%s.png" % suffix), lang)

    # The thinning example of §3.2 and the skeleton cleanup passes of
    # §3.3-§3.8, each on a synthetic image run through the real code.
    # §3.2 の細線化の例と §3.3〜§3.8 の細線化の掃除の処理を、それぞれ実際のコードに
    # 通した合成画像で示す。
    for suffix, lang in (("", "en"), (".ja", "ja")):
        for name, draw in (("thin_neighbours", _draw_thin_neighbours),
                           ("thin_conditions", _draw_guo_hall),
                           ("thin_example", _draw_thin_example),
                           ("skeleton_hook_apex", _draw_hook_apex),
                           ("skeleton_branch_pruning", _draw_branch_pruning),
                           ("skeleton_loop_split", _draw_loop_split),
                           ("skeleton_loop_connectivity", _draw_loop_connectivity),
                           ("skeleton_loop_collapse", _draw_loop_collapse),
                           ("skeleton_spur_pruning", _draw_spur_pruning),
                           ("skeleton_small_and_ring", _draw_small_and_ring),
                           ("skeleton_point_patterns", _draw_point_patterns)):
            draw(os.path.join(OUT_DIR, "%s%s.png" % (name, suffix)), lang)

    # The preparation of traceable lines (§4.1), on part of a bundled scan.
    # たどれる線の用意（§4.1）を、同梱スキャンの一部で示す。
    for suffix, lang in (("", "en"), (".ja", "ja")):
        _draw_track_preparation(os.path.join(OUT_DIR, "track_preparation%s.png" % suffix), lang)

    # Kink figures work on synthetic centerlines given directly to the
    # detector, with an apparent width of 8 px.
    # キンクの図は、検出器に直接渡す合成の中心線で描く。見かけの幅は 8 px。
    _draw_heading(os.path.join(OUT_DIR, "kink_heading.png"), 8.0, "en")
    _draw_heading(os.path.join(OUT_DIR, "kink_heading.ja.png"), 8.0, "ja")
    for suffix, lang in (("", "en"), (".ja", "ja")):
        _draw_heading(os.path.join(OUT_DIR, "kink_flank_rates%s.png" % suffix), 8.0, lang,
                      cases=_rates_cases(8.0), text=_RATES_TEXT[lang])
        _draw_heading(os.path.join(OUT_DIR, "kink_neighbour_corners%s.png" % suffix), 8.0, lang,
                      cases=_neighbour_cases(8.0), text=_NEIGHBOUR_TEXT[lang])
    for suffix, lang in (("", "en"), (".ja", "ja")):
        _draw_arms(os.path.join(OUT_DIR, "kink_arms%s.png" % suffix), 8.0, lang)

    # The rule on one fiber of a bundled scan, analyzed with the defaults.
    # 既定の設定で解析した同梱スキャンの繊維 1 本に規則を当てはめる。
    _draw_real_fiber(os.path.join(OUT_DIR, "kink_real_fiber.png"), "en")
    _draw_real_fiber(os.path.join(OUT_DIR, "kink_real_fiber.ja.png"), "ja")
    _draw_point_angles(os.path.join(OUT_DIR, "kink_point_angles.png"), "en")
    _draw_point_angles(os.path.join(OUT_DIR, "kink_point_angles.ja.png"), "ja")

    # The polyline rule of format 1.0 bundles, on a synthetic skeleton track.
    # 形式 1.0 のバンドルの折れ線規則を、合成のスケルトントラックで示す。
    for suffix, lang in (("", "en"), (".ja", "ja")):
        _draw_polyline_steps(os.path.join(OUT_DIR, "polyline_steps%s.png" % suffix), lang)
        _draw_polyline_angles(os.path.join(OUT_DIR, "polyline_angles%s.png" % suffix), lang)

    # How trendfill and spline1d fill the fiber holes, and the opening of the
    # tophat background, on synthetic heights.
    # trendfill と spline1d の穴の埋め方と、tophat の背景のオープニングを、合成の
    # 高さで示す。
    for suffix, lang in (("", "en"), (".ja", "ja")):
        _draw_trendfill_fill(os.path.join(OUT_DIR, "trendfill_fill%s.png" % suffix), lang)
        _draw_spline1d_fill(os.path.join(OUT_DIR, "spline1d_fill%s.png" % suffix), lang)
        _draw_tophat_steps(os.path.join(OUT_DIR, "tophat_steps%s.png" % suffix), lang)
        _draw_tophat_tilt(os.path.join(OUT_DIR, "tophat_tilt%s.png" % suffix), lang)

    # What each stage writes, on part of a bundled scan; the gradient marks of
    # the background-correction mask and its cleaning and dilation, the
    # thresholds, filters, ridge recovery and closing of binarization, and the
    # placing of the centerline, on synthetic images.
    # 同梱スキャンの一部で各段階が書き出すもの。背景補正マスクの勾配の印とその
    # 小さなかたまりの削除・膨張、二値化のしきい値・各フィルタ・リッジ回収・
    # クロージング、中心線の置き方を合成画像で示す。
    for suffix, lang in (("", "en"), (".ja", "ja")):
        for name, draw in (("pipeline_overview", _draw_pipeline_overview),
                           ("bg_gradient_marks", _draw_gradient_marks),
                           ("bg_row_example", _draw_row_example),
                           ("bg_mask_cleanup", _draw_mask_cleanup),
                           ("binarize_thresholds", _draw_two_thresholds),
                           ("binarize_area_filter", _draw_area_filter),
                           ("binarize_linearity_terms", _draw_linearity_terms),
                           ("binarize_linearity", _draw_linearity),
                           ("binarize_connecting", _draw_connecting),
                           ("binarize_height_filter", _draw_height_filter),
                           ("binarize_ridge_recovery", _draw_ridge_recovery),
                           ("binarize_closing", _draw_closing),
                           ("centerline_placement", _draw_centerline)):
            draw(os.path.join(OUT_DIR, "%s%s.png" % (name, suffix)), lang)


if __name__ == "__main__":
    main()
