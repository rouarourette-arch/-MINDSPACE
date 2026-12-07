import customtkinter as ctk

from frontend.components.page import Page
from frontend.components.ui_components import (
    COLORS, Badge, Card, PageHeader, PrimaryButton, SecondaryButton, font,
)
from frontend.modules.quiz.quiz_data import QUIZZES
class QuizPage(Page):
    def refresh(self):
        for widget in self.winfo_children():
            widget.destroy()

        if self.app.quiz_result is not None:
            self.render_results()
            return
        if self.app.run is not None:
            self.render_question()
            return
        self.header("Quizzes", "Choose a topic and build your knowledge.")

        grid = ctk.CTkFrame(self, fg_color="transparent")
        grid.grid(row=1, column=0, sticky="ew", padx=32)
        grid.grid_columnconfigure((0, 1), weight=1)
        for index, quiz in enumerate(QUIZZES):
            card = Card(grid)
            card.grid(row=index // 2, column=index % 2,
                      sticky="nsew", padx=7, pady=7)
            ctk.CTkLabel(
                card, text=quiz.title, text_color=COLORS["ink"],
                font=font(17, "bold"),
            ).pack(anchor="w", padx=18, pady=(18, 4))
            ctk.CTkLabel(
                card, text=quiz.desc, text_color=COLORS["muted"],
                font=font(12), wraplength=420,
            ).pack(anchor="w", padx=18)
            meta = ctk.CTkFrame(card, fg_color="transparent")
            meta.pack(fill="x", padx=18, pady=(12, 16))
            Badge(meta, f"{len(quiz.questions)} questions", "muted").pack(
                side="left",
            )
            Badge(meta, f"{quiz.minutes} min", "accent").pack(
                side="left", padx=6,
            )
            PrimaryButton(
                card, "Start quiz",
                lambda q=quiz.id: self.app.start_quiz(q),
            ).pack(anchor="e", padx=18, pady=(0, 18))

    def render_question(self):
        run = self.app.run
        def submit_answer(index):
            if run.validated or run.finished:
                return
            run.select(index)
            if run.selected is None:
                return
            run.validate()
            self.refresh()

        self.header(
            run.quiz.title,
            f"Question {run.index + 1} of {run.total}",
        )
        progress = ctk.CTkProgressBar(
            self, height=8, corner_radius=4,
            fg_color=COLORS["rule"], progress_color=COLORS["accent"],
        )
        progress.grid(row=1, column=0, sticky="ew", padx=32, pady=(0, 16))
        progress.set((run.index + 1) / run.total)

        card = Card(self)
        card.grid(row=2, column=0, sticky="ew", padx=32, pady=(0, 32))
        ctk.CTkLabel(
            card,
            text=f"{run.index + 1:02d}",
            text_color=COLORS["accent_soft"],
            fg_color=COLORS["accent"],
            corner_radius=18, width=38, height=38,
            font=font(12, "bold"),
        ).pack(anchor="w", padx=24, pady=(24, 10))
        ctk.CTkLabel(
            card, text=run.question.text, text_color=COLORS["ink"],
            font=font(21, "bold"), wraplength=760,
        ).pack(anchor="w", padx=24, pady=(0, 18))

        for index, choice in enumerate(run.question.choices):
            selected = run.selected == index
            button = ctk.CTkButton(
                card, text=choice.text, anchor="w", height=52,
                fg_color=COLORS["accent_soft"] if selected
                else COLORS["surface"],
                hover_color=COLORS["accent_soft"] if selected
                else COLORS["surface_alt"],
                text_color=COLORS["accent"] if selected
                else COLORS["ink"],
                border_width=2 if selected else 1,
                border_color=COLORS["accent"] if selected
                else COLORS["rule"],
                corner_radius=10, font=font(14),
                state="disabled" if run.validated else "normal",
                command=lambda i=index: submit_answer(i),
            )
            button.pack(fill="x", padx=24, pady=5)
            if run.validated:
                if choice.correct:
                    button.configure(
                        fg_color=COLORS["good_soft"],
                        border_color=COLORS["good"],
                        text_color=COLORS["good"],
                    )
                elif selected:
                    button.configure(
                        fg_color=COLORS["bad_soft"],
                        border_color=COLORS["bad"],
                        text_color=COLORS["bad"],
                    )

        if run.validated:
            picked_correct = run.selected is not None and run.question.choices[
                run.selected
            ].correct
            feedback = ctk.CTkFrame(
                card,
                fg_color=COLORS["good_soft"] if picked_correct
                else COLORS["bad_soft"],
                corner_radius=10,
            )
            feedback.pack(fill="x", padx=24, pady=(12, 4))
            ctk.CTkLabel(
                feedback,
                text=("Correct" if picked_correct
                      else f"Answer: {run.question.right_text}"),
                text_color=COLORS["good"] if picked_correct
                else COLORS["bad"],
                font=font(13, "bold"),
            ).pack(anchor="w", padx=14, pady=(10, 2))
            ctk.CTkLabel(
                feedback, text=run.question.why,
                text_color=COLORS["muted"], font=font(12),
                wraplength=720,
            ).pack(anchor="w", padx=14, pady=(0, 10))

        def advance_quiz():
            if run.validated and not run.finished:
                self.app.next_question()

        actions = ctk.CTkFrame(card, fg_color="transparent")
        actions.pack(fill="x", padx=24, pady=(12, 22))
        if run.validated:
            PrimaryButton(
                actions,
                "View results" if run.is_last else "Next question",
                advance_quiz,
            ).pack(side="right")

    def render_results(self):
        result = self.app.quiz_result
        attempt = result["attempt"]
        quiz = result["quiz"]
        self.header("Quiz complete", quiz.title)

        overview = Card(self)
        overview.grid(row=1, column=0, sticky="ew", padx=32, pady=(0, 12))
        overview.grid_columnconfigure((0, 1), weight=1)
        score_card = ctk.CTkFrame(
            overview, fg_color=COLORS["accent_soft"], corner_radius=12,
        )
        score_card.grid(row=0, column=0, sticky="nsew", padx=16, pady=16)
        ctk.CTkLabel(
            score_card, text=f"{attempt.pct}%",
            text_color=COLORS["accent"], font=font(42, "bold"),
        ).pack(pady=(18, 2))
        ctk.CTkLabel(
            score_card, text="Final score", text_color=COLORS["muted"],
            font=font(12, "bold"),
        ).pack(pady=(0, 18))
        stats = ctk.CTkFrame(overview, fg_color="transparent")
        stats.grid(row=0, column=1, sticky="nsew", padx=16, pady=16)
        stats.grid_columnconfigure((0, 1), weight=1)
        for index, (label, value, tone) in enumerate((
            ("Correct", str(attempt.correct), "good"),
            ("Incorrect", str(attempt.total - attempt.correct), "bad"),
        )):
            box = ctk.CTkFrame(
                stats, fg_color=COLORS["surface_alt"], corner_radius=10,
            )
            box.grid(row=0, column=index, sticky="nsew", padx=6)
            ctk.CTkLabel(
                box, text=value,
                text_color=COLORS["good"] if tone == "good"
                else COLORS["bad"],
                font=font(24, "bold"),
            ).pack(padx=12, pady=(14, 2))
            ctk.CTkLabel(
                box, text=label.upper(), text_color=COLORS["muted"],
                font=font(10, "bold"),
            ).pack(padx=12, pady=(0, 14))

        review = Card(self)
        review.grid(row=2, column=0, sticky="ew", padx=32, pady=(0, 12))
        ctk.CTkLabel(
            review, text="Answer review", text_color=COLORS["ink"],
            font=font(16, "bold"),
        ).pack(anchor="w", padx=18, pady=(16, 8))
        for entry in result["log"]:
            row = ctk.CTkFrame(review, fg_color="transparent")
            row.pack(fill="x", padx=18, pady=4)
            ctk.CTkLabel(
                row, text="✓" if entry.ok else "×",
                text_color=COLORS["good"] if entry.ok else COLORS["bad"],
                font=font(14, "bold"), width=24,
            ).pack(side="left")
            ctk.CTkLabel(
                row, text=entry.question, text_color=COLORS["ink"],
                font=font(12), wraplength=650,
            ).pack(side="left", fill="x", expand=True)

        actions = ctk.CTkFrame(self, fg_color="transparent")
        actions.grid(row=3, column=0, sticky="e", padx=32, pady=(0, 32))
        SecondaryButton(
            actions, "Quiz selection",
            lambda: (setattr(self.app, "quiz_result", None), self.app.show("quiz")),
        ).pack(side="left", padx=6)
        PrimaryButton(
            actions, "Retry quiz",
            lambda: (
                setattr(self.app, "quiz_result", None),
                self.app.start_quiz(quiz.id),
            ),
        ).pack(side="left", padx=6)
