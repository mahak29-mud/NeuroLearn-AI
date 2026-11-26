import os, json, sqlite3
from datetime import datetime, date
from pathlib import Path
from flask import Flask, render_template, request, jsonify, redirect, url_for, flash
from werkzeug.utils import secure_filename
from services.gemini import ask_gemini
from services.pdf_service import extract_text
from services.rag_service import build_vector_store, search_context

BASE_DIR = Path(__file__).resolve().parent
app = Flask(__name__)
app.secret_key = os.getenv("FLASK_SECRET_KEY", "change-this-local-neurolearn-key")
app.config["UPLOAD_FOLDER"] = str(BASE_DIR / "uploads")
app.config["MAX_CONTENT_LENGTH"] = 16 * 1024 * 1024
DB_PATH = BASE_DIR / "instance" / "neurolearn.db"
(BASE_DIR / "uploads").mkdir(exist_ok=True)
(BASE_DIR / "instance").mkdir(exist_ok=True)

QUIZ = [
 {"q":"Which data structure follows LIFO?", "opts":["Queue","Stack","Tree","Graph"], "a":1,"topic":"Data Structures"},
 {"q":"What is the time complexity of binary search on a sorted array?", "opts":["O(n)","O(log n)","O(n²)","O(1) always"], "a":1,"topic":"Algorithms"},
 {"q":"Which SQL clause filters grouped records?", "opts":["WHERE","ORDER BY","HAVING","LIMIT"], "a":2,"topic":"DBMS & SQL"},
 {"q":"Which OOP concept bundles data and methods together?", "opts":["Inheritance","Encapsulation","Polymorphism","Abstraction"], "a":1,"topic":"OOP"},
 {"q":"Which Python collection is immutable?", "opts":["List","Dictionary","Set","Tuple"], "a":3,"topic":"Python"},
 {"q":"A primary key must be…", "opts":["Nullable","Unique and non-null","Repeated","A text column"], "a":1,"topic":"DBMS & SQL"},
 {"q":"Which algorithmic technique solves a problem by splitting it into smaller subproblems?", "opts":["Brute force only","Divide and conquer","Linear scan","Hashing"], "a":1,"topic":"Algorithms"},
 {"q":"Which OOP feature allows the same interface to have different implementations?", "opts":["Polymorphism","Compilation","Indexing","Normalization"], "a":0,"topic":"OOP"},
 {"q":"What does len([4, 7, 9]) return in Python?", "opts":["2","3","4","9"], "a":1,"topic":"Python"},
 {"q":"Which structure is commonly used for FIFO processing?", "opts":["Stack","Queue","Heap","Graph"], "a":1,"topic":"Data Structures"}
]

def db():
    con=sqlite3.connect(DB_PATH); con.row_factory=sqlite3.Row; return con

def init_db():
    with db() as c:
        c.executescript('''
        CREATE TABLE IF NOT EXISTS quiz_attempts(id INTEGER PRIMARY KEY, score INTEGER NOT NULL, total INTEGER NOT NULL, topic_scores TEXT NOT NULL, created_at TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS moods(id INTEGER PRIMARY KEY, mood TEXT NOT NULL, energy INTEGER NOT NULL, focus INTEGER NOT NULL, note TEXT, created_at TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS study_sessions(id INTEGER PRIMARY KEY, minutes INTEGER NOT NULL, topic TEXT NOT NULL, created_at TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY, value TEXT NOT NULL);
        ''')
        c.execute("INSERT OR IGNORE INTO settings(key,value) VALUES('display_name','Learner')")
        c.execute("INSERT OR IGNORE INTO settings(key,value) VALUES('daily_goal','120')")
init_db()

def stats():
    with db() as c:
        attempts=c.execute('SELECT COUNT(*) n, COALESCE(AVG(score*100.0/total),0) avg FROM quiz_attempts').fetchone()
        latest=c.execute('SELECT score,total,topic_scores,created_at FROM quiz_attempts ORDER BY id DESC LIMIT 1').fetchone()
        study=c.execute("SELECT COALESCE(SUM(minutes),0) n FROM study_sessions WHERE date(created_at)=date('now','localtime')").fetchone()['n']
        docs=len([p for p in (BASE_DIR/'uploads').glob('*.pdf')])
        return {"quiz_count":attempts['n'],"average":round(attempts['avg']),"latest":dict(latest) if latest else None,"study_minutes":study,"documents":docs}

@app.route('/')
def dashboard():
    s=stats()
    with db() as c:
        mood=c.execute('SELECT mood,energy,focus FROM moods ORDER BY id DESC LIMIT 1').fetchone()
        latest=c.execute('SELECT score,total FROM quiz_attempts ORDER BY id DESC LIMIT 1').fetchone()
    return render_template('dashboard.html', s=s, mood=dict(mood) if mood else None, latest=dict(latest) if latest else None)

@app.route('/upload', methods=['GET','POST'])
def upload():
    if request.method=='POST':
        f=request.files.get('file')
        if not f or not f.filename: flash('Choose a PDF file first.','error'); return redirect(url_for('upload'))
        filename=secure_filename(f.filename)
        if not filename.lower().endswith('.pdf'): flash('Only PDF files are supported currently.','error'); return redirect(url_for('upload'))
        path=Path(app.config['UPLOAD_FOLDER'])/filename
        f.save(path)
        try:
            text=extract_text(str(path))
            if not text.strip(): raise ValueError('No readable text found. Scanned PDFs need OCR before upload.')
            count=build_vector_store(text, filename)
            flash(f'{filename} added to AI Mentor ({count} chunks).','success')
        except Exception as e:
            path.unlink(missing_ok=True); flash(f'Could not process PDF: {e}','error')
        return redirect(url_for('upload'))
    docs=sorted([p.name for p in (BASE_DIR/'uploads').glob('*.pdf')])
    return render_template('upload.html', docs=docs)

@app.route('/mentor')
def mentor(): return render_template('mentor.html')

@app.route('/chat', methods=['POST'])
def chat():
    data=request.get_json(silent=True) or {}; question=str(data.get('message','')).strip()
    if not question: return jsonify(reply='Please enter a question.'),400
    try: chunks=search_context(question, top_k=3)
    except Exception as e: print('RAG retrieval:',repr(e)); chunks=[]
    context='\n\n'.join(x.get('text','') for x in chunks)
    prompt=(f"Use this uploaded study material when relevant. If it does not contain the answer, say so and then give a clearly-labelled general explanation.\n\nDOCUMENT CONTEXT:\n{context}\n\nSTUDENT QUESTION:\n{question}" if context else f"Answer this student's academic question in clear, simple English with short headings and examples where useful.\n\nQUESTION:\n{question}")
    return jsonify(reply=ask_gemini(prompt), sources=len(chunks))

@app.route('/learning-twin')
def learning_twin():
    with db() as c:
        attempts=c.execute('SELECT * FROM quiz_attempts ORDER BY id DESC LIMIT 8').fetchall()
        latest=c.execute('SELECT * FROM quiz_attempts ORDER BY id DESC LIMIT 1').fetchone()
    topics={}
    for a in attempts:
        for k,v in json.loads(a['topic_scores']).items(): topics.setdefault(k,[]).append(v)
    topic_avg={k:round(sum(v)/len(v)) for k,v in topics.items()}
    strong=max(topic_avg,key=topic_avg.get) if topic_avg else None
    weak=min(topic_avg,key=topic_avg.get) if topic_avg else None
    return render_template('learning_twin.html', quiz=QUIZ, topic_avg=topic_avg, strong=strong, weak=weak, latest=dict(latest) if latest else None)

@app.route('/api/assessment',methods=['POST'])
def assessment():
    data=request.get_json(silent=True) or {}; answers=data.get('answers',{})
    topic_scores={}; correct=0
    for i,q in enumerate(QUIZ):
        ok=str(answers.get(str(i),''))==str(q['a']); correct+=ok
        item=topic_scores.setdefault(q['topic'],[0,0]); item[1]+=1; item[0]+=int(ok)
    percentages={k:round(v[0]*100/v[1]) for k,v in topic_scores.items()}
    with db() as c: c.execute('INSERT INTO quiz_attempts(score,total,topic_scores,created_at) VALUES(?,?,?,?)',(correct,len(QUIZ),json.dumps(percentages),datetime.now().isoformat(timespec='seconds')))
    return jsonify(score=correct,total=len(QUIZ),percentage=round(correct*100/len(QUIZ)),topics=percentages,message='Assessment saved. Your Learning Twin has been updated.')

@app.route('/neuropulse')
def neuropulse():
    with db() as c: moods=c.execute('SELECT * FROM moods ORDER BY id DESC LIMIT 7').fetchall()
    return render_template('neuropulse.html', moods=[dict(x) for x in moods])

@app.route('/api/mood',methods=['POST'])
def save_mood():
    d=request.get_json(silent=True) or {}; mood=d.get('mood',''); energy=int(d.get('energy',3)); focus=int(d.get('focus',3)); note=str(d.get('note',''))[:300]
    if mood not in ['Great','Good','Okay','Stressed','Tired'] or not 1<=energy<=5 or not 1<=focus<=5: return jsonify(error='Please choose a mood and ratings from 1 to 5.'),400
    with db() as c: c.execute('INSERT INTO moods(mood,energy,focus,note,created_at) VALUES(?,?,?,?,?)',(mood,energy,focus,note,datetime.now().isoformat(timespec='seconds')))
    if mood in ['Stressed','Tired'] or energy<=2: tip='Take a 5–10 minute break, drink water, then try one small 15-minute task.'
    elif focus>=4 and energy>=4: tip='You seem ready for a focused session. Try a 25-minute study sprint.'
    else: tip='Try a short 20-minute session followed by a quick recap.'
    return jsonify(message='NeuroPulse check-in saved.',recommendation=tip)

@app.route('/api/study-session',methods=['POST'])
def study_session():
    d=request.get_json(silent=True) or {}; minutes=max(1,min(int(d.get('minutes',25)),240)); topic=str(d.get('topic','General study'))[:80]
    with db() as c: c.execute('INSERT INTO study_sessions(minutes,topic,created_at) VALUES(?,?,?)',(minutes,topic,datetime.now().isoformat(timespec='seconds')))
    return jsonify(message=f'{minutes} study minutes recorded.',stats=stats())

@app.route('/analytics')
def analytics():
    with db() as c:
        attempts=c.execute('SELECT score,total,created_at FROM quiz_attempts ORDER BY id DESC LIMIT 10').fetchall()
        sessions=c.execute('SELECT topic,SUM(minutes) minutes FROM study_sessions GROUP BY topic ORDER BY minutes DESC LIMIT 6').fetchall()
        mood_count=c.execute('SELECT COUNT(*) n FROM moods').fetchone()['n']
    return render_template('analytics.html', s=stats(), attempts=[dict(x) for x in attempts], sessions=[dict(x) for x in sessions], mood_count=mood_count)

@app.route('/settings',methods=['GET','POST'])
def settings():
    if request.method=='POST':
        d=request.form; name=d.get('display_name','Learner').strip()[:40] or 'Learner'; goal=max(15,min(int(d.get('daily_goal',120)),600))
        with db() as c: c.execute("INSERT OR REPLACE INTO settings(key,value) VALUES('display_name',?)",(name,)); c.execute("INSERT OR REPLACE INTO settings(key,value) VALUES('daily_goal',?)",(str(goal),))
        flash('Settings saved.','success'); return redirect(url_for('settings'))
    with db() as c: vals={r['key']:r['value'] for r in c.execute('SELECT * FROM settings')}
    return render_template('settings.html', vals=vals)

@app.errorhandler(413)
def too_large(e): return 'File too large. Maximum size is 16 MB.',413

@app.route('/health')
def health(): return jsonify(status='ok',app='NeuroLearn AI')

@app.context_processor
def inject_display_name():
    with db() as c: row=c.execute("SELECT value FROM settings WHERE key='display_name'").fetchone()
    return {'display_name': row['value'] if row else 'Learner'}

if __name__=='__main__': app.run(debug=os.getenv('FLASK_DEBUG','true').lower()=='true')
