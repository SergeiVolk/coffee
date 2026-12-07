-- =============================================================================
-- 20 аналитических запросов для БД «Кофейня»
-- =============================================================================

-- -----------------------------------------------------------------------------
-- ПРОСТЫЕ ЗАПРОСЫ (1–5): фильтрация, сортировка, даты
-- -----------------------------------------------------------------------------

-- 1. Все баристы, отсортированные по дате найма
SELECT id, first_name, last_name, hire_date, hourly_rate
FROM employees
WHERE position ILIKE '%бариста%'
ORDER BY hire_date;

-- 2. Клиенты с более чем 100 бонусными баллами
SELECT name, phone, bonus_points
FROM customers
WHERE bonus_points > 100
ORDER BY bonus_points DESC;

-- 3. Напитки дороже 180 рублей
SELECT item_name, category, price
FROM menu
WHERE category = 'Напитки' AND price > 180
ORDER BY price DESC;

-- 4. Заказы за октябрь 2024 года
SELECT id, customer_id, employee_id, order_datetime, total_amount
FROM orders
WHERE order_datetime >= '2024-10-01'
  AND order_datetime < '2024-11-01'
ORDER BY order_datetime;

-- 5. Сотрудники, принятые в 2023 году
SELECT first_name, last_name, position, hire_date
FROM employees
WHERE EXTRACT(YEAR FROM hire_date) = 2023
ORDER BY hire_date;

-- -----------------------------------------------------------------------------
-- ЗАПРОСЫ СРЕДНЕЙ СЛОЖНОСТИ (6–15): GROUP BY, JOIN, подзапросы
-- -----------------------------------------------------------------------------

-- 6. Количество позиций в каждой категории меню
SELECT category, COUNT(*) AS item_count
FROM menu
GROUP BY category
ORDER BY item_count DESC;

-- 7. Средняя цена по категориям (только категории с 3+ позициями)
SELECT category, ROUND(AVG(price), 2) AS avg_price
FROM menu
GROUP BY category
HAVING COUNT(*) >= 3;

-- 8. Сумма продаж по каждому сотруднику
SELECT e.id,
       e.first_name || ' ' || e.last_name AS employee_name,
       COUNT(o.id) AS order_count,
       COALESCE(SUM(o.total_amount), 0) AS total_sales
FROM employees e
LEFT JOIN orders o ON o.employee_id = e.id
GROUP BY e.id, e.first_name, e.last_name
ORDER BY total_sales DESC;

-- 9. Клиенты и их заказы (LEFT JOIN — включая клиентов без заказов)
SELECT c.name,
       c.phone,
       o.id AS order_id,
       o.order_datetime,
       o.total_amount
FROM customers c
LEFT JOIN orders o ON o.customer_id = c.id
ORDER BY c.name, o.order_datetime;

-- 10. Популярность позиций меню (количество проданных единиц)
SELECT m.item_name,
       m.category,
       SUM(oi.quantity) AS units_sold
FROM menu m
INNER JOIN order_items oi ON oi.menu_item_id = m.id
GROUP BY m.id, m.item_name, m.category
ORDER BY units_sold DESC;

-- 11. Заказы с именем клиента и бариста
SELECT o.id AS order_id,
       o.order_datetime,
       c.name AS customer_name,
       e.first_name || ' ' || e.last_name AS employee_name,
       o.total_amount
FROM orders o
LEFT JOIN customers c ON c.id = o.customer_id
INNER JOIN employees e ON e.id = o.employee_id
ORDER BY o.order_datetime;

-- 12. Клиенты, сделавшие более одного заказа
SELECT c.name, COUNT(o.id) AS order_count
FROM customers c
INNER JOIN orders o ON o.customer_id = c.id
GROUP BY c.id, c.name
HAVING COUNT(o.id) > 1
ORDER BY order_count DESC;

-- 13. Позиции меню, ни разу не заказанные
SELECT m.item_name, m.category, m.price
FROM menu m
WHERE m.id NOT IN (
    SELECT DISTINCT menu_item_id FROM order_items
);

-- 14. Сотрудники со ставкой выше средней по всем сотрудникам
SELECT first_name, last_name, position, hourly_rate
FROM employees
WHERE hourly_rate > (SELECT AVG(hourly_rate) FROM employees)
ORDER BY hourly_rate DESC;

-- 15. Дневная выручка за период заказов
SELECT DATE(order_datetime) AS order_date,
       COUNT(*) AS orders_count,
       SUM(total_amount) AS daily_revenue
FROM orders
GROUP BY DATE(order_datetime)
ORDER BY order_date;

-- -----------------------------------------------------------------------------
-- СЛОЖНЫЕ ЗАПРОСЫ (16–20): оконные функции, CTE, аналитика
-- -----------------------------------------------------------------------------

-- 16. Рейтинг сотрудников по выручке (ROW_NUMBER)
SELECT employee_name,
       total_sales,
       ROW_NUMBER() OVER (ORDER BY total_sales DESC) AS sales_rank
FROM (
    SELECT e.first_name || ' ' || e.last_name AS employee_name,
           COALESCE(SUM(o.total_amount), 0) AS total_sales
    FROM employees e
    LEFT JOIN orders o ON o.employee_id = e.id
    GROUP BY e.id, e.first_name, e.last_name
) AS employee_sales;

-- 17. Накопительная выручка по дням (SUM OVER)
SELECT order_date,
       daily_revenue,
       SUM(daily_revenue) OVER (ORDER BY order_date) AS cumulative_revenue
FROM (
    SELECT DATE(order_datetime) AS order_date,
           SUM(total_amount) AS daily_revenue
    FROM orders
    GROUP BY DATE(order_datetime)
) AS daily;

-- 18. Топ-3 популярных товара (CTE + ранжирование)
WITH item_sales AS (
    SELECT m.item_name,
           SUM(oi.quantity) AS units_sold,
           SUM(oi.quantity * oi.unit_price) AS revenue
    FROM order_items oi
    INNER JOIN menu m ON m.id = oi.menu_item_id
    GROUP BY m.id, m.item_name
),
ranked AS (
    SELECT item_name,
           units_sold,
           revenue,
           RANK() OVER (ORDER BY units_sold DESC) AS popularity_rank
    FROM item_sales
)
SELECT item_name, units_sold, revenue, popularity_rank
FROM ranked
WHERE popularity_rank <= 3;

-- 19. Средний чек по клиентам (только клиенты с заказами)
WITH customer_stats AS (
    SELECT c.id,
           c.name,
           COUNT(o.id) AS order_count,
           AVG(o.total_amount) AS avg_check,
           SUM(o.total_amount) AS total_spent
    FROM customers c
    INNER JOIN orders o ON o.customer_id = c.id
    GROUP BY c.id, c.name
)
SELECT name,
       order_count,
       ROUND(avg_check::numeric, 2) AS avg_check,
       total_spent
FROM customer_stats
ORDER BY avg_check DESC;

-- 20. Самые активные клиенты и доля их трат от общей выручки
WITH client_revenue AS (
    SELECT c.id,
           c.name,
           SUM(o.total_amount) AS client_total
    FROM customers c
    INNER JOIN orders o ON o.customer_id = c.id
    GROUP BY c.id, c.name
),
grand_total AS (
    SELECT SUM(total_amount) AS shop_total FROM orders
)
SELECT cr.name,
       cr.client_total,
       ROUND(100.0 * cr.client_total / gt.shop_total, 2) AS revenue_share_pct
FROM client_revenue cr
CROSS JOIN grand_total gt
ORDER BY cr.client_total DESC
LIMIT 5;
