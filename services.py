from datetime import date, datetime, timedelta, timezone
from typing import Dict, Any, Optional, List

# Custom exceptions for the habit tracker application
class ServiceError(Exception):
    """Base exception for service layer errors"""
    def __init__(self, message, code=None):
        super().__init__(message)
        self.message = message
        self.code = code

class ValidationError(ServiceError):
    """Raised when input validation fails"""
    def __init__(self, message, code='VALIDATION_ERROR'):
        super().__init__(message, code)

class AuthError(ServiceError):
    """Raised when authentication fails"""
    def __init__(self, message, code='AUTH_ERROR'):
        super().__init__(message, code)

class NotFoundError(ServiceError):
    """Raised when a resource is not found"""
    def __init__(self, message, code='NOT_FOUND'):
        super().__init__(message, code)

class DuplicateError(ServiceError):
    """Raised when a duplicate resource is detected"""
    def __init__(self, message, code='DUPLICATE'):
        super().__init__(message, code)

from db_sql import (
    create_user, verify_user, get_user_by_id,
    create_habit, get_habit_by_id, get_all_habits,
    assign_habit_to_user, get_user_habits, update_user_habit_status,
    delete_user_habit, delete_all_user_habits,
    make_habit_public as sql_make_habit_public,  # Renamed to avoid conflict
    get_public_habits as sql_get_public_habits,  # Renamed to avoid conflict
    update_streak, 
    update_user_stats, get_leaderboard as sql_get_leaderboard,  # Renamed
    get_user_calendar_data as sql_get_user_calendar_data,  # Renamed
    get_user_habits_by_id,
    update_user_points,  # ADDED
    calculate_habit_points,  # ADDED
    get_today_missed_habits  # ADDED
)
from db_mongo import (
    get_user_profile, save_user_profile, get_user_motivation, add_motivation_quote,
    delete_motivation_quote, save_generated_plan, get_generated_plan, update_plan_schedule,
    get_completion, mark_day_completion, set_fully_completed,
    get_public_template, get_all_public_templates, increment_public_stats,
    delete_plan_data, delete_all_user_plans, col_plans, col_comp,
    get_plan_last_update_time
)
from ai_groq import generate_plan

# Auth & profile
def register_user(username: str, password: str) -> int:
    return create_user(username, password)

def login_user(username: str, password: str):
    return verify_user(username, password)

def merged_user_profile(user_id: int) -> Dict[str, Any]:
    """Get user profile with all data including leaderboard stats"""
    base_data = {
        "sql_user": get_user_by_id(user_id),
        "profile": get_user_profile(user_id) or {},
        "motivation": get_user_motivation(user_id),
    }
    
    # Add leaderboard stats if available
    if base_data["sql_user"]:
        base_data["leaderboard_stats"] = get_user_leaderboard_stats(user_id)
    
    return base_data

# Catalog and adoption
def create_new_habit(user_id: int, title: str, description: str, goal: str,
                     start: date, target_days: int) -> int:
    habit_id = create_habit(title, description)
    user_habit_id = assign_habit_to_user(user_id, habit_id, goal, start, target_days, public_template_id=None)
    schedule, ndays, meta = generate_plan(title, target_days, goal)
    save_generated_plan(user_habit_id, None, title, schedule, ndays, meta)
    return user_habit_id

def adopt_public_habit(user_id: int, template_id: int, goal: str,
                       start: date, target_days: int) -> int:
    tmpl = get_public_template(template_id)
    title = tmpl["title"]
    habit_id = create_habit(title, tmpl.get("title", ""))
    user_habit_id = assign_habit_to_user(user_id, habit_id, goal, start, target_days, public_template_id=template_id)
    schedule = tmpl["schedule"]
    ndays = int(target_days) if target_days else len(schedule)
    save_generated_plan(user_habit_id, template_id, title, schedule, ndays, {"created_by": "public_template", "version": tmpl.get("version", 1)})
    increment_public_stats(template_id, adopted=1)
    return user_habit_id

def get_detailed_progress(user_habit_id: int) -> Dict[str, Any]:
    """Get detailed progress information for a habit with proper plan display"""
    plan = get_generated_plan(user_habit_id) or {}
    comp = get_completion(user_habit_id) or {"completion": {}}
    completion_map = comp.get("completion", {})
    schedule = plan.get("schedule", {})
    no_of_days = int(plan.get("no_of_days", 0)) or len(schedule)
    
    # Calculate detailed progress
    days_done = sum(1 for v in completion_map.values() if v)
    current_streak = calculate_current_streak(completion_map)
    longest_streak = calculate_longest_streak(completion_map)
    
    # Get habit info
    habits = get_user_habits_by_id(user_habit_id)
    habit_info = habits[0] if habits else {}
    
    # Calculate points information
    daily_points = days_done * 10
    potential_bonus = calculate_habit_points(no_of_days) if days_done >= no_of_days else 0
    total_points = daily_points + potential_bonus
    
    # Create properly formatted day-by-day progress
    daily_progress = []
    for day in range(1, no_of_days + 1):
        day_str = str(day)
        task = schedule.get(day_str, 'No task specified')
        
        # Format task for better display
        formatted_task = format_task_display(task, day)
        
        daily_progress.append({
            'day': day,
            'day_display': f"Day {day}",
            'task': formatted_task,
            'completed': completion_map.get(day_str, False),
            'points': 10 if completion_map.get(day_str, False) else 0,
            'status': 'completed' if completion_map.get(day_str, False) else 'pending'
        })
    
    # Get plan metadata for better display
    plan_metadata = plan.get('metadata', {})
    
    return {
        'habit_info': habit_info,
        'plan': {
            'title': plan.get('title', ''),
            'schedule': schedule,
            'no_of_days': no_of_days,
            'metadata': plan_metadata,
            'created_by': plan_metadata.get('created_by', 'ai_generated'),
            'version': plan_metadata.get('version', 1)
        },
        'completion': comp,
        'stats': {
            'days_done': days_done,
            'no_of_days': no_of_days,
            'percent_complete': round(100.0 * days_done / max(1, no_of_days), 1),
            'current_streak': current_streak,
            'longest_streak': longest_streak,
            'daily_points': daily_points,
            'bonus_points': potential_bonus,
            'total_points': total_points,
            'remaining_days': max(0, no_of_days - days_done)
        },
        'daily_progress': daily_progress
    }

def format_task_display(task: str, day: int) -> str:
    """Format task for better display in the UI"""
    if not task:
        return f"Day {day} - Complete your daily habit"
    
    # Clean up the task text
    task = task.strip()
    
    # Remove any redundant "Day X: " prefixes
    if task.lower().startswith(f'day {day}:'):
        task = task[len(f'Day {day}:'):].strip()
    elif task.lower().startswith(f'day {day} '):
        task = task[len(f'Day {day} '):].strip()
    
    # Capitalize first letter
    if task and len(task) > 0:
        task = task[0].upper() + task[1:]
    
    return task

def calculate_current_streak(completion_map: Dict[str, bool]) -> int:
    """Calculate current consecutive days streak"""
    max_day = max([int(k) for k in completion_map.keys() if k.isdigit()], default=0)
    streak = 0
    
    for day in range(max_day, 0, -1):
        if completion_map.get(str(day), False):
            streak += 1
        else:
            break
    
    return streak

def calculate_longest_streak(completion_map: Dict[str, bool]) -> int:
    """Calculate longest consecutive days streak"""
    max_streak = 0
    current_streak = 0
    
    max_day = max([int(k) for k in completion_map.keys() if k.isdigit()], default=0)
    
    for day in range(1, max_day + 1):
        if completion_map.get(str(day), False):
            current_streak += 1
            max_streak = max(max_streak, current_streak)
        else:
            current_streak = 0
    
    return max_streak

# Daily tracking - UPDATED WITH STREAK TRACKING
# Update the mark_progress function in services.py
def mark_progress(user_habit_id: int, day: int, done: bool) -> Dict[str, Any]:
    # Get user_id first
    user_id = get_user_id_from_habit(user_habit_id)
    
    # Mark completion in MongoDB
    mark_day_completion(user_habit_id, int(day), bool(done))
    
    # Get updated progress data
    plan = get_generated_plan(user_habit_id) or {}
    comp = get_completion(user_habit_id) or {"completion": {}}
    completion_map = comp.get("completion", {})
    no_of_days = int(plan.get("no_of_days", 0)) or len(plan.get("schedule", {}))
    days_done = sum(1 for k, v in completion_map.items() if str(k).isdigit() and v)
    
    # NEW: Award daily points when marking as done
    points_earned = 0
    if done:
        points_earned = 10
        update_user_points(user_id, daily_points=points_earned)
    
    # Update streak information
    update_streak(user_habit_id, days_done)
    
    # Check if habit is fully completed
    fully_completed = days_done >= no_of_days and no_of_days > 0
    bonus_points = 0
    
    if fully_completed:
        set_fully_completed(user_habit_id)
        update_user_habit_status(user_habit_id, "completed")
        
        # NEW: Award completion bonus points
        user_habits = get_user_habits_by_id(user_habit_id)
        if user_habits:
            habit = user_habits[0]
            bonus_points = calculate_habit_points(habit['target_days'])
            update_user_points(user_id, bonus_points=bonus_points)
    
    percent = round(100.0 * days_done / max(1, no_of_days), 1)
    
    # Update user stats for leaderboard
    update_user_stats(user_id)
    
    return {
        "days_done": days_done, 
        "no_of_days": no_of_days, 
        "percent_complete": percent, 
        "fully_completed": fully_completed,
        "points_earned": points_earned,
        "bonus_points": bonus_points if fully_completed else 0
    }

def get_user_id_from_habit(user_habit_id: int) -> int:
    """Get user_id from user_habit_id"""
    habits = get_user_habits_by_id(user_habit_id)
    return habits[0]['user_id'] if habits else 0

# NEW: Notification system
def check_missed_habits(user_id: int) -> Dict[str, Any]:
    """Check for missed habits for a specific user"""
    notifications = []
    today = date.today()
    
    try:
        missed_habits = get_today_missed_habits(user_id)
        for habit in missed_habits:
            notifications.append({
                'title': habit['title'],
                'user_habit_id': habit['user_habit_id'],
                'message': f"Don't forget to complete {habit['title']} today!"
            })
    except Exception as e:
        print(f"Error checking missed habits: {e}")
    
    return {
        "date": today.isoformat(),
        "notifications": notifications
    }

def get_progress(user_habit_id: int) -> Dict[str, Any]:
    plan = get_generated_plan(user_habit_id) or {}
    comp = get_completion(user_habit_id) or {"completion": {}}
    no_of_days = int(plan.get("no_of_days", 0)) or len(plan.get("schedule", {}))
    days_done = sum(1 for v in comp.get("completion", {}).values() if v)
    percent = round(100.0 * days_done / max(1, no_of_days), 1)
    return {"plan": plan, "completion": comp, "no_of_days": no_of_days, "days_done": days_done, "percent_complete": percent}

# Lists
def get_public_catalog():
    return get_all_public_templates()

def list_user_habits(user_id: int):
    return get_user_habits(user_id)

# Deletion & history
def delete_habit(user_habit_id: int) -> None:
    # Remove generated plan and completions from Mongo
    delete_plan_data(user_habit_id)
    # Remove user_habit from SQL
    delete_user_habit(user_habit_id)

def clear_user_history(user_id: int) -> None:
    # Remove all Mongo docs related to this user's habits
    delete_all_user_plans(user_id)
    # Remove all SQL user_habits rows for this user
    delete_all_user_habits(user_id)

def check_habit_update_cooldown(user_habit_id: int) -> Dict[str, Any]:
    """
    Check if user can update a habit plan (24-hour cooldown per habit)
    Returns: {'can_update': bool, 'time_remaining': Optional[timedelta], 'message': str}
    """
    
    last_update_str = get_plan_last_update_time(user_habit_id)
    
    if not last_update_str:
        # Plan doesn't exist or never updated, allow update
        return {'can_update': True, 'time_remaining': None, 'message': ''}
    
    # Parse the datetime string
    try:
        if isinstance(last_update_str, str):
            # Handle ISO format with timezone
            if 'T' in last_update_str:
                last_update = datetime.fromisoformat(last_update_str.replace('Z', '+00:00'))
            else:
                last_update = datetime.fromisoformat(last_update_str)
        else:
            last_update = last_update_str
    except (ValueError, AttributeError):
        # If parsing fails, allow update
        return {'can_update': True, 'time_remaining': None, 'message': ''}
    
    # Ensure we're working with timezone-aware datetime
    if last_update.tzinfo is None:
        last_update = last_update.replace(tzinfo=timezone.utc)
    
    now = datetime.now(timezone.utc)
    time_diff = now - last_update
    cooldown_hours = 24
    
    if time_diff < timedelta(hours=cooldown_hours):
        time_remaining = timedelta(hours=cooldown_hours) - time_diff
        hours = int(time_remaining.total_seconds() // 3600)
        minutes = int((time_remaining.total_seconds() % 3600) // 60)
        
        if hours > 0:
            message = f"You can update this habit plan in {hours} hour{'s' if hours > 1 else ''} and {minutes} minute{'s' if minutes != 1 else ''}."
        else:
            message = f"You can update this habit plan in {minutes} minute{'s' if minutes != 1 else ''}."
        
        return {
            'can_update': False,
            'time_remaining': time_remaining,
            'message': message
        }
    
    return {'can_update': True, 'time_remaining': None, 'message': ''}

def update_habit_plan(user_habit_id: int, title: str, goal: str, target_days: int) -> Dict[str, Any]:
    """
    Update/regenerate a habit plan (with cooldown check)
    """
    
    # Check cooldown
    cooldown_check = check_habit_update_cooldown(user_habit_id)
    if not cooldown_check['can_update']:
        raise ServiceError(cooldown_check['message'], 'UPDATE_COOLDOWN')
    
    # Get existing plan to preserve some data
    existing_plan = get_generated_plan(user_habit_id)
    if not existing_plan:
        raise NotFoundError("Habit plan not found")
    
    # Generate new plan
    schedule, ndays, meta = generate_plan(title, target_days, goal)
    
    # Update the plan schedule
    update_plan_schedule(user_habit_id, schedule, version_increment=True)
    
    # Also update metadata with new title and goal if needed
    col_plans.update_one(
        {"user_habit_id": user_habit_id},
        {"$set": {
            "title": title,
            "no_of_days": ndays,
            "metadata": meta
        }}
    )
    
    return {"success": True, "user_habit_id": user_habit_id}

def get_user_calendar_data_with_streaks(user_id: int, year: int, month: int) -> Dict[str, Any]:
    """Get calendar data with streak information"""
    # Get basic calendar data
    calendar_data = get_user_calendar_data(user_id, year, month)
    
    # Calculate current streak
    current_streak = calculate_current_streak_for_user(user_id)
    
    # Get global rank
    global_rank = calculate_user_global_rank(user_id)
    
    # Add streak information to calendar data
    calendar_data.update({
        'current_streak': current_streak,
        'global_rank': global_rank,
        'total_completions': sum(calendar_data.get('completions', {}).values())
    })
    
    return calendar_data

def calculate_current_streak_for_user(user_id: int) -> int:
    """Calculate current streak for a user across all habits"""
    habits = list_user_habits(user_id)
    max_streak = 0
    
    for habit in habits:
        if habit['status'] == 'active':
            user_habit_id = habit['user_habit_id']
            comp = get_completion(user_habit_id) or {"completion": {}}
            completion_map = comp.get("completion", {})
            streak = calculate_current_streak(completion_map)
            max_streak = max(max_streak, streak)
    
    return max_streak

# NEW FUNCTIONS FOR PUBLIC HABITS, LEADERBOARD, AND CALENDAR

def make_habit_public(user_habit_id: int, is_public: bool = True) -> bool:
    """Make a habit public or private"""
    return sql_make_habit_public(user_habit_id, is_public)

def get_public_habits(limit: int = 50) -> List[Dict[str, Any]]:
    """Get all public habits from users"""
    return sql_get_public_habits(limit)

def get_leaderboard(limit: int = 100) -> List[Dict[str, Any]]:
    """Get global leaderboard"""
    return sql_get_leaderboard(limit)

def get_user_calendar_data(user_id: int, year: int, month: int) -> Dict[str, Any]:
    """Get calendar data for a specific month (LeetCode style)"""
    return sql_get_user_calendar_data(user_id, year, month)

# NEW: Helper function to get user stats for display
def get_user_leaderboard_stats(user_id: int) -> Dict[str, Any]:
    """Get current user's leaderboard stats"""
    user_data = get_user_by_id(user_id)
    if user_data:
        return {
            'total_points': user_data.get('total_points', 0),
            'total_habits_completed': user_data.get('total_habits_completed', 0),
            'current_streak': user_data.get('current_streak', 0),
            'global_rank': calculate_user_global_rank(user_id)
        }
    return {
        'total_points': 0,
        'total_habits_completed': 0,
        'current_streak': 0,
        'global_rank': None
    }

def calculate_user_global_rank(user_id: int) -> Optional[int]:
    """Calculate user's global rank in leaderboard"""
    try:
        leaderboard = get_leaderboard(limit=1000)  # Get large enough list to find user
        for index, user in enumerate(leaderboard):
            if user['user_id'] == user_id:
                return index + 1
        return None
    except:
        return None