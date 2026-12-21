"""Opt-in typed analysis of Unified text. No truth or reference inference."""
from dataclasses import dataclass

from .unified import ROOTS, TAGS, WORDS, parse


@dataclass(frozen=True)
class Meaning:
    kind: str
    op: str
    args: tuple = ()


RULES = {}


def rule(forms, result, *inputs):
    for form in forms.split():
        if form in RULES or len(inputs) != WORDS[form][1]:
            raise ValueError(form)
        RULES[form] = (result, inputs)


E, P, U, T, N = "entity", "proposition", "utterance", "time", "number"
for root in ROOTS.values():
    rule(root["form"], P, *(a["type"] for a in root["args"]))
rule("mi tu mu sa si ki ka ko ma mo lu lafi koko soko keko pana nena tomo fani "
     "mono buka pena kasi moto teli kaba peko mesa seda toko kopa pani mesu pano "
     "riso tana kafi pomo sola domo mise seki gako mado dora miti sato toki dina "
     "luno soli kase moro yoru kane nama sora hata", E)
rule("na nani natu nami nusu le", T)
rule("lupi", N)
rule("li rani sena", P)
rule("ha hi hu he ho hani haku", U)
rule("ta ke pa po pe pi pu paku te pino", U, P)
rule("no ba bi fu bo bu be buni boto fo fe fa to su nori", P, P)
rule("feli komu biko nemi tati suwa kuru hasi ruki matu yosi waru tuyu hiyu "
     "deka tisa haya suki tika toru gona kema", P, E)
rule("supa sita mape pato hida migi naka soto", E, E)
rule("horo", "duration", N)
rule("meto", "distance", N)
rule("me la so lo se ne", P, P, P)
rule("ku", E, E, E)
rule("da di", E, E, E)
rule("reka noka", P, E, E)
rule("ri", E, E, P)
rule("ni", P, T, P)
rule("nu mita", P, E, P)
rule("tima", T, N, N)
rule("data", T, N, N, N)
rule("dura", P, "duration", P)
rule("kora", P, "distance", P)
rule("go baki tabe nomi miru kiku yomu kaku tuku moti saga hake sime tasu hosi saki mafu memo", P, E, E)
rule("momo", P, E, P)
rule("sira", P, E, (E, P))
rule("kasu", E, N, E)
rule("doli tori", P, E, E, E)
rule("teru", P, E, E, (U, P, E))
# One explicit domain bridge: a property is a constraint, not an assertion.
RULES["seta"] = (P, (E, (P, "property")))
if RULES.keys() | {"re", "ru"} != WORDS.keys():
    raise RuntimeError("missing semantic signatures")


def _number(tree):
    if type(tree) is int:
        return Meaning(N, "integer", (tree,))
    op, *children = tree
    args = tuple(_number(c) for c in children)
    if any(c.kind != N for c in args):
        raise ValueError("arithmetic requires numbers")
    return Meaning(N if op in ("+", "-", "*", "/", "size") else P, op, args)


def _visit(node, depth=0):
    if node.form in TAGS:
        tag, value = node.meaning()
        if tag in ("physical", "compact", "checked16", "checked40"):
            return Meaning("property", "physical8", tuple(value))
        if tag == "number":
            return _number(value)
        kind = {"name": E, "loan": E, "scope": P, "join": P, "context": "packet",
                "binding": "bound", "chain": "sequence", "daily": U, "refer": "discourse"}[tag]
        return Meaning(kind, tag, (value,))
    if node.form in ("ru", "re"):
        index = 0
        while node.form == "ru":
            index += 1
            node = node.children[0]
        if index >= depth:
            raise ValueError("unbound relative reference")
        return Meaning(E, "gap", (index,))
    result, expected = RULES[node.form]
    args = tuple(_visit(child, depth + (node.form == "ri" and i == 1))
                 for i, child in enumerate(node.children))
    for index, (arg, types) in enumerate(zip(args, expected)):
        if arg.kind not in (types if isinstance(types, tuple) else (types,)):
            raise ValueError(f"{node.form} argument {index+1}: expected {types}, got {arg.kind}")
    op = WORDS[node.form][0]
    if node.form in ("da", "di"):
        modifier, head = args
        relation = "designed_for" if node.form == "da" else "contains"
        return Meaning(E, "relative", (head, Meaning(P, relation, (Meaning(E, "gap", (0,)), modifier))))
    if op == "receive":
        return Meaning(P, "give", (args[1], args[0], args[2]))
    return Meaning(result, op, args)


def analyze(text):
    """Parse before lowering. Keep quoted data and operator order intact."""
    return _visit(parse(text))


def _surface(text):
    """Only canonical CV words and quoted Number literals, with fixed boundaries."""
    from .unified import render
    tree = parse(text)
    if render(tree) != text:
        raise ValueError("use canonical spelling")

    def check(node):
        if node.form in TAGS and (node.form != "xu" or type(node.meaning()[1]) is not int):
            raise ValueError("only integer tags supported here")
        for child in node.children:
            check(child)

    check(tree)
    return text.replace(" ", "").replace('"', "")


def seal(text):
    """Add one check syllable in a separately selected checked text channel."""
    from .protected import protect
    analyze(text)
    return text + " " + protect(_surface(text))[-2:]


def receive(frame):
    from .protected import verify
    if type(frame) is not str:
        raise ValueError("expected checked text")
    text, cv = frame.rsplit(" ", 1)
    if len(cv) != 2:
        raise ValueError("missing check")
    verify(_surface(text) + cv)
    return analyze(text)


def selection_warnings(text):
    """Advisory only. Unknown referents carry no default world assumptions."""
    warnings = []
    concrete = {"water", "tea", "coffee", "rice", "book", "cup", "box", "bag", "bread"}
    places = {"station", "shop", "school", "town", "home", "here", "there"}
    people = {"i", "you", "we", "he", "she", "person", "child", "friend"}

    def visit(node, path):
        if not isinstance(node, Meaning):
            return
        if node.op in ("give", "go", "meet", "think", "hungry", "remember"):
            if node.args[0].op in concrete | places:
                warnings.append((path + (0,), "unusual agent"))
        if node.op == "go" and node.args[1].op in concrete | people:
            warnings.append((path + (1,), "unusual destination"))
        if node.op == "give" and node.args[1].op in concrete:
            warnings.append((path + (1,), "unusual recipient"))
        for i, child in enumerate(node.args):
            visit(child, path + (i,))

    visit(analyze(text), ())
    return tuple(warnings)
