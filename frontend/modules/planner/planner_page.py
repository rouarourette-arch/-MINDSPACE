from datetime import datetime, timedelta
import tkinter as tk

import customtkinter as ctk

from frontend.components.page import Page
from frontend.components.ui_components import (
    COLORS, Card, ConfirmDialog, IconButton, PageHeader, PrimaryButton,
    SecondaryButton, font,
)
from frontend.modules.planner.planner import (
    DAY_END_HOUR, DAY_START_HOUR, combine, fmt_day, fmt_minutes, fmt_range,
    fmt_time, parse_time, rel_day, week_start,
)
class PlannerPage(Page):
    def __init__(self, parent, app):
        super().__init__(parent, app)
        self.view = "week"
        self.day = datetime.now().date()

    def refresh(self):
        for widget in self.winfo_children():
            widget.destroy()
        self.header("Planner", "Schedule deep work and keep every commitment visible.")

        toolbar = ctk.CTkFrame(self, fg_color="transparent")
        toolbar.grid(row=1, column=0, sticky="ew", padx=32, pady=(0, 12))
        IconButton(toolbar, "‹", lambda: self.navigate(-1)).pack(side="left")
        PrimaryButton(toolbar, "Today", self.go_today).pack(side="left", padx=6)
        IconButton(toolbar, "›", lambda: self.navigate(1)).pack(side="left")

        for view in ("Day", "Week", "Month"):
            ctk.CTkButton(
                toolbar, text=view, width=70, height=38,
                fg_color=COLORS["accent"] if self.view == view.lower()
                else COLORS["surface"],
                hover_color=COLORS["accent_dark"] if self.view == view.lower()
                else COLORS["surface_alt"],
                text_color=COLORS["white"] if self.view == view.lower()
                else COLORS["ink"],
                border_width=0 if self.view == view.lower() else 1,
                border_color=COLORS["rule"], corner_radius=8,
                command=lambda v=view.lower(): self.set_view(v),
            ).pack(side="right", padx=3)
        PrimaryButton(toolbar, "+  Add activity", self.add_activity).pack(
            side="right", padx=(0, 10),
        )

        title = ctk.CTkLabel(
            self, text=self.range_title(), text_color=COLORS["ink"],
            font=font(18, "bold"),
        )
        title.grid(row=2, column=0, sticky="w", padx=32, pady=(2, 10))
        if self.view == "day":
            self.render_day()
        elif self.view == "week":
            self.render_week()
        else:
            self.render_month()

    def range_title(self):
        if self.view == "day":
            return fmt_day(datetime.combine(self.day, datetime.min.time()))
        if self.view == "week":
            start = week_start(datetime.combine(self.day, datetime.min.time())).date()
            end = start + timedelta(days=6)
            return f"{start.strftime('%d %b')} — {end.strftime('%d %b %Y')}"
        return self.day.strftime("%B %Y")

    def set_view(self, view):
        self.view = view
        self.refresh()

    def go_today(self):
        self.day = datetime.now().date()
        self.refresh()

    def navigate(self, amount):
        if self.view == "day":
            self.day += timedelta(days=amount)
        elif self.view == "week":
            self.day += timedelta(days=7 * amount)
        else:
            month = self.day.month - 1 + amount
            year = self.day.year + month // 12
            month = month % 12 + 1
            self.day = self.day.replace(
                year=year, month=month,
                day=min(self.day.day, 28),
            )
        self.refresh()

    def render_day(self):
        card = Card(self)
        card.grid(row=3, column=0, sticky="nsew", padx=32, pady=(0, 32))
        canvas = tk.Canvas(
            card, height=620, bg=COLORS["surface"], highlightthickness=0,
        )
        canvas.pack(fill="x", padx=12, pady=12)
        canvas.bind("<Configure>", lambda e: self.draw_day(canvas))
        canvas.bind("<Button-1>", lambda e: self.day_canvas_click(canvas, e))
        self.after_idle(lambda: self.draw_day(canvas))

    def draw_day(self, canvas):
        if not canvas.winfo_exists():
            return
        canvas.delete("all")
        width = max(canvas.winfo_width(), 700)
        left = 82
        top = 24
        bottom = 590
        hour_height = (bottom - top) / (
            DAY_END_HOUR - DAY_START_HOUR
        )
        canvas.create_rectangle(
            left, top, width - 24, bottom,
            fill=COLORS["white"], outline=COLORS["rule"],
        )
        for hour in range(DAY_START_HOUR, DAY_END_HOUR + 1):
            y = top + (hour - DAY_START_HOUR) * hour_height
            canvas.create_text(
                left - 12, y, text=f"{hour:02d}:00",
                fill=COLORS["muted"], anchor="e",
                font=("Segoe UI", 9),
            )
            canvas.create_line(
                left, y, width - 24, y,
                fill=COLORS["rule"],
            )
        items = self.app.planner.items_on(self.day)
        clash_map = self.app.planner.clash_map(items)
        for item in items:
            start = item.start.hour + item.start.minute / 60
            end = item.end.hour + item.end.minute / 60
            y1 = top + (start - DAY_START_HOUR) * hour_height
            y2 = top + (end - DAY_START_HOUR) * hour_height
            y1 = max(top, y1)
            y2 = min(bottom, y2)
            if y2 <= y1:
                continue
            fill = (
                COLORS["good_soft"] if item.done
                else COLORS["accent_soft"]
            )
            border = COLORS["good"] if item.done else COLORS["accent"]
            canvas.create_rectangle(
                left + 12, y1 + 3, width - 36, y2 - 3,
                fill=fill, outline=border, width=2,
            )
            canvas.create_text(
                left + 24, y1 + 18,
                text=item.title, fill=COLORS["ink"],
                anchor="w", font=("Segoe UI", 11, "bold"),
            )
            canvas.create_text(
                left + 24, y1 + 38,
                text=f"{fmt_range(item)} · {fmt_minutes(item.minutes)}",
                fill=COLORS["muted"], anchor="w",
                font=("Segoe UI", 9),
            )
        now = datetime.now()
        if self.day == now.date():
            y = top + (
                now.hour + now.minute / 60 - DAY_START_HOUR
            ) * hour_height
            if top <= y <= bottom:
                canvas.create_line(
                    left, y, width - 24, y,
                    fill=COLORS["bad"], width=2,
                )
                canvas.create_oval(
                    left - 4, y - 4, left + 4, y + 4,
                    fill=COLORS["bad"], outline=COLORS["bad"],
                )

    def day_canvas_click(self, canvas, event):
        items = self.app.planner.items_on(self.day)
        if not items:
            return
        for item in items:
            # Open the closest item when the activity block area is clicked.
            y1 = 24 + (
                item.start.hour + item.start.minute / 60 - DAY_START_HOUR
            ) * (566 / (DAY_END_HOUR - DAY_START_HOUR))
            y2 = 24 + (
                item.end.hour + item.end.minute / 60 - DAY_START_HOUR
            ) * (566 / (DAY_END_HOUR - DAY_START_HOUR))
            if y1 <= event.y <= y2:
                self.activity_dialog(item)
                return

    def render_week(self):
        card = Card(self)
        card.grid(row=3, column=0, sticky="nsew", padx=32, pady=(0, 32))
        canvas = tk.Canvas(
            card, height=620, bg=COLORS["surface"], highlightthickness=0,
        )
        canvas.pack(fill="x", padx=12, pady=12)
        canvas.bind("<Configure>", lambda e: self.draw_week(canvas))
        canvas.bind("<Button-1>", lambda e: self.week_canvas_click(canvas, e))
        self.after_idle(lambda: self.draw_week(canvas))

    def draw_week(self, canvas):
        if not canvas.winfo_exists():
            return
        canvas.delete("all")
        width = max(canvas.winfo_width(), 760)
        height = 620
        left = 74
        top = 46
        bottom = 590
        day_width = (width - left - 16) / 7
        start = week_start(datetime.combine(self.day, datetime.min.time())).date()

        canvas.create_rectangle(
            left, top, width - 16, bottom,
            outline=COLORS["rule"], fill=COLORS["white"],
        )
        for index in range(8):
            x = left + index * day_width
            canvas.create_line(
                x, top, x, bottom,
                fill=COLORS["rule"],
            )
        hour_height = (bottom - top) / (DAY_END_HOUR - DAY_START_HOUR)
        for hour in range(DAY_START_HOUR, DAY_END_HOUR + 1):
            y = top + (hour - DAY_START_HOUR) * hour_height
            canvas.create_text(
                left - 12, y, text=f"{hour:02d}",
                fill=COLORS["muted"], anchor="e",
                font=("Segoe UI", 9),
            )
            canvas.create_line(
                left, y, width - 16, y,
                fill=COLORS["rule"],
            )
        today = datetime.now().date()
        for index in range(7):
            day = start + timedelta(days=index)
            x = left + index * day_width
            is_today = day == today
            if is_today:
                canvas.create_rectangle(
                    x + 4, 5, x + day_width - 4, top - 5,
                    fill=COLORS["accent_soft"], outline=COLORS["accent"],
                )
            canvas.create_text(
                x + day_width / 2, 24,
                text=day.strftime("%a\n%d"),
                fill=COLORS["accent"] if is_today else COLORS["ink"],
                font=("Segoe UI", 10, "bold"),
                justify="center",
            )
            items = self.app.planner.items_on(day)
            for item in items:
                start_hour = item.start.hour + item.start.minute / 60
                end_hour = item.end.hour + item.end.minute / 60
                y1 = top + (start_hour - DAY_START_HOUR) * hour_height
                y2 = top + (end_hour - DAY_START_HOUR) * hour_height
                y1, y2 = max(top, y1), min(bottom, y2)
                if y2 <= y1:
                    continue
                canvas.create_rectangle(
                    x + 5, y1 + 2, x + day_width - 5, y2 - 2,
                    fill=COLORS["good_soft"] if item.done
                    else COLORS["accent_soft"],
                    outline=COLORS["good"] if item.done else COLORS["accent"],
                )
                canvas.create_text(
                    x + 9, y1 + 13,
                    text=item.title[:18],
                    fill=COLORS["ink"], anchor="nw",
                    font=("Segoe UI", 8, "bold"),
                    width=max(10, int(day_width - 18)),
                )

    def week_canvas_click(self, canvas, event):
        width = max(canvas.winfo_width(), 760)
        left = 74
        day_width = (width - left - 16) / 7
        if event.x < left:
            return
        index = int((event.x - left) // day_width)
        if not 0 <= index < 7:
            return
        start = week_start(datetime.combine(self.day, datetime.min.time())).date()
        day = start + timedelta(days=index)
        items = self.app.planner.items_on(day)
        top = 46
        hour_height = 544 / (DAY_END_HOUR - DAY_START_HOUR)
        for item in items:
            y1 = top + (
                item.start.hour + item.start.minute / 60 - DAY_START_HOUR
            ) * hour_height
            y2 = top + (
                item.end.hour + item.end.minute / 60 - DAY_START_HOUR
            ) * hour_height
            if y1 <= event.y <= y2:
                self.activity_dialog(item)
                return

    def render_month(self):
        card = Card(self)
        card.grid(row=3, column=0, sticky="nsew", padx=32, pady=(0, 32))
        canvas = tk.Canvas(
            card, height=620, bg=COLORS["surface"], highlightthickness=0,
        )
        canvas.pack(fill="x", padx=12, pady=12)
        canvas.bind("<Configure>", lambda e: self.draw_month(canvas))
        canvas.bind("<Button-1>", lambda e: self.month_click(canvas, e))
        self.after_idle(lambda: self.draw_month(canvas))

    def draw_month(self, canvas):
        if not canvas.winfo_exists():
            return
        canvas.delete("all")
        width = max(canvas.winfo_width(), 700)
        height = 620
        left, top = 12, 48
        cell_width = (width - 24) / 7
        cell_height = (height - top - 12) / 6
        year, month = self.day.year, self.day.month
        import calendar
        first = datetime(year, month, 1)
        start_offset = (first.weekday())  # Monday = 0
        days_in_month = calendar.monthrange(year, month)[1]
        today = datetime.now().date()

        for index, name in enumerate(("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")):
            x = left + index * cell_width
            canvas.create_text(
                x + cell_width / 2, 24,
                text=name, fill=COLORS["muted"],
                font=("Segoe UI", 10, "bold"),
            )
        for row in range(6):
            for column in range(7):
                index = row * 7 + column
                day_number = index - start_offset + 1
                x = left + column * cell_width
                y = top + row * cell_height
                valid = 1 <= day_number <= days_in_month
                fill = COLORS["white"] if valid else COLORS["surface_alt"]
                canvas.create_rectangle(
                    x, y, x + cell_width, y + cell_height,
                    fill=fill, outline=COLORS["rule"],
                )
                if not valid:
                    continue
                day = datetime(year, month, day_number).date()
                if day == today:
                    canvas.create_oval(
                        x + 8, y + 7, x + 32, y + 31,
                        fill=COLORS["accent"], outline=COLORS["accent"],
                    )
                    text_color = COLORS["white"]
                else:
                    text_color = COLORS["ink"]
                canvas.create_text(
                    x + 20, y + 19, text=str(day_number),
                    fill=text_color, font=("Segoe UI", 9, "bold"),
                )
                items = self.app.planner.items_on(day)
                for offset, item in enumerate(items[:3]):
                    canvas.create_rectangle(
                        x + 6, y + 36 + offset * 24,
                        x + cell_width - 6, y + 56 + offset * 24,
                        fill=COLORS["good_soft"] if item.done
                        else COLORS["accent_soft"],
                        outline=COLORS["good"] if item.done
                        else COLORS["accent"],
                    )
                    canvas.create_text(
                        x + 10, y + 46 + offset * 24,
                        text=f"{fmt_time(item.start)} {item.title[:12]}",
                        fill=COLORS["ink"], anchor="w",
                        font=("Segoe UI", 8),
                    )
                if len(items) > 3:
                    canvas.create_text(
                        x + 10, y + 118, text=f"+{len(items) - 3} more",
                        fill=COLORS["muted"], anchor="w",
                        font=("Segoe UI", 8),
                    )

    def month_click(self, canvas, event):
        width = max(canvas.winfo_width(), 700)
        cell_width = (width - 24) / 7
        column = int((event.x - 12) // cell_width)
        import calendar
        first = datetime(self.day.year, self.day.month, 1)
        start_offset = first.weekday()
        index = int((event.y - 48) // ((620 - 48 - 12) / 6))
        if index < 0:
            return
        day_number = index * 7 + column - start_offset + 1
        if 1 <= day_number <= calendar.monthrange(
            self.day.year, self.day.month,
        )[1]:
            self.day = self.day.replace(day=day_number)
            self.view = "day"
            self.refresh()

    def add_activity(self, item=None):
        dialog = ctk.CTkToplevel(self)
        dialog.title("Activity")
        dialog.geometry("460x480")
        dialog.minsize(420, 430)
        dialog.transient(self.winfo_toplevel())
        dialog.grab_set()
        dialog.configure(fg_color=COLORS["bg"])
        header = PageHeader(
            dialog, "Edit activity" if item else "Add activity",
            "Activities are saved to the existing planner store.",
        )
        header.pack(fill="x", padx=20, pady=(16, 8))
        body = Card(dialog)
        body.pack(fill="both", expand=True, padx=16, pady=(0, 16))

        ctk.CTkLabel(body, text="Title", text_color=COLORS["muted"]).pack(
            anchor="w", padx=16, pady=(16, 4))
        title = ctk.CTkEntry(body, height=42)
        title.pack(fill="x", padx=16)
        ctk.CTkLabel(body, text="Date", text_color=COLORS["muted"]).pack(
            anchor="w", padx=16, pady=(12, 4))
        date_entry = ctk.CTkEntry(body, height=42)
        date_entry.pack(fill="x", padx=16)
        ctk.CTkLabel(body, text="Start time", text_color=COLORS["muted"]).pack(
            anchor="w", padx=16, pady=(12, 4))
        time_entry = ctk.CTkEntry(body, height=42)
        time_entry.pack(fill="x", padx=16)
        ctk.CTkLabel(body, text="Duration", text_color=COLORS["muted"]).pack(
            anchor="w", padx=16, pady=(12, 4))
        duration = ctk.CTkComboBox(
            body, values=["15", "25", "30", "45", "60", "90", "120"],
        )
        duration.set("30")
        duration.pack(fill="x", padx=16)
        message = ctk.CTkLabel(
            body, text="", text_color=COLORS["bad"], wraplength=380,
        )
        message.pack(anchor="w", padx=16, pady=8)

        if item:
            title.insert(0, item.title)
            date_entry.insert(0, item.start.strftime("%Y-%m-%d"))
            time_entry.insert(0, fmt_time(item.start))
            duration.set(str(item.minutes))
        else:
            date_entry.insert(0, self.day.strftime("%Y-%m-%d"))
            time_entry.insert(0, "09:00")

        def save():
            try:
                day = datetime.strptime(
                    date_entry.get().strip(), "%Y-%m-%d",
                ).date()
                hour, minute = parse_time(time_entry.get())
                start = combine(day, hour, minute)
                minutes = int(duration.get())
                name = title.get().strip()
                if not name:
                    raise ValueError("Give the activity a title.")
                end = start + timedelta(minutes=minutes)
                exclude = item.id if item else None
                clashes = self.app.planner.conflicts(
                    start, end, exclude_id=exclude,
                )
                if clashes:
                    raise ValueError(
                        f"Conflict with {clashes[0].title} "
                        f"({fmt_range(clashes[0])}).",
                    )
                if item:
                    self.app.planner.delete(item.id)
                self.app.planner.add(name, start, minutes)
                dialog.destroy()
                self.refresh()
            except (ValueError, TypeError) as exc:
                message.configure(text=str(exc))

        actions = ctk.CTkFrame(body, fg_color="transparent")
        actions.pack(fill="x", padx=16, pady=(6, 12))
        if item:
            ctk.CTkButton(
                actions, text="Delete",
                command=lambda: self.delete_activity(dialog, item),
                fg_color="transparent", hover_color=COLORS["bad_soft"],
                text_color=COLORS["bad"], border_width=1,
                border_color=COLORS["bad"],
            ).pack(side="left")
        SecondaryButton(actions, "Cancel", dialog.destroy).pack(
            side="right", padx=(8, 0),
        )
        PrimaryButton(actions, "Save", save).pack(side="right")

    def delete_activity(self, dialog, item):
        confirm = ConfirmDialog(
            dialog, "Delete activity",
            f'Delete "{item.title}" from the planner?',
        )
        dialog.wait_window(confirm)
        if confirm.result:
            self.app.planner.delete(item.id)
            dialog.destroy()
            self.refresh()

    def activity_dialog(self, item):
        self.add_activity(item)
