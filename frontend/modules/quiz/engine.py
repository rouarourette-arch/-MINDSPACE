"""Quiz logic for MINDSPACE Mini-Quiz. No Kivy imports, so it can be tested anywhere."""
from __future__ import annotations

import random
import uuid
from dataclasses import dataclass, asdict, field
from datetime import datetime, timedelta
from statistics import mean
from typing import Dict, List, Optional, Tuple

from .quiz_data import Quiz, get_quiz


def percent(correct: int, total: int) -> int:
    """Whole-number percentage, rounding halves up."""
    return int(100 * correct / total + 0.5) if total else 0


def verdict(pct: int) -> str:
    if pct >= 90:
        return "Excellent"
    if pct >= 70:
        return "Well done"
    if pct >= 50:
        return "Getting there"
    return "Keep practising"


# ---------------------------------------------------------------- attempts
@dataclass
class Attempt:
    """One finished quiz, saved to the history."""
    quiz_id: str
    correct: int
    total: int
    at: str = field(default_factory=lambda: datetime.now().isoformat(timespec="seconds"))
    id: str = field(default_factory=lambda: uuid.uuid4().hex[:12])
    sample: bool = False

    @property
    def pct(self) -> int:
        return percent(self.correct, self.total)

    @property
    def when(self) -> datetime:
        return datetime.fromisoformat(self.at)

    def to_dict(self) -> dict:
        return asdict(self)

    @staticmethod
    def from_dict(d: dict) -> "Attempt":
        return Attempt(
            quiz_id=str(d["quiz_id"]), correct=int(d["correct"]), total=int(d["total"]),
            at=str(d["at"]), id=str(d.get("id") or uuid.uuid4().hex[:12]),
            sample=bool(d.get("sample", False)),
        )


def by_time(attempts: List[Attempt]) -> List[Attempt]:
    return sorted(attempts, key=lambda a: a.when)


# -------------------------------------------------------------- a quiz run
@dataclass
class Choice:
    text: str
    correct: bool


@dataclass
class RunQuestion:
    text: str
    why: str
    choices: List[Choice]

    @property
    def right_text(self) -> str:
        return next(c.text for c in self.choices if c.correct)


@dataclass
class LogEntry:
    question: str
    chosen: str
    right: str
    ok: bool


class QuizRun:
    """A quiz in progress: select, validate, advance."""

    def __init__(self, quiz: Quiz, rng: Optional[random.Random] = None):
        rng = rng or random.Random()
        self.quiz = quiz
        questions = list(quiz.questions)
        rng.shuffle(questions)
        self.questions: List[RunQuestion] = []
        for q in questions:
            choices = [Choice(t, i == q.answer) for i, t in enumerate(q.options)]
            if not q.fixed:
                rng.shuffle(choices)
            self.questions.append(RunQuestion(q.text, q.why, choices))
        self.index = 0
        self.selected: Optional[int] = None
        self.validated = False
        self.correct = 0
        self.log: List[LogEntry] = []
        self.finished = False

    @property
    def total(self) -> int:
        return len(self.questions)

    @property
    def question(self) -> RunQuestion:
        return self.questions[self.index]

    @property
    def is_last(self) -> bool:
        return self.index == self.total - 1

    def select(self, i: int) -> None:
        """Pick an option. Ignored once the answer has been validated."""
        if self.validated or self.finished:
            return
        if 0 <= i < len(self.question.choices):
            self.selected = i

    def validate(self) -> Optional[bool]:
        """Check the selected option. Returns True or False, or None if nothing is selected."""
        if self.validated or self.finished or self.selected is None:
            return None
        q = self.question
        pick = q.choices[self.selected]
        self.validated = True
        if pick.correct:
            self.correct += 1
        self.log.append(LogEntry(q.text, pick.text, q.right_text, pick.correct))
        return pick.correct

    def advance(self) -> bool:
        """Move to the next question. Returns True when the quiz is over."""
        if not self.validated:
            return False
        if self.is_last:
            self.finished = True
            return True
        self.index += 1
        self.selected = None
        self.validated = False
        return False

    def to_attempt(self) -> Attempt:
        return Attempt(self.quiz.id, self.correct, self.total)


# ------------------------------------------------------------- statistics
def summary(attempts: List[Attempt]) -> Optional[Dict[str, int]]:
    if not attempts:
        return None
    pcts = [a.pct for a in attempts]
    return {"n": len(pcts), "avg": int(mean(pcts) + 0.5), "best": max(pcts)}


def trend(attempts: List[Attempt]) -> Optional[Tuple[int, int]]:
    """Recent attempts against the ones just before them.

    Returns (change in points, k) where k is how many attempts are on each
    side (up to 3), or None when there are fewer than two attempts.
    """
    ordered = by_time(attempts)
    n = len(ordered)
    if n < 2:
        return None
    k = min(3, n // 2)
    recent = mean(a.pct for a in ordered[-k:])
    before = mean(a.pct for a in ordered[-2 * k:-k])
    return int(round(recent - before)), k


def delta_map(attempts: List[Attempt]) -> Dict[str, Optional[int]]:
    """Change in percent against the previous attempt of the same quiz."""
    last: Dict[str, int] = {}
    out: Dict[str, Optional[int]] = {}
    for a in by_time(attempts):
        out[a.id] = a.pct - last[a.quiz_id] if a.quiz_id in last else None
        last[a.quiz_id] = a.pct
    return out


def compare_with_previous(history: List[Attempt], new: Attempt) -> Tuple[Optional[Attempt], bool]:
    """Previous attempt of the same quiz (before `new` is saved) and whether `new` beats them all."""
    earlier = by_time([a for a in history if a.quiz_id == new.quiz_id and a.id != new.id])
    if not earlier:
        return None, False
    return earlier[-1], new.pct > max(a.pct for a in earlier)


def quiz_stats(history: List[Attempt], quiz_id: str) -> Optional[Dict[str, object]]:
    """Best attempt (by percent), last attempt and attempt count for one quiz."""
    mine = by_time([a for a in history if a.quiz_id == quiz_id])
    if not mine:
        return None
    best = max(mine, key=lambda a: (a.pct, a.at))
    return {"best": best, "last": mine[-1], "attempts": len(mine)}


def sample_history(now: Optional[datetime] = None) -> List[Attempt]:
    """Clearly marked example results so the progress screen is not empty at first.

    Scores are written out of 6 and scaled to each quiz's real length.
    """
    now = now or datetime.now()
    rows = [("math", 3, 21, 9), ("python", 2, 19, 18), ("science", 4, 17, 14),
            ("math", 4, 14, 10), ("focus", 4, 12, 16), ("python", 3, 10, 11),
            ("java", 2, 9, 13), ("science", 4, 8, 19), ("math", 5, 6, 8),
            ("java", 3, 5, 10), ("python", 5, 4, 15), ("focus", 5, 2, 12),
            ("java", 5, 2, 9), ("math", 6, 1, 17)]
    out = []
    for i, (qid, out_of_6, days, hours) in enumerate(rows):
        when = now - timedelta(days=days, hours=hours)
        total = len(get_quiz(qid).questions)
        correct = min(total, int(out_of_6 / 6 * total + 0.5))
        out.append(Attempt(qid, correct, total, when.isoformat(timespec="seconds"),
                           id=f"sample{i}", sample=True))
    return out
