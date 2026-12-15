# -*- coding: utf-8 -*-
"""
Keep `docs/algorithms.md` honest about the code it describes.
`docs/algorithms.md` の記述をコード側と一致させ続けるためのテスト。

The algorithm document explains what background calibration, binarization,
skeletonization, and kink detection do, referencing the source by symbol name.
Prose has no compiler, so three mechanical checks stand in for one:
アルゴリズム解説文書は、背景補正・二値化・細線化・キンク検出の内容をシンボル名
でソースを参照しながら説明する。散文にはコンパイラが無いため、代わりに 3 つの
機械的検査を置く。

1. Every project symbol the document names still exists. This catches a rename
   or removal immediately and needs no manual bookkeeping.
2. Every user-settable parameter is documented, so a new `ProcParams` field
   cannot ship without an explanation.
3. The code of the four algorithm modules is fingerprinted with comments and
   docstrings removed. A change to what the code *computes* fails this test
   until the document has been reviewed and the fingerprint updated; a change
   to comments, docstrings, or formatting does not.

Check 3 is a tripwire, not a proof: nothing forces the person updating the
fingerprint to have actually reread the document. It exists so a change to the
algorithms cannot pass through *unnoticed*, which is the failure mode that
turns documentation into fiction. The rule that the document is updated as part
of such a change lives in `AGENTS.md` section 8.13.
検査 3 は proof ではなく tripwire である。指紋を更新する人が実際に文書を読み
直したことを強制するものではない。アルゴリズムの変更が *気づかれずに* 通過する
ことを防ぐためにあり、それこそが文書を虚構に変える失敗様式である。そうした変更
の一部として文書を更新するという規則は `AGENTS.md` 8.13 節にある。

Regenerate the fingerprints after reviewing the document:
文書を見直したうえで指紋を再生成するには:

    .venv\\Scripts\\python.exe tests\\test_algorithm_docs.py --update
"""

import ast
import dataclasses
import json
import re
import sys
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

DOC_EN = PROJECT_ROOT / "docs" / "algorithms.md"
DOC_JA = PROJECT_ROOT / "docs" / "algorithms.ja.md"
MANIFEST = Path(__file__).with_name("algorithm_doc_manifest.json")
LIB_DIR = PROJECT_ROOT / "afm_nanofiber_analyzer"

# The four stages the document explains. A change inside one of these is what
# the fingerprint check reacts to.
# 文書が説明する 4 ステージ。指紋検査が反応するのはこれらの内部変更である。
ALGORITHM_MODULES = (
    "afm_nanofiber_analyzer/bg_calibrator.py",
    "afm_nanofiber_analyzer/segmenter.py",
    "afm_nanofiber_analyzer/skeletonizer.py",
    "afm_nanofiber_analyzer/kink_detector.py",
    "afm_nanofiber_analyzer/centerline.py",
)

# A backticked span that is a dotted Python path, e.g. `Segmenter._binaryzation`
# or `bg_calibrator.BG_METHOD_NAMES`.
_DOTTED = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*(?:\.[A-Za-z_][A-Za-z0-9_]*)+$")
# A backticked span that is a single snake_case identifier, e.g. `mask_dilation`
# or `_extract_fiber`. The underscore requirement is what keeps ordinary prose
# in backticks (`trendfill`, `tophat`, `nm`) out of the check.
# 単一の snake_case 識別子。アンダースコアを必須にすることで、バッククォート内の
# 通常の語（`trendfill`、`tophat`、`nm`）を検査対象から外す。
_SNAKE = re.compile(r"^_?[a-z][a-z0-9]*(?:_[a-z0-9]+)+_?$")
_CODE_SPAN = re.compile(r"`([^`\n]+)`")


def _iter_code_spans(text: str) -> list[str]:
    """
    Yield the contents of every inline code span, skipping fenced blocks.
    フェンス付きブロックを除き、各インラインコードスパンの内容を返す。
    """
    spans: list[str] = []
    in_fence = False
    for line in text.splitlines():
        if line.lstrip().startswith("```"):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        spans.extend(_CODE_SPAN.findall(line))
    return spans


def _index_lib() -> tuple[dict[str, set[str]], dict[str, set[str]], set[str]]:
    """
    Index every name defined under `afm_nanofiber_analyzer/`, without importing anything.
    `afm_nanofiber_analyzer/` 配下で定義された名前を、import せずに索引化する。

    Returns
    -------
    tuple
        ``(module_names, class_names, all_names)`` mapping module stem to its
        top-level names, class name to its attributes, and the flat union of
        every name including function parameters.
        ``(module_names, class_names, all_names)``。モジュール名 → トップレベル
        名、クラス名 → 属性、および関数引数を含む全名称の平坦な和集合。

    Notes
    -----
    Parsing rather than importing keeps this test independent of optional and
    heavy dependencies: `afm_nanofiber_analyzer.ui_tools` imports tkinter at module level, which is
    absent on headless runners.
    import ではなく解析するのは、任意依存・重量依存からテストを独立させるため
    である。`afm_nanofiber_analyzer.ui_tools` はモジュールレベルで tkinter を import するが、
    ヘッドレス環境には存在しない。
    """
    modules: dict[str, set[str]] = {}
    classes: dict[str, set[str]] = {}
    everything: set[str] = set()

    for path in sorted(LIB_DIR.glob("*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        top: set[str] = set()
        for node in tree.body:
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                top.add(node.name)
            elif isinstance(node, ast.Assign):
                top.update(t.id for t in node.targets if isinstance(t, ast.Name))
            elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
                top.add(node.target.id)
        modules[path.stem] = top
        everything |= top

        for node in ast.walk(tree):
            if isinstance(node, ast.ClassDef):
                attrs = classes.setdefault(node.name, set())
                for item in ast.walk(node):
                    if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)):
                        attrs.add(item.name)
                        continue
                    if isinstance(item, ast.AnnAssign):
                        targets = [item.target]
                    elif isinstance(item, ast.Assign):
                        targets = list(item.targets)
                    else:
                        continue
                    for target in targets:
                        if isinstance(target, ast.Name):
                            attrs.add(target.id)
                        # `self.foo = ...` and `self.foo: T = ...` inside a
                        # method both declare an attribute; the annotated form
                        # is how `ProcessedImage` declares every stage output.
                        # メソッド内の `self.foo = ...` と `self.foo: T = ...`
                        # はどちらも属性の宣言であり、`ProcessedImage` は各段の
                        # 出力を注釈付きの形で宣言している。
                        elif (isinstance(target, ast.Attribute)
                              and isinstance(target.value, ast.Name)
                              and target.value.id == "self"):
                            attrs.add(target.attr)
                everything |= attrs
            elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                args = node.args
                for arg in (*args.posonlyargs, *args.args, *args.kwonlyargs):
                    everything.add(arg.arg)

    return modules, classes, everything


def _unresolved_symbols(text: str) -> list[str]:
    """
    Return the project symbols the document names that no longer exist.
    文書が名指ししているが既に存在しないプロジェクトシンボルを返す。

    Notes
    -----
    A dotted span is checked only when its first component is a `afm_nanofiber_analyzer/` module or
    a class defined there; anything else is a third-party reference such as
    `skimage.filters.threshold_local` and is out of scope. A bare snake_case
    span is checked against the flat name index. Both rules are conservative by
    design: they never invent a requirement the document did not make, so a
    failure always means a real reference went stale.
    ドット付きスパンは、先頭要素が `afm_nanofiber_analyzer/` のモジュールかそこで定義されたクラスの
    場合にのみ検査する。それ以外は `skimage.filters.threshold_local` のような
    サードパーティ参照であり対象外である。素の snake_case スパンは平坦な名称索引
    と照合する。どちらの規則も意図的に保守的であり、文書がしていない要求を作り
    出さない。したがって失敗は常に実在の参照が陳腐化したことを意味する。
    """
    modules, classes, everything = _index_lib()
    missing: list[str] = []

    for span in _iter_code_spans(text):
        if _DOTTED.match(span):
            head, second, *rest = span.split(".")
            if head in modules:
                if second not in modules[head]:
                    missing.append(span)
                elif rest and second in classes and rest[0] not in classes[second]:
                    missing.append(span)
            elif head in classes and second not in classes[head]:
                missing.append(span)
        elif _SNAKE.match(span) and span not in everything:
            missing.append(span)

    return sorted(set(missing))


def _current_digests() -> dict[str, dict[str, str]]:
    """Per-definition fingerprints of each algorithm module (`doc_excerpts`)."""
    excerpts = _doc_excerpts()
    return {
        rel: excerpts.code_symbol_digests((PROJECT_ROOT / rel).read_text(encoding="utf-8"))
        for rel in ALGORITHM_MODULES
    }


def _headings(text: str) -> list[str]:
    """Return the ``#`` prefix of every heading, outside fenced code blocks."""
    levels: list[str] = []
    in_fence = False
    for line in text.splitlines():
        if line.lstrip().startswith("```"):
            in_fence = not in_fence
            continue
        if not in_fence and line.startswith("#"):
            levels.append(line.split(" ", 1)[0])
    return levels


@pytest.fixture(scope="module")
def doc_en() -> str:
    return DOC_EN.read_text(encoding="utf-8")


@pytest.fixture(scope="module")
def doc_ja() -> str:
    return DOC_JA.read_text(encoding="utf-8")


def test_algorithm_documents_exist():
    """Both language versions of the algorithm document are present."""
    assert DOC_EN.is_file(), f"{DOC_EN} is missing"
    assert DOC_JA.is_file(), f"{DOC_JA} is missing"


@pytest.mark.parametrize("language", ["en", "ja"])
def test_documented_symbols_exist(language, doc_en, doc_ja):
    """Every project symbol the document names still exists in the source."""
    text = doc_en if language == "en" else doc_ja
    missing = _unresolved_symbols(text)
    assert not missing, (
        "docs/algorithms"
        + ("" if language == "en" else ".ja")
        + ".md references symbols that no longer exist: "
        + ", ".join(missing)
        + "\nRename them in the document, or correct the reference."
    )


@pytest.mark.parametrize("language", ["en", "ja"])
def test_every_proc_params_field_is_documented(language, doc_en, doc_ja):
    """
    Every user-settable analysis parameter appears in the document.
    利用者が設定できる解析パラメータがすべて文書に登場する。
    """
    from afm_nanofiber_analyzer.pipeline import ProcParams

    text = doc_en if language == "en" else doc_ja
    missing = [
        field.name
        for field in dataclasses.fields(ProcParams)
        if not re.search(
            r"(?<![A-Za-z0-9_])" + re.escape(field.name) + r"(?![A-Za-z0-9_])", text
        )
    ]
    assert not missing, (
        "ProcParams fields with no explanation in docs/algorithms"
        + ("" if language == "en" else ".ja")
        + ".md: "
        + ", ".join(missing)
    )


@pytest.mark.parametrize("language", ["en", "ja"])
def test_every_background_method_is_documented(language, doc_en, doc_ja):
    """Each selectable background method has an explanation."""
    from afm_nanofiber_analyzer.bg_calibrator import BG_METHOD_NAMES, BG_METHOD_REMOVED

    text = doc_en if language == "en" else doc_ja
    missing = [name for name in BG_METHOD_NAMES if name not in text]
    assert not missing, f"undocumented bg_method values: {', '.join(missing)}"
    # A removed method still needs a mention, so a user holding an old
    # `_param.json` learns why the run stops instead of only seeing an error.
    # 削除済みの方式も記載が要る。古い `_param.json` を持つ利用者が、エラー
    # だけを見るのではなく実行が止まる理由を知れるようにするためである。
    missing_removed = [name for name in BG_METHOD_REMOVED if name not in text]
    assert not missing_removed, (
        f"removed bg_method values with no explanation: {', '.join(missing_removed)}"
    )


def test_document_pair_shares_one_structure(doc_en, doc_ja):
    """
    The English and Japanese documents have the same heading skeleton.
    英語版と日本語版の見出し構造が一致する。

    Notes
    -----
    They are a synchronized pair like the README pair, so a section added to one
    and not the other is a synchronization failure, not a translation choice.
    README の対と同様に同期されたペアであるため、片方にだけ節が追加された状態は
    翻訳上の判断ではなく同期漏れである。
    """
    assert _headings(doc_en) == _headings(doc_ja), (
        "docs/algorithms.md and docs/algorithms.ja.md have diverged in "
        "structure; add the corresponding section to the other file."
    )


def _doc_excerpts():
    """Import the shared excerpt checker from `scripts/`."""
    scripts = str(PROJECT_ROOT / "scripts")
    if scripts not in sys.path:
        sys.path.insert(0, scripts)
    import doc_excerpts

    return doc_excerpts


def test_quoted_code_matches_the_source(doc_en, doc_ja):
    """
    Every ``# source:`` excerpt still matches the code it names, and both
    language versions quote identical code.
    すべての ``# source:`` コード片が名指したコードと一致し、両言語版が同一の
    コードを引用している。
    """
    excerpts = _doc_excerpts()
    docs = {"docs/algorithms.md": doc_en, "docs/algorithms.ja.md": doc_ja}
    problems, quoted = excerpts.check_pair_excerpts(docs)
    assert not problems, (
        "\n".join(problems)
        + "\nUpdate the excerpts, and the explanation around them, in both "
        "docs/algorithms.md and docs/algorithms.ja.md."
    )
    # Each stage is explained with its code, so the stages' entry points must
    # be among the quoted symbols; an empty set would make this test vacuous.
    # 各段はコードとともに説明するため、各段の入口は引用対象に含まれていなければ
    # ならない。空集合ではこの検査が空振りになる。
    for key in (
        "afm_nanofiber_analyzer/bg_calibrator.py::BGCalibrator.__call__",
        "afm_nanofiber_analyzer/segmenter.py::Segmenter.__call__",
        "afm_nanofiber_analyzer/skeletonizer.py::Skeletonizer.__call__",
        "afm_nanofiber_analyzer/kink_detector.py::KinkDetector.__call__",
        "afm_nanofiber_analyzer/kink_detector.py::KinkDetector.judge_line",
        "afm_nanofiber_analyzer/kink_detector.py::_arm_interior_angle",
    ):
        assert key in quoted["docs/algorithms.md"], f"{key} is not quoted"


def test_stale_excerpt_is_detected(doc_en, doc_ja):
    """An excerpt that no longer matches the code is reported."""
    excerpts = _doc_excerpts()

    def reader(rel):
        text = excerpts.read_worktree(rel)
        if rel == "afm_nanofiber_analyzer/kink_detector.py":
            text = text.replace("_ARM_GAP_WIDTHS = 0.5", "_ARM_GAP_WIDTHS = 0.4")
        return text

    docs = {"docs/algorithms.md": doc_en, "docs/algorithms.ja.md": doc_ja}
    problems, _quoted = excerpts.check_pair_excerpts(docs, reader)
    assert any("_ARM_GAP_WIDTHS" in p for p in problems), problems


_COMMENT_SOURCE = "def f(x):\n    a = x + 1\n    return a\n"


def _comment_doc(comment: str, code: str = "a = x + 1\nreturn a") -> str:
    """A document with one excerpt of ``m.py::f`` carrying ``comment``."""
    return f"text\n\n```python\n# source: m.py::f\n{comment}\n{code}\n```\n"


def _comment_problems(doc_en: str, doc_ja: str) -> list:
    """Check a document pair against `_COMMENT_SOURCE`."""
    excerpts = _doc_excerpts()
    problems, _quoted = excerpts.check_pair_excerpts(
        {"en.md": doc_en, "ja.md": doc_ja}, {"m.py": _COMMENT_SOURCE}.get
    )
    return problems


@pytest.mark.parametrize("comment_en, comment_ja", [
    ("# add one", "# 足す"),
    ("# Step 2: add (§2.1)", "# 手順 2：足す（§2.1）"),
])
def test_excerpt_comments_may_differ_by_language(comment_en, comment_ja):
    """
    Each language explains the same code in comments of its own language.
    各言語は、同じコードをそれぞれの言語のコメントで説明できる。
    """
    assert _comment_problems(_comment_doc(comment_en), _comment_doc(comment_ja)) == []


def test_number_in_an_excerpt_comment_is_rejected():
    """
    A number other than a step or section label or a literal of the quoted code belongs in the checked prose.
    手順・節の番号と引用コードのリテラル以外の数は、検査される本文に書く。
    """
    problems = _comment_problems(_comment_doc("# add 0.3 nm"), _comment_doc("# 0.3 nm を足す"))
    assert len(problems) == 2, problems
    assert all("comment holds a number" in p for p in problems), problems


def test_literal_of_the_quoted_code_may_appear_in_a_comment():
    """
    A comment may name a literal of its own excerpt, which the source comparison checks.
    コメントは自分のコード片のリテラルを書ける。その値はソースとの照合で検査される。
    """
    assert _comment_problems(_comment_doc("# add 1 to x"), _comment_doc("# x に1を足す")) == []


@pytest.mark.parametrize("comment", ["# add 10", "# add 1.0", "# add x1 and 2"])
def test_number_that_only_resembles_a_literal_is_rejected(comment):
    """
    Only the literal as written counts, not a longer number or a different spelling.
    書かれたとおりのリテラルだけを数え、それを含む長い数や別の表記は数えない。
    """
    problems = _comment_problems(_comment_doc(comment), _comment_doc(comment))
    assert len(problems) == 2, problems


def test_trailing_comment_and_different_code_are_rejected():
    """
    A comment at the end of a code line no longer matches the source, and the
    two languages must still quote the same code.
    行末のコメントはソースと一致しなくなり、2 言語は同じコードを引用しなければならない。
    """
    trailing = _comment_problems(
        _comment_doc("# c", "a = x + 1  # add\nreturn a"),
        _comment_doc("# c", "a = x + 1  # 足す\nreturn a"),
    )
    assert any("no longer matches the source" in p for p in trailing), trailing
    different = _comment_problems(_comment_doc("# c"), _comment_doc("# c", "return a"))
    assert any("quote different code" in p for p in different), different


def test_algorithm_code_matches_documented_fingerprint():
    """
    What the algorithm modules compute is unchanged since the document was reviewed.
    アルゴリズムモジュールの計算が、文書の最終確認時から変わっていない。

    Notes
    -----
    Compared definition by definition (`doc_excerpts.computation_changes`), the
    same rule the pre-commit hook applies: comments, docstrings, and new
    definitions that no existing code uses do not count.
    pre-commit フックと同じ規則で定義ごとに比較する
    （`doc_excerpts.computation_changes`）。コメント・docstring・既存のコードが
    使わない新しい定義は数えない。
    """
    excerpts = _doc_excerpts()
    recorded = json.loads(MANIFEST.read_text(encoding="utf-8"))["modules"]
    moved = {}
    for rel in ALGORITHM_MODULES:
        source = (PROJECT_ROOT / rel).read_text(encoding="utf-8")
        others = [(PROJECT_ROOT / p).read_text(encoding="utf-8")
                  for p in excerpts.project_code_paths(PROJECT_ROOT) if p != rel]
        found = (excerpts.computation_changes(recorded[rel], source,
                                              excerpts.names_used_in(others))
                 if isinstance(recorded.get(rel), dict) else ["not recorded"])
        if found:
            moved[rel] = found
    assert not moved, (
        "the computation of "
        + "; ".join(f"{rel} ({', '.join(v[:5])})" for rel, v in sorted(moved.items()))
        + " changed since docs/algorithms.md was last reviewed.\n"
        "Review the affected sections of docs/algorithms.md and "
        "docs/algorithms.ja.md, update them if the explanation no longer "
        "matches, then refresh the fingerprints:\n"
        "    .venv\\Scripts\\python.exe tests\\test_algorithm_docs.py --update"
    )


def _update_manifest() -> None:
    """Rewrite the fingerprint manifest from the current sources."""
    payload = {
        "_comment": (
            "SHA-256 of each definition of each algorithm module, with comments "
            "and docstrings removed (scripts/doc_excerpts.code_symbol_digests). "
            "Refresh with "
            "`python tests/test_algorithm_docs.py --update` only after "
            "reviewing docs/algorithms.md against the change."
        ),
        "modules": _current_digests(),
    }
    MANIFEST.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    print(f"updated {MANIFEST}")


if __name__ == "__main__":
    if "--update" in sys.argv[1:]:
        _update_manifest()
    else:
        print(__doc__)
