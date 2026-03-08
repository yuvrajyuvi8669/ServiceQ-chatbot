import sqlite3

DB_NAME = "serviceq.db"

def generate_email(name):
    return name.lower().replace(" ", "") + "@serviceq.com"

def update_emails():

    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()

    users = cursor.execute(
        "SELECT id, name FROM users"
    ).fetchall()

    for user_id, name in users:

        email = generate_email(name)

        cursor.execute(
            "UPDATE users SET email=? WHERE id=?",
            (email, user_id)
        )

        print(f"{name} → {email}")

    conn.commit()
    conn.close()

    print("✅ Emails updated successfully")


if __name__ == "__main__":
    update_emails()