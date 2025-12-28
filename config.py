import os
import logging
from dotenv import load_dotenv
import mysql.connector
from pymongo import MongoClient
from typing import Dict, Any, Optional

# Configure logging
logger = logging.getLogger(__name__)

# Load environment variables
load_dotenv()

class ConfigError(Exception):
    """Custom exception for configuration errors"""
    pass

def validate_required_env(var_name: str, default: Any = None) -> str:
    """
    Validate that a required environment variable is set.
    Raises ConfigError if not set and no default provided.
    """
    value = os.getenv(var_name, default)
    if value is None:
        raise ConfigError(f"Required environment variable {var_name} is not set")
    return str(value)

def get_int_env(var_name: str, default: int) -> int:
    """Get integer environment variable with validation"""
    try:
        return int(os.getenv(var_name, default))
    except (TypeError, ValueError) as e:
        logger.warning(f"Invalid integer value for {var_name}, using default {default}: {e}")
        return default

def sql_conn():
    """
    Create and return a MySQL connection with error handling and validation
    """
    try:
        # Validate required database configuration
        db_host = validate_required_env("SQL_HOST", "localhost")
        db_user = validate_required_env("SQL_USER", "root")
        db_password = os.getenv("SQL_PASSWORD", "")
        db_name = validate_required_env("SQL_DB", "habit_inducer")
        db_port = get_int_env("SQL_PORT", 3306)
        
        # Connection configuration with additional parameters for reliability
        connection_config = {
            "host": db_host,
            "port": db_port,
            "user": db_user,
            "password": db_password,
            "database": db_name,
            "autocommit": True,
            "charset": "utf8mb4",
            "collation": "utf8mb4_unicode_ci",
            "connect_timeout": 30,  # 30 seconds connection timeout
            "buffered": True,  # Use buffered cursor
        }
        
        # Add connection pool settings for better performance
        if os.getenv("SQL_USE_POOL", "false").lower() == "true":
            connection_config.update({
                "pool_name": "habit_pool",
                "pool_size": get_int_env("SQL_POOL_SIZE", 5),
                "pool_reset_session": True,
            })
        
        conn = mysql.connector.connect(**connection_config)
        
        # Test the connection
        cursor = conn.cursor()
        cursor.execute("SELECT 1")
        cursor.close()
        
        logger.info(f"Successfully connected to MySQL database: {db_name}")
        return conn
        
    except mysql.connector.Error as e:
        logger.error(f"MySQL connection error: {e}")
        raise ConfigError(f"Failed to connect to MySQL database: {e}")
    except Exception as e:
        logger.error(f"Unexpected error during MySQL connection: {e}")
        raise ConfigError(f"Database connection failed: {e}")

def mongo_db():
    """
    Create and return a MongoDB database connection with error handling
    """
    try:
        mongo_uri = os.getenv("MONGO_URI", "mongodb://localhost:27017")
        db_name = validate_required_env("MONGO_DB", "habit_inducer")
        
        # MongoDB connection configuration
        connection_options = {
            "serverSelectionTimeoutMS": 10000,  # 10 second timeout
            "connectTimeoutMS": 10000,
            "socketTimeoutMS": 30000,
            "maxPoolSize": 50,
            "minPoolSize": 10,
        }
        
        # Add authentication if provided
        mongo_user = os.getenv("MONGO_USER")
        mongo_password = os.getenv("MONGO_PASSWORD")
        if mongo_user and mongo_password:
            if "@" in mongo_uri:
                logger.warning("MONGO_USER and MONGO_PASSWORD provided but MONGO_URI already contains credentials")
            else:
                # Insert credentials into URI
                from urllib.parse import quote_plus
                safe_user = quote_plus(mongo_user)
                safe_password = quote_plus(mongo_password)
                if "mongodb://" in mongo_uri:
                    mongo_uri = mongo_uri.replace("mongodb://", f"mongodb://{safe_user}:{safe_password}@")
                elif "mongodb+srv://" in mongo_uri:
                    mongo_uri = mongo_uri.replace("mongodb+srv://", f"mongodb+srv://{safe_user}:{safe_password}@")
        
        client = MongoClient(mongo_uri, **connection_options)
        
        # Test the connection
        client.admin.command('ping')
        
        db = client[db_name]
        logger.info(f"Successfully connected to MongoDB database: {db_name}")
        return db
        
    except Exception as e:
        logger.error(f"MongoDB connection error: {e}")
        raise ConfigError(f"Failed to connect to MongoDB: {e}")

def app_timezone() -> str:
    """
    Get application timezone with validation
    """
    tz = os.getenv("APP_TIMEZONE", "UTC")
    
    # Validate timezone format (basic check)
    if not tz or not isinstance(tz, str):
        logger.warning(f"Invalid timezone '{tz}', using UTC")
        return "UTC"
    
    # Common valid timezones
    common_timezones = ["UTC", "EST", "PST", "CST", "EDT", "PDT", "CDT", "GMT"]
    if tz not in common_timezones and "/" not in tz:
        logger.warning(f"Unusual timezone format '{tz}', ensure it's valid")
    
    return tz

def day_rollover_utc() -> str:
    """
    Get day rollover time with validation
    Returns time in HH:MM format
    """
    rollover_time = os.getenv("DAY_ROLLOVER_UTC", "00:00")
    
    try:
        # Validate time format
        if not isinstance(rollover_time, str):
            raise ValueError("Rollover time must be a string")
        
        parts = rollover_time.split(":")
        if len(parts) != 2:
            raise ValueError("Time must be in HH:MM format")
        
        hour = int(parts[0])
        minute = int(parts[1])
        
        if not (0 <= hour <= 23):
            raise ValueError("Hour must be between 0 and 23")
        if not (0 <= minute <= 59):
            raise ValueError("Minute must be between 0 and 59")
            
        return f"{hour:02d}:{minute:02d}"
        
    except (ValueError, TypeError) as e:
        logger.warning(f"Invalid day rollover time '{rollover_time}', using '00:00': {e}")
        return "00:00"

def groq_cfg() -> Dict[str, str]:
    """
    Get Groq API configuration with validation
    """
    api_key = os.getenv("GROQ_API_KEY", "")
    model = os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile")
    
    # Validate model against known Groq models
    supported_models = [
        "llama-3.3-70b-versatile",
        "llama-3.1-8b-instant",
        "llama-3.1-70b-versatile", 
        "llama-3.2-1b-preview",
        "llama-3.2-3b-preview",
        "llama-guard-3-8b",
        "mixtral-8x7b-32768",
        "gemma2-9b-it"
    ]
    
    if model not in supported_models:
        logger.warning(f"Unsupported Groq model '{model}'. Using default 'llama-3.3-70b-versatile'")
        model = "llama-3.3-70b-versatile"
    
    config = {
        "api_key": api_key,
        "model": model,
    }
    
    # Log configuration status (without exposing API key)
    if not api_key:
        logger.warning("Groq API key not set. AI features will use mock data.")
    else:
        logger.info(f"Groq AI configured with model: {model}")
    
    return config

def get_app_config() -> Dict[str, Any]:
    """
    Get complete application configuration for health checks and monitoring
    """
    return {
        "database": {
            "sql_host": os.getenv("SQL_HOST", "localhost"),
            "sql_database": os.getenv("SQL_DB", "habit_inducer"),
            "mongo_database": os.getenv("MONGO_DB", "habit_inducer"),
        },
        "app": {
            "timezone": app_timezone(),
            "day_rollover": day_rollover_utc(),
            "debug_mode": os.getenv("FLASK_DEBUG", "false").lower() == "true",
        },
        "ai": {
            "groq_enabled": bool(os.getenv("GROQ_API_KEY")),
            "groq_model": os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile"),
        }
    }

def check_dependencies() -> Dict[str, bool]:
    """
    Check if all required dependencies and configurations are available
    """
    checks = {
        "mysql_connection": False,
        "mongodb_connection": False,
        "groq_api": False,
    }
    
    try:
        # Test MySQL connection
        conn = sql_conn()
        conn.close()
        checks["mysql_connection"] = True
    except Exception as e:
        logger.error(f"MySQL dependency check failed: {e}")
    
    try:
        # Test MongoDB connection
        db = mongo_db()
        db.command('ping')
        checks["mongodb_connection"] = True
    except Exception as e:
        logger.error(f"MongoDB dependency check failed: {e}")
    
    # Check Groq API key (without testing the actual API)
    checks["groq_api"] = bool(os.getenv("GROQ_API_KEY"))
    
    return checks

# Initialize and validate configuration on import
try:
    # Log configuration status
    config = get_app_config()
    logger.info("Application configuration loaded successfully")
    
    # Perform dependency checks in background (could be moved to app startup)
    dependencies = check_dependencies()
    if not all(dependencies.values()):
        logger.warning("Some dependencies are not available: %s", dependencies)
        
except Exception as e:
    logger.error(f"Configuration initialization failed: {e}")
    raise