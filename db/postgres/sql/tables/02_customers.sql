-- Таблица клиентов кофейни
CREATE TABLE customers (
    id                  SERIAL PRIMARY KEY,
    name                VARCHAR(100) NOT NULL,
    phone               VARCHAR(20)  NOT NULL,
    registration_date   DATE         NOT NULL DEFAULT CURRENT_DATE,
    bonus_points        INTEGER      NOT NULL DEFAULT 0,
    CONSTRAINT uq_customers_phone UNIQUE (phone),
    CONSTRAINT chk_customers_bonus_points CHECK (bonus_points >= 0),
    CONSTRAINT chk_customers_registration_date CHECK (registration_date <= CURRENT_DATE)
);

COMMENT ON TABLE customers IS 'Клиенты программы лояльности';

INSERT INTO customers (name, phone, registration_date, bonus_points) VALUES
    ('Алексей Смирнов',     '+7-900-111-22-33', '2023-01-15', 120),
    ('Борис Кузнецов',      '+7-900-222-33-44', '2023-03-20', 85),
    ('Виктория Орлова',     '+7-900-333-44-55', '2022-11-08', 210),
    ('Григорий Павлов',     '+7-900-444-55-66', '2024-01-05', 45),
    ('Дарья Медведева',     '+7-900-555-66-77', '2023-06-12', 150),
    ('Екатерина Белова',    '+7-900-666-77-88', '2022-08-30', 320),
    ('Жанна Романова',      '+7-900-777-88-99', '2024-05-18', 30),
    ('Илья Громов',         '+7-900-888-99-00', '2023-09-25', 95),
    ('Ксения Зайцева',      '+7-900-999-00-11', '2021-12-01', 480),
    ('Леонид Егоров',       '+7-900-000-11-22', '2024-08-10', 15);
