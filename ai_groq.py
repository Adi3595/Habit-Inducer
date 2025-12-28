from typing import Tuple, Dict, Any
import os
import requests
from config import groq_cfg

def generate_plan(title: str, target_days: int, goal: str, difficulty: str | None = None
                  ) -> Tuple[Dict[str, str], int, Dict[str, Any]]:
    cfg = groq_cfg()
    
    # Enhanced prompt with strict day requirement
    prompt = (
        f"Create a {target_days}-day habit plan for '{title}'. "
        f"Goal: {goal}. Difficulty: {difficulty or 'medium'}. "
        f"IMPORTANT: You MUST create exactly {target_days} days. "
        f"Each day should have a specific, actionable task. "
        f"Return ONLY a numbered list from Day 1 to Day {target_days} with concise daily actions. "
        f"Format: '1. Specific action for day 1' then '2. Specific action for day 2' etc."
    )

    # Use mock if GROQ_API_KEY not set
    if not cfg["api_key"]:
        schedule = {str(i+1): f"{title}: do {min(5+i, 30)} minutes" for i in range(target_days)}
        meta = {"created_by": "ai_groq", "model": "mock", "created_at": "auto", "version": 1}
        return schedule, target_days, meta

    headers = {
        "Authorization": f"Bearer {cfg['api_key']}",
        "Content-Type": "application/json"
    }

    payload = {
        "model": cfg["model"],
        "messages": [
            {"role": "system", "content": "You are a helpful assistant that creates daily habit plans. You MUST return exactly the number of days requested in the format: '1. Action for day 1' etc."},
            {"role": "user", "content": prompt}
        ],
        "temperature": 0.7,
        "max_tokens": 2000
    }

    try:
        resp = requests.post(
            "https://api.groq.com/openai/v1/chat/completions",
            json=payload,
            headers=headers,
            timeout=60
        )
        resp.raise_for_status()
        text = resp.json()["choices"][0]["message"]["content"]
        
        # Parse output into numbered schedule
        lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
        schedule = {}
        
        for ln in lines:
            if "." in ln:
                # Handle both "1. Action" and "Day 1: Action" formats
                if ln.lower().startswith('day'):
                    parts = ln.split(":", 1)
                    if len(parts) == 2:
                        day_part = parts[0].lower().replace('day', '').strip()
                        if day_part.isdigit():
                            schedule[day_part] = parts[1].strip()
                else:
                    num, content = ln.split(".", 1)
                    num = num.strip()
                    if num.isdigit():
                        schedule[num] = content.strip()
        
        # Ensure we have exactly target_days entries
        if len(schedule) != target_days:
            # If parsing failed or wrong number of days, create a default schedule
            schedule = {str(i+1): f"{title}: Day {i+1} action - {goal}" for i in range(target_days)}
        
        meta = {
            "created_by": "ai_groq",
            "model": cfg["model"],
            "created_at": resp.headers.get("Date", ""),
            "version": 1
        }
        return schedule, target_days, meta
        
    except Exception as e:
        # Fallback to mock data on error
        print(f"AI Generation failed: {e}")
        schedule = {str(i+1): f"{title}: Day {i+1} action" for i in range(target_days)}
        meta = {"created_by": "ai_groq", "model": "fallback", "created_at": "auto", "version": 1}
        return schedule, target_days, meta