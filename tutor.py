"""
tutor.py - Local LLM Python Tutor Engine ("Nyoh") with 3-Tier Memory.
Runs inference locally via llama-cpp-python and integrates with MemoryManager.
"""

import os
from typing import Generator, Dict, Any, Optional
from llama_cpp import Llama
from memory import MemoryManager
from storage import Storage

DEFAULT_MODEL_PATH = os.path.join("models", "qwen2.5-3b-instruct-q4_k_m.gguf")


class LocalTutor:
    def __init__(self, model_path: str = DEFAULT_MODEL_PATH, n_ctx: int = 4096, memory_manager: Optional[MemoryManager] = None):
        self.model_path = model_path
        self.n_ctx = n_ctx
        self.memory = memory_manager or MemoryManager()
        self.llm = None
        self._load_model()

    def _load_model(self):
        if not os.path.exists(self.model_path):
            raise FileNotFoundError(f"Model file not found at: {self.model_path}")
        
        print(f"Loading local tutor model from {self.model_path} (n_ctx={self.n_ctx})...")
        self.llm = Llama(
            model_path=self.model_path,
            n_ctx=self.n_ctx,
            verbose=False
        )
        print("Tutor model ready.")

    def chat(self, student_id: int, session_id: int, user_message: str, temperature: float = 0.2, max_tokens: int = 400, source_doc: Optional[str] = None, document_id: Optional[int] = None) -> str:
        """Non-streaming response generator with memory recording."""
        # 1. Assemble messages with long-term, mid-term, and short-term memory
        messages = self.memory.assemble_chat_messages(student_id, session_id, new_user_message=user_message, source_doc=source_doc, document_id=document_id)

        # 2. Record the user message into memory
        self.memory.record_user_message(session_id, student_id, user_message)

        # 3. Call local LLM
        response = self.llm.create_chat_completion(
            messages=messages,
            temperature=temperature,
            max_tokens=max_tokens
        )
        assistant_reply = response["choices"][0]["message"]["content"]

        # 4. Record assistant reply into memory
        self.memory.record_assistant_message(session_id, student_id, assistant_reply)

        return assistant_reply

    def chat_stream(self, student_id: int, session_id: int, user_message: str, temperature: float = 0.2, max_tokens: int = 400) -> Generator[str, None, None]:
        """Streaming response generator for fast UI/CLI rendering with memory recording."""
        messages = self.memory.assemble_chat_messages(student_id, session_id, new_user_message=user_message)
        self.memory.record_user_message(session_id, student_id, user_message)

        response_stream = self.llm.create_chat_completion(
            messages=messages,
            temperature=temperature,
            max_tokens=max_tokens,
            stream=True
        )

        full_reply = []
        for chunk in response_stream:
            delta = chunk["choices"][0].get("delta", {})
            token_text = delta.get("content", "")
            if token_text:
                full_reply.append(token_text)
                yield token_text

        # Record assistant reply once stream completes
        complete_text = "".join(full_reply)
        self.memory.record_assistant_message(session_id, student_id, complete_text)

    def generate_text(self, prompt: str, temperature: float = 0.2, max_tokens: int = 1200) -> str:
        """Run a one-off local generation without adding it to a chat history."""
        response = self.llm.create_chat_completion(
            messages=[
                {"role": "system", "content": "You are Nyoh, an accurate study assistant. Use only the supplied source material when asked to summarise it. Be clear, structured, and do not invent facts."},
                {"role": "user", "content": prompt},
            ],
            temperature=temperature,
            max_tokens=max_tokens,
        )
        return response["choices"][0]["message"]["content"].strip()
