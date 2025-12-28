-- Keep updated_at fresh on manual updates (redundant with ON UPDATE but safe for bulk ops)
DELIMITER $$

CREATE TRIGGER trg_users_bu
BEFORE UPDATE ON users
FOR EACH ROW
BEGIN
  SET NEW.updated_at = CURRENT_TIMESTAMP;
END$$

CREATE TRIGGER trg_habits_bu
BEFORE UPDATE ON habits
FOR EACH ROW
BEGIN
  SET NEW.updated_at = CURRENT_TIMESTAMP;
END$$

CREATE TRIGGER trg_user_habits_bu
BEFORE UPDATE ON user_habits
FOR EACH ROW
BEGIN
  SET NEW.updated_at = CURRENT_TIMESTAMP;
END$$

DELIMITER ;
