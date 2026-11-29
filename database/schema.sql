CREATE DATABASE IF NOT EXISTS ewaste_db
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;

USE ewaste_db;

CREATE TABLE IF NOT EXISTS user (
  id INT NOT NULL AUTO_INCREMENT,
  name VARCHAR(100) NOT NULL,
  email VARCHAR(254) NOT NULL,
  password_hash VARCHAR(255) NOT NULL,
  role VARCHAR(20) NOT NULL DEFAULT 'user',
  created_at DATETIME NOT NULL,
  PRIMARY KEY (id),
  UNIQUE KEY uq_user_email (email),
  CONSTRAINT chk_user_role CHECK (role IN ('user', 'admin', 'collector'))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS collection_requests (
  id INT NOT NULL AUTO_INCREMENT,
  request_code VARCHAR(20) NULL,
  user_id INT NOT NULL,
  assigned_to_id INT NULL,
  category VARCHAR(40) NOT NULL,
  quantity_kg DECIMAL(8,2) NOT NULL,
  pickup_address VARCHAR(500) NOT NULL,
  notes VARCHAR(1000) NOT NULL DEFAULT '',
  status VARCHAR(20) NOT NULL DEFAULT 'submitted',
  created_at DATETIME NOT NULL,
  updated_at DATETIME NOT NULL,
  PRIMARY KEY (id),
  UNIQUE KEY uq_collection_request_code (request_code),
  KEY ix_collection_requests_user_id (user_id),
  KEY ix_collection_requests_status (status),
  KEY ix_collection_requests_assigned_to_id (assigned_to_id),
  CONSTRAINT fk_collection_requests_user
    FOREIGN KEY (user_id) REFERENCES user (id) ON DELETE CASCADE,
  CONSTRAINT fk_collection_requests_assigned_to_user
    FOREIGN KEY (assigned_to_id) REFERENCES user (id) ON DELETE SET NULL,
  CONSTRAINT chk_collection_request_quantity CHECK (quantity_kg > 0),
  CONSTRAINT chk_collection_request_status
    CHECK (status IN (
      'submitted', 'accepted', 'assigned', 'pickup_scheduled', 'collected',
      'sent_for_recycling', 'recycling_completed', 'rejected'
    ))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS request_status_history (
  id INT NOT NULL AUTO_INCREMENT,
  request_id INT NOT NULL,
  previous_status VARCHAR(20) NULL,
  status VARCHAR(20) NOT NULL,
  changed_by_user_id INT NULL,
  note VARCHAR(500) NULL,
  changed_at DATETIME NOT NULL,
  PRIMARY KEY (id),
  KEY ix_request_status_history_request_id (request_id),
  KEY ix_request_status_history_changed_by_user_id (changed_by_user_id),
  CONSTRAINT fk_request_status_history_request
    FOREIGN KEY (request_id) REFERENCES collection_requests (id) ON DELETE CASCADE,
  CONSTRAINT fk_request_status_history_changed_by_user
    FOREIGN KEY (changed_by_user_id) REFERENCES user (id) ON DELETE SET NULL,
  CONSTRAINT chk_request_status_history_status
    CHECK (status IN (
      'submitted', 'accepted', 'assigned', 'pickup_scheduled', 'collected',
      'sent_for_recycling', 'recycling_completed', 'rejected'
    ))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
