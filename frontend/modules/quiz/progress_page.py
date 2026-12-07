import customtkinter as ctk

from frontend.components.page import Page
from frontend.components.ui_components import (
    COLORS, Card, ConfirmDialog, font,
)
from frontend.modules.quiz import engine
from frontend.modules.quiz.quiz_data import get_quiz
class QuizProgressPage(Page):
    def refresh(self):
        for widget in self.winfo_children():
            widget.destroy()
        self.header("Quiz progress", "A clear view of every completed attempt.")
        summary = engine.summary(self.app.store.attempts)
        cards = ctk.CTkFrame(self, fg_color="transparent")
        cards.grid(row=1, column=0, sticky="ew", padx=32)
        cards.grid_columnconfigure((0, 1, 2), weight=1)
        metrics = (
            ("Attempts", str(summary["n"]) if summary else "0"),
            ("Average", f"{summary['avg']}%" if summary else "—"),
            ("Best", f"{summary['best']}%" if summary else "—"),
        )
        for index, (label, value) in enumerate(metrics):
            card = Card(cards)
            card.grid(row=0, column=index, sticky="nsew", padx=6)
            ctk.CTkLabel(
                card, text=label.upper(), text_color=COLORS["muted"],
                font=font(10, "bold"),
            ).pack(anchor="w", padx=16, pady=(14, 2))
            ctk.CTkLabel(
                card, text=value, text_color=COLORS["ink"],
                font=font(24, "bold"),
            ).pack(anchor="w", padx=16, pady=(0, 14))

        history = Card(self)
        history.grid(row=2, column=0, sticky="ew", padx=32, pady=18)
        ctk.CTkLabel(
            history, text="Recent attempts", text_color=COLORS["ink"],
            font=font(16, "bold"),
        ).pack(anchor="w", padx=16, pady=(16, 8))
        shown = engine.by_time(self.app.store.attempts)
        if not shown:
            ctk.CTkLabel(
                history, text="Complete a quiz to start tracking progress.",
                text_color=COLORS["muted"],
            ).pack(anchor="w", padx=16, pady=(4, 18))
        for attempt in reversed(shown[-12:]):
            row = ctk.CTkFrame(
                history, fg_color=COLORS["surface_alt"], corner_radius=8,
            )
            row.pack(fill="x", padx=16, pady=4)
            ctk.CTkLabel(
                row, text=get_quiz(attempt.quiz_id).title,
                text_color=COLORS["ink"], font=font(12, "bold"),
            ).pack(side="left", padx=12, pady=10)
            ctk.CTkLabel(
                row,
                text=f"{attempt.correct}/{attempt.total} · {attempt.pct}% · "
                     f"{attempt.when.strftime('%d %b %Y')}",
                text_color=COLORS["muted"],
            ).pack(side="right", padx=12, pady=10)

        actions = ctk.CTkFrame(self, fg_color="transparent")
        actions.grid(row=3, column=0, sticky="e", padx=32, pady=(0, 32))
        def clear_history():
            confirm = ConfirmDialog(
                self, "Clear history",
                "Clear all saved quiz results?",
            )
            self.wait_window(confirm)
            if confirm.result:
                self.app.store.clear()
                self.refresh()
        ctk.CTkButton(
            actions, text="Clear history", command=clear_history,
            fg_color="transparent", text_color=COLORS["bad"],
            border_width=1, border_color=COLORS["bad"],
        ).pack()
