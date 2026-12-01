# -*- coding: utf-8 -*-
"""
Keep every literature citation tied to the source it was checked against.
文献の引用を、確かめた出典と結び付け続けるテスト。

The checks live in `scripts/check_citations.py`, which the pre-commit hook also
runs; this file carries them into CI and verifies that each one fails on the
kind of drift it exists to catch.
検査本体は `scripts/check_citations.py` にあり、pre-commit フックも同じものを
実行する。本ファイルはそれを CI へ持ち込み、各検査が捕捉すべき種類のずれで実際に
失敗することを確かめる。
"""

import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS_DIR = PROJECT_ROOT / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import check_citations as cc  # noqa: E402

GUI04_EN = "docs/gui04_measurements.md"
GUI04_JA = "docs/gui04_measurements.ja.md"


def _overlay(edits):
    """
    Return a reader that serves edited copies of some files.
    一部のファイルだけ編集済みの写しを返すリーダーを作る。
    """
    def reader(rel):
        text = cc.read_worktree(rel)
        if text is not None and rel in edits:
            text = edits[rel](text)
        return text

    return reader


def _edit_record(change):
    """Return a reader that serves the record after `change` edits it."""
    def edit(text):
        record = json.loads(text)
        change(record)
        return json.dumps(record)

    return _overlay({cc.RECORD: edit})


def test_record_matches_every_citation():
    """Every citation is recorded, every record still matches, the pairs agree."""
    problems = cc.check()
    assert not problems, "\n".join(problems)


def test_unrecorded_citation_is_reported():
    """A new citation without a record fails the check."""
    reader = _overlay({GUI04_EN: lambda t: t + "\nA new estimator (Kulpa, 1977) is used here.\n"})
    problems = cc.check(reader)
    assert any("Kulpa1977" in p and "no occurrence record" in p for p in problems), problems


def test_citation_of_an_unknown_work_is_reported():
    """A citation naming no recorded reference fails the check."""
    reader = _overlay({GUI04_EN: lambda t: t + "\nAs shown by Nobody and Else (2001).\n"})
    problems = cc.check(reader)
    assert any("names no reference" in p for p in problems), problems


def test_editing_the_text_around_a_citation_detaches_its_record():
    """Rewording what a citation supports makes its record stale."""
    reader = _overlay({GUI04_EN: lambda t: t.replace(
        "Its corrected chain-code", "Its revised chain-code")})
    problems = cc.check(reader)
    assert any("Kulpa1977" in p and "no occurrence record" in p for p in problems), problems
    assert any("matches no citation" in p for p in problems), problems


def test_verified_occurrence_needs_evidence():
    """A verified occurrence without evidence fails the check."""
    def strip(record):
        for o in record["occurrences"]:
            if o["status"] == "verified":
                o["evidence"] = []
                break
    problems = cc.check(_edit_record(strip))
    assert any("needs evidence" in p for p in problems), problems


def test_japanese_version_must_cite_the_same_works():
    """A citation dropped from the Japanese version is reported."""
    reader = _overlay({GUI04_JA: lambda t: t.replace("Kulpa、1977、", "", 1)})
    problems = cc.check(reader)
    assert any(GUI04_JA in p and "Kulpa1977" in p for p in problems), problems


def test_unverified_set_only_shrinks():
    """A commit may not add an unverified occurrence or reference."""
    head = cc.load_record()
    staged = json.loads(json.dumps(head))
    verified = next(o for o in staged["occurrences"] if o["status"] == "verified")
    verified["status"] = "unverified"
    verified["note"] = "demoted"
    assert cc.check_shrinking(head, staged)
    assert not cc.check_shrinking(head, head)


def test_a_verification_can_be_taken_back_with_a_reason():
    """A downgrade with a reason passes; one that HEAD never verified does not."""
    head = cc.load_record()
    staged = json.loads(json.dumps(head))
    # A work cited once in its file, so a second downgrade exceeds what HEAD verified.
    # そのファイルで 1 回だけ引用している文献。2 つ目の格下げは HEAD の確認済みを超える。
    verified = next(o for o in staged["occurrences"]
                    if o["file"] == "docs/gui03_statistics.md" and o["key"] == "Kish1965")
    assert verified["status"] == "verified"
    verified["status"] = "unverified"
    verified["downgraded"] = "the work does not state the number quoted"
    verified.pop("evidence", None)
    assert not cc.check_shrinking(head, staged)

    extra = dict(verified, context=verified["context"] + " (copy)")
    staged["occurrences"].append(extra)
    problems = cc.check_shrinking(head, staged)
    assert any("downgraded" in p for p in problems), problems


def test_evidence_must_name_its_claim():
    """An evidence entry without the claim it supports fails the check."""
    def strip(record):
        o = next(o for o in record["occurrences"] if o["status"] == "verified")
        for e in o["evidence"]:
            e.pop("claim", None)
    problems = cc.check(_edit_record(strip))
    assert any("name the claim" in p for p in problems), problems


def test_a_number_no_evidence_mentions_is_reported():
    """The diagonal weight 1.340 fails once no evidence entry states it."""
    def strip(record):
        o = next(o for o in record["occurrences"]
                 if o["file"] == GUI04_EN and o["key"] == "VossepoelSmeulders1982")
        o["evidence"] = [e for e in o["evidence"] if "1.340" not in json.dumps(e)]
    problems = cc.check(_edit_record(strip))
    assert any("VossepoelSmeulders1982" in p and "1.340" in p for p in problems), problems


def test_citing_sentence_spans_abbreviations_and_initials():
    """Journal abbreviations and initials do not end the citing sentence."""
    text = ("Lines by distance and angle (Duda and Hart, 1972, *Comm. ACM* 15, 11–15), "
            "its 2 numbers. [Holm1979] S. Holm, a paper. Next sentence 9.")
    c = next(c for c in cc.find_citations("x.md", text) if c["year"] == "1972")
    sentence = cc.citing_sentence(c)
    assert sentence.endswith("its 2 numbers.") and "Next" not in sentence, sentence
    c = next(c for c in cc.find_citations("x.md", text) if c["year"] == "1979")
    assert "S. Holm, a paper." in cc.citing_sentence(c)


def test_python_code_is_not_read_as_prose():
    """Numbers of code next to a comment are not part of the comment's sentence."""
    source = "x = y ** 2\n# Weights of the estimator (Kulpa 1977): per step.\n"
    stream = cc.prose_stream("x.py", source)
    assert "**" not in stream and "Kulpa 1977" in stream


def test_detector_reads_english_and_japanese_forms():
    """Author-year forms of both languages are found, with their year."""
    text = ("of Guo and Hall (1989, Comm.) and Guo と Hall の並列細線化（1989 and "
            "Frangi ら、1998 and [Holm1979]_ and Duda と Hart の 表し方。1972")
    found = [(c["authors"], c["year"]) for c in cc.find_citations("x.md", text)]
    assert ("Guo and Hall", "1989") in found
    assert ("Guo と Hall", "1989") in found
    assert ("Frangi ら", "1998") in found
    assert ("Holm", "1979") in found
    assert ("Duda と Hart", "1972") in found


def test_detector_skips_numbers_that_are_not_years_of_citations():
    """Sizes, versions and file names next to a capitalized word are not citations."""
    text = ("Confirm the default 2000 nm. MATLAB Runtime R2024a. "
            "Example_Height_Image_2000x2000nm.csv. The 2015 manual.")
    assert cc.find_citations("x.md", text) == []


def test_resolution_keeps_surnames_ending_in_s_and_separates_same_year_works():
    """'Eilers' is not cut to 'Eiler', and two Usov 2015 papers are told apart."""
    refs = cc.load_record()["references"]
    def key(authors, year):
        return cc.resolve({"authors": authors, "year": year}, refs)
    assert key("Eilers", "2003") == "Eilers2003"
    assert key("Usov et al.", "2015") == "Usov2015NatCommun"
    assert key("Usov & Mezzenga", "2015") == "UsovMezzenga2015"
    assert key("Cliff's", "1993") == "Cliff1993"
