"""Figures for the ground-truth benchmark explainer.

Run from the root of the repository (it writes the figures to figs/ beside
itself):
    .venv/Scripts/python.exe scripts/ground_truth_benchmark_explainer/make_figs.py [name ...]

Every figure is built in this run from its inputs, and every relation a figure
or its caption relies on is checked here and written to figs/checks.json. A
failed check raises before the figure is saved. Synthetic scenes are rendered
and analyzed from scratch; the benchmark cache is read only to show that the
rebuilt scene is the one that was scored. Real scans are analyzed from scratch
with the defaults, as the recorded experiments analyze them.
"""
import json
import math
import sys
from pathlib import Path

import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patheffects as pe
import matplotlib.ticker
from scipy import ndimage as ndi
from scipy.spatial import cKDTree

sys.path.insert(0, ".")
sys.path.insert(0, "scripts")
sys.path.insert(0, "tests")
import ground_truth_benchmark as g
import kink_reference_score as krs
import synthetic_fibers as sf
from afm_nanofiber_analyzer import measure
from afm_nanofiber_analyzer.afm_io import load_afm_text
from afm_nanofiber_analyzer.blosc2_io import load_bundle, load_bundle_meta
from afm_nanofiber_analyzer.bundle_schema import APPARENT_WIDTH_KEY, pixel_size_nm
from afm_nanofiber_analyzer.pipeline import ProcParams, build_stages, process_file
from afm_nanofiber_analyzer.processed_image import ProcessedImage
from afm_nanofiber_analyzer.ui_tools import compute_auto_vrange, read_height_image

plt.rcParams["font.family"] = ["Yu Gothic", "Meiryo", "MS Gothic", "sans-serif"]
plt.rcParams["axes.unicode_minus"] = False

HERE = Path(__file__).resolve().parent / "figs"
CACHE = Path(".tmp/measure_docs/cache/ffd1c80fc07c/ground_truth_benchmark")
REBUILD = Path(".tmp/gt_plan/rebuild")
REC = json.load(open("tests/doc_measurements.json", encoding="utf-8"))["experiments"]
V = REC["ground_truth_benchmark"]["values"]
SCENE = REC["bundled_scene_stats"]["values"]
MATCH = REC["synthetic_background_match"]["values"]

COND = ("tunicate", "hplantTOC", "NDTOC")
NAME = {"hplantTOC": "高等植物 TOC・島津", "tunicate": "チュニケート CNF", "NDTOC": "高等植物 TOC・Bruker"}
SERIES = {"hplantTOC": "#257de0", "tunicate": "#f47230", "NDTOC": "#00b894"}
INK, INK2, GRID = "#191919", "#666666", "#e3e3e3"

# Overlays on the afmhot height image GUI03-GUI05 show, in cool colours only.
# Cyan is the drawn (true) fiber everywhere: solid where the analysis found it,
# dotted where it missed it. Green is a false fragment.
TRUTH = "#00e5ff"
FALSE = "#39ff14"
DOTTED = (0, (1.3, 1.3))
OUTLINE = [pe.withStroke(linewidth=5, foreground="black")]
LABEL_TXT = "正解の繊維：解析が見つけた部分"
LABEL_MISS = "正解の繊維：解析が見落とした部分"
LABEL_FALSE = "偽の断片：正解の繊維が無い所に、解析が報告した繊維"
# Arrows that point at an object on a black-and-white binary image.
POINT = "#ff9f1c"

# ----------------------------------------------------------------------------
# Checks

CHECKS: dict = {}


def check(fig, name, value, ok=True):
    """Record one check of a figure; raise when it fails."""
    CHECKS.setdefault(fig, {})[name] = value
    if not ok:
        raise AssertionError(f"{fig}: check '{name}' failed: {value!r}")


def close(a, b, rel=1e-6, abs_=1e-6):
    return abs(float(a) - float(b)) <= abs_ + rel * abs(float(b))


def write_checks():
    p = HERE / "checks.json"
    # A run of every figure replaces the record, so it holds that one run only.
    old = json.loads(p.read_text(encoding="utf-8")) if p.is_file() and sys.argv[1:] else {}
    old.update(CHECKS)
    p.write_text(json.dumps(old, ensure_ascii=False, indent=1), encoding="utf-8")
    print(p)


# ----------------------------------------------------------------------------
# Data, built in this run


def bundle_at(path):
    ld = load_bundle(str(path))
    return ld[0] if isinstance(ld, tuple) else ld


def spec_of(tag):
    return next(s for v in g.scene_sets().values() for s in v if s.tag == tag)


def coverage(scene, dets):
    """The assignment and coverage rule of g.evaluate, for drawing (checked against it)."""
    fibers = scene.fibers
    trees = []
    for f in fibers:
        sel = np.flatnonzero(f.inside)
        trees.append((cKDTree(np.column_stack([f.x[sel], f.y[sel]])) if len(sel) else None, sel))
    tol = [max(g.MATCH_TOL_MIN_PX, g.MATCH_TOL_W * f.scale_px) for f in fibers]
    dense = [g._densify(d.x, d.y) for d in dets]
    assign = []
    for p in dense:
        best, bd = None, math.inf
        if len(p) >= 2:
            for i, (t, _s) in enumerate(trees):
                if t is None:
                    continue
                m = float(np.median(t.query(p)[0]))
                if m < bd:
                    best, bd = i, m
        assign.append(best if best is not None and bd <= tol[best] else None)
    covered = [np.zeros(len(f.x), bool) for f in fibers]
    for p, i in zip(dense, assign):
        if i is None:
            continue
        t, sel = trees[i]
        d, _ = cKDTree(p).query(np.column_stack([fibers[i].x[sel], fibers[i].y[sel]]))
        covered[i][sel[d <= tol[i]]] = True
    return assign, covered


_SCENES: dict = {}


def rebuild_scene(tag):
    """
    Build one benchmark scene from scratch, in the order of the experiment,
    and check every identity the figures rely on.
    """
    if tag in _SCENES:
        return _SCENES[tag]
    key = f"scene {tag}"
    REBUILD.mkdir(parents=True, exist_ok=True)
    scene = g.build_scene(spec_of(tag))
    lines, kw = list(scene.centerlines), dict(scene.render_kwargs)
    zero_bg = dict(noise_nm=0.0, line_noise_nm=0.0, tilt_nm=0.0, bowl_nm=0.0, roughness_nm=0.0,
                   glitch_bands=())
    # The input, rendered exactly as run_scene renders it.
    scan = sf.render_scan(lines, **kw)
    full = np.asarray(scan.image, float)
    # What lies on the substrate: fibers and particles, no background term.
    objects = np.asarray(sf.render_scan(lines, **dict(kw, **zero_bg)).image, float)
    fibers = np.asarray(sf.render_scan(lines, **dict(kw, **zero_bg, particles=())).image, float)
    # The background alone: a centerline wholly outside the image draws nothing
    # (as run_scene does for its fiber-free controls), and no particles.
    far = sf.Centerline(np.array([-1.0e4, -1.0e4 + 10.0]), np.full(2, -1.0e4),
                        np.zeros(0, np.int64), np.zeros(0), "smooth", float("inf"))
    kw_far = dict(kw, particles=(), sections=(g.SECTION_LEVELS["round"].section(1.0),))
    background = np.asarray(sf.render_scan([far], **kw_far).image, float)
    far_only = np.asarray(sf.render_scan([far], **dict(kw_far, **zero_bg)).image, float)
    # Write the input and analyze it with the defaults, as run_scene does.
    txt = REBUILD / f"{tag}.txt"
    sf.write_afm_text(scan, str(txt))
    process_file(str(txt), ProcParams(), scan_size_um=scan.scan_size_um,
                 scan_size_source="manual", output_dir=str(REBUILD))
    path = REBUILD / f"{tag}.b2z"
    loaded = np.asarray(load_afm_text(str(txt)), float)
    new, old = bundle_at(path), bundle_at(CACHE / f"{tag}.b2z")
    dets = g.detections_from_bundle(str(path))
    score = json.loads(json.dumps(g.evaluate(scene, dets)))
    cached = json.loads((CACHE / f"{tag}.json").read_text(encoding="utf-8"))
    # The binarization steps, run again on the same input.
    img = ProcessedImage(original_AFM=loaded, name=tag)
    st = build_stages(ProcParams())
    st.bg_calibrator(img)
    seg = st.segmenter
    seg(img, nm_per_px=pixel_size_nm(scene.nm_per_px * g.FIELD_PX / 1000.0, loaded.shape[1]),
        pixel_aspect=1.0)
    heights = np.asarray(img.detection_image, float)
    assign, covered = coverage(scene, dets)
    step_nm = sf.CENTERLINE_STEP_PX * scene.nm_per_px
    covered_len = sum(float(np.count_nonzero(c[1:] & c[:-1])) * step_nm for c in covered)

    dev = float(np.max(np.abs(full - objects - background)))
    check(key, "input = objects + background (max abs, nm)", dev, dev < 1e-9)
    ok = bool(np.all(far_only == 0.0))
    check(key, "far centerline draws nothing", ok, ok)
    ok = bool(np.all((fibers == objects) | (objects > fibers)))
    check(key, "fibers = objects except where a particle is higher", ok, ok)
    dev = float(np.max(np.abs(loaded - full)))
    check(key, "text input vs rendered (max abs, nm)", dev, dev < 1e-4)
    ok = txt.read_bytes() == (CACHE / f"{tag}.txt").read_bytes()
    check(key, "text input identical to the scored run", ok, ok)
    for k in ("calibrated", "binarized", "skeletonized"):
        ok = bool(np.array_equal(np.asarray(new[k]), np.asarray(old[k])))
        check(key, f"{k} identical to the scored run", ok, ok)
    check(key, "score identical to the scored run", score == cached, score == cached)
    ok = bool(np.array_equal(heights, np.asarray(new["calibrated"], float)))
    check(key, "height filter image = calibrated", ok, ok)
    ok = bool(np.array_equal(np.asarray(img.binarized_image) > 0, np.asarray(new["binarized"]) > 0))
    check(key, "stages run again give the stored binarized", ok, ok)
    check(key, "drawing rule: covered length (nm) vs g.evaluate", [covered_len, score["covered_length_nm"]],
          close(covered_len, score["covered_length_nm"], 1e-9, 1e-9))
    nm = sum(a is not None for a in assign)
    check(key, "drawing rule: matched fragments vs g.evaluate", [nm, score["matched_fragments"]],
          nm == score["matched_fragments"])
    nf = sum(a is None for a in assign)
    check(key, "drawing rule: false fragments vs g.evaluate", [nf, len(score["false_fragments"])],
          nf == len(score["false_fragments"]))
    check(key, "low_threshold (nm)", float(seg.low_threshold))
    R = dict(tag=tag, scene=scene, kw=kw, objects=objects, background=background, loaded=loaded,
             path=path, new=new, dets=dets, score=score, assign=assign, covered=covered, img=img,
             seg=seg, heights=heights)
    _SCENES[tag] = R
    return R


def missed_fibers(R):
    """Fibers with no covered point, and the components the height filter removed under them."""
    key = f"scene {R['tag']}"
    scene, seg, heights = R["scene"], R["seg"], R["heights"]
    lab, _n = ndi.label(np.asarray(seg.no_connecting_binary_image) > 0, structure=np.ones((3, 3)))
    after = np.asarray(seg.no_low_binary_image) > 0
    out = {}
    for i, c in enumerate(R["covered"]):
        f = scene.fibers[i]
        if not f.inside.any() or c[f.inside].any():
            continue
        r = np.clip(np.rint(f.y[f.inside]).astype(int), 0, heights.shape[0] - 1)
        cc = np.clip(np.rint(f.x[f.inside]).astype(int), 0, heights.shape[1] - 1)
        ids = sorted(set(int(v) for v in lab[r, cc]) - {0})
        comps = []
        for k in ids:
            m = lab == k
            comps.append(dict(pixels=int(m.sum()), max_height_nm=float(heights[m].max()),
                              pixels_left_after_height_filter=int(np.count_nonzero(after & m))))
        out[i] = dict(thickness_nm=float(np.median(f.height_nm[f.inside])), components=comps)
    check(key, "missed fibers", {str(k): v for k, v in out.items()})
    return out


_REAL: dict = {}


def process_real(c):
    """A bundled scan analyzed now with the defaults, as the recorded experiments analyze it."""
    if c in _REAL:
        return _REAL[c]
    rel = krs.SCANS[c]
    out = REBUILD / "real"
    out.mkdir(parents=True, exist_ok=True)
    path = Path(process_file(rel, ProcParams(), output_dir=str(out)).bundle_path)
    raw = load_afm_text(rel)
    raw = np.asarray(raw[0] if isinstance(raw, tuple) else raw, float)
    data = bundle_at(path)
    # Two of the scans carry no scan size in their header; the recorded
    # experiments read it from the bundle that ships beside the scan.
    scan_um = measure.read_scan_size_from_bundle(str(Path(rel).with_suffix(".b2z")))
    _REAL[c] = dict(rel=rel, path=path, raw=raw, data=data, scan_um=scan_um)
    return _REAL[c]


def scores(set_name, group):
    return [json.loads((CACHE / f"{s.tag}.json").read_text(encoding="utf-8"))
            for s in g.scene_sets()[set_name] if s.group == group]


# ----------------------------------------------------------------------------
# Drawing helpers


def gui_range(path):
    """vmin/vmax as GUI03 and GUI05 choose them for this bundle."""
    img, mask = read_height_image(str(path))
    return tuple(float(v) for v in compute_auto_vrange(img, mask))


def afm_height(ax, path):
    img, _mask = read_height_image(str(path))
    vmin, vmax = gui_range(path)
    ax.imshow(img, cmap="afmhot", vmin=vmin, vmax=vmax, interpolation="nearest")
    return img


def frame(ax, shape, crop=None):
    if crop:
        x0, x1, y0, y1 = crop
        ax.set_xlim(x0, x1)
        ax.set_ylim(y1, y0)
    else:
        ax.set_xlim(-0.5, shape[1] - 0.5)
        ax.set_ylim(shape[0] - 0.5, -0.5)
    ax.set_xticks([])
    ax.set_yticks([])


def overlay(ax, R, crop=None, kinks=True, lw=2.4):
    from matplotlib.patches import Circle
    cal = afm_height(ax, R["path"])
    for f, c in zip(R["scene"].fibers, R["covered"]):
        for flag, ls in ((True, "-"), (False, DOTTED)):
            m = f.inside & (c == flag)
            ax.plot(np.where(m, f.x, np.nan), np.where(m, f.y, np.nan), color=TRUTH, lw=lw, ls=ls,
                    solid_capstyle="butt", path_effects=OUTLINE)
    for d, a in zip(R["dets"], R["assign"]):
        if a is None:
            ax.plot(d.x, d.y, color=FALSE, lw=lw, path_effects=OUTLINE)
    if kinks:
        r = 9 if crop else 14
        for k in R["score"]["truth_kinks"]:
            if k["cls"] != "assessable":
                continue
            ax.add_patch(Circle((k["x"], k["y"]), r, fill=False, ec=TRUTH, lw=2.6,
                                ls="-" if k["found"] else (0, (2, 1.5)), path_effects=OUTLINE))
    frame(ax, cal.shape, crop)
    return cal


def legend_handles(kinds):
    from matplotlib.lines import Line2D
    out = []
    if "covered" in kinds:
        out.append(Line2D([], [], color=TRUTH, lw=3, label=LABEL_TXT, path_effects=OUTLINE))
    if "missed" in kinds:
        out.append(Line2D([], [], color=TRUTH, lw=3, ls=DOTTED, label=LABEL_MISS, path_effects=OUTLINE))
    if "false" in kinds:
        out.append(Line2D([], [], color=FALSE, lw=3, label=LABEL_FALSE, path_effects=OUTLINE))
    return out


def band_distance(y, bands):
    """Distance (px) from row y to the nearest band (first..stop rows), 0 inside one."""
    return min(max(b0 - y, 0.0, y - b1) for b0, b1 in bands)


def save(fig, name):
    p = HERE / f"{name}.png"
    fig.savefig(p, dpi=110, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    print(p)


# ----------------------------------------------------------------------------


def fig_sections():
    """Section shapes and the height profile the probe draws over them."""
    key = "f1_sections"
    check(key, "source", "g.SECTION_LEVELS and sf.dilated_section_profile, computed in this run")
    fig, axs = plt.subplots(1, 2, figsize=(12, 4.6))
    cases = [("hplantTOC", "rect1.3", "長方形（幅 = 厚さ × 1.3）\n高等植物 TOC の 2 つの条件"),
             ("tunicate", "para2-60", "平行四辺形（幅 = 厚さ × 2、底面と側面の角 60°）\nチュニケートの条件")]
    secs = {c: g.CONDITIONS[c].section for c in COND}
    check(key, "section of each condition", secs,
          secs == {"hplantTOC": "rect1.3", "NDTOC": "rect1.3", "tunicate": "para2-60"})
    check(key, "tip radius, half angle", [g.NOMINAL_TIP_RADIUS_NM, g.TIP_HALF_ANGLE_DEG],
          g.NOMINAL_TIP_RADIUS_NM == 7.0)
    for ax, (cond, k, title) in zip(axs, cases):
        lo, hi = g.CONDITIONS[cond].height_range_nm
        t = 0.5 * (lo + hi)
        sec = g.SECTION_LEVELS[k].section(t)
        poly = sf.section_outline(sec)
        u, z = poly[:, 0], poly[:, 1]
        d, prof = sf.dilated_section_profile(sec, g.NOMINAL_TIP_RADIUS_NM, g.TIP_HALF_ANGLE_DEG)
        w = g._fwhm_nm(d, prof)
        check(key, f"{cond}: thickness, width, W (nm)", [t, float(u.max() - u.min()), float(w)])
        # Both panels span the same multiple of the traced width, and the
        # traced height is drawn across the whole span (0 on the bare substrate).
        on = d[prof > 0]
        reach = float(max(-on.min(), on.max()))
        x0, x1 = -1.25 * reach, 2.6 * reach
        ax.fill(u, z, color="#c9c9c9", ec=INK, lw=1.2, zorder=2)
        ax.plot(np.r_[x0, d, x1], np.r_[0.0, prof, 0.0], color="#257de0", lw=2.2, zorder=3)
        half = 0.5 * prof.max()
        above = d[prof >= half]
        ax.annotate("", xy=(above[0], half), xytext=(above[-1], half),
                    arrowprops=dict(arrowstyle="<->", color="#257de0", lw=1.6))
        ax.text(above[-1] + 0.12 * reach, half, f"見かけ幅 W = {w:.1f} nm\n（半分の高さでの幅）",
                ha="left", va="center", color=INK, fontsize=11)
        ax.annotate(f"灰色：断面\n厚さ {t:.1f} nm、幅 {u.max() - u.min():.1f} nm",
                    xy=(0.5 * (u.max() + u.min()), 1.02 * z.max()), xytext=(0.66, 0.93),
                    textcoords="axes fraction", ha="left", va="top", color=INK, fontsize=10,
                    arrowprops=dict(arrowstyle="-", color=INK2, lw=0.8))
        ax.axhline(0, color=INK2, lw=1)
        ax.set_xlim(x0, x1)
        ax.set_ylim(-0.3, prof.max() * 1.45)
        ax.set_title(title, fontsize=12, color=INK)
        ax.set_xlabel("横方向の位置 (nm)")
        ax.set_ylabel("高さ (nm)")
        ax.spines[["top", "right"]].set_visible(False)
        ax.set_aspect("auto")
    axs[0].plot([], [], color="#257de0", lw=2.2, label="探針（先端半径 7 nm）が描く高さ")
    axs[0].legend(loc="upper left", frameon=False, fontsize=10)
    axs[1].legend(*axs[0].get_legend_handles_labels(), loc="upper left", frameon=False, fontsize=10)
    save(fig, "f1_sections")


def fig_scenes():
    """A real bundled scan beside the first synthetic scene of its condition."""
    key = "f2_scenes"
    check(key, "source", "real scans analyzed now with the defaults; synthetic s0 rebuilt and analyzed now")
    fig, axs = plt.subplots(2, 3, figsize=(15, 10.4))
    for j, c in enumerate(COND):
        cond = g.CONDITIONS[c]
        real = process_real(c)
        R = rebuild_scene(f"{c}_s0")
        check(key, f"{c}: real scan size (um) = condition", list(real["scan_um"]),
              all(close(v, cond.scan_um, 1e-3, 1e-3) for v in real["scan_um"]))
        for i, (bp, lab) in enumerate(((real["path"], "実際のスキャン"), (R["path"], "合成スキャン（シード 0）"))):
            ax = axs[i, j]
            img = afm_height(ax, bp)
            vmin, vmax = gui_range(bp)
            check(key, f"{c} {lab}: shape, colour range (nm)", [list(img.shape), vmin, vmax])
            frame(ax, img.shape)
            ax.set_title(f"{NAME[c]}　{lab}", fontsize=12, color=INK)
            ax.text(0.02, -0.03, f"走査範囲 {cond.scan_um:g} µm、色の範囲 {vmin:.1f}〜{vmax:.1f} nm",
                    transform=ax.transAxes, ha="left", va="top", fontsize=10, color=INK2)
    fig.tight_layout(h_pad=4.0)
    save(fig, "f2_scenes")


def fig_matching():
    """The experiment on one scene, built from scratch: truth, background, input, analysis."""
    key = "f3_matching"
    tag = "hplantTOC_s0"
    check(key, "source", f"{tag} rebuilt and analyzed now (see 'scene {tag}')")
    R = rebuild_scene(tag)
    miss = missed_fibers(R)
    scene, path = R["scene"], R["path"]
    cal = np.asarray(R["new"]["calibrated"], float)
    binar = np.asarray(R["new"]["binarized"]) > 0
    vmin, vmax = gui_range(path)
    low = float(R["seg"].low_threshold)
    for i, m in miss.items():
        for j, comp in enumerate(m["components"]):
            check(key, f"missed fiber {i}, component {j}: below low_threshold and removed by it",
                  comp, comp["max_height_nm"] < low and comp["pixels_left_after_height_filter"] == 0)

    def minmax(im):
        return float(np.min(im)), float(np.max(im))

    fig, axs = plt.subplots(3, 2, figsize=(14, 20.5))
    panels = [
        (axs[0, 0], R["objects"], (vmin, vmax), "① 正解：基板の上に描いた繊維と粒子\n　 （探針でなぞった高さ、背景なし）"),
        (axs[0, 1], R["background"], minmax(R["background"]), "② 合成の背景だけ（傾き・お椀形・ざらつき・\n　 走査線ごとのずれ・ずれた走査線の帯・白色ノイズ）"),
        (axs[1, 0], R["loaded"], minmax(R["loaded"]), "③ ① ＋ ②：解析に入力した画像"),
        (axs[1, 1], cal, (vmin, vmax), "④ ③を背景補正した画像"),
        (axs[2, 0], binar, None, "⑤ ④の二値化画像（白 = 繊維と判定）"),
    ]
    for ax, im, rng_, title in panels:
        if rng_ is None:
            h = ax.imshow(im, cmap="gray", vmin=0, vmax=1, interpolation="nearest")
            # An unused colorbar keeps this panel the size of the others.
            fig.colorbar(h, ax=ax, fraction=0.046, pad=0.02).ax.set_visible(False)
        else:
            h = ax.imshow(im, cmap="afmhot", vmin=rng_[0], vmax=rng_[1], interpolation="nearest")
            cb = fig.colorbar(h, ax=ax, fraction=0.046, pad=0.02)
            cb.set_label("高さ (nm)", fontsize=13)
            cb.ax.tick_params(labelsize=12)
            if ax is axs[1, 1]:
                cb.ax.axhline(low, color="black", lw=3)
                ticks = [t for t in cb.get_ticks() if rng_[0] <= t <= rng_[1] and abs(t - low) > 0.3]
                cb.set_ticks(sorted(ticks + [low]))
                cb.set_ticklabels([f"{t:g}  ← low_threshold" if t == low else f"{t:g}"
                                   for t in sorted(ticks + [low])])
        frame(ax, im.shape)
        ax.set_title(title, fontsize=15, color=INK, loc="left")
    check(key, "colour ranges: objects/calibrated (GUI), background, input (min-max as GUI01 shows the input)",
          [[vmin, vmax], minmax(R["background"]), minmax(R["loaded"])])
    ax = axs[2, 0]
    for i in miss:
        f = scene.fibers[i]
        ax.plot(np.where(f.inside, f.x, np.nan), np.where(f.inside, f.y, np.nan), color=TRUTH,
                lw=2.2, ls=(0, (3, 2)))

    def arrow(xy, text, dx, dy):
        t = ax.annotate(text, xy=xy, xytext=(xy[0] + dx, xy[1] + dy), fontsize=16, color=POINT,
                        ha="center", va="center", fontweight="bold",
                        arrowprops=dict(arrowstyle="-|>", color=POINT, lw=2.2, shrinkA=4, shrinkB=4,
                                        mutation_scale=18))
        t.set_path_effects([pe.withStroke(linewidth=4, foreground="black")])

    for i in miss:
        f = scene.fibers[i]
        m = np.flatnonzero(f.inside)
        xy = (float(f.x[m[len(m) // 2]]), float(f.y[m[len(m) // 2]]))
        arrow(xy, "a", 110, -90)
    false = sorted([d for d, a in zip(R["dets"], R["assign"]) if a is None], key=lambda d: float(np.median(d.x)))
    last_x = -1e9
    for d in false:
        x = float(np.median(d.x))
        # A fragment close to the previous one gets its arrow from below.
        below = x - last_x < 60
        arrow((x, float(np.median(d.y))), "b", 0, 110 if below else -110)
        last_x = x
    check(key, "arrows: a (missed fibers), b (false fragments)", [len(miss), len(false)])
    bands = [(a - 1, b - 1) for a, b, _o in R["kw"]["glitch_bands"]]
    dist = [band_distance(float(np.median(d.y)), bands) for d in false]
    check(key, "glitch bands (bundle rows)", bands)
    check(key, "false fragments: distance of median row from a band (px)", dist, max(dist) <= 3.0)
    lows = sorted(max(c_["max_height_nm"] for c_ in m["components"]) for m in miss.values())
    ax = axs[2, 1]
    ax.axis("off")
    text = (
        "⑤の印\n\n"
        f"a　見落とした繊維（{len(miss)} 本）。⑤では水色の破線で\n"
        "　　なぞっています。左の a の繊維は④ではっきり\n"
        "　　見えます。④の高さで、2 本の二値化の塊の\n"
        "　　最大はそれぞれ " + " nm と ".join(f"{v:.2f}" for v in lows) + " nm です。\n"
        f"　　low_threshold {low:g} nm（④のカラーバーの黒い線）\n"
        "　　より低いため、高さフィルタで塊ごと消えました。\n\n"
        f"b　偽の断片（{len(false)} 個）。正解の繊維が無い所に、\n"
        "　　解析が報告した繊維です。どれも、③で横一列の\n"
        "　　黒い線に見える「ずれた走査線の帯」から\n"
        f"　　{max(dist):.0f} px 以内にあります。"
    )
    ax.text(0.0, 0.92, text, fontsize=15, color=INK, ha="left", va="top", linespacing=1.7,
            transform=ax.transAxes)
    fig.suptitle("描いた繊維（正解）に合成の背景を足し、既定の設定で解析して、正解と比べる\n"
                 "（高等植物 TOC・島津の条件、シード 0、1024 × 1024 px、2 µm 四方）",
                 fontsize=17, color=INK, x=0.01, ha="left")
    fig.tight_layout(rect=(0, 0, 1, 0.965), h_pad=3.0, w_pad=2.0)
    save(fig, "f3_matching")


def fig_real_steps():
    """The bundled Shimadzu scan through the same steps, drawn as GUI01's preview draws them."""
    key = "f3b_real_steps"
    check(key, "source", "the bundled Shimadzu scan analyzed now with the defaults")
    real = process_real("hplantTOC")
    raw = real["raw"]
    data = real["data"]
    cal = np.asarray(data["calibrated"], float)
    vmin, vmax = gui_range(real["path"])
    kp = np.asarray(data["kp"])
    check(key, "kinks, skeleton pixels", [int(kp.shape[1]), int(np.count_nonzero(data["skeletonized"]))])
    check(key, "colour ranges: input (min-max), calibrated (GUI)", [[float(raw.min()), float(raw.max())], [vmin, vmax]])
    # Scan lines displaced from their neighbours (bundle rows), and the
    # binarized components that lie on them.
    rmed = np.median(raw[1:, 1:], axis=1)
    step = rmed - ndi.median_filter(rmed, size=11, mode="nearest")
    band_rows = [int(i) for i in np.flatnonzero(np.abs(step) > 1.0)]
    check(key, "displaced scan lines (bundle rows) and their offset (nm)",
          [[r, float(step[r])] for r in band_rows], len(band_rows) > 0)
    lab, n = ndi.label(np.asarray(data["binarized"]) > 0, structure=np.ones((3, 3)))
    on_band = []
    for k in range(1, n + 1):
        yy, xx = np.nonzero(lab == k)
        d = min(abs(float(np.median(yy)) - r) for r in band_rows)
        if d <= 3.0:
            on_band.append(dict(pixels=int(yy.size), rows=[int(yy.min()), int(yy.max())],
                                cols=[int(xx.min()), int(xx.max())], distance_px=d))
    check(key, "binarized components whose median row is within 3 px of a displaced line", on_band)
    fig, axs = plt.subplots(2, 2, figsize=(14, 15))
    panels = [(axs[0, 0], raw, "afmhot", (float(raw.min()), float(raw.max())), "① 入力画像（補正前）"),
              (axs[0, 1], cal, "afmhot", (vmin, vmax), "② 背景補正した画像"),
              (axs[1, 0], np.asarray(data["binarized"]) > 0, "gray", None, "③ 二値化画像（白 = 繊維と判定）"),
              (axs[1, 1], np.asarray(data["skeletonized"]) > 0, "gray", None,
               "④ 細線化した画像と、検出したキンク（水色の点）")]
    for ax, im, cmap, rng_, title in panels:
        if rng_ is None:
            h = ax.imshow(im, cmap=cmap, vmin=0, vmax=1)
            fig.colorbar(h, ax=ax, fraction=0.046, pad=0.02).ax.set_visible(False)
        else:
            h = ax.imshow(im, cmap=cmap, vmin=rng_[0], vmax=rng_[1], interpolation="nearest")
            cb = fig.colorbar(h, ax=ax, fraction=0.046, pad=0.02)
            cb.set_label("高さ (nm)", fontsize=13)
            cb.ax.tick_params(labelsize=12)
        frame(ax, im.shape)
        ax.set_title(title, fontsize=15, color=INK, loc="left")
    # GUI01 draws kinks as cyan points on the skeleton panel.
    axs[1, 1].scatter(kp[0], kp[1], s=45, c="cyan", edgecolors="black", linewidths=0.6, zorder=3)
    fig.suptitle("同梱の島津のスキャン（高等植物 TOC、2 µm 四方）を、既定の設定で解析した各段\n"
                 "（GUI01 のプレビューと同じ 4 つの画像）", fontsize=17, color=INK, x=0.01, ha="left")
    fig.tight_layout(rect=(0, 0, 1, 0.955), h_pad=3.0, w_pad=2.0)
    save(fig, "f3b_real_steps")


def fig_band_cause():
    """Why the band of displaced scan lines turns bright after background correction."""
    from scipy import signal
    key = "f7b_band_cause"
    tag = "hplantTOC_glitch_bands4_s0"
    check(key, "source", f"{tag} rebuilt now; background correction repeated step by step")
    R = rebuild_scene(tag)
    raw = R["loaded"]
    crop_img = raw[1:, 1:]
    img = ProcessedImage(original_AFM=raw, name=tag)
    bg = build_stages(ProcParams()).bg_calibrator
    bg(img)
    cal = np.asarray(img.calibrated_image, float)
    ok = bool(np.array_equal(cal, np.asarray(R["new"]["calibrated"], float)))
    check(key, "background correction repeated = stored calibrated", ok, ok)
    mask = np.isnan(bg.bg_only)
    idx = ndi.distance_transform_edt(mask, return_distances=False, return_indices=True)
    trend = bg._fit_trend_surface(crop_img, ~mask)
    det = crop_img - trend
    bg_int = det[tuple(idx)]
    again = signal.savgol_filter(bg_int, bg.savgol_window, bg.savgol_polyorder) + trend
    dev = float(np.max(np.abs(again - bg.bg_sm)))
    check(key, "fill + row smoothing reimplemented = bg_sm (max abs, nm)", dev, dev == 0.0)
    bands = [(a - 1, b - 1) for a, b, _o in R["kw"]["glitch_bands"]]
    band = np.zeros(mask.shape, bool)
    for a, b in bands:
        band[a:b] = True
    near = np.zeros(mask.shape, bool)
    for a, b in bands:
        near[max(a - 12, 0):b + 12] = True
    obj = ndi.binary_dilation(R["objects"][1:, 1:] > 0.2, iterations=3)
    from_band = mask & band[idx[0], idx[1]] & ~band
    # The same fill, with band pixels kept out of the fill of other pixels.
    valid_nb = ~mask & ~band
    idx2 = ndi.distance_transform_edt(~valid_nb, return_distances=False, return_indices=True)
    bg_int2 = np.where(band, bg_int, det[tuple(idx2)])
    bg_sm2 = signal.savgol_filter(bg_int2, bg.savgol_window, bg.savgol_polyorder) + trend
    cal2 = crop_img - bg_sm2
    bright = near & ~band & ~obj & (cal > 0.5)
    bright2 = near & ~band & ~obj & (cal2 > 0.5)
    hw = bg.savgol_window // 2
    within = ndi.maximum_filter1d(from_band.astype(np.uint8), size=2 * hw + 1, axis=1) > 0
    check(key, "bright (>0.5 nm) pixels within 12 rows of a band, off bands and true objects", int(bright.sum()))
    check(key, "  of which within half a smoothing window along the row of a band-filled pixel",
          int((bright & within).sum()), int((bright & within).sum()) == int(bright.sum()))
    check(key, "  of which the background itself was filled from a band pixel", int((bright & from_band).sum()))
    check(key, "same count with band values kept out of the fill", int(bright2.sum()))
    check(key, "smoothing window, mask dilation", [int(bg.savgol_window), int(bg.mask_dilation)])
    check(key, "bands: first raw row, stop raw row, offset (nm)", [list(b) for b in R["kw"]["glitch_bands"]])
    check(key, "masked fraction: rows within 12 of a band / other rows",
          [float(mask[near[:, 0] & ~band[:, 0]].mean()), float(mask[~near[:, 0]].mean())])
    nm = pixel_size_nm(R["scene"].nm_per_px * g.FIELD_PX / 1000.0, raw.shape[1])
    bins = {}
    for name, c_ in (("actual", cal), ("kept out", cal2)):
        im2 = ProcessedImage(original_AFM=raw, name=tag)
        im2.calibrated_image = c_
        im2.detection_image = c_
        seg = build_stages(ProcParams()).segmenter
        seg(im2, nm_per_px=nm, pixel_aspect=1.0)
        bins[name] = np.asarray(im2.binarized_image) > 0
        check(key, f"binarized pixels near bands off true objects ({name})", int((bins[name] & near & ~obj).sum()))
        check(key, f"binarized pixels on true objects ({name})", int((bins[name] & obj).sum()))
    ok = bool(np.array_equal(bins["actual"], np.asarray(R["new"]["binarized"]) > 0))
    check(key, "segmentation repeated = stored binarized", ok, ok)
    x0, x1, y0, y1 = 180, 560, 640, 700
    sl = (slice(y0, y1), slice(x0, x1))
    lo, hi = float(np.percentile(crop_img[sl], 1)), float(np.percentile(crop_img[sl], 99.9))
    vmin, vmax = gui_range(R["path"])
    fig, axs = plt.subplots(4, 2, figsize=(16, 10.5))
    show = [
        (axs[0, 0], crop_img, "afmhot", (lo, hi), "① 入力（帯は横一列の黒い線）"),
        (axs[0, 1], mask, "gray", (0, 1), "② 背景補正のマスク（白 = 繊維の候補として背景から外した所）\n　 水色 = 帯の画素の値で埋めた所"),
        (axs[1, 0], bg.bg_sm, "afmhot", (lo, hi), "③ 推定した背景（実際）"),
        (axs[1, 1], bg_sm2, "afmhot", (lo, hi), "③' 推定した背景（帯の値を埋めに使わなかった場合）"),
        (axs[2, 0], cal, "afmhot", (vmin, vmax), "④ 補正後 ＝ ① − ③（実際）"),
        (axs[2, 1], cal2, "afmhot", (vmin, vmax), "④' 補正後 ＝ ① − ③'"),
        (axs[3, 0], bins["actual"], "gray", (0, 1), "⑤ 二値化（実際）"),
        (axs[3, 1], bins["kept out"], "gray", (0, 1), "⑤' 二値化（帯の値を埋めに使わなかった場合）"),
    ]
    for ax, im, cmap, (v0, v1), title in show:
        ax.imshow(im[sl], cmap=cmap, vmin=v0, vmax=v1, interpolation="nearest", aspect="equal",
                  extent=(x0 - 0.5, x1 - 0.5, y1 - 0.5, y0 - 0.5))
        ax.set_xticks([])
        ax.set_yticks([])
        ax.set_title(title, fontsize=14, color=INK, loc="left")
    over = np.zeros(mask.shape + (4,))
    over[from_band] = matplotlib.colors.to_rgba(TRUTH)
    axs[0, 1].imshow(over[sl], interpolation="nearest", extent=(x0 - 0.5, x1 - 0.5, y1 - 0.5, y0 - 0.5))
    fig.suptitle(f"帯の近くが補正後に明るくなる理由（帯を 4 本入れた画像のうち、帯 1 本の付近 "
                 f"{x1 - x0} × {y1 - y0} px）",
                 fontsize=15, color=INK, x=0.01, ha="left")
    fig.tight_layout(rect=(0, 0, 1, 0.96))
    save(fig, "f7b_band_cause")


def fig_scan8_cause():
    """Where the fibers of the 8 um scan are lost in binarization."""
    key = "f9b_scan8_cause"
    tag = "hplantTOC_scan_um8_s0"
    check(key, "source", f"{tag} and the 2 and 4 um scenes rebuilt now")
    import cv2
    rows = {}
    for t in ("hplantTOC_s0", "hplantTOC_scan_um4_s0", tag):
        R = rebuild_scene(t)
        scene, seg = R["scene"], R["seg"]
        shape = R["heights"].shape
        contact = g.contact_flags(scene.fibers, scene.nm_per_px)
        near = np.zeros(shape, bool)
        for i, f in enumerate(scene.fibers):
            own = f.inside & ~contact[i]
            near[np.clip(np.rint(f.y[own]).astype(int), 0, shape[0] - 1),
                 np.clip(np.rint(f.x[own]).astype(int), 0, shape[1] - 1)] = True
        b = np.asarray(seg.binary_image) > 0
        n, lab, st, _ = cv2.connectedComponentsWithStats(np.uint8(b), 8)
        keep = st[:, cv2.CC_STAT_AREA] > seg.area_min
        keep[0] = False
        after_area = keep[lab]
        after_median = cv2.medianBlur(after_area.astype(np.float32), ksize=3) > 0
        ok = bool(np.array_equal(after_median, np.asarray(seg.no_small_binary_image) > 0))
        check(key, f"{t}: area removal + 3x3 median reimplemented = no_small_binary_image", ok, ok)
        counts = [int((b & near).sum()), int((after_area & near).sum()), int((after_median & near).sum()),
                  int((np.asarray(seg.no_linear_binary_image) & near).sum()),
                  int((np.asarray(R["img"].binarized_image) & near).sum())]
        width = float((ndi.binary_dilation(near, iterations=4) & b).sum() / near.sum())
        rows[t] = dict(pixel_nm=scene.nm_per_px, centerline_pixels=int(near.sum()), counts=counts, width=width)
        check(key, f"{t}: pixel (nm), centerline pixels, [threshold, area removal, median, linearity, binarized], "
                   "binary pixels per centerline pixel",
              [scene.nm_per_px, int(near.sum()), counts, width])
        if t == tag:
            R8, b8, aa8, am8 = R, b, after_area, after_median
    check(key, "area_min, h_length (px)", [int(R8["seg"].area_min), int(R8["seg"].h_length)])
    (HERE / "scan8_table.json").write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")
    x0, x1, y0, y1 = 560, 760, 480, 680
    vmin, vmax = gui_range(R8["path"])
    fig, axs = plt.subplots(2, 3, figsize=(15, 10.6))
    axs[1, 2].axis("off")
    axs = axs.ravel()[:5]
    show = [(np.asarray(R8["new"]["calibrated"], float), "afmhot", "補正後の高さ画像"),
            (b8, "gray", "① しきい値を超えた画素"),
            (aa8, "gray", f"② 面積 {int(R8['seg'].area_min)} px 以下の塊を除いた後"),
            (am8, "gray", "③ 続く 3×3 メディアンフィルタの後"),
            (np.asarray(R8["seg"].no_linear_binary_image) > 0, "gray", "④ 直線性フィルタの後")]
    for ax, (im, cmap, title) in zip(axs, show):
        if cmap == "afmhot":
            ax.imshow(im, cmap=cmap, vmin=vmin, vmax=vmax, interpolation="nearest")
        else:
            ax.imshow(im, cmap=cmap, vmin=0, vmax=1, interpolation="nearest")
        frame(ax, im.shape, (x0, x1, y0, y1))
        ax.set_title(title, fontsize=16, color=INK, loc="left")
    fig.suptitle("走査範囲 8 µm（画素 7.8 nm）で繊維が消える段（200 px 四方を切り出し）", fontsize=18, color=INK,
                 x=0.01, ha="left")
    fig.tight_layout(rect=(0, 0, 1, 0.95), h_pad=3.0)
    save(fig, "f9b_scan8_cause")


def fig_lost():
    """Following one fiber lost whole through the binarization steps."""
    key = "f4_lost"
    tag, idx = "hplantTOC_s0", 4
    check(key, "source", f"{tag} rebuilt and analyzed now; pixel counts compared with the recording")
    R = rebuild_scene(tag)
    scene, img, seg, heights = R["scene"], R["img"], R["seg"], R["heights"]
    cal = np.asarray(img.calibrated_image, float)
    f = scene.fibers[idx]
    # The fiber's own pixels, counted as measure_docs counts them.
    own = f.inside & ~g.contact_flags(scene.fibers, scene.nm_per_px)[idx]
    near = np.zeros(cal.shape, bool)
    near[np.clip(np.rint(f.y[own]).astype(int), 0, cal.shape[0] - 1),
         np.clip(np.rint(f.x[own]).astype(int), 0, cal.shape[1] - 1)] = True
    near = ndi.binary_dilation(near, iterations=2)
    rk = f"traced.{tag}.fiber{idx}"
    for step in ("binary_image", "no_small_binary_image", "no_linear_binary_image",
                 "no_connecting_binary_image", "no_low_binary_image", "ridge_recovered_image"):
        n = int(np.count_nonzero(np.asarray(getattr(seg, step))[near]))
        check(key, f"pixels {step} (now, recorded)", [n, V[f"{rk}.pixels.{step}"]], n == V[f"{rk}.pixels.{step}"])
    n = int(np.count_nonzero(np.asarray(img.binarized_image)[near]))
    check(key, "pixels binarized (now, recorded)", [n, V[f"{rk}.pixels.binarized"]], n == V[f"{rk}.pixels.binarized"])
    thick = float(np.median(f.height_nm[f.inside]))
    top = float(heights[near].max())
    check(key, "thickness, max height (now, recorded)", [thick, top, V[rk + ".thickness_nm"], V[rk + ".max_height_nm"]],
          close(thick, V[rk + ".thickness_nm"]) and close(top, V[rk + ".max_height_nm"]))
    m = f.inside
    x0, x1 = int(f.x[m].min()) - 40, int(f.x[m].max()) + 40
    y0, y1 = int(f.y[m].min()) - 40, int(f.y[m].max()) + 40
    x0, y0 = max(x0, 0), max(y0, 0)
    x1, y1 = min(x1, cal.shape[1]), min(y1, cal.shape[0])
    panels = [(cal, "補正後の高さ画像", "afmhot"),
              (np.asarray(seg.binary_image), "① しきい値を超えた画素", "gray"),
              (np.asarray(seg.no_linear_binary_image), "② 小片除去・直線性フィルタの後", "gray"),
              (np.asarray(img.binarized_image), "③ 最終の二値画像（高さフィルタで消えた）", "gray")]
    fig, axs = plt.subplots(1, 4, figsize=(17, 5.6))
    vmin, vmax = gui_range(R["path"])
    for ax, (im, title, cmap) in zip(axs, panels):
        if cmap == "afmhot":
            ax.imshow(im, cmap=cmap, vmin=vmin, vmax=vmax, interpolation="nearest")
        else:
            ax.imshow(im > 0, cmap="gray", interpolation="nearest")
            ax.plot(np.where(m, f.x, np.nan), np.where(m, f.y, np.nan), color=TRUTH, lw=1.4,
                    ls=(0, (4, 4)))
        ax.set_xlim(x0, x1)
        ax.set_ylim(y1, y0)
        ax.set_xticks([])
        ax.set_yticks([])
        ax.set_title(title, fontsize=12, color=INK)
    fig.suptitle(f"厚さ {thick:.2f} nm の繊維（①〜③の水色の破線は、描いた正解の繊維の中心線）。"
                 f"画像での最大の高さ {top:.2f} nm < low_threshold {float(seg.low_threshold):.1f} nm",
                 fontsize=12, color=INK, y=0.99)
    fig.tight_layout()
    save(fig, "f4_lost")


def fig_thickness():
    """Covered share of the truth length by fiber thickness (main set)."""
    key = "f5_thickness"
    check(key, "source", "recorded values; recomputed here from the scored JSONs of the main set")
    bins = (0.0, 1.4, 1.6, 1.8, 2.0, 2.4, 3.0, 5.0, 8.0, 11.0)
    fig, ax = plt.subplots(figsize=(10, 4.8))
    for c in COND:
        tot = np.zeros(len(bins) - 1)
        cov = np.zeros(len(bins) - 1)
        for sc in scores("main", c):
            for f in sc["fibers"]:
                if f["height_nm"] is None:
                    continue
                k = int(np.searchsorted(bins, f["height_nm"])) - 1
                tot[k] += f["inside"]
                cov[k] += f["covered"]
        nfib = np.zeros(len(bins) - 1, int)
        for sc in scores("main", c):
            for f in sc["fibers"]:
                if f["height_nm"] is not None and f["inside"]:
                    nfib[int(np.searchsorted(bins, f["height_nm"])) - 1] += 1
        xs, ys, spans, ns = [], [], [], []
        for i, (a, b) in enumerate(zip(bins[:-1], bins[1:])):
            rk = f"main.{c}.covered_by_thickness.{a:g}-{b:g}"
            if tot[i] or rk in V:
                now = float(cov[i] / tot[i]) if tot[i] else None
                check(key, f"{c} {a:g}-{b:g} (now, recorded)", [now, V.get(rk)],
                      now is not None and rk in V and close(now, V[rk]))
                lo = max(a, g.CONDITIONS[c].height_range_nm[0])
                hi = min(b, g.CONDITIONS[c].height_range_nm[1])
                xs.append(0.5 * (lo + hi))
                ys.append(V[rk])
                spans.append((lo, hi))
                ns.append(int(nfib[i]))
        check(key, f"{c} bins drawn [(from, to) nm, fibers, covered share]",
              [[list(sp), n_, y_] for sp, n_, y_ in zip(spans, ns, ys)])
        ax.plot(xs, ys, "-", color=SERIES[c], lw=1.4, alpha=0.6)
        for (lo, hi), y_ in zip(spans, ys):
            ax.plot([lo, hi], [y_, y_], color=SERIES[c], lw=3.2, solid_capstyle="butt")
        ax.plot(xs, ys, "o", color=SERIES[c], ms=8, mec="white", mew=1.5)
        for x_, y_, n_ in zip(xs, ys, ns):
            if y_ < 0.9:
                ax.text(x_ * 1.03, y_ - 0.03, f"{y_:.2f}（{n_} 本）", color=INK, fontsize=10.5,
                        ha="left", va="top", bbox=dict(facecolor="white", edgecolor="none", pad=1))
        lx, ly, ha = {"hplantTOC": (1.2, 0.27, "right"), "NDTOC": (1.0, 0.50, "center"),
                      "tunicate": (6.0, 0.89, "center")}[c]
        ax.text(lx, ly, NAME[c], color=INK, va="center", ha=ha, fontsize=11, zorder=5,
                bbox=dict(facecolor="white", edgecolor="none", pad=1.5))
    low = float(ProcParams().low_threshold)
    check(key, "low_threshold default (nm)", low, low == 1.8)
    ax.axvline(low, color=INK2, lw=1.2, ls="--")
    ax.text(low * 1.02, 0.06, f"高さフィルタのしきい値\nlow_threshold = {low:g} nm", color=INK2,
            fontsize=10, ha="left", va="bottom")
    ax.set_xscale("log")
    ax.xaxis.set_minor_formatter(matplotlib.ticker.NullFormatter())
    ax.set_xticks([0.8, 1, 1.5, 2, 3, 5, 8, 10])
    ax.set_xticklabels(["0.8", "1", "1.5", "2", "3", "5", "8", "10"])
    ax.set_xlim(0.65, 12)
    ax.set_ylim(0, 1.05)
    ax.set_xlabel("描いた繊維の厚さ (nm、対数目盛)。太い横線は区間の範囲、点はその中央、（ ）は区間に入る繊維の本数")
    ax.set_ylabel("断片が覆った真値の長さの割合")
    ax.grid(axis="y", color=GRID)
    ax.spines[["top", "right"]].set_visible(False)
    save(fig, "f5_thickness")


def fig_kinks():
    """Kinks found by interior-angle bin (main set)."""
    key = "f6_kinks"
    check(key, "source", "recorded values; recomputed here with g.summarize from the scored JSONs")
    edges = g.ANGLE_BINS
    fig, ax = plt.subplots(figsize=(11, 4.8))
    n = len(edges) - 1
    width = 0.26
    for j, c in enumerate(COND):
        s = g.summarize(scores("main", c))
        now = {f"{int(b['range'][0])}-{int(b['range'][1])}": [b["found"], b["assessable"]]
               for b in s["kink_recall_by_angle"]}
        xs, ys, labels = [], [], []
        for i, (a, b) in enumerate(zip(edges[:-1], edges[1:])):
            rk = f"{int(a)}-{int(b)}"
            found, total = V[f"main.{c}.kink_recall.{rk}"]
            check(key, f"{c} {rk} found/assessable (now, recorded)", [now.get(rk), [found, total]],
                  now.get(rk) == [found, total])
            xs.append(i + (j - 1) * width)
            ys.append(found / total if total else np.nan)
            labels.append(f"{found}/{total}")
        ax.bar(xs, ys, width=width - 0.03, color=SERIES[c], label=NAME[c])
        for x, y, lab in zip(xs, ys, labels):
            ax.text(x, (0 if np.isnan(y) else y) + 0.02, lab, ha="center", va="bottom", fontsize=10,
                    color=INK, rotation=90)
    check(key, "bin edge between bars 4 and 5 (deg)", float(edges[4]), float(edges[4]) == 150.0)
    ax.axvline(3.5, color=INK2, lw=1.2, ls="--")
    ax.text(3.45, 1.2, "← キンクと判定される範囲（内角 < 150°）", ha="right", fontsize=10, color=INK2)
    ax.text(3.55, 1.2, "キンクとしない範囲 →", ha="left", fontsize=10, color=INK2)
    ax.set_xticks(range(n))
    ax.set_xticklabels([f"{a:g}〜{b:g}°" for a, b in zip(edges[:-1], edges[1:])])
    ax.set_ylim(0, 1.3)
    ax.set_yticks([0, 0.25, 0.5, 0.75, 1.0])
    ax.set_xlabel("真値のキンクの内角（小さいほど鋭く曲がる）")
    ax.set_ylabel("見つかった割合")
    ax.grid(axis="y", color=GRID)
    ax.spines[["top", "right"]].set_visible(False)
    ax.legend(frameon=False, loc="upper right", bbox_to_anchor=(1.0, 0.93), fontsize=10)
    save(fig, "f6_kinks")


def steps_figure(R, crop, figsize):
    """
    The four images of one rebuilt scene, as in figure 3: the truth, the
    input, the corrected image and the binarized image, plus a slot for text.
    Returns the figure, the binarized image's axis and the text axis.
    """
    fig = plt.figure(figsize=figsize)
    gs = fig.add_gridspec(3, 2, height_ratios=[1, 1, 0.2])
    axs = [fig.add_subplot(gs[r, c]) for r in range(2) for c in range(2)]
    tax = fig.add_subplot(gs[2, :])
    tax.axis("off")
    cal = np.asarray(R["new"]["calibrated"], float)
    vmin, vmax = gui_range(R["path"])
    loaded = R["loaded"]
    in_rng = (float(loaded.min()), float(loaded.max()))
    panels = [(axs[0], R["objects"], (vmin, vmax), "① 正解：基板の上に描いた繊維と粒子（背景なし）"),
              (axs[1], loaded, in_rng, "② 解析に入力した画像"),
              (axs[2], cal, (vmin, vmax), "③ ②を背景補正した画像"),
              (axs[3], np.asarray(R["new"]["binarized"]) > 0, None, "④ ③の二値化画像（白 = 繊維と判定）")]
    for ax, im, rng_, title in panels:
        if rng_ is None:
            h = ax.imshow(im, cmap="gray", vmin=0, vmax=1, interpolation="nearest")
            fig.colorbar(h, ax=ax, fraction=0.046, pad=0.02).ax.set_visible(False)
        else:
            h = ax.imshow(im, cmap="afmhot", vmin=rng_[0], vmax=rng_[1], interpolation="nearest")
            cb = fig.colorbar(h, ax=ax, fraction=0.046, pad=0.02)
            cb.set_label("高さ (nm)", fontsize=13)
            cb.ax.tick_params(labelsize=12)
        frame(ax, im.shape, crop)
        ax.set_title(title, fontsize=15, color=INK, loc="left")
    return fig, axs[3], tax, dict(gui=[vmin, vmax], input=list(in_rng))


def mark_steps(ax, R, crop=None):
    """
    On the binarized image: the parts of true fibers the analysis missed as
    cyan dashes, and an orange triangle above each false fragment.
    Returns the false fragments drawn.
    """
    x0, x1, y0, y1 = crop if crop else (0, 1e9, 0, 1e9)
    for f, c in zip(R["scene"].fibers, R["covered"]):
        m = f.inside & ~c
        ax.plot(np.where(m, f.x, np.nan), np.where(m, f.y, np.nan), color=TRUTH, lw=2.2, ls=(0, (3, 2)))
    shown = []
    for d, a in zip(R["dets"], R["assign"]):
        x, y = float(np.median(d.x)), float(np.median(d.y))
        if a is None and x0 <= x < x1 and y0 <= y < y1:
            shown.append(d)
            ax.plot([x], [y - (6 if crop else 14)], marker="v", ms=13 if crop else 11, color=POINT,
                    mec="black", mew=1.2, ls="none")
    return shown


def fig_glitch():
    """False fragments on bands of displaced scan lines, drawn as figure 3 is."""
    key = "f7_glitch"
    tag = "hplantTOC_glitch_bands4_s0"
    check(key, "source", f"{tag} rebuilt and analyzed now (see 'scene {tag}')")
    R = rebuild_scene(tag)
    bands = [(a - 1, b - 1) for a, b, _o in R["kw"]["glitch_bands"]]
    check(key, "bands (bundle rows, first..stop)", bands, len(bands) == 4)
    false = [d for d, a in zip(R["dets"], R["assign"]) if a is None]
    dist = [band_distance(float(np.median(d.y)), bands) for d in false]
    check(key, "false fragments: distance of median row from a band (px)", dist)
    fig, bax, tax, rng_ = steps_figure(R, None, (14, 16.2))
    check(key, "colour ranges: truth/corrected (GUI), input (min-max as GUI01)", rng_)
    shown = mark_steps(bax, R)
    check(key, "triangles drawn = false fragments", [len(shown), len(false)], len(shown) == len(false))
    missed = sum(int((f.inside & ~c).sum()) for f, c in zip(R["scene"].fibers, R["covered"]))
    total = sum(int(f.inside.sum()) for f in R["scene"].fibers)
    check(key, "missed truth points / truth points", [missed, total])
    off = R["kw"]["glitch_bands"][0][2]
    text = (f"④の印　▼（オレンジ）：偽の断片（{len(false)} 個）。正解の繊維も粒子も無い所に、解析が報告した繊維です。\n"
            f"　　　　どれも、②で横一列の黒い線に見える帯（周りより {-off:.1f} nm 低い走査線、4 本）から {max(dist):.1f} px 以内にあります。\n"
            f"　　　　水色の破線：正解の繊維のうち、解析が見落とした部分。")
    tax.text(0.0, 1.0, text, fontsize=14, color=INK, ha="left", va="top", linespacing=1.8, transform=tax.transAxes)
    fig.suptitle("ずれた走査線の帯を 4 本入れた画像を、既定の設定で解析して正解と比べる\n"
                 "（高等植物 TOC・島津の条件、シード 0、1024 × 1024 px、2 µm 四方）",
                 fontsize=17, color=INK, x=0.01, ha="left")
    fig.tight_layout(rect=(0, 0, 1, 0.955), h_pad=2.5, w_pad=2.0)
    save(fig, "f7_glitch")


def fig_sweeps():
    """Range of validity: four one-factor sweeps."""
    key = "f8_sweeps"
    check(key, "source", "recorded values; recomputed here with g.summarize from the scored JSONs")
    fig, axs = plt.subplots(2, 2, figsize=(13, 9))
    base = SERIES["hplantTOC"]

    def rec(group, field):
        s = g.summarize(scores("sweeps", group))
        now = {"fragment_width_px.median": (s["fragment_width_px"] or {}).get("median"),
               "covered_fraction": s["covered_fraction"],
               "false_fragments_per_um2.elsewhere": s["false_fragments_per_um2"]["elsewhere"]}[field]
        r = V[f"sweeps.{group}.{field}"]
        check(key, f"{group} {field} (now, recorded)", [now, r], now is not None and close(now, r))
        return r

    def plot(ax, xs, ys, xlabel, ylabel, xticks=None, logx=False):
        ax.plot(xs, ys, "-o", color=base, lw=2, ms=8, mec="white", mew=1.5)
        # Each value sits on the side of its point the line leaves free: below
        # when the line rises to the next point, above otherwise.
        for i, (x, y) in enumerate(zip(xs, ys)):
            rising = i + 1 < len(ys) and ys[i + 1] > y
            ax.annotate(f"{y:.2f}", (x, y), xytext=(6, -8 if rising else 7), textcoords="offset points",
                        fontsize=10.5, color=INK, ha="left", va="top" if rising else "bottom")
        if logx:
            ax.set_xscale("log")
            ax.xaxis.set_minor_formatter(matplotlib.ticker.NullFormatter())
        if xticks is not None:
            ax.set_xticks(xticks)
            ax.set_xticklabels([f"{t:g}" for t in xticks])
        ax.set_xlabel(xlabel)
        ax.set_ylabel(ylabel)
        ax.grid(axis="y", color=GRID)
        ax.spines[["top", "right"]].set_visible(False)

    tips = [4, 7, 10, 20, 40]
    w = [rec(f"hplantTOC_tip_radius_nm{t}", "fragment_width_px.median") for t in tips]
    plot(axs[0, 0], tips, w, "探針の先端半径 (nm、対数目盛)", "断片の見かけ幅の中央値 (px)", tips, True)
    real = process_real("hplantTOC")
    real_w = float(load_bundle_meta(str(real["path"]))[APPARENT_WIDTH_KEY]["median_px"])
    check(key, "real hplantTOC apparent width (now, recorded)", [real_w, SCENE["hplantTOC.width.analysis_px"]],
          close(real_w, SCENE["hplantTOC.width.analysis_px"]))
    axs[0, 0].axhline(real_w, color=INK2, ls="--", lw=1.2)
    axs[0, 0].text(4, real_w + 0.15, f"実スキャンの見かけ幅 {real_w:g} px", color=INK2, fontsize=10)
    axs[0, 0].set_ylim(min(w) - 0.8, max(w) + 0.8)
    axs[0, 0].set_xlim(3.5, 55)
    axs[0, 0].set_title("先端半径と、断片の見かけ幅（5 枚の断片をまとめた中央値。公称は 7 nm）",
                        fontsize=12, color=INK)

    scans = [1, 2, 4, 8]
    cov = [rec(f"hplantTOC_scan_um{s}", "covered_fraction") for s in scans]
    plot(axs[0, 1], scans, cov, "走査範囲 (µm、1024 px 四方、対数目盛)。（ ）は画素の大きさ",
         "断片が覆った真値の長さの割合", scans, True)
    px = [s_ * 1000.0 / g.FIELD_PX for s_ in scans]
    check(key, "pixel size of each scan size (nm)", px)
    axs[0, 1].set_xticklabels([f"{s_:g}\n（{p_:.2f} nm）" for s_, p_ in zip(scans, px)])
    axs[0, 1].set_xlim(0.8, 11)
    axs[0, 1].set_ylim(0, 1.05)
    axs[0, 1].set_title("走査範囲（画素の大きさ）と、覆われた割合（5 枚をまとめた値。基準は 2 µm）",
                        fontsize=12, color=INK)

    noise = [0.5, 1, 2, 4]
    cov = [rec(f"hplantTOC_white_noise_scale{s:g}", "covered_fraction") for s in noise]
    plot(axs[1, 0], noise, cov, "白色ノイズ（条件の値の何倍か、対数目盛）", "断片が覆った真値の長さの割合",
         noise, True)
    axs[1, 0].set_xlim(0.4, 5.5)
    axs[1, 0].set_ylim(0, 1.1)
    axs[1, 0].set_title("白色ノイズと、覆われた割合（5 枚をまとめた値。基準は 1 倍）", fontsize=12, color=INK)

    bands = [0, 1, 4]
    ff = [rec(f"hplantTOC_glitch_bands{b}", "false_fragments_per_um2.elsewhere") for b in bands]
    plot(axs[1, 1], bands, ff, "ずれた走査線の帯の本数", "粒子の上でない偽の断片 (個 / µm²)", bands)
    axs[1, 1].set_xlim(-0.3, 4.6)
    axs[1, 1].set_ylim(-0.3, max(ff) + 0.4)
    axs[1, 1].set_title("ずれた走査線の帯と、偽の断片（5 枚をまとめた値。基準は 1 本）", fontsize=12, color=INK)
    fig.suptitle("高等植物 TOC・島津の条件で 1 つの因子だけを変えたとき（1 つの値につき合成スキャン 5 枚）",
                 fontsize=12.5, color=INK)
    fig.tight_layout()
    save(fig, "f8_sweeps")


def fig_scan8():
    """At an 8 µm scan the same kind of fibers is mostly lost, drawn as figure 3 is."""
    key = "f9_scan8"
    tag = "hplantTOC_scan_um8_s0"
    check(key, "source", f"{tag} rebuilt and analyzed now (see 'scene {tag}')")
    R = rebuild_scene(tag)
    crop = (560, 860, 380, 680)
    sc = R["score"]
    check(key, "covered fraction of the whole scene", sc["covered_length_nm"] / sc["truth_length_nm"])
    inc = tot = 0
    for f, c in zip(R["scene"].fibers, R["covered"]):
        m = f.inside & (f.x >= crop[0]) & (f.x < crop[1]) & (f.y >= crop[2]) & (f.y < crop[3])
        tot += int(m.sum())
        inc += int((m & c).sum())
    check(key, "covered share of truth points in the crop", inc / max(tot, 1))
    check(key, "pixel size (nm)", R["scene"].nm_per_px)
    fig, bax, tax, rng_ = steps_figure(R, crop, (14, 16.2))
    check(key, "colour ranges: truth/corrected (GUI), input (min-max as GUI01)", rng_)
    shown = mark_steps(bax, R, crop)
    check(key, "false fragments in the crop", len(shown))
    text = ("④の印　水色の破線：正解の繊維のうち、解析が見落とした部分。\n"
            f"　　　　この範囲では、正解の繊維の点のうち解析の断片が覆ったのは {inc / max(tot, 1):.2f} だけです。\n"
            f"　　　　▼（オレンジ）：偽の断片（この範囲に {len(shown)} 個）。")
    tax.text(0.0, 1.0, text, fontsize=14, color=INK, ha="left", va="top", linespacing=1.8, transform=tax.transAxes)
    fig.suptitle(f"走査範囲 8 µm（画素 {R['scene'].nm_per_px:.1f} nm）の画像を、既定の設定で解析して正解と比べる\n"
                 "（高等植物 TOC・島津の条件、シード 0。300 px 四方を切り出し）",
                 fontsize=17, color=INK, x=0.01, ha="left")
    fig.tight_layout(rect=(0, 0, 1, 0.955), h_pad=2.5, w_pad=2.0)
    save(fig, "f9_scan8")


# ----------------------------------------------------------------------------
# Background: real scans and synthetic scenes, read with the same statistics


def robust_sigma(x):
    x = np.asarray(x, float)
    return float(1.4826 * np.median(np.abs(x - np.median(x))))


def row_step(img):
    """The row-to-row step of synthetic_background_match (line_steps)."""
    h, w = img.shape
    yy, xx = np.mgrid[0:h, 0:w].astype(float)
    design = np.column_stack([xx.ravel(), yy.ravel(), np.ones(h * w)])
    coef, *_ = np.linalg.lstsq(design, img.ravel(), rcond=None)
    flat = img - (design @ coef).reshape(h, w)
    top = np.quantile(flat, 0.6, axis=1)
    rows = np.array([np.median(r[r <= t]) for r, t in zip(flat, top)])
    return float(np.median(np.abs(np.diff(rows))))


def bg_metrics(raw, cal, binar):
    """
    The statistics of synthetic_background_match, read the same way on any
    input, plus the spread of what is left after the plane and the quadratic.
    """
    h, w = raw.shape
    yy, xx = np.mgrid[0:h, 0:w].astype(float)
    design = np.column_stack([xx.ravel(), yy.ravel(), np.ones(h * w)])
    coef, *_ = np.linalg.lstsq(design, raw.ravel(), rcond=None)
    plane = (design @ coef).reshape(h, w)
    plane_resid = raw - plane
    xn = xx / (w - 1) * 2 - 1
    yn = yy / (h - 1) * 2 - 1
    terms = np.column_stack([t.ravel() for t in (xn * xn, yn * yn, xn * yn, xn, yn, np.ones_like(xn))])
    qc, *_ = np.linalg.lstsq(terms, plane_resid.ravel(), rcond=None)
    quad = (terms[:, :3] @ qc[:3]).reshape(h, w)
    resid = plane_resid - (terms @ qc).reshape(h, w)
    far5 = ~ndi.binary_dilation(binar, iterations=5)
    far6 = ~ndi.binary_dilation(binar, iterations=6)
    hp = cal - ndi.gaussian_filter(cal, 1.0)
    mad = np.median(np.abs(hp[far6] - np.median(hp[far6])))
    r1 = resid[1:, 1:]
    # Background height of each scan line (row) and each column, from the
    # pixels away from fibers.
    rows = np.array([np.median(v[f]) if f.sum() > 50 else np.nan for v, f in zip(r1, far5)])
    cols = np.array([np.median(v[f]) if f.sum() > 50 else np.nan for v, f in zip(r1.T, far5.T)])
    return dict(
        slope=float(np.hypot(coef[0], coef[1])),
        slope_nm_per_100px=100.0 * float(np.hypot(coef[0], coef[1])),
        plane_p2p_nm=float(plane.max() - plane.min()),
        bowl_nm=float(quad.max() - quad.min()) * (1.0 if qc[0] + qc[1] >= 0 else -1.0),
        row_step_nm=row_step(raw[1:, 1:]),
        white_noise_nm=float(1.4826 * mad / np.sqrt(1 - 1 / np.pi + 1 / (4 * np.pi))),
        spread_after_correction_nm=robust_sigma(cal[far5]),
        resid_spread_nm=robust_sigma(r1[far5]),
        resid_long_spread_nm=robust_sigma(ndi.gaussian_filter(resid, 8.0)[1:, 1:][far5]),
        row_drift_nm=robust_sigma(rows[np.isfinite(rows)]),
        col_drift_nm=robust_sigma(cols[np.isfinite(cols)]),
        resid=resid,
        far=far5,
        rows=rows,
    )


BG_ROWS = [
    ("slope_nm_per_100px", "傾き：最小二乗平面の、いちばん急な向きの勾配 (nm / 100 px)", ".3f"),
    ("bowl_nm", "お椀形：平面を引いた後の 2 次の成分の高低差 (nm、負は下に凸)", ".2f"),
    ("row_step_nm", "走査線間の段差：隣り合う走査線の高さの差の中央値 (nm)", ".3f"),
    ("white_noise_nm", "白色ノイズ：補正後の画像の、画素ごとのばらつきの推定 (nm)", ".3f"),
    ("resid_spread_nm", "補正前の残り：入力から平面と 2 次曲面を引いた残りのばらつき (nm)", ".3f"),
    ("resid_long_spread_nm", "同じ残りを 8 px でぼかした後のばらつき（広い起伏）(nm)", ".3f"),
    ("row_drift_nm", "同じ残りの、走査線ごとの高さ（走査線の中央値）のばらつき (nm)", ".3f"),
    ("col_drift_nm", "同じ残りの、縦の列ごとの高さ（列の中央値）のばらつき (nm)", ".3f"),
    ("spread_after_correction_nm", "補正後の背景のばらつき (nm)", ".3f"),
]


def fig_background():
    """Real scan and synthetic scene s0 of each condition, read with the same statistics."""
    key = "f10_background"
    check(key, "source", "real scans analyzed now; synthetic s0 rebuilt and analyzed now; "
                         "the real-scan statistics compared with synthetic_background_match")
    table, profiles = {}, {}
    fig = plt.figure(figsize=(21, 16))
    gs = fig.add_gridspec(3, 7, width_ratios=[1, 1, 0.05, 0.32, 1, 1, 0.05], wspace=0.06, hspace=0.08,
                          left=0.05, right=0.97, top=0.88, bottom=0.02)
    img_cols, bar_cols = ((0, 1), (4, 5)), (2, 6)
    for r, c in enumerate(COND):
        real = process_real(c)
        R = rebuild_scene(f"{c}_s0")
        mr = bg_metrics(real["raw"], np.asarray(real["data"]["calibrated"], float),
                        np.asarray(real["data"]["binarized"]) > 0)
        ms = bg_metrics(R["loaded"], np.asarray(R["new"]["calibrated"], float),
                        np.asarray(R["new"]["binarized"]) > 0)
        n = g.FIELD_PX
        tilt = mr["slope"] * (n - 1) / float(np.hypot(0.66, 0.34))
        for name, now, rk in (("tilt parameter", tilt, "tilt_nm"), ("bowl", mr["bowl_nm"], "bowl_nm"),
                              ("row step", mr["row_step_nm"], "raw_row_step_nm"),
                              ("white noise", mr["white_noise_nm"], "white_noise_nm"),
                              ("spread after correction", mr["spread_after_correction_nm"], "target_spread_nm")):
            check(key, f"{c} real {name} (now, recorded)", [now, MATCH[f"{c}.{rk}"]],
                  close(now, MATCH[f"{c}.{rk}"], 1e-5, 1e-6))
        cond = g.CONDITIONS[c]
        kw = R["kw"]
        got = [kw["noise_nm"], kw["line_noise_nm"], kw["tilt_nm"], kw["bowl_nm"], kw["roughness_nm"]]
        want = [cond.white_noise_nm, cond.line_noise_nm, cond.tilt_nm, cond.bowl_nm, cond.roughness_nm]
        check(key, f"{c} synthetic render settings (white, line, tilt, bowl, roughness) = condition",
              got, got == want)
        table[c] = {k: [mr[k], ms[k]] for k, _l, _f in BG_ROWS}
        profiles[c] = (mr["rows"], ms["rows"])
        # The plane and quadratic are fitted to every pixel, fibers included;
        # fitted to the pixels away from fibers only, the synthetic line sits at 0.
        h_, w_ = R["loaded"].shape
        yy_, xx_ = np.mgrid[0:h_, 0:w_].astype(float)
        xn_, yn_ = xx_ / (w_ - 1) * 2 - 1, yy_ / (h_ - 1) * 2 - 1
        T_ = np.column_stack([t.ravel() for t in (xn_ * xn_, yn_ * yn_, xn_ * yn_, xn_, yn_, np.ones_like(xn_))])
        far_ = np.zeros((h_, w_), bool)
        far_[1:, 1:] = ms["far"]
        q_, *_ = np.linalg.lstsq(T_[far_.ravel()], R["loaded"].ravel()[far_.ravel()], rcond=None)
        res_ = (R["loaded"].ravel() - T_ @ q_).reshape(h_, w_)[1:, 1:]
        rows_ = [np.median(v[f]) for v, f in zip(res_, ms["far"]) if f.sum() > 50]
        check(key, f"{c} synthetic row-height median, fit on all pixels vs on pixels away from fibers (nm)",
              [float(np.nanmedian(ms["rows"])), float(np.median(rows_))])
        check(key, f"{c} statistics [real, synthetic]", table[c])
        # Same colour range for the two images of each pair, taken from the real one.
        lo, hi = (float(v) for v in np.percentile(mr["resid"][1:, 1:][mr["far"]], (0.5, 99.5)))
        span = max(abs(lo), abs(hi))
        rlo, rhi = -span, 3 * span
        vmin, vmax = gui_range(real["path"])
        pairs = [(mr["resid"][1:, 1:], ms["resid"][1:, 1:], (rlo, rhi),
                  "入力から平面と 2 次曲面を引いたもの"),
                 (np.asarray(real["data"]["calibrated"], float), np.asarray(R["new"]["calibrated"], float),
                  (vmin, vmax), "背景補正した画像（GUI の表示）")]
        for p, (a, b, (v0, v1), what) in enumerate(pairs):
            for q, (im, who) in enumerate(((a, "実際のスキャン"), (b, "合成スキャン（シード 0）"))):
                ax = fig.add_subplot(gs[r, img_cols[p][q]])
                h = ax.imshow(im, cmap="afmhot", vmin=v0, vmax=v1, interpolation="nearest")
                frame(ax, im.shape)
                if r == 0:
                    ax.set_title(who, fontsize=13, color=INK)
                if p == 0 and q == 0:
                    ax.set_ylabel(NAME[c], fontsize=15, color=INK, labelpad=10)
            cax = fig.add_subplot(gs[r, bar_cols[p]])
            cb = fig.colorbar(h, cax=cax)
            cb.set_label("高さ (nm)", fontsize=11)
        check(key, f"{c} colour ranges (residual pair, corrected pair)", [[rlo, rhi], [vmin, vmax]])
    # One header over each pair of columns, placed over the two image axes.
    for p, what in enumerate(("入力から平面と 2 次曲面を引いたもの", "背景補正した画像（GUI の表示と同じ）")):
        x_mid = 0.5 * (gs[0, img_cols[p][0]].get_position(fig).x0 + gs[0, img_cols[p][1]].get_position(fig).x1)
        fig.text(x_mid, 0.925, what, ha="center", va="bottom", fontsize=15, color=INK, fontweight="bold")
    fig.suptitle("実際のスキャンと合成スキャンの背景を、組ごとに同じ色の範囲で並べたもの",
                 fontsize=16, color=INK, x=0.01, ha="left", y=0.985)
    save(fig, "f10_background")

    # The background height of each scan line, real and synthetic, on one axis per condition.
    fig, axs = plt.subplots(1, 3, figsize=(17, 5.2), sharey=False)
    for ax, c in zip(axs, COND):
        a, b = profiles[c]
        ax.plot(a, color=INK, lw=1.2, label="実際")
        ax.plot(b, color=SERIES["hplantTOC"], lw=1.2, label="合成（シード 0）")
        ax.set_title(NAME[c], fontsize=12, color=INK)
        ax.set_xlabel("走査線の番号（画像の上から）")
        ax.set_ylabel("その走査線の背景の高さ (nm)")
        ax.grid(axis="y", color=GRID)
        ax.spines[["top", "right"]].set_visible(False)
        ax.legend(frameon=False, fontsize=10)
        check(key, f"{c} row profile ranges [real, synthetic] (nm)",
              [float(np.nanmax(a) - np.nanmin(a)), float(np.nanmax(b) - np.nanmin(b))])
        check(key, f"{c} median of the row heights [real, synthetic] (nm)",
              [float(np.nanmedian(a)), float(np.nanmedian(b))])
    fig.suptitle("入力から平面と 2 次曲面を引いた残りの、走査線ごとの高さ（繊維から離れた画素の中央値）",
                 fontsize=13, color=INK)
    fig.tight_layout()
    save(fig, "f11_rows")
    (HERE / "background_table.json").write_text(json.dumps(
        dict(rows=[[k, lab, fmt] for k, lab, fmt in BG_ROWS], values=table), ensure_ascii=False, indent=1),
        encoding="utf-8")


def white_estimate(img):
    """The white-noise estimator of bg_metrics, on every pixel of a fiber-free image."""
    hp = img - ndi.gaussian_filter(img, 1.0)
    mad = np.median(np.abs(hp - np.median(hp)))
    return float(1.4826 * mad / np.sqrt(1 - 1 / np.pi + 1 / (4 * np.pi)))


def fig_white_noise():
    """
    Why the white-noise estimate is larger on the synthetic scans than on the
    real ones (no figure; checks only). The background of scene s0 of each
    condition is rendered without fibers, particles and bands, one term at a
    time, and read before and after background correction.
    """
    key = "white_noise_parts"
    check(key, "source", "fiber-free backgrounds of each condition's scene s0, rendered and corrected now")
    far = sf.Centerline(np.array([-1.0e4, -1.0e4 + 10.0]), np.full(2, -1.0e4), np.zeros(0, np.int64),
                        np.zeros(0), "smooth", float("inf"))
    terms = {"white": ("noise_nm",), "line": ("line_noise_nm",), "rough": ("roughness_nm",),
             "all": ("noise_nm", "line_noise_nm", "roughness_nm", "tilt_nm", "bowl_nm")}
    zero = dict(noise_nm=0.0, line_noise_nm=0.0, tilt_nm=0.0, bowl_nm=0.0, roughness_nm=0.0)
    table = json.loads((HERE / "background_table.json").read_text(encoding="utf-8"))["values"]
    for c in COND:
        scene = g.build_scene(spec_of(f"{c}_s0"))
        # One section for the one (empty) line; the line draws nothing.
        kw = dict(scene.render_kwargs, particles=(), glitch_bands=(), sections=(scene.render_kwargs["sections"][0],))
        raw_est, cal_est = {}, {}
        for name, ons in terms.items():
            k = dict(kw, **zero)
            for o in ons:
                k[o] = kw[o]
            raw = np.asarray(sf.render_scan([far], **k).image, float)
            assert float(np.abs(raw - np.asarray(sf.render_scan([far], **k).image, float)).max()) == 0.0
            raw_est[name] = white_estimate(raw[1:, 1:])
            im = ProcessedImage(original_AFM=raw, name=c)
            build_stages(ProcParams()).bg_calibrator(im)
            cal_est[name] = white_estimate(np.asarray(im.calibrated_image, float))
        rss = float(np.hypot(cal_est["white"], cal_est["rough"]))
        # The condition holds the real-scan estimate rounded to four digits.
        check(key, f"{c} set white noise = real-scan estimate (nm)", [kw["noise_nm"], MATCH[f"{c}.white_noise_nm"]],
              close(kw["noise_nm"], MATCH[f"{c}.white_noise_nm"], 1e-3, 0.0))
        check(key, f"{c} estimate of white alone, before correction (nm)", raw_est["white"],
              close(raw_est["white"], kw["noise_nm"], 0.03, 0.0))
        check(key, f"{c} estimate after correction: white, line, rough alone; all terms (nm)",
              [cal_est["white"], cal_est["line"], cal_est["rough"], cal_est["all"]])
        check(key, f"{c} line offsets alone after correction (nm)", cal_est["line"], cal_est["line"] < 1e-3)
        check(key, f"{c} all terms vs root-sum-square of white and rough (nm)", [cal_est["all"], rss],
              close(cal_est["all"], rss, 0.02, 0.0))
        check(key, f"{c} synthetic s0 estimate in the background table (nm)", table[c]["white_noise_nm"][1])


def fig_noise_cover():
    """
    Why the covered share rises with white noise (no figure; checks only):
    the fibers thinner than low_threshold in the white-noise sweep, followed
    through the threshold and the height filter.
    """
    key = "noise_cover"
    check(key, "source", "hplantTOC white_noise sweep, 5 seeds per level, rebuilt and analyzed now")
    summary = {}
    for sc in ("0.5", "1", "2", "4"):
        pts = on_thr = on_before = on_after = covered = 0
        maxima, n_fib = [], 0
        for s in range(5):
            R = rebuild_scene(f"hplantTOC_white_noise_scale{sc}_s{s}")
            seg, heights, scene = R["seg"], R["heights"], R["scene"]
            low = float(seg.low_threshold)
            thr = np.asarray(seg.binary_image) > 0
            before = np.asarray(seg.no_connecting_binary_image) > 0
            after = np.asarray(seg.no_low_binary_image) > 0
            lab, n = ndi.label(before, structure=np.ones((3, 3)))
            comp_max = ndi.maximum(heights, lab, index=np.arange(1, n + 1))
            kept = ndi.maximum(after.astype(np.uint8), lab, index=np.arange(1, n + 1)) > 0
            # The height filter keeps a component exactly when its maximum reaches low_threshold.
            rule = bool(np.array_equal(kept, comp_max >= low))
            check(key, f"scale {sc} seed {s}: kept components = those whose maximum reaches low_threshold",
                  rule, rule)
            for i, f in enumerate(scene.fibers):
                if not f.inside.any() or float(np.median(f.height_nm[f.inside])) >= low:
                    continue
                n_fib += 1
                r = np.clip(np.rint(f.y[f.inside]).astype(int), 0, heights.shape[0] - 1)
                c = np.clip(np.rint(f.x[f.inside]).astype(int), 0, heights.shape[1] - 1)
                pts += r.size
                on_thr += int(thr[r, c].sum())
                on_before += int(before[r, c].sum())
                on_after += int(after[r, c].sum())
                covered += int(R["covered"][i][f.inside].sum())
                maxima += [float(comp_max[k - 1]) for k in sorted(set(int(v) for v in lab[r, c]) - {0})]
        summary[sc] = dict(fibers=n_fib, points=pts, on_threshold=on_thr / pts, before_height_filter=on_before / pts,
                           after_height_filter=on_after / pts, covered=covered / pts,
                           component_max_median=float(np.median(maxima)), components=len(maxima),
                           components_reaching_low=int(sum(m >= low for m in maxima)))
        check(key, f"scale {sc}: fibers thinner than low_threshold", summary[sc])
    check(key, "low_threshold (nm)", low)
    (HERE / "noise_cover.json").write_text(json.dumps(dict(low=low, levels=summary), indent=1), encoding="utf-8")


FIGS = {f.__name__: f for f in (fig_sections, fig_scenes, fig_matching, fig_real_steps,
                                 fig_thickness, fig_kinks, fig_glitch, fig_band_cause, fig_sweeps,
                                 fig_scan8, fig_scan8_cause, fig_background, fig_white_noise,
                                 fig_noise_cover)}

if __name__ == "__main__":
    try:
        for name in sys.argv[1:] or FIGS:
            FIGS[name if name.startswith("fig_") else "fig_" + name]()
    finally:
        write_checks()
