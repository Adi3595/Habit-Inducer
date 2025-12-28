from flask import Flask, request, jsonify, session, redirect, send_file
from datetime import date, datetime
from services import (
    register_user, login_user, create_new_habit, mark_progress, 
    get_progress, list_user_habits, get_public_catalog, 
    adopt_public_habit, merged_user_profile, delete_habit, clear_user_history,
    update_habit_plan, check_habit_update_cooldown,
    make_habit_public, get_public_habits, get_leaderboard, get_user_calendar_data,
    get_detailed_progress, check_missed_habits, get_user_calendar_data_with_streaks,
    get_user_leaderboard_stats, ServiceError, ValidationError, AuthError
)
import secrets
import os
import traceback
import logging

# Configure logging
logger = logging.getLogger(__name__)

app = Flask(__name__)
app.secret_key = secrets.token_hex(32)

# Serve login page by default
@app.route('/')
def index():
    return redirect('/login')

@app.route('/login')
def login():
    if 'user_id' in session:
        return redirect('/dashboard')
    return send_file('login.html')

@app.route('/dashboard')
def dashboard():
    if 'user_id' not in session:
        return redirect('/login')
    return send_file('index.html')

@app.route('/habit-details')
def habit_details():
    if 'user_id' not in session:
        return redirect('/login')
    return send_file('habit_details.html')

# API routes with enhanced error handling
@app.route('/api/register', methods=['POST'])
def api_register():
    data = request.json
    if not data:
        return jsonify({'success': False, 'error': 'No JSON data provided'}), 400
    
    try:
        required_fields = ['username', 'password']
        for field in required_fields:
            if field not in data or not str(data[field]).strip():
                return jsonify({
                    'success': False, 
                    'error': f'Missing required field: {field}'
                }), 400
        
        uid = register_user(data['username'].strip(), data['password'])
        return jsonify({'success': True, 'user_id': uid})
    except ValidationError as e:
        return jsonify({'success': False, 'error': e.message}), 400
    except ServiceError as e:
        return jsonify({'success': False, 'error': e.message, 'code': e.code}), 400
    except Exception as e:
        logger.error(f"Registration error: {e}\n{traceback.format_exc()}")
        return jsonify({'success': False, 'error': 'Registration failed'}), 500

@app.route('/api/login', methods=['POST'])
def api_login():
    data = request.json
    if not data:
        return jsonify({'success': False, 'error': 'No JSON data provided'}), 400
    
    try:
        required_fields = ['username', 'password']
        for field in required_fields:
            if field not in data or not str(data[field]).strip():
                return jsonify({
                    'success': False, 
                    'error': f'Missing required field: {field}'
                }), 400
        
        user = login_user(data['username'].strip(), data['password'])
        if user:
            session['user_id'] = user['user_id']
            session['username'] = data['username']
            return jsonify({'success': True, 'user': user})
        return jsonify({'success': False, 'error': 'Invalid credentials'}), 401
    except Exception as e:
        logger.error(f"Login error: {e}\n{traceback.format_exc()}")
        return jsonify({'success': False, 'error': 'Login failed'}), 500

@app.route('/api/logout', methods=['POST'])
def api_logout():
    session.clear()
    return jsonify({'success': True})

@app.route('/api/user')
def api_user():
    if 'user_id' in session:
        try:
            profile = merged_user_profile(session['user_id'])
            return jsonify({
                'logged_in': True,
                'user_id': session['user_id'],
                'username': session['username'],
                'profile': profile
            })
        except Exception as e:
            logger.error(f"User profile error: {e}\n{traceback.format_exc()}")
            return jsonify({'success': False, 'error': 'Failed to load user profile'}), 500
    return jsonify({'logged_in': False})

@app.route('/api/habits/create', methods=['POST'])
def api_create_habit():
    if 'user_id' not in session:
        return jsonify({'success': False, 'error': 'Not logged in'}), 401
    
    data = request.json
    if not data:
        return jsonify({'success': False, 'error': 'No JSON data provided'}), 400
    
    try:
        required_fields = ['title', 'goal', 'target_days']
        for field in required_fields:
            if field not in data or not str(data[field]).strip():
                return jsonify({
                    'success': False, 
                    'error': f'Missing required field: {field}'
                }), 400
        
        uhid = create_new_habit(
            session['user_id'],
            data['title'].strip(),
            data.get('description', '').strip(),
            data['goal'].strip(),
            date.today(),
            int(data['target_days'])
        )
        return jsonify({'success': True, 'user_habit_id': uhid})
    except ValidationError as e:
        return jsonify({'success': False, 'error': e.message}), 400
    except ServiceError as e:
        return jsonify({'success': False, 'error': e.message, 'code': e.code}), 400
    except ValueError as e:
        return jsonify({'success': False, 'error': 'Invalid target days value'}), 400
    except Exception as e:
        logger.error(f"Create habit error: {e}\n{traceback.format_exc()}")
        return jsonify({'success': False, 'error': 'Failed to create habit'}), 500
    
@app.route('/api/habits/generated')
def api_get_generated_habits():
    """Get AI-generated habits for the current user"""
    if 'user_id' not in session:
        return jsonify({'success': False, 'error': 'Not logged in'}), 401
    
    try:
        habits = list_user_habits(session['user_id'])
        # Filter for AI-generated habits (those without public_template_id)
        generated_habits = [h for h in habits if not h.get('public_template_id')]
        return jsonify({'success': True, 'habits': generated_habits})
    except Exception as e:
        logger.error(f"Get generated habits error: {e}\n{traceback.format_exc()}")
        return jsonify({'success': False, 'error': 'Failed to load generated habits'}), 500

@app.route('/api/habits/adopt', methods=['POST'])
def api_adopt_habit():
    if 'user_id' not in session:
        return jsonify({'success': False, 'error': 'Not logged in'}), 401
    
    data = request.json
    if not data:
        return jsonify({'success': False, 'error': 'No JSON data provided'}), 400
    
    try:
        required_fields = ['template_id', 'goal', 'target_days']
        for field in required_fields:
            if field not in data or not str(data[field]).strip():
                return jsonify({
                    'success': False, 
                    'error': f'Missing required field: {field}'
                }), 400
        
        uhid = adopt_public_habit(
            session['user_id'],
            data['template_id'],
            data['goal'].strip(),
            date.today(),
            int(data['target_days'])
        )
        return jsonify({'success': True, 'user_habit_id': uhid})
    except ValidationError as e:
        return jsonify({'success': False, 'error': e.message}), 400
    except ServiceError as e:
        return jsonify({'success': False, 'error': e.message, 'code': e.code}), 400
    except ValueError as e:
        return jsonify({'success': False, 'error': 'Invalid target days value'}), 400
    except Exception as e:
        logger.error(f"Adopt habit error: {e}\n{traceback.format_exc()}")
        return jsonify({'success': False, 'error': 'Failed to adopt habit'}), 500

@app.route('/api/habits/mark-progress', methods=['POST'])
def api_mark_progress():
    if 'user_id' not in session:
        return jsonify({'success': False, 'error': 'Not logged in'}), 401
    
    data = request.json
    if not data:
        return jsonify({'success': False, 'error': 'No JSON data provided'}), 400
    
    try:
        required_fields = ['user_habit_id', 'day', 'done']
        for field in required_fields:
            if field not in data:
                return jsonify({
                    'success': False, 
                    'error': f'Missing required field: {field}'
                }), 400
        
        result = mark_progress(data['user_habit_id'], data['day'], data['done'])
        return jsonify({'success': True, 'result': result})
    except ValidationError as e:
        return jsonify({'success': False, 'error': e.message}), 400
    except ServiceError as e:
        return jsonify({'success': False, 'error': e.message, 'code': e.code}), 400
    except Exception as e:
        logger.error(f"Mark progress error: {e}\n{traceback.format_exc()}")
        return jsonify({'success': False, 'error': 'Failed to mark progress'}), 500

@app.route('/api/habits/progress/<int:user_habit_id>')
def api_get_progress(user_habit_id):
    if 'user_id' not in session:
        return jsonify({'success': False, 'error': 'Not logged in'}), 401
    
    try:
        result = get_progress(user_habit_id)
        return jsonify({'success': True, 'result': result})
    except Exception as e:
        logger.error(f"Get progress error: {e}\n{traceback.format_exc()}")
        return jsonify({'success': False, 'error': 'Failed to load progress'}), 500

@app.route('/api/habits/list')
def api_list_habits():
    if 'user_id' not in session:
        return jsonify({'success': False, 'error': 'Not logged in'}), 401
    
    try:
        habits = list_user_habits(session['user_id'])
        return jsonify({'success': True, 'habits': habits})
    except Exception as e:
        logger.error(f"List habits error: {e}\n{traceback.format_exc()}")
        return jsonify({'success': False, 'error': 'Failed to load habits'}), 500

@app.route('/api/templates/public')
def api_public_templates():
    try:
        templates = get_public_catalog()
        return jsonify({'success': True, 'templates': templates})
    except Exception as e:
        logger.error(f"Public templates error: {e}\n{traceback.format_exc()}")
        return jsonify({'success': False, 'error': 'Failed to load templates'}), 500

@app.route('/api/habits/delete', methods=['POST'])
def api_delete_habit():
    if 'user_id' not in session:
        return jsonify({'success': False, 'error': 'Not logged in'}), 401
    
    data = request.json
    if not data:
        return jsonify({'success': False, 'error': 'No JSON data provided'}), 400
    
    try:
        if 'user_habit_id' not in data:
            return jsonify({'success': False, 'error': 'Missing user_habit_id'}), 400
        
        delete_habit(data['user_habit_id'])
        return jsonify({'success': True})
    except ServiceError as e:
        return jsonify({'success': False, 'error': e.message, 'code': e.code}), 400
    except Exception as e:
        logger.error(f"Delete habit error: {e}\n{traceback.format_exc()}")
        return jsonify({'success': False, 'error': 'Failed to delete habit'}), 500

@app.route('/api/habits/clear-history', methods=['POST'])
def api_clear_history():
    if 'user_id' not in session:
        return jsonify({'success': False, 'error': 'Not logged in'}), 401
    
    try:
        clear_user_history(session['user_id'])
        return jsonify({'success': True})
    except Exception as e:
        logger.error(f"Clear history error: {e}\n{traceback.format_exc()}")
        return jsonify({'success': False, 'error': 'Failed to clear history'}), 500

@app.route('/api/habits/update-plan', methods=['POST'])
def api_update_habit_plan():
    if 'user_id' not in session:
        return jsonify({'success': False, 'error': 'Not logged in'}), 401
    
    data = request.json
    if not data:
        return jsonify({'success': False, 'error': 'No JSON data provided'}), 400
    
    try:
        if 'user_habit_id' not in data:
            return jsonify({'success': False, 'error': 'Missing user_habit_id'}), 400
        
        user_habit_id = int(data['user_habit_id'])
        habits = list_user_habits(session['user_id'])
        habit = next((h for h in habits if h['user_habit_id'] == user_habit_id), None)
        
        if not habit:
            return jsonify({'success': False, 'error': 'Habit not found'}), 404
        
        cooldown_check = check_habit_update_cooldown(user_habit_id)
        if not cooldown_check['can_update']:
            return jsonify({
                'success': False,
                'error': cooldown_check['message'],
                'cooldown': True,
                'time_remaining_seconds': int(cooldown_check['time_remaining'].total_seconds()) if cooldown_check['time_remaining'] else 0
            }), 429  # Too Many Requests
        
        result = update_habit_plan(
            user_habit_id,
            data.get('title', habit.get('title', '')),
            data.get('goal', habit.get('goal', '')),
            int(data.get('target_days', habit.get('target_days', 7)))
        )
        
        return jsonify({'success': True, 'result': result})
    except ValidationError as e:
        return jsonify({'success': False, 'error': e.message}), 400
    except ServiceError as e:
        return jsonify({'success': False, 'error': e.message, 'code': e.code}), 400
    except ValueError as e:
        return jsonify({'success': False, 'error': 'Invalid numeric value'}), 400
    except Exception as e:
        logger.error(f"Update habit plan error: {e}\n{traceback.format_exc()}")
        return jsonify({'success': False, 'error': 'Failed to update habit plan'}), 500

@app.route('/api/habits/update-cooldown/<int:user_habit_id>')
def api_check_update_cooldown(user_habit_id):
    if 'user_id' not in session:
        return jsonify({'success': False, 'error': 'Not logged in'}), 401
    
    try:
        habits = list_user_habits(session['user_id'])
        habit = next((h for h in habits if h['user_habit_id'] == user_habit_id), None)
        
        if not habit:
            return jsonify({'success': False, 'error': 'Habit not found'}), 404
        
        cooldown_check = check_habit_update_cooldown(user_habit_id)
        return jsonify({
            'success': True,
            'can_update': cooldown_check['can_update'],
            'message': cooldown_check['message'],
            'time_remaining_seconds': int(cooldown_check['time_remaining'].total_seconds()) if cooldown_check['time_remaining'] else 0
        })
    except Exception as e:
        logger.error(f"Check cooldown error: {e}\n{traceback.format_exc()}")
        return jsonify({'success': False, 'error': 'Failed to check cooldown'}), 500

# Public Habits, Leaderboard, and Calendar APIs
@app.route('/api/habits/make-public', methods=['POST'])
def api_make_habit_public():
    """Make a habit public or private"""
    if 'user_id' not in session:
        return jsonify({'success': False, 'error': 'Not logged in'}), 401
    
    data = request.json
    if not data:
        return jsonify({'success': False, 'error': 'No JSON data provided'}), 400
    
    try:
        if 'user_habit_id' not in data:
            return jsonify({'success': False, 'error': 'Missing user_habit_id'}), 400
        
        # Verify the habit belongs to the current user
        habits = list_user_habits(session['user_id'])
        user_habit_ids = [h['user_habit_id'] for h in habits]
        
        if data['user_habit_id'] not in user_habit_ids:
            return jsonify({'success': False, 'error': 'Habit not found or access denied'}), 403
        
        result = make_habit_public(data['user_habit_id'], data.get('is_public', True))
        return jsonify({'success': True, 'result': result})
    except ServiceError as e:
        return jsonify({'success': False, 'error': e.message, 'code': e.code}), 400
    except Exception as e:
        logger.error(f"Make habit public error: {e}\n{traceback.format_exc()}")
        return jsonify({'success': False, 'error': 'Failed to update habit visibility'}), 500

@app.route('/api/habits/public')
def api_get_public_habits():
    """Get all public habits from the community"""
    try:
        habits = get_public_habits()
        return jsonify({'success': True, 'habits': habits})
    except Exception as e:
        logger.error(f"Get public habits error: {e}\n{traceback.format_exc()}")
        return jsonify({'success': False, 'error': 'Failed to load public habits'}), 500

@app.route('/api/leaderboard')
def api_get_leaderboard():
    """Get global leaderboard"""
    try:
        leaderboard = get_leaderboard()
        return jsonify({'success': True, 'leaderboard': leaderboard})
    except Exception as e:
        logger.error(f"Get leaderboard error: {e}\n{traceback.format_exc()}")
        return jsonify({'success': False, 'error': 'Failed to load leaderboard'}), 500

@app.route('/api/calendar/<int:year>/<int:month>')
def api_get_calendar_data(year: int, month: int):
    """Get calendar data for a specific month with streak information"""
    if 'user_id' not in session:
        return jsonify({'success': False, 'error': 'Not logged in'}), 401
    
    try:
        # Validate month input
        if month < 1 or month > 12:
            return jsonify({'success': False, 'error': 'Invalid month'}), 400
        
        # Get calendar data with streak information
        calendar_data = get_user_calendar_data_with_streaks(session['user_id'], year, month)
        return jsonify({'success': True, 'calendar': calendar_data})
    except Exception as e:
        logger.error(f"Get calendar data error: {e}\n{traceback.format_exc()}")
        return jsonify({'success': False, 'error': 'Failed to load calendar data'}), 500

@app.route('/api/habits/progress-detailed/<int:user_habit_id>')
def api_get_detailed_progress(user_habit_id):
    """Get detailed progress view for a habit"""
    if 'user_id' not in session:
        return jsonify({'success': False, 'error': 'Not logged in'}), 401
    
    try:
        result = get_detailed_progress(user_habit_id)
        return jsonify({'success': True, 'result': result})
    except Exception as e:
        logger.error(f"Get detailed progress error: {e}\n{traceback.format_exc()}")
        return jsonify({'success': False, 'error': 'Failed to load detailed progress'}), 500

@app.route('/api/notifications/missed-habits')
def api_get_missed_habits():
    """Get today's missed habits for the current user"""
    if 'user_id' not in session:
        return jsonify({'success': False, 'error': 'Not logged in'}), 401
    
    try:
        missed_habits_data = check_missed_habits(session['user_id'])
        return jsonify({'success': True, 'missed_habits': missed_habits_data['notifications']})
    except Exception as e:
        logger.error(f"Get missed habits error: {e}\n{traceback.format_exc()}")
        return jsonify({'success': False, 'error': 'Failed to load notifications'}), 500

@app.route('/api/user/points')
def api_get_user_points():
    """Get current user's points and stats"""
    if 'user_id' not in session:
        return jsonify({'success': False, 'error': 'Not logged in'}), 401
    
    try:
        from db_sql import get_user_by_id
        user = get_user_by_id(session['user_id'])
        return jsonify({
            'success': True, 
            'points': user.get('total_points', 0) if user else 0,
            'completed_habits': user.get('total_habits_completed', 0) if user else 0,
            'current_streak': user.get('current_streak', 0) if user else 0
        })
    except Exception as e:
        logger.error(f"Get user points error: {e}\n{traceback.format_exc()}")
        return jsonify({'success': False, 'error': 'Failed to load user points'}), 500

@app.route('/api/calendar/current')
def api_get_current_calendar():
    """Get calendar data for current month"""
    if 'user_id' not in session:
        return jsonify({'success': False, 'error': 'Not logged in'}), 401
    
    try:
        now = datetime.now()
        calendar_data = get_user_calendar_data(session['user_id'], now.year, now.month)
        return jsonify({'success': True, 'calendar': calendar_data})
    except Exception as e:
        logger.error(f"Get current calendar error: {e}\n{traceback.format_exc()}")
        return jsonify({'success': False, 'error': 'Failed to load calendar'}), 500

# Global error handlers
@app.errorhandler(404)
def not_found(error):
    return jsonify({'success': False, 'error': 'Resource not found'}), 404

@app.errorhandler(500)
def internal_error(error):
    logger.error(f"Server Error: {error}\n{traceback.format_exc()}")
    return jsonify({'success': False, 'error': 'Internal server error'}), 500

@app.errorhandler(400)
def bad_request(error):
    return jsonify({'success': False, 'error': 'Bad request'}), 400

@app.errorhandler(401)
def unauthorized(error):
    return jsonify({'success': False, 'error': 'Unauthorized'}), 401

@app.errorhandler(403)
def forbidden(error):
    return jsonify({'success': False, 'error': 'Forbidden'}), 403

@app.errorhandler(429)
def too_many_requests(error):
    return jsonify({'success': False, 'error': 'Too many requests'}), 429

# Request validation middleware
@app.before_request
def validate_json():
    if request.method in ['POST', 'PUT'] and request.is_json:
        try:
            request.get_json()
        except Exception as e:
            return jsonify({'success': False, 'error': 'Invalid JSON in request body'}), 400

# Health check endpoints
@app.route('/api/health/detailed')
def api_health_detailed():
    try:
        # Test database connections
        from db_sql import sql_conn
        from db_mongo import mongo_db
        
        sql_status = "healthy"
        mongo_status = "healthy"
        
        # Test SQL connection
        try:
            conn = sql_conn()
            cursor = conn.cursor()
            cursor.execute("SELECT 1")
            cursor.close()
            conn.close()
        except Exception as e:
            sql_status = f"unhealthy: {str(e)}"
        
        # Test MongoDB connection
        try:
            db = mongo_db()
            db.command('ping')
        except Exception as e:
            mongo_status = f"unhealthy: {str(e)}"
        
        return jsonify({
            'status': 'healthy',
            'timestamp': datetime.now().isoformat(),
            'database': {
                'sql': sql_status,
                'mongo': mongo_status
            },
            'environment': {
                'python_version': os.environ.get('PYTHON_VERSION', 'unknown'),
                'debug_mode': app.debug
            }
        })
    except Exception as e:
        logger.error(f"Health check error: {e}\n{traceback.format_exc()}")
        return jsonify({'status': 'unhealthy', 'error': str(e)}), 500

@app.route('/api/health')
def api_health():
    return jsonify({'status': 'healthy', 'timestamp': datetime.now().isoformat()})

# Serve static files
@app.route('/<path:filename>')
def serve_static(filename):
    try:
        return send_file(filename)
    except Exception as e:
        logger.error(f"Static file error: {e}\n{traceback.format_exc()}")
        return jsonify({'error': 'File not found'}), 404

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=True)