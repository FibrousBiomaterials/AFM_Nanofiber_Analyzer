# -*- coding: utf-8 -*-
"""
Every number in the algorithm documents cites a source that still holds.
アルゴリズム解説文書のすべての数値が、今も成り立つ出典を示している。

The rules are those of `scripts/check_doc_numbers.py`; this test runs them in
CI, where the pre-commit hook cannot be skipped around.
規則は `scripts/check_doc_numbers.py` のものであり、本テストは pre-commit フックを
迂回できない CI でそれを実行する。
"""

from __future__ import annotations

import copy
import importlib.util
import json
import sys
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[1]

# scripts/measure_docs.py follows the executed code with sys.monitoring (3.12+).
# scripts/measure_docs.py は実行されたコードを sys.monitoring（3.12 以上）で追う。
requires_sys_monitoring = pytest.mark.skipif(
    sys.version_info < (3, 12),
    reason="scripts/measure_docs.py needs Python 3.12 or later (sys.monitoring)")


def _checker():
    sys.path.insert(0, str(PROJECT_ROOT / "scripts"))
    spec = importlib.util.spec_from_file_location(
        "check_doc_numbers", PROJECT_ROOT / "scripts" / "check_doc_numbers.py")
    module = importlib.util.module_from_spec(spec)
    # dataclasses resolves annotations through sys.modules.
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def checker():
    return _checker()


def test_every_number_in_the_algorithm_documents_has_a_valid_source(checker):
    """
    No number lacks a marker, and every marker matches what it cites.
    印の無い数値が無く、すべての印が引用先と一致する。
    """
    problems = checker.check(checker.doc_excerpts.read_worktree)
    assert not problems, "\n".join(problems[:40])


def _reader(files):
    return lambda rel: files.get(rel)


def _with(checker, en: str, ja: str, measurements: str = "", pending: str = ""):
    # Only the first pair is under test; the other documents are present and empty.
    files = {doc: "" for doc in checker.DOCS}
    files.update({checker.DOCS[0]: en, checker.DOCS[1]: ja})
    if measurements:
        files[checker.MEASUREMENTS] = measurements
    if pending:
        files[checker.PENDING] = pending
    return checker.check(_reader(files))


def test_an_unmarked_number_is_refused(checker):
    """A new number with no marker fails, in either language."""
    problems = _with(checker, "The rule found 60 kinks.\n", "60 件見つけた。\n")
    assert sum("has no source marker" in p for p in problems) == 2


def test_a_measured_number_must_equal_its_recording(checker):
    """``m:`` compares at the written precision and catches a wrong value."""
    data = ('{"snapshots": {}, "experiments": {"e": {"snapshot": "x", '
            '"values": {"a": 0.1149, "r": [56, 62]}}}}')
    good = "0.11<!--m:e.a--> and 56–62<!--m:e.r-->\n"
    assert _with(checker, good, good, data) == []
    bad = "0.12<!--m:e.a--> and 56–61<!--m:e.r-->\n"
    problems = _with(checker, bad, bad, data)
    assert sum("does not match" in p for p in problems) == 4


def test_a_code_constant_is_read_from_the_code(checker):
    """``c:`` resolves a dataclass field default and a transform of it."""
    ok = ("3<!--c:afm_nanofiber_analyzer/pipeline.py::ProcParams.mask_dilation--> "
          "30<!--c:afm_nanofiber_analyzer/pipeline.py::ProcParams.kinkangle_deg|180 - v-->\n")
    # Only the first pair is under test; the other documents are present and empty.
    others = {doc: "" for doc in checker.DOCS[2:]}
    files = {checker.DOCS[0]: ok, checker.DOCS[1]: ok, **others}

    def read(rel):
        if rel in files:
            return files[rel]
        if rel in (checker.PENDING, checker.MEASUREMENTS):
            return None
        return checker.doc_excerpts.read_worktree(rel)

    assert checker.check(read) == []
    wrong = "4<!--c:afm_nanofiber_analyzer/pipeline.py::ProcParams.mask_dilation-->\n"
    files = {checker.DOCS[0]: wrong, checker.DOCS[1]: wrong, **others}
    assert sum("does not match" in p for p in checker.check(read)) == 2


def test_the_two_languages_cite_the_same_sources(checker):
    """A source cited in one language only is reported."""
    problems = _with(checker, "4<!--x:2 + 2-->\n", "4<!--x:1 + 3-->\n")
    assert any("cite different sources" in p for p in problems)


def test_exempt_positions_are_not_numbers(checker):
    """Code, math, headings, section references and versions are not checked."""
    text = ("# Heading 4\n"
            "1. Item `x = 5` in §4.2 of 1.0.0, see $W/4$ and [a](b3.md).\n"
            "```\n7\n```\n$$\n8\n$$\n"
            "A note <!-- TODO(review): 9 on one line --> and\n"
            "<!-- TODO(review): a note over\ntwo lines with 10 -->\n")
    assert _with(checker, text, text) == []


def _measure_docs():
    sys.path.insert(0, str(PROJECT_ROOT / "scripts"))
    spec = importlib.util.spec_from_file_location(
        "measure_docs", PROJECT_ROOT / "scripts" / "measure_docs.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def test_the_golden_digest_ignores_layout_and_follows_the_values(checker):
    """
    One golden gives one digest however it is laid out; another value moves it.
    同じゴールデンは体裁によらず同じダイジェストになり、値が違えば変わる。
    """
    def digest(*texts):
        return checker.golden_digest(_reader(dict(zip(checker.GOLDENS, texts))))

    assert digest('{"a": 1, "b": [2.5, 3]}', "{}") \
        == digest('{\r\n  "b": [2.5, 3],\r\n  "a": 1\r\n}\r\n', "{}")
    assert digest('{"a": 1}', "{}") != digest('{"a": 2}', "{}")
    assert digest('{"a": 1}', "{}") != digest('{"a": 1}', '{"c": 0}')
    # A golden that is absent is not the same as an empty one.
    assert digest("{}", "{}") != checker.golden_digest(_reader({checker.GOLDENS[0]: "{}"}))


def test_a_recording_is_stale_only_when_code_and_goldens_both_moved(checker):
    """
    Changed code alone, or moved goldens alone, leaves a recording valid.
    コードだけが変わっても、ゴールデンだけが動いても、記録は有効なままである。

    A change that reaches the same result another way changes the code and
    not the goldens, and measuring again would cost every experiment's run
    time. A recording with no golden digest is judged by its code alone.
    同じ結果に別の方法で到達する変更は、コードを変えるがゴールデンは変えない。
    測り直せば全実験の実行時間がかかる。ゴールデンのダイジェストを持たない記録は、
    コードだけで判定する。
    """
    rel = "afm_nanofiber_analyzer/fiber.py"
    current = checker.doc_excerpts.code_symbol_digests(
        checker.doc_excerpts.read_worktree(rel))
    symbol = sorted(current)[0]
    other_code = copy.deepcopy(current)
    other_code[symbol] = "another digest"
    goldens = dict(zip(checker.GOLDENS, ('{"a": 1}', '{"b": 2}')))

    def read(path):
        return goldens[path] if path in goldens else checker.doc_excerpts.read_worktree(path)

    recorded_goldens = checker.golden_digest(read)

    def stale(code, golden_field):
        entry = {"snapshot": "s", "values": {}, **golden_field}
        measurements = {"snapshots": {"s": {rel: code}}, "experiments": {"e": entry}}
        return checker.stale_experiments(measurements, {"e"}, read)

    assert stale(other_code, {"goldens": recorded_goldens}) == {}
    assert stale(current, {"goldens": "the goldens of another day"}) == {}
    assert stale(other_code, {"goldens": "the goldens of another day"}) \
        == {"e": [f"{rel}: changed {symbol}"]}
    assert stale(other_code, {}) == {"e": [f"{rel}: changed {symbol}"]}
    assert stale(current, {}) == {}


def test_a_recording_that_lists_its_definitions_is_stale_only_through_them(checker):
    """
    A recording with ``depends`` ignores a change to a definition it never ran.
    ``depends`` を持つ記録は、一度も実行しなかった定義の変更を無視する。

    A recording without ``depends`` is still judged on the whole module.
    ``depends`` を持たない記録は、これまでどおりモジュール全体で判定する。
    """
    rel = "afm_nanofiber_analyzer/fiber.py"
    current = checker.doc_excerpts.code_symbol_digests(
        checker.doc_excerpts.read_worktree(rel))
    ran, other = sorted(k for k in current if not k.startswith("<"))[:2]

    def stale(changed, depends):
        code = copy.deepcopy(current)
        code[changed] = "another digest"
        entry = {"snapshot": "s", "values": {}, "goldens": "the goldens of another day"}
        if depends is not None:
            entry["depends"] = depends
        measurements = {"snapshots": {"s": {rel: code}}, "experiments": {"e": entry}}
        return checker.stale_experiments(
            measurements, {"e"}, checker.doc_excerpts.read_worktree)

    assert stale(other, {rel: [ran]}) == {}
    assert stale(ran, {rel: [ran]}) == {"e": [f"{rel}: changed {ran}"]}
    assert stale(ran, {"afm_nanofiber_analyzer/imp_tools.py": []}) == {}
    assert stale(other, None) == {"e": [f"{rel}: changed {other}"]}


def test_a_stale_recording_blocks_only_a_release(checker, capsys):
    """
    A stale recording is a warning by default and a problem with ``--release``.
    古い記録は、既定では警告で、``--release`` を付けたときだけ問題になる。

    Measuring again takes tens of minutes, so it is required before a release
    rather than at every commit.
    測り直しには数十分かかるため、それはコミットごとではなくリリースの前に求める。
    """
    measurements = json.dumps({
        "snapshots": {"s": {"afm_nanofiber_analyzer/fiber.py": {"Fiber": "a digest of another day"}}},
        "experiments": {"e": {"snapshot": "s", "values": {"a": 0.5},
                              "goldens": "the goldens of another day"}},
    })
    files = {doc: "" for doc in checker.DOCS}
    files.update({checker.DOCS[0]: "A 0.5<!--m:e.a--> value.",
                  checker.DOCS[1]: "値 0.5<!--m:e.a-->。",
                  checker.MEASUREMENTS: measurements})
    assert checker.check(_reader(files)) == []
    assert "measurement 'e' is stale" in capsys.readouterr().err
    blocking = checker.check(_reader(files), stale_blocks=True)
    assert len(blocking) == 1 and "measurement 'e' is stale" in blocking[0]


@requires_sys_monitoring
def test_a_measurement_lists_the_definitions_it_ran(tmp_path, monkeypatch):
    """
    ``record`` lists the project definitions an experiment executed.
    ``record`` は、実験が実行したプロジェクトの定義を列挙する。

    The definitions the executed code names are listed with it, and an
    experiment that starts a child process lists none, because the code that
    process runs cannot be seen.
    実行したコードが名指す定義も合わせて列挙する。子プロセスを起動した実験は、
    そのプロセスが実行するコードが見えないため、何も列挙しない。
    """
    import subprocess

    import numpy as np
    from afm_nanofiber_analyzer import imp_tools

    measure_docs = _measure_docs()
    path = tmp_path / "doc_measurements.json"
    monkeypatch.setattr(measure_docs, "MEASUREMENTS", path)

    def ends():
        skeleton = np.zeros((5, 5), dtype=np.uint8)
        skeleton[2, 1:4] = 1
        return {"ends": int(imp_tools.endPoints(skeleton).sum())}

    def spawns():
        subprocess.run([sys.executable, "-c", "pass"], check=True)
        return {"a": 1}

    monkeypatch.setitem(measure_docs.EXPERIMENTS, "ends",
                        dict(func=ends, roots=[], description="d"))
    monkeypatch.setitem(measure_docs.EXPERIMENTS, "spawns",
                        dict(func=spawns, roots=[], description="d"))
    measure_docs.record(["ends", "spawns"])
    data = json.loads(path.read_text(encoding="utf-8"))
    ran = data["experiments"]["ends"]["depends"]["afm_nanofiber_analyzer/imp_tools.py"]
    assert "endPoints" in ran
    assert "_hitmiss_union" in ran
    assert "remove_Lcorner" not in ran
    assert "depends" not in data["experiments"]["spawns"]


@requires_sys_monitoring
def test_a_measurement_records_the_goldens_it_was_made_beside(tmp_path, monkeypatch, checker):
    """
    ``record`` writes the digest of the goldens beside an experiment's values.
    ``record`` は、実験の値とともにゴールデンのダイジェストを書く。
    """
    measure_docs = _measure_docs()
    path = tmp_path / "doc_measurements.json"
    monkeypatch.setattr(measure_docs, "MEASUREMENTS", path)
    monkeypatch.setitem(measure_docs.EXPERIMENTS, "quick",
                        dict(func=lambda: {"a": 1}, roots=[], description="d"))
    measure_docs.record(["quick"])
    data = json.loads(path.read_text(encoding="utf-8"))
    entry = data["experiments"]["quick"]
    assert entry["values"] == {"a": 1}
    assert entry["goldens"] == checker.golden_digest(checker.doc_excerpts.read_worktree)
    assert data["_comment"] == measure_docs.RECORD_COMMENT
