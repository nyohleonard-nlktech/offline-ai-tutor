"""
test_memory.py - Unit and integration tests for SQLite Storage & 3-Tier Memory Manager.
"""

import os
import unittest
import tempfile
import shutil
from storage import Storage, CURRICULUM_TOPICS
from memory import MemoryManager, BASE_SYSTEM_PROMPT

class TestTutorMemory(unittest.TestCase):
    def setUp(self):
        self.test_dir = tempfile.mkdtemp()
        self.db_path = os.path.join(self.test_dir, "test_tutor.db")
        self.storage = Storage(db_path=self.db_path)
        self.memory = MemoryManager(storage=self.storage, max_short_term_turns=6)

    def tearDown(self):
        del self.memory
        del self.storage
        shutil.rmtree(self.test_dir, ignore_errors=True)

    def test_curriculum_topics_populated(self):
        with self.storage._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT COUNT(*) FROM curriculum_topics")
            count = cursor.fetchone()[0]
            self.assertEqual(count, len(CURRICULUM_TOPICS))

    def test_student_creation_and_mastery_initialization(self):
        student = self.storage.get_or_create_student("Fatima", "Year 2")
        self.assertEqual(student["name"], "Fatima")
        self.assertEqual(student["year_level"], "Year 2")

        mastery = self.storage.get_topic_mastery(student["id"])
        self.assertEqual(len(mastery), len(CURRICULUM_TOPICS))
        self.assertTrue(all(m["status"] == "not_started" for m in mastery))

    def test_short_term_sliding_window(self):
        student = self.storage.get_or_create_student("John", "Year 1")
        session_id = self.storage.start_session(student["id"])

        # Insert 10 dialogue turns (5 exchanges)
        for i in range(1, 11):
            role = "user" if i % 2 != 0 else "assistant"
            self.storage.save_message(session_id, student["id"], role, f"Message {i}")

        # Request recent messages with limit=6
        recent = self.storage.get_recent_messages(session_id, limit=6)
        self.assertEqual(len(recent), 6)
        self.assertEqual(recent[0]["content"], "Message 5")
        self.assertEqual(recent[-1]["content"], "Message 10")

    def test_long_term_card_generation(self):
        student = self.storage.get_or_create_student("Alex", "Year 1")
        student_id = student["id"]

        # Mark variables as mastered
        self.storage.update_topic_mastery(student_id, "variables", "mastered")
        # Mark loops as learning with struggle notes
        self.storage.update_topic_mastery(student_id, "loops", "learning", struggle_notes="Confuses 0-indexing in range()")

        card = self.memory.get_long_term_card(student_id)
        self.assertIn("Alex (Year 1)", card)
        self.assertIn("variables", card)
        self.assertIn("loops", card)
        self.assertIn("Confuses 0-indexing in range()", card)

    def test_structured_profile_preferences_are_injected_into_prompt(self):
        student = self.storage.get_or_create_student("Learner")
        self.storage.update_student_notes(
            student["id"],
            field_of_study="Computer Engineering",
            learning_goals="Understand machine learning",
            preferred_language="French",
            explanation_level="detailed",
        )
        card = self.memory.get_long_term_card(student["id"])
        self.assertIn("Computer Engineering", card)
        self.assertIn("Understand machine learning", card)
        self.assertIn("Reply in French", card)
        self.assertIn("rigorous, detailed, step-by-step", card)

    def test_mid_term_card_generation(self):
        student = self.storage.get_or_create_student("Alex", "Year 1")
        session_id = self.storage.start_session(student["id"], active_topic="functions")
        self.storage.update_session(session_id, active_problem="Writing double(x) function")

        card = self.memory.get_mid_term_card(session_id)
        self.assertIn("functions", card)
        self.assertIn("Writing double(x) function", card)

    def test_dynamic_prompt_assembly(self):
        student = self.storage.get_or_create_student("Alex", "Year 1")
        session_id = self.storage.start_session(student["id"], active_topic="loops")

        # Save previous turn
        self.memory.record_user_message(session_id, student["id"], "Hello Nyoh")
        self.memory.record_assistant_message(session_id, student["id"], "Hello Alex! Let us learn loops.")

        # Assemble prompt for next question
        assembled = self.memory.assemble_chat_messages(
            student_id=student["id"],
            session_id=session_id,
            new_user_message="How does a for loop work?"
        )

        # First message should be system with profile and session cards
        self.assertEqual(assembled[0]["role"], "system")
        self.assertIn("Alex (Year 1)", assembled[0]["content"])
        self.assertIn("loops", assembled[0]["content"])
        self.assertIn("distinguished senior professor", assembled[0]["content"])
        self.assertIn("sensors", assembled[0]["content"])
        self.assertIn("neural networks", assembled[0]["content"])
        self.assertIn("first-principles reasoning", assembled[0]["content"])
        self.assertIn("Nyoh Leonard", assembled[0]["content"])
        self.assertIn("Qwen 2.5 3B Instruct", assembled[0]["content"])
        self.assertIn("Do not say Anthropic", assembled[0]["content"])
        self.assertGreater(len(BASE_SYSTEM_PROMPT), 7000)

        # History messages preserved
        self.assertEqual(assembled[1]["role"], "user")
        self.assertEqual(assembled[1]["content"], "Hello Nyoh")
        self.assertEqual(assembled[2]["role"], "assistant")
        self.assertEqual(assembled[2]["content"], "Hello Alex! Let us learn loops.")

        # Current question at the end
        self.assertEqual(assembled[3]["role"], "user")
        self.assertEqual(assembled[3]["content"], "How does a for loop work?")

if __name__ == "__main__":
    unittest.main()
