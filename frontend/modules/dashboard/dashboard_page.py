import tkinter as tk

import customtkinter as ctk

from backend.services.database_service import DatabaseError
from frontend.components.page import Page
from frontend.components.ui_components import COLORS, Card, EmptyState, font
class DashboardPage(Page):
    def __init__(self, parent, app):
        super().__init__(parent, app)
        self.period = "Daily"

    def refresh(self):
        for widget in self.winfo_children():
            widget.destroy()
        self.header("Dashboard", "Productivity overview across tasks and learning.")

        toolbar = ctk.CTkFrame(self, fg_color="transparent")
        toolbar.grid(row=1, column=0, sticky="ew", padx=32)
        for period in ("Daily", "Weekly", "Monthly"):
            ctk.CTkButton(
                toolbar, text=period, width=88, height=38,
                fg_color=COLORS["accent"] if period == self.period
                else COLORS["surface"],
                hover_color=COLORS["accent_dark"] if period == self.period
                else COLORS["surface_alt"],
                text_color=COLORS["white"] if period == self.period
                else COLORS["ink"],
                border_width=0 if period == self.period else 1,
                border_color=COLORS["rule"],
                command=lambda p=period: self.set_period(p),
            ).pack(side="left", padx=3)

        try:
            data = self.app.db.dashboard(self.period)
        except (DatabaseError, ValueError) as exc:
            EmptyState(
                self, "Dashboard unavailable", str(exc),
            ).grid(row=2, column=0, sticky="ew", padx=32, pady=16)
            return

        tasks = data["tasks"]
        overview = Card(self)
        overview.grid(row=2, column=0, sticky="ew", padx=32, pady=14)
        overview.grid_columnconfigure(tuple(range(5)), weight=1)
        metrics = (
            ("Tasks", str(tasks["total"])),
            ("Created", str(tasks["created"])),
            ("Completed", str(tasks["completed"])),
            ("Pending", str(tasks["pending"])),
            ("Completion", f"{tasks['percentage']}%"),
        )
        for index, (label, value) in enumerate(metrics):
            box = ctk.CTkFrame(
                overview, fg_color=COLORS["surface_alt"], corner_radius=10,
            )
            box.grid(row=0, column=index, padx=6, pady=12, sticky="nsew")
            ctk.CTkLabel(
                box, text=label.upper(), text_color=COLORS["muted"],
                font=font(10, "bold"),
            ).pack(padx=8, pady=(10, 2))
            ctk.CTkLabel(
                box, text=value, text_color=COLORS["ink"],
                font=font(20, "bold"),
            ).pack(padx=8, pady=(2, 10))

        charts = ctk.CTkFrame(self, fg_color="transparent")
        charts.grid(row=3, column=0, sticky="ew", padx=32)
        charts.grid_columnconfigure((0, 1), weight=1)

        status_card = Card(charts)
        status_card.grid(row=0, column=0, sticky="nsew", padx=(0, 7), pady=6)
        ctk.CTkLabel(
            status_card, text="Task status", text_color=COLORS["ink"],
            font=font(15, "bold"),
        ).pack(anchor="w", padx=16, pady=(14, 4))
        status_canvas = tk.Canvas(
            status_card, height=220, bg=COLORS["surface"], highlightthickness=0,
        )
        status_canvas.pack(fill="x", padx=12)
        status_canvas.bind(
            "<Configure>", lambda e: self.draw_status(status_canvas, data),
        )
        self.after_idle(lambda: self.draw_status(status_canvas, data))

        time_card = Card(charts)
        time_card.grid(row=0, column=1, sticky="nsew", padx=(7, 0), pady=6)
        ctk.CTkLabel(
            time_card, text="Time tracking", text_color=COLORS["ink"],
            font=font(15, "bold"),
        ).pack(anchor="w", padx=16, pady=(14, 4))
        time_canvas = tk.Canvas(
            time_card, height=220, bg=COLORS["surface"], highlightthickness=0,
        )
        time_canvas.pack(fill="x", padx=12)
        time_canvas.bind(
            "<Configure>",
            lambda e: self.draw_time(
                time_canvas, data["planned_minutes"], data["actual_minutes"],
            ),
        )
        self.after_idle(lambda: self.draw_time(
            time_canvas, data["planned_minutes"], data["actual_minutes"],
        ))

        focus_card = Card(self)
        focus_card.grid(row=4, column=0, sticky="ew", padx=32, pady=12)
        ctk.CTkLabel(
            focus_card, text="Focus performance", text_color=COLORS["ink"],
            font=font(15, "bold"),
        ).pack(anchor="w", padx=16, pady=(14, 8))
        focus = data["focus"]
        focus_grid = ctk.CTkFrame(focus_card, fg_color="transparent")
        focus_grid.pack(fill="x", padx=12, pady=(0, 12))
        focus_grid.grid_columnconfigure((0, 1, 2, 3), weight=1)
        for index, (label, value) in enumerate((
            ("Sessions", str(focus["sessions"])),
            ("Duration", f"{focus['duration']} min"),
            ("Average", f"{focus['average']} min"),
            ("Completed", str(focus["completed"])),
        )):
            box = ctk.CTkFrame(
                focus_grid, fg_color=COLORS["surface_alt"], corner_radius=10,
            )
            box.grid(row=0, column=index, padx=6, pady=4, sticky="nsew")
            ctk.CTkLabel(
                box, text=label.upper(), text_color=COLORS["muted"],
                font=font(10, "bold"),
            ).pack(padx=8, pady=(8, 2))
            ctk.CTkLabel(
                box, text=value, text_color=COLORS["ink"],
                font=font(16, "bold"),
            ).pack(padx=8, pady=(2, 8))

        bottom = ctk.CTkFrame(self, fg_color="transparent")
        bottom.grid(row=5, column=0, sticky="ew", padx=32, pady=(0, 32))
        bottom.grid_columnconfigure((0, 1), weight=1)
        quiz_card = Card(bottom)
        quiz_card.grid(row=0, column=0, sticky="nsew", padx=(0, 7))
        ctk.CTkLabel(
            quiz_card, text="Quiz performance", text_color=COLORS["ink"],
            font=font(15, "bold"),
        ).pack(anchor="w", padx=16, pady=(14, 8))
        quiz = data["quiz"]
        ctk.CTkLabel(
            quiz_card,
            text=(f"{quiz['completed']} completed  ·  "
                  f"{quiz['average']}% average"
                  if quiz["completed"] else "No quiz results"),
            text_color=COLORS["muted"],
        ).pack(anchor="w", padx=16)
        for item in quiz["latest"][:5]:
            ctk.CTkLabel(
                quiz_card,
                text=f"{item['completed_at'].strftime('%d %b')}  ·  "
                     f"{item['score']}%",
                text_color=COLORS["ink"],
            ).pack(anchor="w", padx=16, pady=3)

        activity_card = Card(bottom)
        activity_card.grid(row=0, column=1, sticky="nsew", padx=(7, 0))
        ctk.CTkLabel(
            activity_card, text="Activity", text_color=COLORS["ink"],
            font=font(15, "bold"),
        ).pack(anchor="w", padx=16, pady=(14, 4))
        activity_canvas = tk.Canvas(
            activity_card, height=180, bg=COLORS["surface"], highlightthickness=0,
        )
        activity_canvas.pack(fill="x", padx=12)
        activity_canvas.bind(
            "<Configure>",
            lambda e: self.draw_activity(
                activity_canvas,
                data["activity_labels"],
                data["activity_values"],
            ),
        )
        self.after_idle(lambda: self.draw_activity(
            activity_canvas,
            data["activity_labels"],
            data["activity_values"],
        ))

    def set_period(self, period):
        self.period = period
        self.refresh()

    def draw_status(self, canvas, data):
        if not canvas.winfo_exists():
            return
        canvas.delete("all")
        width = max(canvas.winfo_width(), 300)
        height = 220
        values = data["status_values"]
        if not sum(values):
            canvas.create_text(
                width / 2, height / 2, text="No task data",
                fill=COLORS["muted"], font=("Segoe UI", 11),
            )
            return
        colors = [COLORS["muted"], COLORS["warning"], COLORS["good"]]
        cx, cy, radius = width / 2, 92, 58
        start = -90
        total = sum(values)
        for value, color in zip(values, colors):
            if value:
                extent = 360 * value / total
                canvas.create_arc(
                    cx - radius, cy - radius, cx + radius, cy + radius,
                    start=start, extent=extent, fill=color,
                    outline=COLORS["surface"], width=3,
                )
                start += extent
        for index, (label, value) in enumerate(zip(
            data["status_labels"], values,
        )):
            canvas.create_text(
                20 + index * (width - 40) / 3,
                178,
                text=f"{label}\n{value}",
                fill=colors[index],
                font=("Segoe UI", 9, "bold"),
                justify="center",
            )

    def draw_time(self, canvas, planned, actual):
        if not canvas.winfo_exists():
            return
        canvas.delete("all")
        width = max(canvas.winfo_width(), 300)
        height = 220
        maximum = max(planned, actual, 1)
        labels = ("Planned", "Actual")
        values = (planned, actual)
        base = height - 42
        canvas.create_line(30, base, width - 20, base, fill=COLORS["rule"])
        slot = (width - 50) / 2
        for index, (label, value) in enumerate(zip(labels, values)):
            x = 30 + slot * (index + .5)
            bar_height = (height - 82) * value / maximum
            y = base - bar_height
            canvas.create_rectangle(
                x - 42, y, x + 42, base,
                fill=COLORS["accent"] if index == 0 else COLORS["good"],
                outline="",
            )
            canvas.create_text(
                x, y - 12, text=f"{value} min",
                fill=COLORS["ink"], font=("Segoe UI", 9, "bold"),
            )
            canvas.create_text(
                x, height - 18, text=label,
                fill=COLORS["muted"], font=("Segoe UI", 10),
            )

    def draw_activity(self, canvas, labels, values):
        if not canvas.winfo_exists():
            return
        canvas.delete("all")
        width = max(canvas.winfo_width(), 300)
        height = 180
        base = height - 30
        canvas.create_line(20, base, width - 20, base, fill=COLORS["rule"])
        if not values:
            canvas.create_text(
                width / 2, height / 2, text="No activity",
                fill=COLORS["muted"],
            )
            return
        maximum = max(values) if max(values) > 0 else 1
        slot = (width - 40) / max(len(values), 1)
        points = []
        for index, value in enumerate(values):
            x = 20 + slot * (index + .5)
            y = base - (height - 55) * value / maximum
            points.extend((x, y))
        if len(points) >= 4:
            canvas.create_line(
                points, fill=COLORS["accent"], width=3,
            )
        for index, value in enumerate(values):
            x = 20 + slot * (index + .5)
            y = base - (height - 55) * value / maximum
            canvas.create_oval(
                x - 4, y - 4, x + 4, y + 4,
                fill=COLORS["accent"], outline=COLORS["accent"],
            )
            if len(labels) <= 12 or index % 5 == 0:
                canvas.create_text(
                    x, height - 10,
                    text=labels[index][-6:] if index < len(labels) else "",
                    fill=COLORS["muted"], font=("Segoe UI", 8),
                )
