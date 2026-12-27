"""The world of Econoclast: one lexicon shared by the agent, the web stage and the reports.

Ravenna, an autumn afternoon. A traveller stands under the gold of San Vitale and the
mosaic moves. A hooded figure assembles itself out of loose tesserae: the Sicarius. It
will walk the old procession route from the port of Classis to the Palatium and test
the Emperor's decree (a paper's headline claim) for the place where it bleeds.

Everything the program does maps onto that walk:

- a *station* is a phase of the run (fetch the paper, read it, find the data, build the
  local quant workshop, attack, re-run the numbers, judge);
- a *blade* is one line of attack (specification search, cherry-picking, identification,
  ...); each blade either lands a *wound* (a grounded finding) or is *parried* (the paper
  defends itself on that front);
- the *verdict* is the fragility score, read as how badly the Emperor is hurt.

This module is the single source of truth for those names. The web UI fetches it from
``/api/world`` so the stage, the agent's mandate and the reports never drift apart.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass


@dataclass(frozen=True)
class Station:
    key: str
    latin: str
    en: str
    zh: str
    act_en: str
    act_zh: str


@dataclass(frozen=True)
class Blade:
    key: str
    latin: str
    en: str
    zh: str
    hunts_en: str
    hunts_zh: str
    category: str  # the questionable-research-practice family it belongs to


@dataclass(frozen=True)
class Band:
    ceiling: float  # score strictly below this falls in the band
    key: str
    latin: str
    en: str
    zh: str
    blurb_en: str
    blurb_zh: str
    pose: str  # how the Emperor is drawn on the stage


STATIONS: tuple[Station, ...] = (
    Station("classis", "Classis", "The Port", "克拉塞港",
            "Fetch the paper: the decree arrives by ship.",
            "取得论文：诏书随船入港。"),
    Station("scriptorium", "Scriptorium", "The Scriptorium", "缮写室",
            "Read the paper and examine the parchment: its claim, its numbers, its earlier versions, any forgery or rouge.",
            "通读并检验这张羊皮纸：它的结论、数字、早先的版本，以及伪造与粉饰的痕迹。"),
    Station("forum", "Forum", "The Forum", "广场",
            "Learn the field: the real actors, institutions and theory the decree claims to describe.",
            "了解这个领域：诏书声称描述的真实人群、制度与理论。"),
    Station("horreum", "Horreum", "The Warehouse", "仓廪",
            "Find the data: replication packages, public sources, or the traveller's help.",
            "搜寻数据：复现包、公开数据源，必要时向旅人求援。"),
    Station("fabrica", "Fabrica", "The Arms Forge", "兵器工坊",
            "Build the local quant workshop and reproduce the headline number.",
            "搭建本地量化工坊，先把论文的核心数字复现出来。"),
    Station("palatium", "Palatium", "The Palace Gate", "宫门",
            "The seven method blades: each line of attack against the paper's defences.",
            "方法七刃：逐一攻击论文的每道防线。"),
    Station("aula", "Aula", "The Throne Hall", "王座厅",
            "A thousand roads: re-run the result across every defensible specification.",
            "千条道路：在所有说得过去的设定下重跑结果。"),
    Station("curia", "Curia", "The Tribunal", "元老院",
            "The verdict: how badly the decree is wounded.",
            "裁决：这道诏书伤得有多重。"),
)

BLADES: tuple[Blade, ...] = (
    Blade("labyrinthus", "Labyrinthus", "The Labyrinth", "迷宫之刃",
          "Specification search: the garden of forking paths, a headline spec picked from many.",
          "设定搜索：分岔小径的花园，从一堆设定里挑出显著的那一个。",
          "specification_search"),
    Blade("canistrum", "Canistrum", "The Fruit Basket", "果篮之刃",
          "Cherry-picking: convenient samples, windows, subgroups, outcomes, dropped data.",
          "挑着用：恰到好处的样本、时间窗、子群体、结果变量，以及被丢掉的数据。",
          "cherry_picking"),
    Blade("persona", "Persona", "The Mask", "面具之刃",
          "Identification: is the causal face real, or a mask over correlation?",
          "识别策略：这张因果的脸是真的，还是罩在相关性上的面具？",
          "identification"),
    Blade("inversio", "Inversio", "The Inversion", "倒置之刃",
          "Reverse causality: the outcome driving the cause, simultaneity, timing that runs backwards.",
          "因果倒置：结果反过来驱动原因、互为因果、时间顺序对不上。",
          "reverse_causality"),
    Blade("theoria", "Theoria", "The Theory", "理论之刃",
          "Theory misused: a model whose assumptions fail here, or that predicts something else.",
          "理论误用：所引模型的关键假设在此不成立，或者它本来预测的是另一回事。",
          "theory"),
    Blade("novacula", "Novacula", "Occam's Razor", "剃刀之刃",
          "Needless theory: mechanisms, assumptions and parameters that explain nothing a simpler account "
          "does not, or that are bolted on to explain away contradicting facts.",
          "不必要的理论：比更简单的解释多不出任何解释力的机制、假设和参数，或者为了把相反的事实圆过去而硬加的东西。",
          "parsimony"),
    Blade("mundus", "Mundus", "The World", "现实之刃",
          "Reality: a mechanism real people would not follow, institutions that do not work that way, "
          "magnitudes the world cannot produce.",
          "与现实不符：真实的人不会这样行事，制度并非如此运作，数量级现实中不可能出现。",
          "reality"),
    Blade("scutum", "Scutum", "The Shield", "盾牌之刃",
          "Robustness: which standard checks are present and which are conveniently missing.",
          "稳健性：该做的检验做了哪些，又恰好漏了哪些。",
          "robustness"),
    Blade("augur", "Augur", "The Augur", "占卜之刃",
          "HARKing: hypotheses and mechanisms written after the results were known.",
          "事后假设：先看到结果，再写出的假说和机制。",
          "harking"),
    Blade("tuba", "Tuba", "The Herald's Horn", "号角之刃",
          "Over-claiming: the abstract promises more than the design can deliver.",
          "过度宣称：摘要许下的，超出了研究设计能兑现的。",
          "overclaiming"),
    Blade("bibliotheca", "Bibliotheca", "The Library", "书库之刃",
          "Literature: novelty claims, contradicted findings, citations that do not resolve or do not say "
          "what the paper claims they say.",
          "文献：首创性声明、与既有发现的冲突、查无此文或根本没这么说的引用。",
          "literature"),
    Blade("falsum", "Falsum", "The Forgery", "伪造之刃",
          "Fabrication: numbers and data that carry the fingerprints of being made up or doctored.",
          "伪造：带着编造或篡改指纹的数字与数据。",
          "fabrication"),
    Blade("palimpsestus", "Palimpsestus", "The Palimpsest", "改写之刃",
          "Rewriting: outcomes, samples or hypotheses quietly changed between versions or against the "
          "pre-registration.",
          "改写：在不同版本之间、或相对预注册，悄悄换掉的结果变量、样本与假设。",
          "version_manipulation"),
    Blade("fucus", "Fucus", "The Rouge", "粉饰之刃",
          "Spin: abstract numbers the tables never show, buried nulls, 'marginal' significance, misleading "
          "figures and framings.",
          "粉饰：表格里找不到的摘要数字、被埋掉的零结果、“边际显著”、误导性的图与表述。",
          "spin"),
    Blade("abacus", "Abacus", "The Abacus", "算盘之刃",
          "Arithmetic: reported coefficients, errors, stars and p-values that cannot all be true.",
          "算术：系数、标准误、星号和 p 值彼此对不上。",
          "reporting_inconsistency"),
    Blade("speculum", "Speculum", "The Mirror", "铜镜之刃",
          "Reproduction: re-running the paper's own specification on its own data, and reading the authors' "
          "code for undisclosed drops, filters and recodes.",
          "复现：用论文自己的数据和设定再跑一遍，并审读作者代码里没交代的删样本、筛选与重编码。",
          "data_integrity"),
    Blade("mille_viae", "Mille Viae", "A Thousand Roads", "千径之刃",
          "Multiverse: how often the result survives across every defensible specification.",
          "多重宇宙：在所有说得过去的设定里，结果能活下来多少次。",
          "specification_search"),
)

BANDS: tuple[Band, ...] = (
    Band(15, "stat", "Imperator stat", "The Emperor stands", "皇帝屹立",
         "No material wound. The headline result held against every blade.",
         "没有实质伤口。核心结论顶住了每一刃。", "defiant"),
    Band(35, "laesus", "Laesus", "Grazed", "擦伤",
         "Small cuts. The headline result is probably safe.",
         "几道小口子，核心结论大概率无恙。", "idle"),
    Band(60, "vulneratus", "Vulneratus", "Wounded", "负伤",
         "Real wounds. The result may not survive a hostile referee.",
         "伤口是真的，结论未必扛得住严苛的审稿人。", "wounded"),
    Band(80, "moribundus", "Moribundus", "Mortally wounded", "重伤垂危",
         "The central claim is fragile to plausible alternative choices.",
         "换一个同样合理的做法，核心结论就站不住了。", "kneeling"),
    Band(101, "cecidit", "Cecidit", "Fallen", "倒下",
         "Treat the central claim as unsupported until these wounds are answered.",
         "在这些伤口得到回应之前，核心结论应视为没有支撑。", "fallen"),
)

@dataclass(frozen=True)
class Seal:
    key: str
    latin: str
    en: str
    zh: str
    blurb_en: str
    blurb_zh: str


# The decree's seal: the integrity of the paper, judged apart from how fragile its result is.
SEALS: tuple[Seal, ...] = (
    Seal("integrum", "Sigillum integrum", "Seal intact", "封印完好",
         "No sign of fabricated numbers, rewritten versions, undisclosed data steps or spin.",
         "没有发现编造的数字、被改写的版本、未披露的数据操作或粉饰。"),
    Seal("dubium", "Sigillum dubium", "Seal questioned", "封印存疑",
         "Numbers that need correcting, or traces of tampering or spin. The stamped wounds below say where.",
         "有需要更正的数字，或者篡改、粉饰的痕迹，具体位置见下方盖章的伤口。"),
    Seal("fractum", "Sigillum fractum", "Seal broken", "封印破损",
         "Numbers that cannot be true, or data and versions bent toward the conclusion.",
         "出现了不可能成立的数字，或者数据与版本被朝着结论的方向掰弯。"),
)


@dataclass(frozen=True)
class Ruling:
    key: str
    en: str
    zh: str


# The Sicarius's answer to "is this paper faked?", worst first. The doubt lives in its confidence figure.
RULINGS: tuple[Ruling, ...] = (
    Ruling("fabricated", "Fabricated", "造假"),
    Ruling("manipulated", "Manipulated", "篡改操纵"),
    Ruling("suspicious", "Suspected fraud", "疑似造假"),
    Ruling("clean", "No fraud found", "未见造假"),
)
INTEGRITY_BLADES = ("abacus", "falsum", "speculum", "palimpsestus", "fucus")

SEVERITIES = ("info", "low", "medium", "high", "critical")
SEVERITY_WEIGHT = {"info": 0.0, "low": 1.0, "medium": 2.5, "high": 5.0, "critical": 8.0}
SEVERITY_LATIN = {"info": "Nota", "low": "Scalpsit", "medium": "Secuit", "high": "Transfixit",
                  "critical": "Iugulavit"}

# The ways a paper goes wrong. Every verdict gives each its own probability: they can coexist, so they need not
# add up to one. The last is the innocent one, and telling it apart from the rest is the whole job.
FRAUD_KINDS: tuple[Ruling, ...] = (
    Ruling("fabrication", "Data or results made up", "凭空编造"),
    Ruling("alteration", "Data, images or code tampered with", "篡改数据"),
    Ruling("omission", "Results hidden or samples hand-picked", "隐瞒或挑选结果"),
    Ruling("copying", "Data or text taken from others", "抄袭或挪用"),
    Ruling("error", "Honest mistake", "无意错误"),
)

# What each fraud screen looks for, by the code it carries in the record.
SCREENS: dict[str, tuple[str, str]] = {
    "benford": ("first digits", "首位数字"),
    "caliper-p": ("p-values bunched at a threshold", "p 值扎堆"),
    "caliper-t": ("t-statistics bunched at a threshold", "t 值扎堆"),
    "carlisle": ("arms too balanced", "平衡得过头"),
    "too-balanced": ("arms too balanced", "平衡得过头"),
    "duplicate-rows": ("duplicate rows", "重复行"),
    "near-duplicate-rows": ("near duplicate rows", "近似重复行"),
    "near-duplicate-interviews": ("near-identical interviews", "雷同问卷"),
    "excess-success": ("too many successes", "成功率过高"),
    "too-consistent": ("estimates agree too well", "估计过于一致"),
    "similar-spreads": ("spreads too alike", "离散程度过于相似"),
    "group-counts": ("group counts do not add up", "分组人数对不上"),
    "pooled-mean": ("groups do not pool to the mean", "合并均值对不上"),
    "pooled-sd": ("groups do not pool to the SD", "合并标准差对不上"),
    "sums": ("parts do not add up", "加总对不上"),
    "heaping": ("heaping", "数字堆积"),
    "impossible-percentage": ("impossible percentage", "不可能的百分比"),
    "impossible-values": ("impossible values", "不可能的取值"),
    "last-digits": ("last digits", "末位数字"),
    "terminal-digits": ("terminal digits", "末位数字"),
    "p-curve": ("p-curve", "p 值曲线"),
    "repeated-estimates": ("repeated estimates", "重复的估计值"),
    "copied-blocks": ("copied blocks", "整段复制"),
    "noisy-copies": ("copies with noise added", "复制后加噪声"),
    "shifted-copies": ("copies with the outcome shifted", "复制后平移结果"),
    "generated": ("looks computer-generated", "像随机数生成"),
    "seeded-generator": ("replayed from a known random seed", "固定随机种子生成的数"),
    "live-random-formulas": ("random formulas in the workbook", "表里还留着随机公式"),
    "linked-columns": ("columns made from other columns", "由另一列推出"),
    "noise-on-a-grid": ("noise added to round numbers", "整数上加噪声"),
    "out-of-sequence": ("rows out of sequence", "行被挪动"),
    "moved-rows": ("rows moved in the workbook", "行被挪动"),
    "disturbed-rows": ("the effect sits in the disturbed rows", "效应集中在被动过的行"),
    "ids": ("ids missing or repeated", "编号有缺口或重复"),
    "answer-twins": ("answers reused at a constant step", "成块照抄的答案"),
    "retyped-totals": ("totals typed over", "总分被手工改写"),
    "flat-change": ("change drawn evenly up to a ceiling", "变化量均匀到顶"),
    "vanished-rounding": ("rounding that vanished", "取整习惯消失"),
    "unrounded-guesses": ("guesses nobody rounded", "估计值没人取整"),
    "filled-gaps": ("gaps filled in with a ruler", "用直线补出来的数据"),
    "no-neighbours": ("neighbours who share nothing", "同村人毫无相似"),
    "unrelated-repeats": ("repeats that ignore each other", "重复测量互不相关"),
    "mixed-fonts": ("two fonts in one column", "一列数字两种字体"),
    "mean-out-of-range": ("mean outside its own range", "均值超出最小最大值"),
    "impossible-sd": ("SD impossible for its range", "标准差超出可能范围"),
    "standard-error": ("standard error does not follow from the SDs", "标准误与标准差对不上"),
}

# The forgeries planted in copies of a dataset, to learn what the screens would miss in it.
PLANTS: dict[str, tuple[str, str]] = {
    "paste-block": ("paste a block of values", "粘贴一段数据"),
    "copy-rows": ("add copies of people", "复制整行，冒充新样本"),
    "copy-noise": ("add copies with a little noise", "复制整行再加一点噪声"),
    "copy-shift": ("add copies with a better outcome", "复制整行并调高结果"),
    "switch-arms": ("switch people to the winning arm", "把人换到有利的一组"),
    "type-over": ("type better outcomes over the real ones", "手工改高结果"),
    "invent-rows": ("invent people", "凭空编造样本"),
    "drop-rows": ("delete the people who hurt the result", "删掉不利的样本"),
    "ruler": ("fill gaps with a straight line", "用直线补齐缺口"),
}

RULING_KEYS = tuple(r.key for r in RULINGS)
FRAUD_KEYS = tuple(k.key for k in FRAUD_KINDS)
STATION_KEYS = tuple(s.key for s in STATIONS)
BLADE_KEYS = tuple(b.key for b in BLADES)


def percent(p: float) -> str:
    """A probability in words a reader can trust: 0.997 is not 100%, and 0.003 is not 0%."""
    if p in (0, 1) or 0.01 <= p <= 0.99:
        return f"{p:.0%}"
    return ">99.9%" if p > 0.9995 else "<0.1%" if p < 0.0005 else f"{p:.1%}"


def station(key: str) -> Station | None:
    return next((s for s in STATIONS if s.key == key), None)


def blade(key: str) -> Blade | None:
    return next((b for b in BLADES if b.key == key), None)


def band_for(score: float) -> Band:
    for b in BANDS:
        if score < b.ceiling:
            return b
    return BANDS[-1]


def seal(key: str) -> Seal:
    return next((x for x in SEALS if x.key == key), SEALS[0])


def as_dict() -> dict:
    """The lexicon as plain JSON for the web stage and the reports."""
    return {
        "stations": [asdict(s) for s in STATIONS],
        "blades": [asdict(b) for b in BLADES],
        "bands": [asdict(b) for b in BANDS],
        "seals": [asdict(x) for x in SEALS],
        "fraud_kinds": [asdict(k) for k in FRAUD_KINDS],
        "screens": SCREENS,
        "plants": PLANTS,
        "integrity_blades": list(INTEGRITY_BLADES),
        "severities": list(SEVERITIES),
        "severity_weight": SEVERITY_WEIGHT,
        "severity_latin": SEVERITY_LATIN,
    }
