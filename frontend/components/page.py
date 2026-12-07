import customtkinter as ctk

from frontend.components.ui_components import COLORS, PageHeader
class Page(ctk.CTkScrollableFrame):
    def __init__(self, parent, app):
        super().__init__(
            parent, fg_color=COLORS["bg"], corner_radius=0,
            scrollbar_button_color=COLORS["rule"],
            scrollbar_button_hover_color=COLORS["accent_soft"],
        )
        self.app = app
        self.grid_columnconfigure(0, weight=1)

    def refresh(self):
        pass

    def header(self, title, subtitle=""):
        header = PageHeader(self, title, subtitle)
        header.grid(row=0, column=0, sticky="ew", padx=32, pady=(26, 18))
        return header
