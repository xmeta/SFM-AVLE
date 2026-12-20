"""Tavi Daily 0.1. Public scripted exchanges, never HH observations."""

# Literal-only Number grammar. Avoid shadowing stdlib numbers during test discovery.
def literal(n):
    if type(n) is not int or n < 0 or n.bit_length() > 256:
        raise ValueError("invalid quantity")
    digits = "aiue"
    text = "g" + digits[n % 4]
    while n >= 4:
        n //= 4
        text = "b" + digits[n % 4] + text
    return text



# One externally framed turn. Role and turn order are supplied by the channel.
ACT = dict(zip("ask request promise report correct propose forbid confirm".split(),
               "ke pa da ta ti po no ko".split()))
SHORT = dict(zip("yes refuse thanks sorry hello empathize ask_wish continue".split(),
                 "sa si se su so ma mi mu".split()))
HEAD = dict(zip(
    "hand stay go_ahead wait_platform meet_today box loose wipe restore "
    "disappointed listen brainstorm walk pass".split(),
    "na ni nu ne ra ri ru re ro la li lu le lo".split()))
ARG = {"guide": "fa", "recorder": "fi", "east": "fu", "west": "fe"}
DOMAINS = {"hand": ("guide", "recorder"), "pass": ("east", "west")}
COUNTED = {"wait_platform", "meet_today", "box", "loose"}
REVERSE = {v: k for table in (ACT, SHORT, HEAD, ARG) for k, v in table.items()}


def encode(act, *content):
    if act in SHORT and not content:
        return SHORT[act]
    if act not in ACT or not content or content[0] not in HEAD:
        raise ValueError("unknown act or predicate")
    head, *args = content
    word = ACT[act] + HEAD[head]
    if head in DOMAINS:
        if len(args) != 1 or args[0] not in DOMAINS[head]:
            raise ValueError("wrong role or direction")
        return word + ARG[args[0]]
    arity = int(head in COUNTED) + int(head in ("box", "loose") and act == "confirm")
    if len(args) != arity or any(type(n) is not int or n < 0 for n in args):
        raise ValueError("wrong quantity")
    if head == "meet_today" and args[0] > 23:
        raise ValueError("hour")
    if head in ("box", "loose", "wait_platform") and 0 in args:
        raise ValueError("positive quantity required")
    if arity == 2 and args[1] != args[0] * (2 if head == "box" else 1):
        raise ValueError("incorrect total for this shop")
    return word + "".join(map(literal, args))


def decode(text):
    if type(text) is not str or len(text) % 2 or not 2 <= len(text) <= 516:
        raise ValueError("turn length")
    try:
        act = REVERSE[text[:2]]
        content = []
        if len(text) > 2:
            content.append(REVERSE[text[2:4]])
        pos = 4
        while pos < len(text):
            if text[pos] in "bg":
                end = text.index("g", pos) + 2
                number = 0
                for offset in range(pos, end, 2):
                    number = 4 * number + "aiue".index(text[offset+1])
                content.append(number)
                pos = end
            else:
                content.append(REVERSE[text[pos:pos+2]])
                pos += 2
    except KeyError as error:
        raise ValueError("unknown syllable") from error
    if encode(act, *content) != text:
        raise ValueError("noncanonical turn")
    return (act, *content)


def reply(text):
    """One-step policy given only a received utterance and public context."""
    act, *content = decode(text)
    if act == "propose":
        return ("yes",)
    if act == "request":
        if content[0] in ("box", "loose"):
            head, n = content
            return ("confirm", head, n, n * (2 if head == "box" else 1))
        if content == ["listen"]:
            return ("continue",)
        if content == ["brainstorm"]:
            return ("ask", "walk")
        return ("promise", *content)
    if act == "correct":
        return ("promise", *content)
    if act == "forbid" and content[0] == "pass":
        return ("promise", "pass", "west" if content[1] == "east" else "east")
    if act == "promise" and content[0] in ("wipe", "restore"):
        return ("promise", "restore" if content[0] == "wipe" else "wipe")
    raise ValueError("no scripted response")


def cases():
    """domain, public opening turns, private speaker, alternative outgoing messages."""
    yield "people", (), "A", (("request", "hand", "guide"), ("request", "hand", "recorder"))
    yield "health", (), "A", (("request", "stay"), ("request", "go_ahead"))
    yield "travel", (("B", ("promise", "wait_platform", 2)),), "A", (
        ("correct", "wait_platform", 3), ("correct", "wait_platform", 4))
    yield "plans", (), "B", (("propose", "meet_today", 15), ("propose", "meet_today", 16))
    yield "shopping", (), "A", (("request", "box", 2), ("request", "loose", 2))
    yield "work", (), "B", (("promise", "wipe"), ("promise", "restore"))
    yield "social", (("A", ("report", "disappointed")), ("B", ("empathize",)),
                     ("B", ("ask_wish",))), "A", (("request", "listen"), ("request", "brainstorm"))
    yield "safety", (), "A", (("forbid", "pass", "east"), ("forbid", "pass", "west"))


def exchanges():
    for domain, opening, speaker, messages in cases():
        for message in messages:
            turns = [(role, encode(*meaning)) for role, meaning in opening]
            sent = encode(*message)
            turns.append((speaker, sent))
            turns.append(("B" if speaker == "A" else "A", encode(*reply(sent))))
            yield domain, turns


def utterances():
    for _, turns in exchanges():
        for _, text in turns:
            yield text


def commitments(turns):
    """Replay promises and agreements. Last correction reopens a decision."""
    state = {}
    pending = None
    for role, text in turns:
        act, *content = decode(text)
        if role not in ("A", "B"):
            raise ValueError("unknown speaker")
        if act == "yes":
            if pending is None or pending[0] == role:
                raise ValueError("no other speaker's proposal")
            for participant in ("A", "B"):
                state[participant] = pending[1]
        elif act in ("promise", "confirm"):
            state[role] = tuple(content)
        elif act == "correct":
            for person, value in list(state.items()):
                if value[0] == content[0]:
                    del state[person]
        pending = (role, tuple(content)) if act == "propose" else None
    return state
