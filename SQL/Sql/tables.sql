-- Users: identity only (hash passwords in production)
CREATE TABLE IF NOT EXISTS users (
  user_id     INT PRIMARY KEY AUTO_INCREMENT,
  username    VARCHAR(50) NOT NULL,
  password    VARCHAR(255) NOT NULL,
  created_at  DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at  DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  CONSTRAINT uq_users_username UNIQUE (username)
) ENGINE=InnoDB;

-- Habits catalog
CREATE TABLE IF NOT EXISTS habits (
  habit_id     INT PRIMARY KEY AUTO_INCREMENT,
  title        VARCHAR(100) NOT NULL,
  description  TEXT NULL,
  created_at   DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at   DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
) ENGINE=InnoDB;

-- User-habit lifecycle 
CREATE TABLE IF NOT EXISTS user_habits (
  user_habit_id      INT PRIMARY KEY AUTO_INCREMENT,
  user_id            INT NOT NULL,
  habit_id           INT NOT NULL,
  goal               VARCHAR(255) NULL,
  start_date         DATE NULL,
  target_days        INT NULL,
  status             ENUM('active','completed','dropped') NOT NULL DEFAULT 'active',
  public_template_id INT NULL,
  created_at         DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at         DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  CONSTRAINT fk_uh_user   FOREIGN KEY (user_id)  REFERENCES users(user_id)   ON DELETE CASCADE ON UPDATE CASCADE,
  CONSTRAINT fk_uh_habit  FOREIGN KEY (habit_id) REFERENCES habits(habit_id) ON DELETE RESTRICT ON UPDATE CASCADE
) ENGINE=InnoDB;
