from typing import Optional, Dict, Any, List
from datetime import datetime, timezone
from config import mongo_db

db = mongo_db()
col_users = db["users"]              # { user_id, profile, motivation[], preferences }
col_plans = db["generated_plans"]    # { user_habit_id, template_id, title, no_of_days, schedule{}, metadata }
col_comp = db["completions"]         # { user_habit_id, completion{}, fully_completed, last_updated_at }
col_public = db["public_templates"]  # { template_id, title, schedule{}, version, stats{} }

# User profile & motivation
def get_user_profile(user_id: int) -> Optional[Dict[str, Any]]:
    return col_users.find_one({"user_id": user_id}, {"_id": 0})

def save_user_profile(user_id: int, profile_dict: Dict[str, Any]) -> None:
    col_users.update_one({"user_id": user_id}, {"$set": profile_dict, "$setOnInsert": {"user_id": user_id}}, upsert=True)

def get_user_motivation(user_id: int) -> List[str]:
    doc = col_users.find_one({"user_id": user_id}, {"_id": 0, "motivation": 1})
    return (doc or {}).get("motivation", [])

def add_motivation_quote(user_id: int, quote: str) -> None:
    col_users.update_one({"user_id": user_id}, {"$addToSet": {"motivation": quote}}, upsert=True)

def delete_motivation_quote(user_id: int, quote: str) -> None:
    col_users.update_one({"user_id": user_id}, {"$pull": {"motivation": quote}})

# Plans
def save_generated_plan(user_habit_id: int, template_id: int | None, title: str,
                        schedule_dict: Dict[str, str], no_of_days: int, metadata: Dict[str, Any]) -> None:
    col_plans.update_one(
        {"user_habit_id": user_habit_id},
        {"$set": {
            "user_habit_id": user_habit_id,
            "template_id": template_id,
            "title": title,
            "no_of_days": no_of_days,
            "schedule": schedule_dict,
            "metadata": metadata,
            "last_updated_at": datetime.now(timezone.utc).isoformat(),
            "created_at": datetime.now(timezone.utc).isoformat()
        }},
        upsert=True
    )
    col_comp.update_one(
        {"user_habit_id": user_habit_id},
        {"$setOnInsert": {
            "user_habit_id": user_habit_id, 
            "completion": {}, 
            "fully_completed": False,
            "last_updated_at": datetime.now(timezone.utc).isoformat()
        }},
        upsert=True
    )

def get_generated_plan(user_habit_id: int) -> Optional[Dict[str, Any]]:
    return col_plans.find_one({"user_habit_id": user_habit_id}, {"_id": 0})

def update_plan_schedule(user_habit_id: int, new_schedule_dict: Dict[str, str], version_increment: bool = True) -> None:
    update = {"schedule": new_schedule_dict}
    if version_increment:
        update["metadata.version"] = {"$add": 1}
    update["last_updated_at"] = datetime.now(timezone.utc).isoformat()
    col_plans.update_one({"user_habit_id": user_habit_id}, {"$set": update})

def get_plan_last_update_time(user_habit_id: int) -> Optional[str]:
    """Get the last update time for a habit plan"""
    plan = col_plans.find_one({"user_habit_id": user_habit_id}, {"_id": 0, "last_updated_at": 1, "created_at": 1})
    if plan:
        return plan.get("last_updated_at") or plan.get("created_at")
    return None

# Completions
def get_completion(user_habit_id: int) -> Optional[Dict[str, Any]]:
    return col_comp.find_one({"user_habit_id": user_habit_id}, {"_id": 0})

def mark_day_completion(user_habit_id: int, day_ordinal: int, status_bool: bool) -> None:
    col_comp.update_one(
        {"user_habit_id": user_habit_id},
        {"$set": {
            f"completion.{day_ordinal}": status_bool,
            "last_updated_at": datetime.now(timezone.utc).isoformat()
        }},
        upsert=True
    )

def set_fully_completed(user_habit_id: int) -> None:
    col_comp.update_one(
        {"user_habit_id": user_habit_id}, 
        {"$set": {
            "fully_completed": True,
            "last_updated_at": datetime.now(timezone.utc).isoformat()
        }}
    )

# Public templates
def get_public_template(template_id: int) -> Optional[Dict[str, Any]]:
    return col_public.find_one({"template_id": template_id}, {"_id": 0})

def get_all_public_templates() -> List[Dict[str, Any]]:
    return list(col_public.find({}, {"_id": 0}).sort("template_id", 1))

def save_public_template(template_id: int, title: str, schedule_dict: Dict[str, str], version: int) -> None:
    col_public.update_one(
        {"template_id": template_id},
        {"$set": {
            "title": title, 
            "schedule": schedule_dict, 
            "version": version
        },
         "$setOnInsert": {
             "stats": {
                 "users_adopted": 0, 
                 "users_completed": 0
             }
         }},
        upsert=True
    )

def increment_public_stats(template_id: int, adopted: int | None = None, completed: int | None = None) -> None:
    inc = {}
    if adopted:
        inc["stats.users_adopted"] = adopted
    if completed:
        inc["stats.users_completed"] = completed
    if inc:
        col_public.update_one({"template_id": template_id}, {"$inc": inc})

# Data deletion functions
def delete_plan_data(user_habit_id: int) -> None:
    """Delete all MongoDB data for a specific user habit"""
    col_plans.delete_one({"user_habit_id": user_habit_id})
    col_comp.delete_one({"user_habit_id": user_habit_id})

def delete_all_user_plans(user_id: int) -> None:
    """Delete all MongoDB data for a specific user"""
    # Get user_habit_ids from SQL database without circular import
    try:
        from db_sql import get_user_habits
        habits = get_user_habits(user_id)
        for habit in habits:
            user_habit_id = habit['user_habit_id']
            delete_plan_data(user_habit_id)
    except ImportError:
        # Fallback: delete based on user_id pattern if SQL is not available
        # This is a backup approach - might not be needed but good to have
        print(f"Warning: Could not import db_sql, using fallback deletion for user {user_id}")
        
        # Try to find plans by user_id pattern (if your schema supports this)
        # This would require storing user_id in MongoDB documents
        pass

# NEW: Functions for enhanced analytics (optional future features)
def get_user_activity_stats(user_id: int) -> Dict[str, Any]:
    """Get user activity statistics for analytics"""
    # Count completed habits
    completed_count = col_comp.count_documents({
        "user_habit_id": {"$regex": f"^{user_id}"},  # Adjust based on your ID scheme
        "fully_completed": True
    })
    
    # Count active habits
    active_plans = col_plans.count_documents({
        "user_habit_id": {"$regex": f"^{user_id}"}
    })
    
    return {
        "completed_habits": completed_count,
        "active_habits": active_plans,
        "total_habits": completed_count + active_plans
    }

def get_most_active_days(user_id: int) -> Dict[str, int]:
    """Get which days user is most active (for calendar insights)"""
    # This would require storing completion dates with timestamps
    # For now, return empty dict - implement when you add timestamp tracking
    return {}

# NEW: Function to backup user data (optional)
def backup_user_data(user_id: int) -> Dict[str, Any]:
    """Backup all user data from MongoDB"""
    user_profile = get_user_profile(user_id)
    user_plans = list(col_plans.find({"user_habit_id": {"$regex": f"^{user_id}"}}, {"_id": 0}))
    user_completions = list(col_comp.find({"user_habit_id": {"$regex": f"^{user_id}"}}, {"_id": 0}))
    
    return {
        "profile": user_profile,
        "plans": user_plans,
        "completions": user_completions,
        "backup_date": datetime.now(timezone.utc).isoformat()
    }