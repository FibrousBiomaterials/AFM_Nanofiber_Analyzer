# -*- coding: utf-8 -*-
"""
Command-line interface for the AFM nanofiber preprocessing pipeline.
AFM ナノファイバー前処理パイプラインのコマンドラインインターフェース。

Runs the same pipeline as the GUI01 Image Preprocessor (background
calibration, segmentation, skeletonization, kink detection) through
`afm_nanofiber_analyzer.pipeline.process_file`, so CLI and GUI analysis arrays and parameter
sidecars match for the same input and settings. Run-specific provenance
metadata, such as timestamps, differs. This enables scripted batch processing
and reproducible analysis without the GUI.
GUI01 Image Preprocessor と同じパイプライン（背景補正・二値化・細線化・
キンク検出）を `afm_nanofiber_analyzer.pipeline.process_file` 経由で実行するため、同じ入力と設定に
対して CLI と GUI の解析配列・パラメータサイドカーは一致する。タイムスタンプ
など実行固有の来歴情報は異なる。GUI なしでのバッチ処理と再現可能な解析を
可能にする。

Fiber measurement is also exposed through `afm_nanofiber_analyzer.measure`: `measure` shares the
GUI04 analysis and CSV writer, while `heights` shares GUI03's skeleton-height
collection. A complete, unfiltered GUI04 CSV is byte-identical to `measure` for
the same bundle and scale; a filtered GUI04 export intentionally contains only
the retained fiber portions. `profiles` writes the data of GUI04's height
profile plot through the CSV writer of GUI04's profile exports.
ファイバー計測も `afm_nanofiber_analyzer.measure` 経由で提供する。`measure` は GUI04 の解析と CSV
writer を、`heights` は GUI03 のスケルトン高さ収集を共有する。GUI04 の全件・
フィルターなし CSV は同じバンドルとスケールに対する `measure` とバイト単位で
一致するが、フィルター後の GUI04 出力は残ったファイバー部分だけを含む。
`profiles` は GUI04 の高さプロファイル図のデータを、GUI04 のプロファイル出力と
同じ CSV writer で書き出す。

Usage examples
--------------
    python cli.py process data/*.txt
    python cli.py process scan.txt --params my_param.json --output-dir out/
    python cli.py process scan.gwy --channel Topography
    python cli.py show-params > default_param.json
    python cli.py measure out/*.b2z --scale-um 2.0
    python cli.py heights out/ --output heights.csv
    python cli.py profiles out/ --curated --output profiles.csv
    python cli.py validate out/*.b2z
    python cli.py convert raw_data/

``convert`` turns vendor files this software cannot read into ``.gwy`` files
through Gwyddion's file modules (`afm_nanofiber_analyzer.gwy_convert`, the same code GUI00 runs);
it needs the optional ``convert`` dependency.
``convert`` は、本ソフトが読めない各社のファイルを Gwyddion のファイル
モジュールで ``.gwy`` へ変換する（GUI00 と同じ `afm_nanofiber_analyzer.gwy_convert` を使う）。
任意依存の ``convert`` が必要。

Output messages are fixed English strings; this interface is intended for
scripting and JOSS-reviewer use, so it does not load gettext catalogs.
出力メッセージは固定の英語文字列とする。本インターフェースはスクリプト用
および JOSS レビュー用であり、gettext カタログは読み込まない。
"""

# ===== Standard library =====
import argparse
import csv
import glob
import json
import os
import sys

# ===== Numerical / scientific libraries =====
import numpy as np

# Register the project root before importing local packages, mirroring
# Main.py, so `python cli.py` works regardless of the caller's directory.
# Main.py と同様、ローカルパッケージの import 前にプロジェクトルートを登録し、
# どのディレクトリから `python cli.py` を呼んでも動作するようにする。
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

# ===== Project libraries =====
from afm_nanofiber_analyzer.bg_quality import evaluate_background
from afm_nanofiber_analyzer.blosc2_io import BUNDLE_EXT, load_bundle, load_bundle_meta
from afm_nanofiber_analyzer.bundle_schema import (
    REQUIRED_BUNDLE_KEYS,
    scan_size_um_from_meta,
    validate_bundle,
)
from afm_nanofiber_analyzer.centerline import CENTERLINE_METHODS, SKELETON_TRACK
from afm_nanofiber_analyzer import gwy_convert
from afm_nanofiber_analyzer.measure import (
    PROFILE_CSV_COLUMNS,
    collect_measure_results,
    measure_bundle,
    read_centerline_from_bundle,
    skeleton_height_values,
    write_fiber_csv,
    write_heights_csv,
    write_profiles_csv,
)
from afm_nanofiber_analyzer.pipeline import (
    BACKGROUND_CHECKED_MAX_WIDTH_PX,
    MIN_FIBER_SNR,
    MIN_FLANK_STEP_RATIO,
    ProcParams,
    build_stages,
    existing_min_set,
    merge_params_dict,
    process_file,
    row_range_suffix,
    validate_params,
)


def _expand_inputs(patterns: list) -> list:
    """
    Expand glob patterns and deduplicate input paths in stable order.
    glob パターンを展開し、入力パスを順序を保って重複排除する。

    Windows shells do not expand wildcards, so the CLI expands them itself.
    Windows のシェルはワイルドカードを展開しないため、CLI 側で展開する。
    """
    seen = {}
    for pattern in patterns:
        matches = glob.glob(pattern)
        for m in (matches if matches else [pattern]):
            seen[os.path.abspath(m)] = None
    return list(seen)


def _load_params(path: str, strict: bool = False) -> ProcParams:
    """
    Load analysis parameters from a JSON file, reporting reconciled keys.
    JSON ファイルから解析パラメータを読み込み、整合処理したキーを報告する。

    Missing keys are filled from `ProcParams` defaults and unknown keys are
    ignored, matching the GUI startup-settings behavior. With `strict`,
    unknown keys raise instead, because a typoed key would otherwise silently
    fall back to the default value and change the analysis without notice.
    欠損キーは `ProcParams` の既定値で補完し、未知キーは無視する。GUI の
    起動時設定と同じ挙動である。`strict` 指定時は未知キーを例外にする。
    typo したキーが黙って既定値へフォールバックし、気づかないまま解析条件が
    変わることを防ぐためである。

    Raises
    ------
    ValueError
        If `strict` is true and the file contains keys unknown to
        `ProcParams`.
    """
    with open(path, "r", encoding="utf-8") as f:
        d = json.load(f)
    params, missing, obsolete = merge_params_dict(d)
    if strict and obsolete:
        raise ValueError(
            "unknown parameter keys (use show-params for the valid set): "
            + ", ".join(obsolete)
        )
    if missing:
        print(f"[params] missing keys filled from defaults: {', '.join(missing)}")
    if obsolete:
        print(f"[params] unknown keys ignored: {', '.join(obsolete)}")
    return params


def _background_warning_text(warning) -> str:
    """
    One line for a `afm_nanofiber_analyzer.pipeline.BackgroundWarning`, with what to rerun with.
    `afm_nanofiber_analyzer.pipeline.BackgroundWarning` 1 件を、解析し直す設定とともに 1 行にする。
    """
    if warning.suggest_method == "tophat":
        advice = (f'rerun with "bg_method": "tophat", "tophat_se_size": '
                  f"{warning.suggest_tophat_se_size} in the --params file "
                  f"(tophat removes less of the height steps between scan lines than "
                  f"trendfill, so horizontal stripes may remain)")
    elif warning.suggest_method:
        advice = (f'rerun with "bg_method": "{warning.suggest_method}" '
                  f"in the --params file")
    else:
        advice = "check on the calibrated image that the fibers are still there"
    if warning.reason == "width_unmeasured":
        return ("warning: no apparent width could be measured for most fibers, so the "
                "background could not be checked; a calibration that removed the fibers "
                f"also leaves this; {advice}")
    if warning.reason == "relief_absorbed":
        why = (f"{warning.absorbed_fraction:.0%} of the fibers' relief was subtracted as "
               f"background standing above the background beside them")
        return f"warning: {why}; fiber heights read low; {advice}"
    if warning.reason == "element_small":
        why = (f"tophat_se_size is small for the fibers' apparent width "
               f"(median {warning.width_px:.1f} px)")
    elif warning.reason == "flank_step_low":
        why = (f"fiber flanks step little against the noise (flank-step ratio "
               f"{warning.flank_step_ratio:.2f}, {warning.bg_method} needs "
               f"{MIN_FLANK_STEP_RATIO[warning.bg_method]:g} or more)")
    else:
        why = (f"apparent width (median {warning.width_px:.1f} px) is above the "
               f"{BACKGROUND_CHECKED_MAX_WIDTH_PX:g} px {warning.bg_method} was checked to")
    return f"warning: {why}; fiber heights may read low; {advice}"


def _noise_warning_text(warning) -> str:
    """
    One line for a `afm_nanofiber_analyzer.pipeline.NoiseWarning`.
    `afm_nanofiber_analyzer.pipeline.NoiseWarning` 1 件を 1 行にする。
    """
    return (f"warning: the typical fiber height ({warning.height_nm:.2f} nm) is only "
            f"{warning.snr:.1f} times the pixel noise ({warning.noise_nm:.3f} nm), below "
            f"{MIN_FIBER_SNR:g}; fiber heights may read high and the apparent width of "
            f"wide fibers low; analyze scans with less noise against the fibers")


def _output_stem(txt_path: str, output_dir: str, row_range=None) -> str:
    """
    Return the extensionless output path for one input file.
    1 入力ファイルに対応する拡張子なしの出力パスを返す。

    `row_range` selects one analyzed scan-line range, whose suffix has to match
    what `process_file` writes, or the existing-output check would look at the
    wrong path and re-run work that is already done.
    `row_range` は解析する走査線範囲を指定する。その接尾辞は `process_file` が
    書き出すものと一致していなければならない。さもないと既存出力の確認が別の
    パスを見てしまい、済んでいる処理をやり直すことになる。
    """
    name = os.path.splitext(os.path.basename(txt_path))[0] + row_range_suffix(row_range)
    if output_dir:
        return os.path.join(output_dir, name)
    return os.path.splitext(txt_path)[0] + row_range_suffix(row_range)


def _parse_row_ranges(text):
    """
    Parse a ``--rows`` value into half-open scan-line ranges.
    ``--rows`` の値を半開区間の走査線範囲へ解析する。

    Parameters
    ----------
    text
        Comma-separated ``START-STOP`` ranges, or ``None`` for the whole image.
        カンマ区切りの ``START-STOP`` 範囲。画像全体なら ``None``。

    Returns
    -------
    list
        One entry per range, or ``[None]`` meaning "analyze the whole image",
        so callers can loop uniformly.
        範囲ごとに 1 要素。``[None]`` は「画像全体を解析」を意味し、呼び出し側が
        一様にループできるようにする。

    Raises
    ------
    ValueError
        If a range is malformed or not increasing. Bounds against the actual
        image are checked later by `process_file`, which is the only place that
        knows how many scan lines the input has.
    """
    if not text:
        return [None]
    ranges = []
    for chunk in text.split(","):
        chunk = chunk.strip()
        if not chunk:
            continue
        start_text, sep, stop_text = chunk.partition("-")
        if not sep:
            raise ValueError(f"expected START-STOP, got {chunk!r}")
        try:
            start, stop = int(start_text), int(stop_text)
        except ValueError:
            raise ValueError(f"expected whole numbers in {chunk!r}") from None
        if start < 0 or stop <= start:
            raise ValueError(f"{chunk!r} is not a non-empty range")
        ranges.append((start, stop))
    if not ranges:
        raise ValueError("no scan-line range given")
    return ranges


def cmd_process(args: argparse.Namespace) -> int:
    """
    Run the preprocessing pipeline over all requested input files.
    要求された全入力ファイルに対して前処理パイプラインを実行する。

    Parameters
    ----------
    args
        Parsed arguments of the subcommand (see `build_parser`).
        サブコマンドの解析済み引数（`build_parser` 参照）。

    Returns
    -------
    int
        0 when every file succeeded, 1 when any file failed, 2 when no
        usable input file was found or the parameters are invalid.
        全ファイル成功で 0、いずれか失敗で 1、有効な入力が無いか
        パラメータが不正なら 2。
    """
    inputs = _expand_inputs(args.inputs)
    inputs = [p for p in inputs if os.path.isfile(p)]
    if not inputs:
        print("error: no input files found", file=sys.stderr)
        return 2

    if args.scale_um is not None and not (args.scale_um > 0):
        print("error: --scale-um must be a positive number", file=sys.stderr)
        return 2
    if args.scale_y_um is not None and not (args.scale_y_um > 0):
        print("error: --scale-y-um must be a positive number", file=sys.stderr)
        return 2
    if args.scale_y_um is not None and args.scale_um is None:
        print(
            "error: --scale-y-um requires --scale-um (X size) as well",
            file=sys.stderr,
        )
        return 2

    try:
        row_ranges = _parse_row_ranges(getattr(args, "rows", None))
    except ValueError as e:
        print(f"error: --rows: {e}", file=sys.stderr)
        return 2

    try:
        params = _load_params(args.params, strict=args.strict) if args.params else ProcParams()
    except ValueError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    # --centerline overrides the parameter file, the way --format and
    # --channel override the input handling, so one parameter file can be
    # run on several lines for comparison.
    # --centerline はパラメータファイルより優先する。--format や --channel が
    # 入力の扱いを上書きするのと同じで、1 つのパラメータファイルを複数の線で
    # 走らせて比べられるようにする。
    if getattr(args, "centerline", None):
        params.centerline_method = args.centerline

    # Validate once before the batch so every problem is reported together,
    # instead of the same failure repeating per input file.
    # バッチ開始前に一括検証し、同じ失敗が入力ファイルごとに繰り返される
    # 代わりに全問題をまとめて報告する。
    problems = validate_params(params)
    if problems:
        print("error: invalid analysis parameters:", file=sys.stderr)
        for problem in problems:
            print(f"  - {problem}", file=sys.stderr)
        return 2

    if args.output_dir:
        os.makedirs(args.output_dir, exist_ok=True)

    # Build the stage objects once and reuse them, as the GUI batch loop does.
    # GUI のバッチループと同様、ステージは一度だけ構築して再利用する。
    stages = build_stages(params)

    n_done = 0
    n_skipped = 0
    failures = []
    # One job per (input file, scan-line range) pair: asking for several ranges
    # of one scan produces one bundle each, as the GUI's file table does.
    # (入力ファイル, 走査線範囲) の組ごとに 1 ジョブ。1 つの走査に複数範囲を
    # 指定すると、GUI のファイル表と同様それぞれ 1 バンドルを生成する。
    jobs = [(txt_path, rr) for txt_path in inputs for rr in row_ranges]
    for i, (txt_path, row_range) in enumerate(jobs, 1):
        # Label for progress output only. The suffix is appended as a
        # bracketed range rather than glued onto the file name, which would
        # otherwise read as text after the extension ("scan.txt_r200-456").
        # 進捗表示用のラベル。接尾辞はファイル名に直接繋げず角括弧の範囲として
        # 付す。繋げると拡張子の後ろに文字列が続く形（"scan.txt_r200-456"）に
        # 見えてしまうためである。
        name = os.path.basename(txt_path)
        if row_range is not None:
            name += " [{0}-{1}]".format(row_range[0], row_range[1])
        stem = _output_stem(txt_path, args.output_dir, row_range)

        ok, _missing = existing_min_set(stem)
        if ok and not args.overwrite:
            print(f"[{i}/{len(jobs)}] {name}: skipped (outputs exist; use --overwrite)")
            n_skipped += 1
            continue

        print(f"[{i}/{len(jobs)}] {name}: ", end="", flush=True)
        try:
            result = process_file(
                txt_path,
                params,
                stages=stages,
                output_dir=args.output_dir or None,
                save_original=args.save_original,
                on_stage=lambda s: print(s, end=" ", flush=True),
                input_format=args.format,
                scan_size_um=(
                    (args.scale_um, args.scale_y_um or args.scale_um)
                    if args.scale_um is not None else None
                ),
                scan_size_source="manual",
                gwy_channel=args.channel,
                row_range=row_range,
            )
        except Exception as e:
            print("FAILED")
            print(f"    {type(e).__name__}: {e}", file=sys.stderr)
            failures.append(name)
            continue
        print(f"done ({result.elapsed_s:.2f}s) -> {result.bundle_path}")
        for w in result.background_warnings:
            print("    " + _background_warning_text(w), file=sys.stderr)
        for w in result.noise_warnings:
            print("    " + _noise_warning_text(w), file=sys.stderr)
        n_done += 1

    print(
        f"finished: {n_done} processed, {n_skipped} skipped, "
        f"{len(failures)} failed (of {len(jobs)} jobs)"
    )
    if failures:
        print("failed files: " + ", ".join(failures), file=sys.stderr)
        return 1
    return 0


def cmd_show_params(args: argparse.Namespace) -> int:
    """
    Print the default analysis parameters as JSON.
    既定の解析パラメータを JSON で出力する。

    The output can be redirected to a file, edited, and passed back through
    `process --params`.
    出力をファイルへリダイレクトして編集し、`process --params` に渡せる。

    Parameters
    ----------
    args
        Parsed arguments of the subcommand; nothing is read from them.
        サブコマンドの解析済み引数。何も読まない。

    Returns
    -------
    int
        Always 0.
        常に 0。
    """
    from dataclasses import asdict
    print(json.dumps(asdict(ProcParams()), ensure_ascii=False, indent=2))
    return 0


def cmd_export(args: argparse.Namespace) -> int:
    """
    Export `.b2z` bundles to standard formats readable outside this project.
    `.b2z` バンドルを本プロジェクト外でも読める標準形式へエクスポートする。

    `npz` writes one compressed NumPy archive per bundle; `csv` writes one
    text file per array key. Bundle metadata (analysis parameters and
    provenance) is always written as a `<stem>_meta.json` sidecar.
    `npz` はバンドルごとに 1 つの圧縮 NumPy アーカイブを、`csv` は配列キー
    ごとに 1 つのテキストファイルを書き出す。バンドルのメタデータ（解析
    パラメータと来歴）は常に `<stem>_meta.json` として併記出力される。

    Parameters
    ----------
    args
        Parsed arguments of the subcommand (see `build_parser`).
        サブコマンドの解析済み引数（`build_parser` 参照）。

    Returns
    -------
    int
        0 when every bundle exported, 1 when any failed, 2 when no usable
        input bundle was found.
        全バンドル成功で 0、いずれか失敗で 1、有効な入力が無ければ 2。
    """
    # Local import: NumPy is needed only by this subcommand's writers.
    import numpy as np

    inputs = _expand_inputs(args.inputs)
    inputs = [p for p in inputs if os.path.isfile(p)]
    if not inputs:
        print("error: no input bundle files found", file=sys.stderr)
        return 2

    if args.output_dir:
        os.makedirs(args.output_dir, exist_ok=True)

    failures = []
    for i, bundle_path in enumerate(inputs, 1):
        name = os.path.basename(bundle_path)
        stem = _output_stem(bundle_path, args.output_dir)
        print(f"[{i}/{len(inputs)}] {name}: ", end="", flush=True)
        try:
            arrays = load_bundle(bundle_path)
            meta = load_bundle_meta(bundle_path)

            if args.format == "npz":
                out_path = stem + ".npz"
                np.savez_compressed(out_path, **arrays)
                written = os.path.basename(out_path)
            else:
                # One CSV per key; 1D arrays are written as a single row.
                # キーごとに 1 つの CSV。1 次元配列は 1 行として書き出す。
                for key, arr in arrays.items():
                    np.savetxt(
                        f"{stem}_{key}.csv", np.atleast_2d(arr),
                        delimiter=",", fmt="%.10g",
                    )
                written = f"{os.path.basename(stem)}_<key>.csv"

            meta_path = stem + "_meta.json"
            with open(meta_path, "w", encoding="utf-8") as f:
                # default=str keeps export usable even if a future bundle
                # carries metadata values JSON cannot represent natively.
                json.dump(meta, f, ensure_ascii=False, indent=2, default=str)

            print(f"done -> {written} + {os.path.basename(meta_path)}")
        except Exception as e:
            print("FAILED")
            print(f"    {type(e).__name__}: {e}", file=sys.stderr)
            failures.append(name)

    if failures:
        print("failed bundles: " + ", ".join(failures), file=sys.stderr)
        return 1
    return 0


def _expand_bundle_inputs(patterns: list) -> list:
    """
    Expand globs and directories into a deduplicated `.b2z` path list.
    glob とディレクトリを展開し、重複排除した `.b2z` パスのリストを返す。

    A directory argument is replaced by every bundle file directly inside it,
    so a GUI01 output folder can be passed as-is.
    ディレクトリ引数は直下の全バンドルファイルへ置き換えるため、GUI01 の
    出力フォルダをそのまま渡せる。
    """
    paths = []
    for p in _expand_inputs(patterns):
        if os.path.isdir(p):
            paths.extend(
                os.path.join(p, fn)
                for fn in sorted(os.listdir(p))
                if fn.endswith(BUNDLE_EXT)
            )
        else:
            paths.append(p)
    return [p for p in dict.fromkeys(paths) if os.path.isfile(p)]


def cmd_measure(args: argparse.Namespace) -> int:
    """
    Trace fibers in `.b2z` bundles and write per-fiber statistics CSV files.
    `.b2z` バンドル内のファイバーを追跡し、ファイバー統計 CSV を書き出す。

    Each bundle produces one `<stem>_fibers.csv` through
    `afm_nanofiber_analyzer.measure.write_fiber_csv`, the same writer used by the GUI04 export.
    各バンドルにつき `<stem>_fibers.csv` を 1 つ、GUI04 のエクスポートと同じ
    `afm_nanofiber_analyzer.measure.write_fiber_csv` 経由で出力する。

    Parameters
    ----------
    args
        Parsed arguments of the subcommand (see `build_parser`).
        サブコマンドの解析済み引数（`build_parser` 参照）。

    Returns
    -------
    int
        0 when every bundle succeeded, 1 when any failed, 2 when no usable
        input bundle was found or the scale is invalid.
        全バンドル成功で 0、いずれか失敗で 1、有効な入力が無いか
        スケールが不正なら 2。
    """
    inputs = _expand_bundle_inputs(args.inputs)
    if not inputs:
        print("error: no input bundle files found", file=sys.stderr)
        return 2
    # When given, the scale must be positive; when omitted (None), each bundle
    # falls back to its own recorded scan size inside measure_bundle.
    # 指定時はスケールが正であること。省略時 (None) は各バンドルが
    # measure_bundle 内で自身の記録走査範囲にフォールバックする。
    if args.scale_um is not None and not (args.scale_um > 0):
        print("error: --scale-um must be a positive number", file=sys.stderr)
        return 2
    if args.scale_y_um is not None and not (args.scale_y_um > 0):
        print("error: --scale-y-um must be a positive number", file=sys.stderr)
        return 2
    if args.scale_y_um is not None and args.scale_um is None:
        print(
            "error: --scale-y-um requires --scale-um (X size) as well",
            file=sys.stderr,
        )
        return 2

    if args.output_dir:
        os.makedirs(args.output_dir, exist_ok=True)

    failures = []
    for i, bundle_path in enumerate(inputs, 1):
        name = os.path.basename(bundle_path)
        stem = _output_stem(bundle_path, args.output_dir)
        print(f"[{i}/{len(inputs)}] {name}: ", end="", flush=True)
        try:
            result = measure_bundle(
                bundle_path, scale_um=args.scale_um, scale_y_um=args.scale_y_um,
            )
            csv_path = stem + "_fibers.csv"
            write_fiber_csv(
                csv_path, result.stats, scale_um=result.scale_um,
                scale_y_um=result.scale_y_um, scale_source=result.scale_source,
            )
        except Exception as e:
            print("FAILED")
            print(f"    {type(e).__name__}: {e}", file=sys.stderr)
            failures.append(name)
            continue
        print(f"{len(result.stats)} fibers -> {os.path.basename(csv_path)}")
        if result.image.centerline == SKELETON_TRACK:
            print(
                "    note: analyzed before bundle format 1.1, so fibers are "
                "measured along the skeleton track, and the stored skeleton, "
                "traced as it is, can still hold loops and spurs the current "
                "analysis removes, splitting fibers there; re-analyze the input",
                file=sys.stderr,
            )

    if failures:
        print("failed bundles: " + ", ".join(failures), file=sys.stderr)
        return 1
    return 0


def cmd_profiles(args: argparse.Namespace) -> int:
    """
    Write the height profile of every fiber in `.b2z` bundles to one CSV.
    `.b2z` バンドル内の全ファイバーの高さプロファイルを 1 つの CSV へ書き出す。

    The rows are the values GUI04's profile plot draws, one per point along
    each fiber, written by `afm_nanofiber_analyzer.measure.write_profiles_csv`,
    the writer GUI04's profile exports use. With ``--curated`` the fibers and
    their numbers are those of GUI04's fiber table without a height filter.
    各行は GUI04 のプロファイル図が描く値で、各ファイバーに沿った点ごとに 1 行。
    GUI04 のプロファイル出力と同じ `afm_nanofiber_analyzer.measure.write_profiles_csv`
    で書く。``--curated`` 指定時のファイバーと番号は、高さフィルターなしの GUI04 の
    ファイバー一覧と同じになる。

    Parameters
    ----------
    args
        Parsed arguments of the subcommand (see `build_parser`).
        サブコマンドの解析済み引数（`build_parser` 参照）。

    Returns
    -------
    int
        0 when every bundle succeeded, 1 when any failed, 2 when no usable
        input bundle was found or the scale is invalid.
        全バンドル成功で 0、いずれか失敗で 1、有効な入力が無いか
        スケールが不正なら 2。
    """
    inputs = _expand_bundle_inputs(args.inputs)
    if not inputs:
        print("error: no input bundle files found", file=sys.stderr)
        return 2
    if args.scale_um is not None and not (args.scale_um > 0):
        print("error: --scale-um must be a positive number", file=sys.stderr)
        return 2
    if args.scale_y_um is not None and not (args.scale_y_um > 0):
        print("error: --scale-y-um must be a positive number", file=sys.stderr)
        return 2
    if args.scale_y_um is not None and args.scale_um is None:
        print(
            "error: --scale-y-um requires --scale-um (X size) as well",
            file=sys.stderr,
        )
        return 2

    per_bundle = []
    failures = []
    for i, bundle_path in enumerate(inputs, 1):
        name = os.path.basename(bundle_path)
        print(f"[{i}/{len(inputs)}] {name}: ", end="", flush=True)
        measured, errors = collect_measure_results(
            [bundle_path], scale_um=args.scale_um, scale_y_um=args.scale_y_um,
            apply_exclusions=args.curated, apply_connection=args.curated,
        )
        if errors:
            print("FAILED")
            for _path, msg in errors:
                print(f"    {msg}", file=sys.stderr)
            failures.append(name)
            continue
        result = measured[0][1]
        per_bundle.append((
            name,
            list(enumerate(result.fibers)),
            (result.scale_um, result.scale_y_um, result.scale_source),
        ))
        print(f"{len(result.fibers)} fibers")
        if result.image.centerline == SKELETON_TRACK:
            print(
                "    note: analyzed before bundle format 1.1, so fibers are "
                "measured along the skeleton track, and the stored skeleton, "
                "traced as it is, can still hold loops and spurs the current "
                "analysis removes, splitting fibers there; re-analyze the input",
                file=sys.stderr,
            )

    if per_bundle:
        written = write_profiles_csv(args.output, per_bundle)
        print(f"wrote {written} fiber profiles -> {args.output}")

    if failures:
        print("failed bundles: " + ", ".join(failures), file=sys.stderr)
        return 1
    return 0


def cmd_heights(args: argparse.Namespace) -> int:
    """
    Collect skeleton-pixel heights from bundles and summarize or export them.
    バンドルからスケルトン画素の高さを収集し、要約表示または CSV 出力する。

    This is the data source of the GUI03 height histogram. The optional
    long-format CSV lets external tools regroup and re-bin the values freely.
    GUI03 の高さヒストグラムの元データに相当する。任意出力の縦持ち CSV に
    より、外部ツールで自由に再グループ化・再ビニングできる。

    Parameters
    ----------
    args
        Parsed arguments of the subcommand (see `build_parser`).
        サブコマンドの解析済み引数（`build_parser` 参照）。

    Returns
    -------
    int
        0 when every bundle was read, 1 when any failed, 2 when no usable
        input bundle was found.
        全バンドル読込成功で 0、いずれか失敗で 1、有効な入力が無ければ 2。
    """
    # Local import: NumPy is needed only by this subcommand's summary lines.
    # ローカル import: NumPy はこのサブコマンドの要約表示でのみ必要。
    import numpy as np

    inputs = _expand_bundle_inputs(args.inputs)
    if not inputs:
        print("error: no input bundle files found", file=sys.stderr)
        return 2

    per_bundle = []
    failures = []
    for i, bundle_path in enumerate(inputs, 1):
        name = os.path.basename(bundle_path)
        heights, errors = skeleton_height_values([bundle_path])
        if errors:
            print(f"[{i}/{len(inputs)}] {name}: FAILED")
            for _path, msg in errors:
                print(f"    {msg}", file=sys.stderr)
            failures.append(name)
            continue
        stem = os.path.splitext(name)[0]
        per_bundle.append((stem, heights))
        if heights.size == 0:
            # A readable bundle with no skeleton pixel left to measure is a
            # real outcome, not a failure; summarizing it would emit NumPy's
            # "mean of empty slice" warning and print nan for both statistics.
            # 読み取れたバンドルで計測できるスケルトン画素が 1 つも残らないのは
            # 正当な結果であり失敗ではない。要約すると NumPy の「空スライスの平均」
            # 警告が出て、両統計量とも nan と表示されてしまう。
            print(f"[{i}/{len(inputs)}] {name}: no skeleton pixel to measure")
            continue
        print(
            f"[{i}/{len(inputs)}] {name}: {heights.size} skeleton px, "
            f"mean {np.mean(heights):.3f} nm, std {np.std(heights):.3f} nm"
        )
        if read_centerline_from_bundle(bundle_path) == SKELETON_TRACK:
            print(
                "    note: analyzed before bundle format 1.1, so the stored "
                "skeleton the heights are read on can still hold loops and "
                "spurs the current analysis removes; re-analyze the input",
                file=sys.stderr,
            )

    if args.output and per_bundle:
        write_heights_csv(args.output, per_bundle)
        total = sum(h.size for _n, h in per_bundle)
        print(f"wrote {total} height values -> {args.output}")

    if failures:
        print("failed bundles: " + ", ".join(failures), file=sys.stderr)
        return 1
    return 0


def cmd_validate(args: argparse.Namespace) -> int:
    """
    Check `.b2z` bundles against the bundle contract and report problems.
    `.b2z` バンドルを契約と照合し、問題を報告する。

    Verifies required keys, array shapes, mask values, kink-angle units, and
    the recorded format version through `afm_nanofiber_analyzer.bundle_schema.validate_bundle`.
    Provenance metadata presence is reported as information, not as a
    failure, because bundles from old releases legitimately lack it.
    必須キー、配列形状、マスク値、キンク角の単位、記録された形式バージョンを
    `afm_nanofiber_analyzer.bundle_schema.validate_bundle` で検証する。来歴メタデータの有無は
    情報として表示するだけで失敗にはしない。旧リリースのバンドルには来歴が
    無いのが正常なためである。

    Parameters
    ----------
    args
        Parsed arguments of the subcommand (see `build_parser`).
        サブコマンドの解析済み引数（`build_parser` 参照）。

    Returns
    -------
    int
        0 when every bundle conforms, 1 when any violates the contract or
        cannot be read, 2 when no usable input bundle was found.
        全バンドル適合で 0、違反または読込不能があれば 1、有効な入力が
        無ければ 2。
    """
    inputs = _expand_bundle_inputs(args.inputs)
    if not inputs:
        print("error: no input bundle files found", file=sys.stderr)
        return 2

    n_invalid = 0
    for i, bundle_path in enumerate(inputs, 1):
        name = os.path.basename(bundle_path)
        try:
            arrays = load_bundle(bundle_path)
            meta = load_bundle_meta(bundle_path)
        except Exception as e:
            print(f"[{i}/{len(inputs)}] {name}: UNREADABLE")
            print(f"    {type(e).__name__}: {e}", file=sys.stderr)
            n_invalid += 1
            continue

        problems = validate_bundle(arrays, meta=meta, require=REQUIRED_BUNDLE_KEYS)
        if problems:
            print(f"[{i}/{len(inputs)}] {name}: INVALID")
            for problem in problems:
                print(f"    - {problem}", file=sys.stderr)
            n_invalid += 1
            continue

        # Provenance keys are optional (old bundles lack them); report only.
        # 来歴キーは任意（旧バンドルには無い）。報告のみ行う。
        has_provenance = all(
            k in meta for k in ("software_version", "input_file", "input_sha256")
        )
        n_kinks = arrays["ka"].shape[0]
        version = meta.get("version", "unrecorded")
        print(
            f"[{i}/{len(inputs)}] {name}: OK "
            f"(format {version}, image {arrays['calibrated'].shape[0]}x"
            f"{arrays['calibrated'].shape[1]}, {n_kinks} kinks, "
            f"provenance {'present' if has_provenance else 'absent'})"
        )

    print(f"finished: {len(inputs) - n_invalid} valid, {n_invalid} invalid")
    return 1 if n_invalid else 0


# Metric columns of the `bgquality` CSV, in output order. Fixed English
# identifiers matching the `BgQuality` field names, so a CSV column and the
# dataclass attribute that produced it never drift apart.
# `bgquality` の CSV 列（出力順）。`BgQuality` のフィールド名に一致する固定
# 英語識別子とし、CSV 列とそれを生んだデータクラス属性が乖離しないようにする。
BG_QUALITY_CSV_COLUMNS = [
    "bundle",
    "halo_nm",
    "halo_asymmetry_nm",
    "halo_position_px",
    "halo_wide_nm",
    "row_residual_nm",
    "col_residual_nm",
    "mask_footprint_nm",
    "bg_method",
]


def cmd_bgquality(args: argparse.Namespace) -> int:
    """
    Report background-estimation quality metrics for `.b2z` bundles.
    `.b2z` バンドルについて背景推定の品質指標を報告する。

    The metrics are computed from the bundle's stored arrays every time. They
    are never cached in the bundle: a cache would only save about a second per
    file, and a bundle written under an earlier definition of the metrics would
    be read back and silently compared against current-definition values.
    指標はバンドルの保存済み配列から毎回計算する。バンドルへキャッシュすることは
    ない。キャッシュしても 1 ファイルあたり約 1 秒の節約にしかならない一方、旧
    定義で書かれたバンドルを読み戻すと現行定義の値と黙って比較されてしまうため
    である。

    Returns
    -------
    int
        0 when every bundle produced metrics, 1 when any could not be read or
        scored, 2 when no usable input bundle was found.
        全バンドルで指標が得られれば 0、読込・採点に失敗したものがあれば 1、
        有効な入力が無ければ 2。

    Notes
    -----
    With `--union-mask`, every bundle is scored over the union of all the
    exclusion masks instead of its own, so the stripe residual of different
    `bg_method` runs is computed on one identical pixel set. This requires all
    inputs to share one image shape, which holds when they are runs of the
    same input file -- exactly the sweep case.
    `--union-mask` を指定すると、各バンドルは自身のマスクではなく全マスクの
    和集合で採点されるため、異なる `bg_method` 実行の縞残差が同一の画素集合で
    計算される。全入力が同一の画像形状であることが前提となるが、同じ入力
    ファイルに対する実行群であれば成立する。まさにスイープの場合である。
    """
    inputs = _expand_bundle_inputs(args.inputs)
    if not inputs:
        print("error: no input bundle files found", file=sys.stderr)
        return 2

    union_mask = None
    if args.union_mask:
        union_mask, problem = _build_union_mask(inputs)
        if union_mask is None:
            print(f"error: {problem}", file=sys.stderr)
            return 1

    rows = []
    n_failed = 0
    for i, bundle_path in enumerate(inputs, 1):
        name = os.path.basename(bundle_path)
        try:
            meta = load_bundle_meta(bundle_path)
            record = _score_bundle(bundle_path, meta, union_mask).to_meta()
        except Exception as e:
            print(f"[{i}/{len(inputs)}] {name}: FAILED")
            print(f"    {type(e).__name__}: {e}", file=sys.stderr)
            n_failed += 1
            continue

        bg_method = ""
        params = meta.get("params")
        if isinstance(params, dict):
            bg_method = str(params.get("bg_method", ""))

        row = {"bundle": name, "bg_method": bg_method}
        for column in BG_QUALITY_CSV_COLUMNS:
            if column in ("bundle", "bg_method"):
                continue
            row[column] = record.get(column, "")
        rows.append(row)

        print(f"[{i}/{len(inputs)}] {name}"
              f"{' (' + bg_method + ')' if bg_method else ''}")
        print(f"    halo = {_fmt_metric(record.get('halo_nm'))} nm "
              f"(asym {_fmt_metric(record.get('halo_asymmetry_nm'))}, "
              f"at {_fmt_metric(record.get('halo_position_px'), False)} px, "
              f"wide {_fmt_metric(record.get('halo_wide_nm'))})")
        print(f"    stripes = "
              f"{_fmt_metric(record.get('row_residual_nm'), False)} / "
              f"{_fmt_metric(record.get('col_residual_nm'), False)} nm (row/col)")
        if record.get("mask_footprint_nm") is not None:
            print(f"    mask footprint = "
                  f"{_fmt_metric(record.get('mask_footprint_nm'))} nm")
        for warning in record.get("warnings") or []:
            print(f"    warning: {warning}")

    if args.csv and rows:
        with open(args.csv, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=BG_QUALITY_CSV_COLUMNS)
            writer.writeheader()
            writer.writerows(rows)
        print(f"wrote {args.csv} ({len(rows)} rows)")

    print(f"finished: {len(rows)} scored, {n_failed} failed")
    return 1 if n_failed else 0


def _score_bundle(bundle_path: str, meta: dict, union_mask):
    """
    Compute the background-quality metrics for one bundle.
    1 つのバンドルについて背景品質指標を計算する。

    Notes
    -----
    The fiber-mask dilation is read from the parameters the bundle recorded, so
    `mask_footprint_nm` looks for its step at the radius that actually acted.
    `tophat` builds no fiber mask, so nothing is passed and the footprint stays
    unset.
    繊維マスクの膨張量はバンドルが記録したパラメータから読む。これにより
    `mask_footprint_nm` は実際に作用した半径で段差を探す。`tophat` は繊維
    マスクを作らないため何も渡さず、足跡は未設定のままとなる。
    """
    arrays = load_bundle(
        bundle_path, keys=["calibrated", "binarized", "skeletonized"]
    )
    params = meta.get("params") if isinstance(meta.get("params"), dict) else {}
    dilation = None
    if params.get("bg_method") != "tophat":
        dilation = params.get("mask_dilation")
    return evaluate_background(
        arrays["calibrated"],
        np.asarray(arrays["binarized"]).astype(bool),
        np.asarray(arrays["skeletonized"]).astype(bool),
        exclusion_mask=union_mask,
        bg_mask_dilation_px=dilation,
    )


def _fiber_population(bundle_path: str, min_fiber_um: float):
    """
    Split the measured objects into real fibers and short fragments.
    計測された物体を、実繊維と短い断片に分ける。

    Parameters
    ----------
    bundle_path
        Bundle to measure.
        計測対象のバンドル。
    min_fiber_um
        Length at or above which an object counts as a real fiber.
        これ以上の長さを持つ物体を実繊維とみなす境界。

    Returns
    -------
    dict or None
        Counts and median heights for each group, or `None` when the bundle
        records no scan size and lengths cannot be resolved.
        各グループの個数と高さ中央値。バンドルが走査範囲を記録しておらず長さを
        解決できない場合は `None`。

    Notes
    -----
    Reporting one median over every detected object is what makes a condition
    comparison lie: a worse condition usually *adds* short, sub-nanometre false
    detections rather than degrading the real fibers, so the pooled median
    collapses while every real fiber is untouched. The two groups must be shown
    separately for the comparison to mean anything.
    検出された全物体をまとめて 1 つの中央値で報告することが、条件比較を誤らせる
    元凶である。悪い条件は通常、実繊維を劣化させるのではなく 1 nm 未満の短い
    誤検出を*追加*するため、実繊維が無傷でも合算した中央値だけが崩れる。比較が
    意味を持つためには、2 つのグループを分けて示さなければならない。
    """
    scan = scan_size_um_from_meta(load_bundle_meta(bundle_path))
    if scan is None:
        return None
    result = measure_bundle(bundle_path, scale_um=scan[0])
    threshold_nm = min_fiber_um * 1000.0
    real = [s for s in result.stats if s.length_nm >= threshold_nm]
    fragments = [s for s in result.stats if s.length_nm < threshold_nm]

    def summarize(group):
        if not group:
            return {"n": 0, "length_nm": float("nan"), "height_nm": float("nan")}
        return {
            "n": len(group),
            "length_nm": float(np.median([s.length_nm for s in group])),
            "height_nm": float(np.median([s.height_median_nm for s in group])),
        }

    return {"real": summarize(real), "fragments": summarize(fragments)}


def _render_comparison(paths_by_label, out_png: str, captions) -> None:
    """
    Render the calibrated, binarized and skeletonized images per condition.
    条件ごとに補正済み・二値化・細線化の各画像を描画する。

    Parameters
    ----------
    paths_by_label
        Ordered `(label, bundle_path)` pairs, one row of panels each.
        順序付きの `(ラベル, バンドルパス)` の並び。各 1 行分のパネルになる。
    out_png
        Destination PNG path.
        出力する PNG のパス。
    captions
        Per-label caption lines drawn under the row's first panel.
        各行の先頭パネル下に描く、ラベルごとの説明行。

    Notes
    -----
    The comparison is rendered, not optional, because judging a condition from
    summary numbers alone is exactly how a wrong conclusion gets reported with
    confidence: a fiber count of 8 versus 2 reads as "the fibers were lost"
    until the images show both fibers intact with a few fragments added.
    比較画像は任意ではなく必ず出力する。要約数値だけで条件を判断することこそ、
    誤った結論を自信をもって報告する経路だからである。繊維数が 2 対 8 という
    数値は「繊維が失われた」と読めてしまうが、画像を見れば両方の繊維は無傷で
    断片がいくつか増えただけだと分かる。

    Matplotlib is imported here rather than at module scope so the other
    subcommands do not pay its import cost.
    Matplotlib はモジュール先頭ではなくここで import し、他のサブコマンドが
    その import コストを負担しないようにする。
    """
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    panels = ("calibrated", "binarized", "skeletonized")
    fig, axes = plt.subplots(
        len(paths_by_label), len(panels),
        figsize=(4.2 * len(panels), 4.4 * len(paths_by_label)),
        squeeze=False,
    )
    for row, (label, path) in enumerate(paths_by_label):
        arrays = load_bundle(path, keys=list(panels))
        for col, key in enumerate(panels):
            image = np.asarray(arrays[key])
            ax = axes[row][col]
            if key == "calibrated":
                # Fixed display range across conditions; an auto range would
                # rescale each panel and hide the very difference being judged.
                # 表示範囲は条件間で固定する。自動範囲では各パネルが個別に
                # 再スケールされ、判定したい差そのものが隠れてしまう。
                ax.imshow(image.astype(float), cmap="afmhot", vmin=-2, vmax=12)
            else:
                ax.imshow(image.astype(bool), cmap="gray")
            ax.set_title(f"{label}  {key}", fontsize=9)
            ax.axis("off")
        axes[row][0].set_xlabel(captions.get(label, ""), fontsize=8)
        axes[row][0].axis("off")
        axes[row][0].text(
            0.0, -0.04, captions.get(label, ""), transform=axes[row][0].transAxes,
            fontsize=8, va="top", ha="left", family="monospace",
        )
    fig.tight_layout()
    fig.savefig(out_png, dpi=90)
    plt.close(fig)


def cmd_bgquality_compare(args: argparse.Namespace) -> int:
    """
    Compare two processing conditions run on the same inputs.
    同一入力に対する 2 つの処理条件を比較する。

    Pairs the bundles that share a filename between the two directories, scores
    both over one identical pixel set, reports the fiber population split, and
    renders the images side by side.
    2 つのディレクトリ間でファイル名が一致するバンドルを対にし、両者を同一の
    画素集合で採点し、繊維母集団の内訳を報告し、画像を並べて描画する。

    Returns
    -------
    int
        0 when every pair was compared, 1 on any failure, 2 when the two
        directories share no bundle filename.
        全ての対を比較できれば 0、失敗があれば 1、両ディレクトリに共通する
        バンドル名が無ければ 2。

    Notes
    -----
    Both the population split and the rendered images are produced
    unconditionally. Each exists because omitting it produced a confidently
    reported wrong conclusion: a pooled median hid that the real fibers were
    unchanged, and absent images hid that no fiber had been lost at all.
    母集団の内訳と描画画像は、いずれも無条件で出力する。どちらも、省いた結果と
    して誤った結論を自信をもって報告した経緯があるために存在する。合算した
    中央値は実繊維が無変化である事実を隠し、画像の不在は繊維が 1 本も失われて
    いない事実を隠した。
    """
    labels = [os.path.basename(os.path.normpath(d)) or d for d in args.compare]
    listings = []
    for directory in args.compare:
        if not os.path.isdir(directory):
            print(f"error: not a directory: {directory}", file=sys.stderr)
            return 2
        listings.append({
            f for f in os.listdir(directory) if f.lower().endswith(BUNDLE_EXT)
        })

    shared = sorted(listings[0] & listings[1])
    if not shared:
        print("error: the two directories share no bundle filename",
              file=sys.stderr)
        return 2

    out_dir = args.output_dir or os.getcwd()
    os.makedirs(out_dir, exist_ok=True)
    rows = []
    n_failed = 0

    for i, name in enumerate(shared, 1):
        paths = [os.path.join(d, name) for d in args.compare]
        try:
            # One identical pixel set for both, so the stripe residual of the
            # two conditions is not computed over different substrate masks.
            # 両条件を同一の画素集合で採点し、縞残差が異なる基板マスク上で
            # 計算されないようにする。
            union = None
            for path in paths:
                mask = np.asarray(
                    load_bundle(path, keys=["binarized"])["binarized"]
                ).astype(bool)
                union = mask if union is None else (union | mask)

            scored, populations = [], []
            for path in paths:
                meta = load_bundle_meta(path)
                scored.append(_score_bundle(path, meta, union))
                populations.append(_fiber_population(path, args.min_fiber_um))
        except Exception as e:
            print(f"[{i}/{len(shared)}] {name}: FAILED")
            print(f"    {type(e).__name__}: {e}", file=sys.stderr)
            n_failed += 1
            continue

        print(f"[{i}/{len(shared)}] {name}")
        captions = {}
        for label, quality, population in zip(labels, scored, populations):
            record = quality.to_meta()
            print(f"    {label}")
            for line in quality.format_lines():
                print(f"        {line}")
            if population is None:
                caption = "fiber split unavailable (bundle records no scan size)"
                print(f"        {caption}")
            else:
                real, frag = population["real"], population["fragments"]
                caption = (
                    f"real (>={args.min_fiber_um:g}um): n={real['n']} "
                    f"len={_fmt_or_dash(real['length_nm'], '.0f')}nm "
                    f"h={_fmt_or_dash(real['height_nm'])}nm | "
                    f"fragments: n={frag['n']} "
                    f"h={_fmt_or_dash(frag['height_nm'])}nm"
                )
                print(f"        {caption}")
            captions[label] = caption

            row = {"bundle": name, "condition": label}
            for column in BG_QUALITY_CSV_COLUMNS:
                if column in ("bundle", "bg_method"):
                    continue
                row[column] = record.get(column, "")
            if population is not None:
                row["real_fiber_n"] = population["real"]["n"]
                row["real_fiber_height_nm"] = population["real"]["height_nm"]
                row["fragment_n"] = population["fragments"]["n"]
                row["fragment_height_nm"] = population["fragments"]["height_nm"]
            rows.append(row)

        png = os.path.join(out_dir, os.path.splitext(name)[0] + "_compare.png")
        _render_comparison(list(zip(labels, paths)), png, captions)
        print(f"        images: {png}")

    if args.csv and rows:
        columns = ["bundle", "condition"] + [
            c for c in BG_QUALITY_CSV_COLUMNS if c not in ("bundle", "bg_method")
        ] + [
            "real_fiber_n", "real_fiber_height_nm",
            "fragment_n", "fragment_height_nm",
        ]
        with open(args.csv, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=columns, extrasaction="ignore")
            writer.writeheader()
            writer.writerows(rows)
        print(f"wrote {args.csv} ({len(rows)} rows)")

    print(f"finished: {len(shared) - n_failed} pairs compared, {n_failed} failed")
    return 1 if n_failed else 0


def _fmt_or_dash(value, spec: str = ".2f") -> str:
    """Format a number, showing a dash when the group it summarizes is empty."""
    return "-" if value is None or not np.isfinite(value) else format(value, spec)


def _fmt_metric(value, signed: bool = True) -> str:
    """
    Format one metric for console output, tolerating missing values.
    欠損値を許容しつつ、指標 1 つをコンソール出力用に整形する。

    Parameters
    ----------
    value
        The metric, or `None` / a string when it was not computed.
        指標。算出されなかった場合は `None` または文字列。
    signed
        Whether to force a leading sign. Set it for metrics whose direction
        carries meaning (a halo can be a ridge or a trench) and clear it for
        magnitudes such as spreads, which are never negative.
        符号を常に付けるか。方向に意味のある指標（ハローは尾根にも溝にもなる）
        では有効にし、ばらつきのような決して負にならない量では無効にする。
    """
    if value is None or isinstance(value, str):
        return "n/a"
    return f"{float(value):+.3f}" if signed else f"{float(value):.3f}"


def _build_union_mask(bundle_paths: list):
    """
    Build the union of the binarized masks of every input bundle.
    全入力バンドルの二値化マスクの和集合を構築する。

    Parameters
    ----------
    bundle_paths
        Bundle paths to combine.
        統合対象のバンドルパス。

    Returns
    -------
    tuple
        `(mask, None)` on success, or `(None, message)` describing why the
        masks could not be combined.
        成功時は `(mask, None)`、失敗時は理由を示す `(None, message)`。

    Notes
    -----
    Only the raw binarized masks are combined; `evaluate_background` applies
    its own dilation to the result, so the dilation stays defined in exactly
    one place.
    統合するのは生の二値化マスクのみで、膨張処理は `evaluate_background` が
    結果に対して適用する。これにより膨張の定義箇所が 1 か所に保たれる。
    """
    union = None
    for path in bundle_paths:
        try:
            mask = np.asarray(
                load_bundle(path, keys=["binarized"])["binarized"]
            ).astype(bool)
        except Exception as e:
            return None, f"{os.path.basename(path)}: {type(e).__name__}: {e}"
        if union is None:
            union = mask
        elif union.shape != mask.shape:
            return None, (
                "--union-mask requires one common image shape; "
                f"{os.path.basename(path)} is {mask.shape}, expected {union.shape}"
            )
        else:
            union |= mask
    return union, None


def cmd_convert(args: argparse.Namespace) -> int:
    """
    Convert files this software cannot read into ``.gwy`` files beside them.
    本ソフトが読めないファイルを、同じフォルダの ``.gwy`` ファイルへ変換する。

    A folder argument takes every conversion candidate directly inside it
    (`afm_nanofiber_analyzer.gwy_convert.list_conversion_candidates`); a file argument whose
    extension the software already reads, or writes, is reported and skipped.
    An input whose ``.gwy`` already exists is skipped, so a folder can be
    converted again after new files are added.
    フォルダ引数は直下の変換対象をすべて取る
    （`afm_nanofiber_analyzer.gwy_convert.list_conversion_candidates`）。本ソフトが既に読める、
    または書き出す拡張子のファイル引数は報告して飛ばす。``.gwy`` が既にある
    入力は飛ばすため、新しいファイルを追加した後に同じフォルダを再変換できる。

    Parameters
    ----------
    args
        Parsed arguments of the subcommand (see `build_parser`).
        サブコマンドの解析済み引数（`build_parser` 参照）。

    Returns
    -------
    int
        0 when no conversion failed, 1 when any did, 2 when no input file was
        found or the converter is not installed.
        変換の失敗がなければ 0、1 件でもあれば 1、入力ファイルが無いか変換
        プログラムが入っていなければ 2。
    """
    inputs = []
    for p in _expand_inputs(args.inputs):
        if os.path.isdir(p):
            inputs.extend(gwy_convert.list_conversion_candidates(p))
        elif not os.path.isfile(p):
            print(f"warning: no such file: {p}", file=sys.stderr)
        elif not gwy_convert.is_conversion_candidate(p):
            print(f"skipped (readable directly or written by this software): "
                  f"{os.path.basename(p)}")
        else:
            inputs.append(p)
    inputs = list(dict.fromkeys(inputs))
    if not inputs:
        print("error: no input files to convert", file=sys.stderr)
        return 2
    try:
        converter = gwy_convert.find_converter()
    except gwy_convert.ConverterNotFoundError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2

    counts = {gwy_convert.STATUS_CONVERTED: 0, gwy_convert.STATUS_EXISTS: 0,
              gwy_convert.STATUS_FAILED: 0}
    for i, path in enumerate(inputs, 1):
        name = os.path.basename(path)
        result = gwy_convert.convert_file(path, converter=converter,
                                          timeout=args.timeout)
        counts[result.status] += 1
        if result.status == gwy_convert.STATUS_CONVERTED:
            print(f"[{i}/{len(inputs)}] {name}: converted "
                  f"(Gwyddion module {result.module or 'unknown'}) -> "
                  f"{os.path.basename(result.output)}")
        elif result.status == gwy_convert.STATUS_EXISTS:
            print(f"[{i}/{len(inputs)}] {name}: skipped "
                  f"({os.path.basename(result.output)} already exists)")
        else:
            read_by = f" (read by Gwyddion module {result.module})" if result.module else ""
            print(f"[{i}/{len(inputs)}] {name}: FAILED{read_by}")
            print(f"    {result.message}", file=sys.stderr)

    print(f"finished: {counts[gwy_convert.STATUS_CONVERTED]} converted, "
          f"{counts[gwy_convert.STATUS_EXISTS]} skipped (already converted), "
          f"{counts[gwy_convert.STATUS_FAILED]} failed")
    return 1 if counts[gwy_convert.STATUS_FAILED] else 0


def build_parser() -> argparse.ArgumentParser:
    """
    Build the argument parser for the CLI entry point.
    CLI エントリポイント用の引数パーサーを構築する。

    Returns
    -------
    argparse.ArgumentParser
        Parser whose subcommands each set ``func`` to the ``cmd_*`` function
        that runs them.
        各サブコマンドが ``func`` に実行用の ``cmd_*`` 関数を設定するパーサー。
    """
    parser = argparse.ArgumentParser(
        prog="cli.py",
        description=(
            "Batch-run the AFM nanofiber preprocessing pipeline "
            "(same analysis arrays and parameters as GUI01)."
        ),
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_proc = sub.add_parser(
        "process",
        help="process raw AFM text/CSV or Gwyddion .gwy files into .b2z bundles",
    )
    p_proc.add_argument(
        "inputs", nargs="+",
        help="input AFM text/CSV or Gwyddion .gwy files "
             "(glob patterns are expanded)",
    )
    p_proc.add_argument(
        "--params", metavar="JSON",
        help="analysis-parameter JSON file (default: built-in defaults; "
             "see 'show-params')",
    )
    p_proc.add_argument(
        "--output-dir", metavar="DIR",
        help="directory for .b2z and _param.json outputs "
             "(default: next to each input file)",
    )
    p_proc.add_argument(
        "--overwrite", action="store_true",
        help="re-process inputs whose outputs already exist",
    )
    p_proc.add_argument(
        "--save-original", action="store_true",
        help="also store the raw height image in the bundle ('original' key)",
    )
    p_proc.add_argument(
        "--format", choices=("auto", "multi-column", "single-column"),
        default="auto",
        help="input text layout (default: auto-detect). Use an explicit "
             "layout when auto-detection locks onto a numeric header block; "
             "the resolved layout is recorded in the bundle metadata. Ignored "
             "for .gwy inputs",
    )
    p_proc.add_argument(
        "--channel", metavar="ID_OR_NAME", default=None,
        help="for Gwyddion .gwy inputs, the channel to analyze, by id (e.g. 1) "
             "or title (e.g. Topography). Default: auto-select the "
             "topography/height channel. Non-length channels keep native "
             "values and are unsuitable for this height-in-nm pipeline. "
             "Ignored for text/CSV inputs",
    )
    p_proc.add_argument(
        "--scale-um", type=float, default=None, metavar="UM",
        help="physical scan size (X / width) in micrometers to record in the "
             "bundle. Applied to both axes unless --scale-y-um is given. "
             "Overrides the value read from the instrument header; when "
             "omitted, the header value is used if present, otherwise no scan "
             "size is stored.",
    )
    p_proc.add_argument(
        "--scale-y-um", type=float, default=None, metavar="UM",
        help="physical scan size (Y / height) in micrometers for rectangular "
             "scans; requires --scale-um. When omitted, the Y size equals "
             "--scale-um (square scan).",
    )
    p_proc.add_argument(
        "--rows", metavar="START-STOP[,...]", default=None,
        help="analyze only these scan lines, as half-open ranges counted from "
             "0 (e.g. 473-696 or 473-696,709-842). Each range is analyzed as "
             "its own image and written to its own bundle, suffixed _r<start>-"
             "<stop>; --scale-um / --scale-y-um still give the WHOLE scan's "
             "size and the stored Y size is scaled to the range. Use this to "
             "exclude scan lines disturbed by feedback glitches: several "
             "stages take a threshold from a statistic over the whole image, "
             "so leaving them in changes what the rest is compared against. "
             "Default: analyze the whole image.",
    )
    p_proc.add_argument(
        "--centerline", choices=CENTERLINE_METHODS, default=None,
        help="line kinks are judged on and fibers are measured along; "
             "overrides centerline_method in --params. Default: the parameter "
             "file's value, otherwise half_max_025w (the half-maximum midpoint "
             "line smoothed over a quarter of the apparent width). The line "
             "is recorded in the bundle and every reader measures along it",
    )
    p_proc.add_argument(
        "--strict", action="store_true",
        help="fail when the --params file contains unknown keys "
             "(catches typos that would silently fall back to defaults)",
    )
    p_proc.set_defaults(func=cmd_process)

    p_show = sub.add_parser(
        "show-params",
        help="print default analysis parameters as JSON",
    )
    p_show.set_defaults(func=cmd_show_params)

    p_export = sub.add_parser(
        "export",
        help="export .b2z bundles to standard formats (NumPy .npz or CSV)",
    )
    p_export.add_argument(
        "inputs", nargs="+",
        help="input .b2z bundle files (glob patterns are expanded)",
    )
    p_export.add_argument(
        "--format", choices=("npz", "csv"), default="npz",
        help="output format: one .npz archive per bundle (default), "
             "or one CSV file per array key",
    )
    p_export.add_argument(
        "--output-dir", metavar="DIR",
        help="directory for exported files (default: next to each bundle)",
    )
    p_export.set_defaults(func=cmd_export)

    p_measure = sub.add_parser(
        "measure",
        help="trace fibers in .b2z bundles and write per-fiber statistics CSV",
    )
    p_measure.add_argument(
        "inputs", nargs="+",
        help="input .b2z bundle files or folders "
             "(glob patterns are expanded; folders take all bundles inside)",
    )
    p_measure.add_argument(
        "--scale-um", type=float, default=None, metavar="UM",
        help="full physical image width (X) in micrometers; the X pixel size "
             "is scale / image width. Applied to both axes unless --scale-y-um "
             "is given. Optional: when omitted, the scan size recorded in each "
             "bundle is used; bundles without a recorded scan size are reported "
             "as failures.",
    )
    p_measure.add_argument(
        "--scale-y-um", type=float, default=None, metavar="UM",
        help="full physical image height (Y) in micrometers for rectangular "
             "scans; the Y pixel size is scale / image height. Requires "
             "--scale-um. When omitted, the Y size equals --scale-um.",
    )
    p_measure.add_argument(
        "--output-dir", metavar="DIR",
        help="directory for <stem>_fibers.csv outputs "
             "(default: next to each bundle)",
    )
    p_measure.set_defaults(func=cmd_measure)

    p_profiles = sub.add_parser(
        "profiles",
        help="write the height profile of every fiber in .b2z bundles "
             "(the data of GUI04's profile plot) to one CSV",
    )
    p_profiles.add_argument(
        "inputs", nargs="+",
        help="input .b2z bundle files or folders "
             "(glob patterns are expanded; folders take all bundles inside)",
    )
    p_profiles.add_argument(
        "--output", metavar="CSV", required=True,
        help="output long-format CSV, one row per point along each fiber "
             "(columns: " + ", ".join(PROFILE_CSV_COLUMNS) + ")",
    )
    p_profiles.add_argument(
        "--curated", action="store_true",
        help="apply the exclusions and fiber connections saved in GUI04 "
             "(<stem>_excluded.json, <stem>_connect.json), so the fibers and "
             "their fiber_index are those of GUI04's fiber table without a "
             "height filter. Without it every skeleton fragment is one fiber.",
    )
    p_profiles.add_argument(
        "--scale-um", type=float, default=None, metavar="UM",
        help="full physical image width (X) in micrometers, as for measure. "
             "Optional: when omitted, the scan size recorded in each bundle "
             "is used.",
    )
    p_profiles.add_argument(
        "--scale-y-um", type=float, default=None, metavar="UM",
        help="full physical image height (Y) in micrometers for rectangular "
             "scans, as for measure. Requires --scale-um.",
    )
    p_profiles.set_defaults(func=cmd_profiles)

    p_heights = sub.add_parser(
        "heights",
        help="collect skeleton-pixel heights (GUI03 histogram data) "
             "from .b2z bundles",
    )
    p_heights.add_argument(
        "inputs", nargs="+",
        help="input .b2z bundle files or folders "
             "(glob patterns are expanded; folders take all bundles inside)",
    )
    p_heights.add_argument(
        "--output", metavar="CSV",
        help="write all height values to a long-format CSV "
             "(columns: bundle, height_nm)",
    )
    p_heights.set_defaults(func=cmd_heights)

    p_validate = sub.add_parser(
        "validate",
        help="check .b2z bundles against the bundle contract "
             "(keys, shapes, units, format version)",
    )
    p_validate.add_argument(
        "inputs", nargs="+",
        help="input .b2z bundle files or folders "
             "(glob patterns are expanded; folders take all bundles inside)",
    )
    p_validate.set_defaults(func=cmd_validate)

    p_bgquality = sub.add_parser(
        "bgquality",
        help="report background-estimation quality metrics for .b2z bundles "
             "(halo beside fibers, stripe residual, fiber-mask footprint)",
    )
    p_bgquality.add_argument(
        "inputs", nargs="+",
        help="input .b2z bundle files or folders "
             "(glob patterns are expanded; folders take all bundles inside)",
    )
    p_bgquality.add_argument(
        "--union-mask", action="store_true",
        help="score every bundle over the union of all their fiber masks, so "
             "runs that differ only in bg_method are compared on one identical "
             "pixel set. Requires all inputs to share one image shape.",
    )
    p_bgquality.add_argument(
        "--csv", metavar="CSV",
        help="write one row per bundle to a comparison CSV",
    )
    p_bgquality.set_defaults(func=cmd_bgquality)

    p_compare = sub.add_parser(
        "bgcompare",
        help="compare two processing conditions run on the same inputs: "
             "metrics, fiber-population split, and side-by-side images",
    )
    p_compare.add_argument(
        "compare", nargs=2, metavar="DIR",
        help="two directories of .b2z bundles produced from the same inputs "
             "under different settings; bundles are paired by filename",
    )
    p_compare.add_argument(
        "--min-fiber-um", type=float, default=1.0, metavar="UM",
        help="length at or above which a traced object counts as a real fiber "
             "rather than a fragment (default: 1.0). The two groups are always "
             "reported separately, because a pooled median over a population "
             "whose composition changed measures the composition, not the "
             "measurement.",
    )
    p_compare.add_argument(
        "--output-dir", metavar="DIR",
        help="directory for the <stem>_compare.png image panels "
             "(default: current directory)",
    )
    p_compare.add_argument(
        "--csv", metavar="CSV",
        help="write one row per bundle and condition to a comparison CSV",
    )
    p_compare.set_defaults(func=cmd_bgquality_compare)

    p_convert = sub.add_parser(
        "convert",
        help="convert AFM files this software cannot read into .gwy files "
             "through Gwyddion (needs the optional 'convert' dependency)",
    )
    p_convert.add_argument(
        "inputs", nargs="+",
        help="input files or folders (glob patterns are expanded; folders "
             "take every file inside except .txt/.csv/.gwy/.b2z/.json/.npy)",
    )
    p_convert.add_argument(
        "--timeout", type=float, metavar="SECONDS",
        default=gwy_convert.DEFAULT_TIMEOUT_S,
        help="stop a single conversion after this many seconds "
             f"(default: {gwy_convert.DEFAULT_TIMEOUT_S:g})",
    )
    p_convert.set_defaults(func=cmd_convert)

    return parser


def main(argv: list[str] | None = None) -> int:
    """
    Parse arguments and dispatch to the selected subcommand.
    引数を解析し、選択されたサブコマンドへ振り分ける。

    Parameters
    ----------
    argv
        Arguments without the program name; ``None`` reads them from
        ``sys.argv``.
        プログラム名を除いた引数。``None`` なら ``sys.argv`` から読む。

    Returns
    -------
    int
        Exit code of the subcommand.
        サブコマンドの終了コード。
    """
    parser = build_parser()
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
