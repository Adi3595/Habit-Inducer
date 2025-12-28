import sqlite3

def migrate_database():
    conn = sqlite3.connect('habit_inducer.db')
    cursor = conn.cursor()
    
    try:
        # Add new columns to user_habits table
        cursor.execute("PRAGMA table_info(user_habits)")
        columns = [column[1] for column in cursor.fetchall()]
        
        if 'is_public' not in columns:
            cursor.execute("ALTER TABLE user_habits ADD COLUMN is_public BOOLEAN DEFAULT FALSE")
            print("Added is_public column")
        
        if 'current_streak' not in columns:
            cursor.execute("ALTER TABLE user_habits ADD COLUMN current_streak INTEGER DEFAULT 0")
            print("Added current_streak column")
            
        if 'longest_streak' not in columns:
            cursor.execute("ALTER TABLE user_habits ADD COLUMN longest_streak INTEGER DEFAULT 0")
            print("Added longest_streak column")
            
        if 'total_completed' not in columns:
            cursor.execute("ALTER TABLE user_habits ADD COLUMN total_completed INTEGER DEFAULT 0")
            print("Added total_completed column")
        
        # Add new columns to users table
        cursor.execute("PRAGMA table_info(users)")
        user_columns = [column[1] for column in cursor.fetchall()]
        
        if 'total_points' not in user_columns:
            cursor.execute("ALTER TABLE users ADD COLUMN total_points INTEGER DEFAULT 0")
            print("Added total_points column")
            
        if 'total_habits_completed' not in user_columns:
            cursor.execute("ALTER TABLE users ADD COLUMN total_habits_completed INTEGER DEFAULT 0")
            print("Added total_habits_completed column")
            
        if 'current_streak' not in user_columns:
            cursor.execute("ALTER TABLE users ADD COLUMN current_streak INTEGER DEFAULT 0")
            print("Added current_streak column")
        
        conn.commit()
        print("Database migration completed successfully!")
        
    except Exception as e:
        print(f"Migration error: {e}")
        conn.rollback()
    finally:
        cursor.close()
        conn.close()

if __name__ == "__main__":
    migrate_database()