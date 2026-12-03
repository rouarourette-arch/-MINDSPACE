"""MINDSPACE Mini-Quiz: a mobile quiz app built with Kivy.

Run on a computer:   python main.py
Build for Android:   buildozer android debug   (see README.md)
"""
import os

from kivy.config import Config
from kivy.utils import platform

# On a computer, open a phone-shaped window so the layout can be checked.
if platform not in ("android", "ios"):
    Config.set("graphics", "width", "400")
    Config.set("graphics", "height", "780")
    Config.set("graphics", "resizable", "1")

from kivy.app import App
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
from kivy.uix.widget import Widget
from kivy.utils import escape_markup, get_color_from_hex

import engine
from engine import QuizRun
from quiz_data import QUIZZES, get_quiz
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
    """Small line icons drawn with canvas lines: check, cross, up, down, flat."""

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


# -------------------------------------------------------------------- app
class NavTab(ButtonBehavior, Label):
    def __init__(self, text, **kw):
        super().__init__(text=text.upper(), font_size=sp(12), bold=True, color=MUTED, **kw)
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
    title = "MINDSPACE Mini Quiz"

    def build(self):
        Window.clearcolor = BG
        self.store = HistoryStore(os.path.join(self.user_data_dir, "history.json"))
        self.run = None
        self.result = None

        root = BoxLayout(orientation="vertical")
        self.sm = ScreenManager(transition=NoTransition())
        for name, cls in (("home", HomeScreen), ("quiz", QuizScreen),
                          ("results", ResultsScreen), ("progress", ProgressScreen)):
            self.sm.add_widget(cls(name=name))
        root.add_widget(self.sm)

        self.nav = BoxLayout(size_hint_y=None, height=dp(52))
        with self.nav.canvas.before:
            Color(*SURFACE)
            self._nav_bg = Rectangle()
            Color(*RULE)
            self._nav_line = Rectangle()
        self.nav.bind(pos=self._nav_u, size=self._nav_u)
        self.tab_home = NavTab("Quizzes")
        self.tab_prog = NavTab("Progress")
        self.tab_home.bind(on_release=lambda *_: self.show("home"))
        self.tab_prog.bind(on_release=lambda *_: self.show("progress"))
        self.nav.add_widget(self.tab_home)
        self.nav.add_widget(self.tab_prog)
        root.add_widget(self.nav)

        Window.bind(on_keyboard=self._on_key)
        self.show("home")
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
        in_quiz = name == "quiz"
        self.nav.height = 0 if in_quiz else dp(52)
        self.nav.opacity = 0 if in_quiz else 1
        self.nav.disabled = in_quiz
        self.tab_home.set_active(name in ("home", "results"))
        self.tab_prog.set_active(name == "progress")

    def _on_key(self, _window, key, *_):
        if key == 27:  # Android back button or Escape
            if self.sm.current != "home":
                self.show("home")
                return True
        return False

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
