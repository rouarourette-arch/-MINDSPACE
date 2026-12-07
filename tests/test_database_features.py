import unittest
from datetime import datetime, timedelta
from unittest.mock import patch

from backend.services.database_service import DatabaseService
from backend.services.database_service import DatabaseError
from backend.services.category_defaults import DEFAULT_CATEGORIES
from backend.database.connection import SessionLocal
from backend.models.category_model import Category
from backend.models.focus_session_model import FocusSession
from backend.models.quiz_model import Quiz
from backend.models.quiz_result_model import QuizResult
from backend.models.task_model import Task
from backend.models.user_model import User
import backend.models.relationships


class DatabaseFeatureTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.db = DatabaseService()

    def test_database_available(self):
        self.assertTrue(self.db.available())

    def test_task_crud_and_status(self):
        task_id = self.db.save_task({
            "title": "__mindspace_unittest_task__",
            "description": "Temporary database test task",
            "category_id": None,
            "priority": "High",
            "deadline": None,
            "status": "Pending",
            "estimated_minutes": 30,
        })
        try:
            tasks = self.db.get_tasks()
            created = next(t for t in tasks if t["task_id"] == task_id)
            self.assertEqual(created["title"], "__mindspace_unittest_task__")
            self.db.set_task_status(task_id, "Completed")
            completed = next(t for t in self.db.get_tasks() if t["task_id"] == task_id)
            self.assertEqual(completed["status"], "Completed")
        finally:
            self.db.delete_task(task_id)

    def test_task_status_transitions_persist_and_update_dashboard(self):
        baseline = self.db.dashboard("Daily")["status_values"]
        task_id = self.db.save_task({
            "title": "__mindspace_status_transition_test__",
            "description": "",
            "category_id": None,
            "priority": "Medium",
            "deadline": None,
            "status": "Pending",
            "estimated_minutes": None,
        })
        try:
            self.db.set_task_status(task_id, "In Progress")
            in_progress = next(
                task for task in self.db.get_tasks()
                if task["task_id"] == task_id
            )
            self.assertEqual(in_progress["status"], "In Progress")

            self.db.set_task_status(task_id, "Completed")
            completed = next(
                task for task in DatabaseService().get_tasks()
                if task["task_id"] == task_id
            )
            self.assertEqual(completed["status"], "Completed")
            self.assertIsNotNone(completed["completed_at"])
            self.assertEqual(
                self.db.dashboard("Daily")["status_values"],
                [baseline[0], baseline[1], baseline[2] + 1],
            )

            self.db.set_task_status(task_id, "Pending")
            pending = next(
                task for task in self.db.get_tasks()
                if task["task_id"] == task_id
            )
            self.assertEqual(pending["status"], "Pending")
            self.assertIsNone(pending["completed_at"])
            self.assertEqual(
                self.db.dashboard("Daily")["status_values"],
                [baseline[0] + 1, baseline[1], baseline[2]],
            )
            with self.assertRaises(ValueError):
                self.db.set_task_status(task_id, "Blocked")
            unchanged = next(
                task for task in self.db.get_tasks()
                if task["task_id"] == task_id
            )
            self.assertEqual(unchanged["status"], "Pending")
        finally:
            self.db.delete_task(task_id)

    def test_task_deadline_create_edit_and_reload(self):
        created_deadline = datetime(2031, 4, 17, 9, 35)
        updated_deadline = datetime(2031, 5, 2, 17, 42)
        task_id = self.db.save_task({
            "title": "__mindspace_deadline_test__",
            "description": "",
            "category_id": None,
            "priority": "Medium",
            "deadline": created_deadline,
            "status": "Pending",
            "estimated_minutes": None,
        })
        try:
            created = next(
                item for item in self.db.get_tasks()
                if item["task_id"] == task_id
            )
            self.assertEqual(created["deadline"], created_deadline)

            self.db.save_task({
                "title": "__mindspace_deadline_test__",
                "description": "edited deadline",
                "category_id": None,
                "priority": "High",
                "deadline": updated_deadline,
                "status": "In Progress",
                "estimated_minutes": None,
            }, task_id)
            reloaded = next(
                item for item in self.db.get_tasks()
                if item["task_id"] == task_id
            )
            self.assertEqual(reloaded["deadline"], updated_deadline)
        finally:
            self.db.delete_task(task_id)

    def test_category_create(self):
        category_id = self.db.add_category(
            "__mindspace_unittest_category__", "#123456"
        )
        try:
            self.assertIsInstance(category_id, int)
            names = [category.name for category in self.db.get_categories()]
            self.assertIn("__mindspace_unittest_category__", names)
            created = next(
                category for category in self.db.get_categories()
                if category.category_id == category_id
            )
            self.assertEqual(created.color, "#123456")
            self.assertIsNotNone(created.created_at)
        finally:
            self.db.delete_category(category_id)

    def test_default_categories_are_idempotent_and_keep_custom_categories(self):
        custom_id = self.db.add_category("__preserved_custom_category__", "#123456")
        try:
            self.db.ensure_default_categories()
            restarted = DatabaseService()
            categories = restarted.get_categories()
            names = [category.name.casefold() for category in categories]
            for name, _ in DEFAULT_CATEGORIES:
                self.assertIn(name.casefold(), names)
                self.assertEqual(names.count(name.casefold()), 1)
            self.assertIn("__preserved_custom_category__", names)
        finally:
            self.db.delete_category(custom_id)

    def test_category_auto_colors_are_distinct_and_hex_is_validated(self):
        first_id = self.db.add_category("__auto_color_first__")
        second_id = self.db.add_category("__auto_color_second__")
        try:
            categories = {
                category.category_id: category
                for category in self.db.get_categories()
            }
            self.assertNotEqual(
                categories[first_id].color,
                categories[second_id].color,
            )
            self.assertEqual(
                self.db.validate_category_color("#ab12ef"), "#AB12EF",
            )
            for invalid in ("#123", "#GGGGGG", "1234567"):
                with self.subTest(color=invalid):
                    with self.assertRaises(ValueError):
                        self.db.validate_category_color(invalid)
        finally:
            self.db.delete_category(first_id)
            self.db.delete_category(second_id)

    def test_category_edit_duplicate_assignment_and_persistence(self):
        first_id = self.db.add_category("__category_first__", "#112233")
        second_id = self.db.add_category("__category_second__", "#445566")
        task_id = None
        try:
            task_id = self.db.save_task({
                "title": "__category_assignment_test__",
                "description": "",
                "category_id": first_id,
                "priority": "Medium",
                "deadline": None,
                "status": "Pending",
                "estimated_minutes": 25,
            })
            assigned = next(
                task for task in self.db.get_tasks()
                if task["task_id"] == task_id
            )
            self.assertEqual(assigned["category"], "__category_first__")
            self.assertEqual(assigned["category_color"], "#112233")

            self.db.save_task({
                "title": "__category_assignment_test__",
                "description": "updated category",
                "category_id": second_id,
                "priority": "High",
                "deadline": None,
                "status": "In Progress",
                "estimated_minutes": 40,
            }, task_id)
            updated = next(
                task for task in self.db.get_tasks()
                if task["task_id"] == task_id
            )
            self.assertEqual(updated["category"], "__category_second__")
            self.assertEqual(updated["category_color"], "#445566")

            self.db.update_category(first_id, "__category_renamed__", "#ABCDEF")
            renamed = next(
                category for category in self.db.get_categories()
                if category.category_id == first_id
            )
            self.assertEqual(renamed.name, "__category_renamed__")
            self.assertEqual(renamed.color, "#ABCDEF")

            with self.assertRaises(ValueError):
                self.db.update_category(
                    first_id, "__category_second__", "#000000"
                )
        finally:
            if task_id is not None:
                self.db.delete_task(task_id)
            self.db.delete_category(first_id)
            self.db.delete_category(second_id)

    def test_delete_category_makes_task_uncategorized(self):
        category_id = self.db.add_category("__category_delete_test__", "#778899")
        task_id = self.db.save_task({
            "title": "__category_delete_task__",
            "description": "",
            "category_id": category_id,
            "priority": "Low",
            "deadline": None,
            "status": "Pending",
            "estimated_minutes": None,
        })
        try:
            self.db.delete_category(category_id)
            task = next(
                item for item in self.db.get_tasks()
                if item["task_id"] == task_id
            )
            self.assertIsNone(task["category_id"])
            self.assertEqual(task["category"], "Uncategorized")
            self.assertIsNone(task["category_color"])
        finally:
            self.db.delete_task(task_id)

    def test_task_without_category(self):
        task_id = self.db.save_task({
            "title": "__uncategorized_task_test__",
            "description": "",
            "category_id": None,
            "priority": "Low",
            "deadline": None,
            "status": "Pending",
            "estimated_minutes": None,
        })
        try:
            task = next(
                item for item in self.db.get_tasks()
                if item["task_id"] == task_id
            )
            self.assertIsNone(task["category_id"])
            self.assertEqual(task["category"], "Uncategorized")
            self.assertIsNone(task["category_color"])
        finally:
            self.db.delete_task(task_id)

    def test_dashboard_periods_and_empty_data(self):
        for period in ("Daily", "Weekly", "Monthly"):
            data = self.db.dashboard(period)
            self.assertIn(data["tasks"]["percentage"], range(101))
            self.assertGreaterEqual(data["planned_minutes"], 0)
            self.assertGreaterEqual(data["actual_minutes"], 0)
            self.assertEqual(len(data["status_values"]), 3)

    def test_complete_old_task_and_reopen(self):
        task_id = self.db.save_task({
            "title": "__mindspace_completion_test__",
            "description": "",
            "category_id": None,
            "priority": "Medium",
            "deadline": None,
            "status": "Pending",
            "estimated_minutes": 20,
        })
        session = SessionLocal()
        try:
            task = session.query(Task).filter(Task.task_id == task_id).first()
            task.created_at = datetime.now() - timedelta(days=30)
            session.commit()
        finally:
            session.close()
        self.db.set_task_status(task_id, "Completed")
        session = SessionLocal()
        try:
            task = session.query(Task).filter(Task.task_id == task_id).first()
            self.assertIsNotNone(task.completed_at)
        finally:
            session.close()
        self.db.set_task_status(task_id, "Pending")
        session = SessionLocal()
        try:
            task = session.query(Task).filter(Task.task_id == task_id).first()
            self.assertIsNone(task.completed_at)
        finally:
            session.close()
        self.db.delete_task(task_id)

    def test_period_boundaries_and_month_lengths(self):
        feb = datetime(2024, 2, 15, 12, 30)
        start, end = self.db.period_bounds("Monthly", feb)
        self.assertEqual(start, datetime(2024, 2, 1))
        self.assertEqual(end, feb)
        monday = datetime(2026, 12, 9, 12, 30)
        start, _ = self.db.period_bounds("Weekly", monday)
        self.assertEqual(start, datetime(2026, 12, 7))
        start, end = self.db.period_bounds("Daily", monday)
        self.assertEqual(start, datetime(2026, 12, 9))
        self.assertEqual(end, monday)

        leap_labels = self.db.period_bounds("Monthly", datetime(2024, 2, 29, 8))
        self.assertEqual(leap_labels[0].day, 1)

    def test_category_name_and_ownership_validation(self):
        with self.assertRaises(ValueError):
            self.db.add_category("x" * 101)

        session = SessionLocal()
        other = None
        category = None
        try:
            other = User(
                username="__other_category_owner__",
                email="__other_category_owner__@local",
                password_hash="test",
            )
            session.add(other)
            session.flush()
            category = Category(user_id=other.user_id, name="__foreign_category__")
            session.add(category)
            session.commit()
            session.refresh(category)
        finally:
            session.close()

        with self.assertRaises(ValueError):
            self.db.save_task({
                "title": "__foreign_category_task__",
                "description": "",
                "category_id": category.category_id,
                "priority": "Low",
                "deadline": None,
                "status": "Pending",
                "estimated_minutes": 15,
            })

        session = SessionLocal()
        try:
            session.delete(session.query(Category).filter(
                Category.category_id == category.category_id).first())
            session.delete(session.query(User).filter(
                User.user_id == other.user_id).first())
            session.commit()
        finally:
            session.close()

    def test_invalid_duration_values(self):
        invalid = (True, 1.5, -1, 0, "1.5", "abc", [], {})
        for value in invalid:
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    self.db.validate_estimated_minutes(value)

    def test_invalid_quiz_results(self):
        with self.assertRaises(ValueError):
            self.db.record_quiz_result("Test Quiz", 1, 0)
        with self.assertRaises(ValueError):
            self.db.record_quiz_result("Test Quiz", -1, 10)
        with self.assertRaises(ValueError):
            self.db.record_quiz_result("Test Quiz", 11, 10)
        with self.assertRaises(ValueError):
            self.db.record_quiz_result("Test Quiz", 5, 10, "not-a-date")

    def test_duplicate_focus_and_quiz_records_are_prevented(self):
        start = datetime.now().replace(microsecond=0)
        end = start + timedelta(minutes=1)
        first_focus = self.db.record_focus_session(
            start, end, 1, True, "__no_task__", "focus-duplicate-test")
        second_focus = self.db.record_focus_session(
            start, end, 1, True, "__no_task__", "focus-duplicate-test")
        self.assertIsNotNone(first_focus)
        self.assertIsNone(second_focus)

        first_quiz = self.db.record_quiz_result(
            "__duplicate_quiz_test__", 7, 10, end, "quiz-duplicate-test")
        second_quiz = self.db.record_quiz_result(
            "__duplicate_quiz_test__", 7, 10, end, "quiz-duplicate-test")
        self.assertIsNotNone(first_quiz)
        self.assertIsNone(second_quiz)

        session = SessionLocal()
        try:
            session.query(FocusSession).filter(
                FocusSession.start_datetime == start,
                FocusSession.end_datetime == end,
            ).delete(synchronize_session=False)
            quiz_results = session.query(QuizResult).join(Quiz).filter(
                Quiz.title == "__duplicate_quiz_test__"
            ).all()
            for result in quiz_results:
                session.delete(result)
            session.commit()
        finally:
            session.close()

    def test_database_failure_is_reported(self):
        with patch(
            "backend.services.database_service.SessionLocal",
            side_effect=RuntimeError("connection lost"),
        ):
            with self.assertRaises(DatabaseError):
                self.db.dashboard("Daily")

    def test_empty_dashboard_data(self):
        data = self.db.dashboard("Daily")
        self.assertIn(data["tasks"]["percentage"], range(101))
        self.assertGreaterEqual(data["tasks"]["total"], 0)


if __name__ == "__main__":
    unittest.main()
