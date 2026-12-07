from datetime import datetime, timedelta
import calendar
import logging

from sqlalchemy import func
from sqlalchemy.exc import IntegrityError

from backend.services.category_defaults import (
    CATEGORY_COLOR_PALETTE,
    DEFAULT_CATEGORIES,
)
from backend.database.connection import SessionLocal
from backend.models.category_model import Category
from backend.models.enums import Priority, TaskStatus
from backend.models.focus_session_model import FocusSession
from backend.models.quiz_model import Quiz
from backend.models.quiz_result_model import QuizResult
from backend.models.task_model import Task
from backend.models.user_model import User
import backend.models.relationships  # Register SQLAlchemy relationships.


class DatabaseError(RuntimeError):
    pass


class DatabaseService:
    def __init__(self):
        self.user_id = None
        self._focus_keys = set()
        self._quiz_attempt_keys = set()
        self.last_error = None
        self._ensure_user()
        if self.user_id is not None:
            try:
                self.ensure_default_categories()
            except DatabaseError:
                self.user_id = None

    def _ensure_user(self):
        session = SessionLocal()
        try:
            user = session.query(User).filter_by(username="mindspace-local").first()
            if user is None:
                user = User(
                    username="mindspace-local",
                    email="mindspace-local@local",
                    password_hash="local-only",
                )
                session.add(user)
                session.commit()
                session.refresh(user)
            self.user_id = user.user_id
        except Exception as exc:
            session.rollback()
            self.last_error = str(exc)
            logging.error("Could not initialize MINDSPACE database user: %s", exc)
            self.user_id = None
        finally:
            session.close()

    def available(self):
        return self.user_id is not None

    def ensure_default_categories(self):
        if not self.available():
            raise DatabaseError(self.last_error or "Database unavailable.")
        session = SessionLocal()
        try:
            existing = {
                name.casefold()
                for (name,) in session.query(Category.name).filter(
                    Category.user_id == self.user_id,
                ).all()
            }
            for name, color in DEFAULT_CATEGORIES:
                if name.casefold() not in existing:
                    session.add(Category(
                        user_id=self.user_id,
                        name=name,
                        color=color,
                    ))
                    existing.add(name.casefold())
            session.commit()
        except IntegrityError as exc:
            session.rollback()
            # A second app instance may have inserted the same defaults.
            try:
                existing = {
                    name.casefold()
                    for (name,) in session.query(Category.name).filter(
                        Category.user_id == self.user_id,
                    ).all()
                }
                if all(name.casefold() in existing for name, _ in DEFAULT_CATEGORIES):
                    return
            except Exception:
                session.rollback()
            self.last_error = str(exc)
            logging.error("Could not initialize MINDSPACE default categories: %s", exc)
            raise DatabaseError("Could not initialize default categories.") from exc
        except Exception as exc:
            session.rollback()
            self.last_error = str(exc)
            logging.error("Could not initialize MINDSPACE default categories: %s", exc)
            raise DatabaseError("Could not initialize default categories.") from exc
        finally:
            session.close()

    def get_categories(self):
        if not self.available():
            raise DatabaseError(self.last_error or "Database unavailable.")
        session = SessionLocal()
        try:
            return list(session.query(Category)
                        .filter(Category.user_id == self.user_id)
                        .order_by(Category.name).all())
        except Exception as exc:
            self.last_error = str(exc)
            logging.error("Could not load MINDSPACE categories: %s", exc)
            raise DatabaseError("Could not load categories.") from exc
        finally:
            session.close()

    @staticmethod
    def validate_category_name(name):
        name = (name or "").strip()
        if not name:
            raise ValueError("Category name is required.")
        if len(name) > 100:
            raise ValueError("Category name must be 100 characters or fewer.")
        return name

    @staticmethod
    def validate_category_color(color):
        color = (color or "").strip()
        if not color:
            return None
        if len(color) != 7 or not color.startswith("#"):
            raise ValueError("Category color must use a hex value such as #7A6249.")
        try:
            int(color[1:], 16)
        except ValueError as exc:
            raise ValueError("Category color must use a valid hex value.") from exc
        return color.upper()

    def _next_category_color(self, session, exclude_category_id=None):
        query = session.query(Category.color).filter(
            Category.user_id == self.user_id,
        )
        if exclude_category_id is not None:
            query = query.filter(Category.category_id != exclude_category_id)
        used = [color.upper() for (color,) in query.all() if color]
        used_counts = {color: used.count(color) for color in CATEGORY_COLOR_PALETTE}
        return next(
            (color for color in CATEGORY_COLOR_PALETTE if color not in used),
            min(CATEGORY_COLOR_PALETTE, key=lambda color: used_counts[color]),
        )

    def add_category(self, name, color=None):
        name = self.validate_category_name(name)
        color = self.validate_category_color(color)
        if not self.available():
            raise DatabaseError(self.last_error or "Database unavailable.")
        session = SessionLocal()
        try:
            existing = session.query(Category).filter(
                Category.user_id == self.user_id,
                func.lower(Category.name) == name.lower(),
            ).first()
            if existing:
                raise ValueError("A category with this name already exists.")
            if color is None:
                color = self._next_category_color(session)
            category = Category(
                user_id=self.user_id,
                name=name,
                color=color,
            )
            session.add(category)
            session.commit()
            session.refresh(category)
            return category.category_id
        except ValueError:
            session.rollback()
            raise
        except Exception as exc:
            session.rollback()
            self.last_error = str(exc)
            logging.error("Could not save MINDSPACE category: %s", exc)
            raise DatabaseError("Could not save category.") from exc
        finally:
            session.close()

    def update_category(self, category_id, name, color=None):
        name = self.validate_category_name(name)
        color = self.validate_category_color(color)
        if not self.available():
            raise DatabaseError(self.last_error or "Database unavailable.")
        session = SessionLocal()
        try:
            category = session.query(Category).filter(
                Category.category_id == category_id,
                Category.user_id == self.user_id,
            ).first()
            if category is None:
                raise ValueError("Category no longer exists.")
            duplicate = session.query(Category).filter(
                Category.user_id == self.user_id,
                Category.category_id != category_id,
                func.lower(Category.name) == name.lower(),
            ).first()
            if duplicate:
                raise ValueError("A category with this name already exists.")
            if color is None:
                color = self._next_category_color(session, category_id)
            category.name = name
            category.color = color
            session.commit()
            session.refresh(category)
            return category.category_id
        except ValueError:
            session.rollback()
            raise
        except Exception as exc:
            session.rollback()
            self.last_error = str(exc)
            logging.error("Could not update MINDSPACE category: %s", exc)
            raise DatabaseError("Could not update category.") from exc
        finally:
            session.close()

    def delete_category(self, category_id):
        if not self.available():
            raise DatabaseError(self.last_error or "Database unavailable.")
        session = SessionLocal()
        try:
            category = session.query(Category).filter(
                Category.category_id == category_id,
                Category.user_id == self.user_id,
            ).first()
            if category is not None:
                session.delete(category)
                session.commit()
        except Exception as exc:
            session.rollback()
            self.last_error = str(exc)
            logging.error("Could not delete MINDSPACE category: %s", exc)
            raise DatabaseError("Could not delete category.") from exc
        finally:
            session.close()

    def get_tasks(self):
        if not self.available():
            raise DatabaseError(self.last_error or "Database unavailable.")
        session = SessionLocal()
        try:
            tasks = (session.query(Task)
                     .filter(Task.user_id == self.user_id)
                     .order_by(Task.created_at.desc()).all())
            return [{
                "task_id": t.task_id,
                "title": t.title,
                "description": t.description or "",
                "category_id": t.category_id,
                "category": t.category.name if t.category else "Uncategorized",
                "category_color": t.category.color if t.category else None,
                "priority": t.priority.value,
                "deadline": t.deadline,
                "status": t.status.value,
                "estimated_minutes": t.estimated_minutes,
                "created_at": t.created_at,
                "completed_at": t.completed_at,
            } for t in tasks]
        except Exception as exc:
            self.last_error = str(exc)
            logging.error("Could not load MINDSPACE tasks: %s", exc)
            raise DatabaseError("Could not load tasks.") from exc
        finally:
            session.close()

    @staticmethod
    def validate_estimated_minutes(value):
        if value is None:
            return None
        if isinstance(value, bool):
            raise ValueError("Estimated duration must be a whole number.")
        if isinstance(value, float):
            raise ValueError("Estimated duration must be a whole number.")
        if isinstance(value, int):
            minutes = value
        elif isinstance(value, str):
            text = value.strip()
            if not text:
                return None
            if not text.isdigit():
                raise ValueError("Estimated duration must be a whole number.")
            minutes = int(text)
        else:
            raise ValueError("Estimated duration must be a whole number.")
        if minutes < 1 or minutes > 10080:
            raise ValueError("Estimated duration must be between 1 and 10080 minutes.")
        return minutes

    @staticmethod
    def validate_task_status(value):
        try:
            return TaskStatus(value)
        except (TypeError, ValueError) as exc:
            allowed = ", ".join(status.value for status in TaskStatus)
            raise ValueError(f"Task status must be one of: {allowed}.") from exc

    def save_task(self, data, task_id=None):
        if not self.available():
            raise DatabaseError(self.last_error or "Database unavailable.")
        title = (data.get("title") or "").strip()
        if not title:
            raise ValueError("Task title is required.")
        if len(title) > 200:
            raise ValueError("Task title must be 200 characters or fewer.")
        minutes = self.validate_estimated_minutes(data.get("estimated_minutes"))
        category_id = data.get("category_id")
        if category_id is not None:
            if isinstance(category_id, bool) or not isinstance(category_id, int):
                raise ValueError("Invalid category.")
        session = SessionLocal()
        try:
            if category_id is not None:
                category = session.query(Category).filter(
                    Category.category_id == category_id,
                    Category.user_id == self.user_id,
                ).first()
                if category is None:
                    raise ValueError("Selected category does not belong to this user.")
            task = session.query(Task).filter(
                Task.task_id == task_id,
                Task.user_id == self.user_id,
            ).first() if task_id else None
            if task_id and task is None:
                raise ValueError("Task no longer exists.")
            if task is None:
                task = Task(user_id=self.user_id)
                session.add(task)
            task.title = title
            task.description = (data.get("description") or "").strip() or None
            task.category_id = category_id
            task.priority = Priority(data["priority"])
            task.deadline = data.get("deadline")
            new_status = self.validate_task_status(data["status"])
            if new_status == TaskStatus.COMPLETED and task.status != TaskStatus.COMPLETED:
                task.completed_at = datetime.now()
            elif new_status != TaskStatus.COMPLETED:
                task.completed_at = None
            task.status = new_status
            task.estimated_minutes = minutes
            session.commit()
            session.refresh(task)
            return task.task_id
        except (KeyError, TypeError, ValueError) as exc:
            session.rollback()
            raise ValueError(str(exc)) from exc
        except Exception as exc:
            session.rollback()
            self.last_error = str(exc)
            logging.error("Could not save MINDSPACE task: %s", exc)
            raise DatabaseError("Could not save task.") from exc
        finally:
            session.close()

    def delete_task(self, task_id):
        if not self.available():
            raise DatabaseError(self.last_error or "Database unavailable.")
        session = SessionLocal()
        try:
            task = session.query(Task).filter(
                Task.task_id == task_id,
                Task.user_id == self.user_id,
            ).first()
            if task is None:
                raise ValueError("Task no longer exists.")
            session.delete(task)
            session.commit()
        except ValueError:
            session.rollback()
            raise
        except Exception as exc:
            session.rollback()
            self.last_error = str(exc)
            logging.error("Could not delete MINDSPACE task: %s", exc)
            raise DatabaseError("Could not delete task.") from exc
        finally:
            session.close()

    def set_task_status(self, task_id, status):
        return self.save_task_from_status(task_id, status)

    def save_task_from_status(self, task_id, status):
        if not self.available():
            raise DatabaseError(self.last_error or "Database unavailable.")
        new_status = self.validate_task_status(status)
        session = SessionLocal()
        try:
            task = session.query(Task).filter(
                Task.task_id == task_id,
                Task.user_id == self.user_id,
            ).first()
            if task is None:
                raise ValueError("Task no longer exists.")
            if task.status == new_status:
                return
            if new_status == TaskStatus.COMPLETED and task.status != TaskStatus.COMPLETED:
                task.completed_at = datetime.now()
            elif new_status != TaskStatus.COMPLETED:
                task.completed_at = None
            task.status = new_status
            session.commit()
        except (KeyError, TypeError, ValueError) as exc:
            session.rollback()
            raise ValueError(str(exc)) from exc
        except Exception as exc:
            session.rollback()
            self.last_error = str(exc)
            logging.error("Could not update MINDSPACE task status: %s", exc)
            raise DatabaseError("Could not update task status.") from exc
        finally:
            session.close()

    def record_focus_session(self, start, end, duration_minutes, completed,
                             task_title=None, session_key=None):
        if not self.available():
            raise DatabaseError(self.last_error or "Database unavailable.")
        if session_key and session_key in self._focus_keys:
            return
        if not isinstance(duration_minutes, int) or isinstance(duration_minutes, bool):
            raise ValueError("Focus duration must be a whole number.")
        if duration_minutes < 0:
            raise ValueError("Focus duration cannot be negative.")
        session = SessionLocal()
        try:
            task = None
            if task_title:
                task = session.query(Task).filter(
                    Task.user_id == self.user_id,
                    func.lower(Task.title) == task_title.lower(),
                ).first()
            task_id = task.task_id if task else None
            existing = session.query(FocusSession).filter(
                FocusSession.user_id == self.user_id,
                FocusSession.task_id == task_id,
                FocusSession.start_datetime == start,
                FocusSession.end_datetime == end,
                FocusSession.duration_minutes == duration_minutes,
                FocusSession.completed == bool(completed),
            ).first()
            if existing:
                if session_key:
                    self._focus_keys.add(session_key)
                return existing.session_id
            record = FocusSession(
                user_id=self.user_id,
                task_id=task_id,
                start_datetime=start,
                end_datetime=end,
                duration_minutes=duration_minutes,
                completed=bool(completed),
            )
            session.add(record)
            session.flush()
            session.commit()
            if session_key:
                self._focus_keys.add(session_key)
            return record.session_id
        except ValueError:
            session.rollback()
            raise
        except Exception as exc:
            session.rollback()
            self.last_error = str(exc)
            logging.error("Could not save MINDSPACE focus session: %s", exc)
            raise DatabaseError("Could not save focus session.") from exc
        finally:
            session.close()

    def record_quiz_result(self, quiz_title, score, total_questions,
                           completed_at=None, attempt_key=None):
        if not self.available():
            raise DatabaseError(self.last_error or "Database unavailable.")
        if not isinstance(total_questions, int) or isinstance(total_questions, bool):
            raise ValueError("Quiz question count must be a whole number.")
        if total_questions <= 0:
            raise ValueError("Quiz question count must be greater than zero.")
        if not isinstance(score, int) or isinstance(score, bool):
            raise ValueError("Quiz score must be a whole number.")
        if score < 0 or score > total_questions:
            raise ValueError("Quiz score must be between zero and the question count.")
        if attempt_key and attempt_key in self._quiz_attempt_keys:
            return
        if completed_at is None:
            completed_at = datetime.now()
        if isinstance(completed_at, str):
            try:
                completed_at = datetime.fromisoformat(completed_at)
            except ValueError as exc:
                raise ValueError("Quiz completion timestamp is invalid.") from exc
        if not isinstance(completed_at, datetime):
            raise ValueError("Quiz completion timestamp is invalid.")
        session = SessionLocal()
        try:
            quiz = session.query(Quiz).filter(func.lower(Quiz.title) == quiz_title.lower()).first()
            if quiz is None:
                quiz = Quiz(title=quiz_title, description=None, category="General")
                session.add(quiz)
                session.flush()
            existing = session.query(QuizResult).filter(
                QuizResult.user_id == self.user_id,
                QuizResult.quiz_id == quiz.quiz_id,
                QuizResult.score == score,
                QuizResult.total_questions == total_questions,
                QuizResult.completed_at == completed_at,
            ).first()
            if existing:
                if attempt_key:
                    self._quiz_attempt_keys.add(attempt_key)
                return existing.result_id
            result = QuizResult(
                user_id=self.user_id,
                quiz_id=quiz.quiz_id,
                score=score,
                total_questions=total_questions,
                completed_at=completed_at,
            )
            session.add(result)
            session.flush()
            session.commit()
            if attempt_key:
                self._quiz_attempt_keys.add(attempt_key)
            return result.result_id
        except ValueError:
            session.rollback()
            raise
        except Exception as exc:
            session.rollback()
            self.last_error = str(exc)
            logging.error("Could not save MINDSPACE quiz result: %s", exc)
            raise DatabaseError("Could not save quiz result.") from exc
        finally:
            session.close()

    @staticmethod
    def period_bounds(period, now=None):
        now = now or datetime.now()
        if period == "Weekly":
            start = now.replace(hour=0, minute=0, second=0, microsecond=0)
            start -= timedelta(days=start.weekday())
        elif period == "Monthly":
            start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
        else:
            start = now.replace(hour=0, minute=0, second=0, microsecond=0)
        return start, now

    def dashboard(self, period):
        if period not in ("Daily", "Weekly", "Monthly"):
            raise ValueError("Invalid dashboard period.")
        start, end = self.period_bounds(period)
        result = {
            "period": period,
            "tasks": {
                "total": 0,
                "created": 0,
                "completed": 0,
                "pending": 0,
                "in_progress": 0,
                "percentage": 0,
            },
            "planned_minutes": 0,
            "actual_minutes": 0,
            "focus": {"sessions": 0, "duration": 0, "average": 0, "completed": 0},
            "quiz": {"completed": 0, "average": 0, "latest": []},
            "status_labels": [],
            "status_values": [],
            "activity_labels": [],
            "activity_values": [],
        }
        if not self.available():
            raise DatabaseError(self.last_error or "Database unavailable.")
        session = None
        try:
            session = SessionLocal()
            created_tasks = session.query(Task).filter(
                Task.user_id == self.user_id,
                Task.created_at >= start,
                Task.created_at <= end,
            ).all()
            completed_tasks = session.query(Task).filter(
                Task.user_id == self.user_id,
                Task.completed_at.is_not(None),
                Task.completed_at >= start,
                Task.completed_at <= end,
            ).all()

            scoped_by_id = {}
            for task in created_tasks:
                scoped_by_id[task.task_id] = task
            for task in completed_tasks:
                scoped_by_id[task.task_id] = task
            scoped_tasks = list(scoped_by_id.values())

            total = len(scoped_tasks)
            completed = sum(
                task.status == TaskStatus.COMPLETED for task in scoped_tasks
            )
            pending = sum(t.status == TaskStatus.PENDING for t in scoped_tasks)
            in_progress = sum(t.status == TaskStatus.IN_PROGRESS for t in scoped_tasks)
            result["tasks"] = {
                "total": total,
                "created": len(created_tasks),
                "completed": completed,
                "pending": pending,
                "in_progress": in_progress,
                "percentage": int(round(completed * 100 / total)) if total else 0,
            }
            result["planned_minutes"] = sum(t.estimated_minutes or 0 for t in scoped_tasks)

            focuses = session.query(FocusSession).filter(
                FocusSession.user_id == self.user_id,
                FocusSession.start_datetime >= start,
                FocusSession.start_datetime <= end,
            ).all()
            duration = sum(f.duration_minutes or 0 for f in focuses)
            result["actual_minutes"] = duration
            result["focus"] = {
                "sessions": len(focuses),
                "duration": duration,
                "average": int(round(duration / len(focuses))) if focuses else 0,
                "completed": sum(bool(f.completed) for f in focuses),
            }

            quizzes = session.query(QuizResult).filter(
                QuizResult.user_id == self.user_id,
                QuizResult.completed_at >= start,
                QuizResult.completed_at <= end,
            ).order_by(QuizResult.completed_at.desc()).all()
            scores = [100 * q.score / q.total_questions if q.total_questions else 0 for q in quizzes]
            result["quiz"] = {
                "completed": len(quizzes),
                "average": int(round(sum(scores) / len(scores))) if scores else 0,
                "latest": [{
                    "score": int(round(score)),
                    "completed_at": q.completed_at,
                } for q, score in zip(quizzes[:5], scores[:5])],
            }
            result["status_labels"] = ["Pending", "In Progress", "Completed"]
            result["status_values"] = [pending, in_progress, completed]

            activity = []
            labels = []
            day = start
            while day <= end:
                day_end = day + timedelta(days=1)
                next_day = day + timedelta(days=1)
                count = sum(
                    f.start_datetime >= day and f.start_datetime < next_day
                    for f in focuses
                )
                count += sum(
                    t.completed_at is not None
                    and t.completed_at >= day
                    and t.completed_at < day_end
                    for t in completed_tasks
                )
                labels.append(day.strftime("%d %b"))
                activity.append(count)
                day = next_day
            result["activity_labels"] = labels
            result["activity_values"] = activity
            return result
        except Exception as exc:
            self.last_error = str(exc)
            logging.error("Could not calculate MINDSPACE dashboard: %s", exc)
            raise DatabaseError("Could not calculate dashboard data.") from exc
        finally:
            if session is not None:
                session.close()
