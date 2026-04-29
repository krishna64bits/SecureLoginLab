import sqlite3

def init_db():
    # Connect to the database (this creates the file if it doesn't exist)
    conn = sqlite3.connect('database.db')
    c = conn.cursor()

    # Create the users table based on your lab requirements
    c.execute('''
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL,
            totp_secret TEXT,
            failed_attempts INTEGER DEFAULT 0,
            locked_until REAL DEFAULT 0.0
        )
    ''')

    conn.commit()
    conn.close()
    print("Database initialized successfully!")

if __name__ == '__main__':
    init_db()