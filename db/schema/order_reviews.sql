-- review_id alone repeats (one review can cover several orders); (review_id, order_id) is unique.
CREATE TABLE order_reviews (
  review_id               CHAR(32)     NOT NULL,
  order_id                CHAR(32)     NOT NULL,
  review_score            TINYINT      NOT NULL,
  review_comment_title    VARCHAR(255) NULL,
  review_comment_message  TEXT         NULL,
  review_creation_date    DATETIME     NOT NULL,
  review_answer_timestamp DATETIME     NOT NULL,
  PRIMARY KEY (review_id, order_id),
  KEY idx_reviews_order (order_id)
);
