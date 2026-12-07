import customtkinter as ctk

from frontend.components.page import Page
from frontend.components.ui_components import COLORS, Card, font
class WelcomePage(Page):
    def refresh(self):
        self.header("Good morning", "Plan, focus and learn with one calm workspace.")
        hero = Card(self)
        hero.grid(row=1, column=0, sticky="ew", padx=32, pady=(0, 18))
        ctk.CTkLabel(
            hero, text="Your workspace", text_color=COLORS["muted"],
            font=font(12, "bold"),
        ).pack(anchor="w", padx=22, pady=(20, 4))
        ctk.CTkLabel(
            hero, text="Build momentum, one block at a time.",
            text_color=COLORS["ink"], font=font(24, "bold"),
        ).pack(anchor="w", padx=22)
        ctk.CTkLabel(
            hero, text="Choose a workspace section to continue.",
            text_color=COLORS["muted"], font=font(13),
        ).pack(anchor="w", padx=22, pady=(4, 22))

        grid = ctk.CTkFrame(self, fg_color="transparent")
        grid.grid(row=2, column=0, sticky="ew", padx=32)
        grid.grid_columnconfigure((0, 1), weight=1)
        cards = (
            ("tasks", "✓", "Task management", "Organise work and deadlines"),
            ("planner", "▦", "Time planner", "Shape your day and week"),
            ("focus", "◷", "Focus mode", "Start a distraction-free session"),
            ("quiz", "◫", "Mini quizzes", "Test and improve knowledge"),
            ("dashboard", "▥", "Progress", "See productivity trends"),
            ("progress", "↗", "Quiz history", "Review past quiz attempts"),
        )
        for index, (target, icon, title, subtitle) in enumerate(cards):
            card = Card(grid)
            card.grid(row=index // 2, column=index % 2, sticky="nsew",
                      padx=6, pady=6)
            ctk.CTkFrame(
                card, width=42, height=42, corner_radius=10,
                fg_color=COLORS["accent_soft"],
            ).pack(side="left", padx=16, pady=16)
            ctk.CTkLabel(
                card, text=icon, text_color=COLORS["accent"],
                font=font(18, "bold"),
            ).place(in_=card, x=24, y=29)
            ctk.CTkLabel(
                card, text=title, text_color=COLORS["ink"],
                font=font(15, "bold"),
            ).pack(anchor="w", padx=(64, 16), pady=(16, 1))
            ctk.CTkLabel(
                card, text=subtitle, text_color=COLORS["muted"],
                font=font(12),
            ).pack(anchor="w", padx=(64, 16), pady=(0, 16))
            card.bind("<Button-1>", lambda e, n=target: self.app.show(n))
            for child in card.winfo_children():
                child.bind("<Button-1>", lambda e, n=target: self.app.show(n))
