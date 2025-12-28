INSERT INTO habits (title, description)
VALUES ('Meditation', 'Mindfulness practice'), ('Walking', 'Daily brisk walk')
ON DUPLICATE KEY UPDATE title = VALUES(title);

-- Example user
INSERT INTO users (username, password)
VALUES ('demo_user', 'demo_pass')
ON DUPLICATE KEY UPDATE username = VALUES(username);

-- Example assignment (ensure user_id=1 and habit_id=1 exist)
INSERT INTO user_habits (user_id, habit_id, goal, start_date, target_days, status, public_template_id)
VALUES (1, 1, 'Build a 30-day meditation streak', CURDATE(), 30, 'active', 202)
ON DUPLICATE KEY UPDATE goal = VALUES(goal);
