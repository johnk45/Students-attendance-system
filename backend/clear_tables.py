import sqlite3

# Path to your SQLite database
db_path = 'database.db'

# Connect to the database
conn = sqlite3.connect(db_path)
cursor = conn.cursor()

# Delete data from tables (but keep teacher data)
cursor.execute("DELETE FROM attendance;")
cursor.execute("DELETE FROM students;")

# Optional: Reset AUTOINCREMENT counters (for clean IDs)
cursor.execute("DELETE FROM sqlite_sequence WHERE name='attendance';")
cursor.execute("DELETE FROM sqlite_sequence WHERE name='students';")

# Commit and close connection
conn.commit()
conn.close()

print("✅ Tables 'attendance' and 'students' cleared successfully.")
