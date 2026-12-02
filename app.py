from flask import Flask, render_template, request, redirect, session, jsonify
import sqlite3
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)
app.secret_key = "online_exam_secret_key_2026"


# =========================
# EXAM QUESTIONS
# =========================

questions = [
    {
        "question": "Who developed Python?",
        "options": ["Dennis Ritchie", "Guido van Rossum", "James Gosling", "Bjarne Stroustrup"],
        "answer": "Guido van Rossum"
    },
    {
        "question": "Which language is used for web page structure?",
        "options": ["CSS", "Python", "HTML", "SQL"],
        "answer": "HTML"
    },
    {
        "question": "What does CPU stand for?",
        "options": ["Central Processing Unit", "Computer Personal Unit", "Central Program Utility", "Control Processing Unit"],
        "answer": "Central Processing Unit"
    },
    {
        "question": "Which of these is a database?",
        "options": ["HTML", "SQLite", "CSS", "JavaScript"],
        "answer": "SQLite"
    },
    {
        "question": "Which symbol is used for comments in Python?",
        "options": ["//", "#", "/*", "<!--"],
        "answer": "#"
    },
    {
        "question": "Which company developed Java?",
        "options": ["Microsoft", "Google", "Sun Microsystems", "Apple"],
        "answer": "Sun Microsystems"
    },
    {
        "question": "What does SQL stand for?",
        "options": ["Structured Query Language", "Simple Question Language", "System Query Logic", "Standard Quick Language"],
        "answer": "Structured Query Language"
    },
    {
        "question": "Which one is a JavaScript framework?",
        "options": ["React", "MySQL", "Flask", "SQLite"],
        "answer": "React"
    },
    {
        "question": "Which tag creates a hyperlink in HTML?",
        "options": ["<p>", "<h1>", "<a>", "<div>"],
        "answer": "<a>"
    },
    {
        "question": "Which data type stores True or False?",
        "options": ["String", "Boolean", "Integer", "Float"],
        "answer": "Boolean"
    }
]


# =========================
# DATABASE CREATION
# =========================

def create_database():

    conn = sqlite3.connect("database.db")

    conn.execute("""
        CREATE TABLE IF NOT EXISTS students (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL
        )
    """)

    conn.execute("""
        CREATE TABLE IF NOT EXISTS results (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id INTEGER NOT NULL,
            score INTEGER NOT NULL,
            total_questions INTEGER NOT NULL,
            exam_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (student_id) REFERENCES students(id)
        )
    """)

    conn.commit()
    conn.close()


# =========================
# HOME PAGE
# =========================

@app.route("/")
def home():
    return render_template("index.html")


# =========================
# STUDENT REGISTRATION
# =========================

@app.route("/register", methods=["GET", "POST"])
def register():

    if request.method == "POST":

        name = request.form["name"]
        email = request.form["email"]
        password = request.form["password"]

        hashed_password = generate_password_hash(password)

        conn = sqlite3.connect("database.db")

        try:
            conn.execute(
                "INSERT INTO students (name, email, password) VALUES (?, ?, ?)",
                (name, email, hashed_password)
            )

            conn.commit()
            return "Registration Successful! <a href='/login'>Login here</a>"

        except sqlite3.IntegrityError:
            return "Email already registered! <a href='/register'>Try again</a>"

        finally:
            conn.close()

    return render_template("register.html")


# =========================
# STUDENT LOGIN
# =========================

@app.route("/login", methods=["GET", "POST"])
def login():

    if request.method == "POST":

        email = request.form["email"]
        password = request.form["password"]

        conn = sqlite3.connect("database.db")
        conn.row_factory = sqlite3.Row

        student = conn.execute(
            "SELECT * FROM students WHERE email = ?",
            (email,)
        ).fetchone()

        conn.close()

        if student and check_password_hash(student["password"], password):

            session["student_id"] = student["id"]
            session["student_name"] = student["name"]

            return redirect("/dashboard")

        return "Invalid Email or Password! <a href='/login'>Try again</a>"

    return render_template("login.html")


# =========================
# STUDENT DASHBOARD
# =========================

@app.route("/dashboard")
def dashboard():

    if "student_id" not in session:
        return redirect("/login")

    return render_template("dashboard.html")

# =========================
# EXAM INSTRUCTIONS
# =========================

@app.route("/instructions")
def instructions():

    if "student_id" not in session:
        return redirect(url_for("login"))

    return render_template("instructions.html")


# =========================
# EXAM PAGE
# =========================

@app.route("/exam")
def exam():

    if "student_id" not in session:
        return redirect("/login")

    conn = sqlite3.connect("database.db")
    cursor = conn.cursor()

    cursor.execute(
        "SELECT name FROM students WHERE id = ?",
        (session["student_id"],)
    )

    student = cursor.fetchone()

    conn.close()

    student_name = student[0] if student else "Student"

    return render_template(
        "exam.html",
        questions=questions,
        student_name=student_name
    )

@app.route("/proctoring")
def proctoring():

    if "student_id" not in session:
        return redirect("/login")

    return render_template("proctoring.html")


# =========================
# SUBMIT EXAM AND SAVE RESULT
# =========================

@app.route("/submit_exam", methods=["POST"])
def submit_exam():

    if "student_id" not in session:
        return jsonify({"error": "Please login first"}), 401

    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({"error": "Invalid submission"}), 400

    answers = data.get("answers", {})

    if not isinstance(answers, dict):
        return jsonify({"error": "Invalid answers"}), 400

    total = len(questions)
    score = 0
    attempted = 0

    for index, question in enumerate(questions):

        answer = answers.get(str(index))

        if answer is not None and str(answer).strip() != "":
            attempted += 1

            if answer == question["answer"]:
                score += 1

    unanswered = total - attempted
    wrong = attempted - score

    conn = sqlite3.connect("database.db")

    # Add new columns if they do not exist
    columns = [
        row[1] for row in
        conn.execute("PRAGMA table_info(results)").fetchall()
    ]

    if "attempted" not in columns:
        conn.execute(
            "ALTER TABLE results ADD COLUMN attempted INTEGER DEFAULT 0"
        )

    if "wrong" not in columns:
        conn.execute(
            "ALTER TABLE results ADD COLUMN wrong INTEGER DEFAULT 0"
        )

    if "unanswered" not in columns:
        conn.execute(
            "ALTER TABLE results ADD COLUMN unanswered INTEGER DEFAULT 0"
        )

    conn.execute("""
        INSERT INTO results
        (student_id, score, total_questions,
         attempted, wrong, unanswered)
        VALUES (?, ?, ?, ?, ?, ?)
    """, (
        session["student_id"],
        score,
        total,
        attempted,
        wrong,
        unanswered
    ))

    conn.commit()
    conn.close()

    return jsonify({
        "score": score,
        "total": total,
        "attempted": attempted,
        "wrong": wrong,
        "unanswered": unanswered
    })

@app.route("/my-results")
def my_results():

    if "student_id" not in session:
        return redirect("/login")

    conn = sqlite3.connect("database.db")
    conn.row_factory = sqlite3.Row

    results = conn.execute("""
        SELECT score, total_questions, exam_date
        FROM results
        WHERE student_id = ?
        ORDER BY id DESC
    """, (session["student_id"],)).fetchall()

    conn.close()

    return render_template("my_results.html", results=results)

# =========================
# LOGOUT
# =========================

@app.route("/logout")
def logout():

    session.clear()

    return redirect("/login")


# =========================
# RUN APPLICATION
# =========================

if __name__ == "__main__":

    create_database()

app.run(debug=True, use_reloader=False)