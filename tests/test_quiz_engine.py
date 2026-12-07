"""Unit tests for the quiz logic. Run from the project folder:  python -m unittest discover -s tests"""
import os
import random
import tempfile
import unittest
from datetime import datetime, timedelta

from frontend.modules.quiz import engine
from frontend.modules.quiz.engine import Attempt, QuizRun
from frontend.modules.quiz.quiz_data import QUIZZES, get_quiz
from frontend.modules.quiz.storage import HistoryStore


def play(run, wrong):
    """Answer every question; the first `wrong` ones deliberately wrong."""
    for n in range(run.total):
        right = next(i for i, c in enumerate(run.question.choices) if c.correct)
        run.select(right if n >= wrong else (right + 1) % len(run.question.choices))
        run.validate()
        run.advance()


class ContentTests(unittest.TestCase):
    def test_every_question_is_well_formed(self):
        ids = set()
        for quiz in QUIZZES:
            self.assertNotIn(quiz.id, ids)
            ids.add(quiz.id)
            self.assertGreaterEqual(len(quiz.questions), 6)
            for q in quiz.questions:
                self.assertEqual(len(q.options), 4)
                self.assertEqual(len(set(q.options)), 4, q.text)
                self.assertTrue(0 <= q.answer < 4)
                self.assertTrue(q.why)


    def test_python_and_java_have_twelve_questions(self):
        self.assertEqual(len(get_quiz("python").questions), 12)
        self.assertEqual(len(get_quiz("java").questions), 12)

    def test_no_duplicate_question_text_within_a_quiz(self):
        for quiz in QUIZZES:
            texts = [q.text for q in quiz.questions]
            self.assertEqual(len(texts), len(set(texts)), quiz.id)


class RunTests(unittest.TestCase):
    def test_perfect_run(self):
        run = QuizRun(get_quiz("math"), random.Random(1))
        play(run, 0)
        self.assertTrue(run.finished)
        self.assertEqual(run.correct, 6)
        self.assertEqual(run.to_attempt().pct, 100)

    def test_two_wrong(self):
        run = QuizRun(get_quiz("science"), random.Random(2))
        play(run, 2)
        att = run.to_attempt()
        self.assertEqual((att.correct, att.total, att.pct), (4, 6, 67))
        self.assertEqual(sum(not e.ok for e in run.log), 2)

    def test_validate_needs_a_selection(self):
        run = QuizRun(get_quiz("math"))
        self.assertIsNone(run.validate())
        self.assertFalse(run.advance())

    def test_answer_cannot_change_after_validation(self):
        run = QuizRun(get_quiz("math"), random.Random(3))
        run.select(0)
        run.validate()
        before = (run.selected, run.correct)
        run.select(1)
        self.assertIsNone(run.validate())
        self.assertEqual((run.selected, run.correct), before)

    def test_fixed_options_keep_their_order(self):
        run = QuizRun(get_quiz("math"), random.Random(4))
        for q in run.questions:
            texts = [c.text for c in q.choices]
            self.assertEqual(texts, sorted(texts, key=lambda t: int(t.rstrip("°"))))

    def test_shuffled_options_still_contain_one_right_answer(self):
        for seed in range(20):
            run = QuizRun(get_quiz("python"), random.Random(seed))
            for q in run.questions:
                self.assertEqual(sum(c.correct for c in q.choices), 1)


class StatsTests(unittest.TestCase):
    def setUp(self):
        t0 = datetime(2026, 1, 1, 10)
        self.rows = [Attempt("math", c, 6, (t0 + timedelta(days=i)).isoformat(), id=f"a{i}")
                     for i, c in enumerate([3, 4, 5, 6])]

    def test_summary(self):
        s = engine.summary(self.rows)
        self.assertEqual((s["n"], s["best"]), (4, 100))
        self.assertEqual(s["avg"], 75)  # (50 + 67 + 83 + 100) / 4

    def test_trend_compares_recent_with_earlier(self):
        d, k = engine.trend(self.rows)
        self.assertEqual(k, 2)
        self.assertEqual(d, round((83 + 100) / 2 - (50 + 67) / 2))

    def test_trend_needs_two_attempts(self):
        self.assertIsNone(engine.trend(self.rows[:1]))

    def test_delta_map_is_per_quiz(self):
        mixed = self.rows + [Attempt("python", 2, 6, "2026-01-05T09:00:00", id="p0")]
        dm = engine.delta_map(mixed)
        self.assertIsNone(dm["a0"])
        self.assertIsNone(dm["p0"])
        self.assertEqual(dm["a1"], 67 - 50)

    def test_compare_with_previous(self):
        new = Attempt("math", 6, 6, "2026-02-01T10:00:00", id="new")
        prev, best = engine.compare_with_previous(self.rows, new)
        self.assertEqual(prev.id, "a3")
        self.assertFalse(best)  # ties the old best of 100
        low = Attempt("math", 1, 6, "2026-02-02T10:00:00", id="low")
        self.assertEqual(engine.compare_with_previous(self.rows, low)[1], False)
        first = Attempt("focus", 3, 6, "2026-02-03T10:00:00", id="f")
        self.assertEqual(engine.compare_with_previous(self.rows, first), (None, False))

    def test_new_personal_best(self):
        history = self.rows[:3]
        new = Attempt("math", 6, 6, "2026-02-01T10:00:00", id="new")
        self.assertTrue(engine.compare_with_previous(history, new)[1])

    def test_sample_history_is_marked_and_valid(self):
        sample = engine.sample_history(datetime(2026, 12, 3, 18, 0))
        self.assertTrue(all(a.sample for a in sample))
        self.assertTrue(all(0 <= a.correct <= a.total for a in sample))

    def test_quiz_stats_mixes_old_and_new_quiz_lengths(self):
        old = Attempt("python", 5, 6, "2026-01-01T10:00:00", id="old")   # 83%
        new = Attempt("python", 9, 12, "2026-01-02T10:00:00", id="new")  # 75%
        st = engine.quiz_stats([old, new], "python")
        self.assertEqual((st["best"].id, st["last"].id, st["attempts"]), ("old", "new", 2))
        self.assertIsNone(engine.quiz_stats([old, new], "java"))

    def test_sample_scores_scale_to_quiz_length(self):
        sample = engine.sample_history(datetime(2026, 12, 3, 18, 0))
        java = [a for a in sample if a.quiz_id == "java"]
        self.assertTrue(java)
        self.assertTrue(all(a.total == 12 for a in java))

    def test_verdicts(self):
        self.assertEqual([engine.verdict(p) for p in (100, 75, 50, 10)],
                         ["Excellent", "Well done", "Getting there", "Keep practising"])


class StorageTests(unittest.TestCase):
    def test_round_trip_and_clear(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "sub", "history.json")
            store = HistoryStore(path)
            self.assertEqual(store.attempts, [])
            store.add(Attempt("math", 5, 6, "2026-01-01T10:00:00", id="x"))
            again = HistoryStore(path)
            self.assertEqual([(a.id, a.pct) for a in again.attempts], [("x", 83)])
            again.clear()
            self.assertEqual(HistoryStore(path).attempts, [])

    def test_damaged_file_gives_empty_history(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "history.json")
            with open(path, "w") as fh:
                fh.write("{not json")
            self.assertEqual(HistoryStore(path).attempts, [])


if __name__ == "__main__":
    unittest.main()
