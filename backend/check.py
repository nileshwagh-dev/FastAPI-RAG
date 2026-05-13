import sqlite3
import uuid
from datetime import datetime, timezone

DB_PATH = "team_rag.db"


def get_or_create_team(conn, name):
    cursor = conn.execute(
        "SELECT id FROM teams WHERE name = ?",
        (name,)
    )
    row = cursor.fetchone()

    if row:
        return row[0]

    team_id = str(uuid.uuid4())
    conn.execute(
        "INSERT INTO teams (id, name) VALUES (?, ?)",
        (team_id, name),
    )
    return team_id


def main():
    conn = sqlite3.connect(DB_PATH)

    try:
        print("🚀 Inserting data...")

        # ---------------- TEAM ----------------
        team_id = get_or_create_team(conn, "Backend Engineering")

        # ---------------- USER ----------------
        user_id = str(uuid.uuid4())

        conn.execute(
            """
            INSERT INTO users (
                id,
                username,
                email,
                hashed_password,
                role,
                team_id,
                is_active,
                created_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                user_id,
                "testuser",
                "test@example.com",
                "fake_hashed_password",
                "admin",
                team_id,
                1,  # SQLite boolean = 1/0
                datetime.now(timezone.utc).isoformat(),
            ),
        )

        # ---------------- DOCUMENT ----------------
        doc_id = str(uuid.uuid4())

        conn.execute(
            """
            INSERT INTO documents (
                id,
                filename,
                file_path,
                team_id,
                uploaded_by,
                week_label,
                month_label,
                status,
                chunk_count,
                created_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                doc_id,
                "auth_guide.txt",
                "sample_docs/auth_guide.txt",
                team_id,
                user_id,
                "Week 1",
                "May",
                "processed",
                "0",
                datetime.now(timezone.utc).isoformat(),
            ),
        )

        conn.commit()

        print("✅ Data inserted successfully")
        print("User ID:", user_id)
        print("Team ID:", team_id)
        print("Document ID:", doc_id)

    except Exception as e:
        conn.rollback()
        print("❌ Error:", e)

    finally:
        conn.close()


if __name__ == "__main__":
    main()