import os
import re
import sqlite3

from flask import Blueprint, Flask, current_app, jsonify, render_template_string, request

from ACEest_Fitness import PROGRAM_FACTORS, SQLITE_INT_MAX, calculate_calories, connect_db

routes = Blueprint("fitness", __name__)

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
        <p>Release {{ release }}</p>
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

def init_db(database):
    conn = connect_db(database)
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

def create_app(config=None):
    app = Flask(__name__)
    app.config.from_mapping(
        DATABASE=os.environ.get("ACEEST_DATABASE", "aceest_fitness.db"),
        RELEASE=os.environ.get("ACEEST_VERSION", "development"),
        REVISION=os.environ.get("ACEEST_REVISION", "local"),
    )
    if config:
        app.config.update(config)
    init_db(app.config["DATABASE"])
    app.register_blueprint(routes)

    @app.after_request
    def add_release_header(response):
        response.headers["X-ACEest-Release"] = app.config["RELEASE"]
        return response

    return app


@routes.get("/")
def home():
    if "text/html" in request.headers.get("Accept", ""):
        return render_template_string(HTML_TEMPLATE, release=current_app.config["RELEASE"]), 200
    return jsonify({
        "status": "online",
        "system": "ACEest Functional Fitness API",
        "version": current_app.config["RELEASE"],
    }), 200

@routes.get("/healthz")
def health():
    return jsonify(status="ok")


@routes.get("/readyz")
def ready():
    try:
        conn = connect_db(current_app.config["DATABASE"], read_only=True)
        try:
            conn.execute("SELECT id FROM clients LIMIT 1").fetchone()
        finally:
            conn.close()
    except sqlite3.Error:
        return jsonify(status="unavailable"), 503
    return jsonify(status="ready")


@routes.get("/version")
@routes.get("/shadow/version")
def version():
    demo_id = request.args.get("demo_id", "")
    if request.path == "/shadow/version" and re.fullmatch(r"[a-f0-9]{32}", demo_id):
        current_app.logger.warning(
            "ACEest shadow demo_id=%s release=%s",
            demo_id,
            current_app.config["RELEASE"],
        )
    result = jsonify(
        version=current_app.config["RELEASE"],
        revision=current_app.config["REVISION"],
    )
    result.headers["Cache-Control"] = "no-store"
    return result


@routes.get("/programs")
def get_programs():
    return jsonify(PROGRAM_FACTORS), 200

@routes.post("/clients")
def add_client():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify(error="A JSON object is required"), 400
    name = data.get("name")
    program = data.get("program")
    weight = data.get("weight", 0.0)
    age = data.get("age", 0)

    if not isinstance(name, str) or not name.strip() or not isinstance(program, str) or not program.strip():
        return jsonify({"error": "Name and Program are required"}), 400

    if type(age) is not int or not 0 <= age <= SQLITE_INT_MAX:
        return jsonify(error="Age must be a non-negative integer within range"), 400
    try:
        calories = calculate_calories(weight, program)
    except ValueError as error:
        return jsonify(error=str(error)), 400

    conn = connect_db(current_app.config["DATABASE"])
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

@routes.get("/clients/<name>")
def get_client(name):
    conn = connect_db(current_app.config["DATABASE"], read_only=True)
    try:
        row = conn.execute(
            "SELECT name, age, weight, program, calories FROM clients WHERE name=?",
            (name,),
        ).fetchone()
    finally:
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
    create_app().run()
