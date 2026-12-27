"""A paper in Chinese: the agent reads it, and the tools say plainly what they could not."""

from __future__ import annotations

from econoclast.arsenal.tools import Arsenal
from econoclast.case import Case

PAPER = """最低工资与青年就业：来自省级面板的证据

摘要：本文利用2005—2019年30个省份的面板数据，采用双重差分方法估计最低工资上调对青年就业率的影响。

一、引言

被解释变量为16—24岁青年的就业率，系数为-0.018（0.005）。
"""


def test_what_the_tools_cannot_read_is_said_and_the_nearest_words_are_shown(tmp_path):
    path = tmp_path / "paper.txt"
    path.write_text(PAPER, encoding="utf-8")
    a = Arsenal(Case.create(paper=str(path), lang="zh"))
    a.read_paper(str(path))
    assert a.forensics_paper()["abstract_numbers"]["ran"] is False
    said = a.check_references()
    assert said["checked"] == 0 and "references=[...]" in said["next"]
    near = a.verify_quote("被解释变量为16—24岁青年的失业率")
    assert not near["found"] and "被解释变量为" in near["closest"]
    assert a.verify_quote("采用双重差分方法")["found"]
