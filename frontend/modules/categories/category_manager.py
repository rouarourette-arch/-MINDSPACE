from tkinter import colorchooser, messagebox

import customtkinter as ctk

from backend.services.category_defaults import CATEGORY_COLOR_PALETTE
from backend.services.database_service import DatabaseError
from frontend.components.ui_components import (
    COLORS, Card, ConfirmDialog, PageHeader, PrimaryButton, SecondaryButton,
    font,
)


def open_category_manager(self):
    dialog = ctk.CTkToplevel(self)
    dialog.title("Manage categories")
    dialog.geometry("560x610")
    dialog.minsize(520, 570)
    dialog.transient(self.winfo_toplevel())
    dialog.grab_set()
    dialog.configure(fg_color=COLORS["bg"])

    PageHeader(
        dialog, "Categories",
        "Create categories and choose a color for task cards.",
    ).pack(fill="x", padx=20, pady=(16, 10))

    form = Card(dialog)
    form.pack(fill="x", padx=16, pady=(0, 10))
    ctk.CTkLabel(
        form, text="Name", text_color=COLORS["muted"],
        font=font(11, "bold"),
    ).grid(row=0, column=0, padx=12, pady=(12, 4), sticky="w")
    ctk.CTkLabel(
        form, text="Color (optional HEX)",
        text_color=COLORS["muted"],
        font=font(11, "bold"),
    ).grid(row=0, column=1, padx=12, pady=(12, 4), sticky="w")
    name_entry = ctk.CTkEntry(form, height=38, placeholder_text="Category name")
    name_entry.grid(row=1, column=0, padx=12, pady=(0, 12), sticky="ew")
    color_entry = ctk.CTkEntry(
        form, height=38, placeholder_text="Auto-assign if left blank",
    )
    color_entry.grid(row=1, column=1, padx=12, pady=(0, 8), sticky="ew")
    form.grid_columnconfigure((0, 1), weight=1)

    palette = ctk.CTkFrame(form, fg_color="transparent")
    palette.grid(row=2, column=0, columnspan=2, sticky="ew", padx=12, pady=(0, 6))
    swatches = {}
    preview = ctk.CTkFrame(
        form, width=22, height=22, corner_radius=11,
        fg_color=COLORS["surface_alt"],
        border_width=1, border_color=COLORS["rule"],
    )
    preview.grid(row=3, column=1, sticky="e", padx=12, pady=(0, 8))
    ctk.CTkLabel(
        form, text="Choose a swatch, pick a custom color, or leave blank for automatic assignment.",
        text_color=COLORS["muted"], font=font(10),
    ).grid(row=3, column=0, sticky="w", padx=12, pady=(0, 8))

    def set_category_color(color):
        color_entry.delete(0, "end")
        if color:
            color_entry.insert(0, color.upper())
        preview.configure(
            fg_color=color.upper() if color else COLORS["surface_alt"],
        )
        for value, swatch in swatches.items():
            swatch.configure(
                border_width=3 if value == (color or "").upper() else 1,
                border_color=COLORS["ink"] if value == (color or "").upper()
                else COLORS["rule"],
            )

    def update_manual_color(_event=None):
        raw_color = color_entry.get().strip()
        if not raw_color:
            preview.configure(fg_color=COLORS["surface_alt"])
            return
        try:
            valid_color = self.app.db.validate_category_color(raw_color)
        except ValueError:
            preview.configure(fg_color=COLORS["surface_alt"])
            return
        preview.configure(fg_color=valid_color)
        for value, swatch in swatches.items():
            swatch.configure(
                border_width=3 if value == valid_color else 1,
                border_color=COLORS["ink"] if value == valid_color
                else COLORS["rule"],
            )

    def choose_custom_color():
        initial = color_entry.get().strip() or COLORS["accent"]
        _, selected = colorchooser.askcolor(
            color=initial, parent=dialog, title="Choose category color",
        )
        if selected:
            set_category_color(selected)

    for index, value in enumerate(CATEGORY_COLOR_PALETTE):
        swatch = ctk.CTkButton(
            palette, text="", width=32, height=28,
            fg_color=value, hover_color=value,
            border_width=1, border_color=COLORS["rule"],
            corner_radius=6,
            command=lambda color=value: set_category_color(color),
        )
        swatch.grid(row=index // 7, column=index % 7, padx=4, pady=3)
        swatches[value] = swatch
    color_entry.bind("<KeyRelease>", update_manual_color)

    color_actions = ctk.CTkFrame(form, fg_color="transparent")
    color_actions.grid(row=4, column=0, columnspan=2, sticky="ew", padx=12, pady=(0, 8))
    SecondaryButton(
        color_actions, "Choose custom color…", choose_custom_color,
    ).pack(side="left")
    SecondaryButton(
        color_actions, "Auto", lambda: set_category_color(None),
    ).pack(side="left", padx=8)

    list_card = Card(dialog)
    list_card.pack(fill="both", expand=True, padx=16, pady=(0, 16))

    editing = {"id": None}

    def reset_form():
        editing["id"] = None
        name_entry.delete(0, "end")
        set_category_color(None)
        save_button.configure(text="Create category")

    def save_category():
        try:
            if editing["id"] is None:
                self.app.db.add_category(
                    name_entry.get(), color_entry.get().strip() or None,
                )
            else:
                self.app.db.update_category(
                    editing["id"], name_entry.get(),
                    color_entry.get().strip() or None,
                )
            reset_form()
            render_categories()
        except (DatabaseError, ValueError) as exc:
            messagebox.showerror("Category error", str(exc))

    def edit_category(category):
        editing["id"] = category.category_id
        name_entry.delete(0, "end")
        name_entry.insert(0, category.name)
        set_category_color(category.color)
        save_button.configure(text="Save changes")

    def delete_category(category):
        confirm = ConfirmDialog(
            dialog, "Delete category",
            f'Delete "{category.name}"? Its tasks will become uncategorized.',
        )
        dialog.wait_window(confirm)
        if confirm.result:
            try:
                self.app.db.delete_category(category.category_id)
                if editing["id"] == category.category_id:
                    reset_form()
                render_categories()
            except (DatabaseError, ValueError) as exc:
                messagebox.showerror("Category error", str(exc))

    def render_categories():
        for widget in list_card.winfo_children():
            widget.destroy()
        try:
            categories = self.app.db.get_categories()
        except DatabaseError as exc:
            ctk.CTkLabel(
                list_card, text=str(exc), text_color=COLORS["bad"],
            ).pack(padx=12, pady=12)
            return
        if not categories:
            ctk.CTkLabel(
                list_card, text="No categories yet.",
                text_color=COLORS["muted"],
            ).pack(padx=12, pady=12)
            return
        for category in categories:
            row = ctk.CTkFrame(
                list_card, fg_color=COLORS["surface_alt"],
                corner_radius=8,
            )
            row.pack(fill="x", padx=10, pady=5)
            ctk.CTkFrame(
                row, width=14, height=14, corner_radius=7,
                fg_color=category.color,
            ).pack(side="left", padx=(10, 8), pady=12)
            ctk.CTkLabel(
                row, text=category.name, text_color=COLORS["ink"],
                font=font(13, "bold"),
            ).pack(side="left", pady=12)
            SecondaryButton(
                row, "Delete",
                lambda c=category: delete_category(c),
            ).pack(side="right", padx=5, pady=8)
            SecondaryButton(
                row, "Edit",
                lambda c=category: edit_category(c),
            ).pack(side="right", padx=5, pady=8)

    save_button = PrimaryButton(
        form, "Create category", save_category,
    )
    save_button.grid(row=5, column=0, columnspan=2, pady=(0, 12), padx=12)
    render_categories()
