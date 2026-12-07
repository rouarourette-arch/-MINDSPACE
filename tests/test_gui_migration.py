import unittest
from datetime import date
from unittest.mock import patch

import main
from backend.services.category_defaults import CATEGORY_COLOR_PALETTE
from frontend.components.ui_components import DatePickerDialog, TimePickerDialog


class CustomTkinterMigrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = main.MindspaceApp()
        cls.app.withdraw()

    @classmethod
    def tearDownClass(cls):
        cls.app.destroy()

    def test_application_launches(self):
        self.app.update_idletasks()
        self.assertTrue(self.app.winfo_exists())

    def test_navigation_renders_all_pages(self):
        for page_name in (
            "welcome", "tasks", "planner", "focus",
            "quiz", "dashboard", "progress",
        ):
            with self.subTest(page=page_name):
                self.app.show(page_name)
                self.app.update_idletasks()
                self.assertIsNotNone(self.app.current_page)

    def test_window_can_resize(self):
        self.app.deiconify()
        self.app.geometry("820x600")
        self.app.update_idletasks()
        self.app.geometry("1100x760")
        self.app.update_idletasks()
        self.app.withdraw()

    def test_date_picker_navigates_and_returns_selected_day(self):
        selected = []
        picker = DatePickerDialog(self.app, on_select=selected.append)
        original_month = (picker.year, picker.month)
        picker.next_month()
        self.assertNotEqual((picker.year, picker.month), original_month)
        picker.previous_month()
        self.assertEqual((picker.year, picker.month), original_month)
        chosen = date(picker.year, picker.month, 15)
        picker.select_date(chosen)
        self.assertEqual(selected, [chosen])

    def test_time_picker_returns_hour_and_minute(self):
        selected = []
        picker = TimePickerDialog(self.app, on_select=selected.append)
        picker.hour_picker.set("17")
        picker.minute_picker.set("42")
        picker.select_time()
        self.assertEqual(selected, [(17, 42)])

    def test_category_manager_color_swatches_and_color_dialog(self):
        self.app.show("tasks")
        page = self.app.current_page
        page.open_category_manager()

        def descendants(widget):
            for child in widget.winfo_children():
                yield child
                yield from descendants(child)

        dialog = next(
            widget for widget in descendants(page)
            if isinstance(widget, main.ctk.CTkToplevel)
            and widget.title() == "Manage categories"
        )
        widgets = list(descendants(dialog))
        color_entry = next(
            widget for widget in widgets
            if isinstance(widget, main.ctk.CTkEntry)
            and widget.cget("placeholder_text") == "Auto-assign if left blank"
        )
        swatch = next(
            widget for widget in widgets
            if isinstance(widget, main.ctk.CTkButton)
            and widget.cget("text") == ""
            and widget.cget("fg_color") == CATEGORY_COLOR_PALETTE[0]
        )
        swatch.invoke()
        self.assertEqual(color_entry.get(), CATEGORY_COLOR_PALETTE[0])

        custom_button = next(
            widget for widget in widgets
            if isinstance(widget, main.ctk.CTkButton)
            and widget.cget("text") == "Choose custom color…"
        )
        with patch(
            "frontend.modules.categories.category_manager.colorchooser.askcolor",
            return_value=((171, 205, 239), "#ABCDEF"),
        ) as ask_color:
            custom_button.invoke()
        ask_color.assert_called_once()
        self.assertEqual(color_entry.get(), "#ABCDEF")
        dialog.destroy()

    def test_task_status_selector_and_filter_retain_supported_values(self):
        task_id = self.app.db.save_task({
            "title": "__gui_status_selector_test__",
            "description": "",
            "category_id": None,
            "priority": "Medium",
            "deadline": None,
            "status": "Pending",
            "estimated_minutes": None,
        })
        try:
            self.app.show("tasks")
            page = self.app.current_page
            page.refresh()

            def descendants(widget):
                for child in widget.winfo_children():
                    yield child
                    yield from descendants(child)

            combos = [
                widget for widget in descendants(page)
                if isinstance(widget, main.ctk.CTkComboBox)
            ]
            supported_statuses = ["Pending", "In Progress", "Completed"]
            task_title = next(
                widget for widget in descendants(page)
                if isinstance(widget, main.ctk.CTkLabel)
                and widget.cget("text") == "__gui_status_selector_test__"
            )
            task_row = task_title.master.master
            task_selector = next(
                widget for widget in task_row.winfo_children()
                if isinstance(widget, main.ctk.CTkComboBox)
                and list(widget.cget("values")) == supported_statuses
            )
            self.assertEqual(task_selector.get(), "Pending")
            page._status_filter = "In Progress"
            page.refresh()
            combos = [
                widget for widget in descendants(page)
                if isinstance(widget, main.ctk.CTkComboBox)
            ]
            filter_selector = next(
                widget for widget in combos
                if list(widget.cget("values"))[0] == "All statuses"
            )
            self.assertEqual(filter_selector.get(), "In Progress")
        finally:
            self.app.db.delete_task(task_id)

    def test_planner_all_views_render(self):
        self.app.show("planner")
        page = self.app.current_page
        for view in ("day", "week", "month"):
            with self.subTest(view=view):
                page.set_view(view)
                self.app.update_idletasks()
                self.assertEqual(page.view, view)

    def test_focus_timer_pause_resume_reset_state(self):
        self.app.show("focus")
        self.app.focus_store.start("__gui_timer_test__", 1)
        try:
            self.app.pause_focus()
            self.assertTrue(self.app.focus_paused)
            self.assertGreaterEqual(self.app.focus_paused_remaining, 0)
            self.app.resume_focus()
            self.assertFalse(self.app.focus_paused)
            self.app.reset_focus()
            self.assertIsNone(self.app.focus_store.active)
        finally:
            self.app.reset_focus()

    def test_quiz_answer_submission_and_correct_score(self):
        self.app.start_quiz("math")
        run = self.app.run
        initial_index = run.index
        correct_index = next(
            index for index, choice in enumerate(run.question.choices)
            if choice.correct
        )
        run.select(correct_index)
        self.assertTrue(run.validate())
        self.assertTrue(run.validated)

        before = run.correct
        run.select(0)
        self.assertEqual(run.correct, before)
        self.assertEqual(run.index, initial_index)

    def test_quiz_incorrect_answer_is_registered(self):
        self.app.start_quiz("math")
        run = self.app.run
        wrong_index = next(
            index for index, choice in enumerate(run.question.choices)
            if not choice.correct
        )
        run.select(wrong_index)
        self.assertFalse(run.validate())
        self.assertEqual(run.correct, 0)

    def test_quiz_cannot_advance_without_answer(self):
        self.app.start_quiz("math")
        run = self.app.run
        initial_index = run.index
        self.app.next_question()
        self.assertEqual(run.index, initial_index)
        self.assertFalse(run.finished)

    def test_quiz_complete_and_save_once(self):
        with patch.object(self.app.store, "add") as add_result, patch.object(
            self.app.db, "record_quiz_result"
        ) as record_result:
            self.app.start_quiz("math")
            run = self.app.run
            while not run.finished:
                correct_index = next(
                    index for index, choice in enumerate(run.question.choices)
                    if choice.correct
                )
                run.select(correct_index)
                self.assertTrue(run.validate())
                self.app.next_question()
                run = self.app.run
                if run is None:
                    break

            self.assertIsNotNone(self.app.quiz_result)
            self.assertEqual(
                self.app.quiz_result["attempt"].correct,
                self.app.quiz_result["attempt"].total,
            )
            add_result.assert_called_once()
            record_result.assert_called_once()


if __name__ == "__main__":
    unittest.main()
