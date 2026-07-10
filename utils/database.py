# utils/database.py

import os
import sqlite3
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime

DB_PATH = "thirdeye.db"
DATABASE_URL = os.environ.get("DATABASE_URL", "").strip()
USE_POSTGRES = DATABASE_URL.startswith(("postgresql://", "postgres://"))

def get_connection():
    if USE_POSTGRES:
        import psycopg
        from psycopg.rows import dict_row

        return psycopg.connect(DATABASE_URL, row_factory=dict_row)

    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def db_sql(query):
    if not USE_POSTGRES:
        return query

    return (
        query
        .replace("INTEGER PRIMARY KEY AUTOINCREMENT", "SERIAL PRIMARY KEY")
        .replace("?", "%s")
    )

def execute(cur, query, params=()):
    return cur.execute(db_sql(query), params)

def add_column(cur, table, column_definition):
    try:
        execute(cur, f"ALTER TABLE {table} ADD COLUMN {column_definition}")
    except Exception:
        cur.connection.rollback()

def init_db():
    conn = get_connection()
    cur = conn.cursor()

    execute(cur, """
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            role TEXT DEFAULT 'user',
            created_at TEXT NOT NULL
        )
    """)

    conn.commit()
    add_column(cur, "users", "role TEXT DEFAULT 'user'")
    add_column(cur, "users", "first_name TEXT")
    add_column(cur, "users", "last_name TEXT")
    add_column(cur, "users", "age INTEGER")
    add_column(cur, "users", "address TEXT")
    add_column(cur, "users", "pincode TEXT")
    add_column(cur, "users", "gender TEXT")
    add_column(cur, "users", "profile_image TEXT")

    execute(cur, """
        CREATE TABLE IF NOT EXISTS analysis_history (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            module TEXT NOT NULL,
            input_type TEXT DEFAULT 'Recorded Video',
            decision TEXT,
            ball_speed REAL,
            pace_type TEXT,
            pitch_type TEXT,
            estimated_distance REAL,
            detector_used TEXT,
            processed_video TEXT,
            heatmap TEXT,
            report_text TEXT,
            created_at TEXT NOT NULL,
            FOREIGN KEY(user_id) REFERENCES users(id)
        )
    """)

    conn.commit()
    add_column(cur, "analysis_history", "report_text TEXT")
    add_column(cur, "analysis_history", "pace_type TEXT")

    conn.commit()
    conn.close()

def create_default_admin():
    conn = get_connection()
    cur = conn.cursor()

    execute(cur, "SELECT * FROM users WHERE email = ?", ("admin@thirdeye.com",))
    admin = cur.fetchone()

    if not admin:
        execute(cur, """
            INSERT INTO users(name, email, password_hash, role, created_at)
            VALUES (?, ?, ?, ?, ?)
        """, (
            "ThirdEye Admin",
            "admin@thirdeye.com",
            generate_password_hash("admin123"),
            "admin",
            datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        ))
        conn.commit()

    conn.close()

def create_user(name, email, password):
    conn = get_connection()
    cur = conn.cursor()

    try:
        execute(cur, """
            INSERT INTO users(name, email, password_hash, role, created_at)
            VALUES (?, ?, ?, ?, ?)
        """, (
            name,
            email,
            generate_password_hash(password),
            "user",
            datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        ))

        conn.commit()
        return True, "Account created successfully."

    except sqlite3.IntegrityError:
        return False, "Email already registered."

    finally:
        conn.close()

def verify_user(email, password):
    conn = get_connection()
    cur = conn.cursor()

    execute(cur, "SELECT * FROM users WHERE email = ?", (email,))
    user = cur.fetchone()

    conn.close()

    if user and check_password_hash(user["password_hash"], password):
        return dict(user)

    return None

def get_user_profile(user_id):
    conn = get_connection()
    cur = conn.cursor()

    execute(cur, "SELECT * FROM users WHERE id = ?", (user_id,))
    row = cur.fetchone()

    conn.close()

    return dict(row) if row else None

def update_user_profile(user_id, data):
    conn = get_connection()
    cur = conn.cursor()

    execute(cur, """
        UPDATE users
        SET first_name = ?, last_name = ?, age = ?, address = ?, pincode = ?, gender = ?, profile_image = ?
        WHERE id = ?
    """, (
        data.get("first_name"),
        data.get("last_name"),
        data.get("age") or None,
        data.get("address"),
        data.get("pincode"),
        data.get("gender"),
        data.get("profile_image"),
        user_id
    ))

    conn.commit()
    conn.close()

def build_report_text(module, result):
    lines = []

    lines.append("ThirdEye AI Cricket Analysis Report")
    lines.append("-----------------------------------")
    lines.append(f"Module: {module}")
    lines.append(f"Detector Used: {result.get('detector_used', '-')}")
    lines.append(f"Total Ball Points Detected: {result.get('total_detected_points', '-')}")
    lines.append(f"Estimated Ball Speed: {result.get('ball_speed', '-')} km/h")
    lines.append(f"Bowling Pace Type: {result.get('pace_type', '-')}")
    lines.append(f"Pitch Type: {result.get('pitch_type', '-')}")

    if result.get("lbw"):
        if result.get("pitch_zone_summary"):
            lines.append("")
            lines.append("Pitch Zone Summary")

            for zone, count in result["pitch_zone_summary"].items():
                lines.append(f"{zone}: {count}")
        lines.append("")
        lines.append("LBW Decision")
        lines.append(f"Pitching: {result['lbw'].get('pitching')}")
        lines.append(f"Impact: {result['lbw'].get('impact')}")
        lines.append(f"Wicket: {result['lbw'].get('wicket')}")
        lines.append(f"Final Decision: {result['lbw'].get('decision')}")

    if result.get("boundary"):
        lines.append("")
        lines.append("Boundary Prediction")
        lines.append(f"Ground Size: {result['boundary'].get('ground_size')} m")
        lines.append(f"Estimated Distance: {result['boundary'].get('estimated_distance')} m")
        lines.append(f"Result: {result['boundary'].get('result')}")

    lines.append("")
    lines.append("Note: This is an AI-assisted practice analysis result, not an official umpiring decision.")

    return "\n".join(lines)

def save_history(user_id, module, result, input_type="Recorded Video"):
    conn = get_connection()
    cur = conn.cursor()

    decision = None
    estimated_distance = None

    if result.get("lbw"):
        decision = result["lbw"].get("decision")

    if result.get("boundary"):
        decision = result["boundary"].get("result")
        estimated_distance = result["boundary"].get("estimated_distance")

    report_text = build_report_text(module, result)

    insert_query = """
        INSERT INTO analysis_history(
            user_id, module, input_type, decision, ball_speed, pace_type, pitch_type,
            estimated_distance, detector_used, processed_video, heatmap, report_text, created_at
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """

    if USE_POSTGRES:
        insert_query += " RETURNING id"

    execute(cur, insert_query, (
        user_id,
        module,
        input_type,
        decision,
        result.get("ball_speed"),
        result.get("pace_type"),
        result.get("pitch_type"),
        estimated_distance,
        result.get("detector_used"),
        result.get("processed_video"),
        result.get("heatmap"),
        report_text,
        datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    ))

    history_id = cur.fetchone()["id"] if USE_POSTGRES else cur.lastrowid

    conn.commit()
    conn.close()

    return history_id

def get_history(user_id):
    conn = get_connection()
    cur = conn.cursor()

    execute(cur, """
        SELECT * FROM analysis_history
        WHERE user_id = ?
        ORDER BY id DESC
    """, (user_id,))

    rows = [dict(row) for row in cur.fetchall()]

    conn.close()

    return rows

def get_report(history_id, user_id=None):
    conn = get_connection()
    cur = conn.cursor()

    if user_id is None:
        execute(cur, """
            SELECT h.*, u.name, u.email
            FROM analysis_history h
            LEFT JOIN users u ON u.id = h.user_id
            WHERE h.id = ?
        """, (history_id,))
    else:
        execute(cur, """
            SELECT h.*, u.name, u.email
            FROM analysis_history h
            LEFT JOIN users u ON u.id = h.user_id
            WHERE h.id = ? AND h.user_id = ?
        """, (history_id, user_id))

    row = cur.fetchone()

    conn.close()

    return dict(row) if row else None

def delete_history(history_id, user_id):
    conn = get_connection()
    cur = conn.cursor()

    execute(cur, "DELETE FROM analysis_history WHERE id = ? AND user_id = ?", (history_id, user_id))

    conn.commit()
    conn.close()

def get_stats(user_id):
    conn = get_connection()
    cur = conn.cursor()

    execute(cur, "SELECT COUNT(*) AS total FROM analysis_history WHERE user_id = ?", (user_id,))
    total = cur.fetchone()["total"]

    execute(cur, "SELECT COUNT(*) AS total FROM analysis_history WHERE user_id = ? AND module = 'LBW'", (user_id,))
    lbw = cur.fetchone()["total"]

    execute(cur, "SELECT COUNT(*) AS total FROM analysis_history WHERE user_id = ? AND module = 'BOUNDARY'", (user_id,))
    boundary = cur.fetchone()["total"]

    execute(cur, "SELECT COUNT(*) AS total FROM analysis_history WHERE user_id = ? AND module = 'HEATMAP'", (user_id,))
    heatmap = cur.fetchone()["total"]

    conn.close()

    return {
        "total": total,
        "lbw": lbw,
        "boundary": boundary,
        "heatmap": heatmap
    }

def get_user_count():
    conn = get_connection()
    cur = conn.cursor()

    execute(cur, "SELECT COUNT(*) AS total FROM users")
    total = cur.fetchone()["total"]

    conn.close()

    return total

def get_admin_stats():
    conn = get_connection()
    cur = conn.cursor()

    execute(cur, "SELECT COUNT(*) AS total FROM users")
    users = cur.fetchone()["total"]

    execute(cur, "SELECT COUNT(*) AS total FROM analysis_history")
    analyses = cur.fetchone()["total"]

    execute(cur, "SELECT COUNT(*) AS total FROM analysis_history WHERE module = 'LBW'")
    lbw = cur.fetchone()["total"]

    execute(cur, "SELECT COUNT(*) AS total FROM analysis_history WHERE module = 'BOUNDARY'")
    boundary = cur.fetchone()["total"]

    execute(cur, "SELECT COUNT(*) AS total FROM analysis_history WHERE module = 'HEATMAP'")
    heatmap = cur.fetchone()["total"]

    conn.close()

    return {
        "users": users,
        "analyses": analyses,
        "lbw": lbw,
        "boundary": boundary,
        "heatmap": heatmap
    }

def get_all_history():
    conn = get_connection()
    cur = conn.cursor()

    execute(cur, """
        SELECT h.*, u.name, u.email
        FROM analysis_history h
        LEFT JOIN users u ON u.id = h.user_id
        ORDER BY h.id DESC
    """)

    rows = [dict(row) for row in cur.fetchall()]

    conn.close()

    return rows
