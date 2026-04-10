from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import StreamingResponse
from uuid import uuid4
import os

import database

app = FastAPI()

FILES = {
    "100mb": "files/100mb.bin",
    "500mb": "files/500mb.bin",
}
DAILY_LIMIT_BYTES = 500 * 1024 * 1024  # 500 MB

database.init_db()


def get_file_size(file_path: str) -> int:
    return os.path.getsize(file_path)


@app.get("/")
def home():
    return {"message": "Backend running successfully 🚀"}


@app.post("/create-download")
def create_download(user_id: int = Query(...), file_key: str = Query(...)):
    if file_key not in FILES:
        raise HTTPException(status_code=404, detail="Invalid file key")

    file_path = FILES[file_key]

    if not os.path.exists(file_path):
        raise HTTPException(status_code=404, detail="File not found")

    file_size = get_file_size(file_path)

    # 🔥 Check today's usage
    today_usage = database.get_today_usage_by_user(user_id)

    remaining = DAILY_LIMIT_BYTES - today_usage

    if remaining <= 0:
        raise HTTPException(
            status_code=403,
            detail="You have reached your daily limit of 500 MB. Please try again tomorrow."
        )

    if file_size > remaining:
        raise HTTPException(
            status_code=403,
            detail=f"You only have {remaining // (1024*1024)} MB remaining today. This file exceeds your daily limit."
        )

    # ✅ Create session
    session_id = str(uuid4())
    file_name = os.path.basename(file_path)

    database.create_download_session(
        session_id=session_id,
        user_id=user_id,
        file_name=file_name,
        file_size_bytes=file_size,
    )

    return {
        "session_id": session_id,
        "download_url": f"/download/{session_id}",
        "file_name": file_name,
        "file_size_bytes": file_size,
    }


@app.get("/download/{session_id}")
def download_file(session_id: str):
    from database import get_connection

    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
    SELECT file_name, file_size_bytes, bytes_sent, status
    FROM downloads
    WHERE session_id = ?
    """, (session_id,))
    row = cursor.fetchone()
    conn.close()

    if not row:
        raise HTTPException(status_code=404, detail="Session not found")

    file_name, file_size_bytes, stored_bytes_sent, status = row

    file_path = os.path.join("files", file_name)

    if not os.path.exists(file_path):
        raise HTTPException(status_code=404, detail="File missing on server")

    def file_iterator():
        sent = 0
        chunk_size = 1024 * 1024  # 1MB

        try:
            database.update_download_progress(session_id, 0, "downloading")

            with open(file_path, "rb") as f:
                while chunk := f.read(chunk_size):
                    sent += len(chunk)
                    database.update_download_progress(session_id, sent, "downloading")
                    yield chunk

            database.complete_download(session_id, sent)

        except Exception:
            database.update_download_progress(session_id, sent, "interrupted")
            raise

    headers = {
        "Content-Disposition": f'attachment; filename="{file_name}"'
    }

    return StreamingResponse(
        file_iterator(),
        media_type="application/octet-stream",
        headers=headers,
    )


@app.get("/usage/{user_id}")
def get_usage(user_id: int):
    total_bytes = database.get_total_usage_by_user(user_id)
    downloads = database.get_downloads_by_user(user_id)

    return {
        "user_id": user_id,
        "total_bytes": total_bytes,
        "downloads": [
            {
                "session_id": row[0],
                "file_name": row[1],
                "file_size_bytes": row[2],
                "bytes_sent": row[3],
                "status": row[4],
                "created_at": row[5],
                "completed_at": row[6],
            }
            for row in downloads
        ]
    }

# here above is backend.py