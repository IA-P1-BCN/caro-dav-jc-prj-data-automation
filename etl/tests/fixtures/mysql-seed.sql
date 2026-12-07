-- T05 synthetic source, independently authored to match results.json expectations.
-- Not Olist. Never execute against an existing or shared database.
INSERT INTO customers VALUES
 ('c1','person1','00001','fixture','SP'),
 ('c2','person1','00002','fixture','RJ'),
 ('c3','person2','00003','fixture','SP'),
 ('c4','person3','00004','fixture','MG');
INSERT INTO sellers VALUES ('s1','00001','fixture','SP'),('s2','00002','fixture','RJ');
INSERT INTO products (product_id,product_category_name) VALUES
 ('p1','livros'),('p2',NULL),('p3','nova');
INSERT INTO categoria_traduccion VALUES ('livros','books');
INSERT INTO orders (order_id,customer_id,order_status,order_purchase_timestamp,
 order_delivered_customer_date,order_estimated_delivery_date) VALUES
 ('o1','c1','delivered','2017-01-01 10:00:00','2017-01-04 10:00:00','2017-01-03 00:00:00'),
 ('o2','c2','delivered','2017-02-01 10:00:00',NULL,'2017-02-03 00:00:00'),
 ('o3','c3','delivered','2017-03-01 10:00:00','2017-02-28 10:00:00','2017-03-03 00:00:00'),
 ('canceled1','c4','canceled','2017-04-01 10:00:00',NULL,NULL),
 ('processing1','c4','processing','2017-04-01 10:00:00',NULL,NULL);
INSERT INTO order_items VALUES
 ('o1',1,'p1','s1','2017-01-02 00:00:00',10.00,1.00),
 ('o1',2,'p1','s1','2017-01-02 00:00:00',20.00,2.00),
 ('o2',1,'p2','s2','2017-02-02 00:00:00',5.00,0.00),
 ('o3',1,'p3','s2','2017-03-02 00:00:00',7.00,0.00),
 ('canceled1',1,'p1','s1','2017-04-02 00:00:00',100.00,0.00),
 ('processing1',1,'p1','s1','2017-04-02 00:00:00',200.00,0.00);
INSERT INTO order_payments VALUES
 ('o1',1,'credit_card',3,13.00),('o1',2,'voucher',1,20.00),
 ('o3',1,'not_defined',0,0.00),
 ('canceled1',1,'boleto',1,100.00),('processing1',1,'boleto',1,200.00);
