-- Таблица сотрудников кофейни
DROP TABLE IF EXISTS order_items CASCADE;
DROP TABLE IF EXISTS orders CASCADE;
DROP TABLE IF EXISTS menu CASCADE;
DROP TABLE IF EXISTS customers CASCADE;
DROP TABLE IF EXISTS employees CASCADE;

CREATE TABLE employees (
    id              SERIAL PRIMARY KEY,
    first_name      VARCHAR(50)  NOT NULL,
    last_name       VARCHAR(50)  NOT NULL,
    position        VARCHAR(80)  NOT NULL,
    hire_date       DATE         NOT NULL,
    hourly_rate     NUMERIC(8, 2) NOT NULL,
    CONSTRAINT chk_employees_hourly_rate CHECK (hourly_rate > 0),
    CONSTRAINT chk_employees_hire_date CHECK (hire_date <= CURRENT_DATE)
);

COMMENT ON TABLE employees IS 'Сотрудники кофейни';

INSERT INTO employees (first_name, last_name, position, hire_date, hourly_rate) VALUES
    ('Анна',    'Иванова',   'Бариста',           '2022-03-15', 6.00),
    ('Дмитрий', 'Петров',    'Бариста',           '2021-11-01', 6.00),
    ('Елена',   'Сидорова',  'Старший бариста',   '2020-06-20', 8.00),
    ('Михаил',  'Козлов',    'Кассир',            '2023-01-10', 6.00),
    ('Ольга',   'Новикова',  'Менеджер смены',    '2019-09-05', 7.00),
    ('Сергей',  'Морозов',   'Бариста',           '2023-07-22', 6.00),
    ('Татьяна', 'Волкова',   'Пекарь',            '2022-12-01', 8.00),
    ('Игорь',   'Лебедев',   'Бариста',           '2024-02-14', 6.00),
    ('Мария',   'Соколова',  'Администратор',     '2018-04-18', 6.00),
    ('Артём',   'Фёдоров',   'Стажёр-бариста',    '2024-09-01', 5.00);
