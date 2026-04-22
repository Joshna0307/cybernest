import sqlite3
import os
import hashlib
import base64
import string

if os.environ.get('VERCEL'):
    DB_FILE = "/tmp/cyberplatform.db"
else:
    DB_FILE = "cyberplatform.db"

def get_db():
    conn = sqlite3.connect(DB_FILE)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_db()
    c = conn.cursor()
    
    # Create History table
    c.execute('''
        CREATE TABLE IF NOT EXISTS history (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            input_text TEXT,
            algorithm TEXT,
            output_text TEXT,
            timestamp DATETIME DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    
    # Check if old challenges table exists without quiz_name, if so drop it
    try:
        c.execute('SELECT quiz_name FROM challenges LIMIT 1')
    except sqlite3.OperationalError:
        c.execute('DROP TABLE IF EXISTS challenges')
        
    # Create Challenges table
    c.execute('''
        CREATE TABLE IF NOT EXISTS challenges (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            quiz_name TEXT,
            name TEXT,
            description TEXT,
            difficulty TEXT,
            target_hash TEXT,
            points INTEGER
        )
    ''')
    
    # Create Leaderboard/User Scores table
    c.execute('DROP TABLE IF EXISTS users')
    c.execute('''
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE,
            score INTEGER DEFAULT 0
        )
    ''')
    
    # Check if empty, populate 5 quizzes with 10 questions each
    c.execute('SELECT COUNT(*) FROM challenges')
    if c.fetchone()[0] < 50:
        quizzes = [
            ("Quiz 1: Hashing Basics (MD5)", "MD5"),
            ("Quiz 2: Encoding Basics (Base64)", "Base64"),
            ("Quiz 3: Secure Hashing (SHA-256)", "SHA-256"),
            ("Quiz 4: Shift Ciphers (Caesar)", "Caesar"),
            ("Quiz 5: The Ultimate Mix", "Mix")
        ]
        
        words = ["apple", "banana", "cyber", "security", "hacker", "network", "python", "react", 
                 "system", "admin", "password", "qwerty", "secret", "database", "server", "linux", 
                 "windows", "macOS", "google", "cloud", "code", "program", "developer", "engineer",
                 "data", "science", "machine", "learning", "robot", "crypto", "blockchain",
                 "space", "earth", "mars", "jupiter", "saturn", "moon", "star", "galaxy", "universe",
                 "ocean", "mountain", "river", "forest", "desert", "island", "beach", "city", "town", "village", "school"]
                 
        questions = []
        word_idx = 0
        
        for q_name, q_type in quizzes:
            for i in range(10):
                word = words[word_idx % len(words)]
                word_idx += 1
                
                algo = q_type
                if q_type == "Mix":
                    algo = ["MD5", "Base64", "SHA-256", "Caesar"][i % 4]
                
                # Generate hash
                if algo == "MD5":
                    thash = hashlib.md5(word.encode()).hexdigest()
                    desc = f"Hash the word '{word}' using MD5."
                elif algo == "Base64":
                    thash = base64.b64encode(word.encode()).decode()
                    desc = f"Encode the word '{word}' using Base64."
                elif algo == "SHA-256":
                    thash = hashlib.sha256(word.encode()).hexdigest()
                    desc = f"Hash the word '{word}' using SHA-256."
                else: # Caesar
                    shift = 3
                    alphabet = string.ascii_lowercase
                    shifted = alphabet[shift:] + alphabet[:shift]
                    table = str.maketrans(alphabet, shifted)
                    thash = word.translate(table)
                    desc = f"Encrypt the word '{word}' using Caesar Cipher (Shift 3)."
                
                pts = 10 if algo in ["MD5", "Base64", "Caesar"] else 20
                diff = "Beginner" if pts == 10 else "Intermediate"
                
                questions.append((q_name, f"Question {i+1}", desc, diff, thash, pts))
                
        c.executemany("INSERT INTO challenges (quiz_name, name, description, difficulty, target_hash, points) VALUES (?, ?, ?, ?, ?, ?)", questions)
        
    conn.commit()
    conn.close()

def log_history(input_text, algorithm, output_text):
    conn = get_db()
    c = conn.cursor()
    c.execute('INSERT INTO history (input_text, algorithm, output_text) VALUES (?, ?, ?)', (input_text, algorithm, output_text))
    conn.commit()
    conn.close()

def get_history(limit=50):
    conn = get_db()
    c = conn.cursor()
    c.execute('SELECT * FROM history ORDER BY timestamp DESC LIMIT ?', (limit,))
    rows = c.fetchall()
    conn.close()
    return [dict(r) for r in rows]

def clear_history():
    conn = get_db()
    c = conn.cursor()
    c.execute('DELETE FROM history')
    conn.commit()
    conn.close()

def get_challenges():
    conn = get_db()
    c = conn.cursor()
    c.execute('SELECT id, quiz_name, name, description, difficulty, points FROM challenges ORDER BY id ASC')
    rows = c.fetchall()
    conn.close()
    return [dict(r) for r in rows]

def verify_challenge(challenge_id, guess):
    conn = get_db()
    c = conn.cursor()
    c.execute('SELECT target_hash FROM challenges WHERE id = ?', (challenge_id,))
    row = c.fetchone()
    conn.close()
    
    if not row:
        return False
        
    target = row['target_hash']
    guess = guess.lower().strip()
    
    if guess == target: return True
    if hashlib.md5(guess.encode()).hexdigest() == target: return True
    if hashlib.sha256(guess.encode()).hexdigest() == target: return True
    try:
        if base64.b64encode(guess.encode()).decode() == target: return True
    except: pass
    
    return False

def add_user_score(username, points):
    conn = get_db()
    c = conn.cursor()
    c.execute('INSERT INTO users (username, score) VALUES (?, ?) ON CONFLICT(username) DO UPDATE SET score = score + ?', (username, points, points))
    conn.commit()
    conn.close()

def get_leaderboard(limit=10):
    conn = get_db()
    c = conn.cursor()
    c.execute('SELECT username, score FROM users ORDER BY score DESC, username ASC LIMIT ?', (limit,))
    rows = c.fetchall()
    conn.close()
    return [dict(r) for r in rows]

# Initialize db if running standalone
if __name__ == "__main__":
    init_db()
    print("Database initialized.")
