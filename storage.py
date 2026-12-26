"""
SQLite persistence for Nyoh: student profiles, learning progress, sessions and messages.
Existing databases are upgraded in place; user data is not reset.
"""
import sqlite3
import os
import contextlib
from typing import List, Dict, Optional, Any, Generator

DB_NAME = "tutor_memory.db"

CURRICULUM_TOPICS = [
    ("variables", "How programs store data; variables as named containers", 1),
    ("data_types", "Integers, floats, strings, booleans", 2),
    ("input_output", "input() and print() statements", 3),
    ("conditionals", "if, elif, else branching", 4),
    ("boolean_logic", "and, or, not, comparison operators (==, !=, <, >)", 5),
    ("loops", "for and while loops, range()", 6),
    ("functions", "Defining reusable blocks of code with def", 7),
    ("parameters", "Passing inputs into functions", 8),
    ("return_values", "Returning values from functions vs printing", 9),
    ("lists", "Ordered collections, indexing, slicing, appending", 10),
    ("dictionaries", "Key-value pairs and lookups", 11),
    ("strings", "String indexing, methods (split, lower, etc.)", 12),
    ("problem_decomposition", "Breaking larger problems into smaller procedural steps", 13),
    ("debugging_errors", "Reading SyntaxError, TypeError, IndexError tracebacks", 14),
    ("linear_search", "Finding an item by checking one by one", 15),
    ("binary_search", "Finding an item in a sorted list by halving", 16),
    ("bubble_sort", "Sorting by swapping adjacent elements", 17),
    ("algorithm_efficiency", "Comparing efficiency by counting operations/steps", 18),
    ("recursion", "Functions calling themselves with base case and recursive step", 19),
    ("classes", "Concept of objects, attributes, and methods", 20),
]


class Storage:
    def __init__(self, db_path: str = DB_NAME):
        self.db_path = db_path
        self._init_db()

    @contextlib.contextmanager
    def _get_connection(self) -> Generator[sqlite3.Connection, None, None]:
        conn = sqlite3.connect(self.db_path, timeout=30)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        try:
            yield conn
        finally:
            conn.close()

    def _init_db(self):
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS students (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT UNIQUE NOT NULL,
                    year_level TEXT NOT NULL DEFAULT 'Year 1',
                    interests TEXT DEFAULT '',
                    general_notes TEXT DEFAULT '',
                    teaching_preferences TEXT DEFAULT '',
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)
            # Safe migration for databases created by earlier versions.
            columns = {row["name"] for row in cursor.execute("PRAGMA table_info(students)")}
            if "teaching_preferences" not in columns:
                cursor.execute("ALTER TABLE students ADD COLUMN teaching_preferences TEXT DEFAULT ''")
            for column, definition in (
                ("field_of_study", "TEXT DEFAULT ''"),
                ("learning_goals", "TEXT DEFAULT ''"),
                ("preferred_language", "TEXT DEFAULT 'English'"),
                ("explanation_level", "TEXT DEFAULT 'balanced'"),
            ):
                if column not in columns:
                    cursor.execute(f"ALTER TABLE students ADD COLUMN {column} {definition}")

            cursor.execute("""
                CREATE TABLE IF NOT EXISTS curriculum_topics (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    topic_key TEXT UNIQUE NOT NULL,
                    description TEXT NOT NULL,
                    sequence_order INTEGER NOT NULL
                )
            """)
            cursor.execute("SELECT COUNT(*) FROM curriculum_topics")
            if cursor.fetchone()[0] == 0:
                cursor.executemany(
                    "INSERT INTO curriculum_topics (topic_key, description, sequence_order) VALUES (?, ?, ?)",
                    CURRICULUM_TOPICS,
                )
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS topic_mastery (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    student_id INTEGER NOT NULL,
                    topic_key TEXT NOT NULL,
                    status TEXT NOT NULL DEFAULT 'not_started',
                    struggle_notes TEXT DEFAULT '',
                    last_reviewed TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (student_id) REFERENCES students(id),
                    UNIQUE (student_id, topic_key)
                )
            """)
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS sessions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    student_id INTEGER NOT NULL,
                    active_topic TEXT DEFAULT 'variables',
                    active_problem TEXT DEFAULT '',
                    session_summary TEXT DEFAULT '',
                    started_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    ended_at TIMESTAMP,
                    FOREIGN KEY (student_id) REFERENCES students(id)
                )
            """)
            session_columns = {row["name"] for row in cursor.execute("PRAGMA table_info(sessions)")}
            if "specialist_mode" not in session_columns:
                cursor.execute("ALTER TABLE sessions ADD COLUMN specialist_mode TEXT NOT NULL DEFAULT 'professor'")

            cursor.execute("""
                CREATE TABLE IF NOT EXISTS messages (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    session_id INTEGER NOT NULL,
                    student_id INTEGER NOT NULL,
                    role TEXT NOT NULL,
                    content TEXT NOT NULL,
                    timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (session_id) REFERENCES sessions(id),
                    FOREIGN KEY (student_id) REFERENCES students(id)
                )
            """)
            conn.commit()

    def get_or_create_student(self, name: str, year_level: str = "Year 1") -> Dict[str, Any]:
        clean_name = name.strip()
        if not clean_name:
            raise ValueError("Student name cannot be empty.")
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM students WHERE LOWER(name) = LOWER(?)", (clean_name,))
            row = cursor.fetchone()
            if row:
                return dict(row)
            cursor.execute("INSERT INTO students (name, year_level) VALUES (?, ?)", (clean_name, year_level))
            student_id = cursor.lastrowid
            topics = cursor.execute("SELECT topic_key FROM curriculum_topics ORDER BY sequence_order").fetchall()
            cursor.executemany(
                "INSERT INTO topic_mastery (student_id, topic_key, status, struggle_notes) VALUES (?, ?, 'not_started', '')",
                [(student_id, topic["topic_key"]) for topic in topics],
            )
            conn.commit()
            return dict(cursor.execute("SELECT * FROM students WHERE id = ?", (student_id,)).fetchone())

    def get_default_student(self) -> Optional[Dict[str, Any]]:
        """Return the most recently updated local learner profile, if one exists."""
        with self._get_connection() as conn:
            row = conn.execute("SELECT * FROM students ORDER BY updated_at DESC, id DESC LIMIT 1").fetchone()
            return dict(row) if row else None

    def get_student(self, student_id: int) -> Optional[Dict[str, Any]]:
        with self._get_connection() as conn:
            row = conn.execute("SELECT * FROM students WHERE id = ?", (student_id,)).fetchone()
            return dict(row) if row else None

    def update_student_notes(self, student_id: int, general_notes=None, interests=None,
                             teaching_preferences=None, field_of_study=None,
                             learning_goals=None, preferred_language=None,
                             explanation_level=None, year_level=None, name=None):
        """Update only supplied learner profile fields; blank display names are ignored."""
        fields, values = [], []
        for column, value in (
            ("general_notes", general_notes), ("interests", interests),
            ("teaching_preferences", teaching_preferences),
            ("field_of_study", field_of_study), ("learning_goals", learning_goals),
            ("preferred_language", preferred_language), ("explanation_level", explanation_level),
            ("year_level", year_level),
        ):
            if value is not None:
                fields.append(f"{column} = ?")
                values.append(value)
        if name is not None and name.strip():
            fields.append("name = ?")
            values.append(name.strip()[:60])
        if not fields:
            return
        fields.append("updated_at = CURRENT_TIMESTAMP")
        values.append(student_id)
        with self._get_connection() as conn:
            conn.execute(f"UPDATE students SET {', '.join(fields)} WHERE id = ?", values)
            conn.commit()

    def get_topic_mastery(self, student_id: int) -> List[Dict[str, Any]]:
        with self._get_connection() as conn:
            rows = conn.execute("""
                SELECT tm.topic_key, tm.status, tm.struggle_notes, tm.last_reviewed,
                       ct.description, ct.sequence_order
                FROM topic_mastery tm
                JOIN curriculum_topics ct ON tm.topic_key = ct.topic_key
                WHERE tm.student_id = ?
                ORDER BY ct.sequence_order
            """, (student_id,)).fetchall()
            return [dict(row) for row in rows]

    def update_topic_mastery(self, student_id: int, topic_key: str, status: str,
                             struggle_notes: Optional[str] = None):
        if status not in {"not_started", "learning", "mastered"}:
            raise ValueError("Invalid mastery status.")
        with self._get_connection() as conn:
            if struggle_notes is None:
                conn.execute("""
                    UPDATE topic_mastery SET status = ?, last_reviewed = CURRENT_TIMESTAMP
                    WHERE student_id = ? AND topic_key = ?
                """, (status, student_id, topic_key))
            else:
                conn.execute("""
                    UPDATE topic_mastery SET status = ?, struggle_notes = ?, last_reviewed = CURRENT_TIMESTAMP
                    WHERE student_id = ? AND topic_key = ?
                """, (status, struggle_notes, student_id, topic_key))
            conn.commit()

    def start_session(self, student_id: int, active_topic: str = "variables") -> int:
        with self._get_connection() as conn:
            row = conn.execute("""
                SELECT topic_key FROM topic_mastery
                WHERE student_id = ? AND status = 'learning'
                ORDER BY id LIMIT 1
            """, (student_id,)).fetchone()
            if row:
                active_topic = row["topic_key"]
            cursor = conn.execute(
                "INSERT INTO sessions (student_id, active_topic) VALUES (?, ?)",
                (student_id, active_topic),
            )
            conn.commit()
            return cursor.lastrowid

    def get_session(self, session_id: int) -> Optional[Dict[str, Any]]:
        with self._get_connection() as conn:
            row = conn.execute("SELECT * FROM sessions WHERE id = ?", (session_id,)).fetchone()
            return dict(row) if row else None

    def update_session(self, session_id: int, active_topic: Optional[str] = None,
                       active_problem: Optional[str] = None, summary: Optional[str] = None,
                       specialist_mode: Optional[str] = None):
        fields, values = [], []
        for column, value in (("active_topic", active_topic), ("active_problem", active_problem),
                              ("session_summary", summary), ("specialist_mode", specialist_mode)):
            if value is not None:
                fields.append(f"{column} = ?")
                values.append(value)
        if fields:
            values.append(session_id)
            with self._get_connection() as conn:
                conn.execute(f"UPDATE sessions SET {', '.join(fields)} WHERE id = ?", values)
                conn.commit()

    def end_session(self, session_id: int, summary: Optional[str] = None):
        with self._get_connection() as conn:
            conn.execute("""
                UPDATE sessions SET ended_at = CURRENT_TIMESTAMP,
                session_summary = COALESCE(?, session_summary) WHERE id = ?
            """, (summary, session_id))
            conn.commit()

    def save_message(self, session_id: int, student_id: int, role: str, content: str):
        with self._get_connection() as conn:
            conn.execute(
                "INSERT INTO messages (session_id, student_id, role, content) VALUES (?, ?, ?, ?)",
                (session_id, student_id, role, content),
            )
            conn.commit()

    def get_recent_messages(self, session_id: int, limit: int = 6) -> List[Dict[str, str]]:
        with self._get_connection() as conn:
            rows = conn.execute("""
                SELECT role, content FROM (
                    SELECT id, role, content FROM messages
                    WHERE session_id = ? ORDER BY id DESC LIMIT ?
                ) ORDER BY id ASC
            """, (session_id, limit)).fetchall()
            return [{"role": row["role"], "content": row["content"]} for row in rows]

    def get_student_sessions(self, student_id: int) -> List[Dict[str, Any]]:
        with self._get_connection() as conn:
            rows = conn.execute("""
                SELECT s.id, s.active_topic, s.active_problem, s.session_summary,
                       s.started_at, s.ended_at, COUNT(m.id) AS message_count,
                       (SELECT content FROM messages WHERE session_id = s.id AND role = 'user'
                        ORDER BY id LIMIT 1) AS first_user_message
                FROM sessions s LEFT JOIN messages m ON s.id = m.session_id
                WHERE s.student_id = ?
                GROUP BY s.id ORDER BY s.id DESC
            """, (student_id,)).fetchall()
            return [dict(row) for row in rows]

    def get_all_session_messages(self, session_id: int) -> List[Dict[str, Any]]:
        with self._get_connection() as conn:
            rows = conn.execute("""
                SELECT id, role, content, timestamp FROM messages
                WHERE session_id = ? ORDER BY id
            """, (session_id,)).fetchall()
            return [dict(row) for row in rows]

    def delete_session(self, session_id: int):
        """Delete a conversation and its messages, preserving all learner data."""
        with self._get_connection() as conn:
            conn.execute("DELETE FROM messages WHERE session_id = ?", (session_id,))
            conn.execute("DELETE FROM sessions WHERE id = ?", (session_id,))
            conn.commit()
