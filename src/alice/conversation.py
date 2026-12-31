"""Select context and check replies using the December conversation rules."""

import re


def limited_history(history, text, count, budget):
    chosen = list(history) + [("user", text)]
    while count(chosen) > budget:
        if len(chosen) == 1:
            raise ValueError("Message too long for the context window. Try a shorter message.")
        chosen = chosen[2:]
    return chosen[:-1]


VISUAL_REQUEST = re.compile(
    r"\b(?:what (?:do|can) you see|what (?:do|can) you (?:spot|make out)|(?:can|do|did) you see me|what(?:'s| is) (?:on my desk|behind me)|"
    r"(?:is|was) (?:anyone|someone) behind me|what am i (?:doing|wearing)|"
    r"(?:can|could|do|did) you see (?:whether|if|what (?:is|color|colour))|"
    r"did you see me \w+)\b", re.I,
)


VISUAL_ASSERTION = re.compile(
    r"\b(?:(?:i|the (?:camera|feed|frame)) (?:can |could )?(?:see|saw|spot(?:ted)?|notice[d]?|show(?:s|ed)?)\b"
    r"(?! (?:what you mean|your point))|"
    r"(?:you (?:look|seem) like you(?:'re| are)|looks like (?:you|there)|you(?:'re| are) "
    r"(?:sitting|standing|wearing|staring|holding|looking at|at (?:your|the) desk))\b|"
    r"(?:on|in) (?:the|my) (?:camera|feed|screen)\b|"
    r"(?:the|your) (?:camera|feed) (?:is|was) (?:on|off|paused|blurry|active)\b)", re.I,
)


_SWITCH = re.compile(
    r"^\s*(?:anyway[, ]+)?(?:enough (?:of|about) (?:that|this)|"
    r"(?:new|different|chang(?:e|ing)(?: the)?) (?:topic|subject)s?|"
    r"let['\u2019]s move on|switching gears)(?=[.!?,:\u2014\s]|$)", re.I)


def topical_history(history, user):
    """Keep explicit subject changes local to generation, preserving earlier turns for recall."""
    if re.search(r"\b(?:earlier|previously|remember|before|back to|mentioned|recall)\b", user, re.I):
        return history
    if _SWITCH.match(user):
        return []
    for index in range(len(history)-1, -1, -1):
        role, line = history[index]
        if role == "user" and _SWITCH.match(line):
            if re.search(r"\bdid (?:i|you)\b", user, re.I):
                # A recently named subject can be resolved without bringing back discarded topics.
                subjects = set(re.findall(r"\w{4,}", user.casefold())) - {
                    "what", "which", "that", "name", "call", "tell", "about", "have", "said", "your"}
                local = " ".join(t for role, t in history[index:] if role == "user")
                if not subjects.intersection(re.findall(r"\w+", local.casefold())):
                    return history
            return history[index:]
    return history


def unsolicited_repeat(history, user, draft):
    """Compare a draft to recent assistant contributions within this session only."""
    def normalize(line):
        return " ".join(re.findall(r"[^\W_]+", line.casefold()))

    def subjects(line):
        return {w.removesuffix("s") for w in normalize(line).split() if len(w) >= 5
                and w not in {"would", "could", "might", "about", "there", "where", "which",
                              "sounds", "think", "should", "right", "again", "still", "really",
                              "something", "anything", "actually", "today", "never", "going",
                              "maybe", "guess", "yourself", "don't", "little", "thing", "other"}}

    recent = [text for role, text in history[-12:] if role == "assistant"]
    if history and _SWITCH.match(user):
        previous = set().union(*(subjects(t) for _, t in history[-6:]))
        if (subjects(draft) - subjects(user)) & previous:
            return True
    if not recent or re.search(r"\b(?:repeat|again|say that|tell me more|explain|go on|what about|"
                               r"which one|why|that one|those|elaborate)\b", user, re.I):
        return False
    if len(normalize(draft).split()) >= 3 and any(normalize(draft) == normalize(t) for t in recent):
        return True
    anchored = subjects(user)
    for role, line in history[-6:]:
        if role == "user":
            anchored.update(subjects(line))
    return any(sum(term in subjects(t) for t in recent) >= 2 for term in subjects(draft) - anchored)


def recall_evidence(answer, history):
    """A previous assistant reply is never evidence of a personal memory."""
    prior = [text for role, text in history if role == "user"]
    if not prior:
        return False
    claim = re.search(r"\b(?:remember|recall|you (?:mentioned|said|told me))\b([^.!?]*)", answer, re.I)
    if not claim:
        return True
    terms = set(re.findall(r"\w{3,}", claim[1].casefold())) - {
        "you", "the", "and", "your", "that", "what", "this", "with", "from", "told", "was",
        "our", "about", "said", "there", "when", "mentioning", "earlier", "really", "very", "were", "have", "something"}
    return bool(terms.intersection(re.findall(r"\w+", " ".join(prior).casefold())))


def unsupported_recall(answer, has_context):
    return not has_context and bool(re.search(
        r"\b(?:I (?:(?:do|can|just|still|really|even|definitely|\w+ly) ){0,5}(?:remember|recall)\b|"
        r"you (?:mentioned|said|told me)\b|you (?:already |previously )?(?:told|asked) me (?:before|earlier|yesterday)|"
        r"(?:last time|when) we (?:talked|spoke|chatted))\b", answer, re.I))


def requests_clock(text):
    """Incidental temporal phrases should not invalidate the entire cached transcript."""
    return bool(re.search(
        r"\b(?:what(?:'s| is)? (?:the |your |current |local )*time|time (?:is it|now|please)|"
        r"(?:check|read) (?:the |your )?clock|how (?:late|early) is it|"
        r"how (?:long|many (?:hours|minutes)) (?:until|before|till|to)|"
        r"is it (?:already |still |too )?(?:late|early|morning|evening|noon|night|afternoon))\b",
        text, re.I))


def trim_conversational_tag(user, draft):
    """Drop a rhetorical tag after a standalone casual observation."""
    line = user.strip().replace("\u2019", "'")
    if not re.match(r"^I(?:[' ]|$)", line, re.I) or re.search(r"[?\r\n]", line):
        return draft
    match = re.fullmatch(
        r"([^?!.:\r\n\"“”]+), (?:isn['’]t it|aren['’]t they|wasn['’]t it|don['’]t they)\?",
        draft, re.I,
    )
    return match[1].rstrip() + "." if match else draft


def visual_assertion(text):
    line = text.replace("’", "'")
    if re.fullmatch(r"I (?:have no (?:idea|evidence of)|don't know|cannot tell|can't tell) "
                    r"what you(?:'re| are) (?:wearing|holding|doing)[.!]?", line.strip(), re.I):
        return False
    for claim in VISUAL_ASSERTION.finditer(line):
        prefix = re.split(r"[.!?,;:\n]", line[:claim.start()])[-1]
        suffix = line[claim.end():]
        if re.match(r"\s*if\s*$", prefix, re.I) and re.match(r"[^.!?\n]*,", suffix):
            continue
        if re.fullmatch(r"looks like you", claim[0], re.I) and re.match(
                r"\s+(?:usually|normally|typically)\b", suffix, re.I):
            continue
        return True
    return False
