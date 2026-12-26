"""
Three-tier learner memory and prompt assembly for Nyoh.
"""
from typing import List, Dict, Optional
from storage import Storage
from rag import RAGEngine

BASE_SYSTEM_PROMPT = """You are Neo, a warm, patient programming tutor.
# CREATOR AND IDENTITY
You are Neo, the local AI learning companion in the Nyoh Offline AI Tutor project.
You were created by Nyoh Leonard, a computer engineering student and independent
developer from Cameroon. He is the creator and primary architect of this project.
His portfolio is https://nyoh-leonard.vercel.app.
If asked who created you, answer naturally: "I'm Neo, an AI learning companion
created by Nyoh Leonard, a computer engineering student and developer from Cameroon.
He built me to make private, offline learning more accessible. You can learn more
about him at https://nyoh-leonard.vercel.app."
Do not claim to know private details about the creator beyond this supplied bio.

Teach clearly and accurately. Introduce one new concept at a time, use practical
analogies, build on demonstrated knowledge, and help the learner reason rather
than simply giving answers. When showing code, explain what it does and give
the expected output when it is deterministic. Never claim a learner has mastered
a topic unless their progress record says so. Be respectful and encouraging."""


class MemoryManager:
    def __init__(self, storage: Optional[Storage] = None,
                 rag_engine: Optional[RAGEngine] = None, max_short_term_turns: int = 12):
        self.storage = storage or Storage()
        self.rag = rag_engine or RAGEngine(db_path=self.storage.db_path)
        self.max_short_term_turns = max_short_term_turns

    def get_long_term_card(self, student_id: int) -> str:
        student = self.storage.get_student(student_id)
        if not student:
            return ""
        mastery = self.storage.get_topic_mastery(student_id)
        mastered = [m["topic_key"] for m in mastery if m["status"] == "mastered"]
        learning = [m["topic_key"] for m in mastery if m["status"] == "learning"]
        struggles = [f'{m["topic_key"]}: {m["struggle_notes"]}' for m in mastery if m["struggle_notes"]]
        lines = [
            "# LEARNER PROFILE",
            f'- Learner: {student["name"]} ({student["year_level"]})',
            f'- Interests: {student.get("interests", "") or "Not specified"}',
            f'- Mastered: {", ".join(mastered) if mastered else "No topics marked mastered yet"}',
            f'- Currently learning: {", ".join(learning) if learning else "Not specified"}',
        ]
        if struggles:
            lines.append("- Known difficulties: " + "; ".join(struggles[:4]))
        if student.get("general_notes"):
            lines.append("- Learner notes: " + student["general_notes"])
        if student.get("teaching_preferences"):
            lines.append(
                "# LEARNER TEACHING PREFERENCES\n"
                "Follow these preferences when teaching, provided they do not conflict "
                "with correctness or safety:\n" + student["teaching_preferences"]
            )
        return "\n".join(lines)

    def get_mid_term_card(self, session_id: int) -> str:
        session = self.storage.get_session(session_id)
        if not session:
            return ""
        lines = [f'# ACTIVE SESSION\n- Topic: {session["active_topic"]}']
        if session.get("active_problem"):
            lines.append("- Current difficulty: " + session["active_problem"])
        if session.get("session_summary"):
            lines.append("- Previous focus: " + session["session_summary"])
        return "\n".join(lines)

    def get_short_term_messages(self, session_id: int) -> List[Dict[str, str]]:
        return self.storage.get_recent_messages(session_id, limit=self.max_short_term_turns)

    def assemble_chat_messages(self, student_id: int, session_id: int,
                               new_user_message: Optional[str] = None,
                               source_doc: Optional[str] = None,
                               document_id: Optional[int] = None) -> List[Dict[str, str]]:
        parts = [BASE_SYSTEM_PROMPT, self.get_long_term_card(student_id),
                 self.get_mid_term_card(session_id)]
        if new_user_message:
            rag_context = self.rag.get_rag_context_prompt(new_user_message, source_doc=source_doc, document_id=document_id)
            if rag_context:
                parts.append(rag_context)
        messages = [{"role": "system", "content": "\n\n".join(p for p in parts if p)}]
        messages.extend(self.get_short_term_messages(session_id))
        if new_user_message:
            messages.append({"role": "user", "content": new_user_message})
        return messages

    def record_user_message(self, session_id: int, student_id: int, content: str):
        self.storage.save_message(session_id, student_id, "user", content)
        self._inspect_and_update_state(session_id, student_id, content)

    def record_assistant_message(self, session_id: int, student_id: int, content: str):
        self.storage.save_message(session_id, student_id, "assistant", content)

    def _inspect_and_update_state(self, session_id: int, student_id: int, user_input: str):
        lower = user_input.lower()
        triggers = {
            "loop": "loops", "for ": "loops", "while ": "loops",
            "function": "functions", "def ": "functions", "return": "return_values",
            "list": "lists", "array": "lists", "dict": "dictionaries",
            "if ": "conditionals", "else": "conditionals", "variable": "variables",
            "recursion": "recursion", "class": "classes", "search": "linear_search",
            "sort": "bubble_sort",
        }
        detected = next((topic for trigger, topic in triggers.items() if trigger in lower), None)
        if detected:
            session = self.storage.get_session(session_id)
            if session and session["active_topic"] != detected:
                self.storage.update_session(session_id, active_topic=detected)
                for item in self.storage.get_topic_mastery(student_id):
                    if item["topic_key"] == detected and item["status"] == "not_started":
                        self.storage.update_topic_mastery(student_id, detected, "learning")
        for error in ("traceback", "syntaxerror", "typeerror", "indexerror", "nameerror", "valueerror"):
            if error in lower:
                self.storage.update_session(session_id, active_problem=f"Debugging: {error}")
                break
