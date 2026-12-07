import calendar
import tkinter as tk
from datetime import date
import customtkinter as ctk


COLORS = {
    "bg": "#f4f1ea",
    "surface": "#fbf9f5",
    "surface_alt": "#f8f6f1",
    "ink": "#3a3028",
    "muted": "#6f6459",
    "accent": "#7a6249",
    "accent_dark": "#3a3028",
    "accent_soft": "#eeeae4",
    "rule": "#d8cebf",
    "good": "#2f7048",
    "good_soft": "#e3e9e0",
    "bad": "#a23f33",
    "bad_soft": "#f1e5df",
    "warning": "#7a6249",
    "warning_soft": "#eeeae4",
    "white": "#ffffff",
}

RADIUS = {
    "small": 8,
    "medium": 12,
    "large": 18,
}


def font(size=13, weight="normal"):
    return ctk.CTkFont(family="Segoe UI", size=size, weight=weight)


class Card(ctk.CTkFrame):
    def __init__(self, master, **kwargs):
        kwargs.setdefault("fg_color", COLORS["surface"])
        kwargs.setdefault("corner_radius", RADIUS["medium"])
        kwargs.setdefault("border_width", 1)
        kwargs.setdefault("border_color", COLORS["rule"])
        super().__init__(master, **kwargs)


class PageHeader(ctk.CTkFrame):
    def __init__(self, master, title, subtitle=""):
        super().__init__(master, fg_color="transparent")
        self.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(
            self, text=title, text_color=COLORS["ink"],
            font=font(26, "bold"),
        ).grid(row=0, column=0, sticky="w")
        if subtitle:
            ctk.CTkLabel(
                self, text=subtitle, text_color=COLORS["muted"],
                font=font(13),
            ).grid(row=1, column=0, sticky="w", pady=(3, 0))


class PrimaryButton(ctk.CTkButton):
    def __init__(self, master, text, command=None, **kwargs):
        kwargs.setdefault("fg_color", COLORS["accent"])
        kwargs.setdefault("hover_color", COLORS["accent_dark"])
        kwargs.setdefault("text_color", COLORS["white"])
        kwargs.setdefault("corner_radius", RADIUS["small"])
        kwargs.setdefault("height", 38)
        kwargs.setdefault("font", font(13, "bold"))
        super().__init__(master, text=text, command=command, **kwargs)


class SecondaryButton(ctk.CTkButton):
    def __init__(self, master, text, command=None, **kwargs):
        kwargs.setdefault("fg_color", COLORS["surface"])
        kwargs.setdefault("hover_color", COLORS["surface_alt"])
        kwargs.setdefault("text_color", COLORS["ink"])
        kwargs.setdefault("border_width", 1)
        kwargs.setdefault("border_color", COLORS["rule"])
        kwargs.setdefault("corner_radius", RADIUS["small"])
        kwargs.setdefault("height", 38)
        kwargs.setdefault("font", font(13, "bold"))
        super().__init__(master, text=text, command=command, **kwargs)


class IconButton(ctk.CTkButton):
    def __init__(self, master, text, command=None, **kwargs):
        kwargs.setdefault("width", 38)
        kwargs.setdefault("height", 38)
        kwargs.setdefault("fg_color", COLORS["surface"])
        kwargs.setdefault("hover_color", COLORS["surface_alt"])
        kwargs.setdefault("text_color", COLORS["ink"])
        kwargs.setdefault("border_width", 1)
        kwargs.setdefault("border_color", COLORS["rule"])
        kwargs.setdefault("corner_radius", RADIUS["small"])
        kwargs.setdefault("font", font(16, "bold"))
        super().__init__(master, text=text, command=command, **kwargs)


class Badge(ctk.CTkFrame):
    def __init__(self, master, text, tone="accent", **kwargs):
        tone_map = {
            "accent": (COLORS["accent_soft"], COLORS["accent"]),
            "good": (COLORS["good_soft"], COLORS["good"]),
            "bad": (COLORS["bad_soft"], COLORS["bad"]),
            "warning": (COLORS["warning_soft"], COLORS["warning"]),
            "muted": (COLORS["surface_alt"], COLORS["muted"]),
        }
        bg, fg = tone_map[tone]
        super().__init__(master, fg_color=bg, corner_radius=12,
                         height=26, **kwargs)
        ctk.CTkLabel(
            self, text=text, text_color=fg,
            font=font(11, "bold"), height=20,
        ).pack(padx=10, pady=3)


class SearchEntry(ctk.CTkFrame):
    def __init__(self, master, placeholder="Search...", **kwargs):
        super().__init__(
            master, fg_color=COLORS["surface"], corner_radius=RADIUS["small"],
            border_width=1, border_color=COLORS["rule"], height=40,
        )
        ctk.CTkLabel(self, text="⌕", text_color=COLORS["muted"],
                     font=font(15)).pack(side="left", padx=(10, 4))
        self.entry = ctk.CTkEntry(
            self, placeholder_text=placeholder,
            border_width=0, fg_color=COLORS["surface"],
            height=38,
        )
        self.entry.pack(side="left", fill="x", expand=True, padx=(0, 8))

    def get(self):
        return self.entry.get()

    def bind_key(self, callback):
        self.entry.bind("<KeyRelease>", callback)


class ConfirmDialog(ctk.CTkToplevel):
    def __init__(self, master, title, message, confirm_text="Delete",
                 tone="bad"):
        super().__init__(master)
        self.title(title)
        self.geometry("420x210")
        self.resizable(False, False)
        self.transient(master)
        self.grab_set()
        self.result = False
        self.configure(fg_color=COLORS["bg"])

        Card(self).pack(fill="both", expand=True, padx=12, pady=12)
        card = self.winfo_children()[0]
        ctk.CTkLabel(
            card, text=title, text_color=COLORS["ink"],
            font=font(18, "bold"),
        ).pack(anchor="w", padx=20, pady=(18, 6))
        ctk.CTkLabel(
            card, text=message, text_color=COLORS["muted"],
            wraplength=350, font=font(13),
        ).pack(anchor="w", padx=20)

        actions = ctk.CTkFrame(card, fg_color="transparent")
        actions.pack(fill="x", padx=20, pady=(24, 12))
        SecondaryButton(actions, "Cancel", self.cancel).pack(side="right", padx=(8, 0))
        if tone == "bad":
            button = ctk.CTkButton(
                actions, text=confirm_text, command=self.confirm,
                fg_color=COLORS["bad"], hover_color=COLORS["ink"],
                text_color=COLORS["white"], height=38,
                corner_radius=RADIUS["small"], font=font(13, "bold"),
            )
        else:
            button = PrimaryButton(actions, confirm_text, self.confirm)
        button.pack(side="right")

    def confirm(self):
        self.result = True
        self.destroy()

    def cancel(self):
        self.result = False
        self.destroy()


class EmptyState(Card):
    def __init__(self, master, title, message, action_text=None, action=None):
        super().__init__(master)
        ctk.CTkLabel(
            self, text="○", text_color=COLORS["accent"],
            font=font(28),
        ).pack(pady=(22, 4))
        ctk.CTkLabel(
            self, text=title, text_color=COLORS["ink"],
            font=font(17, "bold"),
        ).pack()
        ctk.CTkLabel(
            self, text=message, text_color=COLORS["muted"],
            font=font(12), wraplength=420,
        ).pack(pady=(5, 12))
        if action_text and action:
            PrimaryButton(self, action_text, action).pack(pady=(0, 18))


class _PickerWindow(ctk.CTkToplevel):
    def __init__(self, master, title, size):
        super().__init__(master)
        self.title(title)
        self.resizable(False, False)
        self.transient(master.winfo_toplevel())
        self.configure(fg_color=COLORS["bg"])
        self.geometry(f"{size[0]}x{size[1]}")
        self.update_idletasks()
        self._place_near_parent(master, *size)
        self.grab_set()

    def _place_near_parent(self, master, width, height):
        parent = master.winfo_toplevel()
        parent.update_idletasks()
        x = parent.winfo_rootx() + (parent.winfo_width() - width) // 2
        y = parent.winfo_rooty() + (parent.winfo_height() - height) // 2
        screen_width = self.winfo_screenwidth()
        screen_height = self.winfo_screenheight()
        x = max(0, min(x, screen_width - width))
        y = max(0, min(y, screen_height - height))
        self.geometry(f"{width}x{height}+{x}+{y}")


class DatePickerDialog(_PickerWindow):
    def __init__(self, master, selected_date=None, on_select=None):
        today = date.today()
        super().__init__(master, "Choose date", (350, 390))
        self.selected_date = selected_date
        self.on_select = on_select
        self.year = (selected_date or today).year
        self.month = (selected_date or today).month

        self.card = Card(self)
        self.card.pack(fill="both", expand=True, padx=10, pady=10)
        toolbar = ctk.CTkFrame(self.card, fg_color="transparent")
        toolbar.pack(fill="x", padx=12, pady=(12, 4))
        IconButton(toolbar, "‹", self.previous_month).pack(side="left")
        self.month_label = ctk.CTkLabel(
            toolbar, text="", text_color=COLORS["ink"],
            font=font(15, "bold"),
        )
        self.month_label.pack(side="left", fill="x", expand=True)
        IconButton(toolbar, "›", self.next_month).pack(side="right")

        self.grid_frame = ctk.CTkFrame(self.card, fg_color="transparent")
        self.grid_frame.pack(fill="both", expand=True, padx=10, pady=4)
        for column, weekday in enumerate(("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")):
            ctk.CTkLabel(
                self.grid_frame, text=weekday, text_color=COLORS["muted"],
                font=font(10, "bold"), width=38,
            ).grid(row=0, column=column, padx=1, pady=3)

        actions = ctk.CTkFrame(self.card, fg_color="transparent")
        actions.pack(fill="x", padx=12, pady=(4, 12))
        SecondaryButton(actions, "Today", lambda: self.select_date(date.today())).pack(
            side="left",
        )
        SecondaryButton(actions, "Clear", self.clear_selection).pack(side="right")
        self._render_days()

    @staticmethod
    def month_days(year, month):
        return calendar.monthcalendar(year, month)

    def previous_month(self):
        if self.month == 1:
            self.month, self.year = 12, self.year - 1
        else:
            self.month -= 1
        self._render_days()

    def next_month(self):
        if self.month == 12:
            self.month, self.year = 1, self.year + 1
        else:
            self.month += 1
        self._render_days()

    def _render_days(self):
        self.month_label.configure(
            text=f"{calendar.month_name[self.month]} {self.year}",
        )
        for widget in self.grid_frame.winfo_children():
            if int(widget.grid_info().get("row", 0)) > 0:
                widget.destroy()
        today = date.today()
        for row, week in enumerate(self.month_days(self.year, self.month), start=1):
            for column, day_number in enumerate(week):
                if day_number == 0:
                    continue
                day = date(self.year, self.month, day_number)
                selected = day == self.selected_date
                is_today = day == today
                color = COLORS["accent"] if selected else (
                    COLORS["accent_soft"] if is_today else COLORS["surface"]
                )
                text_color = COLORS["white"] if selected else COLORS["ink"]
                button = ctk.CTkButton(
                    self.grid_frame,
                    text=str(day_number),
                    width=38,
                    height=34,
                    corner_radius=8,
                    fg_color=color,
                    hover_color=COLORS["accent_soft"],
                    text_color=text_color,
                    border_width=1 if is_today and not selected else 0,
                    border_color=COLORS["accent"] if is_today else color,
                    command=lambda d=day: self.select_date(d),
                )
                button.grid(row=row, column=column, padx=1, pady=2)

    def select_date(self, selected):
        self.selected_date = selected
        if self.on_select:
            self.on_select(selected)
        self.destroy()

    def clear_selection(self):
        self.selected_date = None
        if self.on_select:
            self.on_select(None)
        self.destroy()


class TimePickerDialog(_PickerWindow):
    def __init__(self, master, selected_time=None, on_select=None):
        super().__init__(master, "Choose time", (360, 220))
        self.selected_time = selected_time
        self.on_select = on_select
        self.card = Card(self)
        self.card.pack(fill="both", expand=True, padx=10, pady=10)
        ctk.CTkLabel(
            self.card, text="Select a time",
            text_color=COLORS["ink"], font=font(16, "bold"),
        ).pack(pady=(18, 12))

        controls = ctk.CTkFrame(self.card, fg_color="transparent")
        controls.pack(pady=4)
        initial_hour, initial_minute = selected_time or (9, 0)
        self.hour_picker = ctk.CTkComboBox(
            controls, values=[f"{hour:02d}" for hour in range(24)],
            width=100, height=42, justify="center", state="readonly",
        )
        self.hour_picker.set(f"{initial_hour:02d}")
        self.hour_picker.pack(side="left", padx=8)
        ctk.CTkLabel(
            controls, text=":", text_color=COLORS["ink"],
            font=font(24, "bold"),
        ).pack(side="left")
        self.minute_picker = ctk.CTkComboBox(
            controls, values=[f"{minute:02d}" for minute in range(60)],
            width=100, height=42, justify="center", state="readonly",
        )
        self.minute_picker.set(f"{initial_minute:02d}")
        self.minute_picker.pack(side="left", padx=8)

        actions = ctk.CTkFrame(self.card, fg_color="transparent")
        actions.pack(fill="x", padx=16, pady=(18, 14))
        SecondaryButton(actions, "Cancel", self.destroy).pack(side="right", padx=(8, 0))
        PrimaryButton(actions, "Select time", self.select_time).pack(side="right")

    def select_time(self):
        try:
            hour = int(self.hour_picker.get())
            minute = int(self.minute_picker.get())
            if not 0 <= hour <= 23 or not 0 <= minute <= 59:
                raise ValueError
        except ValueError:
            return
        self.selected_time = (hour, minute)
        if self.on_select:
            self.on_select(self.selected_time)
        self.destroy()
