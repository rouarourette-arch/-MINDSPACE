"""MINDSPACE: time planner, focus mode and quizzes, built with Kivy.

Run on a computer:   python main.py
Build for Android:   buildozer android debug   (see README.md)
"""
import os
from datetime import datetime, timedelta

from kivy.config import Config
from kivy.utils import platform

# On a computer, open a phone-shaped window so the layout can be checked.
if platform not in ("android", "ios"):
    Config.set("graphics", "width", "400")
    Config.set("graphics", "height", "780")
    Config.set("graphics", "resizable", "1")

from kivy.app import App
from kivy.clock import Clock
from kivy.core.text import Label as CoreLabel
from kivy.core.window import Window
from kivy.graphics import Color, Ellipse, Line, Rectangle, RoundedRectangle
from kivy.metrics import dp, sp
from kivy.uix.behaviors import ButtonBehavior
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.gridlayout import GridLayout
from kivy.uix.label import Label
from kivy.uix.popup import Popup
from kivy.uix.screenmanager import NoTransition, Screen, ScreenManager
from kivy.uix.scrollview import ScrollView
from kivy.uix.textinput import TextInput
from kivy.uix.widget import Widget
from kivy.utils import escape_markup, get_color_from_hex

import engine
from engine import QuizRun
from quiz_data import QUIZZES, get_quiz
from planner import (DAY_END_HOUR, DAY_START_HOUR, PlannerStore, combine, fmt_day,
                     fmt_minutes, fmt_range, fmt_time, parse_time, rel_day, time_until,
                     week_start)
from focus_mode import FocusStore, fmt_clock, fmt_duration, focus_stats, focus_tasks
from storage import HistoryStore

# ------------------------------------------------------------------ theme
def hexc(value):
    """'#rrggbb' to an RGBA tuple."""
    return tuple(get_color_from_hex(value))


BG = hexc("#f4f1ea")
SURFACE = hexc("#fbf9f5")
INK = hexc("#3a3028")
MUTED = hexc("#6f6459")
ACCENT = hexc("#7a6249")
RULE = hexc("#d8cebf")
GOOD = hexc("#2f7048")
BAD = hexc("#a23f33")
WHITE = (1, 1, 1, 1)
CLEAR = (0, 0, 0, 0)


def blend(top, bottom, t):
    """Mix two RGBA colours; t is the share of `top`."""
    return tuple(top[i] * t + bottom[i] * (1 - t) for i in range(3)) + (1,)


def fmt_when(dt):
    return f"{dt.day} {dt.strftime('%b')}, {dt.strftime('%H:%M')}"


# ---------------------------------------------------------------- widgets
class Txt(Label):
    """Wrapping label that grows to fit its text."""

    def __init__(self, text="", size=14, color=INK, bold=False, halign="left", **kw):
        kw.setdefault("size_hint_y", None)
        super().__init__(text=text, font_size=sp(size), color=color, bold=bold,
                         halign=halign, valign="middle", markup=True, **kw)
        self.bind(width=self._wrap, texture_size=self._fit)

    def _wrap(self, *_):
        self.text_size = (self.width, None)

    def _fit(self, *_):
        self.height = self.texture_size[1] + dp(2)


def fit_label(text, size=13, color=INK, bold=False):
    """Label that is exactly as big as its text (for use inside rows)."""
    lbl = Label(text=text, font_size=sp(size), color=color, bold=bold, markup=True,
                size_hint=(None, None))
    lbl.bind(texture_size=lambda w, s: setattr(w, "size", s))
    return lbl


class Rule(Widget):
    def __init__(self, **kw):
        super().__init__(size_hint_y=None, height=dp(1), **kw)
        with self.canvas:
            Color(*RULE)
            self._r = Rectangle()
        self.bind(pos=self._u, size=self._u)

    def _u(self, *_):
        self._r.pos, self._r.size = self.pos, self.size


class Card(BoxLayout):
    """Rounded panel with a thin border that grows to fit its children."""

    def __init__(self, fill=SURFACE, border=RULE, border_width=1, **kw):
        kw.setdefault("orientation", "vertical")
        kw.setdefault("size_hint_y", None)
        kw.setdefault("padding", dp(16))
        kw.setdefault("spacing", dp(8))
        super().__init__(**kw)
        with self.canvas.before:
            self._fc = Color(*fill)
            self._fr = RoundedRectangle(radius=[dp(8)])
            self._bc = Color(*border)
            self._bl = Line(width=border_width)
        self.bind(pos=self._u, size=self._u)
        self.bind(minimum_height=self.setter("height"))

    def restyle(self, fill, border, border_width=1):
        self._fc.rgba, self._bc.rgba = fill, border
        self._bl.width = border_width

    def _u(self, *_):
        self._fr.pos, self._fr.size = self.pos, self.size
        self._bl.rounded_rectangle = (self.x, self.y, self.width, self.height, dp(8))


class PillButton(ButtonBehavior, Label):
    """Rounded button. style: 'primary' (filled) or 'ghost' (outlined)."""

    def __init__(self, text="", style="primary", **kw):
        kw.setdefault("size_hint_y", None)
        kw.setdefault("height", dp(46))
        super().__init__(text=text.upper(), font_size=sp(12), bold=True, **kw)
        self.style = style
        with self.canvas.before:
            self._c = Color()
            self._r = RoundedRectangle(radius=[dp(23)])
            self._bc = Color()
            self._bl = Line(width=1)
        self.bind(pos=self._u, size=self._u, state=self._u, disabled=self._u)
        self._u()

    def set_style(self, style):
        self.style = style
        self._u()

    def _u(self, *_):
        primary = self.style == "primary"
        fade = 0.4 if self.disabled else (0.85 if self.state == "down" else 1)
        fill = ACCENT if primary else CLEAR
        self._c.rgba = fill[:3] + (fade if primary else 0,)
        border = ACCENT if primary else (ACCENT if self.state == "down" else RULE)
        self._bc.rgba = border[:3] + (fade,)
        self.color = (WHITE if primary else INK)[:3] + (fade,)
        self._r.pos, self._r.size = self.pos, self.size
        self._r.radius = [self.height / 2]
        self._bl.rounded_rectangle = (self.x, self.y, self.width, self.height, self.height / 2)


class Icon(Widget):
    """Small line icons drawn with canvas lines: check, cross, up, down, flat, right."""

    def __init__(self, kind, color, size=18, **kw):
        s = dp(size)
        super().__init__(size_hint=(None, None), size=(s, s), **kw)
        self.kind, self.color = kind, color
        self.bind(pos=self._draw, size=self._draw)
        self._draw()

    def _draw(self, *_):
        self.canvas.clear()
        x, y = self.pos
        w, h = self.size
        pts = {
            "check": [[(.2, .5), (.42, .28), (.82, .75)]],
            "cross": [[(.22, .22), (.78, .78)], [(.22, .78), (.78, .22)]],
            "up": [[(.5, .15), (.5, .85)], [(.22, .58), (.5, .85), (.78, .58)]],
            "down": [[(.5, .85), (.5, .15)], [(.22, .42), (.5, .15), (.78, .42)]],
            "flat": [[(.2, .5), (.8, .5)]],
            "right": [[(.15, .5), (.85, .5)], [(.58, .22), (.85, .5), (.58, .78)]],
        }[self.kind]
        with self.canvas:
            Color(*self.color)
            for path in pts:
                flat = [c for px, py in path for c in (x + px * w, y + py * h)]
                Line(points=flat, width=dp(1.8), cap="round", joint="round")


def delta_row(d, size=13):
    """Icon plus text for a change in points; 'First attempt' when d is None."""
    row = BoxLayout(size_hint=(None, None), height=dp(22), spacing=dp(4))
    row.bind(minimum_width=row.setter("width"))
    if d is None:
        row.add_widget(fit_label("First attempt", size, MUTED))
        return row
    kind, color, text = (("up", GOOD, f"+{d} pts") if d > 0 else
                         ("down", BAD, f"−{abs(d)} pts") if d < 0 else
                         ("flat", MUTED, "No change"))
    icon = Icon(kind, color, 14)
    icon.pos_hint = {"center_y": .5}
    row.add_widget(icon)
    row.add_widget(fit_label(text, size, color, bold=d != 0))
    return row


def section(title, note=""):
    box = BoxLayout(orientation="vertical", size_hint_y=None, spacing=dp(6))
    box.bind(minimum_height=box.setter("height"))
    head = BoxLayout(size_hint_y=None, height=dp(20))
    head.add_widget(Txt(title.upper(), 12, ACCENT, bold=True))
    if note:
        head.add_widget(Txt(note, 11, MUTED, halign="right"))
    box.add_widget(head)
    box.add_widget(Rule())
    return box


def scroll_column(pad=20, spacing=14):
    sv = ScrollView(do_scroll_x=False, bar_width=dp(3), bar_color=RULE)
    col = BoxLayout(orientation="vertical", size_hint_y=None, spacing=dp(spacing),
                    padding=[dp(pad), dp(pad), dp(pad), dp(pad)])
    col.bind(minimum_height=col.setter("height"))
    sv.add_widget(col)
    return sv, col


def stat_tile(label, value, sub=""):
    box = BoxLayout(orientation="vertical", size_hint_y=None, spacing=dp(2))
    box.bind(minimum_height=box.setter("height"))
    box.add_widget(Txt(label.upper(), 10, MUTED))
    if isinstance(value, str):
        box.add_widget(Txt(value, 30, INK))
    else:
        holder = BoxLayout(size_hint_y=None, height=dp(36))
        value.pos_hint = {"center_y": .5}
        holder.add_widget(value)
        holder.add_widget(Widget())
        box.add_widget(holder)
    box.add_widget(Txt(sub, 11, MUTED) if sub else Widget(size_hint_y=None, height=0))
    return box


def stat_grid(tiles, cols):
    grid = GridLayout(cols=cols, size_hint_y=None, spacing=dp(8))
    grid.bind(minimum_height=grid.setter("height"))
    for t in tiles:
        grid.add_widget(t)
    return grid


class Screen_(Screen):
    """Base class: every screen rebuilds its content when it is about to show."""

    def on_pre_enter(self, *_):
        self.refresh()

    def refresh(self):
        pass


# ---------------------------------------------------------------- welcome
class Emblem(Widget):
    """Simple logo mark: a ring around a dot, drawn with canvas lines."""

    def __init__(self, size=40, **kw):
        s = dp(size)
        super().__init__(size_hint=(None, None), size=(s, s), **kw)
        self.bind(pos=self._draw, size=self._draw)
        self._draw()

    def _draw(self, *_):
        self.canvas.clear()
        cx, cy = self.center
        r = self.width / 2
        with self.canvas:
            Color(*ACCENT)
            Line(circle=(cx, cy, r - dp(1.5)), width=dp(2))
            Line(circle=(cx, cy, r * .55), width=dp(1.5))
            Ellipse(pos=(cx - r * .16, cy - r * .16), size=(r * .32, r * .32))


class ModeCard(ButtonBehavior, Card):
    """Tappable card for one mode: number, title, description, live detail, arrow."""

    def __init__(self, number, title, desc, detail, **kw):
        super().__init__(orientation="horizontal", padding=[dp(18), dp(16)],
                         spacing=dp(12), **kw)
        text = BoxLayout(orientation="vertical", size_hint_y=None, spacing=dp(3))
        text.bind(minimum_height=text.setter("height"))
        text.add_widget(Txt(number, 11, ACCENT, bold=True))
        text.add_widget(Txt(title, 22, INK, bold=True))
        text.add_widget(Txt(desc, 12, MUTED))
        text.add_widget(Txt(detail, 12, INK))
        arrow = BoxLayout(size_hint=(None, 1), width=dp(28))
        icon = Icon("right", ACCENT, 26)
        icon.pos_hint = {"center_y": .5}
        arrow.add_widget(icon)
        self.add_widget(text)
        self.add_widget(arrow)
        self.bind(state=self._press)

    def _press(self, *_):
        down = self.state == "down"
        self.restyle(blend(ACCENT, SURFACE, .08) if down else SURFACE, ACCENT if down else RULE)


class WelcomeScreen(Screen_):
    """Front page shown when the app opens: what the app is, and its three modes."""

    def refresh(self):
        app = App.get_running_app()
        self.clear_widgets()
        sv, col = scroll_column(pad=24, spacing=16)

        brand = BoxLayout(size_hint_y=None, height=dp(44), spacing=dp(12))
        mark = Emblem(40)
        mark.pos_hint = {"center_y": .5}
        name = Txt("MINDSPACE", 14, INK, bold=True)
        name.pos_hint = {"center_y": .5}
        brand.add_widget(mark)
        brand.add_widget(name)
        col.add_widget(brand)

        hour = datetime.now().hour
        greet = "Good morning" if hour < 12 else "Good afternoon" if hour < 18 else "Good evening"
        col.add_widget(Widget(size_hint_y=None, height=dp(8)))
        col.add_widget(Txt(greet.upper(), 12, ACCENT, bold=True))
        col.add_widget(Txt("Learn. Focus. Grow.", 40, INK))
        col.add_widget(Txt("Plan your time, work without distractions and test what you "
                           "know. Everything in one calm place.", 14, MUTED))
        col.add_widget(Rule())
        col.add_widget(Txt("CHOOSE A MODE", 12, ACCENT, bold=True))

        s = engine.summary(app.store.attempts)
        today = focus_stats(app.focus_store.records_since("Today"))
        if app.focus_store.active:
            focus_detail = "A session is running now"
        elif today:
            focus_detail = f"{fmt_duration(today['total'])} focused today"
        else:
            focus_detail = "No sessions today yet"
        now = datetime.now()
        upcoming = app.planner.upcoming(now, 1)
        if upcoming:
            nxt = upcoming[0]
            plan_detail = (f"Next: {escape_markup(nxt.title)} \u00b7 "
                           f"{rel_day(nxt.start.date(), now.date())} {fmt_time(nxt.start)}")
        else:
            plan_detail = "Nothing planned yet"
        modes = [
            ("01", "Time planner", "Plan your day and week, schedule tasks and avoid clashes.",
             plan_detail, "planner"),
            ("02", "Focus mode", "A distraction-free timer. Every session lands in your planner.",
             focus_detail, "focus"),
            ("03", "Quizzes", "Short tests with instant feedback, plus your progress over time.",
             f"{len(QUIZZES)} quizzes" + (f" \u00b7 {s['n']} taken" if s else ""), "home"),
        ]
        for number, title, desc, detail, target in modes:
            card = ModeCard(number, title, desc, detail)
            card.bind(on_release=lambda _w, t=target: app.show(t))
            col.add_widget(card)
        col.add_widget(Txt("Tap a mode to begin", 11, MUTED, halign="center"))
        self.add_widget(sv)


# ------------------------------------------------------------------- home
class HomeScreen(Screen_):
    def refresh(self):
        app = App.get_running_app()
        self.clear_widgets()
        sv, col = scroll_column()
        col.add_widget(Txt("MINDSPACE", 12, INK, bold=True))
        col.add_widget(Txt("Mini quiz", 46, ACCENT))
        col.add_widget(Txt("Quick tests to check what you know. Pick a quiz, answer the "
                           "questions, and watch your score improve.", 13, MUTED))

        s = engine.summary(app.store.attempts)
        col.add_widget(section("Your summary"))
        col.add_widget(stat_grid([
            stat_tile("Taken", str(s["n"]) if s else "0"),
            stat_tile("Average", f"{s['avg']}%" if s else "—"),
            stat_tile("Best", f"{s['best']}%" if s else "—"),
        ], 3))
        if not s:
            col.add_widget(Txt("Take a quiz to start tracking your progress.", 12, MUTED))

        col.add_widget(section("Choose a quiz", f"{len(QUIZZES)} available"))
        for quiz in QUIZZES:
            col.add_widget(self._card(app, quiz))
        self.add_widget(sv)

    def _card(self, app, quiz):
        st = engine.quiz_stats(app.store.attempts, quiz.id)
        card = Card(spacing=dp(6))
        card.add_widget(Txt(quiz.title, 20, INK, bold=True))
        card.add_widget(Txt(quiz.desc, 12, MUTED))
        card.add_widget(Txt(f"{len(quiz.questions)} questions · about {quiz.minutes} min", 12, MUTED))
        if st:
            b, l, n = st["best"], st["last"], st["attempts"]
            card.add_widget(Txt(
                f"Best {b.correct}/{b.total}   \u00b7   Last {l.correct}/{l.total}   "
                f"\u00b7   {n} attempt{'s' if n != 1 else ''}", 12, INK))
        else:
            card.add_widget(Txt("Not attempted yet", 12, MUTED))
        card.add_widget(Widget(size_hint_y=None, height=dp(4)))
        btn = PillButton("Try again" if st else "Start quiz")
        btn.bind(on_release=lambda *_: app.start_quiz(quiz.id))
        card.add_widget(btn)
        return card


# ------------------------------------------------------------------- quiz
class StepBar(Widget):
    def __init__(self, **kw):
        super().__init__(size_hint_y=None, height=dp(4), **kw)
        self.value = 0.0
        with self.canvas:
            Color(*RULE)
            self._t = RoundedRectangle(radius=[dp(2)])
            Color(*ACCENT)
            self._f = RoundedRectangle(radius=[dp(2)])
        self.bind(pos=self._u, size=self._u)

    def set_value(self, v):
        self.value = v
        self._u()

    def _u(self, *_):
        self._t.pos, self._t.size = self.pos, self.size
        self._f.pos = self.pos
        self._f.size = (self.width * self.value, self.height)


class Badge(Label):
    """Round letter badge for option A to D."""

    def __init__(self, letter, **kw):
        super().__init__(text=letter, font_size=sp(12), bold=True, color=MUTED,
                         size_hint=(None, None), size=(dp(28), dp(28)), **kw)
        with self.canvas.before:
            self._fill = Color(*CLEAR)
            self._e = Ellipse()
            self._bc = Color(*RULE)
            self._l = Line(width=1)
        self.bind(pos=self._u, size=self._u)

    def set_selected(self, on):
        self._fill.rgba = ACCENT if on else CLEAR
        self._bc.rgba = ACCENT if on else RULE
        self.color = WHITE if on else MUTED

    def _u(self, *_):
        self._e.pos, self._e.size = self.pos, self.size
        self._l.circle = (self.center_x, self.center_y, self.width / 2)


class OptionButton(ButtonBehavior, BoxLayout):
    """One answer choice. States: normal, selected, correct, wrong."""

    def __init__(self, letter, text, state_name="normal", **kw):
        super().__init__(orientation="horizontal", size_hint_y=None, height=dp(56),
                         padding=[dp(14), dp(8)], spacing=dp(12), **kw)
        with self.canvas.before:
            self._fc = Color(*SURFACE)
            self._fr = RoundedRectangle(radius=[dp(8)])
            self._bc = Color(*RULE)
            self._bl = Line(width=1)
        self.badge = Badge(letter)
        self.badge.pos_hint = {"center_y": .5}
        self.txt = Label(text=escape_markup(text), markup=True, font_size=sp(15), color=INK,
                         halign="left", valign="middle")
        self.txt.bind(width=lambda w, v: setattr(w, "text_size", (v, None)),
                      texture_size=self._fit)
        self.add_widget(self.badge)
        self.add_widget(self.txt)
        self.icon = None
        self.bind(pos=self._u, size=self._u)
        self.set_state(state_name)

    def _fit(self, *_):
        self.height = max(dp(56), self.txt.texture_size[1] + dp(28))

    def set_state(self, name):
        fill, border, width = {
            "normal": (SURFACE, RULE, 1),
            "selected": (blend(ACCENT, SURFACE, .10), ACCENT, 2),
            "correct": (blend(GOOD, SURFACE, .12), GOOD, 2),
            "wrong": (blend(BAD, SURFACE, .11), BAD, 2),
        }[name]
        self._fc.rgba, self._bc.rgba, self._bl.width = fill, border, width
        self.badge.set_selected(name == "selected")
        if name in ("correct", "wrong") and self.icon is None:
            self.icon = Icon("check" if name == "correct" else "cross",
                             GOOD if name == "correct" else BAD, 20)
            self.icon.pos_hint = {"center_y": .5}
            self.add_widget(self.icon)

    def _u(self, *_):
        self._fr.pos, self._fr.size = self.pos, self.size
        self._bl.rounded_rectangle = (self.x, self.y, self.width, self.height, dp(8))


class QuizScreen(Screen_):
    def refresh(self):
        app = App.get_running_app()
        run = app.run
        self.clear_widgets()
        if run is None:
            return
        q = run.question
        root = BoxLayout(orientation="vertical")

        head = BoxLayout(orientation="vertical", size_hint_y=None, spacing=dp(6),
                         padding=[dp(20), dp(16), dp(20), 0])
        head.bind(minimum_height=head.setter("height"))
        head.add_widget(Txt(run.quiz.title, 22, ACCENT))
        head.add_widget(Txt(f"QUESTION {run.index + 1} OF {run.total}   ·   SCORE {run.correct}",
                            11, MUTED))
        bar = StepBar()
        bar.set_value((run.index + (1 if run.validated else 0)) / run.total)
        head.add_widget(bar)
        root.add_widget(head)

        sv, col = scroll_column(pad=20, spacing=12)
        col.add_widget(Txt(escape_markup(q.text), 22, INK, bold=True))
        col.add_widget(Widget(size_hint_y=None, height=dp(2)))
        for i, choice in enumerate(q.choices):
            state = "normal"
            if run.validated:
                if choice.correct:
                    state = "correct"
                elif run.selected == i:
                    state = "wrong"
            elif run.selected == i:
                state = "selected"
            opt = OptionButton("ABCD"[i], choice.text, state)
            if not run.validated:
                opt.bind(on_release=lambda _w, i=i: self._choose(i))
            col.add_widget(opt)

        if run.validated:
            ok = q.choices[run.selected].correct
            colour = GOOD if ok else BAD
            fb = Card(fill=SURFACE, border=colour, border_width=1.5, spacing=dp(4))
            title = "Correct." if ok else "Incorrect."
            hexcol = "".join(f"{int(c * 255):02x}" for c in colour[:3])
            body = f"[b][color={hexcol}]{title}[/color][/b] "
            if not ok:
                body += f"The right answer is [b]{escape_markup(q.right_text)}[/b]. "
            body += escape_markup(q.why)
            fb.add_widget(Txt(body, 13, INK))
            col.add_widget(fb)
        root.add_widget(sv)

        bottom = BoxLayout(size_hint_y=None, height=dp(74), spacing=dp(12),
                           padding=[dp(20), dp(14), dp(20), dp(14)])
        leave = PillButton("Leave quiz", "ghost")
        leave.bind(on_release=lambda *_: app.leave_quiz())
        bottom.add_widget(leave)
        if run.validated:
            go = PillButton("See results" if run.is_last else "Next question")
            go.bind(on_release=lambda *_: self._next())
        else:
            go = PillButton("Validate answer")
            go.disabled = run.selected is None
            go.bind(on_release=lambda *_: self._validate())
        bottom.add_widget(go)
        root.add_widget(bottom)
        self.add_widget(root)

    def _choose(self, i):
        app = App.get_running_app()
        app.run.select(i)
        self.refresh()

    def _validate(self):
        app = App.get_running_app()
        if app.run.validate() is not None:
            self.refresh()

    def _next(self):
        App.get_running_app().next_question()


# ---------------------------------------------------------------- results
class Ring(Widget):
    """Circular score gauge with the percentage in the middle."""

    def __init__(self, pct, **kw):
        s = dp(130)
        super().__init__(size_hint=(None, None), size=(s, s), **kw)
        self.pct = pct
        label = CoreLabel(text=f"{pct}%", font_size=sp(30), bold=True)
        label.refresh()
        self._tex = label.texture
        with self.canvas:
            Color(*RULE)
            self._bg = Line(width=dp(7))
            Color(*ACCENT)
            self._fg = Line(width=dp(7), cap="round")
            Color(*INK)
            self._txt = Rectangle(texture=self._tex, size=self._tex.size)
        self.bind(pos=self._u, size=self._u)

    def _u(self, *_):
        r = self.width / 2 - dp(6)
        self._bg.circle = (self.center_x, self.center_y, r)
        self._fg.circle = (self.center_x, self.center_y, r, 0, max(1, self.pct * 3.6))
        tw, th = self._tex.size
        self._txt.pos = (self.center_x - tw / 2, self.center_y - th / 2)


class ResultsScreen(Screen_):
    def refresh(self):
        app = App.get_running_app()
        res = app.result
        self.clear_widgets()
        if res is None:
            return
        att, prev, best, log, quiz = res["attempt"], res["prev"], res["best"], res["log"], res["quiz"]
        sv, col = scroll_column()

        top = BoxLayout(size_hint_y=None, height=dp(150), spacing=dp(18))
        ring = Ring(att.pct)
        ring.pos_hint = {"center_y": .5}
        top.add_widget(ring)
        side = BoxLayout(orientation="vertical", spacing=dp(4))
        side.add_widget(Txt(engine.verdict(att.pct), 26, ACCENT))
        side.add_widget(Txt(quiz.title.upper(), 11, MUTED))
        side.add_widget(Txt(f"{att.correct} / {att.total}", 22, INK, bold=True))
        side.add_widget(Txt("FINAL SCORE", 10, MUTED))
        top.add_widget(side)
        col.add_widget(top)

        tally = BoxLayout(size_hint_y=None, height=dp(40), spacing=dp(24))
        for kind, colour, n, label in (("check", GOOD, att.correct, "Correct"),
                                       ("cross", BAD, att.total - att.correct, "Incorrect")):
            cell = BoxLayout(spacing=dp(8))
            icon = Icon(kind, colour, 18)
            icon.pos_hint = {"center_y": .5}
            cell.add_widget(icon)
            cell.add_widget(Txt(f"[b]{n}[/b]  {label}", 14, colour))
            tally.add_widget(cell)
        col.add_widget(tally)

        cmp_card = Card(spacing=dp(6))
        if prev:
            cmp_card.add_widget(Txt(
                f"Compared with your previous attempt ({prev.correct}/{prev.total}, {prev.pct}%):",
                13, INK))
            cmp_card.add_widget(delta_row(att.pct - prev.pct, 14))
            if best:
                cmp_card.add_widget(Txt("[b]New personal best.[/b]", 13, GOOD))
        else:
            cmp_card.add_widget(Txt("This was your first attempt at this quiz. Take it again "
                                    "to see how your score changes.", 13, INK))
        col.add_widget(cmp_card)

        col.add_widget(section("Answer review"))
        for entry in log:
            row = BoxLayout(size_hint_y=None, spacing=dp(12))
            row.bind(minimum_height=row.setter("height"))
            icon = Icon("check" if entry.ok else "cross", GOOD if entry.ok else BAD, 18)
            icon.pos_hint = {"top": 1}
            row.add_widget(icon)
            text = BoxLayout(orientation="vertical", size_hint_y=None, spacing=dp(2))
            text.bind(minimum_height=text.setter("height"))
            text.add_widget(Txt(f"[b]{escape_markup(entry.question)}[/b]", 14, INK))
            if entry.ok:
                text.add_widget(Txt(f"Your answer: {escape_markup(entry.chosen)} (correct)", 12, MUTED))
            else:
                text.add_widget(Txt(f"Your answer: {escape_markup(entry.chosen)}", 12, MUTED))
                text.add_widget(Txt(f"Correct answer: [b]{escape_markup(entry.right)}[/b]", 12, INK))
            row.add_widget(text)
            col.add_widget(row)
            col.add_widget(Rule())

        again = PillButton("Try again")
        again.bind(on_release=lambda *_: app.start_quiz(quiz.id))
        col.add_widget(again)
        more = PillButton("All quizzes", "ghost")
        more.bind(on_release=lambda *_: app.show("home"))
        col.add_widget(more)
        prog = PillButton("View progress", "ghost")
        prog.bind(on_release=lambda *_: app.show("progress"))
        col.add_widget(prog)
        self.add_widget(sv)


# --------------------------------------------------------------- progress
class BarChart(Widget):
    """Bar chart of score per attempt with an average line. Tap a bar to see its details."""

    def __init__(self, on_pick=None, **kw):
        super().__init__(size_hint_y=None, height=dp(230), **kw)
        self.entries = []
        self.picked = -1
        self.on_pick = on_pick
        self._geometry = []
        self.bind(pos=self.redraw, size=self.redraw)

    def set_entries(self, entries):
        self.entries = entries
        self.picked = len(entries) - 1
        self.redraw()

    def _text(self, text, x, y, size=11, color=MUTED, bold=False, anchor="center"):
        lbl = CoreLabel(text=text, font_size=sp(size), bold=bold)
        lbl.refresh()
        tex = lbl.texture
        w, h = tex.size
        px = x - w / 2 if anchor == "center" else x - w if anchor == "right" else x
        Color(*color)
        Rectangle(texture=tex, pos=(px, y - h / 2), size=(w, h))

    def redraw(self, *_):
        self.canvas.clear()
        self._geometry = []
        n = len(self.entries)
        if n == 0:
            return
        left, right, top, bottom = dp(38), dp(6), dp(22), dp(26)
        iw, ih = self.width - left - right, self.height - top - bottom
        x0, y0 = self.x + left, self.y + bottom
        slot = iw / n
        bw = min(dp(40), slot * 0.64)
        avg = sum(e.pct for e in self.entries) / n
        with self.canvas:
            for v in (0, 25, 50, 75, 100):
                y = y0 + ih * v / 100
                Color(*(MUTED[:3] + (0.6,) if v == 0 else RULE))
                Line(points=[x0, y, x0 + iw, y], width=1)
                self._text(f"{v}%", x0 - dp(6), y, 10, MUTED, anchor="right")
            for i, e in enumerate(self.entries):
                bx = x0 + slot * i + (slot - bw) / 2
                bh = max(dp(2), ih * e.pct / 100)
                r = min(dp(4), bw / 2, bh)
                Color(*(ACCENT if i == self.picked else blend(ACCENT, BG, .72)))
                RoundedRectangle(pos=(bx, y0), size=(bw, bh), radius=[r, r, 0, 0])
                cx = bx + bw / 2
                self._text(str(i + 1), cx, self.y + dp(10), 10, MUTED)
                if i == self.picked:
                    self._text(f"{e.pct}%", cx, y0 + bh + dp(10), 11, INK, bold=True)
                self._geometry.append((x0 + slot * i, x0 + slot * (i + 1)))
            Color(*INK[:3], 0.7)
            ya = y0 + ih * avg / 100
            dash, gap, x = dp(6), dp(4), x0
            while x < x0 + iw:  # drawn by hand so the dashes look the same on every device
                Line(points=[x, ya, min(x + dash, x0 + iw), ya], width=1.3)
                x += dash + gap

    def on_touch_down(self, touch):
        if self.collide_point(*touch.pos):
            for i, (a, b) in enumerate(self._geometry):
                if a <= touch.x < b:
                    self.picked = i
                    self.redraw()
                    if self.on_pick:
                        self.on_pick(i)
                    return True
        return super().on_touch_down(touch)


class ProgressScreen(Screen_):
    filter_id = "all"

    def refresh(self):
        app = App.get_running_app()
        history = app.store.attempts
        self.clear_widgets()
        sv, col = scroll_column()
        col.add_widget(Txt("Progress", 30, ACCENT))

        if not history:
            card = Card(fill=SURFACE, spacing=dp(8))
            card.add_widget(Txt("No results yet", 20, INK, bold=True))
            card.add_widget(Txt("Finish a quiz and your score appears here, along with a chart "
                                "that compares each attempt with the ones before it.", 13, MUTED))
            go = PillButton("Take a quiz")
            go.bind(on_release=lambda *_: app.show("home"))
            card.add_widget(go)
            sample = PillButton("Load sample results", "ghost")
            sample.bind(on_release=lambda *_: app.load_sample())
            card.add_widget(sample)
            col.add_widget(card)
            self.add_widget(sv)
            return

        # Filter chips
        chips_sv = ScrollView(size_hint_y=None, height=dp(40), do_scroll_y=False, bar_width=0)
        chips = BoxLayout(size_hint_x=None, spacing=dp(8))
        chips.bind(minimum_width=chips.setter("width"))
        for cid, title in [("all", "All quizzes")] + [(q.id, q.title) for q in QUIZZES]:
            chip = PillButton(title, "primary" if cid == self.filter_id else "ghost",
                              size_hint_x=None, height=dp(36))
            chip.width = dp(24) + len(title) * dp(8.5)
            chip.bind(on_release=lambda _w, cid=cid: self._set_filter(cid))
            chips.add_widget(chip)
        chips_sv.add_widget(chips)
        col.add_widget(chips_sv)

        shown = engine.by_time([a for a in history
                                if self.filter_id == "all" or a.quiz_id == self.filter_id])
        if not shown:
            col.add_widget(Txt("No attempts for this quiz yet. Take it once and the chart will start.",
                               13, MUTED))
            start = PillButton("Start quiz")
            start.bind(on_release=lambda *_: app.start_quiz(self.filter_id))
            col.add_widget(start)
            self.add_widget(sv)
            return

        s, t = engine.summary(shown), engine.trend(shown)
        if t:
            trend_val = delta_row(t[0], 18)
            trend_sub = "Latest vs previous" if t[1] == 1 else f"Last {t[1]} vs the {t[1]} before"
        else:
            trend_val, trend_sub = "—", "Needs 2 attempts"
        col.add_widget(stat_grid([
            stat_tile("Attempts", str(s["n"])),
            stat_tile("Average", f"{s['avg']}%"),
            stat_tile("Best", f"{s['best']}%"),
            stat_tile("Trend", trend_val, trend_sub),
        ], 2))

        last12 = shown[-12:]
        col.add_widget(section("Score per attempt", f"last {len(last12)} shown"))
        col.add_widget(Txt(f"Bars are scores (%). The dashed line is your average, {s['avg']}%. "
                           "Tap a bar for details.", 11, MUTED))
        detail = Txt("", 12, INK, bold=True)
        deltas = engine.delta_map(history)

        def show_detail(i):
            a = last12[i]
            detail.text = (f"Attempt {i + 1}: {escape_markup(get_quiz(a.quiz_id).title)}, "
                           f"{a.correct}/{a.total} ({a.pct}%), {fmt_when(a.when)}")

        chart = BarChart(on_pick=show_detail)
        chart.set_entries(last12)
        show_detail(len(last12) - 1)
        col.add_widget(chart)
        col.add_widget(detail)

        col.add_widget(section("History", "newest first"))
        for a in reversed(shown):
            row = Card(orientation="horizontal", padding=[dp(14), dp(10)], spacing=dp(10))
            left = BoxLayout(orientation="vertical", size_hint_y=None, spacing=dp(2))
            left.bind(minimum_height=left.setter("height"))
            title = escape_markup(get_quiz(a.quiz_id).title) + ("  [i](sample)[/i]" if a.sample else "")
            left.add_widget(Txt(f"[b]{title}[/b]", 14, INK))
            left.add_widget(Txt(fmt_when(a.when), 11, MUTED))
            right = BoxLayout(orientation="vertical", size_hint=(None, None), width=dp(112),
                              spacing=dp(2))
            right.bind(minimum_height=right.setter("height"))
            right.add_widget(Txt(f"[b]{a.correct}/{a.total}[/b]  {a.pct}%", 14, INK, halign="right"))
            holder = BoxLayout(size_hint_y=None, height=dp(22))
            holder.add_widget(Widget())
            holder.add_widget(delta_row(deltas.get(a.id), 12))
            right.add_widget(holder)
            row.add_widget(left)
            row.add_widget(right)
            col.add_widget(row)

        clear = PillButton("Clear history", "ghost")
        clear.bind(on_release=lambda *_: self._confirm_clear())
        col.add_widget(clear)
        self.add_widget(sv)

    def _set_filter(self, cid):
        self.filter_id = cid
        self.refresh()

    def _confirm_clear(self):
        app = App.get_running_app()
        n = len(app.store.attempts)
        box = BoxLayout(orientation="vertical", padding=dp(16), spacing=dp(14))
        box.add_widget(Txt(f"Delete all {n} saved results? This cannot be undone.", 14, INK))
        row = BoxLayout(size_hint_y=None, height=dp(46), spacing=dp(10))
        no = PillButton("Cancel", "ghost")
        yes = PillButton("Yes, delete")
        row.add_widget(no)
        row.add_widget(yes)
        box.add_widget(row)
        pop = Popup(title="", separator_height=0, content=box, size_hint=(.88, None),
                    height=dp(190), auto_dismiss=True, background="",
                    background_color=SURFACE)
        no.bind(on_release=lambda *_: pop.dismiss())

        def do_clear(*_):
            pop.dismiss()
            self.filter_id = "all"
            app.clear_history()
        yes.bind(on_release=do_clear)
        pop.open()


# ------------------------------------------------------------------ planner
class Field(TextInput):
    """Single-line text box with a thin border."""

    def __init__(self, text="", hint="", **kw):
        super().__init__(
            text=text, hint_text=hint, multiline=False, size_hint_y=None, height=dp(44),
            font_size=sp(15), padding=[dp(12), dp(12), dp(12), dp(12)],
            background_normal="", background_active="", background_color=WHITE,
            foreground_color=INK, cursor_color=ACCENT, **kw)
        with self.canvas.after:
            Color(*RULE)
            self._bl = Line(width=1)
        self.bind(pos=self._u, size=self._u)

    def _u(self, *_):
        self._bl.rounded_rectangle = (self.x, self.y, self.width, self.height, dp(6))


class FreeSlot(ButtonBehavior, Label):
    """An empty hour in the day view. Tap to plan something there."""

    def __init__(self, **kw):
        super().__init__(text="Free  \u00b7  tap to plan", font_size=sp(12), color=MUTED,
                         halign="left", valign="middle", size_hint_y=None, height=dp(34), **kw)
        self.bind(size=lambda w, s: setattr(w, "text_size", s))
        with self.canvas.after:
            Color(*RULE)
            self._ln = Line(width=1)
        self.bind(pos=self._u, size=self._u)

    def _u(self, *_):
        self._ln.points = [self.x, self.y, self.right, self.y]


class PlanCard(ButtonBehavior, Card):
    """One planner item; tap it for actions. A red border means it overlaps another item."""

    def __init__(self, item, clash=None, show_day=False, now=None, **kw):
        now = now or datetime.now()
        fill = blend(GOOD, SURFACE, .07) if item.done else SURFACE
        super().__init__(fill=fill, border=BAD if clash else RULE, orientation="horizontal",
                         padding=[dp(14), dp(10)], spacing=dp(10), **kw)
        text = BoxLayout(orientation="vertical", size_hint_y=None, spacing=dp(2))
        text.bind(minimum_height=text.setter("height"))
        text.add_widget(Txt(f"[b]{escape_markup(item.title)}[/b]", 15, INK))
        when = f"{fmt_range(item)}  \u00b7  {fmt_minutes(item.minutes)}"
        if show_day:
            when = f"{rel_day(item.start.date(), now.date())}  {when}"
        text.add_widget(Txt(when, 11, MUTED))
        if show_day and not item.done:
            soon = "Happening now" if item.start <= now else time_until(item.start, now)
            text.add_widget(Txt(soon.capitalize(), 11, ACCENT, bold=True))
        if item.kind == "focus":
            text.add_widget(Txt("Focus session" + ("  \u00b7  done" if item.done else ""),
                                11, GOOD if item.done else ACCENT))
        elif item.done:
            text.add_widget(Txt("Done", 11, GOOD, bold=True))
        if clash:
            text.add_widget(Txt(f"Overlaps with {escape_markup(clash.title)}", 11, BAD, bold=True))
        side = BoxLayout(size_hint=(None, 1), width=dp(24))
        if item.done:
            icon = Icon("check", GOOD, 20)
            icon.pos_hint = {"center_y": .5}
            side.add_widget(icon)
        self.add_widget(text)
        self.add_widget(side)


class DayCard(ButtonBehavior, Card):
    """One day in the week view; tap it to open that day."""

    def __init__(self, day, items, clash, today, **kw):
        is_today = day == today
        super().__init__(border=ACCENT if is_today else RULE, border_width=2 if is_today else 1,
                         padding=[dp(14), dp(10)], spacing=dp(4), **kw)
        head = BoxLayout(size_hint_y=None, height=dp(24))
        head.add_widget(Txt(f"[b]{fmt_day(day)}[/b]" +
                            ("  [color=#7a6249]today[/color]" if is_today else ""), 14, INK))
        head.add_widget(Txt(f"{len(items)} task{'s' if len(items) != 1 else ''}" if items
                            else "Free day", 11, MUTED, halign="right"))
        self.add_widget(head)
        for it in items[:4]:
            color = BAD if it.id in clash else (MUTED if it.done else INK)
            self.add_widget(Txt(f"{fmt_time(it.start)}  {escape_markup(it.title)}", 12, color))
        if len(items) > 4:
            self.add_widget(Txt(f"+ {len(items) - 4} more", 11, MUTED))


class PlannerScreen(Screen_):
    """Time planner: day and week views, hourly time slots, scheduling and clash warnings."""

    SLOT_MINUTES = (15, 30, 45, 60, 90)

    def __init__(self, **kw):
        super().__init__(**kw)
        self.day = datetime.now().date()
        self.view = "day"

    # -- layout
    def refresh(self):
        store = App.get_running_app().planner
        now = datetime.now()
        self.clear_widgets()
        sv, col = scroll_column()
        col.add_widget(Txt("MINDSPACE", 12, INK, bold=True))
        col.add_widget(Txt("Time planner", 46, ACCENT))
        col.add_widget(Txt("Plan your day and week, give every task a time slot and get a "
                           "warning when two things overlap. Focus sessions you start "
                           "appear here automatically.", 13, MUTED))
        self._upcoming(col, store, now)
        self._controls(col)
        if self.view == "week":
            self._week_view(col, store, now)
        else:
            self._day_view(col, store, now)
        self.add_widget(sv)

    def _upcoming(self, col, store, now):
        col.add_widget(section("Upcoming", "next up"))
        items = store.upcoming(now, 3)
        if not items:
            col.add_widget(Txt("Nothing planned yet. Add your first task below.", 12, MUTED))
            return
        for it in items:
            card = PlanCard(it, show_day=True, now=now)
            card.bind(on_release=lambda _w, i=it.id: self._item_popup(i))
            col.add_widget(card)

    def _title(self):
        if self.view == "week":
            ws = week_start(self.day)
            return f"{fmt_day(ws)}  \u2013  {fmt_day(ws + timedelta(days=6))}"
        label = fmt_day(self.day)
        return label + ("  \u00b7  Today" if self.day == datetime.now().date() else "")

    def _controls(self, col):
        col.add_widget(section("Schedule"))
        tog = BoxLayout(size_hint_y=None, height=dp(38), spacing=dp(8))
        for key, label in (("day", "Day"), ("week", "Week")):
            b = PillButton(label, "primary" if self.view == key else "ghost", height=dp(38))
            b.bind(on_release=lambda _w, k=key: self._set_view(k))
            tog.add_widget(b)
        today = PillButton("Today", "ghost", height=dp(38))
        today.bind(on_release=lambda *_: self._go_today())
        tog.add_widget(today)
        col.add_widget(tog)

        nav = BoxLayout(size_hint_y=None, height=dp(40), spacing=dp(8))
        prev = PillButton("\u2039", "ghost", size_hint_x=None, width=dp(48), height=dp(40))
        nxt = PillButton("\u203a", "ghost", size_hint_x=None, width=dp(48), height=dp(40))
        prev.bind(on_release=lambda *_: self._step(-1))
        nxt.bind(on_release=lambda *_: self._step(1))
        label = Txt(self._title(), 15, INK, bold=True, halign="center")
        label.pos_hint = {"center_y": .5}
        nav.add_widget(prev)
        nav.add_widget(label)
        nav.add_widget(nxt)
        col.add_widget(nav)

        add = PillButton("Add task")
        add.bind(on_release=lambda *_: self._add_popup(self.day))
        col.add_widget(add)

    def _day_view(self, col, store, now):
        items = store.items_on(self.day)
        clash = store.clash_map(items)
        col.add_widget(section("Time slots", f"{len(items)} task{'s' if len(items) != 1 else ''}"))
        first = min([DAY_START_HOUR] + [i.start.hour for i in items])
        last = max([DAY_END_HOUR] + [i.start.hour for i in items])
        starts = {}
        covered = {}  # hours that a longer task is still running through
        for it in items:
            starts.setdefault(it.start.hour, []).append(it)
            for hh in range(it.start.hour + 1, 24):
                if combine(self.day, hh, 0) < it.end:
                    covered.setdefault(hh, it)
        is_today = self.day == now.date()
        for h in range(first, last + 1):
            row = BoxLayout(size_hint_y=None, height=dp(34), spacing=dp(10))
            current = is_today and h == now.hour
            label = Txt(f"{h:02d}:00", 12, ACCENT if current else MUTED, bold=current,
                        size_hint_x=None, width=dp(46))
            label.pos_hint = {"top": 1}
            cell = BoxLayout(orientation="vertical", size_hint_y=None, spacing=dp(6))
            cell.bind(minimum_height=cell.setter("height"))
            cell.bind(height=lambda _w, ht, r=row: setattr(r, "height", max(ht, dp(34))))
            if h in starts:
                for it in starts[h]:
                    card = PlanCard(it, clash.get(it.id))
                    card.bind(on_release=lambda _w, i=it.id: self._item_popup(i))
                    cell.add_widget(card)
            elif h in covered:
                cell.add_widget(Txt(f"Busy  \u00b7  {escape_markup(covered[h].title)}", 12, MUTED))
            else:
                free = FreeSlot()
                free.bind(on_release=lambda _w, hh=h: self._add_popup(self.day, hh))
                cell.add_widget(free)
            row.add_widget(label)
            row.add_widget(cell)
            col.add_widget(row)

    def _week_view(self, col, store, now):
        ws = week_start(self.day)
        days = [ws + timedelta(days=k) for k in range(7)]
        total = sum(len(store.items_on(d)) for d in days)
        col.add_widget(section("Week", f"{total} task{'s' if total != 1 else ''}"))
        for d in days:
            items = store.items_on(d)
            card = DayCard(d, items, store.clash_map(items), now.date())
            card.bind(on_release=lambda _w, dd=d: self._open_day(dd))
            col.add_widget(card)

    # -- navigation
    def _set_view(self, view):
        self.view = view
        self.refresh()

    def _go_today(self):
        self.day = datetime.now().date()
        self.refresh()

    def _step(self, n):
        self.day += timedelta(days=7 * n if self.view == "week" else n)
        self.refresh()

    def _open_day(self, day):
        self.day = day
        self.view = "day"
        self.refresh()

    # -- add a task
    def _add_popup(self, day, hour=None):
        store = App.get_running_app().planner
        now = datetime.now()
        if hour is None:
            hour = min(now.hour + 1, 23) if day == now.date() else 9
        st = {"day": day, "minutes": 45, "warned": None}

        box = BoxLayout(orientation="vertical", padding=dp(16), spacing=dp(8))
        box.add_widget(Txt("New task", 18, INK, bold=True))
        title = Field(hint="What do you need to do?")
        box.add_widget(title)

        box.add_widget(Txt("Day", 11, MUTED))
        drow = BoxLayout(size_hint_y=None, height=dp(38), spacing=dp(8))
        dprev = PillButton("\u2039", "ghost", size_hint_x=None, width=dp(44), height=dp(38))
        dnext = PillButton("\u203a", "ghost", size_hint_x=None, width=dp(44), height=dp(38))
        dlab = Txt(fmt_day(day), 14, INK, bold=True, halign="center")
        dlab.pos_hint = {"center_y": .5}
        drow.add_widget(dprev)
        drow.add_widget(dlab)
        drow.add_widget(dnext)
        box.add_widget(drow)

        box.add_widget(Txt("Starts at (HH:MM)", 11, MUTED))
        trow = BoxLayout(size_hint_y=None, height=dp(44), spacing=dp(12))
        start_in = Field(text=f"{hour:02d}:00", hint="HH:MM", size_hint_x=None, width=dp(100))
        ends = Txt("", 12, MUTED)
        ends.pos_hint = {"center_y": .5}
        trow.add_widget(start_in)
        trow.add_widget(ends)
        box.add_widget(trow)

        box.add_widget(Txt("Length in minutes", 11, MUTED))
        lrow = BoxLayout(size_hint_y=None, height=dp(36), spacing=dp(8))
        lbtns = {}
        for m in self.SLOT_MINUTES:
            b = PillButton(str(m), "primary" if m == st["minutes"] else "ghost", height=dp(36))
            b.bind(on_release=lambda _w, m=m: pick(m))
            lbtns[m] = b
            lrow.add_widget(b)
        box.add_widget(lrow)

        msg = Txt("", 12, BAD)
        box.add_widget(msg)
        box.add_widget(Widget())
        brow = BoxLayout(size_hint_y=None, height=dp(46), spacing=dp(10))
        cancel = PillButton("Cancel", "ghost")
        add = PillButton("Add to planner")
        brow.add_widget(cancel)
        brow.add_widget(add)
        box.add_widget(brow)
        pop = Popup(title="", separator_height=0, content=box, size_hint=(.92, None),
                    height=dp(500), auto_dismiss=True, background="", background_color=SURFACE)

        def edited(*_):
            st["warned"] = None
            msg.text = ""
            add.text = "ADD TO PLANNER"
            try:
                h, m = parse_time(start_in.text)
                ends.text = "Ends at " + fmt_time(combine(st["day"], h, m)
                                                  + timedelta(minutes=st["minutes"]))
            except ValueError:
                ends.text = ""

        def pick(mins):
            st["minutes"] = mins
            for k, b in lbtns.items():
                b.set_style("primary" if k == mins else "ghost")
            edited()

        def step(n):
            st["day"] += timedelta(days=n)
            dlab.text = fmt_day(st["day"])
            edited()

        def submit(*_):
            try:
                h, m = parse_time(start_in.text)
                start = combine(st["day"], h, m)
                end = start + timedelta(minutes=st["minutes"])
                name = title.text.strip()
                if not name:
                    raise ValueError("Give the task a name first.")
                clashes = store.conflicts(start, end)
                key = (name, start, st["minutes"])
                if clashes and st["warned"] != key:
                    st["warned"] = key
                    c = clashes[0]
                    msg.text = (f"Conflict: you already have {escape_markup(c.title)} "
                                f"({fmt_range(c)}). Tap again to keep both.")
                    add.text = "ADD ANYWAY"
                    return
                store.add(name, start, st["minutes"])
            except ValueError as err:
                msg.text = str(err)
                return
            pop.dismiss()
            self.day = st["day"]
            self.refresh()

        title.bind(text=edited)
        start_in.bind(text=edited)
        dprev.bind(on_release=lambda *_: step(-1))
        dnext.bind(on_release=lambda *_: step(1))
        cancel.bind(on_release=lambda *_: pop.dismiss())
        add.bind(on_release=submit)
        edited()
        pop.open()

    # -- actions on one item
    def _item_popup(self, item_id):
        app = App.get_running_app()
        item = app.planner.get(item_id)
        if item is None:
            return
        running = bool(app.focus_store.active)
        box = BoxLayout(orientation="vertical", padding=dp(16), spacing=dp(10))
        box.add_widget(Txt(f"[b]{escape_markup(item.title)}[/b]", 18, INK))
        box.add_widget(Txt(f"{rel_day(item.start.date(), datetime.now().date())}  \u00b7  "
                           f"{fmt_range(item)}  \u00b7  {fmt_minutes(item.minutes)}", 12, MUTED))
        pop = Popup(title="", separator_height=0, content=box, size_hint=(.88, None),
                    height=dp(330 if not item.done else 270), auto_dismiss=True,
                    background="", background_color=SURFACE)

        def start_focus(*_):
            pop.dismiss()
            app.start_focus(item.title, max(1, min(240, item.minutes)), plan_id=item.id)
            app.show("focus")

        def toggle(*_):
            pop.dismiss()
            app.planner.toggle_done(item.id)
            self.refresh()

        def delete(*_):
            pop.dismiss()
            app.planner.delete(item.id)
            self.refresh()

        if not item.done:
            go = PillButton("Focus session running" if running else "Start focus now")
            go.disabled = running
            go.bind(on_release=start_focus)
            box.add_widget(go)
        mark = PillButton("Mark as not done" if item.done else "Mark as done", "ghost")
        mark.bind(on_release=toggle)
        rm = PillButton("Delete", "ghost")
        rm.bind(on_release=delete)
        close = PillButton("Close", "ghost")
        close.bind(on_release=lambda *_: pop.dismiss())
        for b in (mark, rm, close):
            box.add_widget(b)
        pop.open()


# ------------------------------------------------------------------ focus
class FocusScreen(Screen_):
    """Focus mode: pick a task and a length, run the timer, review your sessions."""

    PRESETS = (15, 25, 45, 60)
    RANGES = ("Today", "7 days", "All time")

    def __init__(self, **kw):
        super().__init__(**kw)
        self.minutes = 25
        self.range = "Today"
        self.draft = ""      # task text typed but not started yet
        self.notice = ""     # message shown after a session ends
        self.notice_bad = False  # show the message in red (a warning)
        self.task_input = self.msg = self.clock_lbl = self.bar = None
        self._presets = {}
        # Runs for the whole life of the app, so a session also ends
        # (and is saved) while you are looking at another tab.
        Clock.schedule_interval(self._tick, 0.5)

    # -- timer
    def _tick(self, _dt):
        app = App.get_running_app()
        store = getattr(app, "focus_store", None)
        if store is None or not store.active:
            return
        on_screen = self.manager is not None and self.manager.current == "focus"
        remaining = store.remaining()
        if remaining <= 0:
            rec = app.finish_focus(True)
            self.notice_bad = False
            self.notice = (f"Session complete. {fmt_duration(rec.seconds)} on "
                           f"{escape_markup(rec.task)}.")
            if on_screen:
                self.refresh()
            return
        if on_screen and self.clock_lbl is not None:
            self.clock_lbl.text = fmt_clock(remaining)
            self.bar.set_value(min(1.0, store.elapsed() / store.active["planned_sec"]))

    # -- layout
    def refresh(self):
        store = App.get_running_app().focus_store
        self.clear_widgets()
        self.task_input = self.msg = self.clock_lbl = self.bar = None
        sv, col = scroll_column()
        col.add_widget(Txt("MINDSPACE", 12, INK, bold=True))
        col.add_widget(Txt("Focus mode", 46, ACCENT))
        col.add_widget(Txt("Pick a task, start the timer and work without distractions. "
                           "Every session is saved so you can see where your time goes.",
                           13, MUTED))
        if self.notice:
            col.add_widget(Txt(self.notice, 13, BAD if self.notice_bad else GOOD, bold=True))
        if store.active:
            self._running_card(col, store)
        else:
            self._setup_card(col, store)
        self._review(col, store)
        self.add_widget(sv)

    def _setup_card(self, col, store):
        col.add_widget(section("New session"))
        card = Card(spacing=dp(10))
        card.add_widget(Txt("What are you working on?", 12, MUTED))
        self.task_input = TextInput(
            text=self.draft or store.last_task(), hint_text="e.g. Revise chapter 3",
            multiline=False, size_hint_y=None, height=dp(44), font_size=sp(15),
            padding=[dp(12), dp(12), dp(12), dp(12)], background_normal="",
            background_active="", background_color=WHITE, foreground_color=INK,
            cursor_color=ACCENT)
        self.task_input.bind(text=lambda _w, v: setattr(self, "draft", v))
        card.add_widget(self.task_input)

        card.add_widget(Txt("Length", 12, MUTED))
        row = BoxLayout(size_hint_y=None, height=dp(40), spacing=dp(8))
        self._presets = {}
        for m in self.PRESETS:
            b = PillButton(f"{m} min", "primary" if m == self.minutes else "ghost", height=dp(40))
            b.bind(on_release=lambda _w, m=m: self._pick(m))
            self._presets[m] = b
            row.add_widget(b)
        card.add_widget(row)

        card.add_widget(Txt("This session is added to your time planner automatically.",
                            11, MUTED))
        self.msg = Txt("", 12, BAD)
        card.add_widget(self.msg)
        go = PillButton("Start focus")
        go.bind(on_release=lambda *_: self._start())
        card.add_widget(go)
        col.add_widget(card)

    def _running_card(self, col, store):
        act = store.active
        col.add_widget(section("In progress", f"{act['planned_sec'] // 60} min session"))
        card = Card(spacing=dp(10), padding=dp(20))
        card.add_widget(Txt(escape_markup(act["task"]), 16, MUTED, halign="center"))
        self.clock_lbl = Txt(fmt_clock(store.remaining()), 64, INK, bold=True, halign="center")
        card.add_widget(self.clock_lbl)
        self.bar = StepBar()
        self.bar.set_value(min(1.0, store.elapsed() / act["planned_sec"]))
        card.add_widget(self.bar)
        card.add_widget(Txt("You can switch tabs. The timer keeps running.", 11, MUTED,
                            halign="center"))
        stop = PillButton("Stop session", "ghost")
        stop.bind(on_release=lambda *_: self._stop())
        card.add_widget(stop)
        col.add_widget(card)

    def _review(self, col, store):
        col.add_widget(section("Your focus time"))
        tabs = BoxLayout(size_hint_y=None, height=dp(38), spacing=dp(8))
        for name in self.RANGES:
            b = PillButton(name, "primary" if name == self.range else "ghost", height=dp(38))
            b.bind(on_release=lambda _w, n=name: self._set_range(n))
            tabs.add_widget(b)
        col.add_widget(tabs)

        shown = store.records_since(self.range)
        if not shown:
            col.add_widget(Txt("No sessions in this period yet.", 12, MUTED))
            return
        st = focus_stats(shown)
        col.add_widget(stat_grid([
            stat_tile("Sessions", str(st["n"]), f"{st['completed']} completed"),
            stat_tile("Total focus", fmt_duration(st["total"])),
            stat_tile("Average", fmt_duration(st["avg"])),
            stat_tile("Longest", fmt_duration(st["longest"])),
        ], 2))

        tasks = focus_tasks(shown)
        col.add_widget(section("Time per task", f"{len(tasks)} task{'s' if len(tasks) != 1 else ''}"))
        top = tasks[0][2] or 1
        for name, count, secs in tasks:
            box = BoxLayout(orientation="vertical", size_hint_y=None, spacing=dp(4))
            box.bind(minimum_height=box.setter("height"))
            row = BoxLayout(size_hint_y=None, height=dp(24), spacing=dp(8))
            left = Txt(f"{escape_markup(name)}  [color=#6f6459]{count}x[/color]", 14, INK)
            right = Txt(f"[b]{fmt_duration(secs)}[/b]", 14, INK, halign="right",
                        size_hint_x=None, width=dp(86))
            left.bind(height=lambda _w, h, row=row: setattr(row, "height", max(h, dp(24))))
            row.add_widget(left)
            row.add_widget(right)
            bar = StepBar()
            bar.set_value(secs / top)
            box.add_widget(row)
            box.add_widget(bar)
            col.add_widget(box)

        col.add_widget(section("Recent sessions", "newest first"))
        for r in reversed(shown[-10:]):
            card = Card(orientation="horizontal", padding=[dp(14), dp(10)], spacing=dp(10))
            left = BoxLayout(orientation="vertical", size_hint_y=None, spacing=dp(2))
            left.bind(minimum_height=left.setter("height"))
            left.add_widget(Txt(f"[b]{escape_markup(r.task)}[/b]", 14, INK))
            left.add_widget(Txt(fmt_when(r.start), 11, MUTED))
            right = BoxLayout(orientation="vertical", size_hint=(None, None), width=dp(110),
                              spacing=dp(2))
            right.bind(minimum_height=right.setter("height"))
            right.add_widget(Txt(f"[b]{fmt_duration(r.seconds)}[/b]", 14, INK, halign="right"))
            right.add_widget(Txt("completed" if r.completed else "stopped early", 11,
                                 GOOD if r.completed else MUTED, halign="right"))
            card.add_widget(left)
            card.add_widget(right)
            col.add_widget(card)

        clear = PillButton("Clear focus history", "ghost")
        clear.bind(on_release=lambda *_: self._confirm_clear())
        col.add_widget(clear)

    # -- actions
    def _pick(self, minutes):
        self.minutes = minutes
        for m, b in self._presets.items():
            b.set_style("primary" if m == minutes else "ghost")

    def _start(self):
        app = App.get_running_app()
        try:
            clashes = app.start_focus(self.task_input.text, self.minutes)
        except ValueError as err:
            self.msg.text = str(err)
            return
        self.draft = ""
        self.notice, self.notice_bad = "", False
        if clashes:
            c = clashes[0]
            self.notice = (f"Heads up: this overlaps with {escape_markup(c.title)} "
                           f"({fmt_range(c)}) in your planner.")
            self.notice_bad = True
        self.refresh()

    def _stop(self):
        rec = App.get_running_app().finish_focus(False)
        self.notice_bad = False
        if rec:
            self.notice = (f"Stopped. Logged {fmt_duration(rec.seconds)} on "
                           f"{escape_markup(rec.task)}.")
        self.refresh()

    def _set_range(self, name):
        self.range = name
        self.refresh()

    def _confirm_clear(self):
        store = App.get_running_app().focus_store
        box = BoxLayout(orientation="vertical", padding=dp(16), spacing=dp(14))
        box.add_widget(Txt(f"Delete all {len(store.records)} saved focus sessions? "
                           "This cannot be undone.", 14, INK))
        row = BoxLayout(size_hint_y=None, height=dp(46), spacing=dp(10))
        no = PillButton("Cancel", "ghost")
        yes = PillButton("Yes, delete")
        row.add_widget(no)
        row.add_widget(yes)
        box.add_widget(row)
        pop = Popup(title="", separator_height=0, content=box, size_hint=(.88, None),
                    height=dp(190), auto_dismiss=True, background="",
                    background_color=SURFACE)
        no.bind(on_release=lambda *_: pop.dismiss())

        def do_clear(*_):
            pop.dismiss()
            store.clear_records()
            self.notice = ""
            self.refresh()
        yes.bind(on_release=do_clear)
        pop.open()


# -------------------------------------------------------------------- app
class NavTab(ButtonBehavior, Label):
    def __init__(self, text, **kw):
        super().__init__(text=text.upper(), font_size=sp(11), bold=True, color=MUTED, **kw)
        with self.canvas.after:
            self._ic = Color(*CLEAR)
            self._ir = Rectangle()
        self.bind(pos=self._u, size=self._u)

    def set_active(self, on):
        self.color = INK if on else MUTED
        self._ic.rgba = ACCENT if on else CLEAR

    def _u(self, *_):
        self._ir.pos = (self.x + dp(24), self.y)
        self._ir.size = (self.width - dp(48), dp(3))


class MindspaceQuizApp(App):
    title = "MINDSPACE"

    def build(self):
        Window.clearcolor = BG
        self.store = HistoryStore(os.path.join(self.user_data_dir, "history.json"))
        self.focus_store = FocusStore(os.path.join(self.user_data_dir, "focus.json"))
        self.planner = PlannerStore(os.path.join(self.user_data_dir, "planner.json"))
        self.run = None
        self.result = None

        root = BoxLayout(orientation="vertical")
        self.sm = ScreenManager(transition=NoTransition())
        for name, cls in (("welcome", WelcomeScreen), ("planner", PlannerScreen),
                          ("home", HomeScreen), ("quiz", QuizScreen),
                          ("results", ResultsScreen), ("focus", FocusScreen),
                          ("progress", ProgressScreen)):
            self.sm.add_widget(cls(name=name))
        root.add_widget(self.sm)

        self.nav = BoxLayout(size_hint_y=None, height=dp(52))
        with self.nav.canvas.before:
            Color(*SURFACE)
            self._nav_bg = Rectangle()
            Color(*RULE)
            self._nav_line = Rectangle()
        self.nav.bind(pos=self._nav_u, size=self._nav_u)
        self.tab_menu = NavTab("Menu")
        self.tab_plan = NavTab("Planner")
        self.tab_focus = NavTab("Focus")
        self.tab_home = NavTab("Quizzes")
        self.tab_prog = NavTab("Progress")
        self.tab_menu.bind(on_release=lambda *_: self.show("welcome"))
        self.tab_plan.bind(on_release=lambda *_: self.show("planner"))
        self.tab_focus.bind(on_release=lambda *_: self.show("focus"))
        self.tab_home.bind(on_release=lambda *_: self.show("home"))
        self.tab_prog.bind(on_release=lambda *_: self.show("progress"))
        self.nav.add_widget(self.tab_menu)
        self.nav.add_widget(self.tab_plan)
        self.nav.add_widget(self.tab_focus)
        self.nav.add_widget(self.tab_home)
        self.nav.add_widget(self.tab_prog)
        root.add_widget(self.nav)

        Window.bind(on_keyboard=self._on_key)
        self.show("welcome")  # the app opens on the front page
        return root

    def _nav_u(self, *_):
        self._nav_bg.pos, self._nav_bg.size = self.nav.pos, self.nav.size
        self._nav_line.pos = (self.nav.x, self.nav.top - 1)
        self._nav_line.size = (self.nav.width, 1)

    # -- navigation
    def show(self, name):
        if name != "results":
            self.result = None
        if name != "quiz":
            self.run = None
        self.sm.current = name
        screen = self.sm.get_screen(name)
        screen.refresh()
        hide_nav = name in ("quiz", "welcome")  # full-screen pages
        self.nav.height = 0 if hide_nav else dp(52)
        self.nav.opacity = 0 if hide_nav else 1
        self.nav.disabled = hide_nav
        self.tab_menu.set_active(False)
        self.tab_plan.set_active(name == "planner")
        self.tab_home.set_active(name in ("home", "results"))
        self.tab_focus.set_active(name == "focus")
        self.tab_prog.set_active(name == "progress")

    def _on_key(self, _window, key, *_):
        if key == 27:  # Android back button or Escape
            current = self.sm.current
            if current == "welcome":
                return False  # on the front page: let the app close
            self.show("home" if current in ("quiz", "results") else "welcome")
            return True
        return False

    # -- focus mode <-> time planner
    def start_focus(self, task, minutes, plan_id=None):
        """Start a focus session and add it to the planner.

        With plan_id, a task from the planner is used instead of a new item.
        Returns the planner items that overlap the session (may be empty).
        """
        if self.focus_store.active:
            self.finish_focus(False)
        now = datetime.now()
        self.focus_store.start(task, minutes)  # raises ValueError if the input is bad
        task = self.focus_store.active["task"]
        clashes = self.planner.conflicts(now, now + timedelta(minutes=minutes),
                                         exclude_id=plan_id)
        item = self.planner.start_focus_item(task, minutes, plan_id, now)
        self.focus_store.set_plan_id(item.id)
        return clashes

    def finish_focus(self, completed):
        """End the running session and update its planner item with the real times."""
        act = self.focus_store.active
        plan_id = act.get("plan_id") if act else None
        rec = self.focus_store.finish(completed)
        if rec:
            end = rec.start + timedelta(seconds=rec.seconds)
            self.planner.finish_focus(plan_id, rec.task, rec.start, end, completed)
        return rec

    # -- quiz flow
    def start_quiz(self, quiz_id):
        self.run = QuizRun(get_quiz(quiz_id))
        self.result = None
        self.sm.current = "quiz"
        self.show("quiz")

    def leave_quiz(self):
        self.show("home")

    def next_question(self):
        run = self.run
        if run is None:
            return
        if not run.advance():
            self.sm.get_screen("quiz").refresh()
            return
        attempt = run.to_attempt()
        prev, best = engine.compare_with_previous(self.store.attempts, attempt)
        self.store.add(attempt)
        self.result = {"attempt": attempt, "prev": prev, "best": best,
                       "log": run.log, "quiz": run.quiz}
        self.show("results")

    # -- history actions
    def load_sample(self):
        self.store.replace_all(engine.sample_history())
        self.sm.get_screen("progress").refresh()

    def clear_history(self):
        self.store.clear()
        self.sm.get_screen("progress").refresh()


if __name__ == "__main__":
    MindspaceQuizApp().run()