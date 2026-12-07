-- Триггеры базы данных «Кофейня»

-- ---------------------------------------------------------------------------
-- 1. Пересчёт total_amount в orders при изменении order_items
-- ---------------------------------------------------------------------------
CREATE OR REPLACE FUNCTION fn_recalculate_order_total()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
DECLARE
    v_order_id INTEGER;
BEGIN
    IF TG_OP = 'DELETE' THEN
        v_order_id := OLD.order_id;
    ELSE
        v_order_id := NEW.order_id;
    END IF;

    UPDATE orders
    SET total_amount = COALESCE((
        SELECT SUM(quantity * unit_price)
        FROM order_items
        WHERE order_id = v_order_id
    ), 0)
    WHERE id = v_order_id;

    IF TG_OP = 'DELETE' THEN
        RETURN OLD;
    END IF;
    RETURN NEW;
END;
$$;

DROP TRIGGER IF EXISTS trg_recalculate_order_total ON order_items;

CREATE TRIGGER trg_recalculate_order_total
    AFTER INSERT OR UPDATE OR DELETE ON order_items
    FOR EACH ROW
    EXECUTE PROCEDURE fn_recalculate_order_total();


-- ---------------------------------------------------------------------------
-- 2. Начисление бонусных баллов (5% от суммы заказа) при изменении total_amount
-- ---------------------------------------------------------------------------
CREATE OR REPLACE FUNCTION fn_award_bonus_points()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
DECLARE
    v_bonus_delta INTEGER;
BEGIN
    IF NEW.customer_id IS NULL THEN
        RETURN NEW;
    END IF;

    IF NEW.total_amount IS NOT DISTINCT FROM OLD.total_amount THEN
        RETURN NEW;
    END IF;

    v_bonus_delta := FLOOR((NEW.total_amount - OLD.total_amount) * 0.05);

    IF v_bonus_delta > 0 THEN
        UPDATE customers
        SET bonus_points = bonus_points + v_bonus_delta
        WHERE id = NEW.customer_id;
    END IF;

    RETURN NEW;
END;
$$;

DROP TRIGGER IF EXISTS trg_award_bonus_points ON orders;

CREATE TRIGGER trg_award_bonus_points
    AFTER UPDATE OF total_amount ON orders
    FOR EACH ROW
    WHEN (NEW.total_amount > OLD.total_amount)
    EXECUTE PROCEDURE fn_award_bonus_points();


-- ---------------------------------------------------------------------------
-- 3. Проверка корректности цены при добавлении позиции в заказ
-- ---------------------------------------------------------------------------
CREATE OR REPLACE FUNCTION fn_validate_order_item_price()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
BEGIN
    IF NEW.unit_price < 0 THEN
        RAISE EXCEPTION 'Цена позиции не может быть отрицательной: %', NEW.unit_price;
    END IF;

    IF NEW.unit_price = 0 THEN
        RAISE WARNING 'Цена позиции равна нулю для menu_item_id=%', NEW.menu_item_id;
    END IF;

    RETURN NEW;
END;
$$;

DROP TRIGGER IF EXISTS trg_validate_order_item_price ON order_items;

CREATE TRIGGER trg_validate_order_item_price
    BEFORE INSERT OR UPDATE OF unit_price ON order_items
    FOR EACH ROW
    EXECUTE PROCEDURE fn_validate_order_item_price();
