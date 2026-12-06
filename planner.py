"""Time planner logic and storage (no Kivy code in here).

Keep this file next to main.py. Planned items are saved in a small JSON file,
like the quiz history and the focus sessions.

Features: daily and weekly views, hourly time slots, tasks scheduled at a
time, conflict detection (overlapping items) and upcoming tasks. Focus
sessions are added here automatically (see start_focus_item / finish_focus).
"""
import json
import os
from dataclasses import dataclass
from datetime import datetime, timedelta

MAX_TITLE = 100
MIN_MINUTES, MAX_MINUTES = 5, 720
DAY_START_HOUR, DAY_END_HOUR = 6, 23  # hours always shown in the day view

WEEKDAYS = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")
MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun",
          "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")


@dataclass
class PlanItem:
    id: int
    title: str
    start: datetime
    end: datetime
    kind: str = "task"      # "task" (planned) or "focus" (a focus session)
    done: bool = False
    linked: bool = False    # a planned task that was started as a focus session

    @property
    def minutes(self):
        return int(round((self.end - self.start).total_seconds() / 60))


# ---------------------------------------------------------------- formatting
def combine(day, hour, minute):
    return datetime(day.year, day.month, day.day, hour, minute)


def parse_time(text):
    """'9', '9:30', '09.30', '9h30' or '0930' to (hour, minute)."""
    t = (text or "").strip().lower().replace("h", ":").replace(".", ":").replace(" ", "")
    if not t:
        raise ValueError("Type a start time, for example 09:30.")
    try:
        if ":" in t:
            hh, mm = t.split(":", 1)
            hour, minute = int(hh), int(mm) if mm else 0
        elif t.isdigit() and len(t) <= 2:
            hour, minute = int(t), 0
        elif t.isdigit() and len(t) in (3, 4):
            hour, minute = int(t[:-2]), int(t[-2:])
        else:
            raise ValueError
    except ValueError:
        raise ValueError("That time looks wrong. Use HH:MM, for example 09:30.") from None
    if not (0 <= hour <= 23 and 0 <= minute <= 59):
        raise ValueError("That time looks wrong. Use HH:MM, for example 09:30.")
    return hour, minute


def fmt_time(dt):
    return f"{dt.hour:02d}:{dt.minute:02d}"


def fmt_range(item):
    return f"{fmt_time(item.start)}\u2013{fmt_time(item.end)}"


def fmt_minutes(minutes):
    minutes = int(minutes)
    h, m = divmod(minutes, 60)
    if h and m:
        return f"{h}h {m:02d}m"
    return f"{h}h" if h else f"{m} min"


def fmt_day(day):
    return f"{WEEKDAYS[day.weekday()]} {day.day} {MONTHS[day.month - 1]}"


def rel_day(day, today):
    delta = (day - today).days
    if delta == 0:
        return "Today"
    if delta == 1:
        return "Tomorrow"
    if delta == -1:
        return "Yesterday"
    return fmt_day(day)


def week_start(day):
    """The Monday of the week that contains `day`."""
    return day - timedelta(days=day.weekday())


def time_until(target, now):
    mins = int((target - now).total_seconds() // 60)
    if mins < 1:
        return "starting now"
    if mins < 60:
        return f"in {mins} min"
    if mins < 24 * 60:
        h, m = divmod(mins, 60)
        return f"in {h}h {m:02d}m" if m else f"in {h}h"
    days = mins // (24 * 60)
    return f"in {days} day{'s' if days != 1 else ''}"


def overlaps(a_start, a_end, b_start, b_end):
    return a_start < b_end and b_start < a_end


# ------------------------------------------------------------------- storage
class PlannerStore:
    def __init__(self, path):
        self.path = path
        self.items = []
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
        for d in data.get("items", []):
            try:
                self.items.append(PlanItem(
                    id=int(d["id"]), title=str(d["title"]),
                    start=datetime.fromtimestamp(float(d["start_ts"])),
                    end=datetime.fromtimestamp(float(d["end_ts"])),
                    kind=str(d.get("kind", "task")), done=bool(d.get("done", False)),
                    linked=bool(d.get("linked", False))))
            except (KeyError, TypeError, ValueError, OSError):
                continue
        self._next_id = max((i.id for i in self.items), default=0) + 1

    def _save(self):
        data = {"items": [
            {"id": i.id, "title": i.title, "start_ts": i.start.timestamp(),
             "end_ts": i.end.timestamp(), "kind": i.kind, "done": i.done,
             "linked": i.linked}
            for i in self.items]}
        folder = os.path.dirname(self.path)
        if folder:
            os.makedirs(folder, exist_ok=True)
        tmp = self.path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(data, f)
        os.replace(tmp, self.path)

    def _new(self, **kw):
        item = PlanItem(id=self._next_id, **kw)
        self._next_id += 1
        self.items.append(item)
        return item

    # -- basic actions
    def get(self, item_id):
        for i in self.items:
            if i.id == item_id:
                return i
        return None

    def add(self, title, start, minutes, kind="task"):
        """Schedule a task. Raises ValueError with a friendly message."""
        title = (title or "").strip()
        if not title:
            raise ValueError("Give the task a name first.")
        if len(title) > MAX_TITLE:
            raise ValueError(f"Task name is too long (max {MAX_TITLE} characters).")
        if not MIN_MINUTES <= minutes <= MAX_MINUTES:
            raise ValueError(f"Length must be between {MIN_MINUTES} and {MAX_MINUTES} minutes.")
        item = self._new(title=title, start=start, end=start + timedelta(minutes=minutes),
                         kind=kind)
        self._save()
        return item

    def delete(self, item_id):
        self.items = [i for i in self.items if i.id != item_id]
        self._save()

    def toggle_done(self, item_id):
        item = self.get(item_id)
        if item:
            item.done = not item.done
            self._save()

    # -- views
    def items_on(self, day):
        """Items that start on `day`, earliest first."""
        return sorted((i for i in self.items if i.start.date() == day),
                      key=lambda i: (i.start, i.id))

    def conflicts(self, start, end, exclude_id=None):
        """Items that overlap the time range start..end."""
        return [i for i in self.items
                if i.id != exclude_id and overlaps(start, end, i.start, i.end)]

    @staticmethod
    def clash_map(items):
        """{item id: another item it overlaps} for a list of items."""
        clash = {}
        for a in items:
            for b in items:
                if a.id < b.id and overlaps(a.start, a.end, b.start, b.end):
                    clash.setdefault(a.id, b)
                    clash.setdefault(b.id, a)
        return clash

    def upcoming(self, now=None, limit=3):
        """Not-done items that are running now or still to come, soonest first."""
        now = now or datetime.now()
        coming = [i for i in self.items if not i.done and i.end > now]
        return sorted(coming, key=lambda i: (i.start, i.id))[:limit]

    # -- link with focus mode
    def start_focus_item(self, title, minutes, plan_id=None, now=None):
        """A focus session starts: show it in the planner (from now for `minutes`).

        With plan_id, an existing planned task is moved to now and used for the
        session instead of adding a duplicate.
        """
        now = now or datetime.now()
        end = now + timedelta(minutes=minutes)
        item = self.get(plan_id) if plan_id is not None else None
        if item:
            item.kind, item.linked, item.done = "focus", True, False
            item.start, item.end = now, end
        else:
            item = self._new(title=title.strip(), start=now, end=end, kind="focus")
        self._save()
        return item

    def finish_focus(self, plan_id, task, start, end, completed):
        """The session ended: set the real end time and mark it done.

        A planned task that was stopped early stays "not done" so it is not
        forgotten. A session stopped within seconds is removed again.
        Returns the item, or None if it was removed.
        """
        item = self.get(plan_id) if plan_id is not None else None
        if item is None:
            item = self._new(title=task, start=start, end=end, kind="focus", done=True)
        else:
            item.kind = "focus"
            item.start, item.end = start, end
            item.done = True if (completed or not item.linked) else False
        if not completed and not item.linked and (end - start).total_seconds() < 30:
            self.items = [i for i in self.items if i.id != item.id]
            self._save()
            return None
        if item.end <= item.start:
            item.end = item.start + timedelta(minutes=1)
        self._save()
        return item