# NeuroLearn AI

A Flask learning workspace with a Gemini-powered document-aware AI Mentor, PDF upload, Learning Twin knowledge assessment, NeuroPulse mood check-ins and focus timer, learning analytics, and learner settings.

## Run Locally (Windows PowerShell)

1. Install Python 3.11 or 3.12.
2. Open PowerShell in the `NeuroLearn` folder.
3. Create and activate a virtual environment:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

4. Copy `.env.example` to `.env` and add your own Gemini API key. Never share or commit `.env`.
5. Start the application:

```powershell
python app.py
```

6. Open http://127.0.0.1:5000

## Modules

- Dashboard: Learning activity snapshot and navigation.
- Upload Notes: Extracts text from PDFs and creates Gemini embeddings for RAG.
- AI Mentor: Academic question answering using retrieved PDF context.
- Learning Twin: Knowledge assessment to identify strengths and improvement areas.
- NeuroPulse: Mood, energy, focus tracking, and a 25-minute focus timer.
- Analytics: Tracks quiz scores, study time, and check-in counts.
- Settings: Local display name and daily learning goal.

## Data and Privacy

Activity data is stored in `instance/neurolearn.db`. Uploaded PDFs and generated vector embeddings are stored locally in `uploads/` and `vectorstore/`. These folders are excluded from source control.

## Deployment

For production, configure `GEMINI_API_KEY`, `FLASK_SECRET_KEY`, and `FLASK_DEBUG=false` in your hosting environment. Use persistent storage for SQLite, uploaded files, and vectorstore.