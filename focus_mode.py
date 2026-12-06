"""Focus Mode logic and storage (no Kivy code in here).

Keep this file next to main.py. Sessions are saved in a small JSON file, the
same way the quiz history is, so it works offline on a phone. The running
session is saved too, so the timer survives closing the app.
"""
import json
import os
import time
from dataclasses import dataclass
from datetime import datetime, timedelta

MIN_MINUTES, MAX_MINUTES, MAX_TITLE = 1, 240, 100


@dataclass
class FocusRecord:
    id: int
    task: str
    start: datetime
    seconds: int
    planned_sec: int
    completed: bool


# ---------------------------------------------------------------- formatting
def fmt_clock(sec):
    """Countdown text: 24:59, or 1:05:00 for long sessions."""
    sec = max(0, int(sec + 0.999))
    h, rem = divmod(sec, 3600)
    m, s = divmod(rem, 60)
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m:02d}:{s:02d}"


def fmt_duration(sec):
    """Length text: 1h 05m, 24m 31s or 45s."""
    sec = int(round(sec or 0))
    h, rem = divmod(sec, 3600)
    m, s = divmod(rem, 60)
    if h:
        return f"{h}h {m:02d}m"
    if m:
        return f"{m}m {s:02d}s"
    return f"{s}s"


# ------------------------------------------------------------------ analysis
def focus_stats(records):
    """Totals for a list of records, or None when the list is empty."""
    if not records:
        return None
    secs = [r.seconds for r in records]
    return {
        "n": len(records),
        "total": sum(secs),
        "avg": sum(secs) / len(secs),
        "longest": max(secs),
        "completed": sum(1 for r in records if r.completed),
    }


def focus_tasks(records):
    """[(task, sessions, total_seconds)] sorted by most time first."""
    totals, counts = {}, {}
    for r in records:
        totals[r.task] = totals.get(r.task, 0) + r.seconds
        counts[r.task] = counts.get(r.task, 0) + 1
    return sorted(((t, counts[t], s) for t, s in totals.items()), key=lambda x: -x[2])


# ------------------------------------------------------------------- storage
class FocusStore:
    """Saved sessions plus the currently running one (`active`, or None)."""

    def __init__(self, path):
        self.path = path
        self.records = []
        self.active = None  # {"task", "start_ts", "planned_sec", "plan_id"}
        self._next_id = 1
        self._load()

    # -- file
    def _load(self):
        try:
            with open(self.path, encoding="utf-8") as f:
                data = json.load(f)
        except (OSError, ValueError):
            return
        if not isinstance(data, dict):
            return
        for d in data.get("records", []):
            try:
                self.records.append(FocusRecord(
                    id=int(d["id"]), task=str(d["task"]),
                    start=datetime.fromtimestamp(float(d["start_ts"])),
                    seconds=int(d["seconds"]), planned_sec=int(d["planned_sec"]),
                    completed=bool(d["completed"])))
            except (KeyError, TypeError, ValueError, OSError):
                continue
        act = data.get("active")
        try:
            if isinstance(act, dict):
                plan_id = act.get("plan_id")
                self.active = {"task": str(act["task"]), "start_ts": float(act["start_ts"]),
                               "planned_sec": int(act["planned_sec"]),
                               "plan_id": int(plan_id) if plan_id is not None else None}
        except (KeyError, TypeError, ValueError):
            self.active = None
        self._next_id = max((r.id for r in self.records), default=0) + 1

    def _save(self):
        data = {
            "records": [
                {"id": r.id, "task": r.task, "start_ts": r.start.timestamp(),
                 "seconds": r.seconds, "planned_sec": r.planned_sec, "completed": r.completed}
                for r in self.records
            ],
            "active": self.active,
        }
        folder = os.path.dirname(self.path)
        if folder:
            os.makedirs(folder, exist_ok=True)
        tmp = self.path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(data, f)
        os.replace(tmp, self.path)

    # -- running session
    def start(self, task, minutes):
        task = (task or "").strip()
        if not task:
            raise ValueError("Type what you are working on first.")
        if len(task) > MAX_TITLE:
            raise ValueError(f"Task name is too long (max {MAX_TITLE} characters).")
        if not MIN_MINUTES <= minutes <= MAX_MINUTES:
            raise ValueError(f"Pick between {MIN_MINUTES} and {MAX_MINUTES} minutes.")
        if self.active:  # only one running session at a time
            self.finish(completed=False)
        self.active = {"task": task, "start_ts": time.time(),
                       "planned_sec": int(minutes * 60), "plan_id": None}
        self._save()

    def set_plan_id(self, plan_id):
        """Remember which planner item belongs to the running session."""
        if self.active is not None:
            self.active["plan_id"] = plan_id
            self._save()

    def elapsed(self):
        if not self.active:
            return 0.0
        return max(0.0, time.time() - self.active["start_ts"])

    def remaining(self):
        if not self.active:
            return 0.0
        return self.active["planned_sec"] - self.elapsed()

    def finish(self, completed):
        """End the running session and save it. Returns the record (or None)."""
        act = self.active
        if act is None:
            return None
        seconds = self.elapsed()
        if completed:
            seconds = min(seconds, act["planned_sec"])
        rec = FocusRecord(
            id=self._next_id, task=act["task"],
            start=datetime.fromtimestamp(act["start_ts"]),
            seconds=int(round(seconds)), planned_sec=act["planned_sec"],
            completed=bool(completed))
        self._next_id += 1
        self.records.append(rec)
        self.active = None
        self._save()
        return rec

    # -- history
    def records_since(self, range_name):
        """Records (oldest first) for 'Today', '7 days' or 'All time'."""
        now = datetime.now()
        if range_name == "Today":
            since = now.replace(hour=0, minute=0, second=0, microsecond=0)
        elif range_name == "7 days":
            since = now - timedelta(days=7)
        else:
            return list(self.records)
        return [r for r in self.records if r.start >= since]

    def last_task(self):
        return self.records[-1].task if self.records else ""

    def clear_records(self):
        self.records = []
        self._save()