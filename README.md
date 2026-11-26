# NeuroLearn AI

A Flask learning workspace with a Gemini-powered document-aware AI Mentor, PDF upload, Learning Twin knowledge assessment, NeuroPulse mood check-ins and focus timer, learning analytics, and learner settings.

## Run locally (Windows PowerShell)

1. Install Python 3.11 or 3.12 (recommended for broad package compatibility).
2. Extract this ZIP and open PowerShell in the `NeuroLearn` folder (the folder containing `app.py`).
3. Create and activate a virtual environment:
   ```powershell
   py -3.11 -m venv .venv
   .\.venv\Scripts\Activate.ps1
   python -m pip install -r requirements.txt
   ```
4. Copy `.env.example` to `.env` and add your own Gemini API key. Never share or commit `.env`.
5. Start the app: `python app.py`
6. Open http://127.0.0.1:5000

If PowerShell blocks activation, run `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass -Force` in that terminal, then activate again.

## Modules
- Dashboard: learning activity snapshot and navigation.
- Upload Notes: extracts text from PDFs and creates Gemini embeddings for RAG. The NumPy vector store can retain multiple indexed PDFs; re-uploading a PDF with the same filename replaces that file’s indexed chunks.
- AI Mentor: general academic Q&A and retrieved PDF context. Requires a valid Gemini API key.
- Learning Twin: 10-question skills check; topic scores are saved in SQLite and used to calculate strengths and areas to improve. This is a learning quiz, not a validated psychometric test.
- NeuroPulse: mood/energy/focus check-ins and a 25-minute browser focus timer. Recorded sessions feed analytics.
- Analytics: saved quiz scores, study time, and check-in counts.
- Settings: local display name and daily goal.

## Data and privacy
Activity data is stored in `instance/neurolearn.db`. Uploaded PDFs and generated vector embeddings are stored locally in `uploads/` and `vectorstore/`. These folders are excluded from source control. Back them up if you need to preserve local data.

## Deployment note
For production, set `GEMINI_API_KEY`, `FLASK_SECRET_KEY`, and `FLASK_DEBUG=false` in the hosting provider's environment settings. Use persistent storage for SQLite, uploaded files, and vectorstore; ephemeral hosting filesystems can erase them on redeploy.
