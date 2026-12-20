-- Raw tables mirror the four supplied Excel workbooks.
-- Run this in a fresh PostgreSQL database before import_analysis.psql.
CREATE TABLE IF NOT EXISTS customers (
    id BIGINT PRIMARY KEY,
    name TEXT,
    address TEXT
);
CREATE TABLE IF NOT EXISTS delivery_men (
    id BIGINT PRIMARY KEY,
    name TEXT,
    working_area TEXT,
    joining_date DATE
);
CREATE TABLE IF NOT EXISTS orders (
    order_id BIGINT PRIMARY KEY,
    order_status TEXT NOT NULL,
    customer_id BIGINT,
    delivery_man_id BIGINT,
    pickup_city TEXT,
    delivery_city TEXT,
    order_pickup_date TIMESTAMP,
    order_delivery_date TIMESTAMP
);
CREATE TABLE IF NOT EXISTS order_logs (
    id BIGINT PRIMARY KEY,
    order_id BIGINT,
    current_status TEXT,
    description TEXT,
    city TEXT,
    log_creation_time TIMESTAMP,
    log_update_time TIMESTAMP
);
CREATE INDEX IF NOT EXISTS idx_orders_delivery_date ON orders(order_delivery_date);
CREATE INDEX IF NOT EXISTS idx_orders_customer ON orders(customer_id);
CREATE INDEX IF NOT EXISTS idx_orders_rider ON orders(delivery_man_id);
CREATE INDEX IF NOT EXISTS idx_logs_order ON order_logs(order_id);
