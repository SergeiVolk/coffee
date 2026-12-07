-- Таблица меню (напитки и десерты)
CREATE TABLE menu (
    id          SERIAL PRIMARY KEY,
    item_name   VARCHAR(100) NOT NULL,
    category    VARCHAR(50)  NOT NULL,
    price       NUMERIC(8, 2) NOT NULL,
    CONSTRAINT chk_menu_price CHECK (price > 0),
    CONSTRAINT uq_menu_item_name UNIQUE (item_name)
);

COMMENT ON TABLE menu IS 'Позиции меню кофейни';

INSERT INTO menu (item_name, category, price) VALUES
    ('Эспрессо',              'Напитки',  120.00),
    ('Капучино',              'Напитки',  180.00),
    ('Латте',                 'Напитки',  200.00),
    ('Американо',             'Напитки',  150.00),
    ('Раф кофе',              'Напитки',  220.00),
    ('Горячий шоколад',       'Напитки',  190.00),
    ('Чизкейк',               'Десерты',  250.00),
    ('Круассан',              'Десерты',  140.00),
    ('Маффин шоколадный',     'Десерты',  160.00),
    ('Печенье овсяное',       'Десерты',  90.00),
    ('Сэндвич с индейкой',    'Закуски',  280.00),
    ('Салат Цезарь',          'Закуски',  320.00);
