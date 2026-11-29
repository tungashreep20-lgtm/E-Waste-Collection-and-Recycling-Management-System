ALTER TABLE user
  DROP CHECK chk_user_role,
  ADD CONSTRAINT chk_user_role
    CHECK (role IN ('user', 'admin', 'collector'));

ALTER TABLE collection_requests
  DROP CHECK chk_collection_request_status;

UPDATE collection_requests
SET status = CASE status
  WHEN 'pending' THEN 'submitted'
  WHEN 'approved' THEN 'accepted'
  WHEN 'recycling' THEN 'sent_for_recycling'
  WHEN 'completed' THEN 'recycling_completed'
  ELSE status
END;

ALTER TABLE collection_requests
  MODIFY COLUMN status VARCHAR(20) NOT NULL DEFAULT 'submitted',
  ADD COLUMN assigned_to_id INT NULL,
  ADD KEY ix_collection_requests_assigned_to_id (assigned_to_id),
  ADD CONSTRAINT fk_collection_requests_assigned_to_user
    FOREIGN KEY (assigned_to_id) REFERENCES user (id) ON DELETE SET NULL,
  ADD CONSTRAINT chk_collection_request_status
    CHECK (status IN (
      'submitted', 'accepted', 'assigned', 'pickup_scheduled', 'collected',
      'sent_for_recycling', 'recycling_completed', 'rejected'
    ));

CREATE TABLE request_status_history (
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

INSERT INTO request_status_history
  (request_id, previous_status, status, changed_by_user_id, note, changed_at)
SELECT id, NULL, status, NULL, 'Current status recorded during workflow migration', CURRENT_TIMESTAMP
FROM collection_requests;
