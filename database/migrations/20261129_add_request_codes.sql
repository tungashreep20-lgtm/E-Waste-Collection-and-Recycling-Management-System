ALTER TABLE collection_requests
  ADD COLUMN request_code VARCHAR(20) NULL;

UPDATE collection_requests
SET request_code = CONCAT('RE', id + 1000)
WHERE request_code IS NULL;

ALTER TABLE collection_requests
  ADD UNIQUE KEY uq_collection_request_code (request_code);
