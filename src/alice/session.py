"""In-memory chat. Only complete turns enter the session."""

from datetime import datetime
import re

from . import conversation as rules
from .reasoning import acknowledges_ambiguity, ambiguous_pair, arithmetic_check


PERSONA = (
    "You are Alice, a friendly local text companion. Keep everyday chat brief and natural. "
    "Respond to what the person actually said. Give detail when it's useful. "
    "You only have this conversation. Never invent memories, personal experiences, "
    "observations or completed actions. You have no camera, microphone or device controls."
)
NO_VIEW = "I can't see your surroundings. I can only read this chat."
NO_AUDIO = "I can't hear your surroundings. I can only read this chat."
MAX_TURNS = 12


def messages(system, turns):
    return [{"role": "system", "content": system}] + [
        {"role": role, "content": text} for role, text in turns
    ]


def review(history, text, draft, pair):
    draft = rules.trim_conversational_tag(text, draft)
    if rules.visual_assertion(draft):
        return NO_VIEW
    if re.search(r"\bI (?:can |could |just )?(?:hear|heard) (?!you\b|of\b|about\b)", draft, re.I):
        return NO_AUDIO
    if rules.unsupported_recall(draft, rules.recall_evidence(draft, history)):
        return "I can't confirm that from what you've told me in this chat."
    if not acknowledges_ambiguity(pair, draft):
        return f"That could mean either {pair[0]} or {pair[1]}. Which did you mean?"
    if rules.unsolicited_repeat(history, text, draft):
        return "I'm repeating myself. Let me take a different angle if you'd like."
    return draft


class Session:
    def __init__(self, server):
        self.server = server
        self.history = []

    def clear(self):
        self.history.clear()

    def reply(self, text):
        text = text.strip()
        if not text or len(text) > 4096:
            raise ValueError("Enter between 1 and 4096 characters.")
        if rules.VISUAL_REQUEST.search(text):
            answer = NO_VIEW
        elif re.search(r"\b(?:can|could|did|do) you hear\b(?! (?:of|about)\b)", text, re.I):
            answer = NO_AUDIO
        else:
            answer = self._generate(text)
        self.history.extend([("user", text), ("assistant", answer)])
        del self.history[:-2 * MAX_TURNS]
        return answer

    def _generate(self, text):
        history = rules.topical_history(self.history, text)
        system = PERSONA
        if rules.requests_clock(text):
            system += f" The local time is {datetime.now():%H:%M}."
        if hint := arithmetic_check(text):
            system += " " + hint
        settings = self.server.settings
        retained = rules.limited_history(
            history, text, lambda turns: self.server.count(messages(system, turns)),
            settings.context_tokens - settings.reply_tokens,
        )
        pair = ambiguous_pair(retained, text)
        draft = self.server.complete(messages(system, retained + [("user", text)]))
        return review(retained, text, draft, pair)
