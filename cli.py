"""
cli.py - Interactive CLI for Local Python Tutor ("Nyoh") with 3-Tier Memory.
Run this script to chat with Nyoh in the terminal.
"""

import sys
import os
from storage import Storage
from memory import MemoryManager
from tutor import LocalTutor

def print_separator():
    print("-" * 65)

def main():
    print("=" * 65)
    print("   NYOH - LOCAL AI PYTHON TUTOR (3-Tier Memory Engine)")
    print("=" * 65)

    storage = Storage()
    memory_mgr = MemoryManager(storage=storage)

    # 1. Student Onboarding / Login
    default_name = "Alex"
    try:
        student_name = input(f"Enter your student name [{default_name}]: ").strip()
    except (EOFError, KeyboardInterrupt):
        print("\nExiting.")
        return

    if not student_name:
        student_name = default_name

    year_level = "Year 1"
    student = storage.get_or_create_student(student_name, year_level)
    student_id = student["id"]

    # 2. Session Initialization
    session_id = storage.start_session(student_id)
    session = storage.get_session(session_id)

    print(f"\nWelcome back, {student['name']} ({student['year_level']})!")
    print(f"Active Session #{session_id} | Starting Topic: {session['active_topic']}")
    print("\nCommands available:")
    print("  /profile             - View your Long-Term learning card & mastery")
    print("  /session             - View your Mid-Term session state")
    print("  /history             - View your Short-Term dialogue buffer")
    print("  /topic <topic_name>  - Change active topic (e.g., /topic loops)")
    print("  /master <topic_name> - Mark a topic as mastered")
    print("  /struggle <topic> <note> - Record a stumbling block")
    print("  /exit or /quit       - End tutoring session")
    print_separator()

    # 3. Load Tutor Model
    try:
        tutor = LocalTutor(memory_manager=memory_mgr)
    except Exception as e:
        print(f"\nError initializing local tutor: {e}")
        return

    print("\nNyoh is ready! Ask your question or introduce what you want to learn.")
    print_separator()

    # 4. Interactive Chat Loop
    while True:
        try:
            user_input = input(f"\n[{student_name}] > ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nEnding session...")
            break

        if not user_input:
            continue

        # Handle Commands
        cmd_lower = user_input.lower()
        if cmd_lower in ["/exit", "/quit", "exit", "quit"]:
            summary_input = input("Any summary note for this session? (Press Enter to skip): ").strip()
            storage.end_session(session_id, summary=summary_input if summary_input else "Session completed.")
            print(f"Session #{session_id} saved. Great work today, {student_name}!")
            break

        elif cmd_lower == "/profile":
            print("\n" + memory_mgr.get_long_term_card(student_id))
            mastery_list = storage.get_topic_mastery(student_id)
            print("\nFull Curriculum Status:")
            for m in mastery_list:
                status_icon = "✓" if m["status"] == "mastered" else ("⏳" if m["status"] == "learning" else "○")
                struggle = f" | Struggle: {m['struggle_notes']}" if m["struggle_notes"] else ""
                print(f"  {status_icon} {m['topic_key']:<22} [{m['status']}]{struggle}")
            print_separator()
            continue

        elif cmd_lower == "/session":
            print("\n" + memory_mgr.get_mid_term_card(session_id))
            print_separator()
            continue

        elif cmd_lower == "/history":
            history = memory_mgr.get_short_term_messages(session_id)
            print(f"\n--- Short-Term Dialogue History ({len(history)} turns) ---")
            for msg in history:
                speaker = "Nyoh" if msg["role"] == "assistant" else student_name
                print(f"[{speaker}]: {msg['content']}\n")
            print_separator()
            continue

        elif cmd_lower.startswith("/topic "):
            new_topic = user_input.split(" ", 1)[1].strip()
            storage.update_session(session_id, active_topic=new_topic)
            storage.update_topic_mastery(student_id, new_topic, "learning")
            print(f"Active topic updated to: {new_topic}")
            continue

        elif cmd_lower.startswith("/master "):
            topic = user_input.split(" ", 1)[1].strip()
            storage.update_topic_mastery(student_id, topic, "mastered")
            print(f"Topic '{topic}' marked as mastered! Added to Long-Term Memory.")
            continue

        elif cmd_lower.startswith("/struggle "):
            parts = user_input.split(" ", 2)
            if len(parts) >= 3:
                topic = parts[1].strip()
                notes = parts[2].strip()
                storage.update_topic_mastery(student_id, topic, "learning", struggle_notes=notes)
                print(f"Recorded struggle for '{topic}': {notes}")
            else:
                print("Usage: /struggle <topic_key> <notes>")
            continue

        # Chat with Tutor (Streaming output)
        print(f"\n[Nyoh] > ", end="", flush=True)
        try:
            for token in tutor.chat_stream(student_id, session_id, user_input):
                print(token, end="", flush=True)
            print()
        except Exception as e:
            print(f"\n[Error generating response]: {e}")

    print("Goodbye!")

if __name__ == "__main__":
    main()
