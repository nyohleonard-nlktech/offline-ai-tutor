"""
test_model.py - Integration demonstration of Local Tutor ("Nyoh") with 3-Tier Memory.
Runs a multi-turn conversation simulation verifying personalized recall and curriculum grounding.
"""

from storage import Storage
from memory import MemoryManager
from tutor import LocalTutor

def run_memory_demo():
    print("=" * 65)
    print("DEMO: NYOH LOCAL TUTOR WITH 3-TIER MEMORY")
    print("=" * 65)

    storage = Storage()
    memory = MemoryManager(storage=storage)

    # 1. Setup Student Long-Term Profile
    student = storage.get_or_create_student("Alex", "Year 1")
    student_id = student["id"]
    
    # Mark variables as mastered, and record a struggle with loops
    storage.update_topic_mastery(student_id, "variables", "mastered")
    storage.update_topic_mastery(student_id, "loops", "learning", struggle_notes="Confuses 0-indexing in range(n)")

    # 2. Start a Mid-Term Session
    session_id = storage.start_session(student_id, active_topic="loops")
    print(f"Student: {student['name']} ({student['year_level']})")
    print(f"Session ID: {session_id}")
    print("\n--- Long-Term Card in Prompt ---")
    print(memory.get_long_term_card(student_id))
    print("\n--- Mid-Term Card in Prompt ---")
    print(memory.get_mid_term_card(session_id))
    print("=" * 65)

    # 3. Initialize Tutor
    tutor = LocalTutor(memory_manager=memory)

    # 4. Multi-Turn Dialogue
    dialogue_questions = [
        "Hi Nyoh, I'm trying to write a loop to print numbers up to 3, but I'm getting confused.",
        "What happens if I write range(3)? What are the exact numbers it gives?"
    ]

    for turn_idx, question in enumerate(dialogue_questions, 1):
        print(f"\n[Turn {turn_idx}] Alex: {question}")
        print("[Nyoh]: ", end="", flush=True)
        for token in tutor.chat_stream(student_id, session_id, question, max_tokens=250):
            print(token, end="", flush=True)
        print()

    # 5. Check Short-Term Memory state
    history = memory.get_short_term_messages(session_id)
    print("\n" + "=" * 65)
    print(f"Short-Term Messages Stored in Session: {len(history)}")
    for msg in history:
        print(f"- {msg['role']}: {msg['content'][:60]}...")
    print("=" * 65)

if __name__ == "__main__":
    run_memory_demo()
