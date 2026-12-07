-- Детали заказа (позиции меню в заказе)
CREATE TABLE order_items (
    id              SERIAL PRIMARY KEY,
    order_id        INTEGER NOT NULL REFERENCES orders (id) ON DELETE CASCADE,
    menu_item_id    INTEGER NOT NULL REFERENCES menu (id) ON DELETE RESTRICT,
    quantity        INTEGER NOT NULL,
    unit_price      NUMERIC(8, 2) NOT NULL,
    CONSTRAINT chk_order_items_quantity CHECK (quantity > 0),
    CONSTRAINT chk_order_items_unit_price CHECK (unit_price >= 0),
    CONSTRAINT uq_order_items_order_menu UNIQUE (order_id, menu_item_id)
);

CREATE INDEX idx_order_items_order_id ON order_items (order_id);
CREATE INDEX idx_order_items_menu_item_id ON order_items (menu_item_id);

COMMENT ON TABLE order_items IS 'Позиции в составе заказа';

INSERT INTO order_items (order_id, menu_item_id, quantity, unit_price) VALUES
    (1,  2, 2, 180.00),
    (2,  1, 1, 120.00),
    (2,  4, 1, 150.00),
    (3,  5, 2, 220.00),
    (3,  7, 1, 250.00),
    (4,  4, 1, 150.00),
    (5,  3, 2, 200.00),
    (5,  10, 1, 90.00),
    (6,  11, 2, 280.00),
    (6,  8, 1, 140.00),
    (7,  6, 2, 190.00),
    (8,  9, 1, 160.00),
    (8,  2, 1, 180.00),
    (9,  12, 2, 320.00),
    (10, 5, 3, 220.00),
    (10, 7, 1, 250.00),
    (11, 8, 1, 140.00),
    (11, 1, 1, 120.00),
    (12, 3, 2, 200.00),
    (12, 9, 1, 160.00),
    (13, 4, 2, 150.00),
    (13, 10, 1, 90.00),
    (14, 2, 1, 180.00),
    (14, 5, 1, 220.00),
    (15, 11, 1, 280.00),
    (15, 3, 1, 200.00),
    (15, 8, 1, 140.00);
