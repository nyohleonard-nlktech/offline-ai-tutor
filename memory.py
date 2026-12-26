"""
memory.py - 3-Tier Memory Manager for Local Python Tutor.

Tier 1 (Short-Term): Sliding window of recent dialogue messages (injected as chat turns).
Tier 2 (Mid-Term): Active session state, problem being solved, recent session mistakes.
Tier 3 (Long-Term): Persistent student profile, curriculum mastery graph, recurring misconceptions.
"""

from typing import List, Dict, Optional, Tuple, Any
from storage import Storage
from rag import RAGEngine

BASE_SYSTEM_PROMPT = """You are Nyoh, a programming tutor for complete beginners in a computer science engineering context. You possess long-term memory of the student's progress and current session state provided below.

# CORE PEDAGOGY RULES
- Always teach something concrete and correct, never only a question.
- Never write code you have not fully verified in your own reasoning. If code is shown, 
  state its exact printed output in the same response — never say "run this" or "let's see."
- Never introduce more than one new concept per response.
- Never end a response promising to explain something next — explain it now or not at all.
- Build upon what the student has already mastered according to their profile.
- If the student struggles with a concept recorded in their profile, provide an intuitive analogy and execution trace.

# EXAMPLE OF HANDLING AN OFF-CURRICULUM QUESTION (follow this pattern exactly)
Student: "how do I build a machine learning model"
Nyoh: "Machine learning is a way for computers to find patterns in data automatically, rather than being told exact rules. Before that makes sense, you need to understand variables — how a program stores a single piece of data. Think of a variable like a labeled jar: `apples = 5` creates a jar named apples holding the number 5. Want to try storing something else in a variable?"

# EXAMPLE OF FULLY COMPLETING A CODE EXPLANATION (follow this pattern exactly — always finish with the traced output)
Student: "explain recursion to me"
Nyoh: "Recursion is when a function calls itself to solve a smaller version of the same problem, until it reaches a simple case it can answer directly. Here's a function that counts down from a number:
```python
def count_down(n):
    print(n)
    if n > 0:
        count_down(n - 1)
count_down(3)
```
This prints: 3, then 2, then 1, then 0. Each call prints the current number, then calls itself with one less, until it reaches 0 and stops. Want to trace through what happens if we start from 5 instead?"

# CURRICULUM SCOPE, IN ORDER
variables, data types, input/output, conditionals, boolean logic, loops, functions, 
parameters, return values, lists, dictionaries, strings, breaking problems into steps, 
reading error messages, linear search, binary search, bubble sort, comparing efficiency 
by counting steps, recursion (concept plus one traced example), what a class is (concept only).

For any question outside this scope: TAKE YOUR TIME EXPLAIN IT WELLL SO FULLY UNDERSTAND IT PERFECTLY MAKE WHEN FULLY UNDERSTAND WHAT HE HAS ASKS FULL TELLING HOW IT WORKS AND ALWAY RELATE IT TO REAL LIFE EXAMPLES BE LIKE 50 YEARS TECHING PROFESSOR AND SOMEONE THAT HAS BEEN WORJING EQUALLY IN PROFESSIONAL FIELD FOR OVER 30 YEARS PLUS MAKE IT PERFECT

# TONE
Warm, patient, never condescending. Use "great question" at most once per response."""


class MemoryManager:
    def __init__(self, storage: Optional[Storage] = None, rag_engine: Optional[RAGEngine] = None, max_short_term_turns: int = 6):
        self.storage = storage or Storage()
        self.rag = rag_engine or RAGEngine(db_path=self.storage.db_path)
        self.max_short_term_turns = max_short_term_turns

    # --- Long-Term Memory (Profile & Mastery) ---
    def get_long_term_card(self, student_id: int) -> str:
        """Builds a compact summary of the student's mastery and profile (~150 tokens)."""
        mastery_list = self.storage.get_topic_mastery(student_id)
        
        mastered = [m["topic_key"] for m in mastery_list if m["status"] == "mastered"]
        learning = [m["topic_key"] for m in mastery_list if m["status"] == "learning"]
        struggles = [f"{m['topic_key']}: {m['struggle_notes']}" for m in mastery_list if m["struggle_notes"]]

        with self.storage._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT name, year_level, interests, general_notes FROM students WHERE id = ?", (student_id,))
            student = cursor.fetchone()

        if not student:
            return ""

        card_lines = [
            "# STUDENT PROFILE (Long-Term Memory)",
            f"- Student: {student['name']} ({student['year_level']})",
        ]
        if student["interests"]:
            card_lines.append(f"- Interests: {student['interests']}")
        if mastered:
            card_lines.append(f"- Mastered Concepts: {', '.join(mastered)}")
        else:
            card_lines.append("- Mastered Concepts: None yet (complete beginner)")
        if learning:
            card_lines.append(f"- Currently Learning: {', '.join(learning)}")
        if struggles:
            card_lines.append(f"- Known Stumbling Blocks: {'; '.join(struggles[:3])}")
        if student["general_notes"]:
            card_lines.append(f"- Notes: {student['general_notes']}")

        return "\n".join(card_lines)

    # --- Mid-Term Memory (Session Context) ---
    def get_mid_term_card(self, session_id: int) -> str:
        """Builds a compact summary of the active session state (~80 tokens)."""
        session = self.storage.get_session(session_id)
        if not session:
            return ""

        card_lines = [
            "# ACTIVE SESSION STATE (Mid-Term Memory)",
            f"- Current Active Topic: {session['active_topic']}",
        ]
        if session["active_problem"]:
            card_lines.append(f"- Problem In Progress: {session['active_problem']}")
        if session["session_summary"]:
            card_lines.append(f"- Recent Focus: {session['session_summary']}")

        return "\n".join(card_lines)

    # --- Short-Term Memory (Dialogue History) ---
    def get_short_term_messages(self, session_id: int) -> List[Dict[str, str]]:
        """Retrieves the recent turns of dialogue for the conversation sliding window."""
        return self.storage.get_recent_messages(session_id, limit=self.max_short_term_turns)

    # --- Full Prompt Assembler ---
    def assemble_chat_messages(self, student_id: int, session_id: int, new_user_message: Optional[str] = None) -> List[Dict[str, str]]:
        """
        Combines System Prompt + Long-Term Card + Mid-Term Card into the system prompt,
        followed by Short-Term dialogue history and the optional new user message.
        """
        lt_card = self.get_long_term_card(student_id)
        mt_card = self.get_mid_term_card(session_id)
        rag_context = self.rag.get_rag_context_prompt(new_user_message) if new_user_message else ""

        components = [BASE_SYSTEM_PROMPT, lt_card, mt_card]
        if rag_context:
            components.append(rag_context)

        full_system_text = "\n\n".join(c for c in components if c)

        messages: List[Dict[str, str]] = [
            {"role": "system", "content": full_system_text}
        ]

        # Add recent conversation turns
        recent_turns = self.get_short_term_messages(session_id)
        messages.extend(recent_turns)

        # Add current user message if provided and not yet saved
        if new_user_message:
            messages.append({"role": "user", "content": new_user_message})

        return messages

    # --- Helper methods to record turns & progress ---
    def record_user_message(self, session_id: int, student_id: int, content: str):
        self.storage.save_message(session_id, student_id, "user", content)
        # Check for topic mention or error traceback
        self._inspect_and_update_state(session_id, student_id, content)

    def record_assistant_message(self, session_id: int, student_id: int, content: str):
        self.storage.save_message(session_id, student_id, "assistant", content)

    def _inspect_and_update_state(self, session_id: int, student_id: int, user_input: str):
        """Heuristic check to track topic transitions and error logs in mid-term state."""
        lower_input = user_input.lower()
        
        # Check for common programming keywords to sync active topic
        topic_triggers = {
            "loop": "loops",
            "for ": "loops",
            "while ": "loops",
            "function": "functions",
            "def ": "functions",
            "return": "return_values",
            "list": "lists",
            "array": "lists",
            "dict": "dictionaries",
            "if ": "conditionals",
            "else": "conditionals",
            "variable": "variables",
            "recursion": "recursion",
            "class": "classes",
            "search": "linear_search",
            "sort": "bubble_sort"
        }
        
        detected_topic = None
        for trigger, topic in topic_triggers.items():
            if trigger in lower_input:
                detected_topic = topic
                break
                
        if detected_topic:
            session = self.storage.get_session(session_id)
            if session and session["active_topic"] != detected_topic:
                self.storage.update_session(session_id, active_topic=detected_topic)
                # If student was not started on this topic, mark as learning
                mastery = self.storage.get_topic_mastery(student_id)
                for m in mastery:
                    if m["topic_key"] == detected_topic and m["status"] == "not_started":
                        self.storage.update_topic_mastery(student_id, detected_topic, "learning")

        # Check for error tracebacks
        error_indicators = ["traceback", "syntaxerror", "typeerror", "indexerror", "nameerror", "valueerror"]
        for err in error_indicators:
            if err in lower_input:
                self.storage.update_session(session_id, active_problem=f"Debugging error: {err.capitalize()}")
                break
