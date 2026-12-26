<!--
  Nyoh — Offline AI Tutor
  Replace the preview image below with a real screenshot once you have launched the UI.
-->
<div align="center">

<img src="https://images.unsplash.com/photo-1516321318423-f06f85e504b3?auto=format&fit=crop&w=1600&q=85" alt="A modern learning workspace" width="100%" />

# Nyoh — Offline AI Tutor

### A private learning companion that runs on your own computer.

**Learn locally. Learn privately. Learn at your pace.**

<p>
  <a href="https://github.com/nyohleonard-nlktech/offline-ai-tutor"><img src="https://img.shields.io/badge/Python-3.10%2B-3776AB?style=flat-square&logo=python&logoColor=white" /></a>
  <img src="https://img.shields.io/badge/Model-Qwen%202.5%203B-8A63D2?style=flat-square" />
  <img src="https://img.shields.io/badge/Storage-SQLite-003B57?style=flat-square&logo=sqlite&logoColor=white" />
  <img src="https://img.shields.io/badge/Inference-Local%20%2F%20Offline-75A843?style=flat-square" />
  <img src="https://img.shields.io/badge/Interface-Local%20Web%20UI-222222?style=flat-square" />
</p>

[Overview](#-the-idea) · [Features](#-what-nyoh-is-being-built-to-do) · [Architecture](#-how-it-works) · [Run locally](#-run-nyoh-locally) · [Roadmap](#-roadmap)

</div>

---

## ✦ The idea

Most AI study tools depend on a hosted service, an internet connection, and a conversation that may not remember how a learner got there.

**Nyoh explores a different approach:** a personal AI tutor that runs locally, stores learning history on the learner's computer, and uses that history to make future explanations more relevant.

The project began as a Python command-line tutor powered by a local Qwen model. It is evolving into a browser-based study environment with conversation history, learner preferences, and a progress dashboard — while keeping the original Python tutoring engine and SQLite data layer.

> The goal is not simply to build another chatbot. It is to build a learning companion that can remember the learner, understand their progress, and help them move forward one concept at a time.

## ✧ What Nyoh is being built to do

<table>
<tr>
<td width="50%" valign="top">

### 🧠 Three-tier learner memory

- **Short-term:** recent messages in the active conversation.
- **Mid-term:** the current topic, active problem, and session context.
- **Long-term:** learner profile, curriculum mastery, interests, and known difficulties.

</td>
<td width="50%" valign="top">

### 💬 Persistent conversations

- Create separate study sessions.
- Browse previous conversations.
- Reopen a conversation and continue it.
- Keep messages in a local SQLite database.

</td>
</tr>
<tr>
<td width="50%" valign="top">

### 🎯 Personalised teaching

- Save learner interests and background.
- Describe preferred explanation styles.
- Ask for analogies, step-by-step explanations, or practice.
- Include preferences in the tutor's system context.

</td>
<td width="50%" valign="top">

### 📚 Curriculum-aware learning

- A structured 20-topic introductory programming curriculum.
- Track topics as not started, learning, or mastered.
- Record recurring difficulties.
- Use locally indexed course notes as retrieval context when available.

</td>
</tr>
</table>

## 🖥️ The interface

Nyoh is moving from a terminal workflow to a local web interface.

The interface includes:

- A focused study room for chatting with Nyoh.
- A conversation sidebar for returning to previous sessions.
- A learner profile and progress overview.
- A curriculum progress page.
- A teaching-preferences page.
- A responsive layout for desktop and smaller screens.

**Preview note:** the image below is an illustrative workspace photograph, not a screenshot of the application. Replace it with a real screenshot after running the app.

<div align="center">
<img src="https://images.unsplash.com/photo-1522202176988-66273c2fd55f?auto=format&fit=crop&w=1400&q=85" alt="Students collaborating in a learning environment" width="85%" />
</div>

## ⚙️ How it works

```text
┌─────────────────────────────────────────────┐
│               Browser UI                    │
│  Study room · History · Progress · Settings  │
└──────────────────────┬──────────────────────┘
                       │ HTTP / JSON
┌──────────────────────▼──────────────────────┐
│              Flask local server             │
│       Profile · Sessions · Chat API          │
└──────────────┬──────────────────┬───────────┘
               │                  │
┌──────────────▼─────────┐  ┌─────▼────────────┐
│   Nyoh tutor engine    │  │  SQLite storage  │
│   llama-cpp-python     │  │  Profiles        │
│   Qwen 2.5 3B GGUF     │  │  Sessions        │
│   Memory + RAG context │  │  Messages        │
└────────────────────────┘  │  Topic mastery   │
                            └──────────────────┘
```

### Local language model

Nyoh uses **Qwen 2.5 3B Instruct** in GGUF format through `llama-cpp-python`. The model file is intentionally not committed to GitHub: it is large and should be downloaded separately by each person running the project.

### Memory model

| Layer | What it remembers | Where it is used |
|---|---|---|
| Short-term | Recent dialogue turns | Conversation context |
| Mid-term | Active topic and current difficulty | Current study session |
| Long-term | Learner profile, mastery and preferences | Personalised tutoring |

### Retrieval-augmented learning

The current RAG module extracts text from supported local PDF course resources, splits it into chunks, stores those chunks in SQLite, and retrieves relevant chunks using keyword-frequency scoring. It is a lightweight local retrieval approach, **not a vector-embedding search engine**.

Course PDFs are not included in the repository. Add your own permitted study materials to the local `resources/` directory.

## 🧰 Technology

| Component | Technology |
|---|---|
| Language | Python |
| Local model inference | llama-cpp-python |
| Language model | Qwen 2.5 3B Instruct (GGUF) |
| Persistent storage | SQLite |
| Retrieval | Local PDF extraction + keyword scoring |
| Web interface | HTML, CSS, JavaScript |
| Local web server | Flask |

## 🚀 Run Nyoh locally

### 1. Clone the repository

```bash
git clone https://github.com/nyohleonard-nlktech/offline-ai-tutor.git
cd offline-ai-tutor
```

### 2. Create and activate a virtual environment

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

> `llama-cpp-python` installation can depend on your operating system, Python version, and CPU/GPU setup. If its wheel is unavailable for your environment, follow the official installation instructions linked below.

### 4. Add the local model

Create a `models/` directory and place your Qwen GGUF model inside it using this exact filename:

```text
models/
└── qwen2.5-3b-instruct-q4_k_m.gguf
```

The model is not distributed in this repository. Obtain it from a trusted model publisher and check its licence before use.

### 5. Start the web app

```bash
python app.py
```

Open **http://127.0.0.1:5000** in your browser.

### 6. Optional: run the original terminal tutor

```bash
python cli.py
```

## 🔐 Privacy by design

- Model inference is performed on the local machine.
- Learner profiles, conversations, and progress are stored in a local SQLite database.
- Model weights and private course resources are excluded from Git.
- The web server binds to `127.0.0.1` by default and is intended for local use.

The interface loads its fonts from Google Fonts. If you want a fully network-independent visual experience, remove the Google Fonts imports and use system fonts. Do not expose the local server to a public network without adding authentication, request protections, and a deliberate deployment design.

## 🗂️ Project structure

```text
offline-ai-tutor/
├── app.py                 # Local Flask web application
├── cli.py                 # Original terminal interface
├── tutor.py               # Local Qwen inference engine
├── memory.py              # Three-tier memory and prompt assembly
├── storage.py             # SQLite persistence and migrations
├── rag.py                 # PDF extraction and local retrieval
├── check_env.py            # Environment diagnostics
├── test_memory.py          # Memory/storage tests
├── test_model.py           # Model integration demonstration
├── test_pdf_extract.py     # PDF extraction test utility
├── requirements.txt
├── templates/
│   └── index.html
├── static/
│   ├── styles.css
│   └── app.js
├── models/                 # Add model locally; not committed
├── resources/              # Add course PDFs locally; not committed
└── tutor_memory.db         # Created automatically; not committed
```

## 🧭 Roadmap

- [x] Local Qwen tutor engine
- [x] SQLite student profiles and learning records
- [x] Three-tier memory foundation
- [x] Introductory programming curriculum tracking
- [x] Local course-material retrieval foundation
- [x] Browser-based study room and local API
- [x] Conversation history and session continuation
- [x] Learner teaching preferences
- [ ] Automated tests for the web API and browser flows
- [ ] Streaming responses and cancellation
- [ ] Improved PDF parsing and retrieval quality
- [ ] Stronger learner analytics and spaced revision
- [ ] Optional local authentication and multi-profile controls

## 🧪 Tests

Run the storage and memory tests with:

```bash
python -m unittest test_memory.py -v
```

Check local Python dependencies with:

```bash
python check_env.py
```

## 📌 Project status

Nyoh is an actively developed personal project. The local tutor engine and memory foundation existed before the browser UI. The web interface is an evolving layer on top of that foundation; not every planned learning feature is complete yet.

## 🤝 Contributing

Ideas, bug reports, and thoughtful contributions are welcome. If you find a problem, open an issue with:

1. Your operating system and Python version.
2. The command you ran.
3. The full error message (remove private paths or personal data).
4. The behaviour you expected.

## 👨🏽‍💻 Built by

**Nyoh Leonard** · [NLK TECH](https://nlk-tech.vercel.app) · [Portfolio](https://nyoh-leonard.vercel.app)

Built with curiosity, persistence, and the belief that useful AI learning tools should be accessible beyond the cloud.

---

<div align="center">
<strong>Nyoh</strong><br>
<sub>Learn locally. Learn privately. Learn at your pace.</sub>
</div>
