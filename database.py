import sqlite3
from datetime import datetime
from threading import Lock

DB_PATH = "usage.db"
db_lock = Lock()


def get_connection():
    return sqlite3.connect(DB_PATH, check_same_thread=False)


def init_db():
    with db_lock:
        conn = get_connection()
        cursor = conn.cursor()

        cursor.execute("""
        CREATE TABLE IF NOT EXISTS downloads (
            session_id TEXT PRIMARY KEY,
            user_id INTEGER NOT NULL,
            file_name TEXT NOT NULL,
            file_size_bytes INTEGER NOT NULL,
            bytes_sent INTEGER NOT NULL DEFAULT 0,
            status TEXT NOT NULL DEFAULT 'created',
            created_at TEXT NOT NULL,
            completed_at TEXT
        )
        """)

        conn.commit()
        conn.close()


def create_download_session(session_id, user_id, file_name, file_size_bytes):
    with db_lock:
        conn = get_connection()
        cursor = conn.cursor()

        cursor.execute("""
        INSERT INTO downloads (
            session_id, user_id, file_name, file_size_bytes, bytes_sent, status, created_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (
            session_id,
            user_id,
            file_name,
            file_size_bytes,
            0,
            "created",
            datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        ))

        conn.commit()
        conn.close()


def update_download_progress(session_id, bytes_sent, status=None):
    with db_lock:
        conn = get_connection()
        cursor = conn.cursor()

        if status:
            cursor.execute("""
            UPDATE downloads
            SET bytes_sent = ?, status = ?
            WHERE session_id = ?
            """, (bytes_sent, status, session_id))
        else:
            cursor.execute("""
            UPDATE downloads
            SET bytes_sent = ?
            WHERE session_id = ?
            """, (bytes_sent, session_id))

        conn.commit()
        conn.close()


def complete_download(session_id, bytes_sent):
    with db_lock:
        conn = get_connection()
        cursor = conn.cursor()

        cursor.execute("""
        UPDATE downloads
        SET bytes_sent = ?, status = ?, completed_at = ?
        WHERE session_id = ?
        """, (
            bytes_sent,
            "completed",
            datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            session_id,
        ))

        conn.commit()
        conn.close()


def get_total_usage_by_user(user_id):
    with db_lock:
        conn = get_connection()
        cursor = conn.cursor()

        cursor.execute("""
        SELECT COALESCE(SUM(bytes_sent), 0)
        FROM downloads
        WHERE user_id = ?
        """, (user_id,))

        total = cursor.fetchone()[0]
        conn.close()
        return total


def get_downloads_by_user(user_id):
    with db_lock:
        conn = get_connection()
        cursor = conn.cursor()

        cursor.execute("""
        SELECT session_id, file_name, file_size_bytes, bytes_sent, status, created_at, completed_at
        FROM downloads
        WHERE user_id = ?
        ORDER BY created_at DESC
        """, (user_id,))

        rows = cursor.fetchall()
        conn.close()
        return rows
    
def get_today_usage_by_user(user_id):
    with db_lock:
        conn = get_connection()
        cursor = conn.cursor()

        cursor.execute("""
        SELECT COALESCE(SUM(bytes_sent), 0)
        FROM downloads
        WHERE user_id = ?
        AND date(created_at) = date('now')
        """, (user_id,))

        total = cursor.fetchone()[0]
        conn.close()
        return total    
    
    # here above is database.py