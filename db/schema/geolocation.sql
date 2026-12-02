-- Many points per zip prefix and exact duplicate rows exist: no key, no dedup.
CREATE TABLE geolocation (
  geolocation_zip_code_prefix CHAR(5)     NOT NULL,
  geolocation_lat             DOUBLE      NOT NULL,
  geolocation_lng             DOUBLE      NOT NULL,
  geolocation_city            VARCHAR(64) NOT NULL,
  geolocation_state           CHAR(2)     NOT NULL,
  KEY idx_geo_zip (geolocation_zip_code_prefix)
);
