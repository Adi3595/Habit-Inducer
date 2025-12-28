-- View: concise list of a user’s current habits
CREATE OR REPLACE VIEW v_user_active_habits AS
SELECT
  uh.user_habit_id,
  uh.user_id,
  uh.habit_id,
  h.title,
  h.description,
  uh.goal,
  uh.start_date,
  uh.target_days,
  uh.status,
  uh.public_template_id,
  uh.created_at,
  uh.updated_at
FROM user_habits uh
JOIN habits h ON h.habit_id = uh.habit_id
WHERE uh.status = 'active';

-- View: catalog-like join for UI summaries
CREATE OR REPLACE VIEW v_user_habits_summary AS
SELECT
  uh.user_habit_id,
  u.username,
  h.title AS habit_title,
  uh.goal,
  uh.start_date,
  uh.target_days,
  uh.status,
  uh.public_template_id,
  uh.created_at
FROM user_habits uh
JOIN users u  ON u.user_id  = uh.user_id
JOIN habits h ON h.habit_id = uh.habit_id
ORDER BY uh.created_at DESC;
