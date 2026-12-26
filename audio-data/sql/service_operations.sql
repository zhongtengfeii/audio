CREATE TABLE IF NOT EXISTS service_operations (
 user_id BIGINT NOT NULL, kind VARCHAR(16) NOT NULL, operation_key VARCHAR(100) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
 payload_digest CHAR(64) NOT NULL, response JSON, created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
 PRIMARY KEY(user_id,kind,operation_key)
) ENGINE=InnoDB;
