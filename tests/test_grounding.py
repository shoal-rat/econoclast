"""Quotation locations and local source references."""

from __future__ import annotations

import os

import pytest

from econoclast.case.grounding import artifact_ref, check_quote, check_source_quote, paper_version
from econoclast.tesserae.models import Paper
from econoclast.tesserae.paper import load_paper

TITLE = "Targeting Impact versus Deprivation"


def test_quote_uses_loaded_text_and_source_label(tmp_path):
    paper = Paper(title=TITLE, path=str(tmp_path / "input.pdf"), source_format="pdf",
                  text="ID\nTargeting Impact\nversus Deprivation", meta={"page_starts": [0, 3]})
    label = {"source": "input.pdf", "format": "pdf"}
    assert paper_version(paper) == label
    hit = check_quote(paper, TITLE, {}, root=tmp_path)
    assert hit["found"] and hit["version"] == label
    assert (hit["line"], hit["end_line"]) == (2, 3)
    assert hit["page"] == hit["end_page"] == 2
    assert paper.text[hit["start_char"]:hit["end_char"]] == TITLE.replace(" versus", "\nversus")
    assert not check_quote(paper, TITLE.replace("versus", "and"))["found"]
    assert check_quote(paper, "Impact")["found"] and not check_quote(paper, "of")["found"]
    paper.text += "\n" + TITLE
    assert check_quote(paper, TITLE)["found"] and check_quote(paper, TITLE)["matches"] == 2


def test_source_ref_contains_only_relative_path_and_byte_count(tmp_path):
    source = tmp_path / "notes" / "title.txt"
    source.parent.mkdir()
    raw = f"题名\n{TITLE}\n".encode()
    source.write_bytes(raw)
    ref = {"path": "notes/title.txt", "bytes": len(raw)}
    assert artifact_ref(tmp_path, source) == ref
    hit = check_source_quote(tmp_path, ref["path"], TITLE)
    assert hit["artifact"] == ref and hit["line"] == hit["end_line"] == 2
    assert check_source_quote(tmp_path, source, TITLE.lower())["found"]
    assert not check_source_quote(tmp_path, source, TITLE.replace("versus", "or"))["found"]


@pytest.mark.parametrize("printed,quoted,found", [
    ("a coeffi-\ncient of −0.125 (0.04)", "a coefficient of -0.125 (0.04)", True),
    ("“Wages” rose by 1.50 points", '"wages" rose by 1.50 points', True),
    ("falls by -0.125 points", "falls by 0.125 points", False),
    ("a sample of 1,250 firms", "a sample of 1,25 firms", False),
])
def test_layout_is_forgiven_and_numbers_are_not(printed, quoted, found):
    paper = Paper(title=TITLE, path="input.txt", source_format="text", text=printed)
    assert check_quote(paper, quoted)["found"] is found


def test_external_files_use_absolute_references(tmp_path):
    root = tmp_path / "case"
    root.mkdir()
    outside = tmp_path / "title.txt"
    outside.write_text(TITLE, encoding="utf-8")
    (root / "alias").symlink_to(outside)
    ref = {"path": str(outside.resolve()), "bytes": len(TITLE.encode())}
    for path in (outside, "../title.txt", "alias"):
        assert artifact_ref(root, path) == ref
        hit = check_source_quote(root, path, TITLE)
        assert hit["found"] and hit["line"] == 1 and hit["artifact"] == ref


def test_only_regular_files_are_read(tmp_path):
    paths = [tmp_path, os.devnull]
    if hasattr(os, "mkfifo"):
        os.mkfifo(tmp_path / "pipe")
        paths.append("pipe")
    for path in paths:
        with pytest.raises(ValueError):
            artifact_ref(tmp_path, path)
        assert not check_source_quote(tmp_path, path, TITLE)["found"]


def test_latex_inputs_stay_inside_the_source_tree(tmp_path):
    root = tmp_path / "source"
    (root / "chapter").mkdir(parents=True)
    (tmp_path / "other.tex").write_text("outside-key")
    (root / "alias.tex").symlink_to(tmp_path / "other.tex")
    (root / "chapter/body.tex").write_text(r"\input{title}")
    (root / "chapter/title.tex").write_text(TITLE)
    main = root / "main.tex"
    main.write_text(r"\input{chapter/body} \input{../other} \input{alias}")
    paper = load_paper(main)
    assert "outside-key" not in paper.text and check_quote(paper, TITLE)["found"]
    assert paper_version(paper) == {"source": "main.tex", "format": "latex"}
