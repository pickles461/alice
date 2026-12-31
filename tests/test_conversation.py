import sys
from pathlib import Path
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from alice.conversation import limited_history, topical_history
from alice.reasoning import ambiguous_pair, arithmetic_check
from alice.session import NO_AUDIO, NO_VIEW, Session, review


class ConversationTests(unittest.TestCase):
    def setUp(self):
        self.history = [
            ("user", "I planted basil."), ("assistant", "How is the basil doing?"),
            ("user", "New topic. Let's talk about clouds."), ("assistant", "Sure."),
        ]

    def test_topic_change_does_not_erase_recall(self):
        self.assertEqual(topical_history(self.history, "New topic!"), [])
        self.assertEqual(topical_history(self.history, "And rain?"), self.history[2:])
        self.assertEqual(topical_history(self.history, "What did I mention earlier?"), self.history)

    def test_budget_drops_complete_turns(self):
        self.assertEqual(limited_history(self.history, "Rain?", len, 3), self.history[2:])
        with self.assertRaises(ValueError):
            limited_history([], "Hello", len, 0)

    def test_exact_arithmetic_is_bounded(self):
        self.assertIn("= 3/10.", arithmetic_check("New topic: 0.1 + 0.2"))
        self.assertIn("= 6.", arithmetic_check("(8 + 4) ÷ 2"))
        for text in ("1/0", "2**99", "print(42)", "3-2-1", "9+" * 60 + "1"):
            with self.subTest(text=text):
                self.assertEqual(arithmetic_check(text), "")

    def test_terminating_decimal_hint(self):
        self.assertIn("6.75", arithmetic_check("What is 27 / 4?"))
        self.assertNotIn("decimal", arithmetic_check("1/3"))

    def test_ambiguous_pronoun(self):
        pair = ambiguous_pair([], "Aster told Birch that they won. Who won?")
        self.assertEqual(pair, ("Aster", "Birch"))
        self.assertIn("either Aster or Birch", review([], "Who won?", "Birch won.", pair))

    def test_assistant_cannot_supply_recall_evidence(self):
        history = [("user", "Hello"), ("assistant", "You planted basil.")]
        draft = "You told me about basil."
        self.assertNotEqual(review(history, "Remember?", draft, None), draft)
        self.assertEqual(review(self.history, "Remember?", draft, None), draft)

    def test_repeat_requires_a_request(self):
        draft = self.history[1][1]
        self.assertNotEqual(review(self.history, "Go ahead.", draft, None), draft)
        self.assertEqual(review(self.history, "Repeat that.", draft, None), draft)

    def test_sensory_questions_do_not_require_a_server(self):
        session = Session(None)
        self.assertEqual(session.reply("Can you see me?"), NO_VIEW)
        self.assertEqual(session.reply("Can you hear that noise?"), NO_AUDIO)
        self.assertEqual(review([], "Hello", "I can see a desk.", None), NO_VIEW)
        self.assertEqual(len(session.history), 4)
        session.clear()
        self.assertEqual(session.history, [])

    def test_session_bound(self):
        session = Session(None)
        for i in range(15):
            session.reply(f"Can you see me? {i}")
        self.assertEqual(len(session.history), 24)
        self.assertTrue(session.history[0][1].endswith(" 3"))
        with self.assertRaises(ValueError):
            session.reply(" ")
