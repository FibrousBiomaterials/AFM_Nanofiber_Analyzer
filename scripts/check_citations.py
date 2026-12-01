#!/usr/bin/env python3
"""Check that every literature citation records what it was checked against.
文献の引用ごとに、何で確かめたかが記録されていることを確認する。

A citation says two things: that a work exists with the bibliographic record
given, and that the work supports what the citing sentence attributes to it.
The second is the one that goes wrong silently. A comment attributed the
chain-code weights 0.948 and 1.340, and the figures +8.2% and +5.5% beside them,
to Kulpa (1977), and its record was marked verified after only 0.948 had been
found in the paper: Kulpa's diagonal weight is 0.948 * sqrt(2) = 1.3407, 1.340
is a coefficient sum from Vossepoel and Smeulders (1982, Table 3), and neither
paper states the two percentages. The bibliographic record was correct, so
nothing looked wrong. This script therefore keeps two records in
`tests/citation_records.json`, and requires each piece of evidence to name the
claim it supports and every number of the citing sentence to appear in the
evidence:
引用は 2 つのことを述べる。示した書誌の文献が実在すること、そしてその文献が、
引用している文がそれに帰していることを裏付けることである。黙って間違うのは後者で
ある。あるコメントはチェインコードの重み 0.948 と 1.340、およびその横の +8.2% と
+5.5% を Kulpa (1977) に帰しており、論文に 0.948 を見つけただけでその記録は確認済み
とされた。Kulpa の斜めの重みは 0.948 × sqrt(2) = 1.3407 であり、1.340 は Vossepoel
と Smeulders (1982, Table 3) の係数の和で、2 つの百分率はどちらの論文にも無い。書誌は
正しかったので誤りには見えなかった。そこで本スクリプトは
`tests/citation_records.json` に 2 種類の記録を持ち、証拠ごとに裏付ける主張を書かせ、
引用している文のすべての数値が証拠に現れることを求める。

``references``
    One entry per cited work: its bibliographic record and what the record was
    checked against (``record_source``). ``record_status`` is ``verified`` or
    ``unverified`` (with a ``note``).
    引用する文献ごとに 1 項目。書誌と、書誌を何で確かめたか（``record_source``）。
    ``record_status`` は ``verified`` か、``note`` 付きの ``unverified``。
``occurrences``
    One entry per place a work is cited: the file, the reference key, the text
    around the citation (``context``), what the citation is used to support
    (``supports``), and the evidence that the work supports it (``evidence``:
    one entry per claim of the citing sentence, each with the ``claim``, a
    ``source``, and a ``quote`` or what was ``observed``). ``status`` is
    ``verified`` or ``unverified`` (with a ``note``, or a ``downgraded`` reason
    when a verification was taken back). A verified occurrence fails when its
    citing sentence states a number that no evidence entry mentions, other than
    the years, volumes and pages of the works it cites: a number that is not the
    work's (a computation, another source) is recorded as an entry saying where
    it comes from. Editing the text around a citation changes its context, so
    the record no longer matches and the citation has to be checked again.
    文献を引用している箇所ごとに 1 項目。ファイル、文献のキー、引用の前後の文
    （``context``）、何の根拠として引いているか（``supports``）、文献がそれを
    裏付ける証拠（``evidence``。引用している文の主張ごとに 1 項目で、それぞれ
    ``claim``、``source``、``quote`` または ``observed`` を持つ）。``status`` は
    ``verified`` か、``note`` 付き（確認を取り消したときは理由 ``downgraded`` 付き）の
    ``unverified``。確認済みの引用は、引用している文が、引用した文献の年・巻・頁
    以外の数値で、どの証拠にも現れないものを述べていると失敗する。文献に由来しない
    数値（計算、別の出典）は、出どころを述べる証拠として記録する。引用の前後を
    編集すると文が変わって記録と一致しなくなるため、確かめ直す必要がある。

A citation is found wherever a capitalized surname (or two, joined by
"and", "&", 「と」 or 「・」, or followed by "et al." or 「ら」) is followed by a
year, directly or across Japanese text only; ``ignored`` lists matches that are
not citations, each with its reason. Japanese documents (``*.ja.md``) need no
records of their own: they must cite the same works as their English
counterpart, the same number of times.
引用は、大文字で始まる姓（「and」「&」「と」「・」で結んだ 2 つ、または「et al.」
「ら」を伴うもの）の後に年が、直接または日本語の文字だけを挟んで続く箇所として
見つける。引用でない一致は理由とともに ``ignored`` に挙げる。日本語の文書
（``*.ja.md``）は自分の記録を持たず、英語版と同じ文献を同じ回数引用していなければ
ならない。

The staged check refuses a commit that raises the number of unverified
occurrences of a reference in a file over what ``HEAD`` records, or adds an
unverified reference, so the unverified set only shrinks. A verification taken
back with a ``downgraded`` reason is the one exception (`check_shrinking`).
ステージ済みの検査は、あるファイルでのある文献の未確認の引用数を ``HEAD`` の記録
より増やすコミットや、未確認の文献を加えるコミットを拒否する。未確認の集合は減る
方向にしか変わらない。理由 ``downgraded`` を付けて確認を取り消すことだけは例外で
ある（`check_shrinking`）。

Only the standard library is imported, because the git hooks run outside the
project environment.
git フックはプロジェクト環境の外で動くため、標準ライブラリしか import しない。

Usage
-----
``python scripts/check_citations.py``                  check the working tree
``python scripts/check_citations.py --staged``         check the staged snapshot
``python scripts/check_citations.py --list-unverified`` print unverified records
``python scripts/check_citations.py --add-missing``    record unrecorded citations as unverified

Exit codes: 0 = clean, 1 = findings, 2 = usage or git error (fails closed).
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path
from typing import Dict, List, Optional, Tuple

sys.path.insert(0, str(Path(__file__).resolve().parent))

from doc_excerpts import ROOT, Reader, read_staged, read_worktree  # noqa: E402

RECORD = "tests/citation_records.json"

# The files whose citations are recorded. `paper.md` is not among them: every
# sentence of it already has a record of its own (scripts/check_paper_claims.py).
# 引用を記録するファイル。`paper.md` は含めない。その全文はすでに自分の記録を
# 持っている（scripts/check_paper_claims.py）。
SCOPE_GLOBS = ("docs/*.md", "afm_nanofiber_analyzer/*.py", "guis/*.py")

# Characters of context kept before and after a citation. What a citation is
# used for is often said after it as well ("(Kulpa 1977), which gives 0.948 per
# step"), and the numbers of the whole citing sentence are checked, so both
# sides keep about a sentence.
# 引用の前後に残す文脈の文字数。何の根拠として引くかは引用の後ろにも書かれ
# （"(Kulpa 1977), which gives 0.948 per step"）、引用している文全体の数値を検査する
# ため、両側とも 1 文ほどを残す。
CONTEXT_BEFORE = 150
CONTEXT_AFTER = 160

_SURNAME = r"[A-Z][a-zà-ÿ][A-Za-zà-ÿ'’-]*"
_JOIN = r"(?:,? and | & | と |・)"
_AUTHORS = rf"(?P<authors>{_SURNAME}(?:{_JOIN}{_SURNAME})?(?: et al\.?| ら)?)"
# Between the authors and the year: an optional comma, then either nothing or
# Japanese text only (「Guo と Hall の並列細線化（1989」), then an optional bracket.
# 著者と年の間。省略できる読点の後に、何も無いか日本語の文字だけ（「Guo と Hall の
# 並列細線化（1989」）、そして省略できる括弧。
_GAP = (r"[,、]?\s*(?P<gap>(?:[　-ヿ一-鿿＀-￯]"
        r"[　-ヿ一-鿿＀-￯ ]{0,11})?)\s*[(（\[]?\s*")
_YEAR = r"(?P<year>(?:1[6-9]|20)\d\d)(?![\w.])"
CITATION_RE = re.compile(_AUTHORS + _GAP + _YEAR)

# Capitalized words that begin a sentence or a phrase before a year and are not
# surnames.
# 年の前に来て文や句を始める、姓ではない大文字の語。
NOT_SURNAMES = {
    "The", "This", "These", "That", "In", "On", "At", "By", "For", "From",
    "Since", "Until", "Version", "Release", "January", "February", "March",
    "April", "May", "June", "July", "August", "September", "October",
    "November", "December",
}
_SPLIT_AUTHORS = re.compile(r",? and | & | と |・| et al\.?| ら")


# ----------------------------------------------------------------------------
# Finding citations
# ----------------------------------------------------------------------------

def _python_prose(text: str) -> str:
    """
    Return the comments and string literals of Python source, one per line.
    Python ソースのコメントと文字列リテラルを 1 行ずつ返す。

    Code is left out so that the numbers of a statement next to a comment are
    not read as part of the sentence the comment cites a work in.
    コードを除くのは、コメントの隣の文の数値を、コメントが文献を引く文の一部として
    読まないためである。
    """
    import io
    import tokenize

    parts = []
    try:
        for tok in tokenize.generate_tokens(io.StringIO(text).readline):
            if tok.type == tokenize.COMMENT:
                parts.append(tok.string.lstrip("#").strip())
            elif tok.type == tokenize.STRING:
                body = re.sub(r"^[rRbBuUfF]*('''|\"\"\"|'|\")", "", tok.string)
                parts.append(re.sub(r"('''|\"\"\"|'|\")$", "", body))
    except (tokenize.TokenError, SyntaxError):
        # A file that does not tokenize is read whole rather than skipped.
        # 字句解析できないファイルは、飛ばさずに全体を読む。
        return text
    return "\n".join(parts)


def prose_stream(path: str, text: str) -> str:
    """
    Return the text citations are searched in: comments of HTML removed, only
    the comments and string literals of Python kept, and all whitespace
    collapsed to one space.
    引用を探す本文を返す。HTML コメントを除き、Python ではコメントと文字列リテラル
    だけを残し、空白を 1 つにまとめる。
    """
    text = re.sub(r"<!--.*?-->", "", text, flags=re.S)
    if path.endswith(".py"):
        text = _python_prose(text)
    return re.sub(r"\s+", " ", text)


def find_citations(path: str, text: str) -> List[Dict[str, str]]:
    """
    Return every citation in one file with its authors, year, match and context.
    1 ファイルのすべての引用を、著者・年・一致した文字列・文脈とともに返す。
    """
    stream = prose_stream(path, text)
    found = []
    for m in CITATION_RE.finditer(stream):
        authors = m.group("authors")
        if authors.split()[0] in NOT_SURNAMES:
            continue
        start, end = m.start(), m.end()
        lo = max(0, start - CONTEXT_BEFORE)
        raw = stream[lo:end + CONTEXT_AFTER]
        lead = len(raw) - len(raw.lstrip())
        found.append({
            "authors": authors,
            "year": m.group("year"),
            "match": m.group(0),
            "context": raw.strip(),
            "offset": start - lo - lead,
        })
    return found


# A sentence ends at a full stop, question or exclamation mark followed by a
# space and a capital, quote, bracket or Japanese character (the Japanese line
# of a bilingual docstring), at 「。」, or at a code fence. Abbreviations such
# as "Comput." end a sentence early, which only shortens what is checked.
# 文の終わりは、終止符・疑問符・感嘆符の後に空白と大文字・引用符・括弧・日本語の
# 文字（対訳 docstring の日本語の行）が続く所、「。」、またはコードブロックの区切り。
# "Comput." のような略語で早く切れても、検査する範囲が短くなるだけである。
_SENTENCE_END = re.compile(r"[.!?](?=\s+[A-Z(\[`*「\"'　-ヿ一-鿿])|。|```")
_NUMBER = re.compile(r"(?<![\w.§])\d+(?:\.\d+)?")
# A Markdown heading number ("### 3.2"), which collapsing the whitespace joins
# to the sentence after it.
# 空白をまとめたことで次の文とつながった Markdown 見出しの番号（"### 3.2"）。
_HEADING_NUMBER = re.compile(r"#{1,6}\s+\d+(?:\.\d+)*")


def _sentence_ends(context: str) -> List[int]:
    """
    Return the positions where a sentence of the context ends.
    文脈の中で文が終わる位置を返す。

    A full stop inside parentheses (an abbreviated journal name in a citation,
    "*Comput. Graph. Image Process.*") or after a single capital (an initial,
    "N. Cliff") does not end a sentence.
    括弧の中の終止符（引用の誌名の略語 "*Comput. Graph. Image Process.*"）と、
    大文字 1 字の後の終止符（頭文字 "N. Cliff"）では文は終わらない。
    """
    ends = []
    depth = 0
    last = 0
    for m in _SENTENCE_END.finditer(context):
        for ch in context[last:m.start()]:
            if ch in "(（":
                depth += 1
            elif ch in ")）" and depth:
                depth -= 1
        last = m.start()
        if m.group(0) == ".":
            if depth:
                continue
            if re.search(r"(?:^|[\s\[(])[A-Z]$", context[:m.start()]):
                continue
        ends.append(m.end())
    return ends


def citing_sentence(citation: Dict[str, str]) -> str:
    """
    Return the sentence of the context that contains the citation.
    文脈のうち、引用を含む文を返す。

    The context is cut at fixed widths, so a sentence longer than it is returned
    as far as the context reaches.
    文脈は決まった幅で切ってあるため、それより長い文は文脈の届く範囲で返す。
    """
    context, offset = citation["context"], citation.get("offset", 0)
    ends = _sentence_ends(context)
    starts = [e for e in ends if e <= offset]
    # Without a sentence start in the context, its first word may be cut too.
    # 文脈の中に文の始まりが無ければ、先頭の語も途中で切れていることがある。
    start = starts[-1] if starts else min(context.find(" ") + 1, offset)
    after = [e for e in ends if e > offset + len(citation["match"])]
    if after:
        stop = after[0]
    else:
        # The context ends inside the sentence: drop the word it cuts through
        # ("0.94" of "0.948"), which would otherwise be read as a number.
        # 文の途中で文脈が終わる。途中で切れた語（"0.948" の "0.94"）を数値として
        # 読まないよう、それを落とす。
        stop = max(context.rfind(" "), offset + len(citation["match"]))
    return context[start:stop].strip()


def numbers_in(text: str) -> set:
    """Return the numbers written in a text, as strings."""
    return set(_NUMBER.findall(text))


def bibliographic_numbers(ref: dict) -> set:
    """Return the numbers of a reference's own record: year, volume, issue, pages."""
    out = {str(ref.get("year", ""))}
    for field in ("volume", "issue", "pages"):
        out |= numbers_in(str(ref.get(field) or ""))
    return out


def unexplained_numbers(citation: Dict[str, str], key: str, others: List[Dict[str, str]],
                        references: Dict[str, dict], evidence: List[dict]) -> List[str]:
    """
    Return the numbers of the citing sentence that no evidence entry mentions.
    引用している文の数値のうち、どの証拠にも現れないものを返す。

    The numbers of the bibliographic records of the works cited in the context
    (years, volumes, pages) are not claims and are left out; the whole context
    is used because an abbreviated journal name ("Math. Soc.") can split a
    citation's parentheses into two sentences.
    文脈で引用している文献の書誌の数値（年・巻・頁）は主張ではないため除く。誌名の
    略語（"Math. Soc."）が引用の括弧を 2 つの文に分けることがあるため、文脈全体で
    判定する。
    """
    sentence = _HEADING_NUMBER.sub(" ", citing_sentence(citation))
    excluded = bibliographic_numbers(references.get(key, {}))
    for other in others:
        if other["match"] in citation["context"]:
            other_key = resolve(other, references)
            if other_key:
                excluded |= bibliographic_numbers(references[other_key])
    stated = set()
    for e in evidence:
        for field in ("claim", "quote", "observed"):
            stated |= numbers_in(str(e.get(field) or ""))
    return sorted(numbers_in(sentence) - excluded - stated, key=float)


def surnames(authors: str) -> List[str]:
    """Return the surnames named in a matched author string."""
    return [s for s in _SPLIT_AUTHORS.split(authors) if s and s.strip()]


def resolve(citation: Dict[str, str], references: Dict[str, dict]) -> Optional[str]:
    """
    Return the key of the reference a citation names, or None.
    引用が指す文献のキーを返す。見つからなければ None。

    A reference matches when its year equals the citation's and the first
    surname cited is one of its authors, or the cited name is all its surnames
    written together (``[MannWhitney1947]_``).
    年が一致し、引用の最初の姓が著者の 1 人であるか、引用の名前が全著者の姓を
    続けて書いたもの（``[MannWhitney1947]_``）であれば一致とする。
    """
    year = int(citation["year"])
    cited = surnames(citation["authors"])
    # Drop a possessive ("Cliff's delta") without touching a name that ends in s.
    # 所有格（"Cliff's delta"）を外す。s で終わる姓には触れない。
    first = re.sub(r"['’]s$", "", cited[0]) if cited else ""
    et_al = bool(re.search(r"et al|ら", citation["authors"]))
    candidates = []
    for key, ref in references.items():
        if int(ref.get("year", 0)) != year:
            continue
        names = ref.get("authors", [])
        if first in names or first == "".join(n.replace(" ", "") for n in names):
            candidates.append(key)
    if len(candidates) > 1:
        # Two works of one first author and year (Usov et al. 2015, Usov and
        # Mezzenga 2015) are told apart by the second surname or "et al.".
        # 筆頭著者と年が同じ 2 つの文献（Usov et al. 2015 と Usov and Mezzenga
        # 2015）は、2 人目の姓か「et al.」で見分ける。
        def fits(key):
            names = references[key].get("authors", [])
            if len(cited) > 1:
                return len(names) > 1 and names[1] == cited[1]
            return len(names) > 2 if et_al else len(names) <= 2
        candidates = [k for k in candidates if fits(k)]
    return candidates[0] if len(candidates) == 1 else None


# ----------------------------------------------------------------------------
# Records
# ----------------------------------------------------------------------------

def load_record(reader: Reader = read_worktree) -> dict:
    """Return the citation record, or an empty one when it does not exist."""
    text = reader(RECORD)
    if text is None:
        return {"references": {}, "occurrences": [], "ignored": []}
    return json.loads(text)


def scope_files() -> List[str]:
    """Return the repository-relative files whose citations are recorded."""
    out = []
    for pattern in SCOPE_GLOBS:
        out.extend(sorted(p.relative_to(ROOT).as_posix() for p in ROOT.glob(pattern)))
    return out


def _is_japanese(path: str) -> bool:
    return path.endswith(".ja.md")


def _is_ignored(path: str, citation: Dict[str, str], ignored: List[dict]) -> bool:
    return any(i.get("file") == path and i.get("text") == citation["match"]
               for i in ignored)


def collect(reader: Reader = read_worktree) -> Dict[str, List[Dict[str, str]]]:
    """Return the citations found in every file in scope, by file."""
    out = {}
    for path in scope_files():
        text = reader(path)
        if text is not None:
            out[path] = find_citations(path, text)
    return out


def check(reader: Reader = read_worktree) -> List[str]:
    """
    Return every problem with the citation record.
    引用の記録のすべての問題を返す。
    """
    record = load_record(reader)
    references = record.get("references", {})
    occurrences = record.get("occurrences", [])
    ignored = record.get("ignored", [])
    problems: List[str] = []

    for key, ref in references.items():
        for field in ("authors", "year", "record_status"):
            if not ref.get(field):
                problems.append(f"reference {key}: missing {field}")
        status = ref.get("record_status")
        if status == "verified" and not (ref.get("record_source") and ref.get("title")):
            problems.append(f"reference {key}: verified without a title and a record_source")
        elif status == "unverified" and not (ref.get("note") or ref.get("downgraded")):
            problems.append(f"reference {key}: unverified without a note")
        elif status not in ("verified", "unverified"):
            problems.append(f"reference {key}: record_status must be verified or unverified")

    found = collect(reader)
    recorded = {(o.get("file"), o.get("key"), o.get("context")) for o in occurrences}
    seen = set()
    citation_of = {}
    for path, citations in found.items():
        if _is_japanese(path):
            continue
        for c in citations:
            if _is_ignored(path, c, ignored):
                continue
            key = resolve(c, references)
            if key is None:
                problems.append(
                    f"{path}: citation {c['match']!r} names no reference in "
                    f"{RECORD}; add the reference (or an ignored entry if it is "
                    "not a citation)")
                continue
            ident = (path, key, c["context"])
            seen.add(ident)
            citation_of[ident] = (c, citations)
            if ident not in recorded:
                problems.append(
                    f"{path}: citation of {key} ({c['match']!r}) has no occurrence "
                    "record for its current text; check it and record it "
                    "(--add-missing records it as unverified)")

    for o in occurrences:
        ident = (o.get("file"), o.get("key"), o.get("context"))
        if ident not in seen:
            problems.append(
                f"{o.get('file')}: occurrence record of {o.get('key')} matches no "
                "citation in the current text (the text around it changed or it "
                "was removed); update or remove the record")
        if o.get("key") not in references:
            problems.append(f"{o.get('file')}: occurrence names unknown reference {o.get('key')}")
            continue
        status = o.get("status")
        if status == "verified":
            if references[o["key"]].get("record_status") != "verified":
                problems.append(
                    f"{o.get('file')}: occurrence of {o['key']} is verified but the "
                    "reference's record is not")
            evidence = o.get("evidence") or []
            if not evidence or not all(
                    e.get("claim") and e.get("source") and (e.get("quote") or e.get("observed"))
                    for e in evidence):
                problems.append(
                    f"{o.get('file')}: verified occurrence of {o['key']} needs "
                    "evidence entries that each name the claim they support, a "
                    "source, and a quote or what was observed")
            if not o.get("supports"):
                problems.append(f"{o.get('file')}: occurrence of {o['key']} does not say what it supports")
            if ident in citation_of:
                c, others = citation_of[ident]
                missing = unexplained_numbers(c, o["key"], others, references, evidence)
                if missing:
                    problems.append(
                        f"{o.get('file')}: verified occurrence of {o['key']}: the "
                        f"citing sentence states {', '.join(missing)}, which no "
                        "evidence entry mentions; check each number against the "
                        "work, or record where it comes from if it is not the "
                        "work's (a computation, another source)")
        elif status == "unverified":
            if not (o.get("note") or o.get("downgraded")):
                problems.append(f"{o.get('file')}: unverified occurrence of {o['key']} without a note")
        else:
            problems.append(f"{o.get('file')}: occurrence of {o.get('key')} has no valid status")

    for path, citations in found.items():
        if not _is_japanese(path):
            continue
        english = path[: -len(".ja.md")] + ".md"
        if english not in found:
            continue
        def keys(p):
            return Counter(
                resolve(c, references) or c["match"] for c in found[p]
                if not _is_ignored(p, c, ignored))
        ja, en = keys(path), keys(english)
        if ja != en:
            missing = en - ja
            extra = ja - en
            problems.append(
                f"{path} does not cite what {english} cites"
                + (f"; missing {dict(missing)}" if missing else "")
                + (f"; extra {dict(extra)}" if extra else ""))
    return problems


def _occurrence_counts(record: dict) -> Dict[str, Counter]:
    """Count the occurrences of each (file, key) by verified, downgraded and other."""
    out = {"verified": Counter(), "downgraded": Counter(), "unverified": Counter()}
    for o in record.get("occurrences", []):
        ident = (o.get("file"), o.get("key"))
        if o.get("status") == "verified":
            out["verified"][ident] += 1
        elif o.get("downgraded"):
            out["downgraded"][ident] += 1
        else:
            out["unverified"][ident] += 1
    return out


def check_shrinking(head: dict, staged: dict) -> List[str]:
    """
    Return a problem for every increase of the unverified set over HEAD.
    未確認の集合が HEAD より増えた箇所ごとに問題を返す。

    A record that a check found wrong is taken back from ``verified`` by giving
    it ``status: unverified`` and a ``downgraded`` reason. Such a downgrade does
    not count as adding an unverified citation, as long as HEAD had that many
    verified or downgraded occurrences of the work in the file (or, for a
    reference, recorded it as verified): keeping a wrong ``verified`` because
    the honest record would block the commit is what this check must not cause.
    確認の結果誤りと分かった記録は、``status: unverified`` と理由 ``downgraded`` を
    付けて ``verified`` から外す。HEAD がそのファイルでその文献の確認済みまたは格下げ
    済みの引用を同じ数だけ持っていた（文献では、確認済みと記録していた）限り、この
    格下げは未確認の引用の追加に数えない。正直な記録だとコミットできないために誤った
    ``verified`` を残させることは、この検査が起こしてはならない。
    """
    problems = []
    before, after = _occurrence_counts(head), _occurrence_counts(staged)
    for ident, n in after["unverified"].items():
        if n > before["unverified"].get(ident, 0):
            problems.append(
                f"{ident[0]}: the commit adds an unverified citation of {ident[1]}; "
                "check it against its source before committing")
    for ident, n in after["downgraded"].items():
        allowed = before["downgraded"].get(ident, 0) + before["verified"].get(ident, 0)
        if n > allowed:
            problems.append(
                f"{ident[0]}: the commit marks {n} citation(s) of {ident[1]} as "
                f"downgraded, but HEAD had only {allowed} verified or downgraded "
                "occurrence(s) of it there; a downgrade takes back a verification, "
                "it does not record a new citation")
    head_refs = head.get("references", {})
    for key, ref in staged.get("references", {}).items():
        if ref.get("record_status") == "verified":
            continue
        old = head_refs.get(key)
        was_unverified = old is not None and old.get("record_status") != "verified"
        if ref.get("downgraded"):
            if old is None:
                problems.append(
                    f"reference {key} is marked downgraded but is not in HEAD's record")
        elif not was_unverified:
            problems.append(
                f"the commit adds the unverified reference {key}; check its record first")
    return problems


def _read_head(rel: str) -> Optional[str]:
    proc = subprocess.run(["git", "-C", str(ROOT), "show", f"HEAD:{rel}"],
                          capture_output=True)
    if proc.returncode != 0:
        return None
    return proc.stdout.decode("utf-8")


# ----------------------------------------------------------------------------
# Commands
# ----------------------------------------------------------------------------

def add_missing() -> int:
    """Record every unrecorded citation as unverified; return how many were added."""
    record = load_record()
    references = record.setdefault("references", {})
    occurrences = record.setdefault("occurrences", [])
    ignored = record.setdefault("ignored", [])
    recorded = {(o["file"], o["key"], o["context"]) for o in occurrences}
    added = 0
    for path, citations in collect().items():
        if _is_japanese(path):
            continue
        for c in citations:
            if _is_ignored(path, c, ignored):
                continue
            key = resolve(c, references)
            if key is None:
                names = surnames(c["authors"])
                key = "".join(names) + c["year"]
                references.setdefault(key, {
                    "authors": names, "year": int(c["year"]), "title": "",
                    "record_status": "unverified",
                    "note": "added by --add-missing; record not yet checked",
                })
            if (path, key, c["context"]) in recorded:
                continue
            occurrences.append({
                "file": path, "key": key, "context": c["context"],
                "supports": "", "status": "unverified",
                "note": "added by --add-missing; not yet checked against the source",
            })
            recorded.add((path, key, c["context"]))
            added += 1
    write_record(record)
    return added


def write_record(record: dict) -> None:
    """Write the record with a stable layout."""
    record["occurrences"].sort(key=lambda o: (o["file"], o["key"], o["context"]))
    (ROOT / RECORD).write_text(
        json.dumps(record, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")


def main(argv: Optional[List[str]] = None) -> int:
    """Entry point."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--staged", action="store_true",
                       help="check the staged snapshot; used by pre-commit")
    group.add_argument("--list-unverified", action="store_true",
                       help="print the unverified references and occurrences")
    group.add_argument("--add-missing", action="store_true",
                       help="record unrecorded citations as unverified")
    args = parser.parse_args(argv)

    if args.add_missing:
        print(f"added {add_missing()} occurrence(s) to {RECORD}")
        return 0
    if args.list_unverified:
        record = load_record()
        for key, ref in sorted(record.get("references", {}).items()):
            if ref.get("record_status") != "verified":
                print(f"reference {key}: {ref.get('note') or ref.get('downgraded', '')}")
        for o in record.get("occurrences", []):
            if o.get("status") != "verified":
                print(f"{o['file']}: {o['key']}: {o.get('note') or o.get('downgraded', '')}")
        return 0

    reader = read_staged if args.staged else read_worktree
    try:
        problems = check(reader)
        if args.staged:
            head_text = _read_head(RECORD)
            staged_text = reader(RECORD)
            # The commit that introduces the record has nothing to shrink from.
            # 記録を導入するコミットには、比べる元が無い。
            if head_text is not None and staged_text is not None:
                problems += check_shrinking(json.loads(head_text), json.loads(staged_text))
    except (RuntimeError, ValueError) as exc:
        print(f"citation check: {exc}", file=sys.stderr)
        return 2

    if not problems:
        return 0
    label = "staged snapshot" if args.staged else "working tree"
    print(f"citation check ({label}):", file=sys.stderr)
    for problem in problems:
        print(f"  - {problem}", file=sys.stderr)
    print(
        "\nEvery citation in docs/ and in the package's comments records the "
        f"source it was checked against ({RECORD}; AGENTS.md §8.22).",
        file=sys.stderr,
    )
    return 1


if __name__ == "__main__":
    sys.exit(main())
