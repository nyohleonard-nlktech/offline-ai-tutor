"""
storage.py - SQLite storage engine for local AI Python tutor.
Manages persistent data for:
- Students (Long-Term)
- Curriculum Topics & Topic Mastery (Long-Term)
- Sessions & Session States (Mid-Term)
- Message History (Short-Term & Archival)
"""

import sqlite3
import os
import contextlib
from datetime import datetime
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
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        try:
            yield conn
        finally:
            conn.close()

    def _init_db(self):
        with self._get_connection() as conn:
            cursor = conn.cursor()

            # 1. Students table (Long-term profile)
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS students (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT UNIQUE NOT NULL,
                    year_level TEXT NOT NULL DEFAULT 'Year 1',
                    interests TEXT DEFAULT '',
                    general_notes TEXT DEFAULT '',
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)

            # 2. Curriculum topics reference table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS curriculum_topics (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    topic_key TEXT UNIQUE NOT NULL,
                    description TEXT NOT NULL,
                    sequence_order INTEGER NOT NULL
                )
            """)

            # Populate curriculum topics if empty
            cursor.execute("SELECT COUNT(*) FROM curriculum_topics")
            if cursor.fetchone()[0] == 0:
                cursor.executemany("""
                    INSERT INTO curriculum_topics (topic_key, description, sequence_order)
                    VALUES (?, ?, ?)
                """, CURRICULUM_TOPICS)

            # 3. Topic Mastery table (Long-term student knowledge graph)
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS topic_mastery (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    student_id INTEGER NOT NULL,
                    topic_key TEXT NOT NULL,
                    status TEXT NOT NULL DEFAULT 'not_started', -- 'not_started', 'learning', 'mastered'
                    struggle_notes TEXT DEFAULT '',
                    last_reviewed TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (student_id) REFERENCES students(id),
                    UNIQUE (student_id, topic_key)
                )
            """)

            # 4. Sessions table (Mid-term context)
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

            # 5. Messages table (Short-term context and archival)
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS messages (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    session_id INTEGER NOT NULL,
                    student_id INTEGER NOT NULL,
                    role TEXT NOT NULL, -- 'user', 'assistant', 'system'
                    content TEXT NOT NULL,
                    timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (session_id) REFERENCES sessions(id),
                    FOREIGN KEY (student_id) REFERENCES students(id)
                )
            """)
            conn.commit()

    # --- Student Operations (Long-Term) ---
    def get_or_create_student(self, name: str, year_level: str = "Year 1") -> Dict[str, Any]:
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM students WHERE LOWER(name) = LOWER(?)", (name.strip(),))
            row = cursor.fetchone()
            if row:
                return dict(row)

            cursor.execute("""
                INSERT INTO students (name, year_level)
                VALUES (?, ?)
            """, (name.strip(), year_level))
            student_id = cursor.lastrowid

            # Initialize mastery rows for all topics
            cursor.execute("SELECT topic_key FROM curriculum_topics ORDER BY sequence_order ASC")
            topics = cursor.fetchall()
            mastery_entries = [(student_id, t["topic_key"], "not_started", "") for t in topics]
            cursor.executemany("""
                INSERT INTO topic_mastery (student_id, topic_key, status, struggle_notes)
                VALUES (?, ?, ?, ?)
            """, mastery_entries)

            conn.commit()
            cursor.execute("SELECT * FROM students WHERE id = ?", (student_id,))
            return dict(cursor.fetchone())

    def update_student_notes(self, student_id: int, general_notes: Optional[str] = None, interests: Optional[str] = None):
        with self._get_connection() as conn:
            cursor = conn.cursor()
            if general_notes is not None:
                cursor.execute("UPDATE students SET general_notes = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ?", (general_notes, student_id))
            if interests is not None:
                cursor.execute("UPDATE students SET interests = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ?", (interests, student_id))
            conn.commit()

    def get_topic_mastery(self, student_id: int) -> List[Dict[str, Any]]:
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT tm.topic_key, tm.status, tm.struggle_notes, tm.last_reviewed, ct.description, ct.sequence_order
                FROM topic_mastery tm
                JOIN curriculum_topics ct ON tm.topic_key = ct.topic_key
                WHERE tm.student_id = ?
                ORDER BY ct.sequence_order ASC
            """, (student_id,))
            return [dict(r) for r in cursor.fetchall()]

    def update_topic_mastery(self, student_id: int, topic_key: str, status: str, struggle_notes: Optional[str] = None):
        with self._get_connection() as conn:
            cursor = conn.cursor()
            if struggle_notes is not None:
                cursor.execute("""
                    UPDATE topic_mastery
                    SET status = ?, struggle_notes = ?, last_reviewed = CURRENT_TIMESTAMP
                    WHERE student_id = ? AND topic_key = ?
                """, (status, struggle_notes, student_id, topic_key))
            else:
                cursor.execute("""
                    UPDATE topic_mastery
                    SET status = ?, last_reviewed = CURRENT_TIMESTAMP
                    WHERE student_id = ? AND topic_key = ?
                """, (status, student_id, topic_key))
            conn.commit()

    # --- Session Operations (Mid-Term) ---
    def start_session(self, student_id: int, active_topic: str = "variables") -> int:
        with self._get_connection() as conn:
            cursor = conn.cursor()
            # If student has a current learning topic, default to it
            cursor.execute("""
                SELECT topic_key FROM topic_mastery
                WHERE student_id = ? AND status = 'learning'
                ORDER BY id ASC LIMIT 1
            """, (student_id,))
            current_topic_row = cursor.fetchone()
            if current_topic_row:
                active_topic = current_topic_row["topic_key"]

            cursor.execute("""
                INSERT INTO sessions (student_id, active_topic)
                VALUES (?, ?)
            """, (student_id, active_topic))
            conn.commit()
            return cursor.lastrowid

    def get_session(self, session_id: int) -> Optional[Dict[str, Any]]:
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM sessions WHERE id = ?", (session_id,))
            row = cursor.fetchone()
            return dict(row) if row else None

    def update_session(self, session_id: int, active_topic: Optional[str] = None, active_problem: Optional[str] = None, summary: Optional[str] = None):
        with self._get_connection() as conn:
            cursor = conn.cursor()
            fields = []
            values = []
            if active_topic is not None:
                fields.append("active_topic = ?")
                values.append(active_topic)
            if active_problem is not None:
                fields.append("active_problem = ?")
                values.append(active_problem)
            if summary is not None:
                fields.append("session_summary = ?")
                values.append(summary)

            if fields:
                values.append(session_id)
                query = f"UPDATE sessions SET {', '.join(fields)} WHERE id = ?"
                cursor.execute(query, tuple(values))
                conn.commit()

    def end_session(self, session_id: int, summary: Optional[str] = None):
        with self._get_connection() as conn:
            cursor = conn.cursor()
            if summary:
                cursor.execute("""
                    UPDATE sessions
                    SET ended_at = CURRENT_TIMESTAMP, session_summary = ?
                    WHERE id = ?
                """, (summary, session_id))
            else:
                cursor.execute("""
                    UPDATE sessions
                    SET ended_at = CURRENT_TIMESTAMP
                    WHERE id = ?
                """, (session_id,))
            conn.commit()

    # --- Message Operations (Short-Term) ---
    def save_message(self, session_id: int, student_id: int, role: str, content: str):
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT INTO messages (session_id, student_id, role, content)
                VALUES (?, ?, ?, ?)
            """, (session_id, student_id, role, content))
            conn.commit()

    def get_recent_messages(self, session_id: int, limit: int = 6) -> List[Dict[str, str]]:
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT role, content FROM (
                    SELECT id, role, content
                    FROM messages
                    WHERE session_id = ?
                    ORDER BY id DESC
                    LIMIT ?
                ) ORDER BY id ASC
            """, (session_id, limit))
            return [{"role": r["role"], "content": r["content"]} for r in cursor.fetchall()]

    def get_student_sessions(self, student_id: int) -> List[Dict[str, Any]]:
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT s.id, s.active_topic, s.active_problem, s.session_summary, s.started_at,
                       COUNT(m.id) as message_count,
                       (SELECT content FROM messages WHERE session_id = s.id AND role = 'user' ORDER BY id ASC LIMIT 1) as first_user_message
                FROM sessions s
                LEFT JOIN messages m ON s.id = m.session_id
                WHERE s.student_id = ?
                GROUP BY s.id
                ORDER BY s.id DESC
            """, (student_id,))
            return [dict(r) for r in cursor.fetchall()]

    def get_all_session_messages(self, session_id: int) -> List[Dict[str, Any]]:
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT id, role, content, timestamp
                FROM messages
                WHERE session_id = ?
                ORDER BY id ASC
            """, (session_id,))
            return [dict(r) for r in cursor.fetchall()]
