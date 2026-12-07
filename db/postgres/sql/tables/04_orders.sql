-- Таблица заказов
CREATE TABLE orders (
    id              SERIAL PRIMARY KEY,
    customer_id     INTEGER REFERENCES customers (id) ON DELETE SET NULL,
    employee_id     INTEGER NOT NULL REFERENCES employees (id) ON DELETE RESTRICT,
    order_datetime  TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    total_amount    NUMERIC(10, 2) NOT NULL DEFAULT 0,
    CONSTRAINT chk_orders_total_amount CHECK (total_amount >= 0)
);

CREATE INDEX idx_orders_customer_id ON orders (customer_id);
CREATE INDEX idx_orders_employee_id ON orders (employee_id);
CREATE INDEX idx_orders_order_datetime ON orders (order_datetime);

COMMENT ON TABLE orders IS 'Заказы клиентов';

INSERT INTO orders (customer_id, employee_id, order_datetime, total_amount) VALUES
    (1,  1, '2024-10-01 09:15:00', 360.00),
    (2,  2, '2024-10-01 10:30:00', 270.00),
    (3,  1, '2024-10-01 11:45:00', 690.00),
    (NULL, 3, '2024-10-01 12:20:00', 150.00),
    (4,  4, '2024-10-02 08:50:00', 490.00),
    (5,  2, '2024-10-02 14:10:00', 700.00),
    (6,  5, '2024-10-03 16:25:00', 380.00),
    (7,  6, '2024-10-03 17:40:00', 340.00),
    (8,  1, '2024-10-04 09:05:00', 640.00),
    (9,  3, '2024-10-04 18:15:00', 910.00),
    (10, 7, '2024-10-05 11:00:00', 260.00),
    (1,  8, '2024-10-05 15:30:00', 560.00),
    (NULL, 2, '2024-10-06 13:45:00', 390.00),
    (3,  1, '2024-10-07 10:20:00', 400.00),
    (5,  4, '2024-10-08 12:55:00', 620.00);
