"""
Nyoh local web application.
Run with: python app.py
The app binds to localhost by default; it is intended for a trusted local device.
"""
import os
import threading
from flask import Flask, jsonify, request, render_template
from storage import Storage
from memory import MemoryManager
from tutor import LocalTutor, DEFAULT_MODEL_PATH
from rag import RAGEngine

app = Flask(__name__)
app.config["JSON_SORT_KEYS"] = False
storage = Storage()
memory = MemoryManager(storage=storage)
rag = RAGEngine(db_path=storage.db_path)
_tutor = None
_tutor_lock = threading.Lock()


def get_tutor():
    global _tutor
    if _tutor is None:
        with _tutor_lock:
            if _tutor is None:
                _tutor = LocalTutor(memory_manager=memory)
    return _tutor


def owned_session(session_id, student_id):
    session = storage.get_session(session_id)
    if not session or int(session["student_id"]) != int(student_id):
        return None
    return session


@app.get("/")
def home():
    return render_template("index.html")


@app.get("/api/bootstrap")
def bootstrap():
    name = request.args.get("name", "").strip()
    if not name:
        return jsonify({"error": "Enter your learner name to continue."}), 400
    student = storage.get_or_create_student(name)
    sessions = storage.get_student_sessions(student["id"])
    topics = storage.get_topic_mastery(student["id"])
    counts = {status: sum(1 for t in topics if t["status"] == status)
              for status in ("mastered", "learning", "not_started")}
    return jsonify({
        "student": student,
        "sessions": sessions,
        "topics": topics,
        "counts": counts,
        "model_available": os.path.isfile(DEFAULT_MODEL_PATH),
        "model_path": DEFAULT_MODEL_PATH,
        "rag_chunks": rag.get_chunk_count(),
    })


@app.post("/api/sessions")
def create_session():
    data = request.get_json(silent=True) or {}
    student_id = data.get("student_id")
    if not student_id or not storage.get_student(int(student_id)):
        return jsonify({"error": "Learner profile not found."}), 404
    session_id = storage.start_session(int(student_id))
    return jsonify({"session_id": session_id, "session": storage.get_session(session_id)})


@app.get("/api/sessions/<int:session_id>")
def session_messages(session_id):
    student_id = request.args.get("student_id", type=int)
    session = owned_session(session_id, student_id) if student_id else None
    if not session:
        return jsonify({"error": "Conversation not found."}), 404
    return jsonify({"session": session, "messages": storage.get_all_session_messages(session_id)})


@app.post("/api/chat")
def chat():
    data = request.get_json(silent=True) or {}
    student_id = data.get("student_id")
    session_id = data.get("session_id")
    message = str(data.get("message", "")).strip()
    if not student_id or not storage.get_student(int(student_id)):
        return jsonify({"error": "Learner profile not found."}), 404
    if not message:
        return jsonify({"error": "Write a message first."}), 400
    if not session_id or not owned_session(int(session_id), int(student_id)):
        return jsonify({"error": "Choose or create a conversation first."}), 404
    try:
        reply = get_tutor().chat(int(student_id), int(session_id), message)
        return jsonify({"reply": reply, "session": storage.get_session(int(session_id))})
    except FileNotFoundError as exc:
        return jsonify({"error": str(exc), "code": "MODEL_MISSING"}), 503
    except Exception as exc:
        app.logger.exception("Tutor response failed")
        return jsonify({"error": f"Tutor error: {exc}"}), 500


@app.put("/api/profile")
def update_profile():
    data = request.get_json(silent=True) or {}
    student_id = data.get("student_id")
    if not student_id or not storage.get_student(int(student_id)):
        return jsonify({"error": "Learner profile not found."}), 404
    storage.update_student_notes(
        int(student_id),
        interests=str(data.get("interests", ""))[:2000],
        general_notes=str(data.get("general_notes", ""))[:4000],
        teaching_preferences=str(data.get("teaching_preferences", ""))[:4000],
    )
    return jsonify({"student": storage.get_student(int(student_id))})


@app.put("/api/topics/<topic_key>")
def update_topic(topic_key):
    data = request.get_json(silent=True) or {}
    student_id = data.get("student_id")
    status = data.get("status")
    valid_topics = {item[0] for item in __import__("storage").CURRICULUM_TOPICS}
    if topic_key not in valid_topics or status not in {"not_started", "learning", "mastered"}:
        return jsonify({"error": "Invalid topic or status."}), 400
    if not student_id or not storage.get_student(int(student_id)):
        return jsonify({"error": "Learner profile not found."}), 404
    storage.update_topic_mastery(int(student_id), topic_key, status)
    return jsonify({"topics": storage.get_topic_mastery(int(student_id))})


@app.get("/api/health")
def health():
    return jsonify({"status": "ok", "model_file_present": os.path.isfile(DEFAULT_MODEL_PATH),
                    "model_loaded": _tutor is not None, "database": storage.db_path})


if __name__ == "__main__":
    app.run(host=os.environ.get("NYOH_HOST", "127.0.0.1"),
            port=int(os.environ.get("NYOH_PORT", "5000")), debug=False, threaded=True)
