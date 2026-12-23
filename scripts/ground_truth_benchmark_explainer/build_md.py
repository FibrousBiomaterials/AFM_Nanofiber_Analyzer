"""Build the lab-facing explainer of the ground-truth benchmark (Japanese Markdown).

Every number is read from tests/doc_measurements.json (experiments
ground_truth_benchmark and bundled_scene_stats) or from the benchmark's
constants; the figures come from make_figs.py beside this file.

Run from the root of the repository (it writes the Markdown beside itself):
    .venv/Scripts/python.exe scripts/ground_truth_benchmark_explainer/build_md.py
"""
import base64
import json
import sys
from pathlib import Path

sys.path.insert(0, "scripts")
import ground_truth_benchmark as g

HERE = Path(__file__).resolve().parent / "figs"
OUT_DIR = Path(__file__).resolve().parent
OUT = OUT_DIR / "真値ベンチマークの解説.md"

REC = json.load(open("tests/doc_measurements.json", encoding="utf-8"))["experiments"]
V = REC["ground_truth_benchmark"]["values"]
S = REC["bundled_scene_stats"]["values"]
C = ("tunicate", "hplantTOC", "NDTOC")  # the two scans of one specimen side by side
assert set(C) == set(g.CONDITION_ORDER)
NAME = {"hplantTOC": "高等植物 TOC・島津", "tunicate": "チュニケート CNF", "NDTOC": "高等植物 TOC・Bruker"}


def f(x, d=2, sign=False):
    s = f"{x:+.{d}f}" if sign else f"{x:.{d}f}"
    return s.replace("-", "−")


def q(key, d=2, sign=True):
    """Median with quartiles."""
    return (f"{f(V[key + '.median'], d, sign)}<span class='qq'>（{f(V[key + '.q25'], d, sign)}〜"
            f"{f(V[key + '.q75'], d, sign)}）</span>")


def frac(key):
    a, b = V[key]
    return f"{a} / {b}"


def same(levels):
    vals = {f(V[f"sweeps.hplantTOC_{lv}.covered_fraction"]) for lv in levels}
    assert len(vals) == 1, vals
    return vals.pop()


def img(name, alt):
    assert (HERE / f"{name}.png").is_file(), name
    return f'<img src="figs/{name}.png" alt="{alt}">'


def row(label, cell, note=""):
    cells = "".join(f"<td>{cell(c)}</td>" for c in C)
    n = f"<td class='note'>{note}</td>" if note is not None else ""
    return f"<tr><th scope='row'>{label}</th>{cells}{n}</tr>"


m = "main"
head = "<tr><th></th>" + "".join(f"<th>{NAME[c]}</th>" for c in C) + "<th>読み方</th></tr>"
main_rows = "\n".join([
    row("合成スキャンの数", lambda c: V[f"{m}.{c}.scenes"], "条件ごとにシードを変えた 20 枚"),
    row("断片が覆った真値の長さの割合", lambda c: f(V[f"{m}.{c}.covered_fraction"]),
        "1 に近いほど見落としが少ない（下の「丸ごと消える薄い繊維」）"),
    row("真値の上にある断片の長さの割合", lambda c: f(V[f"{m}.{c}.on_truth_fraction"], 3),
        "1 に近いほど偽の断片が少ない（実験 3）"),
    row("高さの誤差 (nm)", lambda c: q(f"{m}.{c}.height_error_nm", 3), "断片の高さ − 描いた断面の高さ"),
    row("高さの相対誤差", lambda c: f(V[f"{m}.{c}.height_error_rel.median"], 3, True),
        "誤差 ÷ 描いた高さ。+0.01 は 1 % 高い"),
    row("見かけ幅の誤差 (nm)", lambda c: q(f"{m}.{c}.width_error_nm", 2), "マイナスは描いたものより狭い"),
    row("断片の見かけ幅 (px)", lambda c: f(V[f"{m}.{c}.fragment_width_px.median"]), "中央値"),
    row("実スキャンの繊維の見かけ幅 (px)", lambda c: f(S[f"{c}.width.analysis_px"], 3),
        "同梱スキャンを既定で解析したときの中央値"),
    row("長さの誤差：両端とも繊維自身の端 (nm)", lambda c: q(f"{m}.{c}.length_error_nm.end+end", 1),
        "1 本の繊維を端から端まで測ったときの誤差"),
    row("長さの誤差：片方が画像の枠 (nm)", lambda c: q(f"{m}.{c}.length_error_nm.end+frame", 1), ""),
    row("長さの誤差：片方が接触域 (nm)", lambda c: q(f"{m}.{c}.length_error_nm.contact+end", 1),
        "繊維の長さの誤差ではない（表の下の注意）"),
    row("長さの誤差：両方が接触域 (nm)", lambda c: q(f"{m}.{c}.length_error_nm.contact+contact", 1),
        "同上"),
    row("内角 150° 未満のキンクで見つかった数", lambda c: frac(f"{m}.{c}.kink_recall.below_150"),
        "見つかった数 / 評価できた数（下の「キンク」）"),
    row("キンクの角度の誤差 (°)", lambda c: q(f"{m}.{c}.kink_angle_error_deg", 1),
        "プラスは内角を大きく（緩く）読む"),
    row("偽のキンク（滑らかな繊維 1 µm あたり）", lambda c: f(V[f"{m}.{c}.false_kinks_per_um.smooth"], 3), ""),
    row("偽の断片（粒子の上でない、1 µm² あたり）",
        lambda c: f(V[f"{m}.{c}.false_fragments_per_um2.elsewhere"]), "実験 3"),
])

import math  # noqa: E402
import measure_docs as md  # noqa: E402  (constants of the experiments that measured the conditions)
import synthetic_fibers as sf  # noqa: E402
import kink_rule_sweep as krs  # noqa: E402

cond_head = "<tr><th></th>" + "".join(f"<th>{NAME[c]}</th>" for c in C) + "</tr>"
SEC_NAME = {
    "round": "円（直径＝厚さ）",
    "rect1.3": "長方形（幅＝厚さ×1.3）", "rect2": "長方形（幅＝厚さ×2）",
    "rect4": "長方形（幅＝厚さ×4）", "rect6": "長方形（幅＝厚さ×6）",
    "para2-60": "平行四辺形（幅＝厚さ×2、底面と側面の角 60°）",
    "para2-75": "平行四辺形（幅＝厚さ×2、底面と側面の角 75°）",
}
for _k, _s in g.SECTION_LEVELS.items():
    if _s.kind == "twisted":
        SEC_NAME[_k] = f"ねじれた長方形（幅＝厚さ×{_s.aspect:g}、半回転 {_s.twist_period_nm:g} nm）"
    else:  # the names above must say what the code draws
        assert {"round": "円", "rectangle": "長方形", "parallelogram": "平行四辺形"}[_s.kind] in SEC_NAME[_k]
        if _s.kind != "round":
            assert f"厚さ×{_s.aspect:g}" in SEC_NAME[_k], _k
        if _s.kind == "parallelogram":
            assert f"{_s.angle_deg:g}°" in SEC_NAME[_k], _k
assert set(SEC_NAME) == set(g.SECTION_LEVELS)
SEC = SEC_NAME


def band_text(c):
    bands = g.CONDITIONS[c].glitch
    if not bands:
        return "なし"
    return "、".join(f"{rows} 行・{f(off, 3, True)} nm" for rows, off in bands) + f"（{len(bands)} 本）"


def w0_nm(c):
    cd = g.CONDITIONS[c]
    return cd.target_width_px * cd.nm_per_px


CD = g.CONDITIONS
cond_rows = "\n".join([
    row("走査範囲", lambda c: f"{CD[c].scan_um:g} µm 四方", None),
    row("画素の大きさ", lambda c: f"{CD[c].nm_per_px:.3f} nm", None),
    row("繊維の厚さの範囲", lambda c: "{}〜{} nm".format(*(f(v, 3) for v in CD[c].height_range_nm)), None),
    row("面積あたりの繊維の長さ", lambda c: f"{f(CD[c].length_density, 3)} µm/µm²", None),
    row("面積あたりの粒子の数", lambda c: f"{CD[c].particle_density:g} 個/µm²", None),
    row("粒子の高さ（10・50・90 パーセンタイル）", lambda c: " / ".join(f(v, 3) for v in CD[c].particle_peak_q10_50_90) + " nm", None),
    row("ずれた走査線の帯", band_text, None),
    row("白色ノイズ", lambda c: f"{f(CD[c].white_noise_nm, 5)} nm", None),
    row("走査線ごとのずれ", lambda c: f"{f(CD[c].line_noise_nm, 5)} nm", None),
    row("傾き", lambda c: f"{CD[c].tilt_nm:g} nm", None),
    row("お椀形の曲がり", lambda c: f"{f(CD[c].bowl_nm, 3, True)} nm", None),
    row("ざらつき", lambda c: f"{f(CD[c].roughness_nm, 3)} nm", None),
    row("実スキャンの見かけ幅 W₀", lambda c: f"{CD[c].target_width_px:g} px（{f(w0_nm(c), 1)} nm）", None),
    row("断面の形", lambda c: SEC[CD[c].section], None),
])
cond_rows_body = "\n".join([
    row("走査範囲", lambda c: f"{CD[c].scan_um:g} µm 四方（{g.FIELD_PX} × {g.FIELD_PX} px）", None),
    row("画素の大きさ", lambda c: f"{CD[c].nm_per_px:.2f} nm", None),
    row("繊維の厚さ", lambda c: "{}〜{} nm".format(*(f(v, 1) for v in CD[c].height_range_nm)), None),
    row("面積あたりの繊維の長さ", lambda c: f"{f(CD[c].length_density, 2)} µm/µm²", None),
    row("1 枚に描く粒子の数", lambda c: f"{int(round(CD[c].particle_density * CD[c].scan_um ** 2))} 個", None),
    row("ずれた走査線の帯", band_text, None),
    row("断面の形", lambda c: SEC[CD[c].section], None),
])
# What one scene of each condition holds, from the rules of build_scene.
# build_scene の規則から、各条件の 1 枚に入るもの。
per_scene_rows = "\n".join([
    row("画像の中の繊維の長さ（これに達するまで繊維を足す）",
        lambda c: f"{f(CD[c].length_density * CD[c].scan_um ** 2, 2)} µm", None),
    row("粒子の数", lambda c: f"{int(round(CD[c].particle_density * CD[c].scan_um ** 2))} 個", None),
    row("キンクどうしの最小の間隔（4 W₀）",
        lambda c: f"{f(g.KINK_SPACING_W * w0_nm(c), 1)} nm", None),
    row("滑らかな繊維の曲線の最小の半径（5 W₀）",
        lambda c: f"{f(g.SMOOTH_RADIUS_MIN_W * w0_nm(c), 1)} nm", None),
])
assert g.KINK_SPACING_W == 4 and g.SMOOTH_RADIUS_MIN_W == 5

# The scene sets, counted from the code.
# 合成スキャンの組をコードから数える。
SETS = g.scene_sets()
N_MAIN, N_SWEEP, N_CTRL = (len(SETS[k]) for k in ("main", "sweeps", "controls"))
assert N_MAIN == len(g.CONDITION_ORDER) * len(g.MAIN_SEEDS)
assert N_SWEEP == sum(len(v) for v in g.SWEEPS.values()) * len(g.SWEEP_SEEDS)
assert N_CTRL == len(g.CONDITION_ORDER) * len(g.CONTROLS) * len(g.SWEEP_SEEDS)
SEEDS_MAIN = f"{min(g.MAIN_SEEDS)}〜{max(g.MAIN_SEEDS)}"
SEEDS_SWEEP = f"{min(g.SWEEP_SEEDS)}〜{max(g.SWEEP_SEEDS)}"
assert list(g.MAIN_SEEDS) == list(range(len(g.MAIN_SEEDS)))
assert list(g.SWEEP_SEEDS) == list(range(len(g.SWEEP_SEEDS)))


def lv(vals, unit="", times=False):
    return "、".join((f"×{v:g}" if times else f"{v:g}{unit}") for v in vals)


SWEEP_TEXT = {
    "section": ("断面の形", "、".join(SEC[k] for k in g.SWEEPS["section"]),
                "公称の探針で描く"),
    "tip_radius_nm": ("探針の先端半径", lv(g.SWEEPS["tip_radius_nm"], " nm"),
                      f"半頂角は {g.TIP_HALF_ANGLE_DEG:g}° のまま。仕様の範囲を超えて振る"),
    "scan_um": ("走査範囲", lv(g.SWEEPS["scan_um"], " µm"),
                f"画素数は {g.FIELD_PX} のままなので画素が "
                + "、".join(f"{v * 1000 / g.FIELD_PX:.2f}" for v in g.SWEEPS["scan_um"])
                + " nm になる。繊維と粒子は面積あたりの量が同じなので、数は面積に比例する"),
    "white_noise_scale": ("白色ノイズ", lv(g.SWEEPS["white_noise_scale"], times=True), "条件の値の倍率"),
    "roughness_scale": ("ざらつき", lv(g.SWEEPS["roughness_scale"], times=True), "条件の値の倍率"),
    "bowl_scale": ("お椀形の曲がり", lv(g.SWEEPS["bowl_scale"], times=True), "条件の値の倍率"),
    "fiber_density_scale": ("繊維の量", lv(g.SWEEPS["fiber_density_scale"], times=True),
                            "面積あたりの繊維の長さの倍率"),
    "particle_density_scale": ("粒子の量", lv(g.SWEEPS["particle_density_scale"], times=True),
                               "面積あたりの粒子の数の倍率"),
    "glitch_bands": ("ずれた走査線の帯の本数", lv(g.SWEEPS["glitch_bands"], " 本"),
                     "1 本は条件と同じ {} 行・{} nm".format(CD["hplantTOC"].glitch[0][0],
                                                       f(CD["hplantTOC"].glitch[0][1], 3, True))),
}
assert set(SWEEP_TEXT) == set(g.SWEEPS)
sweep_rows = "\n".join(
    f"<tr><th scope='row'>{a}</th><td>{b}</td><td class='note'>{n}</td></tr>"
    for a, b, n in (SWEEP_TEXT[k] for k in g.SWEEPS))
CTRL_TEXT = {
    "background_only": "繊維も粒子も描かない（背景と、条件にあれば帯だけ）",
    "background_particles": "繊維を描かず、粒子は描く",
    "smooth_only": "繊維はすべてキンクの無い滑らかな繊維にし、粒子は描かない",
}
assert set(CTRL_TEXT) == set(g.CONTROLS)
# The drawing rules the text states, checked against the code that draws.
# 本文が述べる描き方の規則を、描くコードと照らし合わせる。
assert g.P_KINKED == 0.5 and g.SMOOTH_P_STRAIGHT == 0.3 and g.PIECE_OVERLAP_FRACTION == 0.2
assert g.CONTACT_FACTOR == 1.0 and g.BUNDLE_SHIFT_PX == 1.5 and g.GLITCH_EDGE_ROWS == 10
KINK_MEAN_NM = 1000.0 / g.KINK_RATE_PER_UM
BGM = md.BG_MATCH_ROUGHNESS_NM
assert all(abs(b - BGM[1] * i) < 1e-12 for i, b in enumerate(BGM))
assert krs.BACKGROUND["roughness_corr_nm"] == g.ROUGHNESS_CORR_NM
assert krs.BACKGROUND["roughness_hurst"] == g.ROUGHNESS_HURST
WN_FACTOR = math.sqrt(1 - 1 / math.pi + 1 / (4 * math.pi))
N_FAILED = sum(v for k, v in V.items() if k.endswith(".failed"))
ctrl_items = "\n    ".join(f"<li>{CTRL_TEXT[k]}</li>" for k in g.CONTROLS)
TAG_EX = [g.SceneSpec("hplantTOC", 0).tag,
          g.SceneSpec("hplantTOC", 3, (("tip_radius_nm", 20.0),)).tag,
          g.SceneSpec("hplantTOC", 0, (("section", "twist2-p150"),)).tag,
          g.SceneSpec("NDTOC", 4, (), "smooth_only").tag]
RUN_WORKERS = 3  # default of `run --workers` in ground_truth_benchmark.main
assert "\"--workers\", type=int, default=3" in Path("scripts/ground_truth_benchmark.py").read_text(encoding="utf-8")

# Checks and the background table written by make_figs.py in the run that drew the figures.
CK = json.loads((HERE / "checks.json").read_text(encoding="utf-8"))
BG = json.loads((HERE / "background_table.json").read_text(encoding="utf-8"))
S3 = CK["scene hplantTOC_s0"]
assert S3["text input identical to the scored run"] and S3["calibrated identical to the scored run"]
assert S3["binarized identical to the scored run"] and S3["score identical to the scored run"]
DEV3 = S3["input = objects + background (max abs, nm)"]
GL = CK["f7_glitch"]["false fragments: distance of median row from a band (px)"]
_A = CK["f3_matching"]["missed fiber 4, component 0: below low_threshold and removed by it"]
assert abs(_A["max_height_nm"] - V["traced.hplantTOC_s0.fiber4.max_height_nm"]) < 1e-5
RS = CK["f3b_real_steps"]
RB = RS["displaced scan lines (bundle rows) and their offset (nm)"]
RBC = RS["binarized components whose median row is within 3 px of a displaced line"]
assert len(RBC) == 1 and max(r for r, _o in RB) - min(r for r, _o in RB) == len(RB) - 1
BC = CK["f7b_band_cause"]
BCB = BC["bands: first raw row, stop raw row, offset (nm)"]
assert len({o for _a, _b, o in BCB}) == 1
SC8 = json.loads((HERE / "scan8_table.json").read_text(encoding="utf-8"))
WN = CK["white_noise_parts"]
NC = json.loads((HERE / "noise_cover.json").read_text(encoding="utf-8"))
NCL = NC["levels"]
NCK = ("0.5", "1", "2", "4")
assert len({(NCL[k]["fibers"], NCL[k]["points"]) for k in NCK}) == 1
assert len({f"{NCL[k]['on_threshold']:.2f}" for k in NCK}) == 1
NCX = {"0.5": "条件の値の半分", "1": "条件の値", "2": "2 倍", "4": "4 倍"}
assert NC["low"] == V["traced.hplantTOC_s0.fiber4.low_threshold_nm"]


def wn(c, i):
    """White-noise estimate after correction: 0 white, 1 line, 2 rough, 3 all terms."""
    return WN[f"{c} estimate after correction: white, line, rough alone; all terms (nm)"][i]


assert max(wn(c, 1) for c in C) < 1e-16


def wrange(vals, d=3):
    vals = sorted(vals)
    return f"{vals[0]:.{d}f}〜{vals[-1]:.{d}f}"


def bgv(k, c, i, fmt=".2f"):
    return format(BG["values"][c][k][i], fmt).replace("-", "−")


bg_head = ("<tr><th></th>" + "".join(f"<th>{NAME[c]}<br>実際 / 合成</th>" for c in C) + "</tr>")
bg_rows = "\n".join(
    f"<tr><th scope='row'>{lab}</th>"
    + "".join(f"<td>{bgv(k, c, 0, fmt)} / {bgv(k, c, 1, fmt)}</td>" for c in C) + "</tr>"
    for k, lab, fmt in BG["rows"])


def rng(k, i, fmt=".2f"):
    vals = sorted(BG["values"][c][k][i] for c in C)
    return f"{format(vals[0], fmt)}〜{format(vals[-1], fmt)}"


SCAN8_LABEL = {"hplantTOC_s0": "2 µm（1.95 nm）", "hplantTOC_scan_um4_s0": "4 µm（3.91 nm）",
               "hplantTOC_scan_um8_s0": "8 µm（7.81 nm）"}
for _k, _v in SCAN8_LABEL.items():
    assert _v.startswith(f"{SC8[_k]['pixel_nm'] * 1024 / 1000:g} µm（{SC8[_k]['pixel_nm']:.2f} nm）"), (_k, _v)
scan8_rows = "\n".join(
    f"<tr><th scope='row'>{SCAN8_LABEL[k]}</th><td>{SC8[k]['centerline_pixels']}</td>"
    + "".join(f"<td>{n}</td>" for n in SC8[k]["counts"]) + "</tr>"
    for k in SCAN8_LABEL)

ctl_rows = "\n".join(
    f"<tr><th scope='row'>{NAME[c]}</th>"
    f"<td>{f(V[f'controls.{c}_background_only.false_fragments_per_um2.elsewhere'])}</td>"
    f"<td>{f(V[f'controls.{c}_background_particles.false_fragments_per_um2.on_particle'])}</td>"
    f"<td>{f(V[f'controls.{c}_background_particles.false_fragments_per_um2.elsewhere'])}</td></tr>"
    for c in C)


# The text says the smooth-only controls gave no false kink at all.
# 本文は、滑らかな繊維だけの対照で偽のキンクが 1 つも出なかったと書く。
assert all(V[f'controls.{c}_smooth_only.false_kinks_per_um.smooth'] == 0 for c in C)
# Where the synthetic tunicate line of the row-height figure sits, fitted on
# all pixels and on the pixels away from fibers only (make_figs.fig_background).
# 走査線ごとの高さの図で、合成チュニケートの線の位置（全画素に当てはめた場合と、繊維から離れた画素だけの場合）。
ROWOFF = CK["f10_background"]["tunicate synthetic row-height median, fit on all pixels vs on pixels away from fibers (nm)"]
assert ROWOFF[0] < -0.1 and abs(ROWOFF[1]) < 0.005
tr = "traced.hplantTOC_s0.fiber4"
tn = "traced.NDTOC_s0.fiber18"
sw = "sweeps.hplantTOC_"

html = f"""<!DOCTYPE html>
<html lang="ja">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>真値ベンチマークの解説：合成スキャンで解析の正確さを確かめる</title>
<style>
  :root {{
    color-scheme: light;
    --ground: #FBF9F6; --surface: #F3EEE7; --surface-2: #EBE3D8;
    --ink: #241E18; --ink-soft: #6B6158; --rule: #DCD3C6;
    --accent: #A85F1E; --accent-soft: #F1E1CD;
    --good: #2C6A5D; --good-soft: #DAEAE4; --bad: #9C3521; --bad-soft: #F6DFD8;
    --font-display: "Hiragino Mincho ProN", "Yu Mincho", YuMincho, "Noto Serif JP", Georgia, serif;
    --font-body: "Hiragino Sans", "Yu Gothic", YuGothic, Meiryo, "Noto Sans JP", system-ui, sans-serif;
    --font-mono: ui-monospace, SFMono-Regular, Consolas, Menlo, monospace;
  }}
  body {{ background: var(--ground); color: var(--ink); font-family: var(--font-body);
         font-size: 17px; line-height: 1.9; margin: 0; }}
  .page {{ max-width: 60rem; margin-inline: auto; padding: 4rem 1.5rem 6rem;
          display: flex; flex-direction: column; gap: 3.2rem; }}
  .col {{ max-width: 40rem; margin-inline: auto; width: 100%;
         display: flex; flex-direction: column; gap: 1.1rem; }}
  .masthead {{ padding-bottom: 2rem; border-bottom: 1px solid var(--rule); }}
  .kicker {{ font-family: var(--font-mono); font-size: 0.72rem; letter-spacing: 0.16em;
            color: var(--accent); margin: 0; }}
  h1 {{ font-family: var(--font-display); font-size: clamp(1.8rem, 4.5vw, 2.5rem); line-height: 1.45;
       font-weight: 600; margin: 0.3rem 0 0; }}
  .standfirst {{ color: var(--ink-soft); margin: 0.6rem 0 0; }}
  h2 {{ font-family: var(--font-display); font-size: 1.55rem; line-height: 1.55; font-weight: 600;
       margin: 0; }}
  h2 .no {{ font-family: var(--font-mono); font-size: 0.85rem; color: var(--accent);
           display: block; letter-spacing: 0.12em; }}
  h3 {{ font-family: var(--font-display); font-size: 1.12rem; font-weight: 600; margin: 0.6rem 0 0; }}
  p, ul, ol {{ margin: 0; }}
  li {{ margin: 0.25rem 0; }}
  strong {{ font-weight: 600; color: var(--accent); }}
  code {{ font-family: var(--font-mono); font-size: 0.86em; background: var(--surface-2);
         padding: 0.1em 0.4em; border-radius: 3px; }}
  section {{ display: flex; flex-direction: column; gap: 1.4rem; }}
  figure {{ margin: 0; display: flex; flex-direction: column; gap: 0.8rem; }}
  figure img {{ width: 100%; height: auto; background: #fff; border: 1px solid var(--rule);
               border-radius: 4px; }}
  figcaption {{ font-size: 0.9rem; color: var(--ink-soft); max-width: 44rem; margin-inline: auto;
               line-height: 1.75; }}
  figcaption b {{ color: var(--ink); }}
  table.figmap tbody th {{ min-width: 0; white-space: nowrap; }}
  figcaption .stage {{ display: block; font-size: 0.8rem; color: var(--accent); font-weight: 600; margin-bottom: 0.2rem; }}
  .table-scroll {{ overflow-x: auto; border: 1px solid var(--rule); border-radius: 4px;
                  background: var(--surface); }}
  table {{ border-collapse: collapse; width: 100%; font-size: 0.92rem; }}
  th, td {{ text-align: left; padding: 0.55rem 0.9rem; border-bottom: 1px solid var(--rule);
           vertical-align: top; }}
  thead th {{ background: var(--surface-2); font-size: 0.8rem; color: var(--ink-soft); font-weight: 600;
             word-break: keep-all; }}
  figure.wide {{ width: min(60rem, calc(100vw - 3rem)); align-self: center; }}
  tbody th {{ font-weight: 600; min-width: 8rem; }}
  td {{ font-variant-numeric: tabular-nums; }}
  td.note {{ color: var(--ink-soft); font-size: 0.84rem; min-width: 9rem; }}
  .qq {{ color: var(--ink-soft); font-size: 0.84em; display: block; white-space: nowrap; }}
  tbody tr:last-child th, tbody tr:last-child td {{ border-bottom: none; }}
  .callout {{ border-left: 3px solid var(--accent); background: var(--accent-soft);
             padding: 1rem 1.25rem; border-radius: 0 4px 4px 0; display: flex;
             flex-direction: column; gap: 0.5rem; }}
  .callout .h {{ font-family: var(--font-display); font-weight: 600; }}
  .callout.good {{ border-color: var(--good); background: var(--good-soft); }}
  .callout.bad {{ border-color: var(--bad); background: var(--bad-soft); }}
  dl.terms {{ display: grid; grid-template-columns: max-content 1fr; gap: 0.45rem 1.2rem; margin: 0; }}
  dl.terms dt {{ font-weight: 600; }}
  dl.terms dd {{ margin: 0; color: var(--ink); }}
  .toc ol {{ padding-left: 1.4rem; }}
  footer {{ font-size: 0.85rem; color: var(--ink-soft); border-top: 1px solid var(--rule);
           padding-top: 1.5rem; }}
</style>
</head>
<body>
<div class="page">

<header class="masthead col">
  <p class="kicker">GROUND-TRUTH BENCHMARK · 2026-12-22 記録</p>
  <h1>合成スキャンで、解析の正確さを確かめた実験</h1>
  <p class="standfirst">正解の分かっている繊維を描いた AFM 画像を作り、このソフトの既定の設定で解析して答え合わせをしました。
  何をどう確かめ、何が分かり、何に気を付けて使えばよいかを、研究室の人向けにまとめます。</p>
</header>

<section class="col">
  <div class="callout">
    <p class="h">先に結論</p>
    <ul>
      <li><strong>高さはほぼ正確</strong>：断片の高さの誤差は、3 つの条件の中央値で
        {f(V['main.hplantTOC.height_error_nm.median'], 3, True)}〜{f(V['main.NDTOC.height_error_nm.median'], 3, True)} nm でした。</li>
      <li><strong>繊維を端から端まで測った長さ</strong>の誤差は中央値で
        {f(V['main.NDTOC.length_error_nm.end+end.median'], 1, True)}〜{f(V['main.tunicate.length_error_nm.end+end.median'], 1, True)} nm でした。</li>
      <li><strong>内角 150° 未満のキンク</strong>は 3 つの条件とも 9 割以上が見つかりました。角度は真値より約 2° 大きく（緩く）読まれます。</li>
      <li><strong>薄い繊維は丸ごと消える</strong>ことがあります。最大の高さが <code>low_threshold</code>（既定 1.8 nm）に届かない繊維は、高さフィルタで消えます（実験 2）。</li>
      <li><strong>ずれた走査線の帯</strong>は偽の断片を生みます（実験 3）。</li>
      <li><strong>画素が粗すぎると</strong>、画像に見えている繊維もほとんど報告されません。高等植物 TOC 程度の繊維を 1024 px・8 µm 四方で撮った場合がそうでした（実験 4）。</li>
    </ul>
  </div>
  <p>正式な記録は <code>docs/validation.ja.md</code> の §7（英語版は <code>docs/validation.md</code> §7）です。
  この文書の数値はすべて、そこで引用しているのと同じ記録（<code>tests/doc_measurements.json</code> の実験
  <code>ground_truth_benchmark</code>）から取っています。コミットは <code>96410ea</code> です。</p>
</section>

<section class="col toc">
  <h2>目次</h2>
  <ol>
    <li>何のための実験か</li>
    <li>言葉の意味</li>
    <li>共通の手順①：合成スキャンの描き方</li>
    <li>共通の手順②：解析と答え合わせの方法</li>
    <li>実験 1：合成スキャンは実スキャンに似ているか</li>
    <li>実験 2：実スキャンの条件で、どれだけ正確に測れるか</li>
    <li>実験 3：描いていない繊維やキンクを見つけてしまうか</li>
    <li>実験 4：どんな条件まで成り立つか</li>
    <li>この実験が示さないこと</li>
    <li>使うときの注意のまとめ</li>
    <li>再現のための詳細</li>
  </ol>
</section>

<section class="col">
  <h2><span class="no">1</span>何のための実験か</h2>
  <p>このソフトを論文（JOSS）として出すにあたり、「解析が正しく測れている」ことを示す必要があります。
  ところが実際の AFM 画像では、繊維の本当の高さや長さ、キンクの本当の角度は誰にも分かりません。
  そこで、<strong>正解（真値）を自分で決めて描いた画像</strong>を作り、ソフトに既定の設定で解析させて、答え合わせをしました。</p>
  <p>どの実験も、次の共通の手順で進めます。</p>
  <ol>
    <li>同梱の 3 枚の実スキャンから、繊維の厚さや量、粒子、背景の乱れ方を測り、合成スキャンの描き方（条件）を 3 つ決める（3 章）。</li>
    <li>条件ごとに、繊維の位置・形・厚さを乱数で決めて合成スキャンを描く。描いた繊維はすべて正解として残る（3 章）。</li>
    <li>合成スキャンを既定の設定で解析し、報告された繊維を正解と照らし合わせて採点する（4 章）。</li>
  </ol>
  <p>この手順で、次の 4 つの実験をしました。各実験の章は、目的、使った合成スキャン、結果の図と表、分かったことの順に書いています。</p>
  <div class="table-scroll"><table>
    <thead><tr><th>実験</th><th>確かめること</th><th>使った合成スキャン</th></tr></thead>
    <tbody>
      <tr><th scope="row">実験 1（5 章）</th><td>合成スキャンが、背景と繊維の写り方で実スキャンに似ているか。ほかの実験の結果を実スキャンに当てはめてよいかの前提です。</td><td class="note">各条件のシード 0 を同梱の 3 枚と比べる（繊維の写る幅は基本の組の全 {N_MAIN} 枚）</td></tr>
      <tr><th scope="row">実験 2（6 章）</th><td>実スキャンの条件で、高さ・長さ・見かけ幅・キンクがどれだけ正確に測れ、繊維をどれだけ見落とすか</td><td class="note">基本の組 {N_MAIN} 枚</td></tr>
      <tr><th scope="row">実験 3（7 章）</th><td>描いていない繊維やキンクを、どれだけ見つけてしまうか</td><td class="note">対照 {N_CTRL} 枚と、帯の本数の掃引</td></tr>
      <tr><th scope="row">実験 4（8 章）</th><td>探針や画素の大きさ、ノイズなどを変えたとき、結果がどこまで保たれるか</td><td class="note">掃引 {N_SWEEP} 枚</td></tr>
    </tbody>
  </table></div>
  <p>実験の進め方では、次の 3 つを守りました。</p>
  <ul>
    <li><b>合格・不合格の線を引かない</b>：「誤差が○ nm 以下なら合格」という線は、結果を見てから決めると、
      結果に合わせた線になってしまいます。代わりに、精度の表と、それが成り立つ条件の範囲を示します。</li>
    <li><b>設計を先に固定する（事前登録）</b>：描き方と採点の方法を、最初の結果を出す前にコミットしました（<code>d267123</code>）。
      最初の実行の後に変えたのは 2 点だけで、どちらも採点の数値を変えていません（3 章の最後）。</li>
    <li><b>実スキャンに合うように調整しない</b>：合成の繊維は実スキャンの繊維より細く写りますが（実験 1）、
      探針の大きさなどを動かして合わせることはしていません。それをすると、結果に合わせて実験の前提を変えることになるためです。
      どこまで変えれば合うかは、実験 4 で示します。</li>
  </ul>
</section>

<section class="col">
  <h2><span class="no">2</span>言葉の意味</h2>
  <dl class="terms">
    <dt>真値</dt><dd>合成スキャンを描くときに決めた正解。繊維の中心線の位置、高さ、見かけ幅、キンクの位置と角度です。</dd>
    <dt>断片</dt><dd>解析が報告した繊維の 1 本 1 本。GUI03・GUI04 と同じ測定コード（<code>measure.measure_bundle</code>）で測った、
      連結する前のものです。交差で切れた繊維は、切れたまま別々の断片になります。</dd>
    <dt>見かけ幅 W</dt><dd>画像の上で、繊維の高さの半分の位置で測った幅。探針の先には大きさがあるので、繊維は実際の幅より広く写ります（図 1）。</dd>
    <dt>接触域</dt><dd>2 本の繊維が、2 本の見かけ幅の和より近づくところ。交差や接近のところです。</dd>
    <dt>キンク・内角</dt><dd>繊維が折れ曲がった点と、そこで 2 本の直線がなす角度。180° がまっすぐで、小さいほど鋭く折れています。
      このソフトは既定で、内角 150° 未満（<code>kinkangle_deg</code>）の曲がりをキンクとします。</dd>
    <dt>覆われた割合</dt><dd>描いた繊維の長さのうち、断片が覆った部分の割合。見落としが無ければ 1 です。</dd>
    <dt>偽の断片</dt><dd>描いた繊維のどれにも当たらない断片。繊維を描いていない所に、解析が繊維を見つけてしまったものです。</dd>
    <dt>シード</dt><dd>乱数の種。シードを変えると、繊維の数・位置・形が変わります。同じ条件・同じシードなら、何度描いても同じ合成スキャンになります。</dd>
    <dt>基本の組</dt><dd>3 つの条件をそのまま、条件ごとにシードを変えて {len(g.MAIN_SEEDS)} 枚ずつ描いた {N_MAIN} 枚。</dd>
    <dt>掃引</dt><dd>1 つの因子（探針の大きさ、ノイズの強さなど）だけを段階的に変えて、結果がどう変わるかを見ること。</dd>
    <dt>対照</dt><dd>繊維を描かない合成スキャンや、キンクのある繊維を描かない合成スキャン。偽の断片や偽のキンクがどれだけ出るかを見るためのものです。</dd>
  </dl>
</section>

<section class="col">
  <h2><span class="no">3</span>共通の手順①：合成スキャンの描き方</h2>
  <p>この章では、どの実験にも共通する描き方を説明します。各実験で何を変えたかは、それぞれの章に書きます。
  乱数の引き方や式など、同じものを描き直すのに要る細かい規則は 11 章にまとめました。</p>

  <h3>実スキャンに合わせた 3 つの条件</h3>
  <p>同梱のスキャンは 3 枚ですが、試料は 2 種類です。チュニケート CNF が 1 枚と、高等植物 TOC が 2 枚です。
  高等植物 TOC の 2 枚は同じ分散液を測ったもので、違うのは AFM だけです。1 枚は島津の AFM、もう 1 枚は Bruker の AFM で撮りました。
  この文書では、この 2 枚に合わせた条件を「高等植物 TOC・島津」「高等植物 TOC・Bruker」と呼びます。</p>
  <p>3 枚のそれぞれを既定の設定で解析し、繊維の厚さの範囲、面積あたりの繊維の長さ、粒子の数と高さ、ずれた走査線の帯、背景の乱れ方を測りました。
  合成スキャンは、これらを実スキャンにそろえて描きます。主な値は次のとおりです。</p>
  <div class="table-scroll"><table>
    <thead>{cond_head}</thead>
    <tbody>{cond_rows_body}</tbody>
  </table></div>
  <p>ここで測った値は、実スキャンを解析した結果なので、解析そのものの誤差を含みます。合成スキャンの混み具合や厚さを実スキャンに近づけるための目安で、実スキャンの正解ではありません。</p>

  <h3>繊維の描き方</h3>
  <ul>
    <li><b>キンクのある繊維</b>（半分）：まっすぐな部分をキンクでつないだ繊維です。キンクの内角は {g.KINK_INTERIOR_RANGE_DEG[0]:g}〜{g.KINK_INTERIOR_RANGE_DEG[1]:g}° から一様に選び、
      キンクどうしは、実スキャンの繊維の見かけ幅の {g.KINK_SPACING_W:g} 倍以上離します。</li>
    <li><b>キンクの無い繊維</b>（残りの半分）：直線とゆるい弧をつないだ、なめらかな繊維です。</li>
    <li><b>長さ・位置・向き・厚さ</b>：長さは {g.FIBER_LENGTH_MIN_NM:g} nm から走査範囲の幅まで、始点と向きは無作為に、厚さは表の範囲から選びます。
      繊維どうしを避けずに置くので、交差したり、画像の枠からはみ出したりします。</li>
    <li><b>本数</b>：画像の中の繊維の長さの合計が、実スキャンの面積あたりの長さに達するまで足します。</li>
  </ul>
  <p>粒子は球として描き、高さの分布を実スキャンの粒子にそろえます。</p>

  <h3>背景の描き方</h3>
  <p>描いた繊維と粒子に、次の 6 つの乱れを足します。強さはどれも実スキャンから測った値です。</p>
  <ul>
    <li><b>傾き</b>：画像全体が一方に傾いた平面</li>
    <li><b>お椀形の曲がり</b>：中央がへこむ、またはふくらむ、なだらかな曲面</li>
    <li><b>ざらつき</b>：基板の細かな凹凸</li>
    <li><b>走査線ごとのずれ</b>：走査線 1 本ごとに、高さが少しずつ上下にずれる</li>
    <li><b>ずれた走査線の帯</b>：続けて数本の走査線が、まとめて数 nm ずれる（表の「ずれた走査線の帯」）</li>
    <li><b>白色ノイズ</b>：画素ごとにばらばらな細かい雑音</li>
  </ul>
  <p>ざらつきの強さだけは実スキャンから直接は測れないので、解析で背景を補正した後の背景のばらつきが、実スキャンと同じになる強さを選びました。
  そのため補正した後の背景のばらつきは実スキャンと同じですが、<b>補正する前の背景の起伏は、合成のほうが実スキャンよりずっと小さく</b>なっています（実験 1）。</p>

  <h3>探針と、繊維の断面の形</h3>
  <p>探針は、研究室で使っているカンチレバー Olympus OMCL-AC240TS-C3 の公称値で描きました。
  先端半径 {g.NOMINAL_TIP_RADIUS_NM:g} nm（仕様の範囲 {g.NOMINAL_TIP_RANGE_NM[0]:g}〜{g.NOMINAL_TIP_RANGE_NM[1]:g} nm）、円錐の半頂角 {g.TIP_HALF_ANGLE_DEG:g}° です（メーカーの仕様書 Ver.1.2、2009-11-16）。
  先が丸く太さがあるので、細い繊維でも画像の上では幅が広く写ります。</p>
  <p>繊維の断面は円ではなく角のある形にしました。数 nm の厚さのセルロースナノファイバーは、幅が厚さより広いと報告されているためです。
  高等植物 TOC の 2 つの条件では、広い面を下にした、幅が厚さの 1.3 倍の長方形にしました。
  これは Jiang, Han and Hsieh (2013, <i>RSC Adv.</i> 3(30), 12366–12375) が、TEMPO 酸化した稲わらのナノフィブリルについて
  「TEM で測った幅 ÷ AFM で測った厚さ」として報告した 1.24〜1.38 の中ほどの値です。
  チュニケートの条件は、幅が厚さの 2 倍で、底面と側面の角が 60° の平行四辺形にしました。この 2 つの数値の出典は見つかっていません。
  断面は繊維の全長で同じです。</p>
  <figure>
    {img("f1_sections", "断面の形と探針が描く高さ")}
    <figcaption><b>図 1　断面（灰色）と、探針がその上をなぞったときに描かれる高さ（青）。</b>
    合成スキャンは使わず、計算だけで描いた図です。厚さは各条件の範囲の中ほどの値です。見かけ幅 W（半分の高さでの幅）は、断面そのものの幅よりずっと広くなります。
    採点では、断片の見かけ幅をこの W と比べます。</figcaption>
  </figure>

  <h3>描いた合成スキャンの枚数</h3>
  <div class="table-scroll"><table>
    <thead><tr><th>組</th><th>中身</th><th>枚数</th><th>使った実験</th></tr></thead>
    <tbody>
      <tr><th scope="row">基本の組</th><td>3 つの条件そのまま。条件ごとにシードを変えて {len(g.MAIN_SEEDS)} 枚</td><td>{N_MAIN}</td><td>実験 1・2</td></tr>
      <tr><th scope="row">掃引</th><td>{NAME[g.SWEEP_BASE]}の条件から、1 つの因子だけを変える。1 つの値につき {len(g.SWEEP_SEEDS)} 枚</td><td>{N_SWEEP}</td><td>実験 4（帯の本数は実験 3 でも）</td></tr>
      <tr><th scope="row">対照</th><td>3 つの条件それぞれで、3 種類を {len(g.SWEEP_SEEDS)} 枚ずつ</td><td>{N_CTRL}</td><td>実験 3</td></tr>
    </tbody>
  </table></div>
  <p>全部で {N_MAIN + N_SWEEP + N_CTRL} 枚です。どの組でも、シードは 1 つも除かず、解析や採点が失敗した合成スキャンは失敗として記録しました（失敗は {N_FAILED} 枚でした）。</p>

  <h3>最初の実行の後に変えた 2 点</h3>
  <ul>
    <li>繊維を 1 本も描かない対照が、描画のプログラムが中心線を 1 本以上必要とするために失敗しました。
      画像の外に、何も写らない中心線を 1 本置くようにしました。</li>
    <li>最初の結果で繊維が丸ごと消えているのが見えたので、繊維ごとの厚さと覆われた点の数も記録するようにしました（実験 2 の厚さ別の数値のため）。
      ほかの数値は変えていません。</li>
  </ul>
</section>

<section class="col">
  <h2><span class="no">4</span>共通の手順②：解析と答え合わせの方法</h2>
  <p>各合成スキャンを、GUI01 と同じ解析の関数（<code>pipeline.process_file</code>）に既定の設定で渡して解析し、
  GUI03・GUI04 と同じ測定コードで断片を測ります。GUI04 の除外や連結はしないので、交差で切れた繊維は切れたままの断片として採点します。</p>
  <p>答え合わせは次の 5 つです。それぞれの厳密な規則は 11 章にあります。</p>
  <ol>
    <li><b>断片がどの繊維のものかを決める</b>：断片の中心線が、ある描いた繊維の中心線に沿って、その繊維の見かけ幅の半分（最低 {g.MATCH_TOL_MIN_PX:g} px）以内を通っていれば、その繊維の断片とします。
      どの繊維にも当たらなければ偽の断片です。</li>
    <li><b>覆われた部分を数える</b>：描いた繊維の中心線のうち、その繊維の断片が同じ距離以内を通る部分を「覆われた」とします。</li>
    <li><b>高さと見かけ幅を比べる</b>：断片の高さ（中心線に沿った高さの中央値）を描いた断面の高さと、断片の見かけ幅を図 1 の W と比べます。</li>
    <li><b>長さを比べる</b>：描いた繊維を、画像の枠と接触域のところで区間に切ります。
      1 つの断片が 1 つの区間だけに重なり、その区間にもその断片だけが重なるときに限り、断片の長さを区間の長さと比べます。
      長さの誤差は、区間の端がどこか（繊維自身の端・画像の枠・接触域）で分けて集計します。</li>
    <li><b>キンクを対応させる</b>：描いたキンクから見かけ幅 1 本分以内に、その繊維の断片のキンクがあれば「見つかった」とします（1 対 1）。
      接触域の近くにある描いたキンクと、断片が覆っていない所のキンクは、評価から外して別に数えます。対応しなかった断片のキンクは偽のキンクです。</li>
  </ol>
  <p>結果は条件ごとに、その条件の合成スキャンをまとめて集計します。誤差は中央値と四分位（真ん中の半分が入る範囲）で、割合は長さや数を全部足してから割ります。</p>
  <p>1 枚の合成スキャンを、描くところから採点するところまで追ったのが図 2 です。</p>
  <figure class="wide">
    {img("f3_matching", "真値と断片の重ね合わせ")}
    <figcaption><b>図 2　1 枚の合成スキャンでの、描くところから採点するまでの流れ（①→⑤。基本の組、{NAME['hplantTOC']}、シード 0）。</b>
    ①〜③が描く段階、④⑤が解析と採点の段階です。①〜⑤は、図を作るスクリプトの中で最初から作り直したものです。③は①と②の和そのもので（差の最大は {DEV3:.1e} nm、計算の丸め誤差）、
    ③の入力ファイルと④⑤の解析結果は、採点に使ったものとバイト単位・画素単位で同じです。
    ⑤の印 a（見落とした繊維）と b（偽の断片）の説明は、図の右下にあります（見落としは実験 2、偽の断片は実験 3 で調べています）。
    偽の断片が出た所は、③では一様な黒い線に見える帯が、④では切れ切れに明るくなっています。その理由は実験 3 の図 10 で示します。
    色の範囲は、②③が画像の最小〜最大（GUI01 が入力画像を表示するときと同じ決め方）、①④が GUI03・GUI05 と同じ決め方です。
    採点は⑤をさらに細線化して得た断片の中心線で行うので（上の手順 1〜5）、⑤は採点の結果そのものではありません。</figcaption>
  </figure>
</section>

<section class="col">
  <h2><span class="no">5</span>実験 1：合成スキャンは実スキャンに似ているか</h2>
  <p class="h">目的</p>
  <p>ほかの実験の結果を実スキャンに当てはめてよいかは、合成スキャンが実スキャンにどれだけ似ているかで決まります。
  そこで、合成スキャンを同梱の 3 枚と、見た目、解析の各段階、背景の乱れ方、繊維の写る幅で比べました。</p>
  <p class="h">使った合成スキャン</p>
  <p>各条件のシード 0 の 1 枚ずつ（基本の組の一部）です。繊維の写る幅だけは、基本の組の全 {N_MAIN} 枚の断片で比べました。</p>

  <h3>見た目と、解析の各段階</h3>
  <figure class="wide">
    {img("f2_scenes", "実スキャンと合成スキャンの比較")}
    <figcaption><b>図 3　実際のスキャン（上）と、同じ条件で描いた合成スキャン（下、シード 0）。</b>
    どちらも解析で背景を補正した後の高さ画像で、GUI と同じ afmhot の色で、色の範囲も GUI と同じ決め方（<code>compute_auto_vrange</code>）で画像ごとに決めています。
    合成スキャンの背景には、実スキャンにある短い筋やくぼみのような模様はありません。</figcaption>
  </figure>
  <p>図 2 と同じ処理の各段階を、実スキャンで見たのが図 4 です。同梱の島津のスキャンを、同じ既定の設定で解析しました。
  実スキャンには正解が無いので、答え合わせはできません。</p>
  <figure class="wide">
    {img("f3b_real_steps", "同梱の島津のスキャンを解析した各段")}
    <figcaption><b>図 4　同梱の島津のスキャン（高等植物 TOC、2 µm 四方）を既定の設定で解析した各段。</b>
    GUI01 のプレビューと同じ 4 つの画像で、色の範囲も GUI と同じ決め方です。④の水色の点は検出したキンク（{RS["kinks, skeleton pixels"][0]} 個）です。
    このスキャンにも、上下にずれた走査線の帯が 1 本あります（①②で下の方を横切る黒い線、{len(RB)} 本の走査線、周りより約 {f(-RB[0][1], 1)} nm 低い）。
    その {f(RBC[0]["distance_px"], 0)} px 下に、横に {RBC[0]["cols"][1] - RBC[0]["cols"][0] + 1} px 延びた二値化のかたまりが 1 つあり（③の左下、④の細線）、
    ②ではその所が帯に沿って明るくなっています。図 2 の偽の断片と同じ位置関係ですが、実スキャンには正解が無いので、これが繊維でないとは言えません。
    ①に見える横向きの明暗の筋は、図 2 の③には見えません。この違いを、次の節で調べています。</figcaption>
  </figure>

  <h3>背景の乱れ方</h3>
  <p>実スキャンと合成スキャン（各条件のシード 0）の背景を、同じ測り方で比べました。
  どちらも、この文書の図を作るときに既定の設定で解析し直したものです。実スキャンの傾き・お椀形・走査線間の段差・白色ノイズ・補正後のばらつきは、
  合成の背景を合わせたときの記録（<code>synthetic_background_match</code>）と一致することを確かめています。
  どの量も、解析で繊維と判定された所から 5 px 以上離れた画素で測っています（白色ノイズだけは 6 px 以上）。</p>
  <div class="table-scroll"><table>
    <thead>{bg_head}</thead>
    <tbody>{bg_rows}</tbody>
  </table></div>
  <figure class="wide">
    {img("f10_background", "実スキャンと合成スキャンの背景の比較")}
    <figcaption><b>図 5　実スキャンと合成スキャン（シード 0）の背景を、同じ色の範囲で並べたもの。</b>
    左の 2 列は入力から平面と 2 次曲面を引いたもの、右の 2 列は背景補正した画像です。色の範囲は、組ごとに実スキャンから決めて、合成にも同じものを使っています。</figcaption>
  </figure>
  <figure class="wide">
    {img("f11_rows", "走査線ごとの背景の高さ")}
    <figcaption><b>図 6　走査線ごとの背景の高さ。</b>入力から平面と 2 次曲面を引いた残りの、繊維から離れた画素の中央値を、走査線ごとに並べたものです（図 5 と同じ画像）。
    高等植物 TOC・島津で下に深く飛び出している所は、どちらもずれた走査線の帯です。
    チュニケート CNF の合成の線が 0 より下（中央値 {f(ROWOFF[0], 2)} nm）にあるのは、平面と 2 次曲面を、繊維も含めたすべての画素に当てはめているためです。
    繊維から離れた画素だけに当てはめ直すと、中央値は {f(round(ROWOFF[1], 2) + 0.0, 2)} nm になります。</figcaption>
  </figure>

  <h3>繊維の写る幅</h3>
  <p>合成の繊維は、画像の上で実スキャンの繊維より細く写ります。基本の組の断片の見かけ幅の中央値は
  {f(V['main.hplantTOC.fragment_width_px.median'])}〜{f(V['main.tunicate.fragment_width_px.median'])} px で、
  実スキャンは {f(S['hplantTOC.width.analysis_px'], 3)}〜{f(S['NDTOC.width.analysis_px'], 3)} px でした。
  この差は合わせていません（1 章の「実スキャンに合うように調整しない」）。探針や断面をどこまで変えれば届くかは、実験 4 で示します。</p>

  <h3>分かったこと</h3>
  <ul>
    <li><b>傾き・お椀形・走査線間の段差・補正後のばらつきは、実スキャンと合成で近い値です。</b></li>
    <li><b>白色ノイズの推定は、合成のほうが大きく出ます。</b>合成の白色ノイズには、実スキャンの推定値を（4 桁に丸めて）設定しています。
      ところがこの推定は、画素ごとに独立なノイズと、ざらつきの細かい成分を区別できません。実スキャンの推定値も、両方を区別せずに測った値です。
      合成ではその値を白色ノイズだけに設定し、その上にざらつきを別に足したので、合成の推定は、ざらつきの細かい成分の分だけ大きく出ます。
      つまり合成スキャンの画素ごとのばらつきは、実スキャンより少し大きくなっています。
      繊維を描かない合成の背景で、成分を 1 つずつ確かめた結果は次のとおりです（各条件のシード 0）。
      <ul>
        <li>白色ノイズだけの画像では、推定は設定した値を再現しました（{wrange([WN[c + " estimate of white alone, before correction (nm)"] for c in C])} nm）。</li>
        <li>走査線ごとのずれだけの画像は、背景補正で完全に消えました（推定は 10<sup>−16</sup> nm 未満で、計算の丸め誤差の大きさです）。</li>
        <li>ざらつきだけの画像でも、推定は {wrange([wn(c, 2) for c in C])} nm と出ました。</li>
        <li>全部を足した画像の推定（{wrange([wn(c, 3) for c in C])} nm）は、白色ノイズだけとざらつきだけの推定の二乗和の平方根と、2 % 以内で一致しました。</li>
      </ul></li>
    <li><b>補正前の起伏が違います。</b>入力から平面と 2 次曲面を引いた残りのばらつきは、実スキャンで {rng("resid_spread_nm", 0)} nm、
      合成で {rng("resid_spread_nm", 1)} nm でした。図 5 の左 2 列を同じ色の範囲で並べると、実スキャンには横向きの明暗の帯が見えますが、合成はほぼ平らです。</li>
    <li><b>違いは走査線の向きに出ています。</b>走査線ごとの背景の高さは、実スキャンでは数百本の走査線にわたってゆっくり上下します（図 6）。
      そのばらつきは実スキャンで {rng("row_drift_nm", 0)} nm、合成で {rng("row_drift_nm", 1, ".3f")} nm でした。
      縦の列ごとの高さのばらつきは、実スキャン {rng("col_drift_nm", 0)} nm、合成 {rng("col_drift_nm", 1)} nm です。
      合成の「走査線ごとのずれ」は走査線ごとに独立に選んだ値なので、ゆっくり上下する成分を持ちません。</li>
    <li><b>繊維は合成のほうが細く写ります</b>（前の節）。</li>
    <li><b>何を意味するか。</b>合成の背景は、補正した後に残るばらつきは実スキャンと同じ強さですが、背景補正が取り除かなければならない起伏は実スキャンよりずっと小さいものです。
      このベンチマークは、実スキャンほど大きな起伏のある画像で背景補正が同じように働くかを試していません。
      図 2 の③と図 4 の①の見た目の違い（実スキャンにある横向きの明暗の筋）も、この違いです。</li>
  </ul>
</section>

<section>
  <div class="col">
    <h2><span class="no">6</span>実験 2：実スキャンの条件で、どれだけ正確に測れるか</h2>
    <p class="h">目的</p>
    <p>同梱スキャンと同じ条件の合成スキャンで、高さ・長さ・見かけ幅・キンクがどれだけ正確に測れるか、繊維をどれだけ見落とすかを調べます。</p>
    <p class="h">使った合成スキャン</p>
    <p>基本の組の {N_MAIN} 枚（3 つの条件 × シード {g.MAIN_SEEDS[0]}〜{g.MAIN_SEEDS[-1]}）です。3 章の描き方そのままで、何も変えていません。</p>
    <h3>高さ・長さ・見かけ幅</h3>
    <p>3 つの条件それぞれ {len(g.MAIN_SEEDS)} 枚の結果です。数値は中央値で、括弧の中は四分位（真ん中の半分が入る範囲）です。</p>
  </div>
  <div class="table-scroll"><table>
    <thead>{head}</thead>
    <tbody>{main_rows}</tbody>
  </table></div>
  <div class="col">
    <p>読み方の要点です。</p>
    <ul>
      <li><b>高さ</b>はほぼ描いたとおりに測れています。中央値の誤差は数十 pm で、四分位の幅も 0.1 nm 以内です。</li>
      <li><b>見かけ幅</b>は描いた W より少し狭く出ます（中央値 {f(V['main.NDTOC.width_error_nm.median'], 2, True)}〜{f(V['main.tunicate.width_error_nm.median'], 2, True)} nm）。</li>
      <li><b>長さ</b>は、繊維を端から端まで測った場合、誤差の中央値が 1 nm 程度です。</li>
      <li>誤差は<b>割り当てられた断片だけ</b>のものです。まったく報告されなかった繊維は誤差に入らず、「覆われた割合」を下げます。
        高等植物 TOC・島津の条件で覆われた割合が {f(V['main.hplantTOC.covered_fraction'])} と低いのは、次の節の「丸ごと消える薄い繊維」のためです。</li>
    </ul>
    <div class="callout">
      <p class="h">接触域で終わる区間の長さについて</p>
      <p>接触域で終わる区間は、「接触域の端で終わる真値の区間」と比べています。そのため、表の「片方が接触域」「両方が接触域」の長さの誤差
      （中央値 {f(V['main.hplantTOC.length_error_nm.contact+end.median'], 1, True)}〜{f(V['main.tunicate.length_error_nm.contact+contact.median'], 1, True)} nm）は、
      繊維 1 本の長さの誤差ではありません。繊維の長さの精度として読むのは、「両端とも繊維自身の端」と「片方が画像の枠」の行です。</p>
    </div>
  </div>

  <div class="col">
  <h3>丸ごと消える薄い繊維</h3>
  <p>図 2 の⑤で a を付けた左の繊維（厚さ {f(V[tr + '.thickness_nm'])} nm）は、④の高さ画像ではっきり見えるのに、断片が 1 つも載りませんでした。
  二値化（繊維と背景を分ける処理）の段ごとに、この繊維の中心線から 2 px 以内の白い画素を数えると、
  しきい値の後 {V[tr + '.pixels.binary_image']}、小さなかたまりの除去の後 {V[tr + '.pixels.no_small_binary_image']}、直線性フィルタの後 {V[tr + '.pixels.no_linear_binary_image']} と減らず、
  高さフィルタの後に {V[tr + '.pixels.no_low_binary_image']} になりました。
  高さフィルタ（<code>Segmenter.remove_low_component</code>）は、かたまりの中でいちばん高い画素が <code>low_threshold</code> に届かないかたまりを丸ごと消します。
  この繊維のかたまりの最大の高さは {f(V[tr + '.max_height_nm'])} nm で、<code>low_threshold</code> = {V[tr + '.low_threshold_nm']:g} nm に届きません。
  高等植物 TOC・Bruker の条件でも、厚さ {f(V[tn + '.thickness_nm'])} nm の繊維（最大の高さ {f(V[tn + '.max_height_nm'])} nm）が同じ段で消えました。</p>
  <p>基本の組の {N_MAIN} 枚全体で、繊維の厚さ別に覆われた割合を見たのが図 7 です。</p>
  <figure>
    {img("f5_thickness", "厚さ別の覆われた割合")}
    <figcaption><b>図 7　繊維の厚さと、断片が覆った真値の長さの割合（基本の組、全 {N_MAIN} 枚）。</b>
    高等植物 TOC・島津の条件では、厚さ 1.4 nm 未満の繊維は長さの {f(V['main.hplantTOC.covered_by_thickness.0-1.4'])} しか覆われず、
    1.6 nm 以上ではほぼすべて覆われました。高等植物 TOC・Bruker の条件では 1.4 nm 未満で {f(V['main.NDTOC.covered_by_thickness.0-1.4'])} でした。
    破線は <code>low_threshold</code> の位置です。ただし横軸は描いた断面の厚さで、フィルタが読むのは画像の上の高さ（ノイズが乗る）なので、
    破線のところで急に切り替わるわけではありません。</figcaption>
  </figure>
  <div class="callout bad">
    <p class="h">この割合を、実際のスキャンでの見落としの率として読まないでください</p>
    <p>各条件の厚さの範囲は、実スキャンを既定の設定で解析して<b>残った</b>断片から取っています。
    実スキャンでこのフィルタに消された薄い繊維は、もともと範囲に入っていません。
    そのため図 7 の割合から「実際のスキャンでどれだけ失われているか」は推定できません。
    同梱スキャンでこのフィルタが何を消しているかは、<code>docs/validation.ja.md</code> の §2.7 にあります。</p>
  </div>

  <h3>キンク</h3>
  <figure class="wide">
    {img("f6_kinks", "内角別のキンクの見つかった割合")}
    <figcaption><b>図 8　真値のキンクのうち見つかった割合を、内角の区間ごとに示したもの（基本の組、全 {N_MAIN} 枚）。</b>
    棒の上の数字は「見つかった数 / 評価できた数」です。破線より右（内角 150° 以上）は、このソフトが既定でキンクとしない曲がりです。</figcaption>
  </figure>
  <ul>
    <li>内角 150° 未満のキンクは、{frac('main.tunicate.kink_recall.below_150')}、{frac('main.hplantTOC.kink_recall.below_150')}、{frac('main.NDTOC.kink_recall.below_150')}
      （チュニケート CNF、高等植物 TOC・島津、高等植物 TOC・Bruker の順）が見つかりました。</li>
    <li>見つかったキンクの角度は、中央値で真値より {f(V['main.NDTOC.kink_angle_error_deg.median'], 1)}〜{f(V['main.tunicate.kink_angle_error_deg.median'], 1)}° 大きく出ました。
      解析は、描いたものより少し緩い曲がりとして読みます。</li>
    <li>内角 150° 以上の曲がりはキンクとしない設定なので、ほとんど見つかりません。ただしチュニケートの条件では
      {V['main.tunicate.kink_recall.above_150'][1]} 個のうち {V['main.tunicate.kink_recall.above_150'][0]} 個がキンクとして見つかりました。</li>
    <li>滑らかな繊維の上の偽のキンクは、断片 1 µm あたり {f(V['main.tunicate.false_kinks_per_um.smooth'], 3)}〜{f(V['main.hplantTOC.false_kinks_per_um.smooth'], 2)} 個でした（キンクのある繊維を描かない対照での数は実験 3）。</li>
  </ul>

  <h3>分かったこと</h3>
  <ul>
    <li>報告された断片の高さと、端から端まで写った繊維の長さは、ほぼ描いたとおりに測れます。</li>
    <li>内角 150° 未満のキンクは 3 つの条件とも 9 割以上が見つかり、角度は約 2° 緩く読まれます。</li>
    <li>最大の高さが <code>low_threshold</code> に届かない薄い繊維は、画像に見えていても丸ごと消えます。</li>
  </ul>
  </div>
</section>

<section class="col">
  <h2><span class="no">7</span>実験 3：描いていない繊維やキンクを見つけてしまうか</h2>
  <p class="h">目的</p>
  <p>繊維の無い所に繊維を、キンクの無い繊維にキンクを、解析がどれだけ見つけてしまうかを調べます。</p>
  <p class="h">使った合成スキャン</p>
  <p>対照 {N_CTRL} 枚です。3 つの条件それぞれで、次の 3 種類を {len(g.SWEEP_SEEDS)} 枚ずつ描きました（シード {g.SWEEP_SEEDS[0]}〜{g.SWEEP_SEEDS[-1]}）。背景は 3 章の描き方そのままです。</p>
  <ul>
    {ctrl_items}
  </ul>
  <p>あわせて、実験 4 の掃引のうち、ずれた走査線の帯の本数を 0、1、4 本と変えた{NAME['hplantTOC']}の合成スキャン（各 {len(g.SWEEP_SEEDS)} 枚）も使いました。</p>

  <h3>偽の断片</h3>
  <p>繊維を描かない 2 種類の対照の結果です。</p>
  <div class="table-scroll"><table>
    <thead><tr><th>条件</th><th>背景だけ：粒子の上でない偽の断片</th><th>背景＋粒子：粒子の上</th><th>背景＋粒子：粒子の上でない</th></tr></thead>
    <tbody>{ctl_rows}</tbody>
  </table></div>
  <p>単位は 1 µm² あたりの個数です。チュニケート CNF と高等植物 TOC・Bruker の条件では、偽の断片は 1 つも出ませんでした。
  高等植物 TOC・島津の条件だけで出ており、この条件だけが<b>ずれた走査線の帯</b>（フィードバックが一時的に外れて、数本の走査線が上下にずれたもの）を 1 本持っています。</p>
  <figure class="wide">
    {img("f7_glitch", "グリッチの帯の上の偽の断片")}
    <figcaption><b>図 9　ずれた走査線の帯を 4 本にした合成スキャンでの、描くところから採点するまでの流れ（①→④。掃引、{NAME['hplantTOC']}、シード 0）。</b>
    図 2 と同じ作り方で、①〜④は図を作るスクリプトの中で作り直し、採点に使ったものと同じであることを確かめています。
    ④の印の説明は図の下にあります。偽の断片（{len(GL)} 個）は、どれも帯から {max(GL):.1f} px 以内にあります。帯の近くがなぜ明るくなり、偽の断片になるのかは、次の節（図 10）で示します。
    帯の本数を 0、1、4 本と変えると、粒子の上でない偽の断片は 1 µm² あたり
    {f(V[sw + 'glitch_bands0.false_fragments_per_um2.elsewhere'])}、{f(V[sw + 'glitch_bands1.false_fragments_per_um2.elsewhere'])}、{f(V[sw + 'glitch_bands4.false_fragments_per_um2.elsewhere'])} でした。</figcaption>
  </figure>
  <p>帯のある画像では、GUI01 の縞ノイズ率の列で帯の有無を確かめられます。また、解析する走査線の範囲を指定して、帯を除いて解析することもできます。
  ただし、範囲を指定した解析でこの偽の断片が無くなるかは、このベンチマークでは試していません。</p>

  <h3>なぜ帯の近くが明るくなり、偽の断片になるのか</h3>
  <p>既定の背景補正（<code>trendfill</code>）は、次の順に背景を作ります（<code>BGCalibrator</code>）。</p>
  <ol>
    <li>繊維の候補を見つけてマスクにし（白い所）、背景の計算から外す。</li>
    <li>外した画素を、<b>いちばん近い、外していない画素の値</b>で埋める（入力から傾きと曲がりの 2 次の面を引いた値で埋め、手順 3 の後に面を戻す）。</li>
    <li>埋めた画像を<b>走査線に沿って</b>平滑化する（Savitzky–Golay、窓 {BC["smoothing window, mask dilation"][0]} px）。これが推定した背景。</li>
    <li>入力から背景を引いたものが、背景補正した画像。</li>
  </ol>
  <p>帯は、周りより {f(-BCB[0][2], 1)} nm 低い数本の走査線です。マスクの穴が帯に接していると、手順 2 で帯の低い値が穴を埋めます（図 10 の②の水色）。
  手順 3 の平滑化は走査線に沿って働くので、その低い値は帯のすぐ上下の走査線の中で、横に最大 {BC["smoothing window, mask dilation"][0] // 2} px（窓の半分）まで広がります（③）。
  そこでは背景が低すぎるので、入力から引いた④が明るくなります。この明るい所を、二値化が繊維と判定します（⑤）。</p>
  <figure class="wide">
    {img("f7b_band_cause", "帯の近くが補正後に明るくなる理由")}
    <figcaption><b>図 10　帯の近くが背景補正の後に明るくなる理由（図 9 と同じ合成スキャン、帯 1 本の付近）。</b>
    左の列が実際の解析、右の列（'）は、手順 2 で帯以外の画素を埋めるときに帯の画素の値を使わないようにして、同じ計算をやり直したものです。
    この図のために背景補正を手順どおりに計算し直し、保存された補正後の画像と一致することを確かめてから、右の列を作りました。
    ①③③' は同じ色の範囲、④④' は GUI と同じ色の範囲です。</figcaption>
  </figure>
  <p>この画像（帯 4 本）全体で、帯から 12 走査線以内にあり、帯の上でも、正解の繊維や粒子（とその 3 px 以内）の上でもないのに、補正後に 0.5 nm より明るい画素は {BC["bright (>0.5 nm) pixels within 12 rows of a band, off bands and true objects"]} 個でした。
  そのすべてが、帯の値で埋めた画素から走査線に沿って {BC["smoothing window, mask dilation"][0] // 2} px 以内にあります。
  帯の値を埋めに使わないと、明るい画素は {BC["same count with band values kept out of the fill"]} 個になり、
  帯から 12 走査線以内で正解の物（とその 3 px 以内）の上でない二値化の画素は {BC["binarized pixels near bands off true objects (actual)"]} 個から {BC["binarized pixels near bands off true objects (kept out)"]} 個になりました。
  そのかわり、正解の物（とその 3 px 以内）の上の二値化の画素も {BC["binarized pixels on true objects (actual)"]} 個から {BC["binarized pixels on true objects (kept out)"]} 個に減りました。</p>
  <div class="callout">
    <p class="h">右の列は、ソフトの変更ではありません</p>
    <p>「帯の値を埋めに使わない」は、原因を確かめるためにこの文書の中だけで行った計算です。ソフトの背景補正は変えていません。
    実スキャンでも、図 4 のとおり帯のすぐ下にかたまりが 1 つ出ています。直すかどうかは、別に判断が必要です。</p>
  </div>

  <h3>偽のキンク</h3>
  <p>キンクのある繊維を描かない対照（3 種類目）では、3 つの条件とも、滑らかな繊維の上に偽のキンクは 1 つも出ませんでした。</p>

  <h3>分かったこと</h3>
  <ul>
    <li>ずれた走査線の帯の無い条件では、繊維を描かない画像に偽の断片は出ませんでした。ただし合成の背景は実スキャンの模様を持たないので（実験 1）、実際の背景で出ないことは示していません。</li>
    <li>ずれた走査線の帯は、背景補正の埋め方のために、すぐそばに偽の断片を生みます。帯が多いほど増えます。</li>
    <li>キンクのある繊維を描かない対照では、偽のキンクは出ませんでした。</li>
  </ul>
</section>

<section class="col">
  <h2><span class="no">8</span>実験 4：どんな条件まで成り立つか</h2>
  <p class="h">目的</p>
  <p>実験 2 の精度が、探針や画素の大きさ、ノイズ、繊維や粒子の量を変えたときにどこまで保たれるかを調べます。</p>
  <p class="h">使った合成スキャン</p>
  <p>掃引の {N_SWEEP} 枚です。{NAME[g.SWEEP_BASE]}の条件を基準にして、次の因子を 1 つだけ変え、1 つの値につき {len(g.SWEEP_SEEDS)} 枚（シード {g.SWEEP_SEEDS[0]}〜{g.SWEEP_SEEDS[-1]}）描きました。変えない因子は基準の値のままです。</p>
  <div class="table-scroll"><table>
    <thead><tr><th>因子</th><th>値</th><th>補足</th></tr></thead>
    <tbody>{sweep_rows}</tbody>
  </table></div>
  <p>全部の数値は <code>docs/validation.ja.md</code> §7.6 の表にあります。目立ったものを図 11 に示します。</p>

  <h3>結果</h3>
  <figure class="wide">
    {img("f8_sweeps", "1 因子ずつ変えたときの結果")}
    <figcaption><b>図 11　1 つの因子だけを変えたときの変化（掃引、1 つの値につき {len(g.SWEEP_SEEDS)} 枚）。</b>
    左上：先端半径を大きくすると見かけ幅が広がり、実スキャンの値（破線）を超えたのは 40 nm のときでした。
    右上：走査範囲 8 µm で覆われた割合が {f(V[sw + 'scan_um8.covered_fraction'])} に落ちました。
    左下：白色ノイズを強くすると覆われた割合が上がりました（下の「白色ノイズで覆われた割合が上がる理由」）。
    右下：ずれた走査線の帯が増えると偽の断片が増えました（実験 3）。</figcaption>
  </figure>
  <ul>
    <li><b>見かけ幅</b>：試した断面と先端半径のうち、断片の見かけ幅が実スキャンの値（{f(S['hplantTOC.width.analysis_px'], 3)} px）に届いたのは、
      幅が厚さの 6 倍の断面（{f(V[sw + 'section-rect6.fragment_width_px.median'])} px）と、先端半径 40 nm（{f(V[sw + 'tip_radius_nm40.fragment_width_px.median'])} px）のときだけでした。
      実スキャンの繊維がなぜ合成より太く写るのか（断面がもっと平たいのか、探針がすり減って太いのか、など）は、この実験からは分かりません。</li>
    <li><b>キンク</b>：試したどの断面と先端半径でも、評価できた内角 150° 未満のキンクはすべて見つかりました。ただし 1 つの水準で評価できたキンクは 7〜10 個です。</li>
    <li><b>走査範囲 4 µm</b>（画素 3.9 nm）では、内角 150° 未満のキンクの {frac(sw + 'scan_um4.kink_recall.below_150')} が見つかり、
      角度の誤差は {f(V[sw + 'scan_um4.kink_angle_error_deg.median'], 1, True)}° に増えました。</li>
    <li><b>走査範囲 8 µm</b>（画素 7.8 nm）では、断片が覆ったのは真値の長さの {f(V[sw + 'scan_um8.covered_fraction'])} だけでした。
      図 12 のとおり、繊維は高さ画像にははっきり写っているのに、ほとんど報告されません。理由は、この章の終わり（図 13）に示します。</li>
    <li><b>お椀形の曲がり</b>（0〜4 倍）と<b>粒子の量</b>（0〜3 倍）は、覆われた割合をほとんど変えませんでした
      （どの水準でも {same(['bowl_scale0', 'bowl_scale1', 'bowl_scale4', 'particle_density_scale0', 'particle_density_scale1', 'particle_density_scale3'])}）。</li>
  </ul>

  <h3>白色ノイズで覆われた割合が上がる理由</h3>
  <p>覆われた割合は白色ノイズを強くすると上がりました（条件の値の半分で {f(V[sw + 'white_noise_scale0.5.covered_fraction'])}、
  4 倍で {f(V[sw + 'white_noise_scale4.covered_fraction'])}）。
  これは実験 2 の「丸ごと消える薄い繊維」と同じ高さフィルタのためです。厚さが <code>low_threshold</code> より薄い繊維（5 枚で {NCL['1']['fibers']} 本。どのノイズの強さでも同じ繊維です）を追うと、
  中心線の点のうちしきい値の段で白く残ったのは、どのノイズの強さでも {f(NCL['1']['on_threshold'])}（小数第 2 位まで）でした。
  違いが出るのは高さフィルタです。このフィルタは、かたまりの中で<b>いちばん高い画素</b>が <code>low_threshold</code> に届くかどうかで、かたまりごと残すか消すかを決めます。
  ノイズが強いほど、かたまりの中のいちばん高い画素は高くなります。薄い繊維の上のかたまりの最大の高さ（中央値）は、
  {"、".join(f"{NCX[k]}で {f(NCL[k]['component_max_median'])} nm" for k in NCK)} でした。
  高さフィルタの後に白く残った中心線の点の割合は、同じ順に {"、".join(f(NCL[k]['after_height_filter']) for k in NCK)} です。
  ノイズで最大の高さが持ち上がり、フィルタを通るかたまりが増えたため、覆われた割合が上がりました。
  覆われた割合は、ノイズの強さにも左右されるということです。</p>

  <h3>走査範囲 8 µm で繊維が消える理由</h3>
  <figure class="wide">
    {img("f9_scan8", "走査範囲 8 µm の画像と答え合わせ")}
    <figcaption><b>図 12　走査範囲 8 µm（画素 7.8 nm）の合成スキャンでの、描くところから採点するまでの流れ（①→④。掃引、{NAME['hplantTOC']}、シード 0、300 px 四方を切り出し）。</b>
    図 2 と同じ作り方です。③の補正後の画像では繊維がはっきり見えますが、④の二値化画像ではほとんどが水色の破線、つまり解析が見落とした部分です。
    この画像全体で断片が覆ったのは真値の長さの {CK["f9_scan8"]["covered fraction of the whole scene"]:.2f}、切り出した範囲では真値の点の {CK["f9_scan8"]["covered share of truth points in the crop"]:.2f} でした。</figcaption>
  </figure>
  <p>画素が 7.8 nm になると、繊維は画像の上で幅 1 px ほどの線になります。二値化した画素の数を、繊維の中心線が通る画素の数で割ると、
  2 µm で {f(SC8["hplantTOC_s0"]["width"])}、4 µm で {f(SC8["hplantTOC_scan_um4_s0"]["width"])}、8 µm で {f(SC8["hplantTOC_scan_um8_s0"]["width"])} でした。
  二値化（<code>Segmenter</code>）は、しきい値の後に、面積 {CK["f9b_scan8_cause"]["area_min, h_length (px)"][0]} px 以下の小さなかたまりを除き、
  続けて 3 × 3 のメディアンフィルタをかけます（<code>Segmenter._remove_small_fragments</code>）。
  メディアンフィルタは、各画素を周りの 9 画素の多数決で白か黒にします。幅 1 px のまっすぐな線では、9 画素のうち白は線の上の 3 画素ほどなので、黒になります。
  線は点々に切れ（図 13 の③）、続く直線性フィルタ（<code>Segmenter._remove_nonlinear_objects</code>）が、
  どの向きにも {CK["f9b_scan8_cause"]["area_min, h_length (px)"][1]} px（<code>h_length</code>）に満たない短いかたまりを消します（④）。</p>
  <div class="table-scroll"><table>
    <thead><tr><th>走査範囲（画素）</th><th>中心線の画素</th><th>①</th><th>②</th><th>③</th><th>④</th><th>最終</th></tr></thead>
    <tbody>{scan8_rows}</tbody>
  </table></div>
  <p>表は、繊維の中心線が通る画素（「中心線の画素」）のうち、各段の後に白く残った数です（シード 0）。①しきい値、②面積の除去、③メディアンフィルタ、④直線性フィルタ、「最終」は保存された二値化画像です。8 µm では、メディアンフィルタで半分以下に、直線性フィルタでさらにその 3 分の 1 以下に減りました。
  2 µm では、①から④まで数が変わりません。</p>
  <figure class="wide">
    {img("f9b_scan8_cause", "走査範囲 8 µm で繊維が消える段")}
    <figcaption><b>図 13　走査範囲 8 µm の合成スキャン（図 12 で切り出した範囲の一部、200 px 四方）を、二値化の段ごとに見たもの。</b>
    ①〜④は、各画像の題の番号と、上の表の列の番号に対応します。③で線が点々に切れ、④で消えています。
    この図のために、面積の除去とメディアンフィルタを計算し直し、ソフトの途中結果と画素単位で同じことを確かめています。</figcaption>
  </figure>
  <div class="callout">
    <p class="h">画素の粗い走査での注意</p>
    <p>繊維の幅が 1 px ほどになる走査（この条件では画素 7.8 nm）では、既定の設定のままだと繊維がほとんど報告されません。ソフトは変えていません。
    メディアンフィルタの扱いを変えるかどうかは、別に判断が必要です。</p>
  </div>

  <h3>分かったこと</h3>
  <ul>
    <li>試した断面と先端半径のうち、実スキャンの見かけ幅に届いたのは、幅が厚さの 6 倍の断面と、先端半径 40 nm の探針のときだけでした。</li>
    <li>画素が粗くなると、4 µm（画素 3.9 nm）でキンクの角度の誤差が増え、8 µm（画素 7.8 nm）では繊維がほとんど報告されません。</li>
    <li>覆われた割合は白色ノイズの強さに左右され、お椀形の曲がりと粒子の量にはほとんど左右されませんでした。</li>
  </ul>
</section>

<section class="col">
  <h2><span class="no">9</span>この実験が示さないこと</h2>
  <ul>
    <li><b>実際の背景での誤検出。</b>実スキャンの背景には、かすかな短い筋、小さな突起、くぼみ、走査線に沿った筋があります。
      合成の背景は方向によらないざらつきで、強さは合わせていますが模様は違います。対照で偽の断片が出なかったことは、実際の背景で出ないことを意味しません。</li>
    <li><b>球以外の粒子。</b>粒子は球だけで、細長い粒子やごみは描いていません。</li>
    <li><b>実際の繊維の複雑さ。</b>繊維は全長で同じ断面を保ち、先細りせず、束にもなりません。ねじれは断面の掃引の一部の水準だけで、そのねじれの周期に出典はありません。
      交差する 2 本は変形せず、交差部は 2 つの像の高い方になります。</li>
    <li><b>チュニケートの断面。</b>比と角度の出典が見つかっていません。</li>
    <li><b>解析自身の偏り。</b>条件の値（厚さの範囲など）は、実スキャンを解析した結果から取っているので、解析自身の誤差を含みます（実験 2 の注意）。</li>
    <li><b>実スキャンほど大きな起伏のある背景での補正。</b>合成の背景は、補正前の起伏が実スキャンよりずっと小さいものです（実験 1）。</li>
  </ul>
</section>

<section class="col">
  <h2><span class="no">10</span>使うときの注意のまとめ</h2>
  <div class="callout good">
    <p class="h">信頼してよいもの（同梱スキャンの条件の範囲で）</p>
    <ul>
      <li>報告された繊維の高さ（誤差の中央値 0.05 nm 未満）。</li>
      <li>端から端まで写っている繊維の長さ（誤差の中央値 1 nm 程度）。</li>
      <li>内角 150° 未満のキンクの有無。角度は約 2° 緩く出ます。</li>
    </ul>
  </div>
  <div class="callout bad">
    <p class="h">確かめてから使うもの</p>
    <ul>
      <li><b>薄い繊維。</b>最大の高さが 1.8 nm 前後かそれ以下の繊維が多い試料では、高さフィルタで消えていないかを画像で確かめてください。</li>
      <li><b>ずれた走査線の帯がある画像。</b>帯の上に偽の断片が出ます。GUI01 の縞ノイズ率の列で確かめてください。</li>
      <li><b>交差や接近の多い画像。</b>接触域で切れた断片の長さは、繊維 1 本の長さではありません。</li>
      <li><b>画素の粗い画像。</b>高等植物 TOC 程度の細い繊維を 1024 px・8 µm 四方で撮ると、ほとんど報告されませんでした。4 µm でもキンクの角度の誤差が増えます。</li>
      <li><b>見かけ幅。</b>探針の大きさと断面の形で大きく変わります。物理的な幅として読まないでください。</li>
    </ul>
  </div>
</section>

<section class="col">
  <h2><span class="no">11</span>再現のための詳細</h2>
  <p>この章には、3・4 章で説明を省いた規則をすべて書きます。数値はスクリプトの定数から読み込んでいます。
  描き方は <code>scripts/ground_truth_benchmark.py</code> の <code>build_scene</code> と <code>tests/synthetic_fibers.py</code> の <code>render_scan</code>、
  採点は同じスクリプトの <code>evaluate</code> と <code>summarize</code> にあります。</p>

  <h3>全部を走らせる</h3>
  <p>コミット <code>96410ea</code> のリポジトリで、リポジトリの <code>.venv</code>（README の導入手順で作るもの）を使い、リポジトリの根で次を実行します。</p>
  <p><code>.venv\\Scripts\\python.exe scripts\\measure_docs.py --only ground_truth_benchmark</code></p>
  <p>{N_MAIN + N_SWEEP + N_CTRL} 枚を描き、解析し、採点して、集計を <code>tests/doc_measurements.json</code> の実験 <code>ground_truth_benchmark</code> に記録します。
  {md.GT_WORKERS} プロセスで並列に走ります。1 枚ごとに、合成スキャン（<code>タグ.txt</code>）、解析結果（<code>タグ.b2z</code> と <code>タグ_param.json</code>）、採点（<code>タグ.json</code>）が、
  <code>.tmp/measure_docs/cache/</code> の下の、解析コードの指紋を名前にしたフォルダの中の <code>ground_truth_benchmark</code> に残ります。
  採点の <code>.json</code> がすでにある合成スキャンは、描き直さずにそれを読みます。最初から描き直すときは、空のフォルダに出力してください（下の「一部だけを走らせる」の <code>--out</code>）。</p>
  <p>タグは、条件、変えた因子とその値、対照の種類、シードを <code>_</code> でつないだものです。例：<code>{TAG_EX[0]}</code>（基本）、<code>{TAG_EX[1]}</code>（先端半径 20 nm の掃引）、
  <code>{TAG_EX[2]}</code>（断面の掃引）、<code>{TAG_EX[3]}</code>（対照）。</p>
  <p>シードは、基本が {SEEDS_MAIN}、掃引と対照が {SEEDS_SWEEP} です。シード {g.PILOT_SEED} はコードの確認（<code>pilot</code>、<code>selftest</code>）だけに使い、どの結果にも入れていません。
  掃引の基準の値（倍率 ×1、先端半径 {g.NOMINAL_TIP_RADIUS_NM:g} nm、条件の断面、帯 1 本）の合成スキャンは、基本の同じシードのものと同じです。
  傾きと走査線ごとのずれは掃引していません。</p>

  <h3>条件の値と、その測り方</h3>
  <p>測定は <code>scripts/measure_docs.py</code> の実験 <code>bundled_scene_stats</code> と <code>synthetic_background_match</code> です。
  測った値を丸めたものが <code>scripts/ground_truth_benchmark.py</code> の <code>CONDITIONS</code> に書いてあり、同じスクリプトの <code>design</code> コマンドで、記録された測定値と並べて確かめられます。</p>
  <div class="table-scroll"><table>
    <thead>{cond_head}</thead>
    <tbody>{cond_rows}</tbody>
  </table></div>
  <p>測り方です。「既定の解析」は、そのスキャンを既定の設定で解析した結果で、断片は連結していません。
  「頑健標準偏差」は、外れ値に左右されにくいばらつきの指標で、中央値からのずれの絶対値の中央値に 1.4826 を掛けたものです（正規分布なら標準偏差と同じ値になります）。</p>
  <dl class="terms how">
    <dt>走査範囲</dt><dd>同梱のバンドルに記録された走査範囲。</dd>
    <dt>画素の大きさ</dt><dd>走査範囲 ÷ {g.FIELD_PX} px。同梱の 3 枚はどれも {g.FIELD_PX} × {g.FIELD_PX} px で、合成スキャンも同じ大きさにしました。</dd>
    <dt>繊維の厚さの範囲</dt><dd>既定の解析が報告した断片の高さ（中心線に沿った高さの中央値）の、10 パーセンタイルと 90 パーセンタイル。</dd>
    <dt>面積あたりの繊維の長さ</dt><dd>既定の解析が報告した断片の長さの合計 ÷ 画像の面積。</dd>
    <dt>面積あたりの粒子の数</dt><dd>丸い粒子の数 ÷ 画像の面積。粒子は、補正後の画像で、背景の中央値より背景の頑健標準偏差の {md.PARTICLE_SIGMAS:g} 倍以上高い画素がつながったかたまりです
      （背景の中央値と頑健標準偏差は、二値化した繊維を 5 px 広げた外で測ります）。
      {md.PARTICLE_MIN_AREA_PX} px 以上で、スケルトンから 2 px 以内・画像の縁から {md.PARTICLE_BORDER_PX} px 以内・ずれた走査線の帯の上のどれにも掛からないものだけを数え、
      短軸が長軸の {md.PARTICLE_ROUND_RATIO:g} 倍以上のものを丸い粒子としました。</dd>
    <dt>粒子の高さ</dt><dd>丸い粒子それぞれの「最大の高さ − 背景の中央値」の、10・50・90 パーセンタイル。</dd>
    <dt>ずれた走査線の帯</dt><dd>生の高さで <code>stripe_noise.evaluate_scan_lines</code>（GUI01 の縞ノイズの検査と同じ関数）が検出した 2 つの走査線の境界にはさまれた行。
      ずれの大きさは、帯の行の高さ（行ごとの中央値）の中央値から、帯の前後 5 行ずつの同じ値の中央値を引いたもの。</dd>
    <dt>白色ノイズ</dt><dd>補正後の画像から、それを σ = 1 px のガウスでぼかした画像を引いた残差について、二値化した繊維を 6 px 広げた外での頑健標準偏差を求め、
      {f(WN_FACTOR, 4)}（= √(1 − 1/π + 1/(4π))。ぼかした画像を引くと、白色ノイズの標準偏差はほぼこの割合に小さくなる）で割った値。</dd>
    <dt>走査線ごとのずれ</dt><dd>生の高さ（先頭の行と列を除く）から最小二乗の平面を引き、各行で小さい方から 60 % までの値の中央値をその行の高さとして、
      隣り合う行の差の絶対値の中央値を √2 × 0.6745 で割った値。行ごとのずれが独立な正規分布なら、その標準偏差になります。</dd>
    <dt>傾き</dt><dd>生の高さに当てはめた最小二乗の平面の勾配の大きさ（nm/px）× 1023 ÷ √(0.66² + 0.34²)。
      合成では、この値 × (0.66 x + 0.34 y)（x、y は画像の端から端まで 0〜1）の平面を足すので、勾配の大きさが実スキャンと同じになります。</dd>
    <dt>お椀形の曲がり</dt><dd>平面を引いた残りに x²、y²、xy、x、y、定数の 6 項（x、y は画像の端から端まで −1〜1）を最小二乗で当てはめ、
      2 次の 3 項がつくる面の最大 − 最小。x² と y² の係数の和が負（上に凸）なら負の値にします。合成では、この値 × (0.6 x² + 0.4 y²) の面を足します。</dd>
    <dt>ざらつき</dt><dd>合成の背景に足すざらつきの標準偏差。実スキャンからは直接測れないので、次のように選びました。
      上の白色ノイズ・走査線ごとのずれ・傾き・お椀形の背景の上に、条件の断面で、厚さが実スキャンのスケルトン上の高さの中央値の直線の繊維 5 本
      （長さ {md.BG_MATCH_FIBER_LENGTH_PX:g} px、平行に 23° 傾けて置く）を公称の探針で描き（シード 0）、
      ざらつきを {f(BGM[0], 3)}〜{f(BGM[-1], 3)} nm の範囲で {f(BGM[1], 3)} nm 刻みに変えて、既定の設定で解析しました。
      補正後の画像の背景の頑健標準偏差（粒子のときと同じ測り方）が、実スキャンの値に初めて届いた値を採っています。
      ざらつきの空間的な性質（相関長 {g.ROUGHNESS_CORR_NM:g} nm、ハースト指数 {g.ROUGHNESS_HURST:g}）は <code>scripts/kink_rule_sweep.py</code> の背景と同じ値で、合わせたのは強さだけです。</dd>
    <dt>実スキャンの見かけ幅</dt><dd>既定の解析がバンドルに記録した見かけ幅の中央値。以下では W₀ と書き、描くときの長さの単位に使います。
      描いた繊維自身の見かけ幅 W（真値）とは別のものです。</dd>
    <dt>断面の形</dt><dd>実スキャンから測ったものではなく、文献から決めました（3 章の「探針と、繊維の断面の形」）。</dd>
  </dl>

  <h3>1 枚の描き方</h3>
  <p>座標は画素を単位とし、画像の左上の角を 0 とします。次の順に描きます。</p>
  <ol>
    <li><b>乱数</b>：numpy の <code>SeedSequence([条件の番号, シード])</code> から 3 本の乱数の列を作り、繊維・粒子・ずれた走査線の帯に 1 本ずつ使います
      （条件の番号は {"、".join(f"{NAME[c]} {i}" for i, c in enumerate(g.CONDITION_ORDER))}）。
      ざらつき・走査線ごとのずれ・白色ノイズは、シードそのものを種にした別の乱数から、この順に引きます。
      繊維の乱数は走査範囲と繊維の量のほかには掃引の因子を使わないので、それ以外の掃引では、同じシードの繊維は値によらず同じ位置・形・厚さです。</li>
    <li><b>繊維</b>：画像の中にある繊維の長さの合計が「面積あたりの繊維の長さ × 画像の面積」に達するまで、繊維を 1 本ずつ足します（最後の 1 本の分だけ超えることがあります）。
      1 本ごとに、長さ（{g.FIBER_LENGTH_MIN_NM:g} nm から走査範囲の幅まで、対数で一様）、種類（確率 {g.P_KINKED:g} でキンクのある繊維）、
      始点（縦横とも 0〜{g.FIELD_PX} px で一様）、向き（0〜360° で一様）、厚さ（条件の範囲で一様）を、この順に選びます。
      画像の外にはみ出した部分も描きますが、長さの合計には数えません。中心線は {sf.CENTERLINE_STEP_PX:g} px おきの点の列です。
      <ul>
        <li><b>キンクのある繊維</b>：始点から「{g.KINK_SPACING_W:g} W₀ ＋ 平均 {KINK_MEAN_NM:g} nm の指数分布の乱数」の所に最初のキンクを置き、
          以後も前のキンクから同じ規則の間隔で置きます。終点から {g.KINK_SPACING_W:g} W₀ より内側に限るので、長さが {2 * g.KINK_SPACING_W:g} W₀ 未満の繊維にはキンクが入りません。
          内角は {g.KINK_INTERIOR_RANGE_DEG[0]:g}〜{g.KINK_INTERIOR_RANGE_DEG[1]:g}° で一様、曲がる向きは左右を等しい確率で選び、キンクとキンクの間は直線です。</li>
        <li><b>キンクの無い繊維</b>：{g.SMOOTH_SEGMENT_NM:g} nm ごとの区間に分け、各区間を確率 {g.SMOOTH_P_STRAIGHT:g} で直線、
          それ以外は半径を {g.SMOOTH_RADIUS_MIN_W:g} W₀ から {g.SMOOTH_RADIUS_MAX_NM:g} nm まで対数で一様に選んだ弧（曲がる向きは左右等確率）にします。</li>
      </ul></li>
    <li><b>粒子</b>：数は「面積あたりの粒子の数 × 画像の面積」を四捨五入した値、位置は画像全体で一様です。直径は、中央値が粒子の高さの 50 % の値で、
      対数で見た 10〜90 % の幅が実スキャンと同じ対数正規分布（σ = (ln q90 − ln q10) ÷ (2 × 1.2816)）から選びます。真の高さは直径です。</li>
    <li><b>ずれた走査線の帯</b>：帯ごとに、先頭の行の番号（0 から数える）を {g.GLITCH_EDGE_ROWS} から「{g.FIELD_PX} − {g.GLITCH_EDGE_ROWS} − 帯の行数」の手前までの整数から一様に選び、
      そこから帯の行数だけの行の高さを、ずれの大きさだけ変えます。</li>
    <li><b>高さ画像</b>：各繊維の断面の上を探針（先端半径 {g.NOMINAL_TIP_RADIUS_NM:g} nm の球に、半頂角 {g.TIP_HALF_ANGLE_DEG:g}° の円錐がつながった形）がなぞったときの高さを、
      各画素の中心で計算します。繊維が重なる所は高い方の値を取るので、交差しても繊維は変形しません。粒子も同じ探針で描きます。
      その上に次をこの順に足します。傾きの平面、お椀形の面（式は上の表の測り方）、
      ざらつき（パワースペクトルが (k² + k₀²)<sup>−(1+H)</sup> に比例する場を標準偏差 1 にそろえて、ざらつきの値を掛けたもの。k₀ = 1/{g.ROUGHNESS_CORR_NM:g} nm、H = {g.ROUGHNESS_HURST:g}）、
      走査線ごとのずれ（行ごとに 1 つ、平均 0 の正規乱数）、ずれた走査線の帯、白色ノイズ（画素ごとに 1 つ、平均 0 の正規乱数）。</li>
    <li><b>書き出し</b>：高さ（nm）を小数 4 桁で、ヘッダの無い CSV 形式の <code>.txt</code> に書きます。装置のヘッダが無いので、走査範囲は解析のときに渡します。</li>
  </ol>
  <p>この規則で、各条件の 1 枚には次のものが入ります。</p>
  <div class="table-scroll"><table>
    <thead>{cond_head}</thead>
    <tbody>{per_scene_rows}</tbody>
  </table></div>

  <h3>解析</h3>
  <p><code>pipeline.process_file</code> に <code>.txt</code> と既定の設定（<code>ProcParams()</code>）、走査範囲を渡して解析し、できたバンドルを <code>measure.measure_bundle</code> で測ります（除外も連結もしない）。
  解析は生の画像の先頭の行と列を落とします。描くときは画素の中心を (列 + 0.5, 行 + 0.5) に置いているので、
  描いたときの座標から {g.BUNDLE_SHIFT_PX:g} px を引いた位置が、解析結果の画素の位置になります。真値はすべてこの座標に直してから比べます。</p>

  <h3>真値の定義</h3>
  <ul>
    <li><b>真値の点</b>：描いた繊維の中心線の点のうち、解析結果の画像の中（縦横とも 0〜{g.FIELD_PX - 2} px）にあるもの。</li>
    <li><b>高さ</b>：その点での断面の最も高い所の高さ。ねじれた断面以外では厚さそのものです。</li>
    <li><b>見かけ幅 W</b>：断面の上を探針がなぞった高さの形の半値全幅。ねじれた断面以外では繊維に沿って一定です。照合に使う繊維ごとの W は、その繊維の点での値の中央値です。</li>
    <li><b>位置</b>：断面の図心の真上。平行四辺形のように左右対称でない断面では、最も高い所の真下ではありません。</li>
    <li><b>接触域</b>：繊維 A のある点から W<sub>A</sub> + W<sub>B</sub> より近くに別の繊維 B の点があれば、その点は接触域にあります。
      同じ繊維の点どうしでも、繊維に沿って {g.SELF_CONTACT_ARC_W:g} W 以上離れていれば同じ扱いです。</li>
    <li><b>区間</b>：各繊維の画像の中の点を、接触域と画像の枠のところで切った一続きの部分。両端が何で切れているか（繊維自身の端・接触域・画像の枠）を記録します。</li>
  </ul>

  <h3>採点の規則</h3>
  <ul>
    <li><b>断片の割り当て</b>：断片の中心線を 0.25 px おきの点にし、描いた繊維それぞれについて、断片の各点からその繊維の最も近い真値の点までの距離の中央値を求めます。
      中央値が最も小さい繊維を選び、それがその繊維の許容距離（{g.MATCH_TOL_W:g} W と {g.MATCH_TOL_MIN_PX:g} px の大きい方）以内なら、断片はその繊維のものです。
      偽の断片のうち、どこかの点が粒子の中心から {g.PARTICLE_NEAR_W:g} W₀ 以内を通るものは「粒子の上」として分けて数えます。</li>
    <li><b>覆われた点</b>：その繊維に割り当てられた断片のどこかが許容距離以内を通る真値の点。</li>
    <li><b>高さと見かけ幅</b>：断片の高さ（<code>measure_bundle</code> が報告する、中心線に沿った高さの中央値）から、その断片が覆った真値の点での高さの中央値を引いたものが高さの誤差です。
      見かけ幅も同じように、断片の W から覆った点での真値の W の中央値を引きます。解析が断面から幅を読めなかった断片は、見かけ幅の比較から除きます。</li>
    <li><b>長さ</b>：断片がある区間の点を「{g.PIECE_OVERLAP_W:g} W」と「区間の長さの 5 分の 1」の大きい方以上覆うとき、断片はその区間に重なるとします。
      1 つの断片が 1 つの区間だけに重なり、その区間に重なる断片もそれ 1 つだけのときに限り、断片の長さから区間の長さを引いたものを長さの誤差とします。</li>
    <li><b>キンク</b>：画像の中にある真値のキンクを、繊維に沿って接触域から 1 W 以内なら「接触域」、頂点が覆われていなければ「覆われていない」、それ以外は「評価できる」に分けます。
      評価できるキンクと、同じ繊維に割り当てられた断片のキンクとを、距離が {g.KINK_TOL_W:g} W 以内の組だけを使って、距離の合計が最も小さくなるように 1 対 1 に対応させます（ハンガリー法）。
      角度の誤差は「解析の内角 − 真値の内角」です。対応しなかった断片のキンクは、評価から外した真値のキンクか接触域の点から {g.KINK_TOL_W:g} W 以内なら「接触域のキンク」、それ以外は「偽のキンク」です。
      偽の断片の上のキンクは別に数えます。</li>
  </ul>

  <h3>集計</h3>
  <ul>
    <li>同じ条件の合成スキャン（掃引では同じ値、対照では同じ種類のもの）をまとめます。</li>
    <li>誤差は、まとめた全部の断片（長さは区間、角度はキンク）を 1 つの標本として、中央値・四分位・2.5 と 97.5 パーセンタイル・個数を求めます。</li>
    <li><b>覆われた割合</b>：隣り合う 2 つの真値の点がどちらも覆われている部分の長さの合計 ÷ 画像の中の真値の長さの合計。</li>
    <li><b>真値の上にある断片の長さの割合</b>：割り当てられた断片の長さの合計 ÷ すべての断片の長さの合計。</li>
    <li><b>偽の断片の数</b>：まとめた合成スキャンの面積の合計で割ります（1 枚の面積は ({g.FIELD_PX - 1} px × 画素の大きさ)²）。</li>
    <li><b>キンク</b>：見つかった割合を、真値の内角を {"、".join(f"{a:g}" for a in g.ANGLE_BINS)}° で区切った範囲ごとに求めます。
      偽のキンクの数は、割り当てられた断片の長さの合計で割ります（キンクのある繊維と無い繊維で別々に）。</li>
    <li>割合はどれも、まとめた合成スキャンの長さや数を合計してから割ります（1 枚ごとの割合の平均ではありません）。</li>
  </ul>

  <h3>一部だけを走らせる・確かめる</h3>
  <p>どれも <code>.venv\\Scripts\\python.exe scripts\\ground_truth_benchmark.py</code> に続けて書きます。</p>
  <dl class="terms">
    <dt><code>design</code></dt><dd>3 つの条件の値を、実スキャンから測った記録値と並べて表示し、各組の枚数を表示します。</dd>
    <dt><code>selftest</code></dt><dd>真値そのものから作った断片を採点し、採点のコードが正しく働くかを確かめます（シード {g.PILOT_SEED}）。</dd>
    <dt><code>pilot</code></dt><dd>シード {g.PILOT_SEED} の合成スキャンを描いて解析し、走ることと、座標の取り方が合っていることだけを確かめます。精度の数値は出しません。</dd>
    <dt><code>run --set main</code></dt><dd>1 つの組（<code>main</code> が基本、<code>sweeps</code> が掃引、<code>controls</code> が対照）を走らせます。
      出力先は <code>--out フォルダ</code>（既定は <code>.tmp/ground_truth_benchmark</code>）、並列の数は <code>--workers 数</code>（既定 {RUN_WORKERS}）です。</dd>
    <dt><code>summary --set main</code></dt><dd><code>run</code> の出力から、組の集計を表示します。</dd>
    <dt><code>figure タグ</code></dt><dd>1 枚について、補正後の高さ画像に真値（水色）と断片（黄緑の破線）を重ねた図を書きます。<code>--out</code> で <code>run</code> の出力先を指定します。</dd>
  </dl>

  <h3>条件を測り直す</h3>
  <p><code>.venv\\Scripts\\python.exe scripts\\measure_docs.py --only bundled_scene_stats</code> と <code>--only synthetic_background_match</code> で、
  上の表の値を同梱のスキャンから測り直します。その後に <code>design</code> を実行すると、新しい記録値が <code>CONDITIONS</code> の値と並んで表示されます。</p>

  <h3>この文書を作り直す</h3>
  <p>図は <code>make_figs.py</code> で、本文（この Markdown）は <code>build_md.py</code> で作っています。どちらもこの文書と同じフォルダ
  <code>scripts/ground_truth_benchmark_explainer/</code> にあり、リポジトリの根で次のように実行します。
  図は <code>figs/</code> に、本文はスクリプトと同じフォルダに書き出されます。</p>
  <p><code>.venv\\Scripts\\python.exe scripts\\ground_truth_benchmark_explainer\\make_figs.py</code></p>
  <p><code>.venv\\Scripts\\python.exe scripts\\ground_truth_benchmark_explainer\\build_md.py</code></p>
  <p><code>make_figs.py</code> は、合成スキャンを描き直して解析し直したうえで、上の「全部を走らせる」で残る採点の結果
  （<code>.tmp/measure_docs/cache/</code> の下の、解析コードの指紋を名前にしたフォルダ）と同じであることを確かめます。
  読むフォルダはスクリプトの <code>CACHE</code> に書いてあるので、解析コードが変わったときは、ベンチマークを走らせ直してから <code>CACHE</code> を合わせてください。
  引数なしで実行すると全部の図を作り直し、<code>figs/checks.json</code> をその 1 回の記録で置き換えます。</p>
</section>

<footer class="col">
  <p>図は <code>make_figs.py</code> が 1 回の実行の中で作り直し、図ごとの確認の結果を <code>figs/checks.json</code> に書いています。
  確認が 1 つでも通らなければ図は保存されません。</p>
  <p>数値は <code>tests/doc_measurements.json</code>（コミット 96410ea）の実験 ground_truth_benchmark と bundled_scene_stats から読み込んでいます。
  文献：Jiang, F., Han, S., Hsieh, Y.-L. (2013) Controlled defibrillation of rice straw cellulose and self-assembly of cellulose nanofibrils into highly crystalline fibrous materials.
  <i>RSC Advances</i> 3(30), 12366–12375. doi:10.1039/c3ra41646a</p>
</footer>

</div>
</body>
</html>
"""

import unicodedata  # noqa: E402
from bs4 import BeautifulSoup, NavigableString, Tag  # noqa: E402


def _cjk(ch):
    return bool(ch) and ord(ch) > 0x2E7F


def _squash(text):
    """Collapse source whitespace: none between two CJK characters or next to
    Japanese punctuation, one space otherwise (also at a node edge, so a tag
    that follows a line break stays separated from Latin text)."""
    import re
    def rep(m):
        a = text[m.start() - 1] if m.start() else ""
        b = text[m.end()] if m.end() < len(text) else ""
        if a in _NO_SPACE_AFTER or b in _NO_SPACE_BEFORE:
            return ""
        if "\n" in m.group(0) and _cjk(a) and _cjk(b):
            return ""
        return " "
    return re.sub(r"\s+", rep, text)


_NO_SPACE_AFTER = set("、。，．（「『【：")
_NO_SPACE_BEFORE = set("、。，．）」』】：")


def _punct(ch):
    return unicodedata.category(ch).startswith("P")


def _wrap(text, mark, tag):
    """Markdown emphasis where CommonMark accepts it next to Japanese text, an HTML tag otherwise."""
    t = text.strip()
    if not t:
        return text
    if _punct(t[0]) or _punct(t[-1]) or mark in t:
        return f"<{tag}>{t}</{tag}>"
    return f"{mark}{t}{mark}"


def inline(node, in_table=False):
    out = []
    for ch in node.children:
        if isinstance(ch, NavigableString):
            out.append(_squash(str(ch)))
            continue
        name, cls = ch.name, ch.get("class", [])
        inner = inline(ch, in_table)
        if name in ("b", "strong"):
            out.append(_wrap(inner, "**", "b"))
        elif name == "i":
            out.append(_wrap(inner, "*", "i"))
        elif name == "code":
            out.append(f"`{ch.get_text()}`")
        elif name in ("sub", "sup"):
            out.append(f"<{name}>{inner}</{name}>")
        elif name == "br":
            out.append("<br>")
        elif name == "span" and "qq" in cls:
            out.append(("<br>" if in_table else " ") + inner.strip())
        elif name == "span" and "stage" in cls:
            out.append(f"<i>{inner.strip()}</i><br>")
        else:
            out.append(inner)
    import re
    joined = "".join(out)
    joined = re.sub(r"([、。（「『【：]) +", r"\1", joined)
    joined = re.sub(r" +([、。）」』】：])", r"\1", joined)
    joined = re.sub(r"([、。）」』】：])(</b>|</i>|\*\*|\*) +", r"\1\2", joined)
    return re.sub(r" {2,}", " ", joined)


def block(node, indent=""):
    """Markdown lines of one block element."""
    name, cls = node.name, node.get("class", [])
    if name in ("p",):
        text = inline(node).strip()
        if "h" in cls:
            text = f"<b>{text}</b>"
        return [indent + text, ""] if text else []
    if name in ("h1", "h2", "h3"):
        no = node.find("span", class_="no")
        if no:
            num = no.get_text().strip()
            no.extract()
            text = f"{num}. {inline(node).strip()}"
        else:
            text = inline(node).strip()
        return ["#" * int(name[1]) + " " + text, ""]
    if name in ("ul", "ol"):
        lines = []
        for i, li in enumerate(node.find_all("li", recursive=False), 1):
            marker = f"{i}. " if name == "ol" else "- "
            pad = indent + " " * len(marker)
            head = inline_without_lists(li).strip()
            lines.append(indent + marker + head)
            for sub in li.find_all(["ul", "ol"], recursive=False):
                lines += [l for l in block(sub, pad) if l]
        return lines + [""]
    if name == "dl":
        lines = []
        for dt in node.find_all("dt", recursive=False):
            dd = dt.find_next_sibling("dd")
            lines.append(f"{indent}- <b>{inline(dt).strip()}</b>：{inline(dd).strip()}")
        return lines + [""]
    if name == "table":
        rows = node.find_all("tr")
        cells = [[inline(c, True).strip().replace("|", "\\|") or " " for c in r.find_all(["th", "td"])]
                 for r in rows]
        width = max(len(r) for r in cells)
        cells = [r + [" "] * (width - len(r)) for r in cells]
        lines = ["| " + " | ".join(cells[0]) + " |", "|" + "---|" * width]
        lines += ["| " + " | ".join(r) + " |" for r in cells[1:]]
        return lines + [""]
    if name == "figure":
        im = node.find("img")
        cap = node.find("figcaption")
        return [f"![{im['alt']}]({im['src']})", "", inline(cap).strip(), ""]
    if name == "div" and "callout" in cls:
        inner = []
        for ch in node.children:
            if isinstance(ch, Tag):
                inner += block(ch)
        while inner and not inner[-1]:
            inner.pop()
        return ["> " + l if l else ">" for l in inner] + [""]
    # containers
    lines = []
    for ch in node.children:
        if isinstance(ch, Tag):
            if ch.name == "p" and "kicker" in ch.get("class", []):
                continue
            lines += block(ch, indent)
    return lines


def inline_without_lists(li):
    clone = BeautifulSoup(str(li), "html.parser").li
    for sub in clone.find_all(["ul", "ol"], recursive=False):
        sub.extract()
    return inline(clone)


soup = BeautifulSoup(html, "html.parser")
page = soup.find("div", class_="page")
# The table of contents is a plain list in Markdown; the footer follows a rule.
foot = page.find("footer")
foot_lines = block(foot)
foot.extract()
md_lines = block(page) + ["---", ""] + foot_lines
md = "\n".join(md_lines)
import re  # noqa: E402
md = re.sub(r"\n{3,}", "\n\n", md).strip() + "\n"
assert "<img" not in md and "<p" not in md and "<div" not in md and "<li" not in md, "unconverted HTML"
OUT_DIR.mkdir(parents=True, exist_ok=True)
OUT.write_text(md, encoding="utf-8", newline="\n")
print(OUT, len(md) // 1024, "KiB")
