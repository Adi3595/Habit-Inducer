# Habit Inducer

A modern web application for building and tracking personal habits using AI-generated plans. Transform your goals into actionable daily routines with gamification, community sharing, and intelligent progress tracking.

## Features

- **AI-Powered Habit Generation**: Create personalized habit plans using Groq AI based on your goals and target duration
- **Progress Tracking**: Visual progress bars, streak counters, and detailed daily breakdowns
- **Community Features**: Share habits publicly, adopt community templates, and compete on leaderboards
- **Gamification**: Earn points for daily completions, unlock achievements, and track streaks
- **Calendar Integration**: Monthly calendar view with habit completion visualization
- **Real-time Notifications**: Get reminded about missed habits and celebrate completions
- **Responsive Design**: Works seamlessly on desktop and mobile devices

## Tech Stack

- **Backend**: Flask (Python)
- **Frontend**: HTML5, CSS3, JavaScript (Vanilla)
- **Database**: SQL Server with MongoDB for plan storage
- **AI Integration**: Groq API for habit plan generation
- **Styling**: Custom CSS with LeetCode-inspired dark theme

## Installation

### Prerequisites

- Python 3.8+
- SQL Server
- MongoDB
- Groq API key

### Setup

1. Clone the repository:
```bash
git clone https://github.com/Adi3595/Habit-Inducer.git
cd habit-inducer
```

2. Install dependencies:
```bash
pip install flask pymongo pyodbc
```

3. Configure your database connections in `config.py`

4. Set up your Groq API key in `ai_groq.py`

5. Run database migrations:
```bash
python migrate_db.py
```

6. Start the application:
```bash
python app.py
```

Visit `http://localhost:5000` to access the application.

## Usage

1. **Register/Login**: Create an account or log in
2. **Create Habits**: Use the AI generator to create personalized habit plans
3. **Track Progress**: Mark daily completions and watch your streaks grow
4. **Explore Community**: Browse public habits and adopt templates
5. **Compete**: Check your ranking on the global leaderboard
6. **Review History**: Use the calendar to visualize your progress over time

## API Endpoints

The application provides a RESTful API for all major operations:

- `POST /api/register` - User registration
- `POST /api/login` - User authentication
- `POST /api/habits/create` - Generate new habit plan
- `GET /api/habits/list` - Get user's habits
- `POST /api/habits/mark-progress` - Mark daily progress
- `GET /api/leaderboard` - Global leaderboard
- `GET /api/calendar/{year}/{month}` - Monthly calendar data

## Contributing

Contributions are welcome! Please feel free to submit a Pull Request.

## Acknowledgments

- Inspired by habit-tracking apps like Habitica and Loop Habit Tracker
- AI integration powered by Groq
- UI design inspired by LeetCode's clean, dark aesthetic
