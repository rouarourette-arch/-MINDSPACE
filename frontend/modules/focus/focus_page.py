import tkinter as tk
from tkinter import messagebox

import customtkinter as ctk

from frontend.components.page import Page
from frontend.components.ui_components import (
    COLORS, Card, ConfirmDialog, IconButton, PageHeader, PrimaryButton,
    SecondaryButton, font,
)
from frontend.modules.focus.focus_mode import fmt_clock, fmt_duration, focus_stats
class FocusPage(Page):
    def __init__(self, parent, app):
        super().__init__(parent, app)
        self.timer_job = None
        self.selected_minutes = 25

    def refresh(self):
        if self.timer_job:
            self.after_cancel(self.timer_job)
            self.timer_job = None
        for widget in self.winfo_children():
            widget.destroy()
        self.header("Focus", "Protect your attention and finish one meaningful block.")

        grid = ctk.CTkFrame(self, fg_color="transparent")
        grid.grid(row=1, column=0, sticky="nsew", padx=32)
        grid.grid_columnconfigure(0, weight=1)
        grid.grid_columnconfigure(1, weight=1)

        timer_card = Card(grid)
        timer_card.grid(row=0, column=0, sticky="nsew", padx=(0, 8), pady=6)
        ctk.CTkLabel(
            timer_card, text="CURRENT SESSION", text_color=COLORS["muted"],
            font=font(11, "bold"),
        ).pack(pady=(20, 4))

        canvas = tk.Canvas(
            timer_card, width=280, height=280,
            bg=COLORS["surface"], highlightthickness=0,
        )
        canvas.pack(padx=20, pady=4)
        self.focus_canvas = canvas

        task_entry = ctk.CTkEntry(
            timer_card, placeholder_text="What are you focusing on?",
            height=42, border_color=COLORS["rule"],
        )
        task_entry.pack(fill="x", padx=32, pady=(4, 8))
        if self.app.focus_store.active:
            task_entry.insert(0, self.app.focus_store.active["task"])

        preset_row = ctk.CTkFrame(timer_card, fg_color="transparent")
        preset_row.pack(pady=4)
        preset_buttons = {}
        for minutes in (15, 25, 45, 60):
            button = ctk.CTkButton(
                preset_row, text=f"{minutes}m", width=62, height=34,
                fg_color=COLORS["accent_soft"] if minutes == self.selected_minutes
                else COLORS["surface_alt"],
                text_color=COLORS["accent"] if minutes == self.selected_minutes
                else COLORS["muted"],
                border_width=1,
                border_color=COLORS["accent"] if minutes == self.selected_minutes
                else COLORS["rule"],
                command=lambda m=minutes: choose_preset(m),
            )
            button.pack(side="left", padx=4)
            preset_buttons[minutes] = button

        state_label = ctk.CTkLabel(
            timer_card, text="Ready", text_color=COLORS["muted"],
            font=font(12, "bold"),
        )
        state_label.pack(pady=(8, 2))

        controls = ctk.CTkFrame(timer_card, fg_color="transparent")
        controls.pack(pady=(4, 20))
        start_button = PrimaryButton(controls, "Start", lambda: start())
        start_button.pack(side="left", padx=4)
        pause_button = SecondaryButton(controls, "Pause", lambda: pause())
        pause_button.pack(side="left", padx=4)
        reset_button = IconButton(controls, "↺", lambda: reset())
        reset_button.pack(side="left", padx=4)

        def choose_preset(minutes):
            self.selected_minutes = minutes
            if not self.app.focus_store.active:
                for value, button in preset_buttons.items():
                    selected = value == minutes
                    button.configure(
                        fg_color=COLORS["accent_soft"] if selected
                        else COLORS["surface_alt"],
                        text_color=COLORS["accent"] if selected
                        else COLORS["muted"],
                        border_color=COLORS["accent"] if selected
                        else COLORS["rule"],
                    )
                draw(minutes * 60, minutes * 60)

        def draw(remaining, planned):
            canvas.delete("all")
            cx, cy, radius = 140, 140, 108
            canvas.create_oval(
                cx - radius, cy - radius, cx + radius, cy + radius,
                outline=COLORS["rule"], width=14,
            )
            fraction = planned > 0 and remaining / planned or 0
            fraction = max(0, min(1, fraction))
            if fraction > 0:
                canvas.create_arc(
                    cx - radius, cy - radius, cx + radius, cy + radius,
                    start=90, extent=-360 * fraction,
                    style="arc", outline=(
                        COLORS["warning"] if self.app.focus_paused
                        else COLORS["accent"]
                    ),
                    width=14,
                )
            canvas.create_text(
                cx, cy - 12,
                text=fmt_clock(remaining),
                fill=COLORS["ink"],
                font=("Segoe UI", 32, "bold"),
            )
            canvas.create_text(
                cx, cy + 28,
                text=("PAUSED" if self.app.focus_paused
                      else "FOCUS SESSION"),
                fill=COLORS["muted"],
                font=("Segoe UI", 10, "bold"),
            )

        def tick():
            active = self.app.focus_store.active
            if not active:
                draw(self.selected_minutes * 60, self.selected_minutes * 60)
                state_label.configure(
                    text="Ready", text_color=COLORS["muted"],
                )
                return
            if self.app.focus_paused:
                remaining = self.app.focus_paused_remaining
                state_label.configure(
                    text="Paused", text_color=COLORS["warning"],
                )
            else:
                remaining = self.app.focus_store.remaining()
                state_label.configure(
                    text="In progress", text_color=COLORS["good"],
                )
            planned = active["planned_sec"]
            draw(remaining, planned)
            if remaining <= 0 and not self.app.focus_paused:
                record = self.app.finish_focus(True)
                if record:
                    messagebox.showinfo(
                        "Focus complete",
                        f"Session complete: {fmt_duration(record.seconds)}",
                    )
                self.refresh()
                return
            self.timer_job = self.after(250, tick)

        def start():
            try:
                minutes = int(preset_button_minutes())
                if self.app.focus_store.active:
                    if self.app.focus_paused:
                        self.app.resume_focus()
                        state_label.configure(
                            text="In progress", text_color=COLORS["good"],
                        )
                    return
                name = task_entry.get().strip()
                if not name:
                    raise ValueError("Type what you are working on first.")
                self.app.start_focus(name, minutes)
                task_entry.configure(state="disabled")
                tick()
            except ValueError as exc:
                messagebox.showerror("Focus error", str(exc))

        def preset_button_minutes():
            return self.selected_minutes

        def pause():
            if not self.app.focus_store.active:
                return
            if self.app.focus_paused:
                self.app.resume_focus()
                pause_button.configure(text="Pause")
            else:
                self.app.pause_focus()
                pause_button.configure(text="Resume")
            tick()

        def reset():
            if self.app.focus_store.active:
                confirm = ConfirmDialog(
                    self, "Reset timer",
                    "Stop the current session and reset the timer?",
                    confirm_text="Reset", tone="good",
                )
                self.wait_window(confirm)
                if confirm.result:
                    self.app.reset_focus()
                    task_entry.configure(state="normal")
                    self.refresh()

        active = self.app.focus_store.active
        if active:
            elapsed_planned = active["planned_sec"]
            remaining = (
                self.app.focus_paused_remaining
                if self.app.focus_paused
                else max(0, self.app.focus_store.remaining())
            )
            draw(remaining, elapsed_planned)
            pause_button.configure(
                text="Resume" if self.app.focus_paused else "Pause",
            )
            task_entry.configure(state="disabled")
            tick()
        else:
            draw(self.selected_minutes * 60, self.selected_minutes * 60)

        side = ctk.CTkFrame(grid, fg_color="transparent")
        side.grid(row=0, column=1, sticky="nsew", padx=(8, 0), pady=6)
        history_card = Card(side)
        history_card.pack(fill="x")
        ctk.CTkLabel(
            history_card, text="Session overview", text_color=COLORS["ink"],
            font=font(16, "bold"),
        ).pack(anchor="w", padx=18, pady=(16, 8))
        history = self.app.focus_store.records_since("7 days")
        stats = focus_stats(history)
        if stats:
            metrics = (
                ("Sessions", str(stats["n"])),
                ("Focus time", fmt_duration(stats["total"])),
                ("Average", fmt_duration(stats["avg"])),
                ("Completed", str(stats["completed"])),
            )
            metric_grid = ctk.CTkFrame(history_card, fg_color="transparent")
            metric_grid.pack(fill="x", padx=12, pady=(0, 10))
            metric_grid.grid_columnconfigure((0, 1), weight=1)
            for index, (label, value) in enumerate(metrics):
                box = ctk.CTkFrame(
                    metric_grid, fg_color=COLORS["surface_alt"],
                    corner_radius=10,
                )
                box.grid(row=index // 2, column=index % 2, padx=6, pady=6,
                         sticky="nsew")
                ctk.CTkLabel(
                    box, text=label.upper(), text_color=COLORS["muted"],
                    font=font(10, "bold"),
                ).pack(padx=10, pady=(10, 2))
                ctk.CTkLabel(
                    box, text=value, text_color=COLORS["ink"],
                    font=font(16, "bold"),
                ).pack(padx=10, pady=(0, 10))
        else:
            ctk.CTkLabel(
                history_card, text="No sessions in the last 7 days.",
                text_color=COLORS["muted"],
            ).pack(anchor="w", padx=18, pady=(4, 18))

        recent_card = Card(side)
        recent_card.pack(fill="both", expand=True, pady=(10, 0))
        ctk.CTkLabel(
            recent_card, text="Recent sessions", text_color=COLORS["ink"],
            font=font(16, "bold"),
        ).pack(anchor="w", padx=18, pady=(16, 8))
        if history:
            for record in reversed(history[-6:]):
                row = ctk.CTkFrame(
                    recent_card, fg_color="transparent",
                )
                row.pack(fill="x", padx=12, pady=4)
                ctk.CTkLabel(
                    row, text=record.task, text_color=COLORS["ink"],
                    font=font(12, "bold"),
                ).pack(side="left", padx=(4, 8))
                ctk.CTkLabel(
                    row,
                    text=f"{fmt_duration(record.seconds)} · "
                         f"{record.start.strftime('%d %b, %H:%M')}",
                    text_color=COLORS["muted"], font=font(11),
                ).pack(side="right", padx=4)
        else:
            ctk.CTkLabel(
                recent_card, text="Completed sessions will appear here.",
                text_color=COLORS["muted"],
            ).pack(anchor="w", padx=18, pady=8)
