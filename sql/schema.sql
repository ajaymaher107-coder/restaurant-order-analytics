CREATE DATABASE IF NOT EXISTS restaurant_db;
USE restaurant_db;

-- 1. Category Master Table
CREATE TABLE category (
    cat_id INT AUTO_INCREMENT PRIMARY KEY,
    cname VARCHAR(50) NOT NULL UNIQUE
);

-- 2. Sub-Category Master Table
CREATE TABLE sub_category (
    scid INT AUTO_INCREMENT PRIMARY KEY,
    cat_id INT NOT NULL,
    name VARCHAR(50) NOT NULL,
    FOREIGN KEY (cat_id) REFERENCES category(cat_id) ON DELETE CASCADE
);

-- 3. Menu Master Table
CREATE TABLE menu (
    mid INT AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(100) NOT NULL,
    scid INT NOT NULL,
    price DECIMAL(10, 2) NOT NULL,
    is_available BOOLEAN DEFAULT TRUE,
    FOREIGN KEY (scid) REFERENCES sub_category(scid) ON DELETE CASCADE
);

-- 4. Customer Table
CREATE TABLE customer (
    cid INT AUTO_INCREMENT PRIMARY KEY,
    cname VARCHAR(100) NOT NULL,
    ph VARCHAR(15) NOT NULL UNIQUE,
    email VARCHAR(100)
);

-- 5. Orders Table 
CREATE TABLE orders (
    order_id INT AUTO_INCREMENT PRIMARY KEY,
    order_dt DATETIME DEFAULT CURRENT_TIMESTAMP,
    cid INT NOT NULL,
    amt DECIMAL(10, 2) DEFAULT 0.00,
    payment_method VARCHAR(30) DEFAULT 'UPI',
    order_status VARCHAR(30) DEFAULT 'Completed',
    FOREIGN KEY (cid) REFERENCES customer(cid) ON DELETE CASCADE
);

-- 6. Order_Item Table
CREATE TABLE order_item (
    oid INT AUTO_INCREMENT PRIMARY KEY,
    mid INT NOT NULL,
    qty INT NOT NULL CHECK (qty > 0),
    order_id INT NOT NULL,
    FOREIGN KEY (mid) REFERENCES menu(mid),
    FOREIGN KEY (order_id) REFERENCES orders(order_id) ON DELETE CASCADE
);