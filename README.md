<div align="center">
  <img src="https://images.unsplash.com/photo-1456324504439-367cee3b3c32?auto=format&fit=crop&w=1800&q=85" alt="A calm, focused study desk with books and notes" width="100%" />
  <br><br>
  <img src="https://img.shields.io/badge/LOCAL--FIRST-AI%20LEARNING-c5f36b?style=for-the-badge&labelColor=17200f" />
  <h1>Nyoh — Offline AI Learning Studio</h1>
  <p><strong>Your curiosity. Room to grow.</strong></p>
  <p>A private, personalised AI learning companion that runs on your own computer — with local chat, learner memory, a searchable PDF study library, and a prompt-driven document studio that creates downloadable PDFs.</p>
  <p>
    <img src="https://img.shields.io/badge/Python-3.10%2B-3776AB?style=flat-square&logo=python&logoColor=white" />
    <img src="https://img.shields.io/badge/LLM-Qwen%202.5%203B-8A63D2?style=flat-square" />
    <img src="https://img.shields.io/badge/Inference-Local-c5f36b?style=flat-square" />
    <img src="https://img.shields.io/badge/Backend-Flask-black?style=flat-square&logo=flask" />
    <img src="https://img.shields.io/badge/Database-SQLite-003B57?style=flat-square&logo=sqlite" />
  </p>
  <p><a href="#-quick-start">Quick start</a> · <a href="#-features">Features</a> · <a href="#-architecture">Architecture</a> · <a href="#-offline-pdf-learning">PDF learning</a> · <a href="#-roadmap">Roadmap</a></p>
</div>

---

## ✦ The idea

Most AI study assistants depend on cloud accounts, hosted models, and a permanent internet connection. Nyoh explores another path: **a personal learning environment where the model, learner memory, conversation history, and study materials can live on the learner's own computer.**

Nyoh began as a Python command-line tutor powered by a local Qwen model. It is evolving into a browser-based learning studio while preserving the original local inference engine and SQLite learning data.

The ambition is simple: make high-quality, adaptive learning more accessible — including for learners with unreliable or expensive internet access.

> Learn locally. Learn privately. Learn at your pace.

## ✧ Features

<table>
<tr>
<td width="50%" valign="top">

### 🧠 Personal learner memory
- Recent conversation context.
- Active topic and current learning focus.
- Long-term learner profile and curriculum mastery.
- Saved interests, goals and teaching preferences.

</td>
<td width="50%" valign="top">

### 💬 Chat and conversation history
- Browser-based study room.
- Persistent conversations in SQLite.
- Reopen and continue earlier sessions.
- Export conversations as plain text.
- Responsive desktop and mobile layouts.

</td>
</tr>
<tr>
<td width="50%" valign="top">

### 📚 Your own PDF study library
- Upload local PDF notes and textbooks.
- Extract text on-device.
- Split content into searchable passages.
- Ask questions using a selected document as context.
- Generate a structured study guide from your materials.

### ✍️ Create Studio — make your own documents
- Open **Create** separately from the PDF attachment button.
- Choose a study guide, study notes, exercises with an answer key, complete lesson, academic/technical report, or exam revision pack.
- Give the document a title and describe the exact content, level, examples and sections you want.
- Nyoh drafts the content with the local model and renders a real downloadable PDF on your computer.
- The PDF export uses ReportLab; no cloud AI API is required.

</td>
<td width="50%" valign="top">

### 🎯 Learning preferences and progress
- Save learner interests and background.
- Choose explanation styles and learning preferences.
- Track a 20-topic programming curriculum.
- Mark topics as not started, learning or mastered.
- See a suggested next learning focus.

</td>
</tr>
</table>

### The learning experience

<div align="center">
  <img src="https://images.unsplash.com/photo-1516321318423-f06f85e504b3?auto=format&fit=crop&w=1400&q=85" alt="A focused digital learning workspace" width="88%" />
  <sub>Illustrative learning-workspace image — not an application screenshot.</sub>
</div>

## 📚 Offline PDF learning

Bring a document into your study space and use it as a learning resource.

1. Upload a PDF from your computer.
2. Nyoh extracts its selectable text locally.
3. The text is divided into overlapping passages and indexed in SQLite.
4. Select the document and ask a question.
5. Nyoh retrieves relevant passages and adds them to the local model's prompt.
6. Ask for explanations, examples, revision questions or a study guide.
7. Download the generated study guide as a PDF.

**Important technical transparency:** the current retrieval engine uses local keyword-frequency scoring with title weighting. It does not yet use vector embeddings. The architecture can be extended with an optional local embedding model and vector index without requiring a cloud API.

**PDF limitations:** scanned/image-only PDFs need OCR, which is not included yet. Very long documents are currently summarised from a bounded text excerpt to fit the local model's context window. PDF upload is limited to 30 MB.

## ⚙️ Architecture

```mermaid
flowchart TD
    A[Browser: Nyoh Learning Studio] --> B[Local Flask API]
    B --> C[Local Tutor Engine]
    C --> D[Qwen 2.5 3B GGUF]
    C --> E[Memory Manager]
    E --> F[SQLite learner profiles and chat history]
    E --> G[Local retrieval engine]
    H[PDF upload] --> I[Local text extraction]
    I --> J[Chunking and indexing]
    J --> G
    G --> F
```

### Technology

| Layer | Technology |
|---|---|
| Language | Python |
| Local LLM | Qwen 2.5 3B Instruct (GGUF) |
| Inference | llama-cpp-python |
| Web server | Flask |
| Frontend | HTML, CSS, JavaScript |
| Persistence | SQLite |
| PDF text extraction | pypdf |
| PDF study-guide export | ReportLab |
| Offline speech recognition | faster-whisper (local model) |
| Offline speech output | Piper TTS (local voice models) |
| Retrieval | Local keyword-based chunk search |

### Project structure

```text
offline-ai-tutor/
├── app.py                 # Local web application and API
├── tutor.py               # Local Qwen inference engine
├── memory.py              # Learner memory and prompt assembly
├── storage.py             # SQLite persistence and migrations
├── rag.py                 # PDF extraction, indexing and retrieval
├── cli.py                 # Original terminal interface
├── models/                # Local GGUF model (not committed)
├── resources/              # Local course PDFs (not committed)
├── library_uploads/        # Uploaded PDFs (not committed)
├── templates/
│   └── index.html         # Browser application
├── static/
│   ├── styles.css         # Visual system and responsive layout
│   └── app.js             # Chat and library interactions
├── tests/
└── requirements.txt
```

## 🚀 Quick start

### 1. Clone the repository

```bash
git clone https://github.com/nyohleonard-nlktech/offline-ai-tutor.git
cd offline-ai-tutor
```

### 2. Create a virtual environment

**Windows PowerShell**
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

**Linux / macOS**
```bash
python3 -m venv .venv
source .venv/bin/activate
```

### 3. Install dependencies

```bash
python -m pip install --upgrade pip
pip install -r requirements.txt
```

> `llama-cpp-python` may require a compatible wheel or a local build depending on your Python version and hardware. Follow its official installation guide if pip cannot find a compatible package.

### 4. Add the Qwen model

Create a `models/` directory and place your compatible Qwen 2.5 3B Instruct GGUF model there with this filename:

```text
models/
└── qwen2.5-3b-instruct-q4_k_m.gguf
```

The model is intentionally excluded from Git because GGUF files are large. Use a model file you have permission to download and use.

### 5. Start the web application

```bash
python app.py
```

Open **http://127.0.0.1:5000** in your browser.

The first chat request loads the local model and may take a little time. Keep the terminal window open while using Nyoh.

### Original terminal mode

The original CLI remains available:

```bash
python cli.py
```


## 🎙️ Offline voice mode

Nyoh supports local speech-to-text and text-to-speech. The browser records audio, but transcription and speech generation happen on the local Flask server. Recordings are processed in temporary files and deleted after transcription. No audio is sent to a cloud speech service.

### Install the optional speech engines

```bash
pip install faster-whisper piper-tts
```

Download a **CTranslate2 faster-whisper model** (for example, the multilingual `base` model) and place the complete model directory at `models/whisper-base/`. The model must be available locally; Nyoh does not download models automatically. You can override this with `NYOH_WHISPER_MODEL_PATH`.

Install Piper TTS and download two compatible Piper voice pairs. Each voice needs both its `.onnx` model and matching `.onnx.json` configuration. Configure the paths before starting Nyoh:

**Windows PowerShell**
```powershell
$env:NYOH_PIPER_MALE_MODEL="models/voices/en_US-ryan-medium.onnx"
$env:NYOH_PIPER_FEMALE_MODEL="models/voices/en_US-amy-medium.onnx"
python app.py
```

**Linux / macOS**
```bash
export NYOH_PIPER_MALE_MODEL="models/voices/en_US-ryan-medium.onnx"
export NYOH_PIPER_FEMALE_MODEL="models/voices/en_US-amy-medium.onnx"
python app.py
```

If the `piper` executable is not on PATH, set `NYOH_PIPER_EXECUTABLE` to its full path. Nyoh's Preferences page shows which voice models are available. Browser microphone access requires localhost or HTTPS and user permission. Speech input is inserted into the composer for review; it is never submitted automatically. The speaker control on each Nyoh response plays it using the selected voice. Automatic reading is optional.

**Performance note:** Whisper transcription and Piper synthesis use local CPU resources. Start with the small Whisper `base` model on a 16 GB laptop; close other heavy applications if Qwen is generating at the same time. Voice output is generated only when requested (or when automatic reading is enabled).


## 🪪 Nyoh's identity

Nyoh is the learning companion application created and developed by **Nyoh Leonard** as an NLK TECH project. The current local installation uses **Qwen 2.5 3B Instruct** through llama.cpp. The underlying language model and its model provider are separate from the creator of the Nyoh application.

## 🧑‍🎓 Profile and workspace behaviour

Nyoh creates a neutral local profile named `Learner` automatically when the database is first opened. A display name is optional and can be added later in **Profile & settings**. Existing SQLite profiles and learning history are preserved during database migrations. The structured profile can store field of study, education level, learning goals, interests, preferred language, explanation depth and teaching preferences. Preferred language and explanation depth are injected into Nyoh's local tutoring prompt. Only fill in what you want to share.

The interface includes a ChatGPT-inspired chat workspace, searchable conversation history, chat deletion, a PDF attachment control and a separate Create document action beside the composer. Create supports study guides, notes, exercises with answer keys, complete lessons, reports and revision packs. Describe the required content in a prompt; Nyoh drafts it with the local Qwen model and ReportLab renders a downloadable PDF. Nyoh identity is injected into chat and one-off generation prompts: Nyoh was created by Nyoh Leonard, while the underlying local model is Qwen 2.5 3B Instruct. A model vendor is not the creator of the Nyoh application. The workspace also includes a local study library, topic progress controls, specialist modes, dark mode and voice settings. The interface is designed to resemble familiar AI chat applications; it is not an exact copy of ChatGPT's proprietary interface.

## 🔒 Privacy and offline operation

- The Flask server binds to `127.0.0.1` by default.
- Chat inference runs through the local GGUF model.
- Learner profiles, messages, progress and retrieval chunks are stored in SQLite.
- Uploaded PDFs are stored under `library_uploads/`.
- The model, database, resources, uploads and virtual environment are excluded from Git.
- Google Fonts are referenced for visual styling; if unavailable offline, the interface falls back to system fonts.

No cloud LLM API is required for the core tutoring workflow. Initial package installation and model acquisition require internet access; after setup, the local learning workflow is designed to run offline.

## 🧑🏽‍💻 Meet Nyoh's creator

Nyoh is created by **Nyoh Leonard**, a computer engineering student and independent developer from Cameroon, interested in AI, machine learning, backend systems and practical technology for education.

The project is an exploration of what private, accessible and personalised AI learning can look like when the learner owns the environment.

🌐 **Portfolio:** [nyoh-leonard.vercel.app](https://nyoh-leonard.vercel.app)  
💻 **GitHub:** [nyohleonard-nlktech](https://github.com/nyohleonard-nlktech)

## 🛣️ Roadmap

- [x] Local Qwen inference through llama.cpp
- [x] SQLite learner profiles and persistent chat history
- [x] Three-tier learner memory and teaching preferences
- [x] Browser-based learning interface
- [x] Local PDF upload and keyword retrieval
- [x] Document-grounded chat
- [x] AI-generated study guides and PDF export\n- [x] Custom PDF creation studio with prompt-driven document types\n- [x] Persistent creator and underlying-model identity guard
- [ ] Streaming token-by-token responses
- [ ] OCR for scanned documents
- [ ] Optional local embeddings and semantic retrieval
- [ ] Better citation and source-page references
- [ ] Automated integration tests and packaging
- [ ] More curriculum tracks and subject-specific learning paths

## 🤝 Contributing

Issues, suggestions and contributions are welcome. If you find a bug, include your operating system, Python version, relevant terminal output and steps to reproduce it. Never upload private documents, model files or personal database contents in a public issue.

## 📄 License

No license has been added yet. Until a license is selected, standard copyright restrictions apply to reuse and redistribution.

---

<div align="center">
  <strong>Built with curiosity by Nyoh Leonard.</strong><br>
  <sub>Learn locally. Learn privately. Learn without limits.</sub>
</div>
