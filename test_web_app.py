"""HTTP smoke tests for Nyoh's local Flask application."""
import os
import sys
import tempfile
import types
import unittest
from unittest.mock import patch

# The web/API tests do not need to load a multi-gigabyte GGUF model.
fake_llama = types.ModuleType("llama_cpp")
fake_llama.Llama = object
sys.modules.setdefault("llama_cpp", fake_llama)

import app as nyoh_app
from storage import Storage
from memory import MemoryManager
from rag import RAGEngine


class FakeTutor:
    def generate_text(self, prompt, **kwargs):
        return "# Overview\\nThis is a locally generated test document.\\n- First point\\n- Second point"

    def chat(self, student_id, session_id, message, **kwargs):
        nyoh_app.memory.record_user_message(session_id, student_id, message)
        reply = "Local test response: " + message
        nyoh_app.memory.record_assistant_message(session_id, student_id, reply)
        return reply


class WebAppTests(unittest.TestCase):
    def setUp(self):
        self.old_cwd = os.getcwd()
        self.tmp = tempfile.TemporaryDirectory()
        os.chdir(self.tmp.name)
        self.storage = Storage(os.path.join(self.tmp.name, "test.db"))
        self.rag = RAGEngine(db_path=self.storage.db_path)
        nyoh_app.storage = self.storage
        nyoh_app.rag = self.rag
        nyoh_app.memory = MemoryManager(storage=self.storage, rag_engine=self.rag)
        nyoh_app._tutor = FakeTutor()
        nyoh_app._model_error = None
        nyoh_app.app.config.update(TESTING=True)
        self.client = nyoh_app.app.test_client()
        self.student = self.client.get("/api/bootstrap?name=Test%20Learner").get_json()["student"]

    def tearDown(self):
        nyoh_app._tutor = None
        os.chdir(self.old_cwd)
        self.tmp.cleanup()

    def test_create_pdf_generates_downloadable_document_offline(self):
        response = self.client.post("/api/create/pdf", json={
            "student_id": self.student["id"], "kind": "study_guide",
            "title": "Database Normalization",
            "prompt": "Explain 1NF, 2NF and 3NF with a worked example and revision questions."
        })
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.mimetype, "application/pdf")
        self.assertTrue(response.data.startswith(b"%PDF-"))
        self.assertIn("database-normalization.pdf", response.headers.get("Content-Disposition", ""))

    def test_create_pdf_rejects_invalid_type_and_short_prompt(self):
        invalid_type = self.client.post("/api/create/pdf", json={
            "student_id": self.student["id"], "kind": "spreadsheet", "prompt": "Make something useful"
        })
        short_prompt = self.client.post("/api/create/pdf", json={
            "student_id": self.student["id"], "kind": "lesson", "prompt": "Hi"
        })
        self.assertEqual(invalid_type.status_code, 400)
        self.assertEqual(short_prompt.status_code, 400)

    def test_voice_status_endpoint_is_available_without_loading_models(self):
        response = self.client.get("/api/voice/status")
        self.assertEqual(response.status_code, 200)
        self.assertIn("voices", response.get_json())

    def test_transcription_requires_audio_file(self):
        response = self.client.post("/api/voice/transcribe", data={})
        self.assertEqual(response.status_code, 400)

    def test_speech_output_rejects_invalid_voice(self):
        response = self.client.post("/api/voice/speak", json={"text": "Hello Nyoh", "voice": "robot"})
        self.assertEqual(response.status_code, 400)

    def test_transcription_returns_text_and_deletes_temporary_audio(self):
        captured = {}
        def fake_transcribe(path):
            captured["path"] = path
            self.assertTrue(os.path.isfile(path))
            return "recognized words"
        with patch.object(nyoh_app.voice_service, "transcribe", side_effect=fake_transcribe):
            response = self.client.post(
                "/api/voice/transcribe",
                data={"audio": ( __import__("io").BytesIO(b"fake audio"), "recording.webm")},
                content_type="multipart/form-data",
            )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json()["text"], "recognized words")
        self.assertFalse(os.path.exists(captured["path"]))

    def test_transcription_reports_missing_local_model(self):
        with patch.object(nyoh_app.voice_service, "transcribe", side_effect=nyoh_app.VoiceUnavailableError("Whisper model missing")):
            response = self.client.post(
                "/api/voice/transcribe",
                data={"audio": (__import__("io").BytesIO(b"fake audio"), "recording.webm")},
                content_type="multipart/form-data",
            )
        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.get_json()["code"], "VOICE_NOT_CONFIGURED")

    def test_speech_output_returns_wav_for_selected_voice(self):
        with patch.object(nyoh_app.voice_service, "synthesize", return_value=b"RIFFfakewav"):
            response = self.client.post("/api/voice/speak", json={"text": "Hello Nyoh", "voice": "female"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.mimetype, "audio/wav")

    def test_speech_output_rejects_empty_and_oversized_text(self):
        empty = self.client.post("/api/voice/speak", json={"text": " ", "voice": "female"})
        oversized = self.client.post("/api/voice/speak", json={"text": "x" * 12001, "voice": "female"})
        self.assertEqual(empty.status_code, 400)
        self.assertEqual(oversized.status_code, 400)

    def test_home_page_renders(self):
        response = self.client.get("/")
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Nyoh", response.data)

    def test_bootstrap_resumes_existing_profile_without_name(self):
        response = self.client.get("/api/bootstrap")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json()["student"]["id"], self.student["id"])

    def test_bootstrap_creates_profile_and_curriculum(self):
        response = self.client.get("/api/bootstrap?name=Test%20Learner")
        self.assertEqual(response.status_code, 200)
        data = response.get_json()
        self.assertEqual(len(data["topics"]), 20)
        self.assertEqual(data["student"]["name"], "Test Learner")

    def test_session_chat_and_history_round_trip(self):
        created = self.client.post("/api/sessions", json={"student_id": self.student["id"]})
        self.assertEqual(created.status_code, 200)
        sid = created.get_json()["session_id"]
        reply = self.client.post("/api/chat", json={
            "student_id": self.student["id"], "session_id": sid, "message": "Explain variables"
        })
        self.assertEqual(reply.status_code, 200)
        self.assertEqual(reply.get_json()["reply"], "Local test response: Explain variables")
        history = self.client.get(f"/api/sessions/{sid}?student_id={self.student['id']}")
        self.assertEqual(history.status_code, 200)
        self.assertEqual([m["role"] for m in history.get_json()["messages"]], ["user", "assistant"])

    def test_session_cannot_be_read_by_another_learner(self):
        sid = self.client.post("/api/sessions", json={"student_id": self.student["id"]}).get_json()["session_id"]
        other = self.client.get("/api/bootstrap?name=Another%20Learner").get_json()["student"]
        response = self.client.get(f"/api/sessions/{sid}?student_id={other['id']}")
        self.assertEqual(response.status_code, 404)

    def test_bootstrap_creates_neutral_profile_without_name(self):
        empty_storage = Storage(os.path.join(self.tmp.name, "empty.db"))
        nyoh_app.storage = empty_storage
        nyoh_app.memory = MemoryManager(storage=empty_storage)
        response = self.client.get("/api/bootstrap")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json()["student"]["name"], "Learner")

    def test_profile_saves_structured_learning_context(self):
        response = self.client.put("/api/profile", json={
            "student_id": self.student["id"], "name": "", "year_level": "Year 2",
            "field_of_study": "Computer Engineering", "learning_goals": "Learn machine learning",
            "preferred_language": "English", "explanation_level": "detailed",
            "interests": "AI", "general_notes": "Current learner context",
            "teaching_preferences": "Use worked examples"
        })
        self.assertEqual(response.status_code, 200)
        profile = response.get_json()["student"]
        self.assertEqual(profile["name"], self.student["name"])
        self.assertEqual(profile["field_of_study"], "Computer Engineering")
        self.assertEqual(profile["learning_goals"], "Learn machine learning")
        self.assertEqual(profile["explanation_level"], "detailed")

    def test_bootstrap_creates_neutral_profile_without_name(self):
        empty_storage = Storage(os.path.join(self.tmp.name, "empty.db"))
        nyoh_app.storage = empty_storage
        nyoh_app.memory = MemoryManager(storage=empty_storage)
        response = self.client.get("/api/bootstrap")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json()["student"]["name"], "Learner")

    def test_profile_saves_structured_learning_context(self):
        response = self.client.put("/api/profile", json={
            "student_id": self.student["id"], "name": "", "year_level": "Year 2",
            "field_of_study": "Computer Engineering", "learning_goals": "Learn machine learning",
            "preferred_language": "English", "explanation_level": "detailed",
            "interests": "AI", "general_notes": "Current learner context",
            "teaching_preferences": "Use worked examples"
        })
        self.assertEqual(response.status_code, 200)
        profile = response.get_json()["student"]
        self.assertEqual(profile["name"], self.student["name"])
        self.assertEqual(profile["field_of_study"], "Computer Engineering")
        self.assertEqual(profile["learning_goals"], "Learn machine learning")
        self.assertEqual(profile["explanation_level"], "detailed")

    def test_preferences_and_topic_progress_persist(self):
        saved = self.client.put("/api/profile", json={
            "student_id": self.student["id"], "interests": "AI",
            "general_notes": "Computer engineering", "teaching_preferences": "Use examples"
        })
        self.assertEqual(saved.status_code, 200)
        self.assertEqual(saved.get_json()["student"]["interests"], "AI")
        topic = self.client.put("/api/topics/variables", json={
            "student_id": self.student["id"], "status": "mastered"
        })
        self.assertEqual(topic.status_code, 200)
        self.assertEqual(next(x for x in topic.get_json()["topics"] if x["topic_key"] == "variables")["status"], "mastered")

    def test_chat_summary_requires_owned_nonempty_session(self):
        sid = self.client.post("/api/sessions", json={"student_id": self.student["id"]}).get_json()["session_id"]
        empty = self.client.post(f"/api/sessions/{sid}/summary", json={"student_id": self.student["id"]})
        self.assertEqual(empty.status_code, 400)
        denied = self.client.post(f"/api/sessions/{sid}/summary", json={"student_id": 999})
        self.assertEqual(denied.status_code, 404)

    def test_invalid_topic_and_empty_chat_are_rejected(self):
        bad_topic = self.client.put("/api/topics/not-a-topic", json={
            "student_id": self.student["id"], "status": "mastered"
        })
        self.assertEqual(bad_topic.status_code, 400)
        empty = self.client.post("/api/chat", json={
            "student_id": self.student["id"], "session_id": 1, "message": " "
        })
        self.assertEqual(empty.status_code, 400)

    def test_chat_rejects_unknown_specialist_mode(self):
        sid = self.client.post("/api/sessions", json={"student_id": self.student["id"]}).get_json()["session_id"]
        response = self.client.post("/api/chat", json={"student_id": self.student["id"], "session_id": sid, "message": "Explain", "mode": "made_up"})
        self.assertEqual(response.status_code, 400)
        self.assertIn("Unknown specialist mode", response.get_json()["error"])

    def test_chat_accepts_known_specialist_mode(self):
        sid = self.client.post("/api/sessions", json={"student_id": self.student["id"]}).get_json()["session_id"]
        response = self.client.post("/api/chat", json={"student_id": self.student["id"], "session_id": sid, "message": "Explain", "mode": "hardware_engineer"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json()["mode"], "hardware_engineer")

    def test_specialist_mode_is_saved_per_conversation(self):
        sid = self.client.post("/api/sessions", json={"student_id": self.student["id"]}).get_json()["session_id"]
        saved = self.client.put(f"/api/sessions/{sid}/mode", json={"student_id": self.student["id"], "mode": "ai_engineer"})
        self.assertEqual(saved.status_code, 200)
        self.assertEqual(saved.get_json()["session"]["specialist_mode"], "ai_engineer")
        loaded = self.client.get(f"/api/sessions/{sid}?student_id={self.student['id']}")
        self.assertEqual(loaded.get_json()["session"]["specialist_mode"], "ai_engineer")

    def test_specialist_mode_update_checks_session_ownership(self):
        sid = self.client.post("/api/sessions", json={"student_id": self.student["id"]}).get_json()["session_id"]
        denied = self.client.put(f"/api/sessions/{sid}/mode", json={"student_id": 999, "mode": "researcher"})
        self.assertEqual(denied.status_code, 404)


if __name__ == "__main__":
    unittest.main()
