import sqlite3
from flask import Flask, jsonify, request, render_template_string

DB_NAME = "aceest_fitness.db"

app = Flask(__name__)

PROGRAM_FACTORS = {
    "Fat Loss (FL)": 22,
    "Muscle Gain (MG)": 35,
    "Beginner (BG)": 26
}

HTML_TEMPLATE = """
<!DOCTYPE html>
<html>
<head>
    <title>ACEest Fitness & Gym</title>
    <style>
        body { background-color: #1a1a1a; color: white; font-family: Arial, sans-serif; text-align: center; margin: 0; }
        header { background-color: #d4af37; padding: 20px; color: black; font-size: 24px; font-weight: bold; }
        .card { background: #2a2a2a; border: 1px solid #d4af37; border-radius: 8px; width: 400px; margin: 30px auto; padding: 20px; }
        .badge { background: #2ecc71; color: black; padding: 4px 8px; border-radius: 4px; font-weight: bold; }
        ul { list-style: none; padding: 0; }
        li { padding: 8px 0; border-bottom: 1px solid #444; }
    </style>
</head>
<body>
    <header>ACEest FUNCTIONAL FITNESS DASHBOARD</header>
    <div class="card">
        <h3>System Status: <span class="badge">ONLINE</span></h3>
        <p>DevOps CI/CD Build Active</p>
        <hr style="border: 0.5px solid #444;">
        <h4>Active Training Programs</h4>
        <ul>
            <li>🔥 Fat Loss (FL) - Factor: 22</li>
            <li>💪 Muscle Gain (MG) - Factor: 35</li>
            <li>🏋️ Beginner (BG) - Factor: 26</li>
        </ul>
    </div>
</body>
</html>
"""

def init_db():
    conn = sqlite3.connect(DB_NAME)
    cur = conn.cursor()
    cur.execute("""
        CREATE TABLE IF NOT EXISTS clients (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT UNIQUE,
            age INTEGER,
            weight REAL,
            program TEXT,
            calories INTEGER
        )
    """)
    cur.execute("""
        CREATE TABLE IF NOT EXISTS progress (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            client_name TEXT,
            week TEXT,
            adherence INTEGER
        )
    """)
    conn.commit()
    conn.close()

init_db()

@app.route("/", methods=["GET"])
def home():
    if request.headers.get("Accept") and "text/html" in request.headers.get("Accept"):
        return render_template_string(HTML_TEMPLATE), 200
    return jsonify({
        "status": "online",
        "system": "ACEest Functional Fitness API",
        "version": "1.0.0"
    }), 200

@app.route("/programs", methods=["GET"])
def get_programs():
    return jsonify(PROGRAM_FACTORS), 200

@app.route("/clients", methods=["POST"])
def add_client():
    data = request.get_json() or {}
    name = data.get("name")
    program = data.get("program")
    weight = data.get("weight", 0.0)
    age = data.get("age", 0)

    if not name or not program:
        return jsonify({"error": "Name and Program are required"}), 400

    factor = PROGRAM_FACTORS.get(program, 25)
    calories = int(weight * factor)

    conn = sqlite3.connect(DB_NAME)
    cur = conn.cursor()
    try:
        cur.execute("""
            INSERT OR REPLACE INTO clients (name, age, weight, program, calories)
            VALUES (?, ?, ?, ?, ?)
        """, (name, age, weight, program, calories))
        conn.commit()
    finally:
        conn.close()

    return jsonify({
        "message": f"Client {name} saved successfully",
        "calories": calories
    }), 201

@app.route("/clients/<name>", methods=["GET"])
def get_client(name):
    conn = sqlite3.connect(DB_NAME)
    cur = conn.cursor()
    cur.execute("SELECT name, age, weight, program, calories FROM clients WHERE name=?", (name,))
    row = cur.fetchone()
    conn.close()

    if not row:
        return jsonify({"error": "Client not found"}), 404

    return jsonify({
        "name": row[0],
        "age": row[1],
        "weight": row[2],
        "program": row[3],
        "calories": row[4]
    }), 200

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)