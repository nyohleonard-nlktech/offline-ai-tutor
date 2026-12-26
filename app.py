"""Nyoh local-first learning studio. Start with: python app.py"""
import os
import threading
from flask import Flask, jsonify, request, render_template
from storage import Storage, CURRICULUM_TOPICS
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
_model_error = None

def get_tutor():
    global _tutor, _model_error
    if _tutor is None:
        with _tutor_lock:
            if _tutor is None:
                try:
                    _tutor = LocalTutor(memory_manager=memory)
                    _model_error = None
                except Exception as exc:
                    _model_error = str(exc)
                    raise
    return _tutor

def json_error(message, status=400, code=None):
    payload = {"error": message}
    if code:
        payload["code"] = code
    return jsonify(payload), status

def valid_student(student_id):
    try:
        return storage.get_student(int(student_id)) if student_id is not None else None
    except (TypeError, ValueError):
        return None

def owned_session(session_id, student_id):
    try:
        session = storage.get_session(int(session_id))
        if session and int(session["student_id"]) == int(student_id):
            return session
    except (TypeError, ValueError):
        pass
    return None

@app.get("/")
def home():
    return render_template("index.html")

@app.get("/api/bootstrap")
def bootstrap():
    name = request.args.get("name", "").strip()
    if not name:
        return json_error("Enter your learner name to continue.")
    if len(name) > 60:
        return json_error("Your name must be 60 characters or fewer.")
    student = storage.get_or_create_student(name)
    sessions = storage.get_student_sessions(student["id"])
    topics = storage.get_topic_mastery(student["id"])
    counts = {status: sum(1 for t in topics if t["status"] == status)
              for status in ("mastered", "learning", "not_started")}
    return jsonify({"student": student, "sessions": sessions, "topics": topics,
        "counts": counts, "model_available": os.path.isfile(DEFAULT_MODEL_PATH),
        "model_loaded": _tutor is not None, "model_error": _model_error,
        "model_path": DEFAULT_MODEL_PATH, "rag_chunks": rag.get_chunk_count(),
        "resource_files": [f for f in os.listdir("resources") if f.lower().endswith(".pdf")]
            if os.path.isdir("resources") else []})

@app.post("/api/sessions")
def create_session():
    data = request.get_json(silent=True) or {}
    student = valid_student(data.get("student_id"))
    if not student:
        return json_error("Learner profile not found.", 404)
    session_id = storage.start_session(student["id"])
    return jsonify({"session_id": session_id, "session": storage.get_session(session_id)})

@app.get("/api/sessions/<int:session_id>")
def session_messages(session_id):
    student_id = request.args.get("student_id", type=int)
    session = owned_session(session_id, student_id) if student_id else None
    if not session:
        return json_error("Conversation not found.", 404)
    return jsonify({"session": session, "messages": storage.get_all_session_messages(session_id)})

@app.delete("/api/sessions/<int:session_id>")
def delete_session(session_id):
    data = request.get_json(silent=True) or {}
    student = valid_student(data.get("student_id"))
    if not student or not owned_session(session_id, student["id"]):
        return json_error("Conversation not found.", 404)
    storage.delete_session(session_id)
    return jsonify({"deleted": True, "sessions": storage.get_student_sessions(student["id"])})

@app.post("/api/chat")
def chat():
    data = request.get_json(silent=True) or {}
    student = valid_student(data.get("student_id"))
    message = str(data.get("message", "")).strip()
    session_id = data.get("session_id")
    if not student:
        return json_error("Learner profile not found.", 404)
    if not message:
        return json_error("Write a message first.")
    if len(message) > 12000:
        return json_error("That message is too long. Please keep it under 12,000 characters.")
    if not session_id or not owned_session(session_id, student["id"]):
        return json_error("Choose or create a conversation first.", 404)
    try:
        reply = get_tutor().chat(student["id"], int(session_id), message)
        return jsonify({"reply": reply, "session": storage.get_session(int(session_id))})
    except FileNotFoundError as exc:
        return json_error(str(exc), 503, "MODEL_MISSING")
    except Exception:
        app.logger.exception("Tutor response failed")
        return json_error("Nyoh could not complete that response. Check that the local model and Python dependencies are available, then try again.", 500, "TUTOR_ERROR")

@app.put("/api/profile")
def update_profile():
    data = request.get_json(silent=True) or {}
    student = valid_student(data.get("student_id"))
    if not student:
        return json_error("Learner profile not found.", 404)
    storage.update_student_notes(student["id"],
        interests=str(data.get("interests", ""))[:2000],
        general_notes=str(data.get("general_notes", ""))[:4000],
        teaching_preferences=str(data.get("teaching_preferences", ""))[:4000])
    return jsonify({"student": storage.get_student(student["id"])})

@app.put("/api/topics/<topic_key>")
def update_topic(topic_key):
    data = request.get_json(silent=True) or {}
    student = valid_student(data.get("student_id"))
    status = data.get("status")
    if topic_key not in {item[0] for item in CURRICULUM_TOPICS} or status not in {"not_started", "learning", "mastered"}:
        return json_error("Invalid topic or status.")
    if not student:
        return json_error("Learner profile not found.", 404)
    storage.update_topic_mastery(student["id"], topic_key, status)
    return jsonify({"topics": storage.get_topic_mastery(student["id"])})

@app.post("/api/library/reindex")
def reindex_library():
    data = request.get_json(silent=True) or {}
    if not valid_student(data.get("student_id")):
        return json_error("Learner profile not found.", 404)
    try:
        count = rag.index_resources(force=True)
        return jsonify({"chunks": count, "files": [f for f in os.listdir("resources") if f.lower().endswith(".pdf")] if os.path.isdir("resources") else []})
    except Exception:
        app.logger.exception("Course library indexing failed")
        return json_error("Could not index the course PDFs. Check that resources/ contains readable PDF files.", 500)

@app.get("/api/health")
def health():
    return jsonify({"status": "ok", "model_file_present": os.path.isfile(DEFAULT_MODEL_PATH),
        "model_loaded": _tutor is not None, "model_error": _model_error,
        "database": storage.db_path, "rag_chunks": rag.get_chunk_count()})

if __name__ == "__main__":
    app.run(host=os.environ.get("NYOH_HOST", "127.0.0.1"),
        port=int(os.environ.get("NYOH_PORT", "5000")), debug=False, threaded=True)
