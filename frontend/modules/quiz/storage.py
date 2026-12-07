"""Local JSON storage for the quiz history (a single file on the device)."""
from __future__ import annotations

import json
import os
from typing import List

from .engine import Attempt, by_time


class HistoryStore:
    def __init__(self, path: str):
        self.path = path
        self.attempts: List[Attempt] = self._load()

    def _load(self) -> List[Attempt]:
        try:
            with open(self.path, "r", encoding="utf-8") as fh:
                raw = json.load(fh)
            return by_time([Attempt.from_dict(d) for d in raw])
        except (OSError, ValueError, KeyError, TypeError):
            # Missing or damaged file: start with an empty history.
            return []

    def _save(self) -> None:
        try:
            folder = os.path.dirname(self.path)
            if folder:
                os.makedirs(folder, exist_ok=True)
            tmp = self.path + ".tmp"
            with open(tmp, "w", encoding="utf-8") as fh:
                json.dump([a.to_dict() for a in self.attempts], fh, indent=2)
            os.replace(tmp, self.path)
        except OSError:
            pass  # The app keeps working from memory if the disk is not writable.

    def add(self, attempt: Attempt) -> None:
        self.attempts.append(attempt)
        self._save()

    def replace_all(self, attempts: List[Attempt]) -> None:
        self.attempts = by_time(list(attempts))
        self._save()

    def clear(self) -> None:
        self.attempts = []
        self._save()
