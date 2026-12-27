"""The README's picture of a family tree: an invented institute, so that nobody real is on it.

    python tools/dev/sample_stemma.py        # writes docs/media/{en,zh}/stemma.svg
"""

from __future__ import annotations

from pathlib import Path

from econoclast.stemma.draw import tree

MEDIA = Path(__file__).resolve().parents[2] / "docs" / "media"
CAST = {
    "en": ("Example University", {
        "Economics": {"Ada Vellum": (24, 19), "Bruno Quill": (17, 15), "Celia Marble": (12, 12), "Dov Tessera": (9, 6), "Edda Lapis": (5, 5)},
        "Finance": {"Felix Aureo": (15, 9), "Greta Stylus": (8, 7), "Hugo Mosaic": (4, 4)},
        "Public Policy": {"Ines Codex": (11, 10), "Jonas Folio": (6, 5)}},
        [("Ada Vellum", "Celia Marble"), ("Bruno Quill", "Greta Stylus"), ("Ines Codex", "Jonas Folio")]),
    "zh": ("示例大学", {
        "经济学系": {"甲教授": (24, 19), "乙教授": (17, 15), "丙副教授": (12, 12), "丁副教授": (9, 6), "戊讲师": (5, 5)},
        "金融学系": {"己教授": (15, 9), "庚副教授": (8, 7), "辛讲师": (4, 4)},
        "公共政策系": {"壬教授": (11, 10), "癸讲师": (6, 5)}},
        [("甲教授", "丙副教授"), ("乙教授", "庚副教授"), ("壬教授", "癸讲师")]),
}


def main() -> None:
    for lang, (place, units, taught) in CAST.items():
        people, papers = [], []
        for unit, staff in units.items():
            for name, (n, got) in staff.items():
                people.append({"id": name, "name": name, "unit": unit, "collect": True})
                papers += [{"id": f"{name}{k}", "title": f"{name} {k}", "by": [name], "authors": [name], "state": "ok" if k < got else "blocked",
                            "file": "x.pdf" if k < got else ""} for k in range(n)]
        links = [{"from": a, "to": b, "kind": "advisor"} for a, b in taught]
        svg = tree({"institution": place, "lang": lang}, {"people": people, "links": links, "papers": papers})
        head, rest = svg.split(">", 1)  # its own ground, for GitHub's dark theme
        box = head.split('viewBox="0 0 ')[1].split('"')[0].split()
        (MEDIA / lang / "stemma.svg").write_text(f'{head}><rect width="{box[0]}" height="{box[1]}" rx="6" fill="#fffaf0"/>{rest}\n', encoding="utf-8")


if __name__ == "__main__":
    main()
