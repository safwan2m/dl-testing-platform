import json
import os
import sqlite3
import time
import uuid

from flask import Flask, redirect, render_template, request, url_for

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "dev-secret-key")
DATABASE = os.environ.get("DATABASE", "questions.db")


def get_db():
    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    with get_db() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS questions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                topic TEXT NOT NULL,
                type TEXT NOT NULL CHECK(type IN ('mcq', 'fill')),
                question_text TEXT NOT NULL,
                options_json TEXT,
                correct_answer TEXT NOT NULL
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS test_sessions (
                id TEXT PRIMARY KEY,
                topic TEXT NOT NULL,
                question_ids_json TEXT NOT NULL,
                time_limit_seconds INTEGER NOT NULL,
                start_time REAL NOT NULL,
                submitted_at REAL,
                answers_json TEXT,
                score INTEGER,
                total INTEGER
            )
        """)


def seed_questions():
    from data import QUESTIONS
    db = get_db()
    count = db.execute("SELECT COUNT(*) as c FROM questions").fetchone()["c"]
    if count > 0:
        return
    for q in QUESTIONS:
        options_json = json.dumps(q["options"]) if q.get("options") else None
        db.execute(
            "INSERT INTO questions (topic, type, question_text, options_json, correct_answer)"
            " VALUES (?, ?, ?, ?, ?)",
            (q["topic"], q["type"], q["question"], options_json, q["answer"]),
        )
    db.commit()


def match_answer(user_ans: str, correct_ans: str, qtype: str) -> bool:
    if qtype == "mcq":
        return user_ans.strip().upper() == correct_ans.strip().upper()
    def norm(s):
        return s.lower().replace("_", "").replace(" ", "").replace("-", "").strip()
    return norm(user_ans) == norm(correct_ans)


def build_results(question_ids, answers, db):
    results = []
    score = 0
    for qid in question_ids:
        row = db.execute("SELECT * FROM questions WHERE id = ?", (qid,)).fetchone()
        q = dict(row)
        q["options"] = json.loads(q["options_json"]) if q["options_json"] else None
        user_ans = answers.get(str(qid), "").strip()
        correct = row["correct_answer"]
        is_correct = match_answer(user_ans, correct, row["type"])
        if is_correct:
            score += 1
        results.append({
            "question": q,
            "user_answer": user_ans,
            "correct_answer": correct,
            "is_correct": is_correct,
        })
    return results, score


# ── Routes ──────────────────────────────────────────────────────────────────

@app.route("/")
def index():
    db = get_db()
    rows = db.execute(
        "SELECT topic, type, COUNT(*) as cnt FROM questions GROUP BY topic, type ORDER BY topic"
    ).fetchall()
    topics = {}
    for row in rows:
        t = row["topic"]
        if t not in topics:
            topics[t] = {"mcq": 0, "fill": 0}
        topics[t][row["type"]] = row["cnt"]
    return render_template("index.html", topics=topics)


@app.route("/input", methods=["GET", "POST"])
def input_question():
    db = get_db()
    existing_topics = [
        r["topic"]
        for r in db.execute(
            "SELECT DISTINCT topic FROM questions ORDER BY topic"
        ).fetchall()
    ]
    message = None
    if request.method == "POST":
        topic = request.form["topic"].strip()
        qtype = request.form["type"]
        question_text = request.form["question_text"].strip()
        correct_answer = request.form["correct_answer"].strip()
        options_json = None
        if qtype == "mcq":
            options = {
                letter: request.form.get(f"option_{letter}", "").strip()
                for letter in ["A", "B", "C", "D"]
                if request.form.get(f"option_{letter}", "").strip()
            }
            options_json = json.dumps(options)
        db.execute(
            "INSERT INTO questions (topic, type, question_text, options_json, correct_answer)"
            " VALUES (?, ?, ?, ?, ?)",
            (topic, qtype, question_text, options_json, correct_answer),
        )
        db.commit()
        message = "Question saved."
    return render_template("input.html", existing_topics=existing_topics, message=message)


@app.route("/questions")
def list_questions():
    db = get_db()
    topic = request.args.get("topic", "")
    qtype = request.args.get("type", "")
    query = "SELECT * FROM questions WHERE 1=1"
    params: list = []
    if topic:
        query += " AND topic = ?"
        params.append(topic)
    if qtype:
        query += " AND type = ?"
        params.append(qtype)
    query += " ORDER BY topic, type, id"
    questions = []
    for row in db.execute(query, params).fetchall():
        q = dict(row)
        q["options"] = json.loads(q["options_json"]) if q["options_json"] else None
        questions.append(q)
    topics = [
        r["topic"]
        for r in db.execute(
            "SELECT DISTINCT topic FROM questions ORDER BY topic"
        ).fetchall()
    ]
    return render_template(
        "questions.html",
        questions=questions,
        topics=topics,
        selected_topic=topic,
        selected_type=qtype,
    )


@app.route("/test", methods=["GET", "POST"])
def test_setup():
    db = get_db()
    rows = db.execute(
        "SELECT topic, type, COUNT(*) as cnt FROM questions"
        " GROUP BY topic, type ORDER BY topic"
    ).fetchall()
    topic_counts: dict = {}
    for row in rows:
        t = row["topic"]
        if t not in topic_counts:
            topic_counts[t] = {"mcq": 0, "fill": 0, "total": 0}
        topic_counts[t][row["type"]] = row["cnt"]
        topic_counts[t]["total"] += row["cnt"]

    error = None
    if request.method == "POST":
        topic = request.form["topic"]
        num_q = int(request.form["num_questions"])
        time_limit = int(request.form["time_limit"])
        qtype_filter = request.form.get("qtype_filter", "all")

        if qtype_filter == "all":
            rows = db.execute(
                "SELECT id FROM questions WHERE topic = ? ORDER BY RANDOM() LIMIT ?",
                (topic, num_q),
            ).fetchall()
        else:
            rows = db.execute(
                "SELECT id FROM questions WHERE topic = ? AND type = ?"
                " ORDER BY RANDOM() LIMIT ?",
                (topic, qtype_filter, num_q),
            ).fetchall()

        question_ids = [r["id"] for r in rows]
        if not question_ids:
            error = "No questions found for that selection."
        else:
            session_id = str(uuid.uuid4())
            db.execute(
                "INSERT INTO test_sessions"
                " (id, topic, question_ids_json, time_limit_seconds, start_time)"
                " VALUES (?, ?, ?, ?, ?)",
                (session_id, topic, json.dumps(question_ids), time_limit * 60, time.time()),
            )
            db.commit()
            return redirect(url_for("take_test", session_id=session_id))

    return render_template("test_setup.html", topic_counts=topic_counts, error=error)


@app.route("/test/<session_id>")
def take_test(session_id):
    db = get_db()
    sess = db.execute(
        "SELECT * FROM test_sessions WHERE id = ?", (session_id,)
    ).fetchone()
    if not sess:
        return "Session not found.", 404
    if sess["submitted_at"]:
        return redirect(url_for("results", session_id=session_id))

    question_ids = json.loads(sess["question_ids_json"])
    questions = []
    for qid in question_ids:
        row = db.execute("SELECT * FROM questions WHERE id = ?", (qid,)).fetchone()
        q = dict(row)
        q["options"] = json.loads(q["options_json"]) if q["options_json"] else None
        questions.append(q)

    remaining = max(0, sess["time_limit_seconds"] - (time.time() - sess["start_time"]))
    return render_template(
        "test.html",
        session_id=session_id,
        questions=questions,
        remaining_seconds=int(remaining),
        topic=sess["topic"],
        total=len(questions),
    )


@app.route("/test/<session_id>/submit", methods=["POST"])
def submit_test(session_id):
    db = get_db()
    sess = db.execute(
        "SELECT * FROM test_sessions WHERE id = ?", (session_id,)
    ).fetchone()
    if not sess:
        return "Session not found.", 404
    if sess["submitted_at"]:
        return redirect(url_for("results", session_id=session_id))

    submit_time = time.time()
    elapsed = submit_time - sess["start_time"]
    is_late = elapsed > sess["time_limit_seconds"] + 10

    question_ids = json.loads(sess["question_ids_json"])
    answers = {
        str(qid): request.form.get(f"answer_{qid}", "").strip()
        for qid in question_ids
    }

    results, score = build_results(question_ids, answers, db)

    db.execute(
        "UPDATE test_sessions SET submitted_at=?, answers_json=?, score=?, total=? WHERE id=?",
        (submit_time, json.dumps(answers), score, len(question_ids), session_id),
    )
    db.commit()

    return render_template(
        "results.html",
        results=results,
        score=score,
        total=len(question_ids),
        is_late=is_late,
        topic=sess["topic"],
        elapsed=int(elapsed),
        time_limit=sess["time_limit_seconds"],
    )


@app.route("/results/<session_id>")
def results(session_id):
    db = get_db()
    sess = db.execute(
        "SELECT * FROM test_sessions WHERE id = ?", (session_id,)
    ).fetchone()
    if not sess or not sess["submitted_at"]:
        return redirect(url_for("index"))

    question_ids = json.loads(sess["question_ids_json"])
    answers = json.loads(sess["answers_json"]) if sess["answers_json"] else {}
    results, _ = build_results(question_ids, answers, db)

    elapsed = int(sess["submitted_at"] - sess["start_time"])
    is_late = elapsed > sess["time_limit_seconds"] + 10
    return render_template(
        "results.html",
        results=results,
        score=sess["score"],
        total=sess["total"],
        is_late=is_late,
        topic=sess["topic"],
        elapsed=elapsed,
        time_limit=sess["time_limit_seconds"],
    )


if __name__ == "__main__":
    os.makedirs(os.path.dirname(DATABASE) or ".", exist_ok=True)
    init_db()
    seed_questions()
    app.run(host="0.0.0.0", port=5000, debug=False)
