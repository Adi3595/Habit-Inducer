import logging
from contextlib import contextmanager
from typing import Optional, List, Dict, Any, Tuple
from datetime import date, datetime
from config import sql_conn, ConfigError

# Configure logging
logger = logging.getLogger(__name__)

class DatabaseError(Exception):
    """Custom exception for database operations"""
    pass

class ValidationError(DatabaseError):
    """Validation error for invalid inputs"""
    pass

@contextmanager
def _cursor():
    """
    Context manager for database cursor with enhanced error handling
    """
    conn = None
    cur = None
    try:
        conn = sql_conn()
        cur = conn.cursor(dictionary=True)
        yield cur
        conn.commit()
    except Exception as e:
        if conn:
            conn.rollback()
        logger.error(f"Database error in cursor context: {e}")
        raise DatabaseError(f"Database operation failed: {e}")
    finally:
        if cur:
            cur.close()
        if conn:
            conn.close()

def _validate_user_input(text: str, field_name: str, max_length: int = 255) -> str:
    """
    Validate and sanitize user input
    """
    if not text or not isinstance(text, str):
        raise ValidationError(f"{field_name} must be a non-empty string")
    
    text = text.strip()
    if not text:
        raise ValidationError(f"{field_name} cannot be empty or whitespace")
    
    if len(text) > max_length:
        raise ValidationError(f"{field_name} cannot exceed {max_length} characters")
    
    return text

def _validate_user_id(user_id: int) -> None:
    """Validate user ID"""
    if not isinstance(user_id, int) or user_id <= 0:
        raise ValidationError("Invalid user ID")

def _validate_habit_id(habit_id: int) -> None:
    """Validate habit ID"""
    if not isinstance(habit_id, int) or habit_id <= 0:
        raise ValidationError("Invalid habit ID")

def _validate_date(date_str: str, field_name: str = "Date") -> date:
    """Validate and parse date string"""
    if not isinstance(date_str, str):
        raise ValidationError(f"{field_name} must be a string")
    
    try:
        return datetime.strptime(date_str, '%Y-%m-%d').date()
    except ValueError:
        raise ValidationError(f"{field_name} must be in YYYY-MM-DD format")

# Users
def create_user(username: str, password: str) -> int:
    """
    Create a new user with validation
    """
    username = _validate_user_input(username, "Username", 50)
    password = _validate_user_input(password, "Password", 255)
    
    try:
        with _cursor() as c:
            # Check if username already exists
            c.execute("SELECT user_id FROM users WHERE username = %s", (username,))
            if c.fetchone():
                raise ValidationError("Username already exists")
            
            c.execute("INSERT INTO users(username, password) VALUES(%s, %s)", (username, password))
            user_id = c.lastrowid
            logger.info(f"Created new user: {username} (ID: {user_id})")
            return user_id
    except ValidationError:
        raise
    except Exception as e:
        logger.error(f"Failed to create user {username}: {e}")
        raise DatabaseError("Failed to create user")

def verify_user(username: str, password: str) -> Optional[Dict[str, Any]]:
    """
    Verify user credentials with validation
    """
    username = _validate_user_input(username, "Username", 50)
    password = _validate_user_input(password, "Password", 255)
    
    try:
        with _cursor() as c:
            c.execute("SELECT * FROM users WHERE username = %s AND password = %s", (username, password))
            user = c.fetchone()
            if user:
                logger.info(f"User authenticated: {username}")
            else:
                logger.warning(f"Failed authentication attempt for user: {username}")
            return user
    except Exception as e:
        logger.error(f"Authentication error for user {username}: {e}")
        raise DatabaseError("Authentication failed")

def get_user_by_id(user_id: int) -> Optional[Dict[str, Any]]:
    """
    Get user by ID with validation
    """
    _validate_user_id(user_id)
    
    try:
        with _cursor() as c:
            c.execute("SELECT * FROM users WHERE user_id = %s", (user_id,))
            return c.fetchone()
    except Exception as e:
        logger.error(f"Failed to get user by ID {user_id}: {e}")
        raise DatabaseError("Failed to retrieve user")

# Habits catalog
def create_habit(title: str, description: str = "") -> int:
    """
    Create a new habit with validation
    """
    title = _validate_user_input(title, "Habit title", 100)
    description = _validate_user_input(description, "Habit description", 500) if description else ""
    
    try:
        with _cursor() as c:
            c.execute("INSERT INTO habits(title, description) VALUES(%s, %s)", (title, description))
            habit_id = c.lastrowid
            logger.info(f"Created new habit: {title} (ID: {habit_id})")
            return habit_id
    except Exception as e:
        logger.error(f"Failed to create habit {title}: {e}")
        raise DatabaseError("Failed to create habit")

def get_habit_by_id(habit_id: int) -> Optional[Dict[str, Any]]:
    """
    Get habit by ID with validation
    """
    _validate_habit_id(habit_id)
    
    try:
        with _cursor() as c:
            c.execute("SELECT * FROM habits WHERE habit_id = %s", (habit_id,))
            return c.fetchone()
    except Exception as e:
        logger.error(f"Failed to get habit by ID {habit_id}: {e}")
        raise DatabaseError("Failed to retrieve habit")

def get_all_habits() -> List[Dict[str, Any]]:
    """
    Get all habits with error handling
    """
    try:
        with _cursor() as c:
            c.execute("SELECT * FROM habits ORDER BY habit_id DESC")
            return c.fetchall()
    except Exception as e:
        logger.error(f"Failed to get all habits: {e}")
        raise DatabaseError("Failed to retrieve habits")

# User-habits lifecycle
def assign_habit_to_user(user_id: int, habit_id: int, goal: str, start_date: date,
                         target_days: int, public_template_id: int | None = None) -> int:
    """
    Assign a habit to a user with comprehensive validation
    """
    _validate_user_id(user_id)
    _validate_habit_id(habit_id)
    goal = _validate_user_input(goal, "Habit goal", 500)
    
    if not isinstance(start_date, date):
        raise ValidationError("Start date must be a valid date")
    
    if not isinstance(target_days, int) or target_days < 1 or target_days > 365:
        raise ValidationError("Target days must be between 1 and 365")
    
    if public_template_id is not None and (not isinstance(public_template_id, int) or public_template_id <= 0):
        raise ValidationError("Invalid public template ID")
    
    try:
        with _cursor() as c:
            # Verify user exists
            c.execute("SELECT user_id FROM users WHERE user_id = %s", (user_id,))
            if not c.fetchone():
                raise ValidationError("User does not exist")
            
            # Verify habit exists
            c.execute("SELECT habit_id FROM habits WHERE habit_id = %s", (habit_id,))
            if not c.fetchone():
                raise ValidationError("Habit does not exist")
            
            c.execute("""
                INSERT INTO user_habits(
                    user_id, habit_id, goal, start_date, target_days, 
                    status, public_template_id, is_public, current_streak, 
                    longest_streak, total_completed
                ) VALUES(%s, %s, %s, %s, %s, 'active', %s, FALSE, 0, 0, 0)
            """, (user_id, habit_id, goal, start_date, target_days, public_template_id))
            
            user_habit_id = c.lastrowid
            logger.info(f"Assigned habit {habit_id} to user {user_id} (UserHabit ID: {user_habit_id})")
            return user_habit_id
    except ValidationError:
        raise
    except Exception as e:
        logger.error(f"Failed to assign habit {habit_id} to user {user_id}: {e}")
        raise DatabaseError("Failed to assign habit to user")

def get_user_habits(user_id: int) -> List[Dict[str, Any]]:
    """
    Get all habits for a user with validation
    """
    _validate_user_id(user_id)
    
    try:
        with _cursor() as c:
            c.execute("""
                SELECT uh.*, h.title, h.description
                FROM user_habits uh
                JOIN habits h ON h.habit_id = uh.habit_id
                WHERE uh.user_id = %s
                ORDER BY uh.user_habit_id DESC
            """, (user_id,))
            return c.fetchall()
    except Exception as e:
        logger.error(f"Failed to get habits for user {user_id}: {e}")
        raise DatabaseError("Failed to retrieve user habits")

def get_user_habits_by_id(user_habit_id: int) -> List[Dict[str, Any]]:
    """
    Get user habits by user_habit_id with validation
    """
    if not isinstance(user_habit_id, int) or user_habit_id <= 0:
        raise ValidationError("Invalid user habit ID")
    
    try:
        with _cursor() as c:
            c.execute("SELECT * FROM user_habits WHERE user_habit_id = %s", (user_habit_id,))
            return c.fetchall()
    except Exception as e:
        logger.error(f"Failed to get user habits by ID {user_habit_id}: {e}")
        raise DatabaseError("Failed to retrieve user habits")

def update_user_habit_status(user_habit_id: int, status: str) -> None:
    """
    Update user habit status with validation
    """
    if not isinstance(user_habit_id, int) or user_habit_id <= 0:
        raise ValidationError("Invalid user habit ID")
    
    valid_statuses = ['active', 'completed', 'paused', 'cancelled']
    if status not in valid_statuses:
        raise ValidationError(f"Status must be one of: {', '.join(valid_statuses)}")
    
    try:
        with _cursor() as c:
            c.execute("UPDATE user_habits SET status = %s WHERE user_habit_id = %s", (status, user_habit_id))
            logger.info(f"Updated habit {user_habit_id} status to: {status}")
    except Exception as e:
        logger.error(f"Failed to update habit {user_habit_id} status: {e}")
        raise DatabaseError("Failed to update habit status")

def delete_user_habit(user_habit_id: int) -> None:
    """
    Delete a user habit with validation
    """
    if not isinstance(user_habit_id, int) or user_habit_id <= 0:
        raise ValidationError("Invalid user habit ID")
    
    try:
        with _cursor() as c:
            c.execute("DELETE FROM user_habits WHERE user_habit_id = %s", (user_habit_id,))
            logger.info(f"Deleted user habit: {user_habit_id}")
    except Exception as e:
        logger.error(f"Failed to delete user habit {user_habit_id}: {e}")
        raise DatabaseError("Failed to delete habit")

def delete_all_user_habits(user_id: int) -> None:
    """
    Delete all habits for a user with validation
    """
    _validate_user_id(user_id)
    
    try:
        with _cursor() as c:
            c.execute("DELETE FROM user_habits WHERE user_id = %s", (user_id,))
            logger.info(f"Deleted all habits for user: {user_id}")
    except Exception as e:
        logger.error(f"Failed to delete all habits for user {user_id}: {e}")
        raise DatabaseError("Failed to delete user habits")

# Public Habits, Leaderboard, and Streaks
def make_habit_public(user_habit_id: int, is_public: bool = True) -> bool:
    """Make a habit public or private with validation"""
    if not isinstance(user_habit_id, int) or user_habit_id <= 0:
        raise ValidationError("Invalid user habit ID")
    
    try:
        with _cursor() as c:
            c.execute("UPDATE user_habits SET is_public = %s WHERE user_habit_id = %s", (is_public, user_habit_id))
            logger.info(f"Set habit {user_habit_id} public status to: {is_public}")
            return True
    except Exception as e:
        logger.error(f"Failed to update public status for habit {user_habit_id}: {e}")
        raise DatabaseError("Failed to update habit visibility")

def get_public_habits(limit: int = 50) -> List[Dict[str, Any]]:
    """Get all public habits from users with validation"""
    if not isinstance(limit, int) or limit <= 0 or limit > 1000:
        raise ValidationError("Limit must be between 1 and 1000")
    
    try:
        with _cursor() as c:
            c.execute("""
                SELECT uh.*, u.username, h.title, h.description
                FROM user_habits uh
                JOIN users u ON u.user_id = uh.user_id
                JOIN habits h ON h.habit_id = uh.habit_id
                WHERE uh.is_public = TRUE AND uh.status = 'active'
                ORDER BY uh.created_at DESC
                LIMIT %s
            """, (limit,))
            return c.fetchall()
    except Exception as e:
        logger.error(f"Failed to get public habits: {e}")
        raise DatabaseError("Failed to retrieve public habits")

def update_streak(user_habit_id: int, current_days: int) -> None:
    """Update streak information for a habit with validation"""
    if not isinstance(user_habit_id, int) or user_habit_id <= 0:
        raise ValidationError("Invalid user habit ID")
    
    if not isinstance(current_days, int) or current_days < 0:
        raise ValidationError("Current days must be a non-negative integer")
    
    try:
        with _cursor() as c:
            # Get current streak info
            c.execute("SELECT current_streak, longest_streak FROM user_habits WHERE user_habit_id = %s", (user_habit_id,))
            habit = c.fetchone()
            
            if not habit:
                raise ValidationError(f"Habit {user_habit_id} not found")
            
            current_streak = habit['current_streak']
            longest_streak = habit['longest_streak']
            
            # Update streaks if current days is higher
            if current_days > current_streak:
                current_streak = current_days
                if current_streak > longest_streak:
                    longest_streak = current_streak
            
            # Update total completed days and streaks
            c.execute("""
                UPDATE user_habits 
                SET current_streak = %s, longest_streak = %s, total_completed = %s
                WHERE user_habit_id = %s
            """, (current_streak, longest_streak, current_days, user_habit_id))
            
            logger.debug(f"Updated streaks for habit {user_habit_id}: current={current_streak}, longest={longest_streak}")
    except ValidationError:
        raise
    except Exception as e:
        logger.error(f"Failed to update streaks for habit {user_habit_id}: {e}")
        raise DatabaseError("Failed to update streaks")

def update_user_stats(user_id: int) -> None:
    """Update user statistics for leaderboard with validation"""
    _validate_user_id(user_id)
    
    try:
        with _cursor() as c:
            # Calculate total points and stats
            c.execute("""
                SELECT 
                    COALESCE(SUM(uh.total_completed), 0) as total_points,
                    COUNT(CASE WHEN uh.status = 'completed' THEN 1 END) as completed_habits,
                    COALESCE(MAX(uh.current_streak), 0) as current_streak
                FROM user_habits uh
                WHERE uh.user_id = %s
            """, (user_id,))
            
            stats = c.fetchone()
            if stats:
                c.execute("""
                    UPDATE users 
                    SET total_points = %s, total_habits_completed = %s, current_streak = %s
                    WHERE user_id = %s
                """, (stats['total_points'], stats['completed_habits'], stats['current_streak'], user_id))
                
                logger.debug(f"Updated stats for user {user_id}: {stats}")
    except Exception as e:
        logger.error(f"Failed to update stats for user {user_id}: {e}")
        raise DatabaseError("Failed to update user statistics")

def get_leaderboard(limit: int = 100) -> List[Dict[str, Any]]:
    """Get global leaderboard with validation"""
    if not isinstance(limit, int) or limit <= 0 or limit > 1000:
        raise ValidationError("Limit must be between 1 and 1000")
    
    try:
        with _cursor() as c:
            c.execute("""
                SELECT user_id, username, total_points, total_habits_completed, current_streak
                FROM users 
                WHERE total_points > 0
                ORDER BY total_points DESC, current_streak DESC
                LIMIT %s
            """, (limit,))
            return c.fetchall()
    except Exception as e:
        logger.error(f"Failed to get leaderboard: {e}")
        raise DatabaseError("Failed to retrieve leaderboard")

def get_user_calendar_data(user_id: int, year: int, month: int) -> Dict[str, Any]:
    """Get calendar data for a specific month with validation"""
    _validate_user_id(user_id)
    
    if not isinstance(year, int) or year < 2000 or year > 2100:
        raise ValidationError("Year must be between 2000 and 2100")
    
    if not isinstance(month, int) or month < 1 or month > 12:
        raise ValidationError("Month must be between 1 and 12")
    
    try:
        with _cursor() as c:
            month_str = f"{year:04d}-{month:02d}"
            
            # Get activity data for the month
            c.execute("""
                SELECT DATE(created_at) as date, COUNT(*) as count
                FROM user_habits 
                WHERE user_id = %s AND DATE_FORMAT(created_at, '%%Y-%%m') = %s
                GROUP BY DATE(created_at)
            """, (user_id, month_str))
            
            creation_data = {row['date']: row['count'] for row in c.fetchall()}
            
            # Get completion data
            c.execute("""
                SELECT DATE(created_at) as date, COUNT(*) as count
                FROM user_habits 
                WHERE user_id = %s AND status = 'completed' AND DATE_FORMAT(created_at, '%%Y-%%m') = %s
                GROUP BY DATE(created_at)
            """, (user_id, month_str))
            
            completion_data = {row['date']: row['count'] for row in c.fetchall()}
            
            # Combine datasets
            all_dates = set(creation_data.keys()) | set(completion_data.keys())
            combined_data = {}
            
            for date_str in all_dates:
                combined_data[date_str] = (creation_data.get(date_str, 0) + completion_data.get(date_str, 0))
            
            return {
                'year': year,
                'month': month,
                'completions': combined_data,
                'total_completions': sum(combined_data.values())
            }
    except Exception as e:
        logger.error(f"Failed to get calendar data for user {user_id}, {year}-{month}: {e}")
        raise DatabaseError("Failed to retrieve calendar data")

# Points and Analytics
def calculate_habit_points(target_days: int) -> int:
    """Calculate bonus points based on habit length with validation"""
    if not isinstance(target_days, int) or target_days <= 0:
        raise ValidationError("Target days must be a positive integer")
    
    base_points = 50
    if target_days <= 7:
        return base_points
    elif target_days <= 21:
        return base_points + 25
    elif target_days <= 30:
        return base_points + 50
    else:
        return base_points + (target_days // 7) * 10

def update_user_points(user_id: int, daily_points: int = 0, bonus_points: int = 0) -> None:
    """Update user points for daily completion and bonuses with validation"""
    _validate_user_id(user_id)
    
    if not isinstance(daily_points, int) or daily_points < 0:
        raise ValidationError("Daily points must be a non-negative integer")
    
    if not isinstance(bonus_points, int) or bonus_points < 0:
        raise ValidationError("Bonus points must be a non-negative integer")
    
    if daily_points == 0 and bonus_points == 0:
        return  # No update needed
    
    try:
        with _cursor() as c:
            if daily_points > 0:
                c.execute("UPDATE users SET total_points = total_points + %s WHERE user_id = %s", 
                         (daily_points, user_id))
            
            if bonus_points > 0:
                c.execute("""
                    UPDATE users 
                    SET total_points = total_points + %s, total_habits_completed = total_habits_completed + 1 
                    WHERE user_id = %s
                """, (bonus_points, user_id))
            
            logger.debug(f"Updated points for user {user_id}: daily={daily_points}, bonus={bonus_points}")
    except Exception as e:
        logger.error(f"Failed to update points for user {user_id}: {e}")
        raise DatabaseError("Failed to update user points")

def get_today_missed_habits(user_id: int) -> List[Dict[str, Any]]:
    """Get habits that should have been completed today but weren't with validation"""
    _validate_user_id(user_id)
    
    try:
        with _cursor() as c:
            # First, ensure the habit_completions table exists
            c.execute("""
                SELECT 1 FROM information_schema.tables 
                WHERE table_name = 'habit_completions' LIMIT 1
            """)
            
            table_exists = c.fetchone() is not None
            
            if table_exists:
                # Use habit_completions table if it exists
                c.execute("""
                    SELECT uh.user_habit_id, h.title, uh.goal
                    FROM user_habits uh
                    JOIN habits h ON h.habit_id = uh.habit_id
                    WHERE uh.user_id = %s 
                    AND uh.status = 'active'
                    AND DATE(uh.start_date) <= CURDATE()
                    AND uh.user_habit_id NOT IN (
                        SELECT user_habit_id FROM habit_completions 
                        WHERE DATE(completion_date) = CURDATE() AND completed = TRUE
                    )
                    ORDER BY uh.created_at DESC
                """, (user_id,))
            else:
                # Fallback: use user_habits table and assume habits need daily attention
                c.execute("""
                    SELECT uh.user_habit_id, h.title, uh.goal
                    FROM user_habits uh
                    JOIN habits h ON h.habit_id = uh.habit_id
                    WHERE uh.user_id = %s 
                    AND uh.status = 'active'
                    AND uh.total_completed < uh.target_days
                    ORDER BY uh.updated_at DESC
                    LIMIT 5
                """, (user_id,))
            
            return c.fetchall()
    except Exception as e:
        logger.error(f"Failed to get missed habits for user {user_id}: {e}")
        # Return empty list instead of failing for this non-critical function
        return []

# New Analytics and Enhanced Functions
def get_user_leaderboard_position(user_id: int) -> Optional[int]:
    """Get user's position in the leaderboard"""
    _validate_user_id(user_id)
    
    try:
        with _cursor() as c:
            c.execute("""
                SELECT position FROM (
                    SELECT user_id, ROW_NUMBER() OVER (ORDER BY total_points DESC, current_streak DESC) as position
                    FROM users 
                    WHERE total_points > 0
                ) ranked WHERE user_id = %s
            """, (user_id,))
            result = c.fetchone()
            return result['position'] if result else None
    except Exception as e:
        logger.error(f"Failed to get leaderboard position for user {user_id}: {e}")
        return None

def get_habit_completion_stats(user_habit_id: int) -> Dict[str, Any]:
    """Get detailed completion statistics for a habit"""
    if not isinstance(user_habit_id, int) or user_habit_id <= 0:
        raise ValidationError("Invalid user habit ID")
    
    try:
        with _cursor() as c:
            c.execute("""
                SELECT 
                    uh.user_habit_id,
                    uh.total_completed as days_completed,
                    uh.target_days,
                    uh.current_streak,
                    uh.longest_streak,
                    uh.start_date,
                    uh.status,
                    h.title,
                    h.description,
                    uh.goal
                FROM user_habits uh
                JOIN habits h ON h.habit_id = uh.habit_id
                WHERE uh.user_habit_id = %s
            """, (user_habit_id,))
            
            habit = c.fetchone()
            if not habit:
                raise ValidationError(f"Habit {user_habit_id} not found")
            
            # Calculate additional stats
            percent_complete = round((habit['days_completed'] / max(1, habit['target_days'])) * 100, 1)
            days_remaining = max(0, habit['target_days'] - habit['days_completed'])
            
            return {
                **habit,
                'percent_complete': percent_complete,
                'days_remaining': days_remaining,
                'is_completed': habit['status'] == 'completed'
            }
    except ValidationError:
        raise
    except Exception as e:
        logger.error(f"Failed to get completion stats for habit {user_habit_id}: {e}")
        raise DatabaseError("Failed to retrieve habit statistics")

def get_user_recent_activity(user_id: int, limit: int = 10) -> List[Dict[str, Any]]:
    """Get recent user activity for dashboard"""
    _validate_user_id(user_id)
    
    if not isinstance(limit, int) or limit <= 0 or limit > 50:
        raise ValidationError("Limit must be between 1 and 50")
    
    try:
        with _cursor() as c:
            c.execute("""
                SELECT 
                    uh.user_habit_id,
                    h.title,
                    uh.status,
                    uh.total_completed,
                    uh.target_days,
                    uh.current_streak,
                    uh.updated_at
                FROM user_habits uh
                JOIN habits h ON h.habit_id = uh.habit_id
                WHERE uh.user_id = %s
                ORDER BY uh.updated_at DESC
                LIMIT %s
            """, (user_id, limit))
            return c.fetchall()
    except Exception as e:
        logger.error(f"Failed to get recent activity for user {user_id}: {e}")
        raise DatabaseError("Failed to retrieve recent activity")

def get_habit_templates_by_category(category: str = None) -> List[Dict[str, Any]]:
    """Get public habit templates, optionally filtered by category"""
    try:
        with _cursor() as c:
            if category:
                category = _validate_user_input(category, "Category", 50)
                c.execute("""
                    SELECT * FROM habit_templates 
                    WHERE category = %s AND is_active = TRUE
                    ORDER BY adoption_count DESC, template_id DESC
                """, (category,))
            else:
                c.execute("""
                    SELECT * FROM habit_templates 
                    WHERE is_active = TRUE
                    ORDER BY adoption_count DESC, template_id DESC
                """)
            return c.fetchall()
    except Exception as e:
        logger.error(f"Failed to get habit templates for category {category}: {e}")
        raise DatabaseError("Failed to retrieve habit templates")

def increment_habit_adoption_count(template_id: int) -> bool:
    """Increment adoption count for a habit template"""
    if not isinstance(template_id, int) or template_id <= 0:
        raise ValidationError("Invalid template ID")
    
    try:
        with _cursor() as c:
            c.execute("""
                UPDATE habit_templates 
                SET adoption_count = adoption_count + 1 
                WHERE template_id = %s
            """, (template_id,))
            return c.rowcount > 0
    except Exception as e:
        logger.error(f"Failed to increment adoption count for template {template_id}: {e}")
        return False

def get_user_points_breakdown(user_id: int) -> Dict[str, Any]:
    """Get detailed points breakdown for a user"""
    _validate_user_id(user_id)
    
    try:
        with _cursor() as c:
            # Get total points from daily completions
            c.execute("""
                SELECT COALESCE(SUM(total_completed * 10), 0) as daily_points
                FROM user_habits 
                WHERE user_id = %s
            """, (user_id,))
            daily_result = c.fetchone()
            daily_points = daily_result['daily_points'] if daily_result else 0
            
            # Get bonus points from completed habits
            c.execute("""
                SELECT COALESCE(SUM(
                    CASE 
                        WHEN target_days <= 7 THEN 50
                        WHEN target_days <= 21 THEN 75
                        WHEN target_days <= 30 THEN 100
                        ELSE 50 + (target_days DIV 7) * 10
                    END
                ), 0) as bonus_points
                FROM user_habits 
                WHERE user_id = %s AND status = 'completed'
            """, (user_id,))
            bonus_result = c.fetchone()
            bonus_points = bonus_result['bonus_points'] if bonus_result else 0
            
            # Get user's total points
            c.execute("SELECT total_points FROM users WHERE user_id = %s", (user_id,))
            user_result = c.fetchone()
            total_points = user_result['total_points'] if user_result else 0
            
            return {
                'daily_points': daily_points,
                'bonus_points': bonus_points,
                'total_points': total_points,
                'calculated_total': daily_points + bonus_points
            }
    except Exception as e:
        logger.error(f"Failed to get points breakdown for user {user_id}: {e}")
        raise DatabaseError("Failed to retrieve points breakdown")

def search_public_habits(query: str, limit: int = 20) -> List[Dict[str, Any]]:
    """Search public habits by title or description"""
    query = _validate_user_input(query, "Search query", 100)
    
    if not isinstance(limit, int) or limit <= 0 or limit > 100:
        raise ValidationError("Limit must be between 1 and 100")
    
    try:
        with _cursor() as c:
            search_pattern = f"%{query}%"
            c.execute("""
                SELECT uh.*, u.username, h.title, h.description
                FROM user_habits uh
                JOIN users u ON u.user_id = uh.user_id
                JOIN habits h ON h.habit_id = uh.habit_id
                WHERE uh.is_public = TRUE 
                AND (h.title LIKE %s OR h.description LIKE %s OR uh.goal LIKE %s)
                AND uh.status = 'active'
                ORDER BY uh.current_streak DESC, uh.created_at DESC
                LIMIT %s
            """, (search_pattern, search_pattern, search_pattern, limit))
            return c.fetchall()
    except Exception as e:
        logger.error(f"Failed to search public habits for query '{query}': {e}")
        raise DatabaseError("Failed to search public habits")

def get_user_streak_analysis(user_id: int) -> Dict[str, Any]:
    """Get detailed streak analysis for a user"""
    _validate_user_id(user_id)
    
    try:
        with _cursor() as c:
            # Get current active streaks
            c.execute("""
                SELECT 
                    COUNT(*) as active_habits,
                    AVG(current_streak) as avg_streak,
                    MAX(current_streak) as max_current_streak,
                    MAX(longest_streak) as max_longest_streak,
                    SUM(CASE WHEN current_streak >= 7 THEN 1 ELSE 0 END) as weekly_streaks,
                    SUM(CASE WHEN current_streak >= 30 THEN 1 ELSE 0 END) as monthly_streaks
                FROM user_habits 
                WHERE user_id = %s AND status = 'active'
            """, (user_id,))
            
            streak_stats = c.fetchone()
            
            # Get streak history
            c.execute("""
                SELECT 
                    DATE(updated_at) as date,
                    COUNT(*) as completions,
                    SUM(current_streak) as total_streak
                FROM user_habits 
                WHERE user_id = %s AND updated_at >= DATE_SUB(CURDATE(), INTERVAL 30 DAY)
                GROUP BY DATE(updated_at)
                ORDER BY date DESC
            """, (user_id,))
            
            streak_history = c.fetchall()
            
            return {
                'streak_stats': streak_stats or {
                    'active_habits': 0,
                    'avg_streak': 0,
                    'max_current_streak': 0,
                    'max_longest_streak': 0,
                    'weekly_streaks': 0,
                    'monthly_streaks': 0
                },
                'streak_history': streak_history,
                'analysis_period': '30_days'
            }
    except Exception as e:
        logger.error(f"Failed to get streak analysis for user {user_id}: {e}")
        raise DatabaseError("Failed to retrieve streak analysis")

# Database Migration
def migrate_database():
    """Enhanced database migration with all required tables and columns"""
    
    # Table creation migrations
    table_migrations = [
        # habit_templates table for public templates
        """
        CREATE TABLE IF NOT EXISTS habit_templates (
            template_id INT AUTO_INCREMENT PRIMARY KEY,
            title VARCHAR(100) NOT NULL,
            description TEXT,
            category VARCHAR(50),
            schedule JSON,
            difficulty ENUM('easy', 'medium', 'hard') DEFAULT 'medium',
            estimated_days INT DEFAULT 21,
            adoption_count INT DEFAULT 0,
            is_active BOOLEAN DEFAULT TRUE,
            created_by INT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
        )
        """,
        
        # habit_completions table for tracking daily completions
        """
        CREATE TABLE IF NOT EXISTS habit_completions (
            completion_id INT AUTO_INCREMENT PRIMARY KEY,
            user_id INT NOT NULL,
            user_habit_id INT NOT NULL,
            completion_date DATE NOT NULL,
            completed BOOLEAN DEFAULT FALSE,
            points_earned INT DEFAULT 0,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(user_id),
            FOREIGN KEY (user_habit_id) REFERENCES user_habits(user_habit_id),
            UNIQUE KEY unique_daily_completion (user_habit_id, completion_date)
        )
        """
    ]
    
    # Column addition migrations
    column_migrations = [
        # user_habits table
        ("ALTER TABLE user_habits ADD COLUMN IF NOT EXISTS is_public BOOLEAN DEFAULT FALSE", "is_public"),
        ("ALTER TABLE user_habits ADD COLUMN IF NOT EXISTS current_streak INT DEFAULT 0", "current_streak"),
        ("ALTER TABLE user_habits ADD COLUMN IF NOT EXISTS longest_streak INT DEFAULT 0", "longest_streak"),
        ("ALTER TABLE user_habits ADD COLUMN IF NOT EXISTS total_completed INT DEFAULT 0", "total_completed"),
        ("ALTER TABLE user_habits ADD COLUMN IF NOT EXISTS public_template_id INT", "public_template_id"),
        
        # users table
        ("ALTER TABLE users ADD COLUMN IF NOT EXISTS total_points INT DEFAULT 0", "total_points"),
        ("ALTER TABLE users ADD COLUMN IF NOT EXISTS total_habits_completed INT DEFAULT 0", "total_habits_completed"),
        ("ALTER TABLE users ADD COLUMN IF NOT EXISTS current_streak INT DEFAULT 0", "current_streak"),
        ("ALTER TABLE users ADD COLUMN IF NOT EXISTS last_active_date DATE", "last_active_date"),
    ]
    
    successful_migrations = 0
    total_migrations = len(table_migrations) + len(column_migrations)
    
    try:
        with _cursor() as c:
            # Create tables
            for table_sql in table_migrations:
                try:
                    c.execute(table_sql)
                    logger.info("Created table successfully")
                    successful_migrations += 1
                except Exception as e:
                    logger.debug(f"Table might already exist: {e}")
            
            # Add columns
            for sql, column_name in column_migrations:
                try:
                    c.execute(sql)
                    logger.info(f"Added {column_name} column")
                    successful_migrations += 1
                except Exception as e:
                    logger.debug(f"Column {column_name} might already exist: {e}")
            
            # Create indexes for better performance
            index_migrations = [
                "CREATE INDEX IF NOT EXISTS idx_user_habits_user_id ON user_habits(user_id)",
                "CREATE INDEX IF NOT EXISTS idx_user_habits_status ON user_habits(status)",
                "CREATE INDEX IF NOT EXISTS idx_user_habits_public ON user_habits(is_public)",
                "CREATE INDEX IF NOT EXISTS idx_habit_completions_date ON habit_completions(completion_date)",
                "CREATE INDEX IF NOT EXISTS idx_users_points ON users(total_points DESC)",
            ]
            
            for index_sql in index_migrations:
                try:
                    c.execute(index_sql)
                    logger.info("Created index successfully")
                except Exception as e:
                    logger.debug(f"Index might already exist: {e}")
            
            logger.info(f"Database migration completed: {successful_migrations}/{total_migrations} migrations applied")
            
    except Exception as e:
        logger.error(f"Database migration failed: {e}")
        raise DatabaseError(f"Migration failed: {e}")

# Run migration when this module is imported
try:
    migrate_database()
except Exception as e:
    logger.warning(f"Database migration completed with notes: {e}")