-- Beds2Bytes v2 schema (MariaDB 10.11+).
-- Import into an empty database:  mariadb -u <user> -p <dbname> < schema.sql
-- Creates tables only; it never drops anything, so it fails if the tables already exist.

SET NAMES utf8mb4;

-- Users are identified by their SSO username (REMOTE_USER). A row is created on the
-- first API request. Roles are not stored: staff are listed in api/admins.php.
CREATE TABLE users (
  id         INT UNSIGNED NOT NULL AUTO_INCREMENT,
  username   VARCHAR(64)  NOT NULL,
  created_at DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  UNIQUE KEY uq_users_username (username)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Patient cases. base_values holds the starting vital signs:
-- hr, spo2, nibp_high, nibp_low, gluc, bt
CREATE TABLE cases (
  id              INT UNSIGNED NOT NULL AUTO_INCREMENT,
  user_id         INT UNSIGNED NOT NULL,
  case_name       VARCHAR(255) NOT NULL,
  patient_name    VARCHAR(255) NOT NULL,
  patient_id      VARCHAR(64)  NOT NULL,
  base_values     JSON         NOT NULL,
  base_problem    TEXT         NOT NULL,
  learning_goals  TEXT         NOT NULL,
  start_point     TEXT         NOT NULL,
  ai_summary      TEXT         NOT NULL,
  medication_list TEXT         NOT NULL,
  lab_samples     TEXT         NOT NULL,
  created_at      DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at      DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  CONSTRAINT fk_cases_user FOREIGN KEY (user_id) REFERENCES users (id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- A simulation runs a case. A case in use can't be deleted (RESTRICT).
-- run:          increased by "Start new run"; clients reload the full state when it changes.
-- sync_version: per-simulation counter; every change in sim_state gets the next value,
--               so a poll can ask for "everything after version N".
CREATE TABLE simulations (
  id           INT UNSIGNED NOT NULL AUTO_INCREMENT,
  user_id      INT UNSIGNED NOT NULL,
  case_id      INT UNSIGNED NOT NULL,
  name         VARCHAR(255) NOT NULL,
  passphrase   VARCHAR(255) NOT NULL DEFAULT 'beds2bytes',
  state        BOOLEAN      NOT NULL DEFAULT TRUE,
  run          INT UNSIGNED NOT NULL DEFAULT 1,
  sync_version BIGINT UNSIGNED NOT NULL DEFAULT 0,
  created_at   DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at   DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  KEY ix_simulations_state (state),
  CONSTRAINT fk_simulations_user FOREIGN KEY (user_id) REFERENCES users (id),
  CONSTRAINT fk_simulations_case FOREIGN KEY (case_id) REFERENCES cases (id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Students who joined a simulation with its passphrase. Staff don't need a row.
CREATE TABLE simulation_participants (
  id            INT UNSIGNED NOT NULL AUTO_INCREMENT,
  simulation_id INT UNSIGNED NOT NULL,
  user_id       INT UNSIGNED NOT NULL,
  created_at    DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at    DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  UNIQUE KEY uq_participants (simulation_id, user_id),
  CONSTRAINT fk_participants_sim  FOREIGN KEY (simulation_id) REFERENCES simulations (id) ON DELETE CASCADE,
  CONSTRAINT fk_participants_user FOREIGN KEY (user_id)       REFERENCES users (id)       ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Live state of the current run: one row per vital sign or journal.
-- state_key: hr-value, spo2-value, nibp-value-high, nibp-value-low, glucose-value,
--            temp-value, journal:nurse_notes, journal:phys_notes, journal:ergo_notes
-- value is NULL for a journal row that only holds a lock so far.
-- lock_user_id / lock_until: journal edit lock, renewed by the editor's polls, expires after 15 s.
-- Cleared by "Start new run".
CREATE TABLE sim_state (
  id            INT UNSIGNED NOT NULL AUTO_INCREMENT,
  simulation_id INT UNSIGNED NOT NULL,
  state_key     VARCHAR(64)  NOT NULL,
  value         MEDIUMTEXT   NULL,
  version       BIGINT UNSIGNED NOT NULL,
  updated_by    INT UNSIGNED NULL,
  lock_user_id  INT UNSIGNED NULL,
  lock_until    DATETIME     NULL,
  created_at    DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at    DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  UNIQUE KEY uq_sim_state_key (simulation_id, state_key),
  KEY ix_sim_state_version (simulation_id, version),
  CONSTRAINT fk_sim_state_sim  FOREIGN KEY (simulation_id) REFERENCES simulations (id) ON DELETE CASCADE,
  CONSTRAINT fk_sim_state_by   FOREIGN KEY (updated_by)    REFERENCES users (id)       ON DELETE SET NULL,
  CONSTRAINT fk_sim_state_lock FOREIGN KEY (lock_user_id)  REFERENCES users (id)       ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
