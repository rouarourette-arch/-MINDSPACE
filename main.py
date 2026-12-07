"""MINDSPACE - CustomTkinter desktop application entry point."""

import os
import time
from datetime import datetime, timedelta
from tkinter import messagebox

import customtkinter as ctk

from backend.services.database_service import DatabaseError, DatabaseService
from frontend.components.ui_components import COLORS, font
from frontend.modules.dashboard.dashboard_page import DashboardPage
from frontend.modules.dashboard.welcome_page import WelcomePage
from frontend.modules.focus.focus_mode import FocusStore
from frontend.modules.focus.focus_page import FocusPage
from frontend.modules.planner.planner import PlannerStore
from frontend.modules.planner.planner_page import PlannerPage
from frontend.modules.quiz import engine
from frontend.modules.quiz.engine import QuizRun
from frontend.modules.quiz.quiz_data import get_quiz
from frontend.modules.quiz.progress_page import QuizProgressPage
from frontend.modules.quiz.quiz_page import QuizPage
from frontend.modules.quiz.storage import HistoryStore
from frontend.modules.tasks.tasks_page import TasksPage


ctk.set_appearance_mode("light")


class MindspaceApp(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title("MINDSPACE")
        self.geometry("1180x780")
        self.minsize(980, 680)
        self.configure(fg_color=COLORS["bg"])

        data_dir = os.path.join(os.path.expanduser("~"), ".mindspace")
        os.makedirs(data_dir, exist_ok=True)
        self.store = HistoryStore(os.path.join(data_dir, "history.json"))
        self.focus_store = FocusStore(os.path.join(data_dir, "focus.json"))
        self.planner = PlannerStore(os.path.join(data_dir, "planner.json"))
        self.db = DatabaseService()
        self.run = None
        self.quiz_result = None
        self.focus_paused = False
        self.focus_paused_remaining = 0

        self.grid_columnconfigure(0, weight=0)
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)

        self.sidebar = ctk.CTkFrame(
            self, width=220, corner_radius=0, fg_color=COLORS["surface"],
        )
        self.sidebar.grid(row=0, column=0, sticky="nsew")
        self.sidebar.grid_propagate(False)

        brand = ctk.CTkFrame(self.sidebar, fg_color="transparent")
        brand.pack(fill="x", padx=22, pady=(24, 28))
        ctk.CTkFrame(
            brand, width=36, height=36, corner_radius=18,
            fg_color=COLORS["accent_soft"],
        ).pack(side="left")
        ctk.CTkLabel(
            brand, text="M", text_color=COLORS["accent"],
            font=font(16, "bold"),
        ).place(in_=brand, x=12, y=8)
        ctk.CTkLabel(
            brand, text="MINDSPACE", text_color=COLORS["ink"],
            font=font(15, "bold"),
        ).pack(side="left", padx=10)

        self.nav_buttons = {}
        nav = (
            ("welcome", "⌂", "Overview"),
            ("tasks", "✓", "Tasks"),
            ("planner", "▦", "Planner"),
            ("focus", "◷", "Focus"),
            ("quiz", "◫", "Quizzes"),
            ("dashboard", "▥", "Dashboard"),
            ("progress", "↗", "Quiz progress"),
        )
        for name, icon, label in nav:
            button = ctk.CTkButton(
                self.sidebar, text=f"  {icon}   {label}", anchor="w",
                fg_color="transparent", hover_color=COLORS["surface_alt"],
                text_color=COLORS["muted"], height=46, corner_radius=10,
                font=font(13, "bold"),
                command=lambda n=name: self.show(n),
            )
            button.pack(fill="x", padx=12, pady=2)
            self.nav_buttons[name] = button

        profile = ctk.CTkFrame(
            self.sidebar, fg_color=COLORS["surface_alt"],
            corner_radius=12,
        )
        profile.pack(side="bottom", fill="x", padx=14, pady=16)
        ctk.CTkLabel(
            profile, text="MS", text_color=COLORS["white"],
            fg_color=COLORS["accent"], corner_radius=16,
            width=32, height=32, font=font(11, "bold"),
        ).pack(side="left", padx=10, pady=10)
        ctk.CTkLabel(
            profile, text="My workspace", text_color=COLORS["ink"],
            font=font(12, "bold"),
        ).pack(side="left", pady=10)

        self.content = ctk.CTkFrame(
            self, fg_color=COLORS["bg"], corner_radius=0,
        )
        self.content.grid(row=0, column=1, sticky="nsew")
        self.content.grid_rowconfigure(0, weight=1)
        self.content.grid_columnconfigure(0, weight=1)

        self.page_types = {
            "welcome": WelcomePage,
            "tasks": TasksPage,
            "planner": PlannerPage,
            "focus": FocusPage,
            "quiz": QuizPage,
            "dashboard": DashboardPage,
            "progress": QuizProgressPage,
        }
        self.current_page = None
        self.show("welcome")

    def show(self, name):
        if self.current_page is not None:
            self.current_page.destroy()
        for key, button in self.nav_buttons.items():
            if key == name:
                button.configure(
                    fg_color=COLORS["accent_soft"],
                    text_color=COLORS["accent"],
                )
            else:
                button.configure(
                    fg_color="transparent",
                    text_color=COLORS["muted"],
                )
        self.current_page = self.page_types[name](self.content, self)
        self.current_page.grid(row=0, column=0, sticky="nsew")
        self.current_page.refresh()

    def start_focus(self, task, minutes, plan_id=None):
        if self.focus_store.active:
            self.finish_focus(False)
        now = datetime.now()
        self.focus_store.start(task, minutes)
        task_name = self.focus_store.active["task"]
        clashes = self.planner.conflicts(
            now, now + timedelta(minutes=minutes), exclude_id=plan_id,
        )
        item = self.planner.start_focus_item(
            task_name, minutes, plan_id, now,
        )
        self.focus_store.set_plan_id(item.id)
        self.focus_paused = False
        self.focus_paused_remaining = 0
        return clashes

    def pause_focus(self):
        if self.focus_store.active and not self.focus_paused:
            self.focus_paused_remaining = max(
                0, self.focus_store.remaining(),
            )
            self.focus_paused = True

    def resume_focus(self):
        active = self.focus_store.active
        if active and self.focus_paused:
            active["start_ts"] = (
                time.time()
                - (active["planned_sec"] - self.focus_paused_remaining)
            )
            self.focus_store._save()
            self.focus_paused = False

    def reset_focus(self):
        active = self.focus_store.active
        if active:
            self.focus_store.active = None
            self.focus_store._save()
            self.focus_paused = False
            self.focus_paused_remaining = 0

    def finish_focus(self, completed):
        active = self.focus_store.active
        plan_id = active.get("plan_id") if active else None
        record = self.focus_store.finish(completed)
        if record:
            end = record.start + timedelta(seconds=record.seconds)
            self.planner.finish_focus(
                plan_id, record.task, record.start, end, completed,
            )
            try:
                self.db.record_focus_session(
                    record.start, end, max(0, record.seconds // 60),
                    completed, record.task,
                    f"focus-{record.id}-{record.start.isoformat(timespec='seconds')}",
                )
            except (DatabaseError, ValueError) as exc:
                messagebox.showerror("Database error", str(exc))
        self.focus_paused = False
        self.focus_paused_remaining = 0
        return record

    def start_quiz(self, quiz_id):
        self.run = QuizRun(get_quiz(quiz_id))
        self.quiz_result = None
        self.show("quiz")

    def next_question(self):
        if self.run is None:
            return
        if getattr(self.run, "finished", False):
            return
        if not self.run.advance():
            self.show("quiz")
            return
        attempt = self.run.to_attempt()
        previous, best = engine.compare_with_previous(
            self.store.attempts, attempt,
        )
        self.store.add(attempt)
        try:
            self.db.record_quiz_result(
                self.run.quiz.title, attempt.correct, attempt.total,
                attempt.when, attempt.id,
            )
        except (DatabaseError, ValueError) as exc:
            messagebox.showerror("Database error", str(exc))
        self.quiz_result = {
            "attempt": attempt,
            "quiz": self.run.quiz,
            "log": self.run.log,
            "previous": previous,
            "best": best,
        }
        self.run = None
        self.show("quiz")

if __name__ == "__main__":
    MindspaceApp().mainloop()
