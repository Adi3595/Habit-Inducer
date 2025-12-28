-- Helpful indexes for lookup and filtering
CREATE INDEX idx_uh_user           ON user_habits(user_id);
CREATE INDEX idx_uh_status         ON user_habits(status);
CREATE INDEX idx_uh_start_date     ON user_habits(start_date);
CREATE INDEX idx_uh_template       ON user_habits(public_template_id);

-- Optional uniqueness to avoid duplicate instances for same start
-- Comment out if multiple parallel instances are required.
CREATE UNIQUE INDEX uq_uh_user_habit_start
  ON user_habits(user_id, habit_id, start_date);
