#!/usr/bin/env python3
"""Measure the numbers the algorithm documents state, and record them.
アルゴリズム解説文書が述べる数値を測り、記録する。

Each experiment below reproduces one group of statements in
`docs/algorithms.md` from the current code and writes its values, with the
fingerprints of the analysis code it ran on, to ``tests/doc_measurements.json``.
The documents cite those values by key (``<!--m:experiment.key-->``) and
``scripts/check_doc_numbers.py`` compares them, so a number in the documents is
exactly what an experiment here produced. A recording is stale, until the
experiment is run again, when the analysis code it ran on has changed and the
regression goldens have moved since (`check_doc_numbers.stale_experiments`).
以下の各実験は `docs/algorithms.md` の一群の記述を現在のコードで再現し、その値を、
実行した解析コードの指紋とともに ``tests/doc_measurements.json`` に書く。文書は
それらの値を項目名で引用し（``<!--m:experiment.key-->``）、
``scripts/check_doc_numbers.py`` が照合する。そのため文書の数値は、ここの実験が
出した値そのものである。実行した解析コードが変わり、かつその後に回帰テストの
ゴールデンが動いていると、実験をやり直すまで記録は古いものとして扱われる
（`check_doc_numbers.stale_experiments`）。

Usage
-----
``.venv\\Scripts\\python.exe scripts/measure_docs.py --list``
``.venv\\Scripts\\python.exe scripts/measure_docs.py --only kink_reference``
``.venv\\Scripts\\python.exe scripts/measure_docs.py``        (every experiment; slow)

Intermediate files go under ``.tmp/measure_docs``. Bundles that experiments
reuse go under ``.tmp/measure_docs/cache/<fingerprint>``, named by the code and
libraries that made them (`bundle_cache`), so a change to the analysis code is
analyzed afresh rather than measured on bundles the old code made; folders of
other fingerprints go to the recycle bin when a run starts. The kink marks the
``kink_reference`` experiments score against are in ``docs/data/``.
中間ファイルは ``.tmp/measure_docs`` に置く。実験が使い回すバンドルは、それを作った
コードとライブラリの指紋の名前を付けた ``.tmp/measure_docs/cache/<指紋>`` に置く
（`bundle_cache`）。解析コードが変われば、古いコードが作ったバンドルで測るのでは
なく解析し直す。実行を始めると、他の指紋のフォルダはごみ箱へ送る。``kink_reference`` の
実験が採点に使うキンクの印は ``docs/data/`` にある。
"""

from __future__ import annotations

import argparse
import contextlib
import copy
import functools
import hashlib
import json
import math
import sys
import time
from pathlib import Path
from typing import Callable, Dict, Optional, Sequence

ROOT = Path(__file__).resolve().parents[1]
for extra in (ROOT, ROOT / "scripts", ROOT / "tests"):
    if str(extra) not in sys.path:
        sys.path.insert(0, str(extra))

import bundle_cache  # noqa: E402
import check_doc_numbers  # noqa: E402
import doc_excerpts  # noqa: E402
from bundle_cache import closure  # noqa: E402

MEASUREMENTS = ROOT / "tests" / "doc_measurements.json"
WORK = ROOT / ".tmp" / "measure_docs"


@functools.lru_cache(maxsize=1)
def _cache_base() -> Path:
    """
    Return this run's bundle cache folder, made once per process.
    この実行のバンドルキャッシュフォルダを返す（プロセスごとに一度だけ作る）。

    Bundles an experiment reuses are analysis output, so they are kept under the
    fingerprint of the code and libraries that made them (`bundle_cache`); a
    change to either starts from an empty folder.
    実験が使い回すバンドルは解析の出力なので、それを作ったコードとライブラリの指紋の
    下に置く（`bundle_cache`）。どちらかが変われば空のフォルダから始める。
    """
    return bundle_cache.cache_root(WORK / "cache")


def cache_dir(name: str) -> Path:
    """
    Return a named bundle cache folder under this run's fingerprint.
    この実行の指紋の下にある、名前付きのバンドルキャッシュフォルダを返す。
    """
    return _cache_base() / name


# ----------------------------------------------------------------------------
# Code snapshots
# ----------------------------------------------------------------------------

def snapshot(modules: Sequence[str]) -> Dict[str, Dict[str, str]]:
    """Per-definition fingerprints of the given modules (`doc_excerpts`)."""
    return {rel: doc_excerpts.code_symbol_digests((ROOT / rel).read_text(encoding="utf-8"))
            for rel in modules}


# ----------------------------------------------------------------------------
# What an experiment ran on
# ----------------------------------------------------------------------------

@contextlib.contextmanager
def _watch_child_processes(spawned: list):
    """
    Note in `spawned` every child process the experiment starts.
    実験が起動する子プロセスを `spawned` に記録する。

    Code run in another process is invisible to `traced_run`, so a recording
    that started one cannot list what it ran on.
    別のプロセスで動いたコードは `traced_run` から見えないため、子プロセスを
    起動した記録は、何の上で動いたかを列挙できない。
    """
    import concurrent.futures
    import multiprocessing
    import subprocess

    targets = [(concurrent.futures.ProcessPoolExecutor, "__init__"),
               (multiprocessing.Process, "start"),
               (subprocess.Popen, "__init__")]
    originals = [getattr(owner, attr) for owner, attr in targets]

    def noting(original):
        @functools.wraps(original)
        def wrapper(*args, **kwargs):
            spawned.append(original.__qualname__)
            return original(*args, **kwargs)
        return wrapper

    for (owner, attr), original in zip(targets, originals):
        setattr(owner, attr, noting(original))
    try:
        yield
    finally:
        for (owner, attr), original in zip(targets, originals):
            setattr(owner, attr, original)


def traced_run(func: Callable[[], dict]):
    """
    Run an experiment and list the project definitions it executed.
    実験を実行し、実行したプロジェクトの定義を列挙する。

    Returns
    -------
    tuple
        ``(values, depends)``. `depends` maps each project file to the
        `doc_excerpts.code_symbol_digests` keys of the definitions that ran and
        of those they name (`dependencies`); ``None`` when the experiment
        started a child process, whose code cannot be seen.
        ``(値, depends)``。`depends` はプロジェクトの各ファイルを、実行された定義と
        それが名指す定義の `doc_excerpts.code_symbol_digests` のキーへ対応づける
        （`dependencies`）。実験が子プロセスを起動したときは、そのコードが見えないため
        ``None``。

    Raises
    ------
    RuntimeError
        On Python older than 3.12, which has no `sys.monitoring`.

    Notes
    -----
    `sys.monitoring` reports the first start of each code object and is then
    told to stop reporting it, so following the calls costs almost nothing.
    `sys.monitoring` は各コードオブジェクトの最初の開始だけを知らせ、その後は
    知らせないよう指示されるため、呼び出しを追う費用はほとんど掛からない。
    This script is a maintainer tool, so it requires Python 3.12 or later
    while the package itself supports 3.11.
    このスクリプトは保守用の道具なので、パッケージ本体が 3.11 に対応していても、
    Python 3.12 以上を必要とする。
    """
    if sys.version_info < (3, 12):
        raise RuntimeError(
            "scripts/measure_docs.py needs Python 3.12 or later (sys.monitoring); "
            f"this is Python {sys.version_info.major}.{sys.version_info.minor}.")
    mon = sys.monitoring
    tool = next(i for i in range(6) if mon.get_tool(i) is None)
    started: set = set()

    def on_start(code, _offset):
        started.add(code)
        return mon.DISABLE

    spawned: list = []
    mon.use_tool_id(tool, "measure_docs")
    try:
        mon.register_callback(tool, mon.events.PY_START, on_start)
        mon.set_events(tool, mon.events.PY_START)
        mon.restart_events()
        with _watch_child_processes(spawned):
            values = func()
    finally:
        mon.set_events(tool, 0)
        mon.register_callback(tool, mon.events.PY_START, None)
        mon.free_tool_id(tool)
    if spawned:
        return values, None
    return values, dependencies(started)


def _definition_key(qualname: str, keys) -> str:
    """
    Map a code object's qualified name to its `code_symbol_digests` key.
    コードオブジェクトの修飾名を、その `code_symbol_digests` のキーへ対応づける。
    """
    name = qualname.split(".<locals>")[0]
    if name in keys:
        return name
    parts = name.split(".")
    if len(parts) > 1 and f"{parts[0]}.<body>" in keys:
        return f"{parts[0]}.<body>"
    return doc_excerpts.MODULE_STATEMENTS


def _project_imports(rel: str, source: str) -> Dict[str, tuple]:
    """
    Map each name a module imports from project code to (file, name).
    モジュールがプロジェクトのコードから import した名前を、(ファイル, 名前) へ対応づける。

    A name bound to a whole module maps to that file and ``None``.
    モジュール全体に束縛された名前は、そのファイルと ``None`` へ対応づける。
    """
    import ast

    package = Path(rel).parent
    out: Dict[str, tuple] = {}

    def file_of(dotted: str) -> Optional[str]:
        path = Path(*dotted.split(".")).with_suffix(".py")
        return path.as_posix() if (ROOT / path).is_file() else None

    for stmt in ast.parse(source).body:
        if isinstance(stmt, ast.ImportFrom):
            base = package
            for _ in range(max(stmt.level - 1, 0)):
                base = base.parent
            prefix = (base.as_posix().replace("/", ".") + ".") if stmt.level else ""
            module = (prefix + (stmt.module or "")).strip(".")
            for alias in stmt.names:
                bound = alias.asname or alias.name
                target = file_of(f"{module}.{alias.name}") if module else file_of(alias.name)
                if target:
                    out[bound] = (target, None)
                elif module and file_of(module):
                    out[bound] = (file_of(module), alias.name)
        elif isinstance(stmt, ast.Import):
            for alias in stmt.names:
                target = file_of(alias.name)
                if target:
                    out[alias.asname or alias.name.split(".")[0]] = (target, None)
    return out


def dependencies(started) -> Dict[str, list]:
    """
    The definitions a run depends on, from the code objects it started.
    実行が開始したコードオブジェクトから、その実行が依存する定義を求める。

    Parameters
    ----------
    started
        Code objects that started during the run.
        実行中に開始したコードオブジェクト。

    Returns
    -------
    dict
        Project file to sorted `code_symbol_digests` keys: every definition
        that ran, every definition those name (a constant, a class with its
        fields, an import, and through a project import the definition it
        brings in), repeated until nothing is added, and each file's
        module-level statements.
        プロジェクトのファイルから、ソート済みの `code_symbol_digests` のキーへの
        対応。実行された定義、それらが名指す定義（定数、フィールドを含むクラス、
        import、プロジェクト内の import を通じて取り込む定義）を、増えなくなるまで
        繰り返し加え、各ファイルのモジュールレベルの文も含める。
    """
    project = set(doc_excerpts.project_code_paths(ROOT))
    sources: Dict[str, str] = {}
    keys: Dict[str, Dict[str, str]] = {}
    wanted: Dict[str, set] = {}

    def load(rel: str) -> bool:
        if rel not in project:
            return False
        if rel not in sources:
            sources[rel] = (ROOT / rel).read_text(encoding="utf-8")
            keys[rel] = doc_excerpts.code_symbol_digests(sources[rel])
            wanted[rel] = {doc_excerpts.MODULE_STATEMENTS}
        return True

    for code in started:
        try:
            rel = Path(code.co_filename).resolve().relative_to(ROOT).as_posix()
        except ValueError:
            continue
        if load(rel):
            wanted[rel].add(_definition_key(code.co_qualname, keys[rel]))

    done: Dict[str, set] = {}
    while any(wanted[r] - done.get(r, set()) for r in list(wanted)):
        for rel in list(wanted):
            new = wanted[rel] - done.get(rel, set())
            if not new:
                continue
            done.setdefault(rel, set()).update(new)
            names = doc_excerpts._referenced_names(sources[rel], new) | {
                k.split(":", 1)[1] for k in new if k.startswith("import:")}
            imports = _project_imports(rel, sources[rel])
            for key in keys[rel]:
                base = key.split("#")[0]
                if (base in names or base.split(".")[0] in names
                        or (base.startswith("import:") and base[7:] in names)):
                    wanted[rel].add(key)
            for name in names:
                if name not in imports:
                    continue
                target, attr = imports[name]
                if not load(target):
                    continue
                if attr is not None:
                    wanted[target].update(
                        k for k in keys[target]
                        if k.split("#")[0] == attr or k.startswith(f"{attr}."))
                else:
                    wanted[target].update(
                        k for k in keys[target]
                        if k.split("#")[0].split(".")[0] in names)
    return {rel: sorted(ks) for rel, ks in sorted(wanted.items())}


# ----------------------------------------------------------------------------
# Experiments
# ----------------------------------------------------------------------------

EXPERIMENTS: Dict[str, dict] = {}


def experiment(name: str, roots: Sequence[str], description: str):
    """Register an experiment that depends on the analysis modules `roots` reach."""
    def wrap(func: Callable[[], dict]) -> Callable[[], dict]:
        EXPERIMENTS[name] = dict(func=func, roots=list(roots), description=description)
        return func
    return wrap


@contextlib.contextmanager
def patched(module, **values):
    """Temporarily replace module constants, restoring them afterwards."""
    old = {k: getattr(module, k) for k in values}
    for k, v in values.items():
        setattr(module, k, v)
    try:
        yield
    finally:
        for k, v in old.items():
            setattr(module, k, v)


def reading_each_bundle_once(func: Callable[[], dict]) -> Callable[[], dict]:
    """
    Run an experiment with each bundle's tracking image read from disk once.
    各バンドルの追跡用の画像をディスクから 1 回だけ読んで、実験を実行する。

    `measure.load_tracking_image` opens the bundle file several times, and an
    experiment that builds one bundle's fibers on every centerline method
    asked for the same file once per method. Within the experiment the first
    load of a bundle is kept untouched and every load, the first included, gets
    a deep copy of it, so each caller still receives an image of its own to
    set a centerline on and trace. A bundle written again is read again: the
    file's modification time is part of what identifies a load.
    `measure.load_tracking_image` はバンドルのファイルを何度も開く。1 つのバンドルの
    繊維をすべての中心線の方法で組み立てる実験は、方法ごとに同じファイルを読んで
    いた。実験の中では、バンドルの最初の読み込み結果に手を付けずに保持し、最初の
    回も含めてすべての読み込みにその深い複製を渡す。そのため呼び出し側は、中心線を
    設定して追跡するための自分専用の画像をこれまでどおり受け取る。書き直された
    バンドルは読み直す。ファイルの更新時刻を、読み込みを区別する要素に含めている。
    """
    @functools.wraps(func)
    def wrapper() -> dict:
        from afm_nanofiber_analyzer import measure
        real = measure.load_tracking_image
        first: dict = {}

        def load(bundle_path, *sizes, **named):
            key = (str(bundle_path), Path(bundle_path).stat().st_mtime_ns, sizes,
                   tuple(sorted(named.items())))
            if key not in first:
                first[key] = real(bundle_path, *sizes, **named)
            return copy.deepcopy(first[key])

        with patched(measure, load_tracking_image=load):
            return func()
    return wrapper


@experiment(
    "kink_reference",
    ["afm_nanofiber_analyzer/pipeline.py", "afm_nanofiber_analyzer/measure.py", "afm_nanofiber_analyzer/kink_detector.py", "afm_nanofiber_analyzer/centerline.py"],
    "Score the kink rule, its variants and the earlier polyline rule against the "
    "visual reference of clear kinks on the three bundled scans "
    "(scripts/kink_reference_score.py procedure).",
)
def kink_reference() -> dict:
    import numpy as np
    import kink_reference_score as krs
    from afm_nanofiber_analyzer import centerline as cl
    from afm_nanofiber_analyzer import kink_detector as kd
    from afm_nanofiber_analyzer.kink_detector import KinkDetector
    from afm_nanofiber_analyzer.pipeline import ProcParams

    refs = krs.load_reference()
    keys = ("ref", "found", "displaced", "merged", "missed", "false", "exempt",
            "unjudged", "unjudged_on_clear")

    def load(method):
        cache = str(cache_dir("kink_reference_" + method))
        params = ProcParams(centerline_method=method)
        return {name: krs.prepare_scan(name, cache, params) for name in krs.SCANS}

    def total(scans, detector, old_rule=False):
        out = dict.fromkeys(keys, 0)
        for name, (_image, fibers) in scans.items():
            if old_rule:
                kinks = []
                for i, f in enumerate(fibers):
                    x = np.asarray(f.skeleton_xtrack, float) + float(f.data[0])
                    y = np.asarray(f.skeleton_ytrack, float) + float(f.data[1])
                    idx, _a, _d = detector.kinks_and_decomposed_from_track(x, y)
                    kinks += [dict(x=float(x[k]), y=float(y[k]), w=float(f.width_px), fiber=i)
                              for k in idx]
                res = krs.score(refs[name], kinks, [])
            else:
                kinks, unjudged = krs.detect(fibers, detector)
                res = krs.score(refs[name], kinks, unjudged)
            for k in keys:
                out[k] += res[k]
        return out

    values: dict = {"scans": len(krs.SCANS)}
    base = KinkDetector()
    default = load(cl.HALF_MAX_025W_CENTERLINE)
    results = {"default": total(default, base),
               "noise3": total(default, KinkDetector(noise_sigmas=3.0)),
               "noise4": total(default, KinkDetector(noise_sigmas=4.0))}
    sensitivity = {}
    for name, vals, label in (("_CORE_WIDTHS", (0.6, 0.9), "core"),
                              ("_FLANK_WIDTHS", (0.75, 1.5), "flank"),
                              ("_HEADING_SIGMA_WIDTHS", (0.15, 0.35), "heading"),
                              ("END_MARGIN_WIDTHS", (1.0, 2.0), "end"),
                              ("_SUPPRESS_WIDTHS", (0.5, 1.0), "suppress")):
        for v in vals:
            with patched(kd, **{name: v}):
                sensitivity[f"{label}_{v:g}"] = total(default, base)
    for factor in (0.6, 1.4):
        with patched(cl, _FRAME_SIGMA_WIDTHS=cl._FRAME_SIGMA_WIDTHS * factor,
                     _OFFSET_SMOOTH_WIDTHS=cl._OFFSET_SMOOTH_WIDTHS * factor):
            sensitivity[f"line_x{factor:g}"] = total(load(cl.HALF_MAX_025W_CENTERLINE), base)
    results.update({f"sens_{k}": v for k, v in sensitivity.items()})
    results["old_rule"] = total(default, KinkDetector(
        threshold_distance=3.0, threshold_angle_from_decomposed_indices=math.radians(150.0)),
        old_rule=True)
    wide = load(cl.HALF_MAX_05W_CENTERLINE)
    results["hm05"] = total(wide, base)
    with patched(cl, _WIDE_SMOOTH_WIDTHS=cl._WIDE_SMOOTH_WIDTHS * 1.4):
        results["hm05_line_x1.4"] = total(load(cl.HALF_MAX_05W_CENTERLINE), base)
    with patched(kd, _HEADING_SIGMA_WIDTHS=0.35):
        results["hm05_heading_0.35"] = total(wide, base)
    with patched(kd, _CORE_WIDTHS=0.6):
        results["hm05_core_0.6"] = total(wide, base)
    results["skeleton_pixels"] = total(load(cl.SKELETON_PIXEL_LINE), base)

    for variant, counts in results.items():
        for k, v in counts.items():
            values[f"{variant}.{k}"] = v
    values["clear_marks"] = results["default"]["ref"]
    # The unmatched detections of the default rule: how many only just clear the
    # threshold, and how many read shallower than it from their arms.
    # 既定の規則の一致しない検出のうち、しきい値をわずかに超えるだけのものと、腕から
    # 読むとしきい値より浅いものの数。
    false_items = []
    for name, (_image, fibers) in default.items():
        kinks, unjudged = krs.detect(fibers, base)
        res = krs.score(refs[name], kinks, unjudged)
        false_items += res["false_list"]
        # The default rule per scan, so a total is not read as one scan's behaviour.
        # 合計を 1 つの走査の振る舞いと読まないよう、既定の規則を走査ごとにも記録する。
        for k in ("ref", "found", "displaced", "missed", "false", "exempt"):
            values[f"default.{name}.{k}"] = res[k]
        values[f"default.{name}.detections"] = len(kinks)
    values["default.detections"] = sum(values[f"default.{name}.detections"] for name in default)
    threshold = 180.0 - ProcParams().kinkangle_deg
    values["default.false_excess_30_40"] = sum(threshold <= k["excess_deg"] <= threshold + 10
                                               for k in false_items)
    values["default.false_arm_turn_below_threshold"] = sum(
        180.0 - k["interior_deg"] < threshold for k in false_items)
    kink_sens = [v for k, v in sensitivity.items() if not k.startswith("line_")]
    all_sens = list(sensitivity.values())
    values["sens_kink_lengths.found_range"] = [min(r["found"] for r in kink_sens),
                                               max(r["found"] for r in kink_sens)]
    values["sens_kink_lengths.false_range"] = [min(r["false"] for r in kink_sens),
                                               max(r["false"] for r in kink_sens)]
    values["sens_all.found_range"] = [min(r["found"] for r in all_sens),
                                      max(r["found"] for r in all_sens)]
    values["sens_all.false_range"] = [min(r["false"] for r in all_sens),
                                      max(r["false"] for r in all_sens)]
    for n in (3, 4):
        values[f"noise{n}.lost"] = results["default"]["found"] - results[f"noise{n}"]["found"]
        values[f"noise{n}.fewer_false"] = results["default"]["false"] - results[f"noise{n}"]["false"]
    hm05_stronger = [results[k]["missed"] for k in
                     ("hm05_line_x1.4", "hm05_heading_0.35", "hm05_core_0.6")]
    values["hm05_stronger.missed_range"] = [min(hm05_stronger), max(hm05_stronger)]
    return values


@experiment(
    "kink_rule_sweep",
    ["afm_nanofiber_analyzer/pipeline.py", "afm_nanofiber_analyzer/measure.py", "afm_nanofiber_analyzer/kink_detector.py", "afm_nanofiber_analyzer/centerline.py"],
    "Synthetic kinked, straight, arc and sine fibers over apparent width and "
    "pixel noise, scored against the analytic centerline "
    "(scripts/kink_rule_sweep.py with the base rule and a 3-sigma noise floor).",
)
def kink_rule_sweep() -> dict:
    import numpy as np
    import kink_rule_sweep as sweep

    # The bundles go in the fingerprinted cache and are reused: nearly all of
    # the sweep's time is drawing and analyzing its scans, which a change to
    # the code that reads bundles does not affect.
    # バンドルは指紋付きのキャッシュに置いて使い回す。掃引の時間のほとんどは画像の
    # 描画と解析であり、バンドルを読む側のコードの変更はそれに影響しない。
    class Args:
        out = str(cache_dir("kink_rule_sweep"))
        quick = False
        variants = ["base", "k3"]
        jobs = sweep.default_jobs()
        reuse = True

    rows = sweep.run(Args)
    values: dict = {}
    for w in sweep.WIDTHS_PX:
        sub = [r for r in rows if r["W_px"] == w and r["variant"] == "base"]
        measured = [r["W_measured_px"] for r in sub if np.isfinite(r["W_measured_px"])
                    and r["family"] == "straight"]
        values[f"W{w:g}.measured_width_px"] = float(np.median(measured)) if measured else None
        for fam in ("kink120", "kink140", "kink145"):
            s = [r for r in sub if r["family"] == fam]
            values[f"W{w:g}.{fam}.found"] = int(sum(r["found"] for r in s))
            values[f"W{w:g}.{fam}.cases"] = len(s)
            for noise in sweep.NOISES_NM:
                sn = [r for r in s if r["noise_nm"] == noise]
                values[f"W{w:g}.n{noise:.2f}.{fam}.found"] = int(sum(r["found"] for r in sn))
        judged = [r for r in sub if r["found"] and r["family"] != "kink165"]
        if judged:
            values[f"W{w:g}.arm_error_deg"] = float(np.median(
                [abs(r["arm_interior_deg"] - r["true_interior_deg"]) for r in judged]))
            values[f"W{w:g}.excess_error_deg"] = float(np.median(
                [abs((180.0 - r["excess_deg"]) - r["true_interior_deg"]) for r in judged]))
        for noise in sweep.NOISES_NM:
            for variant in ("base", "k3"):
                sv = [r for r in rows if r["W_px"] == w and r["noise_nm"] == noise
                      and r["variant"] == variant]
                smooth = [r for r in sv if not np.isfinite(r["true_interior_deg"])]
                um = sum(r["length_um"] for r in smooth)
                values[f"W{w:g}.n{noise:.2f}.{variant}.fp_per_um"] = (
                    sum(r["false"] for r in smooth) / um if um else None)
                values[f"W{w:g}.n{noise:.2f}.{variant}.kinked_found"] = int(sum(
                    r["found"] for r in sv if r["family"] in ("kink120", "kink140", "kink145")))
                values[f"W{w:g}.n{noise:.2f}.{variant}.reported_on_smooth"] = int(
                    sum(r["false"] for r in smooth))
                values[f"W{w:g}.n{noise:.2f}.{variant}.kink165_reported"] = int(
                    sum(r["kinks"] for r in sv if r["family"] == "kink165"))
    return values


@experiment(
    "bg_timing",
    ["afm_nanofiber_analyzer/pipeline.py"],
    "Wall time of the three background methods on the bundled 1024 x 1024 "
    "Bruker scan, second of two runs, on the machine that ran this script.",
)
def bg_timing() -> dict:
    from dataclasses import replace
    from afm_nanofiber_analyzer.afm_io import load_afm_text
    from afm_nanofiber_analyzer.pipeline import ProcParams, build_stages
    from afm_nanofiber_analyzer.processed_image import ProcessedImage

    arr = load_afm_text(str(ROOT / "testdata" / "NDTOC250306.000.txt"))
    arr = arr[0] if isinstance(arr, tuple) else arr
    values = {"image_rows": int(arr.shape[0]), "image_cols": int(arr.shape[1])}
    for method in ("trendfill", "tophat", "spline1d"):
        stage = build_stages(replace(ProcParams(), bg_method=method)).bg_calibrator
        times = []
        for _ in range(2):
            image = ProcessedImage(arr, "timing")
            t0 = time.perf_counter()
            stage(image)
            times.append(time.perf_counter() - t0)
        values[f"{method}.seconds"] = times[-1]
    b = build_stages(ProcParams()).bg_calibrator
    for _ in range(2):
        t0 = time.perf_counter(); dx, dy = b._difXY(arr)
        t1 = time.perf_counter(); _hx, _hy, ox, oy = b._bg_fit(dx, dy)
        t2 = time.perf_counter(); tx, ty = b._dif_sep(dx, dy, ox, oy)
        fx, fy = b._extract_fiber(tx, ty)
        t4 = time.perf_counter(); b._bg_generate(arr, fx, fy)
        t5 = time.perf_counter()
    values["trendfill.bg_fit_seconds"] = t2 - t1
    values["trendfill.bg_generate_seconds"] = t5 - t4
    values["trendfill.bg_fit_over_bg_generate"] = (t2 - t1) / (t5 - t4)
    return values


@experiment(
    "thinning_example",
    ["afm_nanofiber_analyzer/skeletonizer.py"],
    "The five-pixel band with a one-pixel hole and a two-pixel bump drawn in "
    "section 3.1, thinned by skimage.morphology.thin.",
)
def thinning_example() -> dict:
    import numpy as np
    from skimage.morphology import skeletonize, thin

    rows = [
        "........................",
        ".......#................",
        ".......#................",
        "..####################..",
        "..####################..",
        "..############.#######..",
        "..####################..",
        "..####################..",
    ]
    mask = np.array([[c == "#" for c in r] for r in rows])
    band_rows = [i for i, r in enumerate(rows) if r.count("#") > 5]
    band_cols = np.flatnonzero(mask[band_rows[0]])
    t = thin(mask)
    centre = band_rows[len(band_rows) // 2]
    line_cols = np.flatnonzero(t[centre])
    bump_col = int(np.flatnonzero(mask[1])[0])
    branch = int(t[:centre, bump_col].sum())
    return {
        "band_width_px": len(band_rows),
        "bump_height_px": int(mask[:band_rows[0], bump_col].sum()),
        "branch_length_px": branch,
        "shortening_per_end_px": int(line_cols.min() - band_cols.min()),
        "skeletonize_of_thin_unchanged": int(bool((skeletonize(t) == t).all())),
        "thin_and_skeletonize_differ": int(bool((skeletonize(mask) != t).any())),
    }


@experiment(
    "border_padding",
    ["afm_nanofiber_analyzer/pipeline.py", "afm_nanofiber_analyzer/skeletonizer.py"],
    "Thinning with and without the replicated border, compared outside the "
    "border band, on the binarized masks of the three bundled scans.",
)
def border_padding() -> dict:
    import numpy as np
    import kink_reference_score as krs
    from skimage.morphology import thin
    from afm_nanofiber_analyzer.blosc2_io import load_bundle
    from afm_nanofiber_analyzer.pipeline import ProcParams, process_file
    from afm_nanofiber_analyzer.skeletonizer import DEFAULT_BORDER_PAD as pad, thin_ignoring_image_border

    identical = 0
    cache = cache_dir("kink_reference_half_max_025w")
    for rel in krs.SCANS.values():
        stem = Path(rel).stem
        bundle = cache / (stem + ".b2z")
        if not bundle.is_file():
            cache.mkdir(parents=True, exist_ok=True)
            bundle = Path(process_file(str(ROOT / rel), ProcParams(), output_dir=str(cache)).bundle_path)
        data = load_bundle(str(bundle))
        data = data[0] if isinstance(data, tuple) else data
        mask = (np.asarray(data["binarized"]) > 0).astype(np.uint8)
        plain = thin(mask).astype(np.uint8)
        padded = thin_ignoring_image_border(mask)
        h, w = mask.shape
        identical += int((plain[pad:h - pad, pad:w - pad] == padded[pad:h - pad, pad:w - pad]).all())
    return {"scans": len(krs.SCANS), "identical_inside_band": identical}


def _raw_scan(rel: str):
    from afm_nanofiber_analyzer.afm_io import load_afm_text
    arr = load_afm_text(str(ROOT / rel))
    return arr[0] if isinstance(arr, tuple) else arr


def _trendfill_mask(arr):
    """The dilated fiber mask `_bg_generate` fills, on the [1:, 1:] grid."""
    import numpy as np
    from afm_nanofiber_analyzer.pipeline import ProcParams, build_stages
    bg = build_stages(ProcParams()).bg_calibrator
    bg._detect_fiber_mask(arr)
    bg_only, _ = bg._bg_generate(arr, bg.tri_difx_fill, bg.tri_dify_fill)
    return np.isnan(bg_only)


def _default_bundle(rel: str):
    """The default-parameter bundle of a bundled scan (shared with kink_reference)."""
    from afm_nanofiber_analyzer.blosc2_io import load_bundle
    from afm_nanofiber_analyzer.pipeline import ProcParams, process_file
    cache = cache_dir("kink_reference_half_max_025w")
    bundle = cache / (Path(rel).stem + ".b2z")
    if not bundle.is_file():
        cache.mkdir(parents=True, exist_ok=True)
        bundle = Path(process_file(str(ROOT / rel), ProcParams(), output_dir=str(cache)).bundle_path)
    data = load_bundle(str(bundle))
    return data[0] if isinstance(data, tuple) else data


@experiment(
    "bg_stats",
    ["afm_nanofiber_analyzer/pipeline.py"],
    "Per bundled scan: the slope of the least-squares plane through the raw heights, "
    "the median width of the dilated trendfill fiber mask (twice the distance to its "
    "edge along its medial axis), the height the plane falls across that width, the "
    "peak-to-peak of the quadratic part left after the plane, and the median "
    "calibrated height under the default skeleton.",
)
def bg_stats() -> dict:
    import numpy as np
    import kink_reference_score as krs
    from scipy.ndimage import distance_transform_edt
    from skimage.morphology import skeletonize

    values: dict = {}
    for name, rel in krs.SCANS.items():
        arr = _raw_scan(rel)
        h, w = arr.shape
        yy, xx = np.mgrid[0:h, 0:w].astype(float)
        design = np.column_stack([xx.ravel(), yy.ravel(), np.ones(h * w)])
        coef, *_ = np.linalg.lstsq(design, arr.ravel(), rcond=None)
        slope = float(np.hypot(coef[0], coef[1]))
        resid = arr - (design @ coef).reshape(h, w)
        xn = xx / (w - 1) * 2 - 1
        yn = yy / (h - 1) * 2 - 1
        quad_terms = np.column_stack([t.ravel() for t in (xn * xn, yn * yn, xn * yn,
                                                          xn, yn, np.ones_like(xn))])
        qc, *_ = np.linalg.lstsq(quad_terms, resid.ravel(), rcond=None)
        quad = (quad_terms[:, :3] @ qc[:3]).reshape(h, w)
        mask = _trendfill_mask(arr)
        width = float(np.median(2.0 * distance_transform_edt(mask)[skeletonize(mask)]))
        data = _default_bundle(rel)
        cal = np.asarray(data["calibrated"], float)
        skel = np.asarray(data["skeletonized"]) > 0
        values[f"{name}.plane_slope_nm_per_px"] = slope
        values[f"{name}.hole_width_px"] = width
        values[f"{name}.drop_across_hole_nm"] = slope * width
        values[f"{name}.quadratic_p2p_nm"] = float(quad.max() - quad.min())
        values[f"{name}.skeleton_height_median_nm"] = float(np.median(cal[skel]))
    return values


@experiment(
    "line_steps",
    ["afm_nanofiber_analyzer/pipeline.py", "afm_nanofiber_analyzer/bg_calibrator.py"],
    "Per bundled scan: the median absolute step between the median heights of "
    "adjacent rows (scan lines), each row's median taken over its lowest 60 % of "
    "pixels so that fibers stay out of it, after a least-squares plane is removed, "
    "for the raw scan and for the image calibrated by trendfill and by tophat at "
    "their defaults.",
)
def line_steps() -> dict:
    import numpy as np
    import kink_reference_score as krs
    from afm_nanofiber_analyzer.pipeline import ProcParams, build_stages
    from afm_nanofiber_analyzer.processed_image import ProcessedImage

    def step(img):
        h, w = img.shape
        yy, xx = np.mgrid[0:h, 0:w].astype(float)
        design = np.column_stack([xx.ravel(), yy.ravel(), np.ones(h * w)])
        coef, *_ = np.linalg.lstsq(design, img.ravel(), rcond=None)
        flat = img - (design @ coef).reshape(h, w)
        top = np.quantile(flat, 0.6, axis=1)
        rows = np.array([np.median(r[r <= t]) for r, t in zip(flat, top)])
        return float(np.median(np.abs(np.diff(rows))))

    values: dict = {}
    for name, rel in krs.SCANS.items():
        arr = np.asarray(_raw_scan(rel), float)
        values[f"{name}.raw_nm"] = step(arr[1:, 1:])
        for method in ("trendfill", "tophat"):
            image = ProcessedImage(arr.copy(), name, None)
            build_stages(ProcParams(bg_method=method)).bg_calibrator(image)
            values[f"{name}.{method}_nm"] = step(np.asarray(image.calibrated_image, float))
    for method in ("trendfill", "tophat"):
        ratios = [values[f"{n}.{method}_nm"] / values[f"{n}.raw_nm"] for n in krs.SCANS]
        values[f"{method}.over_raw_range"] = [min(ratios), max(ratios)]
    over = [values[f"{n}.tophat_nm"] / values[f"{n}.trendfill_nm"] for n in krs.SCANS]
    values["tophat_over_trendfill_range"] = [min(over), max(over)]
    return values


@experiment(
    "bg_fill",
    ["afm_nanofiber_analyzer/bg_calibrator.py"],
    "Square holes of 21 px cut into fiber-free background of the tunicate scan: how far "
    "the smoothed background estimate inside each hole, and on the genuine background "
    "beside it, moves from the estimate made with those pixels known, for each "
    "combination of detrending (none, plane, quadratic) and filler (nearest background "
    "pixel, OpenCV Navier-Stokes inpainting with radius 3).",
)
def bg_fill() -> dict:
    import cv2
    import numpy as np
    import kink_reference_score as krs
    from scipy import signal
    from scipy.ndimage import distance_transform_edt, binary_dilation
    from afm_nanofiber_analyzer.pipeline import ProcParams

    params = ProcParams()
    half = 10          # a 21-px hole
    pad = 45           # crop margin around a hole: beyond the smoothing window
    n_holes = 20
    arr = _raw_scan(krs.SCANS["tunicate"])
    crop = arr[1:, 1:].astype(float)
    fiber = _trendfill_mask(arr)
    h, w = crop.shape
    yy, xx = np.mgrid[0:h, 0:w].astype(float)
    xn = xx / (w - 1) * 2 - 1
    yn = yy / (h - 1) * 2 - 1
    terms = {"plane": (xn, yn, np.ones_like(xn)),
             "quadratic": (xn * xn, yn * yn, xn * yn, xn, yn, np.ones_like(xn))}

    def trend(kind, valid):
        if kind == "none":
            return np.zeros_like(crop)
        t = terms[kind]
        design = np.column_stack([v[valid] for v in t])
        coef, *_ = np.linalg.lstsq(design, crop[valid], rcond=None)
        return sum(c * v for c, v in zip(coef, t))

    def estimate(valid, tr, filler, win):
        y0, y1, x0, x1 = win
        sub = (crop - tr)[y0:y1, x0:x1]
        hole = ~valid[y0:y1, x0:x1]
        if filler == "nearest":
            idx = distance_transform_edt(hole, return_distances=False, return_indices=True)
            filled = sub[tuple(idx)]
        else:
            filled = cv2.inpaint(sub.astype(np.float32), hole.astype(np.uint8), 3,
                                 cv2.INPAINT_NS).astype(float)
        smoothed = signal.savgol_filter(filled, params.savgol_window, params.savgol_polyorder)
        return smoothed + tr[y0:y1, x0:x1], filled + tr[y0:y1, x0:x1]

    # Hole centres on a coarse grid, where the hole and its surroundings are free of fibers.
    free = ~binary_dilation(fiber, iterations=half + params.savgol_window)
    centres = [(y, x) for y in range(pad, h - pad, 37) for x in range(pad, w - pad, 37)
               if free[y, x]]
    # Use every fiber-free centre when there are fewer than `n_holes`; the
    # count actually used is what the record states.
    # 繊維の無い中心が `n_holes` に満たなければ、あるだけ使う。記録するのは
    # 実際に使った数である。
    n_holes = min(n_holes, len(centres))
    rng = np.random.default_rng(0)
    centres = [centres[i] for i in sorted(rng.choice(len(centres), n_holes, replace=False))]
    values: dict = {"holes": n_holes, "hole_size_px": 2 * half + 1}
    valid = ~fiber
    trends = {k: trend(k, valid) for k in ("none", "plane", "quadratic")}
    for kind in ("none", "plane", "quadratic"):
        for filler in ("nearest", "inpaint"):
            inside, beside, fill_error = [], [], []
            for cy, cx in centres:
                win = (cy - pad, cy + pad + 1, cx - pad, cx + pad + 1)
                with_hole = valid.copy()
                with_hole[cy - half:cy + half + 1, cx - half:cx + half + 1] = False
                tr2 = trends[kind] if kind == "none" else trend(kind, with_hole)
                base, _ = estimate(valid, trends[kind], filler, win)
                moved, filled = estimate(with_hole, tr2, filler, win)
                diff = np.abs(moved - base)
                hole_local = ~with_hole[win[0]:win[1], win[2]:win[3]] & valid[win[0]:win[1], win[2]:win[3]]
                inside.append(float(diff[hole_local].max()))
                ring = binary_dilation(hole_local, iterations=params.savgol_window // 2) & ~hole_local
                beside.append(float(diff[ring].max()))
                # The filled values themselves, before smoothing, against the heights
                # that were actually measured there.
                # 平滑化前の充填値そのものを、そこで実際に測られた高さと比べる。
                actual = crop[win[0]:win[1], win[2]:win[3]]
                fill_error.append(float(np.abs(filled - actual)[hole_local].max()))
            values[f"{kind}.{filler}.fill_error_median_nm"] = float(np.median(fill_error))
            values[f"{kind}.{filler}.fill_error_max_nm"] = float(np.max(fill_error))
            values[f"{kind}.{filler}.inside_median_nm"] = float(np.median(inside))
            values[f"{kind}.{filler}.inside_max_nm"] = float(np.max(inside))
            values[f"{kind}.{filler}.beside_median_nm"] = float(np.median(beside))
            values[f"{kind}.{filler}.beside_max_nm"] = float(np.max(beside))
    return values


# Runs in a worktree of tag v1.0.0, whose package is named `lib`.
# タグ v1.0.0 の作業ツリーで動く。その版のパッケージ名は `lib` である。
_LEGACY_SCRIPT = """
import sys, numpy as np
sys.path.insert(0, sys.argv[1])
from lib.pipeline import ProcParams, build_stages
from lib.processed_image import ProcessedImage
arr = np.load(sys.argv[2])
image = ProcessedImage(arr, "legacy")
build_stages(ProcParams()).bg_calibrator(image)
np.save(sys.argv[3], np.asarray(image.calibrated_image, dtype=float))
"""


@experiment(
    "bg_legacy_halo",
    ["afm_nanofiber_analyzer/pipeline.py", "afm_nanofiber_analyzer/bg_calibrator.py"],
    "A synthetic 512 x 512 scan: a plane rising along X at the steepest slope of the "
    "bundled scans (0.24 nm/px), one straight fiber across it (Gaussian section, 8 nm "
    "high, sigma 3 px) and 0.05 nm noise, calibrated by the default background method "
    "of release 1.0.0 (run from a worktree of tag v1.0.0) and of the current code: "
    "the highest and lowest calibrated background beside the fiber.",
)
def bg_legacy_halo() -> dict:
    import subprocess
    import numpy as np
    from afm_nanofiber_analyzer.pipeline import ProcParams, build_stages
    from afm_nanofiber_analyzer.processed_image import ProcessedImage

    n, slope, height, sigma = 512, 0.24, 8.0, 3.0
    xx = np.tile(np.arange(n, dtype=float), (n, 1))
    axis = n / 2 + 0.3
    fiber = height * np.exp(-0.5 * ((xx - axis) / sigma) ** 2)
    rng = np.random.default_rng(0)
    arr = slope * xx + fiber + rng.normal(0.0, 0.05, xx.shape)
    WORK.mkdir(parents=True, exist_ok=True)
    src = WORK / "bg_legacy_input.npy"
    np.save(src, arr)

    tree = WORK / "worktree_v1.0.0"
    if not tree.is_dir():
        subprocess.run(["git", "-C", str(ROOT), "worktree", "add", "--detach", str(tree), "v1.0.0"],
                       check=True, capture_output=True)
    out = WORK / "bg_legacy_output.npy"
    script = WORK / "bg_legacy_run.py"
    script.write_text(_LEGACY_SCRIPT, encoding="utf-8")
    subprocess.run([sys.executable, str(script), str(tree), str(src), str(out)], check=True)
    legacy = np.load(out)

    image = ProcessedImage(arr, "current")
    build_stages(ProcParams()).bg_calibrator(image)
    current = np.asarray(image.calibrated_image, float)

    # The calibrated grid is the raw grid less its first row and column. Beside the
    # fiber: from 4 sigma off its axis to 4 sigma plus the smoothing half-window.
    # 補正後の格子は生の格子から先頭の行と列を除いたもの。繊維の脇は、軸から
    # 4 sigma 離れた所から、さらに平滑化の半窓幅まで。
    cols = np.arange(n - 1) + 1
    off = np.abs(cols - axis)
    beside = (off >= 4 * sigma) & (off <= 4 * sigma + ProcParams().savgol_window // 2)
    interior = slice(40, n - 41)
    values = {"slope_nm_per_px": slope, "fiber_height_nm": height}
    for name, cal in (("v1_0_0", legacy), ("current", current)):
        band = cal[interior][:, beside]
        values[f"{name}.beside_max_nm"] = float(band.max())
        values[f"{name}.beside_min_nm"] = float(band.min())
        values[f"{name}.beside_row_median_max_nm"] = float(np.median(band, axis=0).max())
    return values


# Visual labels of the loop candidates, keyed by (scan, x, y) of the enclosed
# region's bounding-box centre. Every candidate was rendered over the calibrated
# height image and judged by eye (2026-09-30, 2026-10-07, 2026-10-13, 2026-10-26, 2026-10-28): "fiber" when the loop lies
# inside one fiber body, "crossing" when it lies where fibers cross or branch, "gap"
# when two separate fibers enclose the region between them, whether or not its floor
# reaches the background, and "particle" when it lies inside the body of a particle. A candidate without a label fails the experiment, so a
# change in what the skeletonizer produces forces a new look.
# ループ候補の目視ラベル。囲まれた領域の外接矩形の中心 (scan, x, y) をキーとする。
# 各候補を較正済み高さ画像に重ねて描画し、目視で判断した（2026-09-30、2026-10-07、2026-10-13、
# 2026-10-26、2026-10-28）。1 本の繊維本体の内側なら "fiber"、繊維の交差・分岐の場所なら "crossing"、
# 別々の繊維がその間の領域を囲んでいるなら、その底が背景まで下がるかどうかによらず
# "gap"、粒子の本体の内側なら "particle"。ラベルの無い候補があると実験は失敗するため、細線化の結果が変われば
# 見直しが強制される。
LOOP_LABELS = {
    ("hplantTOC", 923, 554): "fiber", ("tunicate", 1001, 367): "fiber",
    ("tunicate", 986, 441): "fiber", ("tunicate", 775, 890): "fiber",
    # Two fibers run side by side with a groove between them and touch at both
    # ends; filling the enclosure draws one line down the groove.
    # 2 本の繊維が溝をはさんで並び、両端で接している。囲みを塗りつぶすと、溝の中に
    # 1 本の線が引かれる。
    ("tunicate", 633, 1010): "gap",
    ("NDTOC", 641, 219): "crossing",
    ("NDTOC", 812, 232): "fiber", ("NDTOC", 761, 356): "fiber",
    ("NDTOC", 981, 393): "crossing", ("NDTOC", 531, 397): "fiber",
    ("NDTOC", 371, 482): "crossing", ("NDTOC", 953, 500): "crossing",
    ("NDTOC", 912, 505): "crossing", ("NDTOC", 645, 595): "crossing",
    ("NDTOC", 816, 684): "fiber", ("NDTOC", 810, 906): "crossing",
    ("NDTOC", 888, 347): "crossing", ("NDTOC", 1006, 604): "crossing",
    ("NDTOC", 262, 915): "fiber", ("NDTOC", 151, 947): "fiber",
    # A bright particle at the end of a faint strand, which the linearity filter
    # keeps since its change of 2026-10-26; the loop lies inside the particle.
    # 淡い筋の端にある明るい粒子。2026-10-26 の直線性フィルタの変更から残る。
    # 輪は粒子の中にある。
    ("NDTOC", 939, 24): "particle",
}


@experiment(
    "loop_candidates",
    ["afm_nanofiber_analyzer/pipeline.py", "afm_nanofiber_analyzer/skeletonizer.py"],
    "Every region enclosed by the skeleton that collapse_skeleton_loops considers on "
    "the bundled scans (at most max_loop_area, clear of the border): the median "
    "height inside over the median height of the skeleton ring around it, the branch "
    "points on that ring, and the visual label in LOOP_LABELS.",
)
def loop_candidates() -> dict:
    import cv2
    import numpy as np
    import kink_reference_score as krs
    from afm_nanofiber_analyzer import imp_tools
    from afm_nanofiber_analyzer import skeletonizer as sk
    from afm_nanofiber_analyzer.pipeline import ProcParams, build_stages
    from afm_nanofiber_analyzer.processed_image import ProcessedImage

    found = []
    current = {"name": None}
    original = sk.collapse_skeleton_loops

    def spy(skel, max_loop_area=sk.DEFAULT_MAX_LOOP_AREA, calibrated_image=None,
            min_height_ratio=sk.DEFAULT_LOOP_HEIGHT_RATIO):
        s = (np.asarray(skel) > 0).astype(np.uint8)
        bp = imp_tools.branchedPoints(s) > 0
        n, labels, stats, _ = cv2.connectedComponentsWithStats((s == 0).astype(np.uint8),
                                                               connectivity=4)
        h, w = s.shape
        for i in range(1, n):
            x, y, cw, ch, area = stats[i]
            if not (area <= max_loop_area and x > 0 and y > 0 and x + cw < w and y + ch < h):
                continue
            x0, y0 = max(0, x - 2), max(0, y - 2)
            x1, y1 = min(w, x + cw + 2), min(h, y + ch + 2)
            hole = labels[y0:y1, x0:x1] == i
            ring = (cv2.dilate(hole.astype(np.uint8), np.ones((5, 5), np.uint8)) > 0) \
                & ~hole & (s[y0:y1, x0:x1] > 0)
            if not ring.any():
                continue
            cal = calibrated_image[y0:y1, x0:x1]
            found.append(dict(key=(current["name"], int(x + cw // 2), int(y + ch // 2)),
                              ratio=float(np.median(cal[hole])) / float(np.median(cal[ring])),
                              branch_points=int((bp[y0:y1, x0:x1] & ring).sum())))
        return original(skel, max_loop_area, calibrated_image, min_height_ratio)

    sk.collapse_skeleton_loops = spy
    try:
        for name, rel in krs.SCANS.items():
            current["name"] = name
            stages = build_stages(ProcParams())
            image = ProcessedImage(_raw_scan(rel), name)
            stages.bg_calibrator(image)
            stages.segmenter(image)
            stages.skeletonizer(image)
    finally:
        sk.collapse_skeleton_loops = original
    unlabeled = [c["key"] for c in found if c["key"] not in LOOP_LABELS]
    if unlabeled:
        raise SystemExit(f"loop candidates without a visual label: {unlabeled}")
    values: dict = {"candidates": len(found)}
    for label in ("fiber", "crossing", "gap", "particle"):
        group = [c for c in found if LOOP_LABELS[c["key"]] == label]
        values[f"{label}.count"] = len(group)
        if group:
            values[f"{label}.ratio_percent_range"] = [100 * min(c["ratio"] for c in group),
                                                      100 * max(c["ratio"] for c in group)]
    values["all.ratio_percent_range"] = [100 * min(c["ratio"] for c in found),
                                         100 * max(c["ratio"] for c in found)]
    values["all.branch_points_range"] = [min(c["branch_points"] for c in found),
                                         max(c["branch_points"] for c in found)]
    return values


def _skeleton_counts(skel) -> dict:
    import numpy as np
    from afm_nanofiber_analyzer import imp_tools
    s = (np.asarray(skel) > 0).astype(np.uint8)
    return {"pixels": int(s.sum()), "branch_points": int(imp_tools.branchedPoints(s).sum())}


@experiment(
    "local_threshold",
    ["afm_nanofiber_analyzer/pipeline.py", "afm_nanofiber_analyzer/segmenter.py", "afm_nanofiber_analyzer/skeletonizer.py"],
    "Binarization with the global threshold alone against the default global AND local "
    "threshold, everything else at the defaults, on each bundled scan: the height of the "
    "pixels the local threshold removes and keeps relative to the highest height within "
    "3 px, the mean mask width (final mask area over final skeleton length), the 8-connected "
    "components of the final mask, and the branch points of the final skeleton.",
)
def local_threshold() -> dict:
    import numpy as np
    import kink_reference_score as krs
    from scipy import ndimage as ndi
    from afm_nanofiber_analyzer.pipeline import ProcParams, build_stages
    from afm_nanofiber_analyzer.processed_image import ProcessedImage
    from afm_nanofiber_analyzer.segmenter import Segmenter

    class GlobalOnly(Segmenter):
        @staticmethod
        def _binaryzation(image, global_threshold, wsize_localbin):
            return image > global_threshold

    params = ProcParams()
    values: dict = {}
    for name, rel in krs.SCANS.items():
        raw = _raw_scan(rel)
        stages = build_stages(params)
        base = ProcessedImage(raw.copy(), name)
        stages.bg_calibrator(base)
        cal = np.asarray(base.calibrated_image, float)
        seg = stages.segmenter
        variants = {"both": seg,
                    "global": GlobalOnly(**{k: getattr(seg, k) for k in (
                        "wsize_localbin", "global_threshold", "area_min",
                        "area_min_connecting", "apply_no_connecting", "h_length",
                        "h_sratio", "low_threshold", "ridge_recovery",
                        "ridge_min_length_nm", "ridge_min_width_nm",
                        "ridge_max_width_nm")})}
        thresholded = {}
        for tag, segmenter in variants.items():
            image = ProcessedImage(raw.copy(), name)
            image.calibrated_image = cal.copy()
            segmenter(image)
            thresholded[tag] = segmenter.binary_image.astype(bool)
            mask = np.asarray(image.binarized_image, bool)
            stages.skeletonizer(image)
            skel = _skeleton_counts(image.skeleton_image)
            values[f"{name}.{tag}.mask_width_px"] = mask.sum() / skel["pixels"]
            values[f"{name}.{tag}.mask_components"] = int(
                ndi.label(mask, structure=np.ones((3, 3)))[1])
            values[f"{name}.{tag}.branch_points"] = skel["branch_points"]
        crest = ndi.maximum_filter(cal, size=7)
        removed = thresholded["global"] & ~thresholded["both"]
        kept = thresholded["both"]
        values[f"{name}.removed_percent_of_crest"] = 100 * float(np.median(cal[removed] / crest[removed]))
        values[f"{name}.kept_percent_of_crest"] = 100 * float(np.median(cal[kept] / crest[kept]))
    return values


@experiment(
    "branch_pruning",
    ["afm_nanofiber_analyzer/pipeline.py", "afm_nanofiber_analyzer/skeletonizer.py"],
    "The height-gated pruning of Skeletonizer (set_low_bp_coor to prune_branches) on the "
    "default binarized mask of each bundled scan: the calibrated height at the branch "
    "points of the first skeleton and the share at or above bp_height, the pixels the "
    "pruning removes at the default bp_height and with every branch point treated as low, "
    "and how many pixels of the final skeleton change when the pruning is skipped or every "
    "branch point is treated as low, and when it is skipped with prune_short_spurs also "
    "switched off.",
)
def branch_pruning() -> dict:
    import numpy as np
    import kink_reference_score as krs
    from afm_nanofiber_analyzer import imp_tools
    from afm_nanofiber_analyzer import skeletonizer as sk_module
    from afm_nanofiber_analyzer.pipeline import ProcParams, build_stages
    from afm_nanofiber_analyzer.processed_image import ProcessedImage
    from afm_nanofiber_analyzer.skeletonizer import Skeletonizer, thin_ignoring_image_border

    params = ProcParams()
    values: dict = {"bp_height_nm": params.bp_height}
    for name, rel in krs.SCANS.items():
        stages = build_stages(params)
        image = ProcessedImage(_raw_scan(rel), name)
        stages.bg_calibrator(image)
        stages.segmenter(image)
        cal = np.asarray(image.calibrated_image, float)
        mask = np.asarray(image.binarized_image, bool)
        first = thin_ignoring_image_border(mask).astype(bool)
        bp_h = cal[imp_tools.branchedPoints(first.astype(np.uint8)).astype(bool)]
        values[f"{name}.branch_points"] = int(bp_h.size)
        values[f"{name}.bp_height_median_nm"] = float(np.median(bp_h))
        values[f"{name}.bp_at_or_above_percent"] = 100 * float((bp_h >= params.bp_height).mean())
        finals = {}
        for tag, bp_height, spurs in (("default", params.bp_height, True),
                                      ("all_low", np.inf, True),
                                      ("skipped", None, True),
                                      ("spurs_off", params.bp_height, False),
                                      ("spurs_off_skipped", None, False)):
            sk = Skeletonizer(bp_height=params.bp_height if bp_height is None else bp_height,
                              branch_length=params.branch_length, min_area=params.min_area,
                              max_loop_area=params.max_loop_area, spur_length=params.spur_length)
            if bp_height is None:
                sk.prune_branches = lambda skeleton: skeleton
            run = ProcessedImage(_raw_scan(rel), name)
            run.calibrated_image = cal.copy()
            run.binarized_image = mask.copy()
            if spurs:
                sk(run)
            else:
                with patched(sk_module, prune_short_spurs=lambda skel, max_length: skel):
                    sk(run)
            finals[tag] = np.asarray(run.skeleton_image) > 0
            if tag in ("default", "all_low"):
                values[f"{name}.{tag}.pruned_pixels"] = int(
                    (first & ~(np.asarray(sk._nobranch_image) > 0)).sum())
        values[f"{name}.final_pixels"] = int(finals["default"].sum())
        values[f"{name}.skipped.final_changed_pixels"] = int((finals["default"] ^ finals["skipped"]).sum())
        values[f"{name}.all_low.final_changed_pixels"] = int((finals["default"] ^ finals["all_low"]).sum())
        values[f"{name}.spurs_off.skipped.final_changed_pixels"] = int(
            (finals["spurs_off"] ^ finals["spurs_off_skipped"]).sum())
    return values


# The distinct test inputs of the repository: the bundled scans. The .gwy file
# and the two _gwyddion_*.txt files in testdata are Gwyddion exports of the
# higher-plant scan; after background correction they give the same image, so
# they are left out rather than counted as further specimens. sample_anisotropic.txt
# and sample_isotropic.txt are exact crops of the tunicate scan and are left out too.
# リポジトリの互いに異なるテスト入力、すなわち同梱スキャン。testdata の .gwy ファイルと
# 2 つの _gwyddion_*.txt ファイルは高等植物のスキャンを Gwyddion で書き出したもので、
# 背景補正の後は同じ画像になるため、別の試料として数えずに除く。sample_anisotropic.txt と
# sample_isotropic.txt は tunicate スキャンをそのまま切り抜いたものなので、これも除く。
def _all_test_inputs() -> Dict[str, str]:
    import kink_reference_score as krs
    return dict(krs.SCANS)


# Components the linearity filter removes whose maximum Feret diameter reaches h_length,
# per test input, as counted when every one of them was rendered over the
# calibrated height image and judged by eye (2026-10-06). LINEARITY_FIBER_PIECES
# lists, by the centre of the bounding box, the ones judged to be pieces of real
# fibers (bent fiber pieces and fiber ends cut by the image border); the others
# were background texture, particles and scan-line glitches, or could not be
# told apart. A different count fails the experiment, so a change in what the
# filter removes forces a new look. The counts were taken again on 2026-10-13,
# after the background stage's noise histogram changed, by rendering and
# judging every component not removed before: one is a low fiber piece cut by
# the glitch band of the higher-plant scan, the others particles, background
# texture and a scan-line glitch. They were taken again on 2026-10-26, after the
# filter began padding its crop, reading Hough votes as a length at each line's
# angle and testing the maximum Feret diameter instead of the bounding box: every
# component counted for the first time was rendered and judged (24 on the
# Bruker scan, background texture and particles; 1 on the higher-plant scan, a
# short bright piece that could not be told apart), and the fiber pieces no
# longer removed were dropped from LINEARITY_FIBER_PIECES. On 2026-10-28, after
# the background fiber mask began keeping short ridge marks that line up into a
# longer object, the one component counted for the first time (higher-plant
# scan, a round particle on the scan-line glitch) was rendered and judged.
# 直線性フィルタが消すかたまりのうち、最大フェレ径が h_length に届くものの数
# （テスト入力ごと）。すべてを補正後の高さ画像に重ねて描き、目視で判断したときの
# 数である（2026-10-06）。LINEARITY_FIBER_PIECES は、そのうち本物の繊維の片
# （曲がった繊維片と、画像の端で切れた繊維の端）と判断したものを、囲む長方形の
# 中心で並べる。ほかは背景の凹凸、粒子、走査線のグリッチ、または見分けられない
# ものであった。数が変わると実験は失敗するので、フィルタが消すものが変われば
# 見直しが強制される。背景段のノイズのヒストグラムが変わった後の 2026-10-13 に、
# 以前は消されていなかったかたまりをすべて描いて判断し、数を取り直した。1 つは
# 高等植物スキャンのグリッチの帯で切れた低い繊維の片で、ほかは粒子、背景の凹凸、
# 走査線のグリッチであった。フィルタが切り出しに余白を付け、Hough の得票を
# 各直線の角度で長さに直し、外接矩形ではなく最大フェレ径で判定するように
# なった後の 2026-10-26 に、数を取り直した。初めて数えに入ったかたまりをすべて
# 描いて判断し（Bruker スキャンの 24 個は背景の凹凸と粒子、高等植物スキャンの
# 1 個は見分けられない短く明るい片）、消されなくなった繊維の片を
# LINEARITY_FIBER_PIECES から除いた。背景の繊維マスクが、つながって長い物体を
# なす短い尾根の印を残すようになった後の 2026-10-28 に、初めて数えに入った
# かたまり 1 個（高等植物スキャンの、走査線のグリッチにかかった丸い粒子）を描いて
# 判断した。
LINEARITY_REMOVED_INSPECTED = {
    "hplantTOC": 3, "tunicate": 2, "NDTOC": 156,
}
LINEARITY_FIBER_PIECES = {
    ("tunicate", 10, 843), ("NDTOC", 591, 1010),
}


@experiment(
    "linearity_filter",
    ["afm_nanofiber_analyzer/pipeline.py", "afm_nanofiber_analyzer/segmenter.py"],
    "The linearity filter of Segmenter (_remove_nonlinear_objects) at the defaults: on "
    "every test input, the largest s_ratio and how many components score above 1, and "
    "the components it removes whose largest extent reaches h_length, against the visual "
    "labels in LINEARITY_REMOVED_INSPECTED and LINEARITY_FIBER_PIECES; on synthetic bands "
    "(a line about 120 px long, horizontal or at 45 degrees, dilated three times with the "
    "4-connected element), the Canny edge pixels found "
    "in the bounding-box crop with and without the filter's one-pixel margin, the s_ratio "
    "and whether the band is kept.",
)
def linearity_filter() -> dict:
    import numpy as np
    from scipy import ndimage as ndi
    from skimage.feature import canny
    from afm_nanofiber_analyzer.afm_io import load_afm_image
    from afm_nanofiber_analyzer.pipeline import ProcParams, build_stages
    from afm_nanofiber_analyzer.processed_image import ProcessedImage
    from afm_nanofiber_analyzer.segmenter import _max_extent_px

    params = ProcParams()
    values: dict = {}
    total_removed = fibers = above_one = 0
    largest = 0.0
    for name, rel in _all_test_inputs().items():
        stages = build_stages(params)
        image = ProcessedImage(np.asarray(load_afm_image(str(ROOT / rel)), float), name)
        stages.bg_calibrator(image)
        stages.segmenter(image)
        seg = stages.segmenter
        scores = np.asarray(seg.h_sratio_list, float)
        largest = max(largest, float(scores.max()) if scores.size else 0.0)
        above_one += int((scores > 1).sum())
        removed = seg.no_small_binary_image.astype(bool) & ~seg.no_linear_binary_image.astype(bool)
        lab, _ = ndi.label(removed, structure=np.ones((3, 3)))
        centres = []
        for k, sl in enumerate(ndi.find_objects(lab)):
            if _max_extent_px(lab[sl] == k + 1) >= params.h_length:
                centres.append(((sl[1].start + sl[1].stop) // 2, (sl[0].start + sl[0].stop) // 2))
        if len(centres) != LINEARITY_REMOVED_INSPECTED[name]:
            raise SystemExit(f"{name}: the linearity filter removes {len(centres)} components "
                             f"reaching h_length, {LINEARITY_REMOVED_INSPECTED[name]} were "
                             "inspected; render and judge them again")
        for scan, x, y in LINEARITY_FIBER_PIECES:
            if scan == name and not any(abs(cx - x) <= 3 and abs(cy - y) <= 3 for cx, cy in centres):
                raise SystemExit(f"{name}: the fiber piece at ({x}, {y}) is no longer removed")
        total_removed += len(centres)
        fibers += sum(1 for scan, _, _ in LINEARITY_FIBER_PIECES if scan == name)
    values["inputs"] = len(_all_test_inputs())
    values["s_ratio_max"] = largest
    values["s_ratio_above_one"] = above_one
    values["removed_reaching_h_length"] = total_removed
    values["removed_fiber_pieces"] = fibers

    seg = build_stages(params).segmenter
    for tag, (r0, c0, r1, c1) in (("horizontal", (100, 30, 100, 150)),
                                  ("diagonal", (40, 40, 125, 125))):
        mask = np.zeros((200, 200), bool)
        n = max(abs(r1 - r0), abs(c1 - c0)) + 1
        mask[np.linspace(r0, r1, n).round().astype(int), np.linspace(c0, c1, n).round().astype(int)] = True
        mask = ndi.binary_dilation(mask, iterations=3)
        rows, cols = np.where(mask)
        crop = mask[rows.min():rows.max() + 1, cols.min():cols.max() + 1]
        seg.h_sratio_list = []
        kept = seg._remove_nonlinear_objects(mask, params.h_length, params.h_sratio)
        values[f"band.{tag}.area"] = int(mask.sum())
        values[f"band.{tag}.edge_pixels_unpadded"] = int(canny(crop, sigma=0, low_threshold=0,
                                                               high_threshold=1).sum())
        values[f"band.{tag}.edge_pixels"] = int(canny(np.pad(crop, 1), sigma=0, low_threshold=0,
                                                      high_threshold=1).sum())
        values[f"band.{tag}.s_ratio"] = float(seg.h_sratio_list[-1])
        values[f"band.{tag}.kept"] = int(bool(np.asarray(kept).any()))
    return values


# Straight, clearly visible fibers under 1000 px on the Bruker scan, as the
# centre of their component on the raw grid, chosen on 2026-10-22 by rendering
# every component under 1000 px and 30 px or longer over the calibrated height
# image; they are the two straightest of those that are not scan-line patches.
# Bruker スキャン上の、1000 px 未満でまっすぐで明瞭な繊維。生画像の格子での成分の
# 中心。2026-10-22 に、1000 px 未満かつ 30 px 以上の成分をすべて補正後の高さ画像に
# 重ねて描いて選んだ。走査線上の明るい部分を除いて最もまっすぐな 2 本である。
LINEARITY_AXIS_FIBERS = {"a": ("NDTOC", (961, 925)), "b": ("NDTOC", (891, 462))}


@experiment(
    "linearity_axis_fibers",
    ["afm_nanofiber_analyzer/pipeline.py", "afm_nanofiber_analyzer/segmenter.py"],
    "The fibers of LINEARITY_AXIS_FIBERS in their original orientation and with the "
    "whole raw scan rotated (cubic interpolation, edges extended) so the principal "
    "axis of the fiber's component runs along the columns and, after a further exact "
    "90 degree turn, along the rows. Per view, after background calibration and "
    "segmentation at the defaults: the component's area before the linearity filter, "
    "whether the filter tests it (area under 1000 px), the s_ratio the filter computed "
    "for it, its Canny outline pixels in the bounding box padded by one pixel and how "
    "many of them lie on the box's sides (the part of the outline that the filter's "
    "one-pixel margin lets Canny find), and whether more than half of it is in the final binarized mask.",
)
def linearity_axis_fibers() -> dict:
    import math
    import numpy as np
    from scipy import ndimage as ndi
    from skimage.feature import canny
    from afm_nanofiber_analyzer.afm_io import load_afm_image
    from afm_nanofiber_analyzer.pipeline import ProcParams, build_stages
    from afm_nanofiber_analyzer.processed_image import ProcessedImage

    params = ProcParams()

    def segment(raw):
        stages = build_stages(params)
        image = ProcessedImage(raw, "rotated")
        stages.bg_calibrator(image)
        stages.segmenter(image)
        return stages.segmenter, np.asarray(image.binarized_image) > 0

    def rotate(raw, angle, quarter, point):
        # Track the fiber's centre through the same rotation with a marker.
        # 同じ回転を印にも掛けて、繊維の中心を追う。
        marker = np.zeros(raw.shape)
        marker[point[1] - 1:point[1] + 2, point[0] - 1:point[0] + 2] = 1.0
        if angle:
            raw = ndi.rotate(raw, angle, reshape=False, order=3, mode="nearest")
            marker = ndi.rotate(marker, angle, reshape=False, order=1, mode="constant")
        if quarter:
            raw, marker = np.rot90(raw).copy(), np.rot90(marker).copy()
        cy, cx = ndi.center_of_mass(marker)
        return raw, (int(round(cx)), int(round(cy)))

    def component(mask, point):
        lab, _n = ndi.label(mask, structure=np.ones((3, 3)))
        x, y = point[0] - 1, point[1] - 1   # the calibrated grid drops a row and column
        ids = lab[y - 4:y + 5, x - 4:x + 5]
        ids = ids[ids > 0]
        return lab == np.bincount(ids).argmax() if ids.size else None

    def axis_deg(comp):
        ys, xs = np.nonzero(comp)
        pts = np.column_stack([xs, ys]).astype(float)
        pts -= pts.mean(0)
        _ev, evec = np.linalg.eigh(np.cov(pts.T))
        return math.degrees(math.atan2(evec[1, 1], evec[0, 1])) % 180.0

    values: dict = {}
    for key, (scan, point) in LINEARITY_AXIS_FIBERS.items():
        raw0 = np.asarray(load_afm_image(str(ROOT / _all_test_inputs()[scan])), float)
        seg0, _fin0 = segment(raw0)
        angle0 = axis_deg(component(seg0.no_small_binary_image > 0, point))
        values[f"{key}.original_axis_deg"] = angle0
        # The sign of a rotation that brings the axis to 90 degrees is taken as the
        # one whose result reads nearer 90.
        # 軸を 90 度へ回す向きは、結果が 90 度に近く読める方を採る。
        best = None
        for sign in (1.0, -1.0):
            turn = sign * (90.0 - angle0)
            raw, p = rotate(raw0, turn, False, point)
            comp = component(segment(raw)[0].no_small_binary_image > 0, p)
            if comp is not None:
                err = abs(axis_deg(comp) - 90.0)
                if best is None or err < best[0]:
                    best = (err, turn)
        values[f"{key}.rotation_deg"] = best[1]
        for view, turn, quarter in (("original", 0.0, False), ("columns", best[1], False),
                                    ("rows", best[1], True)):
            raw, p = rotate(raw0, turn, quarter, point) if (turn or quarter) else (raw0, point)
            seg, final = segment(raw)
            comp = component(seg.no_small_binary_image > 0, p)
            area = int(comp.sum())
            tested = area < 1000
            seg.h_sratio_list = []
            seg._remove_nonlinear_objects(comp, params.h_length, params.h_sratio)
            ys, xs = np.nonzero(comp)
            crop = comp[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
            padded = canny(np.pad(crop, 1), sigma=0, low_threshold=0, high_threshold=1)
            inner = canny(crop, sigma=0, low_threshold=0, high_threshold=1)
            prefix = f"{key}.{view}"
            values[f"{prefix}.area"] = area
            values[f"{prefix}.tested"] = int(tested)
            values[f"{prefix}.s_ratio"] = float(seg.h_sratio_list[-1]) if tested else None
            values[f"{prefix}.outline_px"] = int(padded.sum())
            values[f"{prefix}.outline_on_box_sides_px"] = int(padded.sum() - inner.sum())
            values[f"{prefix}.kept"] = int((final & comp).sum() > 0.5 * area)
    return values


# Lengths and widths (px) of the synthetic rods of linearity_rotated_rods, the
# angles they are drawn at, and how many sub-pixel placements each angle gets.
# linearity_rotated_rods の合成の棒の長さと幅（画素）、描く角度、各角度で
# 試す画素以下のずらしの数。
ROD_LENGTHS = (16, 20, 22, 24, 26, 28, 32, 40)
ROD_WIDTHS = (3, 5, 7, 9)
ROD_ANGLES = tuple(range(0, 91, 5))
ROD_OFFSETS = 3


@experiment(
    "linearity_rotated_rods",
    ["afm_nanofiber_analyzer/pipeline.py", "afm_nanofiber_analyzer/segmenter.py"],
    "Synthetic rods with round ends (stadium shapes) of each length in ROD_LENGTHS and "
    "width in ROD_WIDTHS, drawn at every angle in ROD_ANGLES with ROD_OFFSETS random "
    "sub-pixel placements (seeded), each passed alone through the linearity filter at "
    "the defaults: how many of the placements it keeps.",
)
def linearity_rotated_rods() -> dict:
    import numpy as np
    from afm_nanofiber_analyzer.pipeline import ProcParams, build_stages

    params = ProcParams()
    seg = build_stages(params).segmenter
    rng = np.random.default_rng(0)

    def rod(length, width, angle, offset):
        n = int(length + width + 12)
        yy, xx = np.mgrid[0:n, 0:n].astype(float)
        ux, uy = np.cos(np.radians(angle)), np.sin(np.radians(angle))
        px, py = xx - (n / 2 + offset[0]), yy - (n / 2 + offset[1])
        t = np.clip(px * ux + py * uy, -(length - width) / 2, (length - width) / 2)
        return np.hypot(px - t * ux, py - t * uy) <= width / 2

    values: dict = {"placements": len(ROD_ANGLES) * ROD_OFFSETS}
    for width in ROD_WIDTHS:
        for length in ROD_LENGTHS:
            kept = 0
            for angle in ROD_ANGLES:
                for _ in range(ROD_OFFSETS):
                    mask = rod(length, width, angle, rng.uniform(-0.5, 0.5, 2))
                    kept += int(seg._remove_nonlinear_objects(
                        mask, params.h_length, params.h_sratio).any())
            values[f"w{width}.l{length}.kept"] = kept
        always = [l for l in ROD_LENGTHS if values[f"w{width}.l{l}.kept"] == values["placements"]]
        never = [l for l in ROD_LENGTHS if values[f"w{width}.l{l}.kept"] == 0]
        values[f"w{width}.shortest_always_kept"] = min(always) if always else None
        values[f"w{width}.longest_never_kept"] = max(never) if never else None
    return values


@experiment(
    "spline1d_axis",
    ["afm_nanofiber_analyzer/pipeline.py", "afm_nanofiber_analyzer/bg_calibrator.py", "afm_nanofiber_analyzer/segmenter.py"],
    "Every test input calibrated by trendfill and by spline1d along 'x' and along 'y', "
    "everything else at the defaults: on the background (pixels more than 5 px from the "
    "union of the three binarized masks), the spread (standard deviation) of the per-row "
    "and per-column medians of the calibrated height, and of the background pixels "
    "themselves.",
)
def spline1d_axis() -> dict:
    import numpy as np
    from dataclasses import replace
    from scipy import ndimage as ndi
    from afm_nanofiber_analyzer.afm_io import load_afm_image
    from afm_nanofiber_analyzer.pipeline import ProcParams, build_stages
    from afm_nanofiber_analyzer.processed_image import ProcessedImage

    base = ProcParams()
    variants = {"trendfill": base,
                "x": replace(base, bg_method="spline1d", spline1d_axis="x"),
                "y": replace(base, bg_method="spline1d", spline1d_axis="y")}
    values: dict = {}
    for name, rel in _all_test_inputs().items():
        arr = np.asarray(load_afm_image(str(ROOT / rel)), float)
        cals, fiber = {}, None
        for tag, params in variants.items():
            stages = build_stages(params)
            image = ProcessedImage(arr.copy(), name)
            stages.bg_calibrator(image)
            stages.segmenter(image)
            cals[tag] = np.asarray(image.calibrated_image, float)
            mask = np.asarray(image.binarized_image, bool)
            fiber = mask if fiber is None else fiber | mask
        background = ~ndi.binary_dilation(fiber, iterations=5)
        for tag, cal in cals.items():
            masked = np.where(background, cal, np.nan)
            rows = np.nanmedian(masked[background.sum(axis=1) > 50], axis=1)
            cols = np.nanmedian(masked[:, background.sum(axis=0) > 50], axis=0)
            values[f"{name}.{tag}.row_median_std_nm"] = float(np.std(rows))
            values[f"{name}.{tag}.column_median_std_nm"] = float(np.std(cols))
            values[f"{name}.{tag}.background_std_nm"] = float(np.std(cal[background]))
    return values


@experiment(
    "spline1d_axis_rotated",
    ["afm_nanofiber_analyzer/pipeline.py", "afm_nanofiber_analyzer/bg_calibrator.py", "afm_nanofiber_analyzer/segmenter.py"],
    "Every test input rotated by 90 degrees (np.rot90, so its scan lines become "
    "columns and its line offsets vertical stripes) and calibrated by trendfill and by "
    "spline1d along 'x' and along 'y', everything else at the defaults: on the "
    "background (pixels more than 5 px from the union of the three binarized masks), "
    "the spread of the per-row and per-column medians, as in spline1d_axis.",
)
def spline1d_axis_rotated() -> dict:
    import numpy as np
    from dataclasses import replace
    from scipy import ndimage as ndi
    from afm_nanofiber_analyzer.afm_io import load_afm_image
    from afm_nanofiber_analyzer.pipeline import ProcParams, build_stages
    from afm_nanofiber_analyzer.processed_image import ProcessedImage

    base = ProcParams()
    variants = {"trendfill": base,
                "x": replace(base, bg_method="spline1d", spline1d_axis="x"),
                "y": replace(base, bg_method="spline1d", spline1d_axis="y")}
    values: dict = {}
    for name, rel in _all_test_inputs().items():
        arr = np.rot90(np.asarray(load_afm_image(str(ROOT / rel)), float)).copy()
        cals, fiber = {}, None
        for tag, params in variants.items():
            stages = build_stages(params)
            image = ProcessedImage(arr.copy(), name)
            stages.bg_calibrator(image)
            stages.segmenter(image)
            cals[tag] = np.asarray(image.calibrated_image, float)
            mask = np.asarray(image.binarized_image, bool)
            fiber = mask if fiber is None else fiber | mask
        background = ~ndi.binary_dilation(fiber, iterations=5)
        for tag, cal in cals.items():
            rows, cols, _pixels = _background_spread(cal, background)
            values[f"{name}.{tag}.row_median_std_nm"] = rows
            values[f"{name}.{tag}.column_median_std_nm"] = cols
    return values


def _background_spread(cal, background) -> tuple:
    """Spread (std) of the per-row and per-column medians, and of the pixels, on the background."""
    import numpy as np
    masked = np.where(background, cal, np.nan)
    rows = np.nanmedian(masked[background.sum(axis=1) > 50], axis=1)
    cols = np.nanmedian(masked[:, background.sum(axis=0) > 50], axis=0)
    return float(np.std(rows)), float(np.std(cols)), float(np.std(cal[background]))


@experiment(
    "savgol_axis",
    ["afm_nanofiber_analyzer/pipeline.py", "afm_nanofiber_analyzer/bg_calibrator.py", "afm_nanofiber_analyzer/segmenter.py"],
    "Every test input calibrated by the default trendfill with the Savitzky-Golay "
    "smoothing of the background along X only (the code) and along X and then Y: on the "
    "background (pixels more than 5 px from the union of the two binarized masks), the "
    "spread of the per-row and per-column medians and of the background pixels.",
)
def savgol_axis() -> dict:
    import types
    import numpy as np
    from scipy import ndimage as ndi
    from scipy import signal as scipy_signal
    from afm_nanofiber_analyzer import bg_calibrator as bg_module
    from afm_nanofiber_analyzer.afm_io import load_afm_image
    from afm_nanofiber_analyzer.pipeline import ProcParams, build_stages
    from afm_nanofiber_analyzer.processed_image import ProcessedImage

    both_axes = types.SimpleNamespace(savgol_filter=lambda a, w, o, **k: scipy_signal.savgol_filter(
        scipy_signal.savgol_filter(a, w, o, **k), w, o, axis=0))
    params = ProcParams()
    values: dict = {}
    for name, rel in _all_test_inputs().items():
        arr = np.asarray(load_afm_image(str(ROOT / rel)), float)
        cals, fiber = {}, None
        for tag, sig in (("x_only", scipy_signal), ("x_and_y", both_axes)):
            with patched(bg_module, signal=sig):
                stages = build_stages(params)
                image = ProcessedImage(arr.copy(), name)
                stages.bg_calibrator(image)
                stages.segmenter(image)
            cals[tag] = np.asarray(image.calibrated_image, float)
            mask = np.asarray(image.binarized_image, bool)
            fiber = mask if fiber is None else fiber | mask
        background = ~ndi.binary_dilation(fiber, iterations=5)
        for tag, cal in cals.items():
            rows, cols, pixels = _background_spread(cal, background)
            values[f"{name}.{tag}.row_median_std_nm"] = rows
            values[f"{name}.{tag}.column_median_std_nm"] = cols
            values[f"{name}.{tag}.background_std_nm"] = pixels
    return values


@experiment(
    "spline1d_trend_order",
    ["afm_nanofiber_analyzer/pipeline.py", "afm_nanofiber_analyzer/bg_calibrator.py"],
    "Every test input calibrated by spline1d as in the code (the trend added back after "
    "the Savitzky-Golay smoothing, as trendfill does) and with the trend added back "
    "before it: the largest difference in calibrated height.",
)
def spline1d_trend_order() -> dict:
    import inspect
    import textwrap
    import numpy as np
    from dataclasses import replace
    from afm_nanofiber_analyzer import bg_calibrator as bg_module
    from afm_nanofiber_analyzer.afm_io import load_afm_image
    from afm_nanofiber_analyzer.pipeline import ProcParams, build_stages
    from afm_nanofiber_analyzer.processed_image import ProcessedImage

    src = textwrap.dedent(inspect.getsource(bg_module.BGCalibrator._call_spline1d))
    smooth_after = (
        "    self.bg_sm = signal.savgol_filter(\n"
        "        bg_int, self.savgol_window, self.savgol_polyorder,\n"
        "    ) + bg_trend\n"
    )
    smooth_before = (
        "    self.bg_sm = signal.savgol_filter(\n"
        "        bg_int + bg_trend, self.savgol_window, self.savgol_polyorder,\n"
        "    )\n"
    )
    if src.count(smooth_after) != 1:
        raise SystemExit("_call_spline1d no longer has the lines this experiment reorders")
    before_src = src.replace(smooth_after, smooth_before)
    namespace: dict = {}
    exec(compile(before_src, "_call_spline1d_trend_before", "exec"), dict(vars(bg_module)), namespace)
    params = replace(ProcParams(), bg_method="spline1d")
    values: dict = {}
    for name, rel in _all_test_inputs().items():
        arr = np.asarray(load_afm_image(str(ROOT / rel)), float)
        cals = []
        for method in (bg_module.BGCalibrator._call_spline1d, namespace["_call_spline1d"]):
            with patched(bg_module.BGCalibrator, _call_spline1d=method):
                image = ProcessedImage(arr.copy(), name)
                build_stages(params).bg_calibrator(image)
            cals.append(np.asarray(image.calibrated_image, float))
        values[f"{name}.max_difference_nm"] = float(np.abs(cals[0] - cals[1]).max())
    return values


@experiment(
    "spline1d_spline_knots",
    ["afm_nanofiber_analyzer/pipeline.py", "afm_nanofiber_analyzer/bg_calibrator.py"],
    "Every test input calibrated by spline1d at the defaults, recording each "
    "scipy.interpolate.UnivariateSpline that pandas builds for a row: the number of rows "
    "filled by a spline, how many of those splines have no interior knot, the largest "
    "number of interior knots, and the largest root-mean-square residual of a spline "
    "(nm) over the row's valid samples.",
)
def spline1d_spline_knots() -> dict:
    import numpy as np
    from dataclasses import replace
    from scipy import interpolate as scipy_interpolate
    from afm_nanofiber_analyzer.afm_io import load_afm_image
    from afm_nanofiber_analyzer.pipeline import ProcParams, build_stages
    from afm_nanofiber_analyzer.processed_image import ProcessedImage

    real = scipy_interpolate.UnivariateSpline
    records: list = []

    def recording(x, y, *args, **kwargs):
        spline = real(x, y, *args, **kwargs)
        records.append((len(spline.get_knots()) - 2,
                        float(np.sqrt(spline.get_residual() / len(x)))))
        return spline

    params = replace(ProcParams(), bg_method="spline1d")
    values: dict = {}
    for name, rel in _all_test_inputs().items():
        arr = np.asarray(load_afm_image(str(ROOT / rel)), float)
        records.clear()
        with patched(scipy_interpolate, UnivariateSpline=recording):
            build_stages(params).bg_calibrator(ProcessedImage(arr.copy(), name))
        knots = np.array([r[0] for r in records])
        values[f"{name}.spline_rows"] = int(knots.size)
        values[f"{name}.no_interior_knot_rows"] = int(np.count_nonzero(knots == 0))
        values[f"{name}.max_interior_knots"] = int(knots.max()) if knots.size else 0
        values[f"{name}.max_rms_residual_nm"] = max((r[1] for r in records), default=0.0)
    return values


@experiment(
    "linearity_large_exemption",
    ["afm_nanofiber_analyzer/pipeline.py", "afm_nanofiber_analyzer/segmenter.py"],
    "The linearity filter of every test input as in the code (components of 1000 px or "
    "more are kept untested) and with every component tested: how many components reach "
    "1000 px, how many of them testing would remove, and the wall time of the filter each "
    "way (mean of two runs after a warm-up, on the machine that ran this script).",
)
def linearity_large_exemption() -> dict:
    import inspect
    import textwrap
    import time
    import numpy as np
    from scipy import ndimage as ndi
    from afm_nanofiber_analyzer import segmenter as seg_module
    from afm_nanofiber_analyzer.afm_io import load_afm_image
    from afm_nanofiber_analyzer.pipeline import ProcParams, build_stages
    from afm_nanofiber_analyzer.processed_image import ProcessedImage

    src = textwrap.dedent(inspect.getsource(seg_module.Segmenter._remove_nonlinear_objects))
    skip = "        if area >= 1000:\n            continue\n"
    guard = " and np.sum(target) < 1000"
    if skip not in src or guard not in src:
        raise SystemExit("_remove_nonlinear_objects no longer has the exemption this experiment removes")
    namespace: dict = {}
    exec(compile(src.replace(skip, "").replace(guard, ""), "_remove_nonlinear_objects_all",
                 "exec"), dict(vars(seg_module)), namespace)
    variants = {"code": seg_module.Segmenter._remove_nonlinear_objects,
                "all": namespace["_remove_nonlinear_objects"]}
    params = ProcParams()
    values: dict = {}
    for name, rel in _all_test_inputs().items():
        stages = build_stages(params)
        image = ProcessedImage(np.asarray(load_afm_image(str(ROOT / rel)), float), name)
        stages.bg_calibrator(image)
        stages.segmenter(image)
        before = stages.segmenter.no_small_binary_image.astype(bool)
        labels, n = ndi.label(before, structure=np.ones((3, 3)))
        sizes = ndi.sum(before, labels, range(1, n + 1)) if n else np.zeros(0)
        kept = {}
        for tag, method in variants.items():
            seg = build_stages(params).segmenter
            seg.h_sratio_list = []
            kept[tag] = method(seg, before, params.h_length, params.h_sratio).astype(bool)
            start = time.perf_counter()
            for _ in range(2):
                method(seg, before, params.h_length, params.h_sratio)
            values[f"{name}.{tag}.seconds"] = (time.perf_counter() - start) / 2
        removed = kept["code"] & ~kept["all"]
        values[f"{name}.large_components"] = int((sizes >= 1000).sum())
        values[f"{name}.large_removed_if_tested"] = int(ndi.label(removed, structure=np.ones((3, 3)))[1])
    return values


LOOP_SLIVER_SIGMAS = (1.5, 2.0, 3.0)
LOOP_SLIVER_GAPS = (4, 5, 6, 7, 8, 9, 10, 12)


@experiment(
    "loop_sliver",
    ["afm_nanofiber_analyzer/pipeline.py", "afm_nanofiber_analyzer/skeletonizer.py"],
    "Synthetic 200 x 200 scans of two straight fibers (Gaussian section, 4 nm high, sigma "
    "1.5, 2 or 3 px) that part over 30 px into a lens-shaped gap of 4-12 px and rejoin, "
    "with 0.05 nm noise and a slight slope, run through the default pipeline: the "
    "enclosures collapse_skeleton_loops considers (at most max_loop_area), the median "
    "height inside over that of the skeleton ring around them, and how many are filled.",
)
def loop_sliver() -> dict:
    import cv2
    import numpy as np
    from afm_nanofiber_analyzer import skeletonizer as sk
    from afm_nanofiber_analyzer.pipeline import ProcParams, build_stages
    from afm_nanofiber_analyzer.processed_image import ProcessedImage

    n = 200
    yy, xx = np.mgrid[0:n, 0:n].astype(float)
    rng = np.random.default_rng(0)
    found: list = []
    original = sk.collapse_skeleton_loops

    def spy(skel, max_loop_area=sk.DEFAULT_MAX_LOOP_AREA, calibrated_image=None,
            min_height_ratio=sk.DEFAULT_LOOP_HEIGHT_RATIO):
        s = (np.asarray(skel) > 0).astype(np.uint8)
        nl, labels, stats, _ = cv2.connectedComponentsWithStats((s == 0).astype(np.uint8),
                                                                connectivity=4)
        h, w = s.shape
        for i in range(1, nl):
            x, y, cw, ch, area = stats[i]
            if not (area <= max_loop_area and x > 0 and y > 0 and x + cw < w and y + ch < h):
                continue
            x0, y0 = max(0, x - 2), max(0, y - 2)
            x1, y1 = min(w, x + cw + 2), min(h, y + ch + 2)
            hole = labels[y0:y1, x0:x1] == i
            ring = (cv2.dilate(hole.astype(np.uint8), np.ones((5, 5), np.uint8)) > 0) \
                & ~hole & (s[y0:y1, x0:x1] > 0)
            cal = calibrated_image[y0:y1, x0:x1]
            ratio = float(np.median(cal[hole])) / float(np.median(cal[ring]))
            found.append((ratio, ratio >= min_height_ratio))
        return original(skel, max_loop_area, calibrated_image, min_height_ratio)

    with patched(sk, collapse_skeleton_loops=spy):
        for sigma in LOOP_SLIVER_SIGMAS:
            for gap in LOOP_SLIVER_GAPS:
                bulge = np.where((xx > 80) & (xx < 110), gap / 2 * np.sin(np.pi * (xx - 80) / 30), 0.0)
                img = (np.maximum(4.0 * np.exp(-0.5 * ((yy - (100 - bulge)) / sigma) ** 2),
                                  4.0 * np.exp(-0.5 * ((yy - (100 + bulge)) / sigma) ** 2))
                       + 0.05 * rng.normal(size=(n, n)) + 0.002 * xx)
                image = ProcessedImage(img, f"s{sigma}g{gap}")
                stages = build_stages(ProcParams())
                stages.bg_calibrator(image)
                stages.segmenter(image)
                stages.skeletonizer(image)
    ratios = [r for r, _ in found]
    return {"scans": len(LOOP_SLIVER_SIGMAS) * len(LOOP_SLIVER_GAPS),
            "candidates": len(found),
            "filled": int(sum(1 for _, f in found if f)),
            "ratio_percent_range": [100 * min(ratios), 100 * max(ratios)] if ratios else None}


@experiment(
    "border_margins",
    ["afm_nanofiber_analyzer/pipeline.py", "afm_nanofiber_analyzer/skeletonizer.py"],
    "The skeleton of every test input with the two border margins of the skeletonizer "
    "swapped one at a time: the branch pruning skipping endpoints within 2 px of the "
    "border instead of branch_length, and the spur pruning sparing arms within "
    "branch_length of the border instead of 2 px. The skeleton pixels that change and how "
    "far from the border the farthest one lies.",
)
def border_margins() -> dict:
    import functools
    import inspect
    import textwrap
    import numpy as np
    from afm_nanofiber_analyzer import skeletonizer as sk
    from afm_nanofiber_analyzer.afm_io import load_afm_image
    from afm_nanofiber_analyzer.pipeline import ProcParams, build_stages
    from afm_nanofiber_analyzer.processed_image import ProcessedImage

    params = ProcParams()
    src = textwrap.dedent(inspect.getsource(sk.Skeletonizer.track_branches))
    guard = "if not (bl <= start_x <= height - bl and bl <= start_y <= width - bl):"
    if guard not in src:
        raise SystemExit("track_branches no longer has the border guard this experiment edits")
    namespace: dict = {}
    exec(compile(src.replace(guard, "if not (2 <= start_x <= height - 2 and 2 <= start_y <= width - 2):"),
                 "track_branches_margin_2", "exec"), dict(vars(sk)), namespace)
    variants = {
        "branch_margin_2": dict(track=namespace["track_branches"], spurs=sk.prune_short_spurs),
        "spur_margin_wide": dict(track=sk.Skeletonizer.track_branches,
                                 spurs=functools.partial(sk.prune_short_spurs,
                                                         border_margin=params.branch_length)),
    }
    values: dict = {}
    for name, rel in _all_test_inputs().items():
        stages = build_stages(params)
        image = ProcessedImage(np.asarray(load_afm_image(str(ROOT / rel)), float), name)
        stages.bg_calibrator(image)
        stages.segmenter(image)
        stages.skeletonizer(image)
        base = np.asarray(image.skeleton_image) > 0
        for tag, v in variants.items():
            run = ProcessedImage(image.original_image, name)
            run.calibrated_image = image.calibrated_image
            run.binarized_image = image.binarized_image
            with patched(sk.Skeletonizer, track_branches=v["track"]), \
                    patched(sk, prune_short_spurs=v["spurs"]):
                build_stages(params).skeletonizer(run)
            diff = base ^ (np.asarray(run.skeleton_image) > 0)
            rows, cols = np.nonzero(diff)
            h, w = diff.shape
            values[f"{name}.{tag}.changed_px"] = int(diff.sum())
            values[f"{name}.{tag}.farthest_from_border_px"] = (
                int(np.minimum.reduce([rows, cols, h - 1 - rows, w - 1 - cols]).max())
                if rows.size else 0)
    return values


@experiment(
    "crest_height",
    ["afm_nanofiber_analyzer/pipeline.py", "afm_nanofiber_analyzer/centerline.py", "afm_nanofiber_analyzer/imp_tools.py"],
    "Every traceable skeleton component of every test input, its default centerline "
    "placed as KinkDetector places it: at the reliable points, the crest height "
    "(CenterlineResult.crest) minus the calibrated height read at the centerline, in nm "
    "and as a share of the crest height (median and 90th percentile), and the smallest "
    "difference.",
)
def crest_height() -> dict:
    import cv2
    import numpy as np
    from afm_nanofiber_analyzer import imp_tools
    from afm_nanofiber_analyzer.afm_io import load_afm_image
    from afm_nanofiber_analyzer.centerline import place_centerline, sample_height
    from afm_nanofiber_analyzer.pipeline import ProcParams, build_stages
    from afm_nanofiber_analyzer.processed_image import ProcessedImage

    params = ProcParams()
    values: dict = {}
    for name, rel in _all_test_inputs().items():
        stages = build_stages(params)
        image = ProcessedImage(np.asarray(load_afm_image(str(ROOT / rel)), float), name)
        stages.bg_calibrator(image)
        stages.segmenter(image)
        stages.skeletonizer(image)
        cal = np.asarray(image.calibrated_image, float)
        skel = imp_tools.remove_Lcorner(imp_tools.remove_bp(image.skeleton_image))
        n, labels, stats, _ = cv2.connectedComponentsWithStats(skel)
        diff, share = [], []
        for k in range(1, n):
            x, y, w, h, _area = stats[k]
            try:
                xt, yt = imp_tools.tracking((labels[y:y + h, x:x + w] == k).astype(np.uint8))
            except ValueError:
                continue
            placed = place_centerline(cal, np.asarray(xt) + x, np.asarray(yt) + y, image.bp,
                                      method=params.centerline_method)
            reliable = np.asarray(placed.reliable, bool)
            crest = np.asarray(placed.crest, float)[reliable]
            d = crest - sample_height(cal, placed.x, placed.y)[reliable]
            diff += list(d)
            share += list(d / np.maximum(crest, 1e-9))
        diff, share = np.asarray(diff), np.asarray(share)
        values[f"{name}.points"] = int(diff.size)
        values[f"{name}.median_nm"] = float(np.median(diff))
        values[f"{name}.p90_nm"] = float(np.percentile(diff, 90))
        values[f"{name}.median_percent"] = 100 * float(np.median(share))
        values[f"{name}.p90_percent"] = 100 * float(np.percentile(share, 90))
        values[f"{name}.min_nm"] = float(diff.min())
    return values


@experiment(
    "cut_end_skirt",
    ["afm_nanofiber_analyzer/pipeline.py", "afm_nanofiber_analyzer/centerline.py", "afm_nanofiber_analyzer/imp_tools.py", "afm_nanofiber_analyzer/skeletonizer.py"],
    "On every test input, the tracks at least 5 W long of the default centerline: the "
    "crest height near each end, in steps of W/4, over the track's median crest height "
    "(away from 2 W at each end), pooled by median over the ends cut at a crossing (within "
    "3 px of a branch point) and over the free ends; the ratio at the end and the first "
    "distance (in W) where the cut-end ratio is 1.05 or less.",
)
def cut_end_skirt() -> dict:
    import cv2
    import numpy as np
    from scipy import ndimage as ndi
    from afm_nanofiber_analyzer import imp_tools
    from afm_nanofiber_analyzer.afm_io import load_afm_image
    from afm_nanofiber_analyzer.centerline import place_centerline
    from afm_nanofiber_analyzer.pipeline import ProcParams, build_stages
    from afm_nanofiber_analyzer.processed_image import ProcessedImage

    params = ProcParams()
    steps = np.arange(0.0, 3.0001, 0.25)
    values: dict = {}
    for name, rel in _all_test_inputs().items():
        stages = build_stages(params)
        image = ProcessedImage(np.asarray(load_afm_image(str(ROOT / rel)), float), name)
        stages.bg_calibrator(image)
        stages.segmenter(image)
        stages.skeletonizer(image)
        cal = np.asarray(image.calibrated_image, float)
        near_bp = ndi.binary_dilation(np.asarray(image.bp) > 0, iterations=3)
        skel = imp_tools.remove_Lcorner(imp_tools.remove_bp(image.skeleton_image))
        n, labels, stats, _ = cv2.connectedComponentsWithStats(skel)
        ratios = {"cut": {b: [] for b in steps}, "free": {b: [] for b in steps}}
        for k in range(1, n):
            x, y, w, h, _area = stats[k]
            try:
                xt, yt = imp_tools.tracking((labels[y:y + h, x:x + w] == k).astype(np.uint8))
            except ValueError:
                continue
            xt, yt = np.asarray(xt) + x, np.asarray(yt) + y
            placed = place_centerline(cal, xt, yt, image.bp, method=params.centerline_method)
            width = placed.width_px
            s = np.concatenate([[0.0], np.cumsum(np.hypot(np.diff(placed.x), np.diff(placed.y)))])
            length = s[-1]
            if length < 5 * width:
                continue
            crest = np.asarray(placed.crest, float)
            median = np.median(crest[(s > 2 * width) & (s < length - 2 * width)])
            if median <= 0:
                continue
            for end in (0, -1):
                kind = "cut" if near_bp[int(yt[end]), int(xt[end])] else "free"
                dist = (s if end == 0 else length - s) / width
                for b in steps:
                    sel = np.abs(dist - b) <= 0.125
                    if sel.any():
                        ratios[kind][b].append(float(np.median(crest[sel])) / median)
        cut = {b: float(np.median(v)) for b, v in ratios["cut"].items() if v}
        free = {b: float(np.median(v)) for b, v in ratios["free"].items() if v}
        values[f"{name}.cut_ends"] = len(ratios["cut"][0.0])
        values[f"{name}.free_ends"] = len(ratios["free"][0.0])
        values[f"{name}.free.ratio_at_end"] = free.get(0.0)
        if cut:
            values[f"{name}.cut.ratio_at_end"] = cut[0.0]
            values[f"{name}.cut.back_within_widths"] = min(b for b, r in cut.items() if r <= 1.05)
    return values


def _synth_dir() -> Path:
    """
    Return the cache folder of the synthetic suite's inputs and bundles.
    合成スイートの入力とバンドルのキャッシュフォルダを返す。
    """
    return cache_dir("synthetic")


def _synthetic():
    import synthetic_suite as ss
    entries = ss.build(_synth_dir())
    for e in entries:
        ss.analyze(e, _synth_dir())
    return ss, entries


@experiment(
    "synthetic_centerline",
    ["afm_nanofiber_analyzer/pipeline.py", "afm_nanofiber_analyzer/measure.py", "afm_nanofiber_analyzer/centerline.py", "afm_nanofiber_analyzer/kink_detector.py"],
    "On the synthetic suite of scripts/synthetic_suite.py (groups A-F: 60 scans, 2 nm "
    "pixels, W = 8 px; group G: twisted ribbons): the distance of each centerline "
    "method from the true centerline, the contour-length error, the same-sense corner "
    "pairs, and the lateral offset on the ribbons.",
)
@reading_each_bundle_once
def synthetic_centerline() -> dict:
    import numpy as np
    from afm_nanofiber_analyzer import centerline as cl
    from afm_nanofiber_analyzer.imp_tools import convert_track_to_distance
    from afm_nanofiber_analyzer.kink_detector import KinkDetector

    ss, entries = _synthetic()
    af = [e for e in entries if e["group"] != "G"]
    values: dict = {"scans_af": len(af), "scans_g": len(entries) - len(af)}
    methods = list(cl.CENTERLINE_METHODS)
    detector = KinkDetector()

    def line_points(f, method_is_pixel_chain):
        x, y = ss.track(f)
        s = np.concatenate([[0.0], np.cumsum(np.hypot(np.diff(x), np.diff(y)))])
        inner = (s > 0.5 * f.width_px) & (s < s[-1] - 0.5 * f.width_px)
        return x, y, inner

    per_method: dict = {}
    for method in methods:
        by_group: dict = {}
        lengths: dict = {}
        for e in af:
            trees = ss.truth_trees(e)
            _img, fibers = ss.fibers_of(str(_synth_dir() / f"{e['tag']}.b2z"), method)
            for f in fibers:
                sx, sy = ss.track(f, line=False)
                ci = ss.nearest_truth(trees, sx, sy)
                if ci is None:
                    continue
                x, y, inner = line_points(f, False)
                if inner.any():
                    d = trees[ci].query(np.column_stack([x[inner], y[inner]]))[0]
                    by_group.setdefault(e["group"], []).extend(d.tolist())
                if len(sx) >= 20:
                    ia = trees[ci].query([sx[0], sy[0]])[1]
                    ib = trees[ci].query([sx[-1], sy[-1]])[1]
                    true_len = abs(ib - ia) * 0.1
                    if true_len > 0:
                        measured = float(np.hypot(np.diff(x), np.diff(y)).sum())
                        lengths.setdefault(e["group"], []).append(measured / true_len - 1.0)
        per_method[method] = (by_group, lengths)
        medians_nm = [ss.NMPX * float(np.median(v)) for v in by_group.values()]
        values[f"{method}.group_median_nm_range"] = [min(medians_nm), max(medians_nm)]
        alld = np.concatenate([np.asarray(v) for v in by_group.values()])
        values[f"{method}.median_px"] = float(np.median(alld))
        values[f"{method}.p95_px"] = float(np.percentile(alld, 95))
        lerr = [100.0 * float(np.median(v)) for v in lengths.values()]
        values[f"{method}.length_error_percent_range"] = [min(lerr), max(lerr)]

    # The skeleton track itself, measured with the corrected chain-code metric.
    # スケルトントラックそのもの。補正済みチェーンコードで長さを測る。
    by_group, lengths = {}, {}
    for e in af:
        trees = ss.truth_trees(e)
        _img, fibers = ss.fibers_of(str(_synth_dir() / f"{e['tag']}.b2z"))
        for f in fibers:
            sx, sy = ss.track(f, line=False)
            ci = ss.nearest_truth(trees, sx, sy)
            if ci is None:
                continue
            s = np.concatenate([[0.0], np.cumsum(np.hypot(np.diff(sx), np.diff(sy)))])
            inner = (s > 0.5 * f.width_px) & (s < s[-1] - 0.5 * f.width_px)
            if inner.any():
                d = trees[ci].query(np.column_stack([sx[inner], sy[inner]]))[0]
                by_group.setdefault(e["group"], []).extend(d.tolist())
            if len(sx) >= 20:
                ia = trees[ci].query([sx[0], sy[0]])[1]
                ib = trees[ci].query([sx[-1], sy[-1]])[1]
                true_len = abs(ib - ia) * 0.1
                if true_len > 0:
                    measured = float(convert_track_to_distance(sx, sy, 1.0)[-1])
                    lengths.setdefault(e["group"], []).append(measured / true_len - 1.0)
    alld = np.concatenate([np.asarray(v) for v in by_group.values()])
    values["skeleton_track.median_px"] = float(np.median(alld))
    values["skeleton_track.p95_px"] = float(np.percentile(alld, 95))
    lerr = [100.0 * float(np.median(v)) for v in lengths.values()]
    values["skeleton_track.length_error_percent_range"] = [min(lerr), max(lerr)]

    # Same-sense corner pairs (group C) on the default line (W/4) and on the line
    # smoothed over half a width.
    # 同じ向きのコーナー対（C 群）。既定の線（W/4）と、半幅で平滑化した線。
    pairs = [e for e in af if e["group"] == "C"]
    values["pairs"] = len(pairs)
    for label, method in (("w4", cl.HALF_MAX_025W_CENTERLINE), ("w2", cl.HALF_MAX_05W_CENTERLINE)):
        merged_pairs = 0
        vertex_by_spacing: dict = {}
        dist = []
        for e in pairs:
            trees = ss.truth_trees(e)
            _img, fibers = ss.fibers_of(str(_synth_dir() / f"{e['tag']}.b2z"), method)
            tracks = [ss.track(f, line=False) for f in fibers]
            refs = ss.truth_refs(e, tracks)
            merged = 0
            for i, f in enumerate(fibers):
                x, y = ss.track(f)
                judged = detector.judge_line(x, y, f.width_px)
                dets = [(float(x[k]), float(y[k])) for k in judged.kink_indices]
                merged += ss.match(refs.get(i, []), dets, f.width_px)["merged"]
                dense = ss.densify(x, y)
                from scipy.spatial import cKDTree
                tree = cKDTree(dense)
                for rx, ry, cls in refs.get(i, []):
                    if cls == "clear":
                        vertex_by_spacing.setdefault(e["case"], []).append(float(tree.query([rx, ry])[0]))
                ci = ss.nearest_truth(trees, *tracks[i])
                if ci is not None:
                    s = np.concatenate([[0.0], np.cumsum(np.hypot(np.diff(x), np.diff(y)))])
                    inner = (s > 0.5 * f.width_px) & (s < s[-1] - 0.5 * f.width_px)
                    dist += trees[ci].query(np.column_stack([x[inner], y[inner]]))[0].tolist()
            merged_pairs += int(merged > 0)
        vmed = [float(np.median(v)) for v in vertex_by_spacing.values()]
        values[f"pairs_{label}.merged_pairs"] = merged_pairs
        values[f"pairs_{label}.vertex_median_px_range"] = [min(vmed), max(vmed)]
        values[f"pairs_{label}.centerline_median_px"] = float(np.median(dist))

    # Twisted ribbons (group G): lateral offset from the straight axis.
    # ねじれリボン（G 群）。直線の軸からの横方向のずれ。
    ribbons = [e for e in entries if e["group"] == "G"]
    ratios = []
    kinks_on_ribbons = 0
    for e in ribbons:
        trees = ss.truth_trees(e)
        rms = {}
        maxdev = {}
        for method in (cl.HALF_MAX_025W_CENTERLINE, cl.CREST_CENTERLINE, cl.QUARTER_MAX_CENTERLINE):
            _img, fibers = ss.fibers_of(str(_synth_dir() / f"{e['tag']}.b2z"), method)
            d_all = []
            for f in fibers:
                x, y = ss.track(f)
                s = np.concatenate([[0.0], np.cumsum(np.hypot(np.diff(x), np.diff(y)))])
                inner = (s > 0.5 * f.width_px) & (s < s[-1] - 0.5 * f.width_px)
                d_all += trees[0].query(np.column_stack([x[inner], y[inner]]))[0].tolist()
                if method == cl.HALF_MAX_025W_CENTERLINE:
                    kinks_on_ribbons += len(detector.judge_line(x, y, f.width_px).kink_indices)
            d_all = np.asarray(d_all)
            rms[method] = float(np.sqrt(np.mean(d_all ** 2)))
            maxdev[method] = float(d_all.max())
        values[f"{e['tag']}.rms_px.default"] = rms[cl.HALF_MAX_025W_CENTERLINE]
        values[f"{e['tag']}.rms_px.crest"] = rms[cl.CREST_CENTERLINE]
        values[f"{e['tag']}.rms_px.quarter_max"] = rms[cl.QUARTER_MAX_CENTERLINE]
        values[f"{e['tag']}.max_nm.quarter_max"] = ss.NMPX * maxdev[cl.QUARTER_MAX_CENTERLINE]
        if e["ribbon"][0] > 0:
            ratios.append(rms[cl.CREST_CENTERLINE] / rms[cl.HALF_MAX_025W_CENTERLINE])
    aniso = [e["tag"] for e in ribbons if e["ribbon"][0] > 0]
    values["ribbons.quarter_closer_than_default"] = sum(
        values[f"{t}.rms_px.quarter_max"] < values[f"{t}.rms_px.default"] for t in aniso)
    values["ribbons.crest_farthest_of_three"] = sum(
        values[f"{t}.rms_px.crest"] > max(values[f"{t}.rms_px.default"],
                                          values[f"{t}.rms_px.quarter_max"]) for t in aniso)
    values["ribbons.crest_over_default_range"] = [min(ratios), max(ratios)]
    values["ribbons.anisotropic_count"] = len(ratios)
    values["ribbons.count"] = len(ribbons)
    values["ribbons.kinks_reported"] = kinks_on_ribbons
    return values


@experiment(
    "ribbon_tip_swing",
    ["afm_nanofiber_analyzer/centerline.py"],
    "Twisted ribbons of scripts/synthetic_suite.py (rectangular sections 16 x 3, 10 x 3 "
    "and 6 x 2 nm, twist period 300 nm, 2 nm pixels) drawn without noise, tilt or "
    "roughness and dilated by a spherical apex of radius 0, 10 and 40 nm (0: no "
    "dilation). Each centerline method is placed on the pixel track of the true axis; "
    "reported is the RMS lateral distance from the true axis over the middle 80 % of "
    "the track, in nm, and the ratio of each height-reading line to the crest.",
)
def ribbon_tip_swing() -> dict:
    import math
    import numpy as np
    import synthetic_fibers as sf
    import synthetic_suite as ss
    from afm_nanofiber_analyzer import centerline as cl

    shape, length = (384, 384), 600.0
    line = sf.straight_centerline(length, angle_deg=20.0, shape=shape, nm_per_px=ss.NMPX)
    x0, y0 = line.x[0], line.y[0]
    th = math.atan2(line.y[-1] - y0, line.x[-1] - x0)
    coords = ss.ribbon_axis_coords(line)
    gy, gx = np.mgrid[0:shape[0], 0:shape[1]].astype(float)
    s, u = coords(gx + 0.5, gy + 0.5)
    # Pixel track of the true axis, which lies at line coordinate - 0.5 in pixels.
    # 真の軸の画素トラック。軸は画素座標で、線の座標 - 0.5 にある。
    t = np.arange(60.0, length - 60.0, 0.5) / ss.NMPX
    px = np.round(x0 - 0.5 + t * math.cos(th)).astype(int)
    py = np.round(y0 - 0.5 + t * math.sin(th)).astype(int)
    keep = np.r_[True, (np.diff(px) != 0) | (np.diff(py) != 0)]
    px, py = px[keep].astype(float), py[keep].astype(float)

    height_lines = (cl.HALF_MAX_025W_CENTERLINE, cl.QUARTER_MAX_CENTERLINE,
                    cl.CENTROID_CENTERLINE)
    values: dict = {}
    ratios: dict = {}
    for a, b in ((16, 3), (10, 3), (6, 2)):
        def surface(x, y, a=a, b=b):
            sx, ux = coords(x, y)
            surf = ss._ribbon_height(ux, 2 * np.pi * sx / 300.0 + 0.3, a, b)
            return np.where((sx < 0) | (sx > length), 0.0, surf)
        tallest = float(np.hypot(a, b))
        for radius in (0, 10, 40):
            reach = radius + tallest + 2 * ss.NMPX
            near = (np.abs(u) <= reach) & (s >= -reach) & (s <= length + reach)
            img = sf.dilate_analytic(surface, shape=shape, nm_per_px=ss.NMPX,
                                     tip_radius_nm=float(radius), max_height_nm=tallest,
                                     near=near)
            rms = {}
            for method in height_lines + (cl.CREST_CENTERLINE,):
                res = cl.place_centerline(img, px, py, None, method=method)
                d = (-(res.x - (x0 - 0.5)) * math.sin(th)
                     + (res.y - (y0 - 0.5)) * math.cos(th)) * ss.NMPX
                mid = slice(d.size // 10, d.size - d.size // 10)
                rms[method] = float(np.sqrt(np.mean(d[mid] ** 2)))
                values[f"{a}x{b}.R{radius}.{method}.rms_nm"] = rms[method]
            for method in height_lines:
                ratios.setdefault((radius, method), []).append(
                    rms[method] / rms[cl.CREST_CENTERLINE])
    for radius in (0, 10, 40):
        default = ratios[(radius, cl.HALF_MAX_025W_CENTERLINE)]
        values[f"R{radius}.default_over_crest_range"] = [min(default), max(default)]
        every = [r for m in height_lines for r in ratios[(radius, m)]]
        values[f"R{radius}.height_lines_over_crest_range"] = [min(every), max(every)]
    return values


@experiment(
    "synthetic_kinks",
    ["afm_nanofiber_analyzer/pipeline.py", "afm_nanofiber_analyzer/measure.py", "afm_nanofiber_analyzer/centerline.py", "afm_nanofiber_analyzer/kink_detector.py"],
    "The kink rule on the synthetic suite of scripts/synthetic_suite.py (default "
    "centerline): the excess read at isolated corners, corners found in zigzags, "
    "bends reported on straight fibers, arcs, meanders, crossings and branches, the "
    "earlier polyline rule on the arcs and meanders, and corners near an end judged at "
    "an end margin of 1.5 W and 2.0 W.",
)
@reading_each_bundle_once
def synthetic_kinks() -> dict:
    import math
    from afm_nanofiber_analyzer import kink_detector as kd
    from afm_nanofiber_analyzer.kink_detector import KinkDetector

    ss, entries = _synthetic()
    detector = KinkDetector()
    old = KinkDetector(threshold_distance=3.0,
                       threshold_angle_from_decomposed_indices=math.radians(150.0))
    values: dict = {}

    def judge(e, margin=None):
        _img, fibers = ss.fibers_of(str(_synth_dir() / f"{e['tag']}.b2z"))
        tracks = [ss.track(f, line=False) for f in fibers]
        refs = ss.truth_refs(e, tracks)
        total = dict.fromkeys(ss.KEYS, 0)
        reported = 0
        excess_near = []
        for i, f in enumerate(fibers):
            x, y = ss.track(f)
            if margin is None:
                judged = detector.judge_line(x, y, f.width_px)
            else:
                with patched(kd, END_MARGIN_WIDTHS=margin):
                    judged = detector.judge_line(x, y, f.width_px)
            reported += len(judged.kink_indices)
            dets = [(float(x[k]), float(y[k])) for k in judged.kink_indices]
            res = ss.match(refs.get(i, []), dets, f.width_px)
            for k in ss.KEYS:
                total[k] += res[k]
            for tx, ty, _dev, cls in e["kinks"]:
                near = [(math.hypot(dx - tx, dy - ty), math.degrees(float(ex)))
                        for (dx, dy), ex in zip(dets, judged.kink_excess)]
                near = [n for n in near if n[0] <= f.width_px]
                if near:
                    excess_near.append(min(near)[1])
        return total, reported, excess_near, fibers

    # Isolated corners (group A).
    for turn in ss.CORNER_TURNS:
        group = [e for e in entries if e["case"] == f"A_corner{turn}"]
        reads, found, clear = [], 0, 0
        for e in group:
            total, _rep, excess, _f = judge(e)
            reads += excess
            found += total["found"]
            clear += total["clear"]
        values[f"corner{turn}.found"] = found
        values[f"corner{turn}.clear"] = clear
        if reads:
            values[f"corner{turn}.excess_read_range_deg"] = [min(reads), max(reads)]
    corners40 = [t for t in ss.CORNER_TURNS if t >= 40]
    values["corners_40_up.found"] = sum(values[f"corner{t}.found"] for t in corners40)
    values["corners_40_up.clear"] = sum(values[f"corner{t}.clear"] for t in corners40)

    # Zigzags (group B).
    for sp in ss.SPACINGS_W:
        found = clear = 0
        for e in entries:
            if e["case"] == f"B_zigzag{sp:g}W":
                total, _r, _x, _f = judge(e)
                found += total["found"]
                clear += total["clear"]
        values[f"zigzag{sp:g}W.found"] = found
        values[f"zigzag{sp:g}W.clear"] = clear
    wide = [sp for sp in ss.SPACINGS_W if sp >= 1.5]
    values["zigzag_1.5W_up.found"] = sum(values[f"zigzag{sp:g}W.found"] for sp in wide)
    values["zigzag_1.5W_up.clear"] = sum(values[f"zigzag{sp:g}W.clear"] for sp in wide)

    # Smooth families and crossings: every bend the rule reports there is false.
    families = {
        "straight": [e for e in entries if e["case"] == "E_straight"],
        "arcs": [e for e in entries if e["case"].startswith("E_arc")],
        "sines": [e for e in entries if e["case"].startswith("E_sine")],
        "crossings_branches": [e for e in entries if e["group"] == "F" and e["case"] != "F_merge"],
    }
    for name, group in families.items():
        values[f"{name}.reported"] = sum(judge(e)[1] for e in group)
        values[f"{name}.scans"] = len(group)
    tightest = [lam ** 2 / (4 * math.pi ** 2 * amp) for amp, lam in ss.SINES]
    values["sines.tightest_radius_w_range"] = [min(tightest), max(tightest)]
    old_reported = 0
    for e in families["arcs"] + families["sines"]:
        _img, fibers = ss.fibers_of(str(_synth_dir() / f"{e['tag']}.b2z"))
        for f in fibers:
            sx, sy = ss.track(f, line=False)
            old_reported += len(old.kinks_and_decomposed_from_track(sx, sy)[0])
    values["old_rule.arcs_sines_reported"] = old_reported

    # Corners near an end (group D) judged at the default margin and at 2.0 W.
    for margin, label in ((None, "margin_default"), (2.0, "margin_2W")):
        for e_w in (1.5, 2.0):
            judged_found = 0
            for e in entries:
                if e["case"] == f"D_end{e_w:g}W":
                    total, _r, excess, _f = judge(e, margin)
                    judged_found += len(excess)
            values[f"{label}.end{e_w:g}W.corners_judged"] = judged_found
    values["end_cases_per_distance"] = len([e for e in entries if e["case"] == "D_end1.5W"])
    return values


@experiment(
    "closing_gaps",
    [],
    "skimage.morphology.closing with its default footprint on two straight bands of "
    "equal thickness separated by a gap: whether it joins them into one component, "
    "for thicknesses 1, 3 and 5 px and gaps 1, 2 and 3 px.",
)
def closing_gaps() -> dict:
    import numpy as np
    from scipy.ndimage import label
    from skimage.morphology import closing

    values: dict = {}
    for thick in (1, 3, 5):
        for gap in (1, 2, 3):
            a = np.zeros((20, 30), bool)
            a[8:8 + thick, 2:12] = True
            a[8:8 + thick, 12 + gap:28] = True
            values[f"thick{thick}.gap{gap}.joined"] = int(label(closing(a))[1] == 1)
    for thick in (3, 5):
        joined = [g for g in (1, 2, 3) if values[f"thick{thick}.gap{g}.joined"]]
        values[f"thick{thick}.largest_gap_joined_px"] = max(joined) if joined else 0
    values["thick1.gaps_joined"] = sum(values[f"thick1.gap{g}.joined"] for g in (1, 2, 3))
    return values


@experiment(
    "ridge_hysteresis",
    ["afm_nanofiber_analyzer/pipeline.py", "afm_nanofiber_analyzer/segmenter.py"],
    "On the bundled tunicate scan (5 um): the ridge filter of _recover_missed_ridges and "
    "the calibrated heights themselves, each thresholded by hysteresis with the Otsu "
    "high and triangle low levels; the fraction of the image each covers, and the "
    "fraction of the ridge response below its low level on pixels at least 10 px from "
    "the default binarized mask.",
)
def ridge_hysteresis() -> dict:
    import numpy as np
    import kink_reference_score as krs
    from scipy.ndimage import distance_transform_edt
    from skimage.filters import apply_hysteresis_threshold, frangi, threshold_otsu, threshold_triangle
    from afm_nanofiber_analyzer.bundle_schema import pixel_size_nm
    from afm_nanofiber_analyzer.pipeline import ProcParams

    base = ProcParams()
    data = _default_bundle(krs.SCANS["tunicate"])
    cal = np.asarray(data["calibrated"], float)
    nm_per_px = pixel_size_nm(5.0, cal.shape[1])
    lo = max(0.6, base.ridge_min_width_nm / nm_per_px)
    hi = max(lo * 1.5, base.ridge_max_width_nm / nm_per_px)
    response = np.nan_to_num(frangi(cal, sigmas=np.geomspace(lo, hi, 5), black_ridges=False))
    far = distance_transform_edt(~(np.asarray(data["binarized"]) > 0)) >= 10

    def cover(img):
        high, low = threshold_otsu(img), threshold_triangle(img)
        if not low < high:
            low = high * 0.3
        return float(apply_hysteresis_threshold(img, low, high).mean()), low

    ridge_cover, ridge_low = cover(response)
    height_cover, _ = cover(cal)
    return {
        "ridge.cover_percent": 100.0 * ridge_cover,
        "height.cover_percent": 100.0 * height_cover,
        "ridge.far_below_low_percent": 100.0 * float((response[far] < ridge_low).mean()),
    }


@experiment(
    "turn_maxima",
    ["afm_nanofiber_analyzer/pipeline.py", "afm_nanofiber_analyzer/measure.py", "afm_nanofiber_analyzer/kink_detector.py", "afm_nanofiber_analyzer/centerline.py"],
    "The visual reference of kink_reference scored with the rule as it is and with its "
    "second kind of candidate (maxima of |T| away from any accepted curvature maximum at "
    "least as strong) disabled: the clear kinks found and the unmatched bends of each.",
)
def turn_maxima() -> dict:
    import inspect
    import textwrap
    import kink_reference_score as krs
    from afm_nanofiber_analyzer import kink_detector as kd
    from afm_nanofiber_analyzer.kink_detector import KinkDetector
    from afm_nanofiber_analyzer.pipeline import ProcParams

    refs = krs.load_reference()
    cache = str(cache_dir("kink_reference_half_max_025w"))
    scans = {name: krs.prepare_scan(name, cache, ProcParams()) for name in krs.SCANS}

    def score():
        out = dict(found=0, false=0)
        detector = KinkDetector()
        for name, (_image, fibers) in scans.items():
            kinks, unjudged = krs.detect(fibers, detector)
            res = krs.score(refs[name], kinks, unjudged)
            out["found"] += res["found"]
            out["false"] += res["false"]
        return out

    with_all = score()
    current = KinkDetector.judge_line
    source = textwrap.dedent(inspect.getsource(current))
    assert source.count("if grid.size >= 3:") == 1, "the |T| candidate block was not found"
    namespace = dict(vars(kd))
    exec(compile(source.replace("if grid.size >= 3:", "if False:"), "<no |T| maxima>", "exec"),
         namespace)
    KinkDetector.judge_line = namespace["judge_line"]
    try:
        without = score()
    finally:
        KinkDetector.judge_line = current
    return {"with.found": with_all["found"], "with.false": with_all["false"],
            "without.found": without["found"], "without.false": without["false"],
            "clear_kinks_lost_without": with_all["found"] - without["found"]}


@experiment(
    "y_branch_kink",
    ["afm_nanofiber_analyzer/pipeline.py", "afm_nanofiber_analyzer/measure.py", "afm_nanofiber_analyzer/kink_detector.py", "afm_nanofiber_analyzer/centerline.py"],
    "On the bundled higher-plant TOC scan, the bend the earlier polyline rule reports "
    "on the skeleton track below the Y-branch near pixel (288, 695) (viewed on the "
    "height image, 2026-09-30: two fibers join and the trunk below does not bend), and "
    "the kinks the current rule reports within one apparent width of it.",
)
def y_branch_kink() -> dict:
    import math
    import numpy as np
    import kink_reference_score as krs
    from afm_nanofiber_analyzer.kink_detector import KinkDetector
    from afm_nanofiber_analyzer.pipeline import ProcParams

    target = (288.0, 695.0)
    _image, fibers = krs.prepare_scan("hplantTOC", str(cache_dir("kink_reference_half_max_025w")),
                                      ProcParams())
    old = KinkDetector(threshold_distance=3.0,
                       threshold_angle_from_decomposed_indices=math.radians(150.0))
    best = None
    for f in fibers:
        x = np.asarray(f.skeleton_xtrack, float) + float(f.data[0])
        y = np.asarray(f.skeleton_ytrack, float) + float(f.data[1])
        idx, ang, _ = old.kinks_and_decomposed_from_track(x, y)
        for k, a in zip(idx, ang):
            d = math.hypot(x[k] - target[0], y[k] - target[1])
            if d <= 5 and (best is None or d < best[0]):
                lx = np.asarray(f.xtrack, float) + float(f.data[0])
                ly = np.asarray(f.ytrack, float) + float(f.data[1])
                near = sum(math.hypot(lx[j] - x[k], ly[j] - y[k]) <= f.width_px
                           for j in f.kink_indices)
                best = (d, math.degrees(a), near)
    if best is None:
        raise SystemExit("the earlier rule reports no bend near (288, 695) any more")
    return {"old_rule_angle_deg": best[1], "current_kinks_within_one_width": int(best[2])}


# Background warnings that measure the calibrated image rather than predict from
# the apparent width; the others compare the width with checked limits.
# 見かけ幅から予測するのではなく補正後の画像を測る背景の警告。それ以外は幅を確かめた
# 限界と比べる。
MEASURED_REASONS = ("relief_absorbed", "width_unmeasured")


def _warning_tally(values: dict, prefix: str, runs) -> None:
    """
    Record how each kind of warning fared on runs labelled by their height loss.
    高さの損失で分けた実行に対し、警告の種類ごとの結果を記録する。

    `runs` are ``(loss, predicted, measured)``: a run losing more than 0.1 of
    the height should be warned on, one losing less than 0.03 should not.
    `runs` は ``(損失, 予測の警告, 実測の警告)``。高さの 0.1 より多くを失った実行は
    警告されるべきで、0.03 未満しか失っていない実行は警告されるべきでない。
    """
    lossy = [r for r in runs if r[0] > 0.1]
    sound = [r for r in runs if r[0] < 0.03]
    values[f"{prefix}runs"] = len(runs)
    values[f"{prefix}lossy"] = len(lossy)
    values[f"{prefix}sound"] = len(sound)
    for kind, pick in (("predicted", lambda r: r[1]), ("measured", lambda r: r[2]),
                       ("any", lambda r: r[1] or r[2])):
        values[f"{prefix}{kind}.caught"] = sum(bool(pick(r)) for r in lossy)
        values[f"{prefix}{kind}.false"] = sum(bool(pick(r)) for r in sound)


SYNTH_HEIGHT_PX_NM = (1.0, 2.0, 5.0, 10.0)
SYNTH_HEIGHT_DIAM_NM = (2.0, 4.0, 8.0)
SYNTH_HEIGHT_NOISE_NM = (0.05, 0.2)
SYNTH_HEIGHT_METHODS = ("trendfill", "tophat", "spline1d")
SYNTH_HEIGHT_SHAPE = (320, 320)
SYNTH_HEIGHT_LENGTH_PX = 220.0
SYNTH_HEIGHT_OFFSETS_PX = (-80.0, 0.0, 80.0)


def _synthetic_height_scan(nmpx: float, diam: float, noise: float, seed: int = 0,
                           angle_deg: float = 23.0):
    """
    Three straight fibers point-sampled from the analytic tip-dilated surface.
    解析的に探針で膨張させた表面から点標本化した、3 本の直線繊維。

    Returns
    -------
    tuple
        ``(clean, image, segments)``: the fibers alone, the scan with the
        synthetic suite's tilt, roughness, line noise and the given pixel
        noise added, and each fiber's end points in pixel coordinates (pixel
        ``(i, j)`` centred at ``(j + 0.5, i + 0.5)``).
        ``(clean, image, segments)``。繊維だけの画像、合成スイートの傾斜・粗さ・
        走査線ノイズと指定の画素ノイズを加えた走査、画素座標での各繊維の端点
        （画素 ``(i, j)`` の中心が ``(j + 0.5, i + 0.5)``）。

    Notes
    -----
    A cylinder of radius r on the substrate, dilated by a spherical apex of
    radius R, has the cross-section r + sqrt((r + R)^2 - d^2) - R, floored at
    the substrate. It is evaluated at each pixel centre, as a scan samples the
    surface, rather than dilating a pixelated cylinder: a cylinder narrower
    than a pixel is missed by the pixel grid before the dilation, which would
    put a rendering loss into a measurement of the analysis.
    基板上の半径 r の円柱を半径 R の球状先端で膨張させた断面は
    r + sqrt((r + R)^2 - d^2) - R（基板で下限）である。画素化した円柱を膨張させる
    のではなく、走査が表面を標本化するのと同じく各画素中心で評価する。画素より
    細い円柱は膨張の前に画素格子から抜け落ち、描画の損失が解析の測定に入り込む
    ためである。
    """
    import math
    import numpy as np
    import synthetic_fibers as sf
    import synthetic_suite as ss

    h, w = SYNTH_HEIGHT_SHAPE
    angle = math.radians(angle_deg)
    along = (math.cos(angle), math.sin(angle))
    perp = (-math.sin(angle), math.cos(angle))
    half = SYNTH_HEIGHT_LENGTH_PX / 2.0
    segments = []
    for o in SYNTH_HEIGHT_OFFSETS_PX:
        cx, cy = w / 2.0 + o * perp[0], h / 2.0 + o * perp[1]
        segments.append(((cx - half * along[0], cy - half * along[1]),
                         (cx + half * along[0], cy + half * along[1])))
    gy, gx = np.mgrid[0:h, 0:w].astype(float)
    px, py = gx + 0.5, gy + 0.5
    dist = np.full((h, w), np.inf)
    for (x0, y0), (x1, y1) in segments:
        vx, vy = x1 - x0, y1 - y0
        t = np.clip(((px - x0) * vx + (py - y0) * vy) / (vx * vx + vy * vy), 0.0, 1.0)
        dist = np.minimum(dist, np.hypot(px - x0 - t * vx, py - y0 - t * vy))
    d_nm = dist * nmpx
    r, tip = diam / 2.0, ss.TIP
    clean = np.maximum(r + np.sqrt(np.maximum((r + tip) ** 2 - d_nm ** 2, 0.0)) - tip, 0.0)
    clean[d_nm >= r + tip] = 0.0

    rng = np.random.default_rng(seed)
    yy, xx = gy, gx
    image = clean + ss.REND["tilt_nm"] * (0.66 * xx / (w - 1) + 0.34 * yy / (h - 1))
    image = image + ss.REND["roughness_nm"] * sf.self_affine_field(
        (h, w), nmpx, ss.REND["roughness_corr_nm"], 0.5, rng)
    image = image + rng.normal(0.0, ss.REND["line_noise_nm"], (h, 1))
    image = image + rng.normal(0.0, noise, (h, w))
    return clean, image, segments


def _synthetic_height_runs(out, tag: str, nmpx: float, diam: float, noise: float,
                           angle_deg: float = 23.0) -> dict:
    """
    Analyze one synthetic_height scene with every background method.
    synthetic_height の 1 場面を、各背景補正方式で解析する。

    Returns
    -------
    dict
        ``"peak"``, what the pixel grid shows on the axes over the true height,
        and per method ``{"bg_loss", "height", "traced", "warned"}``: what
        calibration removed there and the traced fibers' median height, both
        over the true height, the traced length over the true length, and the
        number of background warnings.
        ``"peak"``（軸上で画素格子が示す高さ ÷ 真の高さ）と、方式ごとの
        ``{"bg_loss", "height", "traced", "warned"}``（そこで補正が取り除いた
        高さと追跡した繊維の高さの中央値をそれぞれ真の高さで割った値、追跡した
        長さ ÷ 真の長さ、背景の警告の数）。
    """
    import math
    import shutil
    import numpy as np
    from scipy.spatial import cKDTree
    import synthetic_suite as ss
    from afm_nanofiber_analyzer import measure
    from afm_nanofiber_analyzer.pipeline import ProcParams, process_file

    h, w = SYNTH_HEIGHT_SHAPE
    size = (w * nmpx / 1000.0, h * nmpx / 1000.0)
    w_px = 2.0 * math.sqrt((diam / 2) ** 2 + 2 * ss.TIP * diam / 2) / nmpx
    limit = max(3.0, 0.5 * w_px)
    clean, image, segments = _synthetic_height_scan(nmpx, diam, noise, angle_deg=angle_deg)
    # Pixels nearest the middle 80 % of each true axis, and the truth in bundle
    # coordinates (pixel centres at integers, one pixel trimmed).
    # 各真の軸の中央 80 % に最も近い画素と、バンドル座標での真値（画素中心が整数で、
    # 1 画素がトリムされている）。
    rows, cols, dense = [], [], []
    for (x0, y0), (x1, y1) in segments:
        t = np.linspace(0.0, 1.0, int(4 * SYNTH_HEIGHT_LENGTH_PX) + 1)
        x, y = x0 + t * (x1 - x0), y0 + t * (y1 - y0)
        dense.append(np.column_stack([x - ss.SHIFT, y - ss.SHIFT]))
        mid = (t >= 0.1) & (t <= 0.9)
        rows.append(np.floor(y[mid]).astype(int))
        cols.append(np.floor(x[mid]).astype(int))
    pix = np.unique(np.column_stack([np.concatenate(rows), np.concatenate(cols)]), axis=0)
    tree = cKDTree(np.vstack(dense))
    true_len = len(segments) * SYNTH_HEIGHT_LENGTH_PX * nmpx
    peak = clean[pix[:, 0], pix[:, 1]]
    runs: dict = {"peak": float(np.median(peak)) / diam}
    txt = out / f"{tag}.txt"
    if not txt.is_file():
        np.savetxt(txt, image, delimiter=",", fmt="%.4f")
    for method in SYNTH_HEIGHT_METHODS:
        stem = f"{tag}_{method}"
        bundle = out / f"{stem}.b2z"
        warned = out / f"{stem}_warnings.json"
        if not bundle.is_file() or not warned.is_file():
            shutil.copyfile(txt, out / f"{stem}.txt")
            run = process_file(str(out / f"{stem}.txt"), ProcParams(bg_method=method),
                               scan_size_um=size, scan_size_source="manual",
                               output_dir=str(out))
            warned.write_text(json.dumps(
                [wn.reason for wn in run.background_warnings]), encoding="utf-8")
        result = measure.measure_bundle(str(bundle))
        cal = np.asarray(result.image.calibrated_image, float)
        calibrated = cal[pix[:, 0] - 1, pix[:, 1] - 1]
        samples, traced = [], 0.0
        for f, s in zip(result.fibers, result.stats):
            x = np.asarray(f.xtrack, float) + float(f.data[0])
            y = np.asarray(f.ytrack, float) + float(f.data[1])
            if x.size < 5 or np.median(tree.query(np.column_stack([x, y]))[0]) > limit:
                continue
            heights = np.asarray(f.height, float)
            samples.append(heights[measure.height_sample_mask(f)])
            traced += float(s.length_nm)
        runs[method] = {
            "bg_loss": float(np.median(peak - calibrated)) / diam,
            "height": (float(np.median(np.concatenate(samples))) / diam
                       if samples else None),
            "traced": traced / true_len,
            "warned": len(reasons := json.loads(warned.read_text(encoding="utf-8"))),
            "measured": any(r in MEASURED_REASONS for r in reasons),
            "predicted": any(r not in MEASURED_REASONS for r in reasons),
        }
    return runs


END_LOSS_PX_NM = (1.0, 2.0, 4.0)
END_LOSS_TAPERS_NM = (0.0, 20.0)
END_LOSS_SEEDS = (0, 1, 2)
END_LOSS_LENGTH_NM = 600.0
END_LOSS_FIELD_NM = 900.0


@experiment(
    "end_loss",
    ["afm_nanofiber_analyzer/pipeline.py", "afm_nanofiber_analyzer/measure.py", "afm_nanofiber_analyzer/centerline.py"],
    "One straight fiber 600 nm long (a cylinder of diameter 3 nm under a 10 nm "
    "spherical apex, with square ends or ends tapering to 0.3 of the diameter over "
    "20 nm) in the middle of a 900 nm scan at 1, 2 and 4 nm pixels, with the "
    "background of scripts/kink_rule_sweep.py and 0.05 nm pixel noise, 3 seeds each, "
    "analyzed at the defaults. Each end of the traced fiber is projected onto the true "
    "axis; its deficit is the distance from there to the true end, positive when the "
    "measured centerline stops short and negative when it runs past. Reported per "
    "pixel size and end shape: the range of the end deficits in nm and in apparent "
    "widths, and the range of the contour length error.",
)
def end_loss() -> dict:
    import itertools
    import numpy as np
    import kink_rule_sweep as sweep
    import synthetic_fibers as sf
    from afm_nanofiber_analyzer import measure
    from afm_nanofiber_analyzer.pipeline import ProcParams, process_file

    out = cache_dir("end_loss")
    out.mkdir(parents=True, exist_ok=True)
    values: dict = {}
    runs = single = 0
    for nmpx, taper in itertools.product(END_LOSS_PX_NM, END_LOSS_TAPERS_NM):
        ends_nm, ends_w, errors = [], [], []
        for seed in END_LOSS_SEEDS:
            n = int(round(END_LOSS_FIELD_NM / nmpx))
            line = sf.straight_centerline(END_LOSS_LENGTH_NM, shape=(n, n), nm_per_px=nmpx,
                                          angle_deg=23.0)
            tag = f"px{nmpx:g}_t{taper:g}_s{seed}"
            bundle = out / f"{tag}.b2z"
            if not bundle.is_file():
                scan = sf.render_scan([line], shape=(n, n), nm_per_px=nmpx,
                                      fiber_diameter_nm=3.0, taper_nm=taper,
                                      taper_end_ratio=0.3, tip_radius_nm=10.0,
                                      noise_nm=0.05, seed=seed, **sweep.BACKGROUND)
                txt = sf.write_afm_text(scan, str(out / f"{tag}.txt"))
                process_file(txt, ProcParams(), scan_size_um=scan.scan_size_um,
                             scan_size_source="manual", output_dir=str(out))
            result = measure.measure_bundle(str(bundle))
            # The true axis on the bundle grid: synthetic coordinates less 0.5 for
            # the pixel centre and 1 for the calibrator's [1:, 1:] crop.
            # バンドル格子上の真の軸。合成座標から画素中心の 0.5 と較正の [1:, 1:] の 1 を引く。
            x0, y0 = line.x[0] - 1.5, line.y[0] - 1.5
            ux, uy = line.x[-1] - line.x[0], line.y[-1] - line.y[0]
            true_px = float(np.hypot(ux, uy))
            ux, uy = ux / true_px, uy / true_px
            on_axis = []
            for f, s in zip(result.fibers, result.stats):
                x = np.asarray(f.xtrack, float) + float(f.data[0])
                y = np.asarray(f.ytrack, float) + float(f.data[1])
                if x.size >= 5 and np.median(np.abs(-(x - x0) * uy + (y - y0) * ux)) < 3.0:
                    on_axis.append((s, (x - x0) * ux + (y - y0) * uy))
            runs += 1
            if len(on_axis) != 1:
                continue
            single += 1
            s, t = on_axis[0]
            for deficit_px in (min(t[0], t[-1]), true_px - max(t[0], t[-1])):
                ends_nm.append(deficit_px * nmpx)
                ends_w.append(deficit_px * nmpx / s.width_nm)
            errors.append(100.0 * (s.length_nm / (true_px * nmpx) - 1.0))
        key = f"px{nmpx:g}.taper{taper:g}"
        values[f"{key}.end_deficit_nm_range"] = [min(ends_nm), max(ends_nm)]
        values[f"{key}.end_deficit_w_range"] = [min(ends_w), max(ends_w)]
        values[f"{key}.length_error_percent_range"] = [min(errors), max(errors)]
    values["runs"] = runs
    values["single_fiber_runs"] = single
    return values


@experiment(
    "synthetic_height",
    ["afm_nanofiber_analyzer/pipeline.py", "afm_nanofiber_analyzer/measure.py", "afm_nanofiber_analyzer/centerline.py"],
    "Three parallel straight fibers of known height (cylinders of diameter 2, 4 and 8 "
    "nm under the synthetic suite's 15 nm spherical apex, point-sampled from the "
    "analytic dilated surface, with the suite's tilt, roughness and line noise) in "
    "320 x 320 px scans at 1, 2, 5 and 10 nm pixels and 0.05 and 0.2 nm pixel noise, "
    "analyzed with each background method at its defaults. Per condition: the median "
    "height of the pixels nearest the true axes in the fiber-only image (what the pixel "
    "grid can show), the median of that minus the calibrated height at the same pixels "
    "(what background calibration removed), the median of the traced fibers' height "
    "samples (measure.height_sample_mask), each over the true height, and the traced "
    "length over the true length. Axes are read on their middle 80 %.",
)
def synthetic_height() -> dict:
    import math
    import synthetic_suite as ss

    out = cache_dir("synthetic_height")
    out.mkdir(parents=True, exist_ok=True)
    values: dict = {}
    for nmpx in SYNTH_HEIGHT_PX_NM:
        for diam in SYNTH_HEIGHT_DIAM_NM:
            values[f"px{nmpx:g}.d{diam:g}.w_px"] = (
                2.0 * math.sqrt((diam / 2) ** 2 + 2 * ss.TIP * diam / 2) / nmpx)
            for noise in SYNTH_HEIGHT_NOISE_NM:
                tag = f"px{nmpx:g}_d{diam:g}_n{noise:g}"
                runs = _synthetic_height_runs(out, tag, nmpx, diam, noise)
                values[f"px{nmpx:g}.d{diam:g}.n{noise:g}.peak"] = runs["peak"]
                for method in SYNTH_HEIGHT_METHODS:
                    key = f"{method}.px{nmpx:g}.d{diam:g}.n{noise:g}"
                    for name, value in runs[method].items():
                        values[f"{key}.{name}"] = value

    def over(name, pxs, methods=SYNTH_HEIGHT_METHODS, noises=SYNTH_HEIGHT_NOISE_NM,
             diams=SYNTH_HEIGHT_DIAM_NM):
        return [values[f"{m}.px{p:g}.d{d:g}.n{n:g}.{name}"]
                for m in methods for p in pxs for d in diams for n in noises]

    values["px2.removed_range"] = [min(over("bg_loss", (2.0,))), max(over("bg_loss", (2.0,)))]
    values["px2.height_range"] = [min(over("height", (2.0,))), max(over("height", (2.0,)))]
    values["coarse.removed_max"] = max(over("bg_loss", (5.0, 10.0)))
    for p in (5.0, 10.0):
        peaks = [values[f"px{p:g}.d{d:g}.n0.05.peak"] for d in SYNTH_HEIGHT_DIAM_NM]
        values[f"px{p:g}.peak_range"] = [min(peaks), max(peaks)]
    for m in SYNTH_HEIGHT_METHODS:
        for n in SYNTH_HEIGHT_NOISE_NM:
            lost = over("bg_loss", (1.0,), methods=(m,), noises=(n,))
            values[f"px1.{m}.n{n:g}.removed_range"] = [min(lost), max(lost)]
    # Runs that lost more than a tenth of the height, and how many the background
    # warning missed; runs warned on although they lost almost nothing.
    # 高さの 1 割より多くを失った実行と、そのうち背景の警告が出なかった数。ほとんど
    # 失っていないのに警告が出た実行。
    _warning_tally(values, "", list(zip(over("bg_loss", SYNTH_HEIGHT_PX_NM),
                                         over("predicted", SYNTH_HEIGHT_PX_NM),
                                         over("measured", SYNTH_HEIGHT_PX_NM))))
    return values


SYNTH_HEIGHT_ANGLES_DEG = (0.0, 23.0, 45.0, 90.0)


@experiment(
    "synthetic_height_orientation",
    ["afm_nanofiber_analyzer/pipeline.py", "afm_nanofiber_analyzer/measure.py", "afm_nanofiber_analyzer/centerline.py"],
    "The scenes of synthetic_height at 0.05 nm pixel noise, drawn with the fibers "
    "running at 0, 23, 45 and 90 degrees to the scan lines (23 is synthetic_height "
    "itself): per orientation, method, pixel size and diameter, what background "
    "calibration removed on the axes, the traced fibers' median height (both over the "
    "true height), the traced length over the true length and the number of background "
    "warnings; and per orientation and method the largest removal at 2, 5 and 10 nm "
    "pixels and the range of removals at 1 nm pixels.",
)
def synthetic_height_orientation() -> dict:
    out = cache_dir("synthetic_height")
    out.mkdir(parents=True, exist_ok=True)
    values: dict = {}
    for angle in SYNTH_HEIGHT_ANGLES_DEG:
        for nmpx in SYNTH_HEIGHT_PX_NM:
            for diam in SYNTH_HEIGHT_DIAM_NM:
                tag = f"px{nmpx:g}_d{diam:g}_n0.05"
                if angle != 23.0:
                    tag += f"_a{angle:g}"
                runs = _synthetic_height_runs(out, tag, nmpx, diam, 0.05, angle_deg=angle)
                values[f"a{angle:g}.px{nmpx:g}.d{diam:g}.peak"] = runs["peak"]
                for method in SYNTH_HEIGHT_METHODS:
                    key = f"a{angle:g}.{method}.px{nmpx:g}.d{diam:g}"
                    for name, value in runs[method].items():
                        values[f"{key}.{name}"] = value
    for angle in SYNTH_HEIGHT_ANGLES_DEG:
        for method in SYNTH_HEIGHT_METHODS:
            def lost(pxs):
                return [values[f"a{angle:g}.{method}.px{p:g}.d{d:g}.bg_loss"]
                        for p in pxs for d in SYNTH_HEIGHT_DIAM_NM]
            values[f"a{angle:g}.{method}.fine_coarse.removed_max"] = max(lost((2.0, 5.0, 10.0)))
            values[f"a{angle:g}.{method}.px1.removed_range"] = [min(lost((1.0,))),
                                                                max(lost((1.0,)))]
    _warning_tally(values, "", [
        (values[f"{k}.bg_loss"], values[f"{k}.predicted"], values[f"{k}.measured"])
        for k in (f"a{a:g}.{m}.px{p:g}.d{d:g}" for a in SYNTH_HEIGHT_ANGLES_DEG
                  for m in SYNTH_HEIGHT_METHODS for p in SYNTH_HEIGHT_PX_NM
                  for d in SYNTH_HEIGHT_DIAM_NM)])
    # Runs the measured warning flagged without a height loss, and how many of
    # them traced no fiber at all.
    # 高さを失っていないのに実測の警告が出た実行と、そのうち繊維を 1 本も追跡
    # しなかった実行。
    flagged = [k for k in {k.rsplit(".", 1)[0] for k in values if k.endswith(".measured")}
               if values[f"{k}.measured"] and values[f"{k}.bg_loss"] < 0.03]
    values["measured.false_untraced"] = sum(values[f"{k}.traced"] < 0.05 for k in flagged)
    values["measured.false_axis_parallel"] = sum(k.split(".")[0] in ("a0", "a90")
                                                 for k in flagged)
    return values


# Narrow fibers near the scan axes: pixel size and diameter of each fiber, the
# angles to the scan lines, the positions of the axis across the pixel grid (as
# a fraction of a pixel; 0 puts it on the boundary between two rows or columns),
# and the pixel noise.
# 走査軸に近い細い繊維。各繊維の画素サイズと直径、走査線に対する角度、画素格子に
# 対する軸の位置（画素の割合。0 は 2 行または 2 列の境目に置く）、画素ノイズ。
NARROW_AXIS_FIBERS = ((5.0, 4.0), (5.0, 8.0), (2.0, 2.0))
NARROW_AXIS_ANGLES_DEG = (0.0, 1.0, 3.0, 10.0, 23.0, 45.0, 90.0)
NARROW_AXIS_PHASES_PX = (0.0, 0.25, 0.5)
NARROW_AXIS_NOISE_NM = (0.05, 0.2)
NARROW_AXIS_METHODS = ("trendfill", "spline1d")


@experiment(
    "narrow_axis_fibers",
    ["afm_nanofiber_analyzer/pipeline.py"],
    "Three straight fibers point-sampled from a cylinder dilated by a 15 nm "
    "spherical apex (diameter 4 or 8 nm at 5 nm pixels, 2 nm at 2 nm pixels), on a "
    "320 x 320 px scan with a plane tilt, at each angle to the scan lines in "
    "NARROW_AXIS_ANGLES_DEG and each axis position across the pixel grid in "
    "NARROW_AXIS_PHASES_PX, with 0.05 or 0.2 nm pixel noise: per fiber, method and "
    "noise, the smallest share of the axis pixels the background fiber mask covered "
    "and the smallest median calibrated height on the axis over the true height, "
    "taken over all angles and positions; and each fiber's apparent width.",
)
def narrow_axis_fibers() -> dict:
    import math
    import numpy as np
    from afm_nanofiber_analyzer.pipeline import ProcParams, build_stages
    from afm_nanofiber_analyzer.processed_image import ProcessedImage

    n = 320
    apex = 15.0
    values: dict = {}

    def scene(nmpx, diam, angle, phase, noise):
        r = diam / 2.0
        yy, xx = np.mgrid[0:n, 0:n].astype(float) + 0.5
        t = math.radians(angle)
        fiber = np.zeros((n, n))
        axis = np.zeros((n, n), dtype=bool)
        for offset in (-80.0, 0.0, 80.0):
            cx = n / 2.0 - (offset + phase) * math.sin(t)
            cy = n / 2.0 + (offset + phase) * math.cos(t)
            d = -(xx - cx) * math.sin(t) + (yy - cy) * math.cos(t)
            s = (xx - cx) * math.cos(t) + (yy - cy) * math.sin(t)
            surface = np.maximum(
                r + np.sqrt(np.maximum((r + apex) ** 2 - (d * nmpx) ** 2, 0.0)) - apex, 0.0)
            fiber = np.maximum(fiber, surface * (np.abs(s) < 110))
            axis |= (np.abs(d) < 0.71) & (np.abs(s) < 88)
        rng = np.random.default_rng(0)
        raw = fiber + rng.normal(0.0, noise, (n, n)) + np.linspace(0.0, 1.0, n)[None, :]
        return raw, fiber, axis

    for nmpx, diam in NARROW_AXIS_FIBERS:
        key = f"px{nmpx:g}.d{diam:g}"
        # The apparent width: the full width at half maximum of the dilated
        # cross-section, in pixels.
        # 見かけの幅。膨張させた断面の半値全幅（画素）。
        r = diam / 2.0
        half = math.sqrt((r + apex) ** 2 - apex ** 2)
        values[f"{key}.width_px"] = 2.0 * half / nmpx
        for method in NARROW_AXIS_METHODS:
            for noise in NARROW_AXIS_NOISE_NM:
                covered, kept = [], []
                for angle in NARROW_AXIS_ANGLES_DEG:
                    for phase in NARROW_AXIS_PHASES_PX:
                        raw, fiber, axis = scene(nmpx, diam, angle, phase, noise)
                        bg = build_stages(ProcParams(bg_method=method)).bg_calibrator
                        image = ProcessedImage(original_AFM=raw, name="narrow")
                        bg(image)
                        rows, cols = np.nonzero(axis[1:, 1:])
                        covered.append(float(np.isnan(bg.bg_only)[rows, cols].mean()))
                        truth = fiber[1:, 1:][rows, cols]
                        kept.append(float(np.median(image.calibrated_image[rows, cols] / truth)))
                values[f"{key}.{method}.n{noise:g}.mask_min"] = min(covered)
                values[f"{key}.{method}.n{noise:g}.height_min"] = min(kept)
    values["mask_min"] = min(v for k, v in values.items() if k.endswith(".mask_min"))
    for method in NARROW_AXIS_METHODS:
        values[f"{method}.height_min"] = min(
            v for k, v in values.items() if k.endswith(".height_min") and f".{method}." in k)
    return values


def _noisy_cylinder_scene(width_px: float, noise: float, shape: str, seed: int,
                          diameter: float = 2.0, apex: float = 15.0):
    """
    One fiber point-sampled from a tip-dilated cylinder, with pixel noise.
    探針で膨張させた円柱から点標本化した繊維 1 本に、画素ノイズを加えたもの。

    The pixel size is chosen so that the fiber's apparent width is `width_px`.
    The fiber runs straight at 20 degrees to the rows, or along an arc of radius
    4 widths; returned with the pixel track of its true axis.
    画素サイズは、繊維の見かけ幅が `width_px` になるように選ぶ。繊維は行に対して
    20 度の直線、または半径 4 幅の円弧に沿い、真の軸の画素トラックと一緒に返す。
    """
    import math
    import numpy as np

    r = diameter / 2.0
    nmpx = 2.0 * math.sqrt((r + apex) ** 2 - apex ** 2) / width_px
    n = int(max(160, 14 * width_px))
    yy, xx = np.mgrid[0:n, 0:n].astype(float) + 0.5
    rng = np.random.default_rng(seed)
    if shape == "line":
        a = math.radians(20.0)
        cx = cy = n / 2.0
        d = np.abs(-(xx - cx) * math.sin(a) + (yy - cy) * math.cos(a))
        t = np.arange(-0.3 * n, 0.3 * n, 0.5)
        px, py = cx + t * math.cos(a), cy + t * math.sin(a)
    else:
        rad = 4.0 * width_px
        cx, cy = n / 2.0, n / 2.0 + rad * 0.3
        d = np.abs(np.hypot(xx - cx, yy - cy) - rad)
        th = np.linspace(-0.6, 0.6, int(2.4 * rad)) - math.pi / 2.0
        px, py = cx + rad * np.cos(th), cy + rad * np.sin(th)
    img = np.maximum(r + np.sqrt(np.maximum((r + apex) ** 2 - (d * nmpx) ** 2, 0.0)) - apex,
                     0.0) + rng.normal(0.0, noise, (n, n))
    px, py = np.floor(px).astype(int), np.floor(py).astype(int)
    keep = np.r_[True, (np.diff(px) != 0) | (np.diff(py) != 0)]
    return img, px[keep].astype(float), py[keep].astype(float)


# Crest heights under pixel noise: apparent widths, noise levels and seeds.
# 画素ノイズのもとでの頂点高さ。見かけ幅、ノイズの大きさ、シード。
CREST_NOISE_WIDTHS_PX = (3.0, 5.0, 8.0, 16.0, 24.0)
CREST_NOISE_NM = (0.0, 0.05, 0.1, 0.2)
CREST_NOISE_SEEDS = (0, 1, 2)


@experiment(
    "crest_noise",
    ["afm_nanofiber_analyzer/centerline.py"],
    "A fiber point-sampled from a cylinder 2 nm in diameter dilated by a 15 nm "
    "spherical apex (_noisy_cylinder_scene), straight at 20 degrees to the rows and "
    "along an arc of radius 4 W, at each apparent width in CREST_NOISE_WIDTHS_PX and "
    "pixel noise in CREST_NOISE_NM (3 seeds); the default centerline is placed on the "
    "pixel track of the true axis. Per shape, width and noise: the median crest height "
    "over the middle 60 % of the fiber minus the true height, averaged over the seeds.",
)
def crest_noise() -> dict:
    import numpy as np
    from afm_nanofiber_analyzer.centerline import place_centerline

    values: dict = {}
    for shape in ("line", "arc"):
        for w in CREST_NOISE_WIDTHS_PX:
            for noise in CREST_NOISE_NM:
                bias = []
                for seed in CREST_NOISE_SEEDS:
                    img, px, py = _noisy_cylinder_scene(w, noise, shape, seed)
                    crest = place_centerline(img, px, py, None).crest
                    m = crest.size
                    bias.append(float(np.median(crest[int(0.2 * m):int(0.8 * m)])) - 2.0)
                values[f"{shape}.W{w:g}.n{noise:g}_nm"] = float(np.mean(bias))
    return values


# Apparent widths under pixel noise: widths, noise levels and seeds.
# 画素ノイズのもとでの見かけ幅。幅、ノイズの大きさ、シード。
WIDTH_NOISE_WIDTHS_PX = (8.0, 16.0, 24.0, 32.0)
WIDTH_NOISE_NM = (0.05, 0.1, 0.15, 0.2, 0.3)
WIDTH_NOISE_SEEDS = (0, 1, 2)


@experiment(
    "width_noise",
    ["afm_nanofiber_analyzer/centerline.py"],
    "The straight fiber of crest_noise (_noisy_cylinder_scene) at each apparent width "
    "in WIDTH_NOISE_WIDTHS_PX and pixel noise in WIDTH_NOISE_NM (3 seeds): the "
    "apparent width place_centerline measures and the share of centerline points "
    "located on their own cross-section, averaged over the seeds.",
)
def width_noise() -> dict:
    import numpy as np
    from afm_nanofiber_analyzer.centerline import place_centerline

    values: dict = {}
    for w in WIDTH_NOISE_WIDTHS_PX:
        for noise in WIDTH_NOISE_NM:
            measured, located = [], []
            for seed in WIDTH_NOISE_SEEDS:
                img, px, py = _noisy_cylinder_scene(w, noise, "line", seed)
                placed = place_centerline(img, px, py, None)
                measured.append(float(placed.width_px))
                located.append(float(np.mean(placed.reliable)))
            values[f"W{w:g}.n{noise:g}.width_px"] = float(np.mean(measured))
            values[f"W{w:g}.n{noise:g}.located_percent"] = 100.0 * float(np.mean(located))
    return values


@experiment(
    "noise_warning",
    ["afm_nanofiber_analyzer/pipeline.py"],
    "pipeline.fiber_snr and pipeline.noise_warnings: the typical fiber height over the "
    "pixel noise of every test input analyzed at the defaults, and, on the straight "
    "fiber of crest_noise (_noisy_cylinder_scene, seed 0) at apparent widths of 8 and "
    "24 px and each pixel noise in WIDTH_NOISE_NM, analyzed through process_file at the "
    "defaults and with tophat at three widths, the ratio read, whether the warning was "
    "raised, the skeleton pixels, the background warnings raised and the median "
    "apparent width.",
)
def noise_warning() -> dict:
    import tempfile
    import numpy as np
    from afm_nanofiber_analyzer.pipeline import ProcParams, build_stages, fiber_snr, process_file
    from afm_nanofiber_analyzer.processed_image import ProcessedImage

    values: dict = {}
    snrs = []
    for name, rel in _all_test_inputs().items():
        stages = build_stages(ProcParams())
        image = ProcessedImage(_raw_scan(rel), name)
        stages.bg_calibrator(image)
        stages.segmenter(image)
        stages.skeletonizer(image)
        height, noise = fiber_snr(image)
        values[f"{name}.snr"] = height / noise
        snrs.append(height / noise)
    values["inputs.snr_range"] = [min(snrs), max(snrs)]
    with tempfile.TemporaryDirectory(dir=str(WORK)) as tmp:
        for w in (8.0, 24.0):
            for noise in WIDTH_NOISE_NM:
                img, _px, _py = _noisy_cylinder_scene(w, noise, "line", 0)
                nmpx = 2.0 * np.sqrt(16.0 ** 2 - 15.0 ** 2) / w
                txt = str(Path(tmp) / f"W{w:g}_n{noise:g}.txt")
                np.savetxt(txt, img, delimiter=",")
                size_um = img.shape[1] * nmpx / 1000.0
                # The defaults, and tophat with the element background_warnings
                # suggests, the setting a wide fiber is analyzed again with.
                # 既定の設定と、太い繊維を解析し直す設定である、background_warnings が
                # 勧める構造要素での tophat。
                settings = {"default": ProcParams(),
                            "tophat": ProcParams(bg_method="tophat",
                                                 tophat_se_size=int(round(3.0 * w)) | 1)}
                for label, params in settings.items():
                    result = process_file(txt, params, scan_size_um=(size_um, size_um),
                                          scan_size_source="manual", output_dir=tmp)
                    key = f"W{w:g}.n{noise:g}.{label}"
                    read = fiber_snr(result.image)
                    values[f"{key}.snr"] = read[0] / read[1] if read else None
                    values[f"{key}.warned"] = int(bool(result.noise_warnings))
                    values[f"{key}.skeleton_px"] = int(
                        (np.asarray(result.image.skeleton_image) > 0).sum())
                    values[f"{key}.background_warnings"] = sorted(
                        {bw.reason for bw in result.background_warnings})
                    summary = getattr(result.image, "apparent_width_summary", None) or {}
                    values[f"{key}.width_px"] = summary.get("median_px")
    return values


@experiment(
    "test_suite_bend",
    ["afm_nanofiber_analyzer/pipeline.py", "afm_nanofiber_analyzer/kink_detector.py", "afm_nanofiber_analyzer/centerline.py"],
    "The bent fiber of tests/conftest.write_synthetic_fiber_txt (two segments meeting "
    "at a 146.5 degree interior angle, a 33.5 degree turn), analyzed as "
    "tests/test_pipeline.test_detects_the_drawn_kink does (tophat, kinkangle_deg 155): "
    "the excess turning the rule reads at the bend.",
)
def test_suite_bend() -> dict:
    import math
    import conftest
    import numpy as np
    from afm_nanofiber_analyzer.pipeline import ProcParams, process_file

    out = cache_dir("test_suite_bend")
    out.mkdir(parents=True, exist_ok=True)
    txt = conftest.write_synthetic_fiber_txt(str(out))
    image = process_file(txt, ProcParams(bg_method="tophat", kinkangle_deg=155.0),
                         output_dir=str(out)).image
    excess = np.asarray(image.all_kink_excess, float)
    if excess.size != 1:
        raise SystemExit(f"expected one kink, found {excess.size}")
    # The fixture draws (30, 30) -> (100, 90) -> (120, 160).
    # フィクスチャは (30, 30) -> (100, 90) -> (120, 160) を描く。
    turn = math.degrees(math.atan2(70, 20)) - math.degrees(math.atan2(60, 70))
    read = math.degrees(float(excess[0]))
    return {"drawn_turn_deg": turn, "read_excess_deg": read, "read_interior_deg": 180.0 - read}


ARC_KINK_TURNS_DEG = (40, 60, 90)
ARC_KINK_RADII_W = (10, 5, 3)
ARC_KINK_ARC_TURN_DEG = 60.0
ARC_KINK_SEEDS = (1, 2, 3, 4)


def _arm_curvature_shares(fiber, aspect: float) -> list:
    """
    Per kink of one fiber: the stored angle and the fiber's own turning between its arms.
    1 本のファイバーのキンクごとに、保存角と両腕の間での繊維自体の回転を返す。

    The fiber's own curvature is read on the flanks the kink rule reads
    (0.75 W to 1.75 W from the bend), and counted only when both flanks curve the
    same way (the smaller of the two rates); multiplied by the distance between
    the arm centres it is the turning the arm angle carries besides the bend's
    own. Positive when it makes the stored angle sharper.
    """
    import math
    import numpy as np
    from afm_nanofiber_analyzer import kink_detector as kd

    x = np.asarray(fiber.xtrack, float)
    y = np.asarray(fiber.ytrack, float) * aspect
    width = float(fiber.width_px)
    profile = kd._heading_profile(x, y, width)
    if profile is None or not len(fiber.kink_indices):
        return []
    orig, s, _length, sm, heading = profile
    c = kd._CORE_WIDTHS * width
    f = kd._FLANK_WIDTHS * width
    gap = kd._ARM_GAP_WIDTHS * width
    arm = kd._ARM_LENGTH_WIDTHS * width
    indices = list(fiber.kink_indices) + list(getattr(fiber, "unjudged_indices", []))
    pos = {int(i): float(s[np.argmin(np.abs(orig - i))]) for i in indices}
    out = []
    for i, stored in zip(fiber.kink_indices, fiber.kink_angles):
        p = pos[int(i)]
        sense = np.sign(np.interp(p + c, sm, heading) - np.interp(p - c, sm, heading))
        before = [q for q in pos.values() if q < p]
        after = [q for q in pos.values() if q > p]
        left_lo = max(sm[0], p - gap - arm, (max(before) + gap) if before else -np.inf)
        right_hi = min(sm[-1], p + gap + arm, (min(after) - gap) if after else np.inf)
        span = 0.5 * ((p + gap) + right_hi) - 0.5 * (left_lo + (p - gap))
        left = sense * (np.interp(p - c, sm, heading)
                        - np.interp(max(sm[0], p - c - f), sm, heading)) / f
        right = sense * (np.interp(min(sm[-1], p + c + f), sm, heading)
                         - np.interp(p + c, sm, heading)) / f
        if left > 0 and right > 0:
            rate = min(left, right)
        elif left < 0 and right < 0:
            rate = max(left, right)
        else:
            rate = 0.0
        out.append((math.degrees(float(stored)), math.degrees(rate * span)))
    return out


@experiment(
    "kink_angle_on_arcs",
    ["afm_nanofiber_analyzer/pipeline.py", "afm_nanofiber_analyzer/kink_detector.py", "afm_nanofiber_analyzer/centerline.py", "afm_nanofiber_analyzer/measure.py"],
    "A corner of known turning (40, 60 and 90 degrees) placed on a fiber that curves at "
    "radius ARC_KINK_RADII_W apparent widths (ARC_KINK_ARC_TURN_DEG degrees on each side "
    "of the corner, then straight), curving the same way as the corner or the opposite "
    "way, and on a straight fiber; the fiber and background of scripts/kink_rule_sweep.py "
    "at a designed width of 8 px, 0.05 nm pixel noise, seeds ARC_KINK_SEEDS, analyzed at "
    "the defaults. The stored angle of the kink nearest the corner (within 1.5 W) minus "
    "the interior angle between the tangents at the corner, per radius and sense; and "
    "2 W / R, the fiber's own turning between arm centres 2 W apart. Per bundled scan "
    "analyzed at the defaults: the fiber's own turning between the arms of each kink "
    "(read on the flanks of the kink rule, counted when both curve the same way).",
)
def kink_angle_on_arcs() -> dict:
    import math
    import numpy as np
    import kink_reference_score as krs
    import kink_rule_sweep as sweep
    import synthetic_fibers as sf
    from afm_nanofiber_analyzer import measure
    from afm_nanofiber_analyzer.pipeline import ProcParams, process_file

    nm_per_px = sweep.APPARENT_WIDTH_NM / 8.0
    shape = sweep._shape_for(nm_per_px)
    step = sf.CENTERLINE_STEP_PX * nm_per_px
    out = cache_dir("kink_angle_on_arcs")
    out.mkdir(parents=True, exist_ok=True)

    def corner_on_arc(turn_deg, radius_w, sense):
        k = 0.0 if radius_w is None else sense / (radius_w * sweep.APPARENT_WIDTH_NM)
        s = np.arange(step, sweep.LENGTH_NM / 2.0 + 1e-9, step)
        arc_nm = (math.inf if radius_w is None
                  else radius_w * sweep.APPARENT_WIDTH_NM * math.radians(ARC_KINK_ARC_TURN_DEG))
        sk = np.minimum(s, arc_nm)
        half = math.radians(turn_deg) / 2.0
        h = sk * k + half
        after = np.cumsum(np.column_stack([np.cos(h), np.sin(h)]) * step, axis=0)
        h = -sk * k - half
        before = -np.cumsum(np.column_stack([np.cos(h), np.sin(h)]) * step, axis=0)
        pts = np.vstack([before[::-1], [[0.0, 0.0]], after])
        pts -= pts.mean(0)
        x, y = sf._place(pts[:, 0], pts[:, 1], shape=shape, nm_per_px=nm_per_px,
                         angle_deg=23.0, center_px=None)
        return sf.Centerline(x, y, np.array([len(s)], np.int64),
                             np.array([180.0 - turn_deg]), "kinked", float("inf"))

    values: dict = {}
    widths = []
    for radius_w in (None,) + ARC_KINK_RADII_W:
        for sense, label in (((1, "straight"),) if radius_w is None
                             else ((1, f"r{radius_w}.same"), (-1, f"r{radius_w}.opposite"))):
            errors, cases = [], 0
            for turn in ARC_KINK_TURNS_DEG:
                for seed in ARC_KINK_SEEDS:
                    cases += 1
                    stem = f"t{turn}_r{radius_w}_s{sense}_seed{seed}"
                    line = corner_on_arc(turn, radius_w, sense)
                    bundle = out / (stem + ".b2z")
                    if not bundle.is_file():
                        # The scan is drawn only to be analyzed: the corner's
                        # position is read from the centerline below.
                        # 画像は解析するためだけに描く。コーナーの位置は下で中心線
                        # から読む。
                        scan = sf.render_scan([line], shape=shape,
                                              nm_per_px=nm_per_px,
                                              fiber_diameter_nm=sweep.FIBER_DIAMETER_NM,
                                              tip_radius_nm=sweep.TIP_RADIUS_NM, noise_nm=0.05,
                                              seed=seed, **sweep.BACKGROUND)
                        txt = sf.write_afm_text(scan, str(out / (stem + ".txt")))
                        bundle = Path(process_file(txt, ProcParams(), scan_size_um=scan.scan_size_um,
                                                   scan_size_source="manual",
                                                   output_dir=str(out)).bundle_path)
                    image = measure.load_tracking_image(str(bundle), nm_per_px, nm_per_px)
                    tx, ty = line.x[line.kink_indices], line.y[line.kink_indices]
                    best = None
                    for fiber in image.fibers_in_image_parallel():
                        widths.append(float(fiber.width_px))
                        x = np.asarray(fiber.xtrack, float) + float(fiber.data[0])
                        y = np.asarray(fiber.ytrack, float) + float(fiber.data[1])
                        for k, angle in zip(fiber.kink_indices, fiber.kink_angles):
                            d = math.hypot(x[k] + 0.5 - tx[0], y[k] + 0.5 - ty[0])
                            if d <= 1.5 * fiber.width_px and (best is None or d < best[0]):
                                best = (d, math.degrees(float(angle)))
                    if best is not None:
                        errors.append(best[1] - (180.0 - turn))
            values[f"{label}.found"] = len(errors)
            values[f"{label}.cases"] = cases
            if errors:
                values[f"{label}.median_error_deg"] = float(np.median(errors))
                values[f"{label}.error_range_deg"] = [float(min(errors)), float(max(errors))]
    width_px = float(np.median(widths))
    values["measured_width_px"] = width_px
    for radius_w in ARC_KINK_RADII_W:
        values[f"r{radius_w}.predicted_deg"] = math.degrees(
            2.0 * width_px * nm_per_px / (radius_w * sweep.APPARENT_WIDTH_NM))

    pooled = []
    for name, rel in krs.SCANS.items():
        _default_bundle(rel)
        bundle = cache_dir("kink_reference_half_max_025w") / (Path(rel).stem + ".b2z")
        # Every distance here is in pixels and widths, so the pixel size is irrelevant.
        image = measure.load_tracking_image(str(bundle), 1.0, 1.0)
        aspect = float(image.pixel_aspect)
        shares = [added for fiber in image.fibers_in_image_parallel()
                  for _stored, added in _arm_curvature_shares(fiber, aspect)]
        pooled += shares
        a = np.abs(shares)
        values[f"{name}.kinks"] = len(shares)
        values[f"{name}.over_10_deg"] = int(np.sum(a > 10.0))
        values[f"{name}.max_abs_deg"] = float(a.max()) if a.size else None
    a = np.abs(pooled)
    values["bundled.kinks"] = len(pooled)
    values["bundled.median_abs_deg"] = float(np.median(a))
    values["bundled.over_5_deg"] = int(np.sum(a > 5.0))
    values["bundled.over_10_deg"] = int(np.sum(a > 10.0))
    values["bundled.max_abs_deg"] = float(a.max())
    return values


@experiment(
    "border_drift",
    ["afm_nanofiber_analyzer/pipeline.py", "afm_nanofiber_analyzer/skeletonizer.py", "afm_nanofiber_analyzer/measure.py"],
    "Per bundled scan, thinned without and with the replicated border: the lateral "
    "distance from each skeleton point to the height crest along the point's normal "
    "(within half the fiber's apparent width), for the last 5 points of tracks that "
    "end within 2 px of the image edge and for points more than 10 px from either end.",
)
def border_drift() -> dict:
    import numpy as np
    import kink_reference_score as krs
    from skimage.morphology import thin
    from afm_nanofiber_analyzer import skeletonizer as sk_mod
    from afm_nanofiber_analyzer.centerline import sample_height
    from afm_nanofiber_analyzer.fiber import skeleton_track
    from afm_nanofiber_analyzer.pipeline import ProcParams

    def offsets(image, fibers):
        cal = np.asarray(image.calibrated_image, float)
        h, w = cal.shape
        end_off, mid_off = [], []
        for f in fibers:
            sx, sy = skeleton_track(f)
            x = np.asarray(sx, float) + float(f.data[0])
            y = np.asarray(sy, float) + float(f.data[1])
            n = x.size
            if n < 25:
                continue
            half = max(0.5 * float(f.width_px), 2.0)
            s = np.arange(-half, half + 1e-9, 0.25)
            for i in range(n):
                a, b = max(0, i - 3), min(n - 1, i + 3)
                tx, ty = x[b] - x[a], y[b] - y[a]
                norm = np.hypot(tx, ty) or 1.0
                nx, ny = -ty / norm, tx / norm
                prof = sample_height(cal, x[i] + nx * s, y[i] + ny * s)
                off = abs(float(s[int(np.argmax(prof))]))
                near_edge_end = [(j, (x[j] <= 2 or y[j] <= 2 or x[j] >= w - 3 or y[j] >= h - 3))
                                 for j in (0, n - 1)]
                if any(e and abs(i - j) < 5 for j, e in near_edge_end):
                    end_off.append(off)
                elif 10 < i < n - 11:
                    mid_off.append(off)
        return end_off, mid_off

    values: dict = {}
    original = sk_mod.thin_ignoring_image_border
    for mode in ("plain", "padded"):
        if mode == "plain":
            sk_mod.thin_ignoring_image_border = lambda img, pad=0: thin(
                np.asarray(img) > 0).astype(np.uint8)
        try:
            ends, mids = [], []
            for name in krs.SCANS:
                cache = str(cache_dir(f"border_drift_{mode}"))
                image, fibers = krs.prepare_scan(name, cache, ProcParams())
                e, m = offsets(image, fibers)
                ends += e
                mids += m
        finally:
            sk_mod.thin_ignoring_image_border = original
        values[f"{mode}.end_points"] = len(ends)
        values[f"{mode}.end_median_px"] = float(np.median(ends)) if ends else None
        values[f"{mode}.middle_median_px"] = float(np.median(mids)) if mids else None
    return values


@experiment(
    "hough_edge_map",
    ["afm_nanofiber_analyzer/pipeline.py", "afm_nanofiber_analyzer/segmenter.py"],
    "Per bundled scan: whether the final binarized mask is identical when the "
    "linearity filter builds each component's edge map from the component alone (the "
    "current code) or, as up to release 1.0.0, from the whole working mask inside the "
    "component's bounding box.",
)
def hough_edge_map() -> dict:
    import inspect
    import textwrap
    import numpy as np
    import kink_reference_score as krs
    from afm_nanofiber_analyzer import segmenter as seg_mod
    from afm_nanofiber_analyzer.pipeline import ProcParams, build_stages
    from afm_nanofiber_analyzer.processed_image import ProcessedImage

    current = seg_mod.Segmenter._remove_nonlinear_objects
    import re
    source = textwrap.dedent(inspect.getsource(current))
    pattern = re.compile(
        r"target = label_image\[(\s*top : top \+ height, left : left \+ width\s*)\] == i")
    assert len(pattern.findall(source)) == 1, "the current edge-map line was not found"
    namespace = dict(vars(seg_mod))
    exec(compile(pattern.sub(r"target = out_binary_image[\1]", source),
                 "<edge map up to 1.0.0>", "exec"), namespace)
    legacy = namespace["_remove_nonlinear_objects"]

    identical = 0
    values: dict = {}
    for name, rel in krs.SCANS.items():
        stages = build_stages(ProcParams())
        image = ProcessedImage(_raw_scan(rel), name)
        stages.bg_calibrator(image)
        stages.segmenter(image)
        now = np.asarray(image.binarized_image, bool)
        seg_mod.Segmenter._remove_nonlinear_objects = legacy
        try:
            stages.segmenter(image)
        finally:
            seg_mod.Segmenter._remove_nonlinear_objects = current
        before = np.asarray(image.binarized_image, bool)
        same = bool((now == before).all())
        identical += int(same)
        values[f"{name}.identical"] = int(same)
    values["scans"] = len(krs.SCANS)
    values["identical"] = identical
    return values


@experiment(
    "tophat_border",
    ["afm_nanofiber_analyzer/bg_calibrator.py"],
    "A 256 x 256 plane rising along X at the steepest slope found on the bundled "
    "scans (0.24 nm/px), opened with the default 25-px ellipse: the largest residual "
    "within 12 px of the uphill edge, opening the raw ramp (before the fix) and the "
    "detrended ramp (the current code).",
)
def tophat_border() -> dict:
    import cv2
    import numpy as np
    from afm_nanofiber_analyzer.pipeline import ProcParams

    slope = 0.24
    size = ProcParams().tophat_se_size | 1
    se = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (size, size))
    n = 256
    xx = np.tile(np.arange(n, dtype=float), (n, 1))
    ramp = slope * xx
    rng = np.random.default_rng(0)
    img = ramp + rng.normal(0.0, 0.05, ramp.shape)
    raw_open = cv2.morphologyEx(img.astype(np.float32), cv2.MORPH_OPEN, se).astype(float)
    trend = np.polyval(np.polyfit(xx.ravel(), img.ravel(), 1), xx)
    det_open = cv2.morphologyEx((img - trend).astype(np.float32), cv2.MORPH_OPEN, se).astype(float) + trend
    band = slice(n - 12, n)
    return {
        "slope_nm_per_px": slope,
        "element_px": size,
        "raw.uphill_band_max_nm": float((img - raw_open)[:, band].max()),
        "detrended.uphill_band_max_nm": float((img - det_open)[:, band].max()),
        "raw.interior_median_nm": float(np.median((img - raw_open)[:, 60:196])),
    }


@experiment(
    "track_ends",
    ["afm_nanofiber_analyzer/pipeline.py", "afm_nanofiber_analyzer/measure.py"],
    "Per bundled scan: the fraction of traced track ends that lie within 3 px of a "
    "branch point of the skeleton.",
)
def track_ends() -> dict:
    import numpy as np
    import kink_reference_score as krs
    from scipy.ndimage import distance_transform_edt
    from afm_nanofiber_analyzer.fiber import skeleton_track
    from afm_nanofiber_analyzer.pipeline import ProcParams

    values: dict = {}
    cache = str(cache_dir("kink_reference_half_max_025w"))
    for name in krs.SCANS:
        image, fibers = krs.prepare_scan(name, cache, ProcParams())
        dist = distance_transform_edt(~(np.asarray(image.bp) > 0))
        near = total = 0
        for f in fibers:
            sx, sy = skeleton_track(f)
            for x, y in ((sx[0], sy[0]), (sx[-1], sy[-1])):
                total += 1
                near += int(dist[int(y) + int(f.data[1]), int(x) + int(f.data[0])] <= 3.0)
        values[f"{name}.ends"] = total
        values[f"{name}.near_branch_percent"] = 100.0 * near / total if total else None
    return values


@experiment(
    "ridge_recovery_bundled",
    ["afm_nanofiber_analyzer/pipeline.py", "afm_nanofiber_analyzer/segmenter.py"],
    "Ridge recovery switched on for each bundled scan at its recorded scan size: the "
    "candidate components outside the thresholded mask whose skeleton reaches "
    "ridge_min_length_nm, how many of them touch that mask (the earlier rule dropped "
    "those), and the longest.",
)
def ridge_recovery_bundled() -> dict:
    import cv2
    import numpy as np
    import kink_reference_score as krs
    from scipy.ndimage import binary_dilation
    from skimage.filters import apply_hysteresis_threshold, frangi, threshold_otsu, threshold_triangle
    from skimage.morphology import thin
    from afm_nanofiber_analyzer.bundle_schema import pixel_size_nm, scan_size_um_from_meta
    from afm_nanofiber_analyzer import blosc2_io
    from afm_nanofiber_analyzer.pipeline import ProcParams
    from afm_nanofiber_analyzer.segmenter import _skeleton_path_length_px

    values: dict = {}
    base = ProcParams()
    for name, rel in krs.SCANS.items():
        data = _default_bundle(rel)
        # The scan size recorded with the bundled test data (instrument header or the
        # dataset's scale table), since the raw text of most scans carries none.
        # 同梱テストデータに記録された走査サイズ（装置ヘッダまたはデータセットの
        # スケール表）。多くの走査の生テキストには走査サイズが無いため。
        recorded = ROOT / (str(Path(rel).with_suffix("")) + ".b2z")
        size = scan_size_um_from_meta(blosc2_io.load_bundle_meta(str(recorded))) \
            if recorded.is_file() else None
        cal = np.asarray(data["calibrated"], float)
        if not size:
            continue
        sx = float(size[0])
        nm_per_px = pixel_size_nm(sx, cal.shape[1])
        # The thresholded mask the recovery runs against: re-run segmentation with
        # recovery off up to the low-height filter (the default bundle's binarized
        # image is exactly that mask closed).
        from afm_nanofiber_analyzer.pipeline import build_stages
        from afm_nanofiber_analyzer.processed_image import ProcessedImage
        seg = build_stages(base).segmenter
        img = ProcessedImage(_raw_scan(rel), name)
        img.calibrated_image = cal
        seg(img)
        mask = seg.no_low_binary_image.astype(bool)
        lo = max(0.6, base.ridge_min_width_nm / nm_per_px)
        hi = max(lo * 1.5, base.ridge_max_width_nm / nm_per_px)
        response = np.nan_to_num(frangi(cal, sigmas=np.geomspace(lo, hi, 5), black_ridges=False))
        high, low = threshold_otsu(response), threshold_triangle(response)
        if not low < high:
            low = high * 0.3
        outside = apply_hysteresis_threshold(response, low, high) & ~mask
        n, labels, boxes, _ = cv2.connectedComponentsWithStats(outside.astype(np.uint8), connectivity=8)
        kept = touching = 0
        longest = 0.0
        grown = binary_dilation(mask)
        for lab in range(1, n):
            comp = labels == lab
            x, y, w, h = boxes[lab, :4]
            length = _skeleton_path_length_px(
                thin(np.pad(labels[y:y + h, x:x + w] == lab, 1))) * nm_per_px
            if length >= base.ridge_min_length_nm:
                kept += 1
                touching += int((comp & grown).any())
                longest = max(longest, length)
        values[f"{name}.scan_um"] = sx
        values[f"{name}.kept"] = kept
        values[f"{name}.touching_mask"] = touching
        values[f"{name}.longest_nm"] = longest
    return values


@experiment(
    "diagonal_ybranch",
    ["afm_nanofiber_analyzer/pipeline.py", "afm_nanofiber_analyzer/imp_tools.py"],
    "On the default skeleton of each test input: the branch points imp_tools.branchedPoints "
    "finds, those only the four rotations of the diagonal Y kernel find, and the number of "
    "8-connected skeleton neighbours of each of the latter.",
)
def diagonal_ybranch() -> dict:
    import numpy as np
    from scipy import ndimage as ndi
    from afm_nanofiber_analyzer import imp_tools

    kernel = np.array([[0, 1, 2], [1, 1, 2], [2, 2, 1]])
    rotations = [imp_tools._to_cv2_hitmiss_kernel(np.rot90(kernel, k=r)) for r in range(4)]
    others = [p for p in imp_tools._BRANCH_PATTERNS
              if not any(p.shape == q.shape and (p == q).all() for q in rotations)]
    assert len(others) == len(imp_tools._BRANCH_PATTERNS) - 4, "the diagonal Y kernel was not found"
    values: dict = {}
    total = only_total = below = 0
    for name, rel in _all_test_inputs().items():
        skel = (np.asarray(_default_bundle(rel)["skeletonized"]) > 0).astype(np.uint8)
        found = imp_tools.branchedPoints(skel).astype(bool)
        only = found & ~imp_tools._hitmiss_union(skel, others).astype(bool)
        degree = ndi.convolve(skel.astype(int), np.ones((3, 3), int), mode="constant") - skel
        values[f"{name}.branch_points"] = int(found.sum())
        values[f"{name}.only_diagonal_y"] = int(only.sum())
        total += int(found.sum())
        only_total += int(only.sum())
        below += int((degree[only] < 3).sum())
    values["all.branch_points"] = total
    values["all.only_diagonal_y"] = only_total
    values["all.only_diagonal_y_below_3_neighbours"] = below
    return values


# The endpoint-free components Skeletonizer.remove_small_and_ring drops on the
# test inputs, by the centre of the bounding box, as judged when the skeleton
# entering the step was rendered over the calibrated height image (2026-11-11).
# The tunicate ring runs along the sections of the fibers that bound one cell of
# the mesh; the higher-plant ring outlines a short, bright, wide object and
# whether it is a fiber could not be told. A different set fails the
# experiment, so a change in which rings are dropped forces a new look.
# Skeletonizer.remove_small_and_ring が試験入力で取り除く端点のない成分（外接矩形の
# 中心で示す）。この段階に入るスケルトンを補正後の高さ画像に重ねて描いて判断したもの
# （2026-11-11）。ホヤの輪は網目の 1 つの目を囲む繊維の区間に沿って走る。高等植物の
# 輪は短く明るく幅の広い物体の輪郭をなぞっており、それが繊維かどうかは判断できなかった。
# 集合が変わると実験は失敗するので、取り除かれる輪が変われば見直しが強制される。
RING_COMPONENTS_INSPECTED = {
    ("tunicate", (619, 957), "fiber sections"),
    ("hplantTOC", (784, 465), "undetermined"),
}


@experiment(
    "ring_components",
    ["afm_nanofiber_analyzer/pipeline.py", "afm_nanofiber_analyzer/skeletonizer.py"],
    "On every test input analyzed at the defaults: the skeleton components entering "
    "Skeletonizer.remove_small_and_ring, those with no endpoint (which the step removes) "
    "and their pixels in total, checked against RING_COMPONENTS_INSPECTED.",
)
def ring_components() -> dict:
    import cv2
    import numpy as np
    from afm_nanofiber_analyzer import imp_tools
    from afm_nanofiber_analyzer.pipeline import ProcParams, build_stages, process_file

    values: dict = {}
    found = set()
    cache = cache_dir("ring_components")
    cache.mkdir(parents=True, exist_ok=True)
    for name, rel in _all_test_inputs().items():
        stages = build_stages(ProcParams())
        process_file(str(ROOT / rel), ProcParams(), stages=stages, output_dir=str(cache))
        skel = np.asarray(stages.skeletonizer._cleaned_skeleton_image).astype(np.uint8)
        n, labels, stats, _ = cv2.connectedComponentsWithStats(skel)
        ends = imp_tools.endPoints(skel)
        rings = sorted(set(range(1, n)) - set(np.unique(labels[ends > 0]).tolist()))
        values[f"{name}.components"] = int(n - 1)
        values[f"{name}.rings"] = len(rings)
        values[f"{name}.ring_pixels"] = int(sum(stats[i][4] for i in rings))
        for i in rings:
            found.add((name, (int(stats[i][0] + stats[i][2] // 2),
                              int(stats[i][1] + stats[i][3] // 2))))
    inspected = {(scan, centre) for scan, centre, _ in RING_COMPONENTS_INSPECTED}
    assert found == inspected, (
        f"rings changed: {sorted(found ^ inspected)}; render them over the height "
        "image and update RING_COMPONENTS_INSPECTED")
    values["all.rings"] = len(found)
    values["all.fiber_sections"] = sum(1 for *_, label in RING_COMPONENTS_INSPECTED
                                       if label == "fiber sections")
    values["all.undetermined"] = sum(1 for *_, label in RING_COMPONENTS_INSPECTED
                                     if label == "undetermined")
    return values


# The fiber a frame margin of 3 to 5 px adds on the Bruker scan, by its anchor
# (`afm_nanofiber_analyzer.fiber_selection.fiber_anchor`), as judged when rendered over the
# calibrated height image (2026-10-13): a 14-pixel fragment between crossings
# that runs along the left border 3-8 px from it rather than out of the scan.
# A different set fails the experiment, so a change in which fibers a margin
# adds forces a new look.
# 余白 3〜5 px で Bruker スキャンに加わる繊維（アンカーで示す）。補正後の高さ画像に
# 重ねて描いて判断したもの（2026-10-13）。交差の間にある 14 画素の断片で、走査範囲の
# 外へ出るのではなく、左端から 3〜8 px のところを端に沿って走る。集合が変わると実験は
# 失敗するので、余白が加える繊維が変われば見直しが強制される。
FRAME_MARGIN_ADDED_INSPECTED = {("NDTOC", (4, 174))}


@experiment(
    "frame_margin",
    ["afm_nanofiber_analyzer/pipeline.py", "afm_nanofiber_analyzer/measure.py"],
    "The frame test of measure.isolated_fiber_flags on the traced fibers of each test "
    "input, with the frame widened to a margin of 0 to 5 px: how many fibers reach it, and "
    "how many verdicts differ from the margin of 0 px the code uses; the fibers a margin "
    "adds are checked against FRAME_MARGIN_ADDED_INSPECTED.",
)
def frame_margin() -> dict:
    import numpy as np
    import kink_reference_score as krs
    from afm_nanofiber_analyzer import measure
    from afm_nanofiber_analyzer.fiber import skeleton_track
    from afm_nanofiber_analyzer.fiber_selection import fiber_anchor
    from afm_nanofiber_analyzer.pipeline import ProcParams

    values: dict = {}
    added = set()
    cache = str(cache_dir("kink_reference_half_max_025w"))
    for name in krs.SCANS:
        image, fibers = krs.prepare_scan(name, cache, ProcParams())
        height, width = measure._image_frame_shape(image)
        base = np.array([measure._reaches_frame(f, (height, width)) for f in fibers])
        values[f"{name}.fibers"] = len(fibers)
        for margin in range(6):
            flags = []
            for f in fibers:
                sx, sy = skeleton_track(f)
                gx, gy = sx + f.data[0], sy + f.data[1]
                flags.append(bool(gx.size) and bool(
                    gx.min() <= margin or gy.min() <= margin
                    or gx.max() >= width - 1 - margin or gy.max() >= height - 1 - margin))
            flags = np.array(flags)
            if margin == 0:
                assert (flags == base).all(), "the margin-0 test differs from _reaches_frame"
            values[f"{name}.margin_{margin}.reaching"] = int(flags.sum())
            values[f"{name}.margin_{margin}.changed"] = int((flags != base).sum())
            added |= {(name, fiber_anchor(fibers[i])) for i in np.flatnonzero(flags & ~base)}
    assert added == FRAME_MARGIN_ADDED_INSPECTED, (
        f"a frame margin adds {sorted(added)}; render them over the height image and "
        "update FRAME_MARGIN_ADDED_INSPECTED")
    values["all.changed_up_to_2"] = sum(
        values[f"{n}.margin_{m}.changed"] for n in krs.SCANS for m in (1, 2))
    values["all.changed_at_5"] = sum(values[f"{n}.margin_5.changed"] for n in krs.SCANS)
    return values


# Straight segments placed at random in a unit square: the counts per scene,
# the median and spread of the log-normal lengths, and the scenes per count.
# 単位正方形に無作為に置いた直線の線分。場面ごとの本数、対数正規の長さの中央値と
# ばらつき、本数ごとの場面の数。
ISOLATION_COUNTS = (20, 60, 150)
ISOLATION_MEDIAN_LENGTH = 0.08
ISOLATION_LOG_SIGMA = 0.6
ISOLATION_SCENES = 200


@experiment(
    "isolation_length_bias",
    [],
    "Straight segments with log-normal lengths (median ISOLATION_MEDIAN_LENGTH, "
    "log-sigma ISOLATION_LOG_SIGMA) placed at uniformly random centres and angles in a "
    "unit square, ISOLATION_SCENES scenes per count in ISOLATION_COUNTS: the median "
    "length of every segment against that of the isolated ones (no crossing with "
    "another segment and wholly inside the square), and the share isolated, per "
    "count.",
)
def isolation_length_bias() -> dict:
    import numpy as np

    rng = np.random.default_rng(0)

    def crosses(p1, p2, q1, q2):
        def side(a, b, c):
            return (b[..., 0] - a[..., 0]) * (c[..., 1] - a[..., 1]) - \
                (b[..., 1] - a[..., 1]) * (c[..., 0] - a[..., 0])
        d1, d2 = side(q1, q2, p1), side(q1, q2, p2)
        d3, d4 = side(p1, p2, q1), side(p1, p2, q2)
        return (d1 * d2 < 0) & (d3 * d4 < 0)

    values: dict = {}
    for count in ISOLATION_COUNTS:
        everything, isolated = [], []
        for _ in range(ISOLATION_SCENES):
            length = ISOLATION_MEDIAN_LENGTH * np.exp(rng.normal(0.0, ISOLATION_LOG_SIGMA, count))
            centre = rng.uniform(0.0, 1.0, (count, 2))
            angle = rng.uniform(0.0, np.pi, count)
            half = 0.5 * length[:, None] * np.column_stack([np.cos(angle), np.sin(angle)])
            a, b = centre - half, centre + half
            inside = ((a >= 0) & (a <= 1) & (b >= 0) & (b <= 1)).all(axis=1)
            hit = crosses(a[:, None], b[:, None], a[None, :], b[None, :])
            np.fill_diagonal(hit, False)
            alone = inside & ~hit.any(axis=1)
            everything.extend(length.tolist())
            isolated.extend(length[alone].tolist())
        values[f"n{count}.all_median"] = float(np.median(everything))
        values[f"n{count}.isolated_median"] = float(np.median(isolated))
        values[f"n{count}.isolated_share_percent"] = 100.0 * len(isolated) / len(everything)
        values[f"n{count}.shorter_percent"] = 100.0 * (
            1.0 - values[f"n{count}.isolated_median"] / values[f"n{count}.all_median"])
    return values


KAPLAN_MEIER_DENSITIES = (20, 60, 150)
KAPLAN_MEIER_RESOLVED = (0.0, 0.9)
KAPLAN_MEIER_SCENES = 200
KAPLAN_MEIER_QUANTILES = (0.25, 0.5, 0.75, 0.9)


@experiment(
    "kaplan_meier_length",
    ["afm_nanofiber_analyzer/measure.py"],
    "Straight segments with log-normal lengths (median ISOLATION_MEDIAN_LENGTH, "
    "log-sigma ISOLATION_LOG_SIGMA) at uniformly random centres and angles over a "
    "region extending 0.6 beyond each side of the unit square, KAPLAN_MEIER_DENSITIES "
    "segments per unit area, KAPLAN_MEIER_SCENES scenes each; every segment is cut at "
    "the square and at each crossing with another segment, except a fraction "
    "KAPLAN_MEIER_RESOLVED of crossings (one decision per pair) that connection "
    "rejoins. Per density and fraction: the quartiles and 90th percentile of the "
    "generating distribution, of the pieces with both ends real (inside, not at a "
    "crossing), and of measure.kaplan_meier_length_weights over every piece with two, "
    "one or no real end; and the median of all pieces.",
)
def kaplan_meier_length() -> dict:
    import math
    import numpy as np
    from afm_nanofiber_analyzer.measure import kaplan_meier_length_weights

    rng = np.random.default_rng(0)
    margin = 0.6
    side = 1.0 + 2.0 * margin

    def crossings(a, b):
        r = b - a
        den = r[:, None, 0] * r[None, :, 1] - r[:, None, 1] * r[None, :, 0]
        qp = a[None, :, :] - a[:, None, :]
        with np.errstate(divide="ignore", invalid="ignore"):
            t = (qp[..., 0] * r[None, :, 1] - qp[..., 1] * r[None, :, 0]) / den
            u = (qp[..., 0] * r[:, None, 1] - qp[..., 1] * r[:, None, 0]) / den
        return np.where((t > 0) & (t < 1) & (u > 0) & (u < 1), t, np.nan)

    def inside(a, b):
        lo, hi = 0.0, 1.0
        d = b - a
        for k in range(2):
            if d[k] == 0.0:
                if not 0.0 <= a[k] <= 1.0:
                    return None
                continue
            t0, t1 = sorted(((0.0 - a[k]) / d[k], (1.0 - a[k]) / d[k]))
            lo, hi = max(lo, t0), min(hi, t1)
        return (lo, hi) if hi > lo else None

    def weighted_quantiles(lengths, weights, total):
        order = np.argsort(lengths)
        cdf = np.cumsum(weights[order]) / total
        return [float(lengths[order][min(np.searchsorted(cdf, q), cdf.size - 1)])
                for q in KAPLAN_MEIER_QUANTILES]

    z = {0.25: -0.6744897501960817, 0.5: 0.0, 0.75: 0.6744897501960817,
         0.9: 1.2815515655446004}
    values: dict = {}
    for q in KAPLAN_MEIER_QUANTILES:
        values[f"true.q{int(q * 100)}"] = ISOLATION_MEDIAN_LENGTH * math.exp(
            ISOLATION_LOG_SIGMA * z[q])
    for density in KAPLAN_MEIER_DENSITIES:
        for resolved in KAPLAN_MEIER_RESOLVED:
            lengths, own = [], []
            for _ in range(KAPLAN_MEIER_SCENES):
                n = rng.poisson(density * side * side)
                length = ISOLATION_MEDIAN_LENGTH * np.exp(rng.normal(0.0, ISOLATION_LOG_SIGMA, n))
                centre = rng.uniform(-margin, 1.0 + margin, (n, 2))
                angle = rng.uniform(0.0, np.pi, n)
                half = 0.5 * length[:, None] * np.column_stack([np.cos(angle), np.sin(angle)])
                a, b = centre - half, centre + half
                t = crossings(a, b)
                np.fill_diagonal(t, np.nan)
                kept = rng.uniform(size=t.shape) >= resolved
                t = np.where(kept & kept.T, t, np.nan)
                for i in range(n):
                    window = inside(a[i], b[i])
                    if window is None:
                        continue
                    t0, t1 = window
                    cuts = np.sort(t[i][np.isfinite(t[i])])
                    bounds = np.concatenate([[t0], cuts[(cuts > t0) & (cuts < t1)], [t1]])
                    last = bounds.size - 2
                    for k in range(bounds.size - 1):
                        lengths.append((bounds[k + 1] - bounds[k]) * length[i])
                        own.append(int(k == 0 and t0 == 0.0) + int(k == last and t1 == 1.0))
            lengths = np.asarray(lengths)
            own = np.asarray(own)
            weights, rest = kaplan_meier_length_weights(lengths, own)
            whole = own == 2
            key = f"d{density}.r{int(resolved * 100)}"
            km = weighted_quantiles(lengths[whole], weights[whole], own.sum() / 2.0)
            isolated = np.quantile(lengths[whole], KAPLAN_MEIER_QUANTILES)
            for q, k_value, i_value in zip(KAPLAN_MEIER_QUANTILES, km, isolated):
                values[f"{key}.km.q{int(q * 100)}"] = k_value
                values[f"{key}.isolated.q{int(q * 100)}"] = float(i_value)
            values[f"{key}.pieces.q50"] = float(np.median(lengths))
            values[f"{key}.whole_percent"] = 100.0 * float(np.mean(whole))
            values[f"{key}.unassigned_percent"] = 100.0 * rest
    for name in ("km", "isolated"):
        errors = [100.0 * (values[f"d{d}.r{int(r * 100)}.{name}.q{int(q * 100)}"]
                           / values[f"true.q{int(q * 100)}"] - 1.0)
                  for d in KAPLAN_MEIER_DENSITIES for r in KAPLAN_MEIER_RESOLVED
                  for q in KAPLAN_MEIER_QUANTILES]
        values[f"{name}.error_range_percent"] = [min(errors), max(errors)]
    return values


# The line boundaries the stripe-noise screening flags on each test input, as
# judged when every input's raw heights and step profile were rendered
# (2026-10-07), with the flagged rows of the higher-plant scan and the largest
# unflagged step (tunicate scan, rows 959-970) examined close up. The two
# flagged boundaries enclose rows displaced by about 5.5 nm across the whole
# width, a feedback glitch; the tunicate step comes from material that shifts
# the median of a steeply tilted raw line, with no band in the heights once a
# plane is removed. A different set fails the experiment.
# 縞ノイズ検査が各テスト入力で検出する走査線境界。全入力の生の高さと段差の推移を
# 描き、高等植物スキャンの検出行と、検出されない最大の段差（tunicate スキャン、
# 959〜970 行）を拡大して判断したもの（2026-10-07）。検出される 2 つの境界は、
# 全幅にわたり約 5.5 nm ずれた行を挟んでおり、フィードバックのグリッチである。
# tunicate の段差は、強く傾いた生の行の中央値を物質がずらすことによるもので、
# 平面を引いた高さに帯は無い。集合が変わると実験は失敗する。
STRIPE_GLITCH_BOUNDARIES_INSPECTED = {
    "hplantTOC": (823, 826), "tunicate": (), "NDTOC": (),
}


@experiment(
    "stripe_threshold",
    ["afm_nanofiber_analyzer/stripe_noise.py", "afm_nanofiber_analyzer/afm_io.py"],
    "stripe_noise.evaluate_scan_lines at the default threshold on the raw heights of each "
    "test input, as GUI01 screens them: the flagged line boundaries (checked against "
    "STRIPE_GLITCH_BOUNDARIES_INSPECTED), the smallest flagged step, and the largest and "
    "99th-percentile step among the boundaries that are not flagged.",
)
def stripe_threshold() -> dict:
    import numpy as np
    from afm_nanofiber_analyzer.afm_io import load_afm_image
    from afm_nanofiber_analyzer.stripe_noise import evaluate_scan_lines

    values: dict = {}
    for name, rel in _all_test_inputs().items():
        quality = evaluate_scan_lines(load_afm_image(str(ROOT / rel)))
        steps = quality.step_nm
        flagged = steps > quality.threshold_nm
        assert tuple(np.flatnonzero(flagged)) == STRIPE_GLITCH_BOUNDARIES_INSPECTED[name], (
            f"{name}: flagged boundaries changed; render them and update "
            "STRIPE_GLITCH_BOUNDARIES_INSPECTED")
        values[f"{name}.flagged"] = int(flagged.sum())
        values[f"{name}.flagged_min_step_nm"] = float(steps[flagged].min()) if flagged.any() else None
        values[f"{name}.unflagged_max_step_nm"] = float(steps[~flagged].max())
        values[f"{name}.unflagged_p99_step_nm"] = float(np.percentile(steps[~flagged], 99))
    values["threshold_nm"] = float(quality.threshold_nm)
    return values


# Probe of the laboratory's cantilever, Olympus OMCL-AC240TS-C3, from the
# manufacturer's specification sheet (Ver.1.2, Nov. 16, 2009): tip radius
# typically 7 nm (range 4-10 nm); tip half angle less than 17.5 degrees both
# along the lever axis and sideways.
# 研究室のカンチレバー Olympus OMCL-AC240TS-C3 の探針。メーカー仕様書
# （Ver.1.2、2009 年 11 月 16 日）による。先端半径は代表値 7 nm（範囲 4〜10 nm）、
# 半頂角はレバー軸方向・横方向ともに 17.5 度未満。
AC240TS_TIP_RADIUS_NM = 7.0
AC240TS_TIP_RADIUS_RANGE_NM = (4.0, 10.0)
AC240TS_HALF_ANGLE_DEG = 17.5

# What counts as a particle candidate on a bundled scan: a connected region of
# the calibrated image above the background median by PARTICLE_SIGMAS robust
# standard deviations (taken away from the binarized fibers), of at least
# PARTICLE_MIN_AREA_PX pixels, not within 2 px of the skeleton, not within
# PARTICLE_BORDER_PX of the image edge and not on a scan line stripe_noise
# flags. A candidate whose minor axis is at least PARTICLE_ROUND_RATIO of its
# major axis is called round. Rendered on all three scans (2026-12-22), the
# round candidates include distinct bright dots several nm high and many faint
# bumps under 1 nm; on the NDTOC scan some small round candidates are short
# fiber pieces, so the split is not reliable for the smallest candidates.
# 同梱スキャン上の粒子候補の定義。補正後画像で、背景の中央値より頑健標準偏差の
# PARTICLE_SIGMAS 倍（二値化した繊維から離れた所で取る）高く、PARTICLE_MIN_AREA_PX
# 画素以上の連結領域のうち、スケルトンから 2 px 以内、画像の縁から
# PARTICLE_BORDER_PX 以内、stripe_noise が不良とする走査線上のいずれにも無いもの。
# 短軸が長軸の PARTICLE_ROUND_RATIO 倍以上なら丸いとする。3 枚を描いて見たところ
# （2026-12-22）、丸い候補には高さ数 nm のはっきりした明るい点と、1 nm 未満の淡い
# 盛り上がりが多数含まれる。NDTOC では小さい丸い候補の一部が短い繊維片であり、
# 最も小さい候補ではこの分け方は信頼できない。
PARTICLE_SIGMAS = 5.0
PARTICLE_MIN_AREA_PX = 3
PARTICLE_BORDER_PX = 3
PARTICLE_ROUND_RATIO = 0.5


@experiment(
    "bundled_scene_stats",
    ["afm_nanofiber_analyzer/pipeline.py", "afm_nanofiber_analyzer/measure.py",
     "afm_nanofiber_analyzer/stripe_noise.py", "afm_nanofiber_analyzer/centerline.py"],
    "Per bundled scan, the quantities a synthetic scan has to match: the pixel size "
    "from the scan size recorded in the testdata bundle (and whether it came from the "
    "input header); the bands of scan lines between line boundaries stripe_noise flags "
    "on the raw heights, with their row count and the offset of their median height "
    "from the five rows on each side; particle candidates (PARTICLE_* constants) split "
    "into round and elongated, with their density, peak height above the background "
    "median and equivalent diameter; the fiber fragments of the default analysis, "
    "unconnected, with their count, density, length and median height, and the density "
    "of branch-point regions; and the median apparent width the default analysis "
    "records in the bundle.",
)
def bundled_scene_stats() -> dict:
    import numpy as np
    from scipy import ndimage as ndi
    from skimage.measure import label, regionprops
    import kink_reference_score as krs
    from afm_nanofiber_analyzer import measure
    from afm_nanofiber_analyzer.blosc2_io import load_bundle_meta
    from afm_nanofiber_analyzer.bundle_schema import APPARENT_WIDTH_KEY, SPATIAL_CALIBRATION_KEY
    from afm_nanofiber_analyzer.stripe_noise import evaluate_scan_lines

    def quantiles(arr, qs=(0.1, 0.5, 0.9)):
        return [float(v) for v in np.quantile(arr, qs)] if len(arr) else None

    values: dict = {}
    for name, rel in krs.SCANS.items():
        recorded = ROOT / Path(rel).with_suffix(".b2z")
        scan_um = measure.read_scan_size_from_bundle(str(recorded))
        source = load_bundle_meta(str(recorded))[SPATIAL_CALIBRATION_KEY]["source"]
        raw = np.asarray(_raw_scan(rel), float)
        data = _default_bundle(rel)
        cal = np.asarray(data["calibrated"], float)
        h, w = cal.shape
        # The calibrated arrays are raw[1:, 1:], as in measure.measure_bundle.
        # 補正後の配列は raw[1:, 1:] であり、measure.measure_bundle と同じ扱い。
        nm_x = scan_um[0] * 1000.0 / (w + 1)
        nm_y = scan_um[1] * 1000.0 / (h + 1)
        area_um2 = (w * nm_x / 1000.0) * (h * nm_y / 1000.0)
        values[f"{name}.scan_um"] = [float(scan_um[0]), float(scan_um[1])]
        values[f"{name}.scan_size_source"] = source
        values[f"{name}.nm_per_px"] = float(nm_x)

        # Glitch bands on the raw heights.
        # 生の高さ上のグリッチ帯。
        quality = evaluate_scan_lines(raw)
        flagged = np.flatnonzero(quality.step_nm > quality.threshold_nm)
        row_med = np.median(raw, axis=1)
        bands = []
        for a, b in zip(flagged[::2], flagged[1::2]):
            rows = np.arange(a + 1, b + 1)
            around = np.r_[np.arange(max(a - 4, 0), a + 1), np.arange(b + 1, min(b + 6, raw.shape[0]))]
            bands.append(dict(rows=int(rows.size),
                              offset_nm=float(np.median(row_med[rows]) - np.median(row_med[around]))))
        values[f"{name}.glitch.flagged_boundaries"] = int(flagged.size)
        values[f"{name}.glitch.bands"] = bands

        # Particle candidates on the calibrated image.
        # 補正後画像上の粒子候補。
        skel = np.asarray(data["skeletonized"]) > 0
        binar = np.asarray(data["binarized"]) > 0
        bad = quality.bad_lines[1:]
        far = ~ndi.binary_dilation(binar, iterations=5)
        med = float(np.median(cal[far]))
        sigma = float(1.4826 * np.median(np.abs(cal[far] - med)))
        lab = label(cal > med + PARTICLE_SIGMAS * sigma)
        touching = set(np.unique(lab[ndi.binary_dilation(skel, iterations=2)]).tolist())
        rnd, elong = [], []
        for rp in regionprops(lab, intensity_image=cal):
            if rp.label in touching or rp.area < PARTICLE_MIN_AREA_PX:
                continue
            r0, c0, r1, c1 = rp.bbox
            if (r0 < PARTICLE_BORDER_PX or c0 < PARTICLE_BORDER_PX
                    or r1 > h - PARTICLE_BORDER_PX or c1 > w - PARTICLE_BORDER_PX or bad[r0:r1].any()):
                continue
            ratio = rp.axis_minor_length / max(rp.axis_major_length, 1e-9)
            rec = (rp.intensity_max - med, rp.equivalent_diameter_area * nm_x, rp.axis_major_length * nm_x)
            (rnd if ratio >= PARTICLE_ROUND_RATIO else elong).append(rec)
        rnd_a = np.array(rnd).reshape(-1, 3)
        elong_a = np.array(elong).reshape(-1, 3)
        values[f"{name}.background_sigma_nm"] = sigma
        values[f"{name}.particles.round"] = len(rnd)
        values[f"{name}.particles.round_per_um2"] = len(rnd) / area_um2
        values[f"{name}.particles.round_peak_nm_q10_50_90"] = quantiles(rnd_a[:, 0])
        values[f"{name}.particles.round_peak_max_nm"] = float(rnd_a[:, 0].max()) if len(rnd) else None
        values[f"{name}.particles.round_eq_diameter_nm_q10_50_90"] = quantiles(rnd_a[:, 1])
        values[f"{name}.particles.elongated"] = len(elong)
        values[f"{name}.particles.elongated_per_um2"] = len(elong) / area_um2
        values[f"{name}.particles.elongated_major_nm_q10_50_90"] = quantiles(elong_a[:, 2])

        # Fiber fragments of the default analysis, not connected.
        # 既定の解析の繊維断片（連結しない）。
        bundle = cache_dir("kink_reference_half_max_025w") / (Path(rel).stem + ".b2z")
        result = measure.measure_bundle(str(bundle), scale_um=float(scan_um[0]),
                                        scale_y_um=float(scan_um[1]))
        lengths = np.array([s.length_nm for s in result.stats])
        heights = np.array([s.height_median_nm for s in result.stats])
        heights = heights[np.isfinite(heights)]
        values[f"{name}.fibers.fragments"] = int(lengths.size)
        values[f"{name}.fibers.fragments_per_um2"] = float(lengths.size / area_um2)
        values[f"{name}.fibers.length_nm_q10_50_90"] = quantiles(lengths)
        values[f"{name}.fibers.total_length_um_per_um2"] = float(lengths.sum() / 1000.0 / area_um2)
        values[f"{name}.fibers.height_nm_q10_50_90"] = quantiles(heights)
        bp_regions = int(label(np.asarray(data["bp"]) > 0).max())
        values[f"{name}.fibers.branch_regions_per_um2"] = float(bp_regions / area_um2)

        # Apparent width the default analysis records.
        # 既定の解析が記録する見かけ幅。
        meta = load_bundle_meta(str(bundle))
        values[f"{name}.width.analysis_px"] = float(meta[APPARENT_WIDTH_KEY]["median_px"])
    return values


# Scene the background of a synthetic scan is matched on: the size of the
# bundled scans, five parallel straight fibers of BG_MATCH_FIBER_LENGTH_PX at
# 23 degrees with the scan's main-table section of
# scripts/ground_truth_benchmark.py, and the roughness amplitudes tried. The correlation length and
# exponent of the roughness are those of scripts/kink_rule_sweep.py, which were
# matched to the bundled specimens there; only the amplitude is matched here.
# 合成走査の背景を合わせる場面。同梱スキャンと同じ大きさの画像に、長さ
# BG_MATCH_FIBER_LENGTH_PX の平行な直線繊維 5 本を 23 度で置く。断面は
# scripts/ground_truth_benchmark.py の主表のそのスキャンの断面とする。試す粗さの振幅も
# ここで決める。粗さの相関長と指数は scripts/kink_rule_sweep.py の値で、そこで
# 同梱試料に合わせたものである。ここで合わせるのは振幅だけである。
BG_MATCH_FIELD_PX = 1024
BG_MATCH_FIBER_LENGTH_PX = 600.0
BG_MATCH_ROUGHNESS_NM = tuple(0.025 * k for k in range(17))


@experiment(
    "synthetic_background_match",
    ["afm_nanofiber_analyzer/pipeline.py", "afm_nanofiber_analyzer/bg_calibrator.py"],
    "For each bundled scan, the background of a synthetic scan of the same size and "
    "pixel size that the default analysis leaves with the same robust spread as the "
    "scan's (read as bundled_scene_stats reads it). Taken from the scan directly: the "
    "white noise (estimated as zoomed_background estimates it), the scan-line offset "
    "(the median row-to-row step as line_steps reads it on the raw heights, divided by "
    "sqrt(2) times 0.6745, the median absolute difference of two normal deviates of unit "
    "spread), the tilt of the least-squares plane and the peak-to-peak of the "
    "quadratic part after it (as bg_stats reads them). Searched: the roughness amplitude "
    "(BG_MATCH_ROUGHNESS_NM), with five straight fibers as thick as the scan's median "
    "skeleton height, of the scan's main-table section in ground_truth_benchmark, under "
    "the AC240TS typical tip. Reported per scan: those settings, the "
    "spread after calibration at every amplitude tried, the smallest amplitude whose "
    "spread reaches the scan's, and the raw row-to-row step of the synthetic scan "
    "there beside the scan's.",
)
def synthetic_background_match() -> dict:
    import numpy as np
    from scipy import ndimage as ndi
    import ground_truth_benchmark as gtb
    import kink_reference_score as krs
    import kink_rule_sweep as sweep
    import synthetic_fibers as sf
    from afm_nanofiber_analyzer import measure
    from afm_nanofiber_analyzer.blosc2_io import load_bundle
    from afm_nanofiber_analyzer.pipeline import ProcParams, process_file

    def spread(cal_img, binar):
        # The robust spread bundled_scene_stats reads away from the fibers.
        # bundled_scene_stats が繊維から離れた所で読む頑健なばらつき。
        far = ~ndi.binary_dilation(binar, iterations=5)
        med = float(np.median(cal_img[far]))
        return float(1.4826 * np.median(np.abs(cal_img[far] - med)))

    def row_step(img):
        # The row-to-row step of line_steps.
        # line_steps の行間段差。
        h, w = img.shape
        yy, xx = np.mgrid[0:h, 0:w].astype(float)
        design = np.column_stack([xx.ravel(), yy.ravel(), np.ones(h * w)])
        coef, *_ = np.linalg.lstsq(design, img.ravel(), rcond=None)
        flat = img - (design @ coef).reshape(h, w)
        top = np.quantile(flat, 0.6, axis=1)
        rows = np.array([np.median(r[r <= t]) for r, t in zip(flat, top)])
        return float(np.median(np.abs(np.diff(rows))))

    out = cache_dir("synthetic_background_match")
    out.mkdir(parents=True, exist_ok=True)
    n = BG_MATCH_FIELD_PX
    values: dict = {}
    for name, rel in krs.SCANS.items():
        scan_um = measure.read_scan_size_from_bundle(str(ROOT / Path(rel).with_suffix(".b2z")))
        raw = np.asarray(_raw_scan(rel), float)
        data = _default_bundle(rel)
        cal = np.asarray(data["calibrated"], float)
        binar = np.asarray(data["binarized"]) > 0
        nm_x = scan_um[0] * 1000.0 / (cal.shape[1] + 1)
        thickness = float(np.median(cal[np.asarray(data["skeletonized"]) > 0]))
        section = gtb.condition_section(name, thickness)
        target = spread(cal, binar)
        # White noise, as zoomed_background estimates it.
        # 白色ノイズ。zoomed_background と同じ推定。
        resid = cal - ndi.gaussian_filter(cal, 1.0)
        far = ~ndi.binary_dilation(binar, iterations=6)
        mad = np.median(np.abs(resid[far] - np.median(resid[far])))
        white = float(1.4826 * mad / np.sqrt(1 - 1 / np.pi + 1 / (4 * np.pi)))
        step = row_step(raw[1:, 1:])
        line_noise = step / (np.sqrt(2.0) * 0.6745)
        # Plane and bowl, as bg_stats reads them; the synthetic tilt rises by
        # tilt_nm * hypot(0.66, 0.34) / (n - 1) per pixel along its gradient.
        # 平面と椀形。bg_stats と同じ読み方。合成の傾きは勾配方向に 1 画素あたり
        # tilt_nm * hypot(0.66, 0.34) / (n - 1) 上がる。
        h, w = raw.shape
        yy, xx = np.mgrid[0:h, 0:w].astype(float)
        design = np.column_stack([xx.ravel(), yy.ravel(), np.ones(h * w)])
        coef, *_ = np.linalg.lstsq(design, raw.ravel(), rcond=None)
        slope = float(np.hypot(coef[0], coef[1]))
        plane_resid = raw - (design @ coef).reshape(h, w)
        xn = xx / (w - 1) * 2 - 1
        yn = yy / (h - 1) * 2 - 1
        terms = np.column_stack([t.ravel() for t in (xn * xn, yn * yn, xn * yn, xn, yn, np.ones_like(xn))])
        qc, *_ = np.linalg.lstsq(terms, plane_resid.ravel(), rcond=None)
        quad = (terms[:, :3] @ qc[:3]).reshape(h, w)
        bowl = float(quad.max() - quad.min()) * (1.0 if qc[0] + qc[1] >= 0 else -1.0)
        tilt = slope * (n - 1) / float(np.hypot(0.66, 0.34))
        values[f"{name}.target_spread_nm"] = target
        values[f"{name}.white_noise_nm"] = white
        values[f"{name}.line_noise_nm"] = float(line_noise)
        values[f"{name}.tilt_nm"] = tilt
        values[f"{name}.bowl_nm"] = bowl
        lines = [sf.straight_centerline(BG_MATCH_FIBER_LENGTH_PX * nm_x, shape=(n, n), nm_per_px=nm_x,
                                        angle_deg=23.0, center_px=(n / 2 + k * 60.0, n / 2 - k * 140.0))
                 for k in (-2, -1, 0, 1, 2)]
        spreads, steps = [], []
        for rough in BG_MATCH_ROUGHNESS_NM:
            tag = f"{name}_{gtb.CONDITIONS[name].section}_rough{rough:.4f}"
            path = out / f"{tag}.b2z"
            txt_path = out / f"{tag}.txt"
            if not path.is_file():
                scan = sf.render_scan(lines, shape=(n, n), nm_per_px=nm_x,
                                      sections=[section] * len(lines),
                                      tip_radius_nm=AC240TS_TIP_RADIUS_NM,
                                      tip_half_angle_deg=AC240TS_HALF_ANGLE_DEG,
                                      noise_nm=white, line_noise_nm=float(line_noise), tilt_nm=tilt,
                                      bowl_nm=bowl, roughness_nm=rough,
                                      roughness_corr_nm=sweep.BACKGROUND["roughness_corr_nm"],
                                      roughness_hurst=sweep.BACKGROUND["roughness_hurst"], seed=0)
                sf.write_afm_text(scan, str(txt_path))
                process_file(str(txt_path), ProcParams(), scan_size_um=scan.scan_size_um,
                             scan_size_source="manual", output_dir=str(out))
            loaded = load_bundle(str(path))
            loaded = loaded[0] if isinstance(loaded, tuple) else loaded
            spreads.append(spread(np.asarray(loaded["calibrated"], float),
                                  np.asarray(loaded["binarized"]) > 0))
            steps.append(row_step(np.loadtxt(txt_path, delimiter=",")[1:, 1:]))
        values[f"{name}.spreads_nm"] = spreads
        chosen = next((i for i, s in enumerate(spreads) if s >= target), None)
        values[f"{name}.roughness_nm"] = None if chosen is None else BG_MATCH_ROUGHNESS_NM[chosen]
        values[f"{name}.spread_reached_nm"] = None if chosen is None else spreads[chosen]
        values[f"{name}.raw_row_step_nm"] = step
        values[f"{name}.synthetic_raw_row_step_nm"] = None if chosen is None else steps[chosen]
    return values


# The ground-truth benchmark of scripts/ground_truth_benchmark.py: the drawn
# fibers whose loss was traced through the binarization steps, by condition,
# main-set seed and index among the scene's fibers. Both lie in the image with
# no fragment on them on the review overlays of the first run (2026-12-22).
# Coverage by thickness is grouped by GT_THICKNESS_BINS_NM (nm).
# scripts/ground_truth_benchmark.py の真値ベンチマーク。二値化の段ごとに失われ方を
# たどった描画繊維を、条件・主表のシード・シーン内の繊維の番号で挙げる。どちらも
# 初回の実行の確認用重ね描きで、画像内にありながら断片が 1 つも載っていなかった
# （2026-12-22）。厚さ別の被覆は GT_THICKNESS_BINS_NM（nm）で区切る。
GT_TRACED_FIBERS = (("hplantTOC", 0, 4), ("NDTOC", 0, 18))
GT_TRACE_RADIUS_PX = 2
GT_THICKNESS_BINS_NM = (0.0, 1.4, 1.6, 1.8, 2.0, 2.4, 3.0, 5.0, 8.0, 11.0)
GT_WORKERS = 6


@experiment(
    "ground_truth_benchmark",
    ["afm_nanofiber_analyzer/pipeline.py", "afm_nanofiber_analyzer/measure.py"],
    "The pre-registered ground-truth benchmark of scripts/ground_truth_benchmark.py: "
    "every scene of its main, sweep and control sets rendered, analyzed with the "
    "default settings and scored against the truth, in GT_WORKERS processes. Reported "
    "per group of scenes (ground_truth_benchmark.summarize): the scene and failure "
    "counts, the covered and on-truth fractions, false fragments per square micrometer, "
    "the fragments' apparent width, the errors of height, apparent width, length (by how "
    "the piece ends) and kink angle, kink recall per angle bin and false kinks per "
    "micrometer. For the main set, the covered fraction of the truth points by fiber "
    "thickness (GT_THICKNESS_BINS_NM). For each fiber of GT_TRACED_FIBERS, its "
    "thickness and, within GT_TRACE_RADIUS_PX of its centerline outside its contact "
    "zones with other fibers, the pixels left after each "
    "binarization step and the largest height the height filter reads.",
)
def ground_truth_benchmark() -> dict:
    import numpy as np
    from scipy import ndimage as ndi
    import ground_truth_benchmark as gtb
    from afm_nanofiber_analyzer.afm_io import load_afm_text
    from afm_nanofiber_analyzer.bundle_schema import pixel_size_nm
    from afm_nanofiber_analyzer.pipeline import ProcParams, build_stages
    from afm_nanofiber_analyzer.processed_image import ProcessedImage

    out = cache_dir("ground_truth_benchmark")
    out.mkdir(parents=True, exist_ok=True)
    sets = gtb.scene_sets()
    for name in sets:
        gtb.run_set(name, out, GT_WORKERS)

    def stat(prefix, x):
        if not x or not x.get("n"):
            return {f"{prefix}.n": 0}
        return {f"{prefix}.n": x["n"], f"{prefix}.median": x["median"],
                f"{prefix}.q25": x["q25"], f"{prefix}.q75": x["q75"]}

    values: dict = {}
    for name, specs in sets.items():
        groups: Dict[str, list] = {}
        for spec in specs:
            groups.setdefault(spec.group, []).append(
                json.loads((out / f"{spec.tag}.json").read_text(encoding="utf-8")))
        for group, scores in groups.items():
            s = gtb.summarize(scores)
            key = f"{name}.{group}"
            values[f"{key}.scenes"] = s["scenes"]
            values[f"{key}.failed"] = len(s["failed"])
            values[f"{key}.covered_fraction"] = s["covered_fraction"]
            values[f"{key}.on_truth_fraction"] = s["on_truth_fraction"]
            values[f"{key}.false_fragments_per_um2.on_particle"] = s["false_fragments_per_um2"]["on_particle"]
            values[f"{key}.false_fragments_per_um2.elsewhere"] = s["false_fragments_per_um2"]["elsewhere"]
            for field in ("fragment_width_px", "height_error_nm", "height_error_rel",
                          "width_error_nm", "kink_angle_error_deg"):
                values.update(stat(f"{key}.{field}", s[field]))
            for ends, x in s["length_error_nm"].items():
                values.update(stat(f"{key}.length_error_nm.{ends}", x))
            for b in s["kink_recall_by_angle"]:
                lo, hi = (int(v) for v in b["range"])
                values[f"{key}.kink_recall.{lo}-{hi}"] = [b["found"], b["assessable"]]
            below = [b for b in s["kink_recall_by_angle"] if b["range"][1] <= 150.0]
            above = [b for b in s["kink_recall_by_angle"] if b["range"][0] >= 150.0]
            values[f"{key}.kink_recall.below_150"] = [sum(b["found"] for b in below),
                                                      sum(b["assessable"] for b in below)]
            values[f"{key}.kink_recall.above_150"] = [sum(b["found"] for b in above),
                                                      sum(b["assessable"] for b in above)]
            values[f"{key}.kink_truth_classes"] = s["kink_truth_classes"]
            values[f"{key}.false_kinks_per_um.kinked"] = s["false_kinks_per_um_kinked"]
            values[f"{key}.false_kinks_per_um.smooth"] = s["false_kinks_per_um_smooth"]
            if name != "main":
                continue
            bins = GT_THICKNESS_BINS_NM
            tot = np.zeros(len(bins) - 1)
            cov = np.zeros(len(bins) - 1)
            for sc in scores:
                for f in sc["fibers"]:
                    if f["height_nm"] is None:
                        continue
                    k = int(np.searchsorted(bins, f["height_nm"])) - 1
                    tot[k] += f["inside"]
                    cov[k] += f["covered"]
            for i in range(len(tot)):
                if tot[i]:
                    values[f"{key}.covered_by_thickness.{bins[i]:g}-{bins[i + 1]:g}"] = float(cov[i] / tot[i])

    for cond, seed, idx in GT_TRACED_FIBERS:
        spec = gtb.SceneSpec(cond, seed)
        scene = gtb.build_scene(spec)
        fiber = scene.fibers[idx]
        img = ProcessedImage(original_AFM=load_afm_text(str(out / f"{spec.tag}.txt")), name=spec.tag)
        stages = build_stages(ProcParams())
        stages.bg_calibrator(img)
        heights = np.asarray(img.calibrated_image)
        seg = stages.segmenter
        seg(img, nm_per_px=pixel_size_nm(scene.nm_per_px * gtb.FIELD_PX / 1000.0, heights.shape[1]),
            pixel_aspect=1.0)
        # Points in a contact zone with another fiber are left out, so the
        # pixels counted are this fiber's own.
        # 別の繊維との接触域にある点は除き、数える画素をこの繊維自身のものにする。
        own = fiber.inside & ~gtb.contact_flags(scene.fibers, scene.nm_per_px)[idx]
        near = np.zeros(heights.shape, bool)
        rows = np.clip(np.rint(fiber.y[own]).astype(int), 0, heights.shape[0] - 1)
        cols = np.clip(np.rint(fiber.x[own]).astype(int), 0, heights.shape[1] - 1)
        near[rows, cols] = True
        near = ndi.binary_dilation(near, iterations=GT_TRACE_RADIUS_PX)
        detection = getattr(img, "detection_image", None)
        detection = heights if detection is None else np.asarray(detection)
        key = f"traced.{spec.tag}.fiber{idx}"
        values[f"{key}.thickness_nm"] = float(np.median(fiber.height_nm[fiber.inside]))
        values[f"{key}.max_height_nm"] = float(detection[near].max())
        values[f"{key}.low_threshold_nm"] = float(seg.low_threshold)
        for step in ("binary_image", "no_small_binary_image", "no_linear_binary_image",
                     "no_connecting_binary_image", "no_low_binary_image", "ridge_recovered_image"):
            values[f"{key}.pixels.{step}"] = int(np.count_nonzero(np.asarray(getattr(seg, step))[near]))
        values[f"{key}.pixels.binarized"] = int(np.count_nonzero(np.asarray(img.binarized_image)[near]))
    return values


# The fiber on the tunicate scan that loses the most reliable points when the
# cross-section width limit is applied to each half instead of the full width,
# by its anchor, as judged when rendered over the calibrated height image with
# its cross-sections (2026-10-07): the lost points are the straight stretch from
# its corner to the right border, a single fiber crossed once, whose sections
# are single-peaked with the crest about 0.15 widths off the middle.
# 断面幅の上限を全幅ではなく各半分に課したときに、tunicate スキャンで信頼できる点を
# 最も多く失う繊維（アンカーで示す）。補正後の高さ画像と断面を描いて判断したもの
# （2026-10-07）。失われる点は角から右端までの直線区間で、1 回交差されるだけの
# 1 本の繊維であり、その断面は単峰で頂点が中央から約 0.15 幅ずれている。
SECTION_MOST_LOST_INSPECTED = ("tunicate", (567, 375))


@experiment(
    "section_width_limit",
    ["afm_nanofiber_analyzer/pipeline.py", "afm_nanofiber_analyzer/measure.py", "afm_nanofiber_analyzer/centerline.py"],
    "The share of centerline points located on their own cross-section (Fiber.line_reliable) "
    "on each test input, with the width limit of centerline._refine applied to the full "
    "width at half maximum, as the code does, and to each half (0.75 widths from the "
    "crest); the fiber of the tunicate scan that loses the most points is checked against "
    "SECTION_MOST_LOST_INSPECTED.",
)
def section_width_limit() -> dict:
    import inspect
    import textwrap
    import numpy as np
    import kink_reference_score as krs
    from afm_nanofiber_analyzer import centerline as cl
    from afm_nanofiber_analyzer.fiber_selection import fiber_anchor
    from afm_nanofiber_analyzer.pipeline import ProcParams

    source = textwrap.dedent(inspect.getsource(cl._refine))
    full = "narrow = (xr - xl) <= _MAX_SECTION_WIDTHS * width"
    assert source.count(full) == 1, "the width limit was not found"
    per_half = ("narrow = ((s[k[r]] - xl) <= 0.5 * _MAX_SECTION_WIDTHS * width) & "
                "((xr - s[k[r]]) <= 0.5 * _MAX_SECTION_WIDTHS * width)")
    namespace = dict(vars(cl))
    exec(compile(source.replace(full, per_half), "<per-half limit>", "exec"), namespace)

    cache = str(cache_dir("kink_reference_half_max_025w"))
    traced = {}
    original = cl._refine
    for mode in ("full", "half"):
        cl._refine = original if mode == "full" else namespace["_refine"]
        try:
            for name in krs.SCANS:
                _image, fibers = krs.prepare_scan(name, cache, ProcParams())
                traced[mode, name] = fibers
        finally:
            cl._refine = original

    values: dict = {}
    for name in krs.SCANS:
        full_rel = [np.asarray(f.line_reliable, bool) for f in traced["full", name]]
        half_rel = [np.asarray(f.line_reliable, bool) for f in traced["half", name]]
        a, b = np.concatenate(full_rel), np.concatenate(half_rel)
        values[f"{name}.points"] = int(a.size)
        values[f"{name}.reliable_full_percent"] = 100.0 * float(a.mean())
        values[f"{name}.reliable_half_percent"] = 100.0 * float(b.mean())
        values[f"{name}.lost"] = int((a & ~b).sum())
        values[f"{name}.gained"] = int((b & ~a).sum())
        if name == SECTION_MOST_LOST_INSPECTED[0]:
            lost = [int((x & ~y).sum()) for x, y in zip(full_rel, half_rel)]
            worst = int(np.argmax(lost))
            assert fiber_anchor(traced["full", name][worst]) == SECTION_MOST_LOST_INSPECTED[1], (
                "the fiber losing the most points changed; render it and update "
                "SECTION_MOST_LOST_INSPECTED")
            values[f"{name}.most_lost.points"] = int(full_rel[worst].size)
            values[f"{name}.most_lost.lost"] = lost[worst]
    return values


@experiment(
    "curvature_noise_floor",
    ["afm_nanofiber_analyzer/centerline.py", "afm_nanofiber_analyzer/measure.py"],
    "A straight synthetic fiber 2 nm high with a Gaussian cross-section 20 nm wide at "
    "half maximum, 1200 nm long at 20 degrees to the rows, imaged at 2, 5 and 10 nm "
    "pixels with Gaussian height noise of 0, 0.05 and 0.15 nm (5 noise draws each, "
    "seeded). The default centerline is placed on the pixel track of the true axis, and "
    "reported is the mean curvature of measure.fiber_mean_curvature (100 nm window) in "
    "rad/um, averaged over the draws, with the smallest and largest draw, and the "
    "apparent width W of the noise-free image at each pixel size.",
)
def curvature_noise_floor() -> dict:
    import math
    from types import SimpleNamespace
    import numpy as np
    from afm_nanofiber_analyzer import centerline as cl
    from afm_nanofiber_analyzer.measure import DEFAULT_CURVATURE_WINDOW_NM, fiber_mean_curvature

    height_nm, fwhm_nm, length_nm, angle = 2.0, 20.0, 1200.0, math.radians(20.0)
    sigma_nm = fwhm_nm / (2.0 * math.sqrt(2.0 * math.log(2.0)))
    values: dict = {}
    for nmpx in (2.0, 5.0, 10.0):
        side = int(math.ceil((length_nm + 200.0) / nmpx))
        gy, gx = np.mgrid[0:side, 0:side].astype(float)
        cx = cy = side / 2.0
        # Distance across and along the axis through the image centre, in nm.
        # 画像中心を通る軸に対する横方向と軸方向の距離（nm）。
        along = ((gx - cx) * math.cos(angle) + (gy - cy) * math.sin(angle)) * nmpx
        across = (-(gx - cx) * math.sin(angle) + (gy - cy) * math.cos(angle)) * nmpx
        ridge = height_nm * np.exp(-across ** 2 / (2.0 * sigma_nm ** 2))
        ridge[np.abs(along) > length_nm / 2.0] = 0.0
        t = np.arange(-length_nm / 2.0 + 50.0, length_nm / 2.0 - 50.0, 0.5 * nmpx) / nmpx
        px = np.round(cx + t * math.cos(angle)).astype(int)
        py = np.round(cy + t * math.sin(angle)).astype(int)
        keep = np.r_[True, (np.diff(px) != 0) | (np.diff(py) != 0)]
        px, py = px[keep].astype(float), py[keep].astype(float)
        for noise in (0.0, 0.05, 0.15):
            draws = []
            for seed in range(5):
                rng = np.random.default_rng(seed)
                img = ridge + noise * rng.standard_normal(ridge.shape)
                res = cl.place_centerline(img, px, py, None)
                if noise == 0.0 and seed == 0:
                    values[f"px{nmpx:g}.width_px"] = float(res.width_px)
                fiber = SimpleNamespace(
                    xtrack=res.x, ytrack=res.y,
                    horizon=cl.polyline_distance(res.x, res.y, nmpx, nmpx))
                draws.append(fiber_mean_curvature(
                    fiber, nmpx, nmpx, window_nm=DEFAULT_CURVATURE_WINDOW_NM))
            key = f"px{nmpx:g}.noise{noise:g}"
            values[f"{key}.mean"] = float(np.mean(draws))
            values[f"{key}.range"] = [float(min(draws)), float(max(draws))]
    return values


CURVATURE_ARC_RADII_NM = (80.0, 150.0, 250.0, 400.0)
CURVATURE_ARC_SEEDS = (0, 1, 2)
CURVATURE_ARC_WINDOWS_NM = (100.0, 50.0, 20.0)


@experiment(
    "curvature_window_arcs",
    ["afm_nanofiber_analyzer/pipeline.py", "afm_nanofiber_analyzer/measure.py",
     "afm_nanofiber_analyzer/centerline.py", "afm_nanofiber_analyzer/imp_tools.py"],
    "Circular arcs of radius CURVATURE_ARC_RADII_NM nm (arc length 1.4 R, at most "
    "700 nm; a cylinder of diameter 3 nm under a 10 nm spherical apex, 0.03 nm pixel "
    "noise, 1 nm tilt) in a 512 x 512 scan of 2 nm pixels, at 17, 57 and 97 degrees "
    "for seeds CURVATURE_ARC_SEEDS, analyzed at the defaults. The curvature of the "
    "longest traced fiber is measure.fiber_mean_curvature on its centerline at each "
    "window of CURVATURE_ARC_WINDOWS_NM, and the mean of measure.fiber_curvature_profile "
    "on its skeleton track (distances by imp_tools.convert_track_to_distance) at a 20 nm "
    "window. Reported per radius: each value averaged over the seeds and divided by the "
    "true curvature 1/R; and over all radii, the largest error of the centerline at "
    "100 and 50 nm in percent, the ratio of the centerline at 20 nm on the 400 nm arc, "
    "and the range of the skeleton-track ratio at 20 nm.",
)
def curvature_window_arcs() -> dict:
    from types import SimpleNamespace
    import numpy as np
    import synthetic_fibers as sf
    from afm_nanofiber_analyzer.fiber import skeleton_track
    from afm_nanofiber_analyzer.imp_tools import convert_track_to_distance
    from afm_nanofiber_analyzer.measure import (
        fiber_curvature_profile, fiber_mean_curvature, measure_bundle,
    )
    from afm_nanofiber_analyzer.pipeline import ProcParams, process_file

    nmpx, shape = 2.0, (512, 512)
    out = cache_dir("curvature_window_arcs")
    out.mkdir(parents=True, exist_ok=True)
    values: dict = {}
    fiber_counts = []
    for radius in CURVATURE_ARC_RADII_NM:
        reads = {key: [] for key in ("w100", "w50", "w20", "skeleton_w20")}
        for seed in CURVATURE_ARC_SEEDS:
            length = min(1.4 * radius, 700.0)
            tag = f"r{radius:g}_s{seed}"
            bundle = out / f"{tag}.b2z"
            if not bundle.is_file():
                line = sf.arc_centerline(length, radius, shape=shape, nm_per_px=nmpx,
                                         angle_deg=17.0 + 40 * seed)
                scan = sf.render_scan([line], shape=shape, nm_per_px=nmpx,
                                      fiber_diameter_nm=3.0, tip_radius_nm=10.0,
                                      noise_nm=0.03, tilt_nm=1.0, seed=seed)
                txt = sf.write_afm_text(scan, str(out / f"{tag}.txt"))
                process_file(txt, ProcParams(), scan_size_um=scan.scan_size_um,
                             scan_size_source="manual", output_dir=str(out))
            result = measure_bundle(str(bundle))
            fiber_counts.append(len(result.fibers))
            fiber = max(result.fibers, key=lambda f: f.length)
            spp = result.image.size_per_pixel
            for window in CURVATURE_ARC_WINDOWS_NM:
                reads[f"w{window:g}"].append(
                    fiber_mean_curvature(fiber, spp, spp, window_nm=window))
            tx, ty = skeleton_track(fiber)
            tx, ty = np.asarray(tx, float), np.asarray(ty, float)
            track = SimpleNamespace(xtrack=tx, ytrack=ty,
                                    horizon=convert_track_to_distance(tx, ty, spp, spp))
            reads["skeleton_w20"].append(
                float(np.mean(fiber_curvature_profile(track, spp, spp, window_nm=20.0))))
        truth = 1000.0 / radius
        for key, read in reads.items():
            values[f"r{radius:g}.{key}_ratio"] = float(np.mean(read)) / truth
    radii = [f"r{radius:g}" for radius in CURVATURE_ARC_RADII_NM]
    for key in ("w100", "w50"):
        values[f"centerline_{key}.max_error_percent"] = max(
            abs(values[f"{r}.{key}_ratio"] - 1.0) * 100.0 for r in radii)
    values["centerline_w20.r400_ratio"] = values["r400.w20_ratio"]
    skeleton = [values[f"{r}.skeleton_w20_ratio"] for r in radii]
    values["skeleton_w20.ratio_range"] = [min(skeleton), max(skeleton)]
    values["fibers_traced_range"] = [min(fiber_counts), max(fiber_counts)]
    return values


ZOOM_FACTORS = (1.0, 1.5, 2.0, 3.0, 4.0)
ZOOM_TILE = 256
ZOOM_TILES_PER_SCAN = 2
ZOOM_MARGIN = 12


def _zoom_tiles(skel, shape, size, count):
    """The `count` non-overlapping `size` tiles holding the most skeleton pixels."""
    h, w = shape
    cand = sorted(((int(skel[r:r + size, c:c + size].sum()), r, c)
                   for r in range(0, h - size + 1, size // 2)
                   for c in range(0, w - size + 1, size // 2)), reverse=True)
    chosen = []
    for n, r, c in cand:
        if n and all(abs(r - r2) >= size or abs(c - c2) >= size for r2, c2 in chosen):
            chosen.append((r, c))
        if len(chosen) == count:
            break
    return chosen


def _zoom_run(img, params):
    """Run all four stages on one synthetic scan and check it."""
    import numpy as np
    from afm_nanofiber_analyzer.pipeline import background_warnings, build_stages
    from afm_nanofiber_analyzer.processed_image import ProcessedImage
    st = build_stages(params)
    im = ProcessedImage(img, "zoom")
    st.bg_calibrator(im)
    st.segmenter(im)
    st.skeletonizer(im)
    st.kink_detector(im)
    cal = np.full(img.shape, np.nan)
    cal[1:, 1:] = np.asarray(im.calibrated_image, float)
    return cal, background_warnings(params, im, st.bg_calibrator)


@experiment(
    "zoomed_background",
    ["afm_nanofiber_analyzer/pipeline.py"],
    "Synthetic zoomed scans built from the bundled scans: the default calibrated "
    "image smoothed by a 1-px Gaussian is the true height and the subtracted "
    "background the background; tiles are upsampled by each zoom factor (same "
    "field, finer pixels), white noise at the scan's own level is added, and "
    "trendfill, spline1d and tophat are run at their defaults through all four "
    "stages. Per run: the median and 10th percentile of calibrated / true height "
    "at the default skeleton, the 95th percentile of the background error, and "
    "whether background_warnings fired; a warned run is analyzed again as the "
    "warning suggests.",
)
def zoomed_background() -> dict:
    import numpy as np
    import kink_reference_score as krs
    from scipy import ndimage as ndi
    from afm_nanofiber_analyzer.pipeline import ProcParams

    def up(a, k, order=3):
        return a if k == 1 else ndi.zoom(a, k, order=order, mode="nearest", grid_mode=True)

    values: dict = {}
    runs = []
    for name, rel in krs.SCANS.items():
        data = _default_bundle(rel)
        cal = np.asarray(data["calibrated"], float)
        raw = _raw_scan(rel)[1:, 1:]
        bg = raw - cal
        binar = np.asarray(data["binarized"]) > 0
        skel = (np.asarray(data["skeletonized"]) > 0) & ~ndi.binary_dilation(
            np.asarray(data["bp"]) > 0, iterations=3)
        resid = cal - ndi.gaussian_filter(cal, 1.0)
        far = ~ndi.binary_dilation(binar, iterations=6)
        mad = np.median(np.abs(resid[far] - np.median(resid[far])))
        # A 1-px Gaussian removes part of white noise from the residual:
        # std(n - g*n) = std(n) * sqrt(1 - 2 g0 + sum g^2), g0 = 1/(2 pi), sum g^2 = 1/(4 pi).
        noise = 1.4826 * mad / np.sqrt(1 - 1 / np.pi + 1 / (4 * np.pi))
        truth = ndi.gaussian_filter(cal, 1.0)
        values[f"{name}.noise_nm"] = float(noise)
        from afm_nanofiber_analyzer.blosc2_io import load_bundle_meta
        from afm_nanofiber_analyzer.bundle_schema import APPARENT_WIDTH_KEY
        meta = load_bundle_meta(str(cache_dir("kink_reference_half_max_025w")
                                    / (Path(rel).stem + ".b2z")))
        values[f"{name}.width_px"] = float(meta[APPARENT_WIDTH_KEY]["median_px"])
        size = min(ZOOM_TILE, *cal.shape)
        for r0, c0 in _zoom_tiles(skel, cal.shape, size, ZOOM_TILES_PER_SCAN):
            sl = (slice(r0, r0 + size), slice(c0, c0 + size))
            t, b = truth[sl], bg[sl]
            pts = skel[sl].copy()
            far_t = far[sl].copy()
            for m in (pts, far_t):
                m[:ZOOM_MARGIN] = m[-ZOOM_MARGIN:] = False
                m[:, :ZOOM_MARGIN] = m[:, -ZOOM_MARGIN:] = False
            rr, cc = np.nonzero(pts & (t > 0.5))
            for k in ZOOM_FACTORS:
                tu, bu = up(t, k), up(b, k)
                kk = tu.shape[0] / t.shape[0]
                far_u = up(far_t.astype(float), k, order=0) > 0.5
                img = tu + bu + np.random.default_rng(
                    int(100 * k) + r0 + c0).normal(0.0, noise, tu.shape)
                coords = [(rr + 0.5) * kk - 0.5, (cc + 0.5) * kk - 0.5]
                true_h = ndi.map_coordinates(tu, coords, order=1)

                def score(params):
                    c, warns = _zoom_run(img, params)
                    kept = ndi.map_coordinates(np.nan_to_num(c), coords, order=1) / true_h
                    err = (c - tu)[far_u]
                    err = err[np.isfinite(err)]
                    return dict(kept=float(np.median(kept)),
                                kept_p10=float(np.percentile(kept, 10)),
                                bg95=float(np.percentile(np.abs(err - np.median(err)), 95)),
                                warns=warns)

                for method in ("trendfill", "spline1d", "tophat"):
                    res = score(ProcParams(bg_method=method))
                    entry = dict(scan=name, k=k, method=method, kept=res["kept"],
                                 kept_p10=res["kept_p10"], bg95=res["bg95"],
                                 warned=bool(res["warns"]),
                                 predicted=any(w.reason not in MEASURED_REASONS
                                               for w in res["warns"]),
                                 measured=any(w.reason in MEASURED_REASONS
                                              for w in res["warns"]))
                    advised = [w for w in res["warns"] if w.suggest_method]
                    entry["reasons"] = [w.reason for w in res["warns"]]
                    if advised:
                        w = advised[0]
                        entry["width_px"] = w.width_px
                        entry["suggest"] = w.suggest_method
                        kw = dict(bg_method=w.suggest_method)
                        if w.suggest_tophat_se_size is not None:
                            kw["tophat_se_size"] = w.suggest_tophat_se_size
                        follow = score(ProcParams(**kw))
                        entry["followed_kept"] = follow["kept"]
                        entry["followed_kept_p10"] = follow["kept_p10"]
                        entry["followed_bg95"] = follow["bg95"]
                        entry["followed_warned"] = bool(follow["warns"])
                    runs.append(entry)
                    print(f"  {name} x{k} {method}: kept {entry['kept']:.2f} "
                          f"warned {entry['warned']} -> {entry.get('suggest')} "
                          f"{entry.get('followed_kept')}", flush=True)

    def rng(xs):
        return [float(min(xs)), float(max(xs))] if xs else None

    for method in ("trendfill", "spline1d", "tophat"):
        for k in ZOOM_FACTORS:
            sel = [r for r in runs if r["method"] == method and r["k"] == k]
            values[f"{method}.x{k:g}.kept_range"] = rng([r["kept"] for r in sel])
            values[f"{method}.x{k:g}.warned"] = sum(r["warned"] for r in sel)
            values[f"{method}.x{k:g}.runs"] = len(sel)
    for k in ZOOM_FACTORS:
        sel = [r for r in runs if r["k"] == k]
        values[f"x{k:g}.runs"] = len(sel)
        values[f"x{k:g}.below_90"] = sum(r["kept"] < 0.9 for r in sel)
        values[f"x{k:g}.below_90_unwarned"] = sum(r["kept"] < 0.9 and not r["warned"] for r in sel)
        values[f"x{k:g}.warned"] = sum(r["warned"] for r in sel)
        values[f"x{k:g}.warned_above_97"] = sum(r["warned"] and r["kept"] >= 0.97 for r in sel)
        fol = [r["followed_kept"] for r in sel if "followed_kept" in r]
        values[f"x{k:g}.followed_kept_range"] = rng(fol)
    quiet = [r for r in runs if not r["warned"]]
    warned = [r for r in runs if r["warned"]]
    values["runs"] = len(runs)
    values["warned"] = len(warned)
    values["unwarned.kept_min"] = min(r["kept"] for r in quiet) if quiet else None
    values["unwarned.kept_p10_min"] = min(r["kept_p10"] for r in quiet) if quiet else None
    values["missed_below_90"] = sum(r["kept"] < 0.9 for r in quiet)
    values["warned.kept_range"] = rng([r["kept"] for r in warned])
    values["warned_above_97"] = sum(r["kept"] >= 0.97 for r in warned)
    # A warning without a suggested setting (no width measured) has nothing to follow.
    # 勧める設定の無い警告（幅を測れなかった）には、従う設定が無い。
    _warning_tally(values, "tally.", [(1.0 - r["kept"], r["predicted"], r["measured"])
                                      for r in runs])
    advised = [r for r in warned if "followed_kept" in r]
    values["warned_without_advice"] = len(warned) - len(advised)
    values["followed.kept_range"] = rng([r["followed_kept"] for r in advised])
    values["followed.bg95_max"] = max((r["followed_bg95"] for r in advised), default=None)
    values["followed.still_warned"] = sum(r["followed_warned"] for r in advised)
    values["unwarned.bg95_max"] = max((r["bg95"] for r in quiet), default=None)
    (WORK / "zoomed_background_runs.json").write_text(
        json.dumps(runs, indent=1), encoding="utf-8")
    return values


# What the components remove_low_component removes at the defaults are, by the
# centre of each component, as judged on 2026-10-28 and 2026-10-29 by rendering
# every one over the calibrated height image (-0.5 to 3 nm): "fibril" were
# judged by the authors to be thin fibrils, most likely peeled from the thicker
# ones during fibrillation; "line" lie along one scan line (a streak on the
# tunicate scan, a piece of the scan-line glitch on the higher-plant scan);
# "unclear" could not be told (the one on the higher-plant scan, at the image
# border, the authors judged probably a fibril, without certainty). The 171
# removed components of the Bruker scan are
# pieces of the network of low strands that covers its background, which the
# authors judged to be mostly peeled fibrils; they are counted, not listed. The
# components kept below 2.6 nm and the one piece that only survives with
# low_threshold off and touches a kept fiber were rendered the same way. A
# different count fails the experiment, so a change in what the filter removes
# forces a new look.
# remove_low_component が既定で消す成分が何であるかを、成分の中心で示す。
# 2026-10-28 と 2026-10-29 に、すべてを補正後の高さ画像（-0.5〜3 nm）に重ねて描いて
# 判断した。"fibril" は、著者が細いフィブリル（解繊の際に太い繊維から剥離した
# ものと考えられる）と判断したもの、"line" は 1 本の走査線に沿うもの（tunicate
# スキャンの横筋、高等植物スキャンの走査線のグリッチの断片）、"unclear" は判断
# できなかったもの（高等植物スキャンの画像の端の 1 個は、著者がおそらくフィブリル
# だが確かではないと判断した）。Bruker スキャンで消える 171 成分は、背景を覆う低い筋の網目の
# 断片で、著者は大部分を剥離したフィブリルと判断した。数だけを数え、列挙はしない。
# 2.6 nm 未満で残る成分と、low_threshold を切ったときだけ残って既定の繊維に接する
# 1 片も同じように描いて見た。数が変わると実験は失敗するので、消えるものが変われば
# 見直しが強制される。
LOW_THRESHOLD_REMOVED_JUDGED = {
    "tunicate": {(179, 528): "line", (290, 528): "line", (586, 514): "fibril",
                 (335, 351): "fibril", (1020, 394): "unclear"},
    "hplantTOC": {(160, 975): "fibril", (838, 797): "fibril", (573, 677): "fibril",
                  (106, 1013): "unclear", (612, 830): "line", (150, 532): "fibril",
                  (231, 663): "fibril"},
}
LOW_THRESHOLD_REMOVED_INSPECTED = {"tunicate": 5, "hplantTOC": 7, "NDTOC": 171}
# The kept components below LOW_THRESHOLD_KEPT_LOW_NM, by centre: "fibril" are
# fibrils (on the tunicate scan a short piece between crossings in the tangle);
# "particle" are pieces of the Bruker scan's low network carrying a bright
# particle, which alone reaches the threshold.
# LOW_THRESHOLD_KEPT_LOW_NM 未満で残る成分（中心で示す）。"fibril" はフィブリル
# （tunicate スキャンでは絡み合いの交差の間の短い片）、"particle" は Bruker
# スキャンの低い網目の断片で、その上の明るい粒子だけがしきい値に届くもの。
LOW_THRESHOLD_KEPT_LOW_JUDGED = {
    "tunicate": {(611, 921): "fibril"},
    "hplantTOC": {(61, 897): "fibril", (801, 82): "fibril", (904, 91): "fibril"},
    "NDTOC": {(994, 28): "particle", (584, 756): "particle", (986, 421): "fibril",
              (290, 29): "fibril", (116, 116): "particle", (371, 599): "fibril",
              (130, 728): "fibril"},
}
LOW_THRESHOLD_KEPT_LOW_INSPECTED = {k: len(v) for k, v in LOW_THRESHOLD_KEPT_LOW_JUDGED.items()}
LOW_THRESHOLD_ATTACHED_INSPECTED = {"NDTOC": [(987, 861)]}
LOW_THRESHOLD_KEPT_LOW_NM = 2.6


@experiment(
    "low_threshold_removal",
    ["afm_nanofiber_analyzer/pipeline.py"],
    "remove_low_component at the default low_threshold on each test input: the components "
    "it tests and removes, the range of the removed components' maximum height, the lowest "
    "maximum among the kept ones and how many kept ones stay below "
    "LOW_THRESHOLD_KEPT_LOW_NM, the removed ones by the visual judgement in "
    "LOW_THRESHOLD_REMOVED_JUDGED; and, with low_threshold switched off, how many skeleton "
    "pixels and branch points inside the default binarized mask change and which pieces "
    "kept only then touch a fiber the default keeps (pieces of 20 px or more).",
)
def low_threshold_removal() -> dict:
    import cv2
    import numpy as np
    from scipy import ndimage as ndi
    from afm_nanofiber_analyzer.blosc2_io import load_bundle
    from afm_nanofiber_analyzer.pipeline import ProcParams, build_stages, process_file

    values: dict = {}
    for name, rel in _all_test_inputs().items():
        runs = {}
        for tag, params in (("default", ProcParams()), ("off", ProcParams(low_threshold=-1e9))):
            out = cache_dir(f"low_threshold_{tag}")
            out.mkdir(parents=True, exist_ok=True)
            stages = build_stages(params)
            result = process_file(str(ROOT / rel), params, stages=stages, output_dir=str(out))
            runs[tag] = (result, stages.segmenter)
        result, seg = runs["default"]
        image = result.image
        heights = getattr(image, "detection_image", None)
        heights = np.asarray(image.calibrated_image if heights is None else heights, float)
        before = np.asarray(seg.no_connecting_binary_image, np.uint8)
        after = np.asarray(seg.no_low_binary_image, bool)
        final = np.asarray(image.binarized_image, bool)
        n, lab, _, _ = cv2.connectedComponentsWithStats(before, 8)
        removed, kept = [], []
        for i in range(1, n):
            comp = lab == i
            ys, xs = np.nonzero(comp)
            entry = (float(heights[comp].max()), int(xs.mean()), int(ys.mean()),
                     bool((comp & final).any()))
            (kept if after[comp].any() else removed).append(entry)
        if len(removed) != LOW_THRESHOLD_REMOVED_INSPECTED[name]:
            raise SystemExit(f"{name}: low_threshold removes {len(removed)} components, "
                             f"{LOW_THRESHOLD_REMOVED_INSPECTED[name]} were inspected; render "
                             "and judge them again")
        kept_low = sum(1 for h, *_ in kept if h < LOW_THRESHOLD_KEPT_LOW_NM)
        if kept_low != LOW_THRESHOLD_KEPT_LOW_INSPECTED[name]:
            raise SystemExit(f"{name}: {kept_low} kept components stay below "
                             f"{LOW_THRESHOLD_KEPT_LOW_NM} nm, "
                             f"{LOW_THRESHOLD_KEPT_LOW_INSPECTED[name]} were inspected")
        final_off = np.asarray(runs["off"][0].image.binarized_image, bool)
        judged = LOW_THRESHOLD_REMOVED_JUDGED.get(name)
        if judged is not None:
            kept_off = {kind: 0 for kind in ("fibril", "line", "unclear")}
            for (x, y), kind in judged.items():
                match = [(cx, cy) for _, cx, cy, _ in removed
                         if abs(cx - x) <= 3 and abs(cy - y) <= 3]
                if not match:
                    raise SystemExit(f"{name}: the removed component at ({x}, {y}) is gone; "
                                     "render and judge again")
                comp = next(lab == i for i in range(1, n)
                            if not after[lab == i].any()
                            and (int(np.nonzero(lab == i)[1].mean()),
                                 int(np.nonzero(lab == i)[0].mean())) == match[0])
                # Whether the analysis keeps it once low_threshold is off.
                # low_threshold を切ったときに残るかどうか。
                kept_off[kind] += int(bool((comp & final_off).any()))
            for kind in ("fibril", "line", "unclear"):
                values[f"{name}.removed.{kind}"] = sum(1 for k in judged.values() if k == kind)
                values[f"{name}.off.kept.{kind}"] = kept_off[kind]
        for (x, y), kind in LOW_THRESHOLD_KEPT_LOW_JUDGED[name].items():
            if not any(abs(cx - x) <= 3 and abs(cy - y) <= 3 and h < LOW_THRESHOLD_KEPT_LOW_NM
                       for h, cx, cy, _ in kept):
                raise SystemExit(f"{name}: the kept component at ({x}, {y}) is gone; "
                                 "render and judge again")
        for kind in ("fibril", "particle"):
            values[f"{name}.kept_below_limit.{kind}"] = sum(
                1 for k in LOW_THRESHOLD_KEPT_LOW_JUDGED[name].values() if k == kind)
        values[f"{name}.tested"] = n - 1
        values[f"{name}.removed"] = len(removed)
        values[f"{name}.removed_max_nm"] = [min(h for h, *_ in removed), max(h for h, *_ in removed)]
        values[f"{name}.removed_restored"] = sum(1 for *_, restored in removed if restored)
        values[f"{name}.kept_lowest_max_nm"] = min(h for h, *_ in kept)
        values[f"{name}.kept_below_limit"] = kept_low

        bundles = {tag: load_bundle(runs[tag][0].bundle_path, ["skeletonized", "bp"])
                   for tag in runs}
        skel = {tag: np.asarray(b["skeletonized"], bool) for tag, b in bundles.items()}
        bp = {tag: np.asarray(b["bp"], bool) for tag, b in bundles.items()}
        values[f"{name}.off.skeleton_px"] = int((skel["default"] & final).sum())
        values[f"{name}.off.skeleton_px_changed"] = int(((skel["default"] ^ skel["off"]) & final).sum())
        values[f"{name}.off.branch_points"] = int((bp["default"] & final).sum())
        values[f"{name}.off.branch_points_changed"] = int(((bp["default"] ^ bp["off"]) & final).sum())
        new = final_off & ~final
        pieces, count = ndi.label(new, structure=np.ones((3, 3)))
        attached = []
        for i in range(1, count + 1):
            piece = pieces == i
            if piece.sum() >= 20 and (ndi.binary_dilation(piece) & final).any():
                ys, xs = np.nonzero(piece)
                attached.append((int(xs.mean()), int(ys.mean())))
        inspected = LOW_THRESHOLD_ATTACHED_INSPECTED.get(name, [])
        if len(attached) != len(inspected) or not all(
                any(abs(x - ax) <= 3 and abs(y - ay) <= 3 for ax, ay in attached)
                for x, y in inspected):
            raise SystemExit(f"{name}: the pieces touching a kept fiber with low_threshold off "
                             f"are {attached}, {inspected} were inspected; render them again")
        values[f"{name}.off.attached"] = len(attached)
    return values


# Synthetic straight fibers for the length floor: the apparent widths aimed at
# (the pixel size is the modelled fiber's apparent width over these), the rod
# lengths in pixels, and the angles and sub-pixel offsets each is drawn at.
# 下限長を調べる合成の直線繊維。狙う見かけ幅（画素サイズはモデル繊維の見かけ幅を
# これで割ったもの）、棒の長さ（画素）、各棒を描く角度と画素未満のずれ。
LENGTH_FLOOR_WIDTHS_PX = (3.0, 4.0, 5.0, 6.5, 8.0, 12.0)
LENGTH_FLOOR_LENGTHS_PX = tuple(range(12, 58, 2))
LENGTH_FLOOR_ANGLES_DEG = tuple(range(0, 91, 10))
LENGTH_FLOOR_OFFSETS_PX = ((0.0, 0.0), (0.37, 0.61), (0.71, 0.23))


@experiment(
    "length_floor_completeness",
    ["afm_nanofiber_analyzer/pipeline.py", "afm_nanofiber_analyzer/measure.py", "afm_nanofiber_analyzer/segmenter.py", "afm_nanofiber_analyzer/skeletonizer.py",
     "afm_nanofiber_analyzer/centerline.py"],
    "Straight synthetic fibers (scripts/kink_rule_sweep.py fiber and background, 0.05 nm "
    "pixel noise) of every length in LENGTH_FLOOR_LENGTHS_PX, drawn at every angle in "
    "LENGTH_FLOOR_ANGLES_DEG and offset in LENGTH_FLOOR_OFFSETS_PX, one scan per apparent "
    "width in LENGTH_FLOOR_WIDTHS_PX and length, analyzed at the defaults. A fiber counts "
    "as kept when a traced centerline lies on its axis over more than half its points. "
    "Reported per width: the median measured apparent width, measure.length_floor_nm in "
    "pixels, the shortest length kept at every angle and offset, the longest length lost "
    "at any, how many fibers at or above the floor were lost, and the longest measured "
    "length of a kept fiber drawn shorter than the floor.",
)
def length_floor_completeness() -> dict:
    import numpy as np
    import kink_rule_sweep as sweep
    import synthetic_fibers as sf
    from afm_nanofiber_analyzer import measure
    from afm_nanofiber_analyzer.pipeline import ProcParams, process_file

    out = cache_dir("length_floor_completeness")
    out.mkdir(parents=True, exist_ok=True)
    values: dict = {"fibers_per_scan": len(LENGTH_FLOOR_ANGLES_DEG) * len(LENGTH_FLOOR_OFFSETS_PX)}
    for target in LENGTH_FLOOR_WIDTHS_PX:
        nmpx = sweep.APPARENT_WIDTH_NM / target
        kept_by_length, widths, floors = {}, [], []
        rows = []
        for length in LENGTH_FLOOR_LENGTHS_PX:
            cell = int(length + 6 * target + 12)
            shape = (cell * len(LENGTH_FLOOR_OFFSETS_PX) + 20,
                     cell * len(LENGTH_FLOOR_ANGLES_DEG) + 20)
            rods, lines = [], []
            for r, (ox, oy) in enumerate(LENGTH_FLOOR_OFFSETS_PX):
                for k, angle in enumerate(LENGTH_FLOOR_ANGLES_DEG):
                    cx, cy = 10 + cell * (k + 0.5) + ox, 10 + cell * (r + 0.5) + oy
                    lines.append(sf.straight_centerline(
                        length * nmpx, shape=shape, nm_per_px=nmpx, angle_deg=float(angle),
                        center_px=(cx, cy)))
                    rods.append((cx, cy, angle))
            tag = f"w{target:g}_l{length}"
            bundle = out / f"{tag}.b2z"
            if not bundle.is_file():
                scan = sf.render_scan(lines, shape=shape, nm_per_px=nmpx,
                                      fiber_diameter_nm=sweep.FIBER_DIAMETER_NM,
                                      tip_radius_nm=sweep.TIP_RADIUS_NM, noise_nm=0.05,
                                      seed=1, **sweep.BACKGROUND)
                txt = sf.write_afm_text(scan, str(out / f"{tag}.txt"))
                process_file(txt, ProcParams(), scan_size_um=scan.scan_size_um,
                             scan_size_source="manual", output_dir=str(out))
            # A scan where nothing was traced records no apparent width and so
            # no floor; the floor of the width is taken from the other scans.
            # 何も追跡されなかった走査は見かけ幅を記録せず下限も持たない。その幅の
            # 下限は他の走査から取る。
            floor_nm = measure.length_floor_nm(str(bundle))
            if floor_nm is not None:
                floors.append(floor_nm / nmpx)
            result = measure.measure_bundle(str(bundle))
            kept = 0
            for cx, cy, angle in rods:
                ux, uy = math.cos(math.radians(angle)), math.sin(math.radians(angle))
                # The axis on the bundle grid: synthetic coordinates less 0.5 for
                # the pixel centre and 1 for the calibrator's [1:, 1:] crop.
                # バンドル格子上の軸。合成座標から画素中心の 0.5 と較正の [1:, 1:] の 1 を引く。
                x0, y0 = cx - 1.5, cy - 1.5
                total = 0.0
                for f, s in zip(result.fibers, result.stats):
                    x = np.asarray(f.xtrack, float) + float(f.data[0]) - x0
                    y = np.asarray(f.ytrack, float) + float(f.data[1]) - y0
                    on = ((np.abs(-x * uy + y * ux) < 3.0)
                          & (np.abs(x * ux + y * uy) < length / 2 + 2 * target))
                    if x.size and on.mean() > 0.5:
                        total += s.length_nm / nmpx
                        widths.append(s.width_nm / nmpx)
                if total > 0:
                    kept += 1
                    rows.append((length, total))
            kept_by_length[length] = kept
        floor = float(np.median(floors))
        n = values["fibers_per_scan"]
        always = [L for L in LENGTH_FLOOR_LENGTHS_PX
                  if all(kept_by_length[m] == n for m in LENGTH_FLOOR_LENGTHS_PX if m >= L)]
        key = f"w{target:g}"
        values[f"{key}.measured_width_px"] = float(np.median(widths))
        values[f"{key}.floor_px"] = floor
        values[f"{key}.shortest_always_kept_px"] = min(always) if always else None
        values[f"{key}.longest_with_loss_px"] = max(
            (L for L in LENGTH_FLOOR_LENGTHS_PX if kept_by_length[L] < n), default=None)
        values[f"{key}.lost_at_or_above_floor"] = sum(
            n - kept_by_length[L] for L in LENGTH_FLOOR_LENGTHS_PX if L >= floor)
        values[f"{key}.longest_measured_below_floor_px"] = max(
            (m for L, m in rows if L < floor), default=None)
    values["lost_at_or_above_floor"] = sum(
        values[f"w{t:g}.lost_at_or_above_floor"] for t in LENGTH_FLOOR_WIDTHS_PX)
    return values


@experiment(
    "weak_bend_noise",
    ["afm_nanofiber_analyzer/pipeline.py", "afm_nanofiber_analyzer/measure.py", "afm_nanofiber_analyzer/kink_detector.py", "afm_nanofiber_analyzer/centerline.py"],
    "The kink-free families of scripts/kink_rule_sweep.py (straight, arc of 60 degrees, "
    "sine) at apparent widths 5, 8 and 16 px, pixel noise 0.05 and 0.15 nm and seeds 1 "
    "and 2, analyzed at the defaults; every traced line is judged again at a threshold "
    "of 1 degree of excess turning, which also lowers the search to 1 degree, and the "
    "excess turning of every kink found is pooled: its 95th and 99th percentiles, and "
    "how many bends per micrometre of contour reach 10, 20 and 30 degrees.",
)
def weak_bend_noise() -> dict:
    import numpy as np
    import kink_rule_sweep as sweep
    import synthetic_fibers as sf
    from afm_nanofiber_analyzer import measure
    from afm_nanofiber_analyzer.kink_detector import KinkDetector
    from afm_nanofiber_analyzer.pipeline import ProcParams, process_file

    out = cache_dir("weak_bend_noise")
    out.mkdir(parents=True, exist_ok=True)
    excess, length_um = [], 0.0
    for w_px in (5.0, 8.0, 16.0):
        nmpx = sweep.APPARENT_WIDTH_NM / w_px
        shape = sweep._shape_for(nmpx)
        for noise in (0.05, 0.15):
            for seed in (1, 2):
                for fam, (lines, _interior) in sweep.families(nmpx, shape).items():
                    if fam.startswith("kink"):
                        continue
                    tag = f"W{w_px:g}_n{noise:.2f}_s{seed}_{fam}"
                    bundle = out / f"{tag}.b2z"
                    if not bundle.is_file():
                        scan = sf.render_scan(lines, shape=shape, nm_per_px=nmpx,
                                              fiber_diameter_nm=sweep.FIBER_DIAMETER_NM,
                                              tip_radius_nm=sweep.TIP_RADIUS_NM,
                                              noise_nm=noise, seed=seed, **sweep.BACKGROUND)
                        txt = sf.write_afm_text(scan, str(out / f"{tag}.txt"))
                        process_file(txt, ProcParams(), scan_size_um=scan.scan_size_um,
                                     scan_size_source="manual", output_dir=str(out))
                    result = measure.measure_bundle(str(bundle))
                    # An interior-angle threshold of 179 degrees is 1 degree of
                    # excess, so every bend down to it is a kink.
                    # 内角しきい値 179 度は超過回転 1 度なので、そこまでの折れはすべて
                    # キンクになる。
                    detector = KinkDetector(
                        threshold_angle_from_decomposed_indices=np.radians(179.0))
                    for f, s in zip(result.fibers, result.stats):
                        x = np.asarray(f.xtrack, float) + float(f.data[0])
                        y = np.asarray(f.ytrack, float) + float(f.data[1])
                        judged = detector.judge_line(x, y, f.width_px)
                        excess += list(np.degrees(judged.kink_excess))
                        length_um += s.length_nm / 1000.0
    excess = np.asarray(excess)
    values = {"bends": int(excess.size), "contour_um": length_um,
              "excess_p95_deg": float(np.percentile(excess, 95)),
              "excess_p99_deg": float(np.percentile(excess, 99))}
    for level in (10, 20, 30):
        values[f"per_um_at_least_{level}"] = float((excess >= level).sum() / length_um)
    return values


@experiment(
    "kink_reference_human",
    ["afm_nanofiber_analyzer/pipeline.py", "afm_nanofiber_analyzer/measure.py", "afm_nanofiber_analyzer/kink_detector.py", "afm_nanofiber_analyzer/centerline.py"],
    "Score the kink rule at the defaults against the kinks two people marked on the "
    "three bundled scans (docs/data/human_kink_marks.csv), by the procedure of "
    "scripts/kink_reference_score.py: against each person's clear marks, and against "
    "the marks both called clear, every other mark then counting as ambiguous. Two "
    "people's marks are the same place when paired one to one, nearest first, within "
    "the scan's median apparent width. A missed mark is sorted by the first test it "
    "passes: no centerline within W, within the end margin of its centerline, within "
    "W of the image edge, within 2 W of a branch point, within 1.5 W of another clear "
    "mark, otherwise elsewhere.",
)
def kink_reference_human() -> dict:
    import numpy as np
    import kink_reference_score as krs
    from afm_nanofiber_analyzer.kink_detector import END_MARGIN_WIDTHS, KinkDetector

    categories = ("no_centerline", "near_end", "near_edge", "near_branch", "near_mark",
                  "elsewhere")

    def category(mark, lines, fibers, bp_xy, shape, clear):
        best = (None, None, math.inf)
        for i, line in enumerate(lines):
            dist = np.hypot(line[:, 0] - mark["x"], line[:, 1] - mark["y"])
            j = int(np.argmin(dist))
            if dist[j] < best[2]:
                best = (i, j, float(dist[j]))
        fi, pi, dist = best
        w = float(fibers[fi].width_px)
        if dist > w:
            return "no_centerline"
        line = lines[fi]
        s = np.concatenate([[0.0], np.cumsum(np.hypot(*np.diff(line, axis=0).T))])
        if min(s[pi], s[-1] - s[pi]) < END_MARGIN_WIDTHS * w:
            return "near_end"
        h, wd = shape
        if min(mark["x"], mark["y"], wd - 1 - mark["x"], h - 1 - mark["y"]) <= w:
            return "near_edge"
        if bp_xy.size and np.min(np.hypot(bp_xy[:, 0] - mark["x"], bp_xy[:, 1] - mark["y"])) <= 2 * w:
            return "near_branch"
        if any(o is not mark and math.hypot(o["x"] - mark["x"], o["y"] - mark["y"]) <= 1.5 * w
               for o in clear):
            return "near_mark"
        return "elsewhere"

    def add(values, prefix, counts):
        for key, n in counts.items():
            values[f"{prefix}.{key}"] = values.get(f"{prefix}.{key}", 0) + n

    human = krs.load_human_reference()
    ai = krs.load_reference()
    cache = str(cache_dir("kink_reference_half_max_025w"))
    values: dict = {}
    for name in krs.SCANS:
        image, fibers = krs.prepare_scan(name, cache, krs.ProcParams())
        kinks, unjudged = krs.detect(fibers, KinkDetector())
        w = float(np.median([f.width_px for f in fibers]))
        lines = [np.column_stack([np.asarray(f.xtrack, float) + float(f.data[0]),
                                  np.asarray(f.ytrack, float) + float(f.data[1])]) for f in fibers]
        bp_xy = np.argwhere(np.asarray(image.bp) > 0)[:, ::-1].astype(float)
        shape = np.asarray(image.calibrated_image).shape
        a, b = human[name]["A"], human[name]["B"]
        values[f"{name}.width_px"] = w
        values[f"{name}.detections"] = len(kinks)
        values["all.detections"] = values.get("all.detections", 0) + len(kinks)

        def rule_against(refs):
            clear = [r for r in refs if r["kind"] == "clear"]
            c = krs.score(refs, kinks, unjudged)
            out = {k: c[k] for k in ("ref", "found", "displaced", "merged", "missed", "false",
                                     "exempt", "unjudged_on_clear")}
            out["ambiguous"] = len(refs) - len(clear)
            cats = [category(r, lines, fibers, bp_xy, shape, clear) for r in c["missed_list"]]
            out.update({f"missed_{k}": cats.count(k) for k in categories})
            return out

        pairs = krs.match_marks(a, b, w)
        both_clear = {(i, j) for i, j, _d in pairs
                      if a[i]["kind"] == "clear" and b[j]["kind"] == "clear"}
        kinds_differ = sum(a[i]["kind"] != b[j]["kind"] for i, j, _d in pairs)
        paired_a = {i for i, _j, _d in pairs}
        paired_b = {j for _i, j, _d in pairs}
        clear_a = [r for r in a if r["kind"] == "clear"]
        clear_b = [r for r in b if r["kind"] == "clear"]
        agreement = dict(
            same_place=len(pairs), both_clear=len(both_clear), kinds_differ=kinds_differ,
            both_ambiguous=len(pairs) - len(both_clear) - kinds_differ,
            only_a=len(a) - len(paired_a), only_b=len(b) - len(paired_b),
            clear_pairs=len(krs.match_marks(clear_a, clear_b, w)),
            clear_a=len(clear_a), clear_b=len(clear_b))
        consensus = [dict(kind="clear" if (i, j) in both_clear else "ambiguous",
                          x=(a[i]["x"] + b[j]["x"]) / 2, y=(a[i]["y"] + b[j]["y"]) / 2)
                     for i, j, _d in pairs]
        consensus += [dict(kind="ambiguous", x=r["x"], y=r["y"])
                      for i, r in enumerate(a) if i not in paired_a]
        consensus += [dict(kind="ambiguous", x=r["x"], y=r["y"])
                      for j, r in enumerate(b) if j not in paired_b]
        ai_clear = [r for r in ai[name] if r["kind"] == "clear"]

        def covered(marks, others):
            return sum(any(math.hypot(m["x"] - o["x"], m["y"] - o["y"]) <= w for o in others)
                       for m in marks)

        ai_counts = dict(clear=len(ai_clear), by_a=covered(ai_clear, clear_a),
                         by_b=covered(ai_clear, clear_b),
                         by_both=covered(ai_clear, [r for r in consensus if r["kind"] == "clear"]))
        for group, counts in (("A", rule_against(a)), ("B", rule_against(b)),
                              ("both", rule_against(consensus)), ("agree", agreement),
                              ("ai", ai_counts)):
            add(values, f"{name}.{group}", counts)
            add(values, f"all.{group}", counts)
    for scope in (*krs.SCANS, "all"):
        agree = lambda key: values[f"{scope}.agree.{key}"]  # noqa: E731
        values[f"{scope}.agree.clear_dice"] = (
            2 * agree("clear_pairs") / (agree("clear_a") + agree("clear_b")))
    return values


def _consensus_marks(a, b, w):
    """
    The marks both people call clear, every other mark of either ambiguous (§4.19).
    2 人とも明瞭とした印と、それ以外のどちらかの印を曖昧としたもの（§4.19）。
    """
    import kink_reference_score as krs
    pairs = krs.match_marks(a, b, w)
    both = {(i, j) for i, j, _d in pairs
            if a[i]["kind"] == "clear" and b[j]["kind"] == "clear"}
    paired_a = {i for i, _j, _d in pairs}
    paired_b = {j for _i, j, _d in pairs}
    out = [dict(kind="clear" if (i, j) in both else "ambiguous",
                x=(a[i]["x"] + b[j]["x"]) / 2, y=(a[i]["y"] + b[j]["y"]) / 2)
           for i, j, _d in pairs]
    out += [dict(kind="ambiguous", x=r["x"], y=r["y"]) for i, r in enumerate(a) if i not in paired_a]
    out += [dict(kind="ambiguous", x=r["x"], y=r["y"]) for j, r in enumerate(b) if j not in paired_b]
    return out


def _polyline_kinks(fibers, decompose_px, angle_deg):
    """
    Judge each fiber's skeleton track by the polyline rule kept for format 1.0 bundles.
    形式 1.0 のバンドルのために残した折れ線規則で、各繊維のスケルトントラックを判定する。
    """
    import numpy as np
    from afm_nanofiber_analyzer.kink_detector import KinkDetector
    detector = KinkDetector(threshold_distance=decompose_px,
                            threshold_angle_from_decomposed_indices=math.radians(angle_deg))
    kinks = []
    for i, fiber in enumerate(fibers):
        x = np.asarray(fiber.skeleton_xtrack, float) + float(fiber.data[0])
        y = np.asarray(fiber.skeleton_ytrack, float) + float(fiber.data[1])
        idx, _angles, _vertices = detector.kinks_and_decomposed_from_track(x, y)
        kinks += [dict(x=float(x[k]), y=float(y[k]), w=float(fiber.width_px), fiber=i)
                  for k in idx]
    return kinks


@experiment(
    "kink_reference_polyline",
    ["afm_nanofiber_analyzer/pipeline.py", "afm_nanofiber_analyzer/measure.py", "afm_nanofiber_analyzer/kink_detector.py", "afm_nanofiber_analyzer/centerline.py"],
    "Score the polyline rule kept for bundles of format 1.0 "
    "(KinkDetector.kinks_and_decomposed_from_track at kink_decompose_px and "
    "kinkangle_deg of the default ProcParams) on the skeleton tracks of the fibers "
    "the default analysis traces on the three bundled scans, against the kinks two "
    "people marked, by the procedure of kink_reference_human: each person's clear "
    "marks, and the marks both called clear.",
)
@reading_each_bundle_once
def kink_reference_polyline() -> dict:
    import numpy as np
    import kink_reference_score as krs
    from afm_nanofiber_analyzer.pipeline import ProcParams

    params = ProcParams()
    human = krs.load_human_reference()
    cache = str(cache_dir("kink_reference_half_max_025w"))
    keys = ("ref", "found", "displaced", "merged", "missed", "false")
    values: dict = {}
    for name in krs.SCANS:
        _image, fibers = krs.prepare_scan(name, cache, params)
        w = float(np.median([f.width_px for f in fibers]))
        kinks = _polyline_kinks(fibers, params.kink_decompose_px, params.kinkangle_deg)
        a, b = human[name]["A"], human[name]["B"]
        for group, refs in (("A", a), ("B", b), ("both", _consensus_marks(a, b, w))):
            counts = krs.score(refs, kinks, [])
            for scope in (name, "all"):
                for k in keys:
                    values[f"{scope}.{group}.{k}"] = values.get(f"{scope}.{group}.{k}", 0) + counts[k]
        for scope in (name, "all"):
            values[f"{scope}.detections"] = values.get(f"{scope}.detections", 0) + len(kinks)
    return values


# Resampling factors of kink_pixel_size: 0.5 averages 2x2 pixels, 2 interpolates.
# kink_pixel_size の倍率。0.5 は 2x2 画素の平均、2 は補間。
PIXEL_SIZE_FACTORS = (0.5, 2.0)


@experiment(
    "kink_pixel_size",
    ["afm_nanofiber_analyzer/pipeline.py", "afm_nanofiber_analyzer/measure.py", "afm_nanofiber_analyzer/kink_detector.py", "afm_nanofiber_analyzer/centerline.py"],
    "The three bundled scans resampled to other pixel sizes over the same field: "
    "factor 0.5 averages each 2x2 block of the raw scan, factor 2 interpolates it "
    "(cubic) and adds white noise at the level of the scan's calibrated background, "
    "estimated as in zoomed_background. Every ProcParams setting counted in pixels "
    "is multiplied by the factor (areas by its square), so the segmentation is "
    "comparable and the difference is the kink rule. The marks two people made are "
    "moved to the resampled grid and the marks both called clear are scored, by the "
    "procedure of kink_reference_human, for the excess-turning rule on the default "
    "centerline and for the polyline rule on the skeleton track, with "
    "kink_decompose_px at its default and multiplied by the factor.",
)
def kink_pixel_size() -> dict:
    import dataclasses
    import numpy as np
    import kink_reference_score as krs
    from scipy import ndimage as ndi
    from afm_nanofiber_analyzer import measure
    from afm_nanofiber_analyzer.blosc2_io import load_bundle
    from afm_nanofiber_analyzer.kink_detector import KinkDetector
    from afm_nanofiber_analyzer.pipeline import ProcParams, process_file

    base = ProcParams()
    lengths = ("tophat_se_size", "mask_dilation", "h_length", "branch_length", "spur_length")
    odd_lengths = ("savgol_window", "wsize_localbin")
    areas = ("min_mask_component_area", "area_min", "min_area", "max_loop_area")

    def scaled(k):
        kw = {f: max(1, int(round(getattr(base, f) * k))) for f in lengths}
        for f in odd_lengths:
            v = max(3, int(round(getattr(base, f) * k)))
            kw[f] = v if v % 2 else v + 1
        kw.update({f: max(1, int(round(getattr(base, f) * k * k))) for f in areas})
        return dataclasses.replace(base, **kw)

    def resample(raw, k, noise, seed):
        if k == 0.5:
            h, w = (raw.shape[0] // 2) * 2, (raw.shape[1] // 2) * 2
            r = raw[:h, :w]
            return 0.25 * (r[0::2, 0::2] + r[1::2, 0::2] + r[0::2, 1::2] + r[1::2, 1::2])
        up = ndi.zoom(raw, k, order=3, mode="nearest", grid_mode=True)
        return up + np.random.default_rng(seed).normal(0.0, noise, up.shape)

    def moved(marks, k):
        # Calibrated (x, y) is raw (x + 1, y + 1); a raw pixel centre i lands
        # at (i + 0.5) k - 0.5 on the resampled grid.
        # 補正後の (x, y) は生データの (x + 1, y + 1)。生データの画素中心 i は
        # 再標本化した格子の (i + 0.5) k - 0.5 に移る。
        return [dict(m, x=(m["x"] + 1.5) * k - 1.5, y=(m["y"] + 1.5) * k - 1.5) for m in marks]

    human = krs.load_human_reference()
    default_cache = str(cache_dir("kink_reference_half_max_025w"))
    keys = ("ref", "found", "displaced", "merged", "missed", "false")
    values: dict = {}
    for name, rel in krs.SCANS.items():
        default_image, default_fibers = krs.prepare_scan(name, default_cache, base)
        stem = Path(rel).stem
        default_bundle = str(Path(default_cache) / (stem + ".b2z"))
        scan_um = measure.read_scan_size_from_bundle(default_bundle)
        data = load_bundle(default_bundle)
        cal = np.asarray(data["calibrated"], float)
        resid = cal - ndi.gaussian_filter(cal, 1.0)
        far = ~ndi.binary_dilation(np.asarray(data["binarized"]) > 0, iterations=6)
        mad = np.median(np.abs(resid[far] - np.median(resid[far])))
        noise = 1.4826 * mad / np.sqrt(1 - 1 / np.pi + 1 / (4 * np.pi))
        raw = np.asarray(_raw_scan(rel), float)
        for k in (1.0, *PIXEL_SIZE_FACTORS):
            if k == 1.0:
                fibers = default_fibers
            else:
                cache = cache_dir("kink_pixel_size_%g" % k)
                cache.mkdir(parents=True, exist_ok=True)
                bundle = cache / (stem + ".b2z")
                if not bundle.is_file():
                    img = resample(raw, k, noise, seed=int(100 * k))
                    src = cache / (stem + ".txt")
                    np.savetxt(src, img, delimiter="\t", fmt="%.5f")
                    size = None if scan_um is None else (
                        scan_um[0] * img.shape[1] / (raw.shape[1] * k),
                        scan_um[1] * img.shape[0] / (raw.shape[0] * k))
                    bundle = Path(process_file(str(src), scaled(k), output_dir=str(cache),
                                               scan_size_um=size).bundle_path)
                image = measure.load_tracking_image(str(bundle), 1.0, 1.0)
                fibers = image.fibers_in_image_parallel()
            w = float(np.median([f.width_px for f in fibers]))
            refs = _consensus_marks(moved(human[name]["A"], k), moved(human[name]["B"], k), w)
            tag = "x%g" % k
            values[f"{tag}.{name}.width_px"] = w
            values[f"{tag}.{name}.fibers"] = len(fibers)
            rules = (("excess", krs.detect(fibers, KinkDetector())),
                     ("polyline", (_polyline_kinks(fibers, base.kink_decompose_px,
                                                   base.kinkangle_deg), [])),
                     ("polyline_scaled", (_polyline_kinks(fibers, base.kink_decompose_px * k,
                                                          base.kinkangle_deg), [])))
            for rule, (kinks, unjudged) in rules:
                counts = krs.score(refs, kinks, unjudged)
                counts["detections"] = len(kinks)
                for key in (*keys, "detections"):
                    full = f"{tag}.{rule}.{key}"
                    values[full] = values.get(full, 0) + counts[key]
    return values


@experiment(
    "kink_neighbour_flanks",
    ["afm_nanofiber_analyzer/pipeline.py", "afm_nanofiber_analyzer/measure.py", "afm_nanofiber_analyzer/kink_detector.py", "afm_nanofiber_analyzer/centerline.py"],
    "At each kink both people called clear on the three bundled scans (the consensus "
    "marks of kink_reference_human), how far each flank turns over its length W in the "
    "window's sense, read at the position of the largest window turning within W/2 of "
    "the mark on the nearest centerline, and whether the rule at the defaults reports a "
    "bend within W of the mark. Marks with no centerline within W, or whose position "
    "lies within the end margin, are counted apart. A flank turns the same way, or the "
    "other way, when it turns by more than 10 degrees in that sense.",
)
def kink_neighbour_flanks() -> dict:
    import numpy as np
    import kink_reference_score as krs
    import afm_nanofiber_analyzer.kink_detector as kd

    level = 10.0
    human = krs.load_human_reference()
    cache = str(cache_dir("kink_reference_half_max_025w"))
    keys = ("both_same", "one_other", "otherwise")
    values: dict = {"marks": 0, "no_centerline": 0, "near_end": 0}
    for key in keys:
        values[key] = 0
        values[f"{key}_found"] = 0
    for scan in krs.SCANS:
        image, fibers = krs.prepare_scan(scan, cache, krs.ProcParams())
        w_med = float(np.median([f.width_px for f in fibers]))
        a, b = human[scan]["A"], human[scan]["B"]
        pairs = krs.match_marks(a, b, w_med)
        clear = [dict(x=(a[i]["x"] + b[j]["x"]) / 2, y=(a[i]["y"] + b[j]["y"]) / 2)
                 for i, j, _d in pairs if a[i]["kind"] == "clear" and b[j]["kind"] == "clear"]
        kinks, _unjudged = krs.detect(fibers, kd.KinkDetector())
        lines = [np.column_stack([np.asarray(f.xtrack, float) + float(f.data[0]),
                                  np.asarray(f.ytrack, float) + float(f.data[1])]) for f in fibers]
        for mark in clear:
            values["marks"] += 1
            best = (None, None, math.inf)
            for k, line in enumerate(lines):
                dist = np.hypot(line[:, 0] - mark["x"], line[:, 1] - mark["y"])
                j = int(np.argmin(dist))
                if dist[j] < best[2]:
                    best = (k, j, float(dist[j]))
            k, j, dist = best
            width = float(fibers[k].width_px)
            if dist > width:
                values["no_centerline"] += 1
                continue
            line = lines[k]
            orig, s_arc, length, sm, heading = kd._heading_profile(line[:, 0], line[:, 1], width)
            c, f = kd._CORE_WIDTHS * width, kd._FLANK_WIDTHS * width
            q0 = float(s_arc[min(int(np.searchsorted(orig, j)), len(s_arc) - 1)])
            margin = kd.END_MARGIN_WIDTHS * width
            if q0 < margin or q0 > length - margin:
                values["near_end"] += 1
                continue
            grid = sm[(np.abs(sm - q0) <= width / 2) & (sm >= c) & (sm <= length - c)]
            core = np.interp(grid + c, sm, heading) - np.interp(grid - c, sm, heading)
            q = float(grid[int(np.argmax(np.abs(core)))])
            sense = np.sign(np.interp(q + c, sm, heading) - np.interp(q - c, sm, heading))
            front = math.degrees(sense * (np.interp(q - c, sm, heading)
                                          - np.interp(max(sm[0], q - c - f), sm, heading)))
            back = math.degrees(sense * (np.interp(min(sm[-1], q + c + f), sm, heading)
                                         - np.interp(q + c, sm, heading)))
            if front > level and back > level:
                key = "both_same"
            elif min(front, back) < -level:
                key = "one_other"
            else:
                key = "otherwise"
            found = any(math.hypot(kk["x"] - mark["x"], kk["y"] - mark["y"]) <= kk["w"]
                        for kk in kinks)
            values[key] += 1
            values[f"{key}_found"] += int(found)
    return values


# ----------------------------------------------------------------------------
# Recording
# ----------------------------------------------------------------------------

def _clean(value):
    import numpy as np
    if isinstance(value, dict):
        return {k: _clean(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_clean(v) for v in value]
    if isinstance(value, (np.integer,)):
        return int(value)
    if isinstance(value, (np.floating,)):
        value = float(value)
    if isinstance(value, float):
        return None if not math.isfinite(value) else round(value, 6)
    return value


def _read() -> dict:
    return (json.loads(MEASUREMENTS.read_text(encoding="utf-8")) if MEASUREMENTS.is_file()
            else {"snapshots": {}, "experiments": {}})


RECORD_COMMENT = (
    "Values the algorithm documents cite with <!--m:experiment.key-->, written by "
    "scripts/measure_docs.py and checked by scripts/check_doc_numbers.py. Each "
    "experiment names the snapshot of the analysis code it ran on and the digest of "
    "the regression goldens at that time; it is stale when what that code computes has "
    "changed and the goldens have moved. Do not edit by hand."
)


def record(names: Sequence[str]) -> None:
    """
    Run the experiments and write each one's values as soon as it finishes.
    実験を実行し、終わるたびにその値を書き込む。

    The file is re-read before every write, so two processes measuring
    different experiments do not overwrite each other's results. Beside its
    values each experiment records the code it ran on, the definitions it
    executed (`traced_run`) and the regression goldens as they are when it
    finishes (`check_doc_numbers.golden_digest`), what
    `check_doc_numbers.stale_experiments` later compares.
    書き込みのたびにファイルを読み直すため、別々の実験を測る 2 つのプロセスが
    互いの結果を上書きしない。各実験は値とともに、実行したコード、実行した定義
    （`traced_run`）、終了時点の回帰テストのゴールデン
    （`check_doc_numbers.golden_digest`）を記録する。
    `check_doc_numbers.stale_experiments` が後で比べるのはこれらである。
    """
    for name in names:
        spec = EXPERIMENTS[name]
        print(f"[measure_docs] {name}: {spec['description']}", flush=True)
        t0 = time.time()
        values, depends = traced_run(spec["func"])
        values = _clean(values)
        snap = snapshot(sorted(set(closure(spec["roots"])) | set(depends or {})))
        snap_id = hashlib.sha256(json.dumps(snap, sort_keys=True).encode()).hexdigest()[:16]
        data = _read()
        data["_comment"] = RECORD_COMMENT
        data["snapshots"][snap_id] = snap
        entry = dict(
            description=spec["description"], snapshot=snap_id, values=values,
            goldens=check_doc_numbers.golden_digest(doc_excerpts.read_worktree))
        if depends is not None:
            entry["depends"] = depends
        data["experiments"][name] = entry
        # A recording whose experiment was deleted describes code that no
        # longer measures it, so it is dropped.
        # 実験を削除した記録は、もうそれを測らないコードを表すため捨てる。
        data["experiments"] = {k: v for k, v in data["experiments"].items()
                               if k in EXPERIMENTS}
        used = {e["snapshot"] for e in data["experiments"].values()}
        data["snapshots"] = {k: v for k, v in data["snapshots"].items() if k in used}
        MEASUREMENTS.write_text(
            json.dumps(data, indent=1, ensure_ascii=False, sort_keys=True) + "\n",
            encoding="utf-8")
        print(f"[measure_docs] {name}: {len(values)} values in {time.time() - t0:.0f} s",
              flush=True)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    parser.add_argument("--only", nargs="*", help="experiments to run (default: all)")
    parser.add_argument("--list", action="store_true", help="list the experiments")
    args = parser.parse_args(argv)
    if args.list:
        for name, spec in EXPERIMENTS.items():
            print(f"{name}: {spec['description']}")
        return 0
    names = args.only or list(EXPERIMENTS)
    unknown = [n for n in names if n not in EXPERIMENTS]
    if unknown:
        parser.error(f"unknown experiment(s): {unknown}")
    WORK.mkdir(parents=True, exist_ok=True)
    print(f"[measure_docs] bundle cache: {_cache_base().relative_to(ROOT).as_posix()}",
          flush=True)
    record(names)
    return 0


if __name__ == "__main__":
    sys.exit(main())
