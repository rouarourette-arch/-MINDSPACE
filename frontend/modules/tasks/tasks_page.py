from datetime import datetime

import customtkinter as ctk

from backend.services.database_service import DatabaseError
from frontend.components.page import Page
from frontend.components.ui_components import (
    COLORS, Badge, Card, ConfirmDialog, DatePickerDialog, EmptyState,
    IconButton, PageHeader, PrimaryButton, SearchEntry, SecondaryButton,
    TimePickerDialog, font,
)
from frontend.modules.categories.category_manager import open_category_manager


class TasksPage(Page):
    def refresh(self):
        for widget in self.winfo_children():
            widget.destroy()
        self.header("Tasks", "Capture work, set priorities and track completion.")

        toolbar = ctk.CTkFrame(self, fg_color="transparent")
        toolbar.grid(row=1, column=0, sticky="ew", padx=32, pady=(0, 12))
        toolbar.grid_columnconfigure(0, weight=1)
        search = SearchEntry(toolbar, "Search tasks...")
        search.grid(row=0, column=0, sticky="ew")
        SecondaryButton(
            toolbar, "Manage categories", self.open_category_manager,
        ).grid(row=0, column=1, padx=(10, 6))
        PrimaryButton(toolbar, "+  New task", self.open_editor).grid(
            row=0, column=2, padx=(0, 0),
        )

        try:
            categories = self.app.db.get_categories()
            tasks = self.app.db.get_tasks()
        except DatabaseError as exc:
            EmptyState(
                self, "Database unavailable", str(exc),
            ).grid(row=2, column=0, sticky="ew", padx=32)
            return

        filters = Card(self)
        filters.grid(row=2, column=0, sticky="ew", padx=32, pady=(0, 12))
        status = ctk.CTkComboBox(
            filters, values=["All statuses", "Pending", "In Progress", "Completed"],
            width=150,
        )
        status.set(getattr(self, "_status_filter", "All statuses"))
        status.pack(side="left", padx=(12, 6), pady=10)
        priority = ctk.CTkComboBox(
            filters, values=["All priorities", "Low", "Medium", "High"],
            width=150,
        )
        priority.set("All priorities")
        priority.pack(side="left", padx=6, pady=10)
        category_names = ["All categories"] + [c.name for c in categories]
        category = ctk.CTkComboBox(filters, values=category_names, width=150)
        category.set("All categories")
        category.pack(side="left", padx=6, pady=10)
        category_colors = {item.name: item.color for item in categories}
        category_color_marker = ctk.CTkFrame(
            filters, width=14, height=14, corner_radius=7,
            fg_color=COLORS["rule"],
        )
        category_color_marker.pack(side="left", padx=(0, 6), pady=10)

        def update_filter_category_color(value):
            category_color_marker.configure(
                fg_color=category_colors.get(value, COLORS["rule"]),
            )

        category.configure(command=update_filter_category_color)
        sort = ctk.CTkComboBox(
            filters, values=["Deadline", "Priority", "Creation date"],
            width=150,
        )
        sort.set("Deadline")
        sort.pack(side="left", padx=6, pady=10)

        list_card = Card(self)
        list_card.grid(row=3, column=0, sticky="nsew", padx=32, pady=(0, 32))

        def render(*_):
            for widget in list_card.winfo_children():
                widget.destroy()
            shown = []
            query = search.get().strip().lower()
            for task in tasks:
                if query and query not in task["title"].lower():
                    continue
                if status.get() != "All statuses" and task["status"] != status.get():
                    continue
                if priority.get() != "All priorities" and task["priority"] != priority.get():
                    continue
                if category.get() != "All categories" and task["category"] != category.get():
                    continue
                shown.append(task)
            if sort.get() == "Priority":
                rank = {"High": 0, "Medium": 1, "Low": 2}
                shown.sort(key=lambda item: rank[item["priority"]])
            elif sort.get() == "Creation date":
                shown.sort(
                    key=lambda item: item["created_at"] or datetime.min,
                    reverse=True,
                )
            else:
                shown.sort(key=lambda item: (
                    item["deadline"] is None,
                    item["deadline"] or datetime.max,
                ))

            if not shown:
                EmptyState(
                    list_card, "No tasks found",
                    "Try changing your filters or create a new task.",
                    "Create task", self.open_editor,
                ).pack(fill="x", padx=12, pady=12)
                return

            for task in shown:
                row = ctk.CTkFrame(
                    list_card, fg_color=COLORS["surface"],
                    corner_radius=10, border_width=1, border_color=COLORS["rule"],
                )
                row.pack(fill="x", padx=12, pady=6)
                priority_tone = {
                    "Low": "muted", "Medium": "warning", "High": "bad",
                }[task["priority"]]
                ctk.CTkFrame(
                    row, width=8, fg_color=(
                        COLORS["bad"] if task["priority"] == "High"
                        else COLORS["warning"] if task["priority"] == "Medium"
                        else COLORS["muted"]
                    ), corner_radius=4,
                ).pack(side="left", fill="y", padx=(8, 10), pady=10)
                text = ctk.CTkFrame(row, fg_color="transparent")
                text.pack(side="left", fill="x", expand=True, pady=10)
                ctk.CTkLabel(
                    text, text=task["title"], text_color=COLORS["ink"],
                    font=font(14, "bold"),
                ).pack(anchor="w")
                deadline = (
                    task["deadline"].strftime("%d %b %Y · %H:%M")
                    if task["deadline"] else "No deadline"
                )
                estimated = (
                    f"{task['estimated_minutes']} min"
                    if task["estimated_minutes"] else "No estimate"
                )
                ctk.CTkLabel(
                    text,
                    text=f"{task['category']}   ·   {deadline}   ·   {estimated}",
                    text_color=COLORS["muted"], font=font(11),
                ).pack(anchor="w", pady=(3, 0))

                if task["category"] != "Uncategorized":
                    category_badge = ctk.CTkFrame(
                        row,
                        fg_color=COLORS["surface_alt"],
                        corner_radius=12,
                        border_width=1,
                        border_color=task["category_color"] or COLORS["rule"],
                        height=26,
                    )
                    category_badge.pack(side="right", padx=4, pady=12)
                    ctk.CTkFrame(
                        category_badge,
                        width=8,
                        height=8,
                        corner_radius=4,
                        fg_color=task["category_color"] or COLORS["muted"],
                    ).pack(side="left", padx=(8, 5), pady=9)
                    ctk.CTkLabel(
                        category_badge,
                        text=task["category"],
                        text_color=COLORS["ink"],
                        font=font(11, "bold"),
                        height=20,
                    ).pack(side="left", padx=(0, 8), pady=3)

                Badge(row, task["priority"], priority_tone).pack(
                    side="right", padx=(4, 10), pady=12,
                )
                task_status = ctk.CTkComboBox(
                    row, values=["Pending", "In Progress", "Completed"],
                    width=142, height=34, state="readonly",
                )
                task_status.set(task["status"])
                task_status.configure(
                    command=lambda value, tid=task["task_id"]: self.set_status(tid, value),
                )
                task_status.pack(side="right", padx=4, pady=12)
                IconButton(
                    row, "⋯",
                    lambda t=task: self.open_editor(t),
                ).pack(side="right", padx=(4, 8), pady=12)

        search.bind_key(render)
        def filter_status(value):
            self._status_filter = value
            render()

        status.configure(command=filter_status)
        priority.configure(command=render)
        category.configure(command=render)
        sort.configure(command=render)
        render()

    def set_status(self, task_id, status):
        try:
            self.app.db.set_task_status(task_id, status)
            self.refresh()
        except (DatabaseError, ValueError) as exc:
            messagebox.showerror("Task error", str(exc))

    def open_category_manager(self):
        open_category_manager(self)

    def open_editor(self, task=None):
        dialog = ctk.CTkToplevel(self)
        dialog.title("Task details")
        dialog.geometry("620x620")
        dialog.minsize(560, 560)
        dialog.transient(self.winfo_toplevel())
        dialog.grab_set()
        dialog.configure(fg_color=COLORS["bg"])

        header = PageHeader(dialog, "Edit task" if task else "New task",
                            "All fields are saved to your MINDSPACE database.")
        header.pack(fill="x", padx=22, pady=(18, 10))
        body = Card(dialog)
        body.pack(fill="both", expand=True, padx=18, pady=(0, 12))

        ctk.CTkLabel(body, text="Title", text_color=COLORS["muted"],
                     font=font(11, "bold")).pack(anchor="w", padx=18, pady=(16, 4))
        title = ctk.CTkEntry(body, height=42, border_color=COLORS["rule"])
        title.pack(fill="x", padx=18)
        ctk.CTkLabel(body, text="Description", text_color=COLORS["muted"],
                     font=font(11, "bold")).pack(anchor="w", padx=18, pady=(12, 4))
        description = ctk.CTkTextbox(
            body, height=90, fg_color=COLORS["surface"],
            border_width=1, border_color=COLORS["rule"],
        )
        description.pack(fill="x", padx=18)

        grid = ctk.CTkFrame(body, fg_color="transparent")
        grid.pack(fill="x", padx=18, pady=12)
        grid.grid_columnconfigure((0, 1), weight=1)
        try:
            categories = self.app.db.get_categories()
        except DatabaseError as exc:
            categories = []
            messagebox.showerror("Database error", str(exc))
        category_values = ["Uncategorized"] + [c.name for c in categories]
        category_map = {c.name: c.category_id for c in categories}
        category_color_map = {c.name: c.color for c in categories}

        ctk.CTkLabel(grid, text="Category", text_color=COLORS["muted"]).grid(
            row=0, column=0, sticky="w", pady=(0, 4))
        category_picker = ctk.CTkFrame(grid, fg_color="transparent")
        category_picker.grid(row=1, column=0, sticky="ew", padx=(0, 6))
        category_picker.grid_columnconfigure(0, weight=1)
        category = ctk.CTkComboBox(category_picker, values=category_values, height=38)
        category.set("Uncategorized")
        category.grid(row=0, column=0, sticky="ew")
        category_color_marker = ctk.CTkFrame(
            category_picker, width=14, height=14, corner_radius=7,
            fg_color=COLORS["rule"],
        )
        category_color_marker.grid(row=0, column=1, padx=(8, 4))

        def update_category_color(_value=None):
            category_color_marker.configure(
                fg_color=category_color_map.get(category.get(), COLORS["rule"]),
            )

        category.configure(command=update_category_color)
        ctk.CTkLabel(grid, text="Priority", text_color=COLORS["muted"]).grid(
            row=0, column=1, sticky="w", pady=(0, 4))
        priority = ctk.CTkComboBox(grid, values=["Low", "Medium", "High"])
        priority.set("Medium")
        priority.grid(row=1, column=1, sticky="ew", padx=(6, 0))

        ctk.CTkLabel(grid, text="Status", text_color=COLORS["muted"]).grid(
            row=2, column=0, sticky="w", pady=(12, 4))
        status = ctk.CTkComboBox(
            grid, values=["Pending", "In Progress", "Completed"])
        status.set("Pending")
        status.grid(row=3, column=0, sticky="ew", padx=(0, 6))
        ctk.CTkLabel(grid, text="Estimated minutes", text_color=COLORS["muted"]).grid(
            row=2, column=1, sticky="w", pady=(12, 4))
        estimated = ctk.CTkEntry(grid, height=38)
        estimated.grid(row=3, column=1, sticky="ew", padx=(6, 0))

        ctk.CTkLabel(
            body, text="Deadline", text_color=COLORS["muted"],
            font=font(11, "bold"),
        ).pack(anchor="w", padx=18, pady=(0, 4))
        deadline_row = ctk.CTkFrame(body, fg_color="transparent")
        deadline_row.pack(fill="x", padx=18, pady=(0, 10))
        deadline_row.grid_columnconfigure(0, weight=1)
        deadline_row.grid_columnconfigure(1, weight=1)
        deadline_date = {"value": task["deadline"].date() if task and task["deadline"] else None}
        deadline_time = {
            "value": (
                (task["deadline"].hour, task["deadline"].minute)
                if task and task["deadline"] else None
            )
        }
        date_button = SecondaryButton(deadline_row, "Choose date")
        date_button.grid(row=0, column=0, sticky="ew", padx=(0, 5))
        time_button = SecondaryButton(deadline_row, "Choose time")
        time_button.grid(row=0, column=1, sticky="ew", padx=(5, 0))

        def update_deadline_labels():
            selected_date = deadline_date["value"]
            date_button.configure(
                text=selected_date.strftime("%a, %d %b %Y")
                if selected_date else "Choose date",
            )
            selected_time = deadline_time["value"]
            time_button.configure(
                text=f"{selected_time[0]:02d}:{selected_time[1]:02d}"
                if selected_time else "Choose time",
            )

        def choose_date():
            DatePickerDialog(
                date_button,
                selected_date=deadline_date["value"],
                on_select=set_deadline_date,
            )

        def set_deadline_date(value):
            deadline_date["value"] = value
            if value is None:
                deadline_time["value"] = None
            update_deadline_labels()

        def choose_time():
            TimePickerDialog(
                time_button,
                selected_time=deadline_time["value"],
                on_select=set_deadline_time,
            )

        def set_deadline_time(value):
            deadline_time["value"] = value
            update_deadline_labels()

        date_button.configure(command=choose_date)
        time_button.configure(command=choose_time)
        update_deadline_labels()

        if task:
            title.insert(0, task["title"])
            description.insert("1.0", task["description"])
            category.set(task["category"])
            priority.set(task["priority"])
            status.set(task["status"])
            if task["estimated_minutes"]:
                estimated.insert(0, str(task["estimated_minutes"]))
        update_category_color()

        def parse_deadline():
            selected_date = deadline_date["value"]
            selected_time = deadline_time["value"]
            if selected_date is None:
                if selected_time is not None:
                    raise ValueError("Choose a date before setting a deadline time.")
                return None
            hour, minute = selected_time or (0, 0)
            return datetime.combine(
                selected_date, datetime.min.time().replace(hour=hour, minute=minute),
            )

        def save():
            try:
                category_id = (
                    category_map.get(category.get())
                    if category.get() != "Uncategorized" else None
                )
                minutes = estimated.get().strip() or None
                self.app.db.save_task({
                    "title": title.get(),
                    "description": description.get("1.0", "end").strip(),
                    "category_id": category_id,
                    "priority": priority.get(),
                    "status": status.get(),
                    "deadline": parse_deadline(),
                    "estimated_minutes": minutes,
                }, task["task_id"] if task else None)
                dialog.destroy()
                self.refresh()
            except (DatabaseError, ValueError) as exc:
                messagebox.showerror("Task error", str(exc))

        def delete():
            if task:
                confirm = ConfirmDialog(
                    dialog, "Delete task",
                    f'Delete "{task["title"]}"? This cannot be undone.',
                )
                dialog.wait_window(confirm)
                if confirm.result:
                    try:
                        self.app.db.delete_task(task["task_id"])
                        dialog.destroy()
                        self.refresh()
                    except (DatabaseError, ValueError) as exc:
                        messagebox.showerror("Task error", str(exc))

        actions = ctk.CTkFrame(body, fg_color="transparent")
        actions.pack(fill="x", padx=18, pady=(6, 16))
        if task:
            ctk.CTkButton(
                actions, text="Delete", command=delete,
                fg_color="transparent", hover_color=COLORS["bad_soft"],
                text_color=COLORS["bad"], border_width=1,
                border_color=COLORS["bad"], height=38,
            ).pack(side="left")
        SecondaryButton(actions, "Cancel", dialog.destroy).pack(
            side="right", padx=(8, 0),
        )
        PrimaryButton(actions, "Save task", save).pack(side="right")
