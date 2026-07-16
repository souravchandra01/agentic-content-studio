# 🎬 Agentic Content Studio

> An autonomous, multi-agent pipeline that turns a single topic into a fully produced short-form video — script, scenes, voiceover, captions, thumbnail, and YouTube metadata — with human-in-the-loop approval at every critical step.

[![Python](https://img.shields.io/badge/Python-3.10-blue.svg)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.127-green.svg)](https://fastapi.tiangolo.com/)
[![LangChain](https://img.shields.io/badge/LangChain-1.2-orange.svg)](https://www.langchain.com/)
[![LangGraph](https://img.shields.io/badge/LangGraph-1.0.5-purple.svg)](https://github.com/langchain-ai/langgraph)
[![Groq](https://img.shields.io/badge/Groq-gpt--oss--120b-red.svg)](https://groq.com/)

---

## 🏗️ System Architecture

![Pipeline Architecture](diagrams/workflow.png)

---

## ✨ Key Features

- **🧠 Multi-Agent Pipeline** - Planner, Research, Script, Scene, Metadata, Thumbnail, TTS, and Video Assembly agents orchestrated via LangGraph
- **🙋 Human-in-the-Loop Approvals** - Review and approve the script and the final video before anything ships, with targeted regeneration (full scene, thumbnail-only, or metadata-only)
- **🔍 Real-Time Research** - Web search grounds the script in actual facts, not just model recall
- **🎙️ Natural Voiceover** - Word-level timed narration via Edge TTS, driving auto-synced captions
- **🖼️ Stock Visuals** - Automatic scene-matched imagery via the Pexels API
- **🎨 Custom Thumbnails** - AI-generated background, character overlay, and punchy title, auto-composited
- **📹 Automated Video Assembly** - Ken Burns-style motion, crossfades, watermark, and burned-in captions via MoviePy
- **📤 One-Click YouTube Upload** - Direct publish with title, description, tags, and thumbnail
- **📡 Live Progress Streaming** - Server-Sent Events push real-time pipeline status to the frontend
- **🗂️ Run History** - Every generation is tracked, downloadable, and re-visitable via SQLite

---

## 📹 Live Demo

**🎥 [Watch on YouTube](https://youtu.be/UoP5cZwNyfY)** *(4:35 minutes)*

[![Agentic Content Studio Demo](https://img.youtube.com/vi/UoP5cZwNyfY/maxresdefault.jpg)](https://youtu.be/UoP5cZwNyfY)

**Demo Highlights:**
- ✅ Multi-agent pipeline with LangGraph orchestration
- ✅ Human-in-the-loop script and final video approval
- ✅ Real-time progress streaming via Server-Sent Events
- ✅ LangSmith tracing across every agent and tool call
- ✅ Automated YouTube publishing with OAuth2

---

## 🛠️ Tech Stack

### Backend
- **FastAPI** - Async Python web framework, SSE streaming
- **LangGraph** - Multi-agent orchestration, checkpointed state, interrupts for HITL
- **LangChain** - Prompt templates, output parsing, tool integration
- **Groq** - Fast LLM inference (`openai/gpt-oss-120b`)
- **LangSmith** - LLM call tracing and observability

### Media Generation
- **Edge TTS** - Neural text-to-speech with word-level timing
- **MoviePy** - Video assembly, captions, transitions, watermarking
- **Pillow** - Thumbnail compositing
- **Pexels API** - Stock scene imagery
- **Pollinations** - AI-generated thumbnail backgrounds

### Frontend
- **Vanilla JS** - Lightweight frontend, no framework overhead
- **HTML5/CSS3** - Custom UI, served as static assets

### Infrastructure
- **SQLite** - Run history + LangGraph checkpointing
- **Google API Client** - YouTube Data API v3 upload + OAuth

---

## 🏗️ Architecture

```
Topic + Duration + Orientation
              ↓
        FastAPI Backend
              ↓
     LangGraph Orchestration
              ↓
Planner → Research → Script → [Human Approval]
              ↓
        Scene Planner
      ↙      ↓      ↘
  Visual   Metadata   Thumbnail
    ↓
   TTS
    ↓
Video Assembly → [Human Approval]
              ↓
    YouTube Upload / Download ZIP
```

**Full diagram:** See `diagrams/workflow.png`

---

## 🚀 Quick Start

### Local Development

```bash
# Clone repository
git clone https://github.com/souravchandra01/agentic-content-studio.git
cd agentic-content-studio

# Install dependencies
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt

# Set environment variables
cp .env.example .env
# Edit .env with your API keys

# Run application
uvicorn app.main:app --reload

# Access at http://localhost:8000
```

### YouTube Upload Setup (optional)

1. Create OAuth credentials in Google Cloud Console (YouTube Data API v3 enabled)
2. Download the client secret and save it as `client_secret.json` in the project root
3. Set `UPLOAD_ENABLED=true` in `.env`
4. First upload attempt will open a browser window for authentication; a `token.pickle` will be saved for future runs

---

## 💻 Usage

### Generate a Video
1. Enter a topic, target duration, and orientation (landscape/portrait)
2. Review the AI-generated script — approve, regenerate, or end
3. Watch scenes, voiceover, thumbnail, and metadata generate in real time
4. Review the final video — approve, regenerate the whole thing, or regenerate just the thumbnail/metadata
5. Download as a ZIP or upload directly to YouTube

### Track Runs
- Every generation is saved to run history with status, title, and output paths
- Re-open, re-download, or delete past runs at any time

---

## 📊 Monitoring

**LangSmith:** https://smith.langchain.com
- Trace every LLM call across the agent pipeline
- Inspect prompts, latency, and token usage per agent

**Logs:**
```bash
tail -f logs/studio.log
```

---

## 📁 Project Structure

```
agentic-content-studio/
├── frontend/                  # UI (HTML/CSS/JS)
│   └── static/
├── app/                       # FastAPI application
│   ├── main.py
│   └── db.py
├── core/
│   ├── orchestration/         # LangGraph wiring, state, HITL nodes
│   │   ├── graph.py
│   │   ├── hitl.py
│   │   └── schema.py
│   ├── agents/                # Pipeline agents
│   │   ├── llm_agents.py
│   │   ├── visual_agent.py
│   │   ├── tts_agent.py
│   │   ├── video_agent.py
│   │   └── thumbnail_agent.py
│   ├── model/                 # LLM client factory
│   │   └── llm_factory.py
│   └── integrations/          # External service integrations
│       ├── upload_agent.py
│       └── youtube_auth.py
├── data/                       # gitignored — all runtime-generated content
│   ├── db/
│   └── outputs/
├── logs/                       # gitignored — application logs
├── observability/               # Structured logging
├── config/                      # Centralized constants
├── diagrams/                    # Architecture diagram
├── client_secret.json           # gitignored — YouTube OAuth credentials (you provide)
├── token.pickle                 # gitignored — generated after first YouTube auth
├── requirements.txt
├── .env.example
└── .gitignore
```

---

## 🔧 Configuration

**Environment Variables:**

| Variable | Description | Required |
|----------|-------------|----------|
| `GROQ_API_KEY` | Groq API key | ✅ |
| `PEXELS_API_KEY` | Pexels API key for stock imagery | ✅ |
| `LANGCHAIN_API_KEY` | LangSmith key | ⚠️ Optional |
| `LANGCHAIN_TRACING_V2` | Enable LangSmith tracing | ⚠️ Optional |
| `LANGCHAIN_PROJECT` | LangSmith project name | ⚠️ Optional |
| `ENVIRONMENT` | `development` / `production` | ⚠️ Optional |
| `UPLOAD_ENABLED` | Enable YouTube upload endpoint | ⚠️ Optional |

**Application Settings** (`config/constants.py`):
```python
GROQ_MODEL_NAME = "openai/gpt-oss-120b"
TTS_VOICE = "en-IN-NeerjaExpressiveNeural"
VIDEO_FPS = 24
DEFAULT_TEMPERATURE = 0.3
```

---

## 🤝 Contributing

Contributions welcome! Please:
1. Fork the repo
2. Create feature branch
3. Commit changes
4. Push to branch
5. Open Pull Request

---

## 📝 License

MIT License - see [LICENSE](LICENSE) file

---

## 🙏 Acknowledgments

- **LangChain** - LLM framework
- **LangGraph** – Agentic workflow orchestration and stateful execution
- **Groq** - Fast inference
- **Edge TTS** - Neural text-to-speech
- **MoviePy** - Video assembly
- **Pexels** - Stock imagery API
- **FastAPI** - Web framework

---

## 📧 Contact

**Sourav Chandra** - souravchandra133@gmail.com

**GitHub:** [github.com/souravchandra01](https://github.com/souravchandra01)

**LinkedIn:** [linkedin.com/in/sourav-chandra-5a3112265](https://www.linkedin.com/in/sourav-chandra-5a3112265/)

---

## 🧠 Notes

This project was built as a hands-on exploration of agentic system design — multi-agent
orchestration, human-in-the-loop control, and end-to-end media generation pipelines.
Further extensions are possible, but the current scope reflects a complete,
working implementation.

---

<div align="center">

**⭐ Star this repo if you found it helpful!**

Built with ❤️ for learning agentic AI systems

</div>