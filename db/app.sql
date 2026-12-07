-- Application layer, applied after db/schema.sql.
--
-- Views for the dashboards, readable messages for the database rules, and the
-- privileges of the cafe_app role used by the Appsmith application.
-- Applied after db/operations.sql, whose log tables the application reads.
-- The cafe_app role itself is created by the load (see load.py), because its
-- password comes from the environment.

DROP TABLE IF EXISTS constraint_messages;
DROP SEQUENCE IF EXISTS app_insert_counter;

-- Messages shown to users when the database refuses a write -------------------

CREATE TABLE constraint_messages (
    constraint_name  TEXT PRIMARY KEY,
    message          TEXT NOT NULL
);

INSERT INTO constraint_messages (constraint_name, message) VALUES
    ('sales_item_known', 'Cet article ne figure pas au menu.'),
    ('sales_price_matches_menu', 'Le prix unitaire ne correspond pas au prix de l''article dans le menu.'),
    ('sales_total_matches', 'Le montant doit être égal à la quantité multipliée par le prix unitaire.'),
    ('sales_quantity_positive', 'La quantité doit être supérieure à zéro.'),
    ('sales_payment_method_known', 'Ce moyen de paiement n''est pas accepté.'),
    ('sales_location_known', 'Ce lieu de vente n''est pas connu.'),
    ('sales_source_transaction_id_key', 'Cette transaction source a déjà été reprise.'),
    ('sales_date_in_demo_period', 'La date doit être comprise en 2023, la période couverte par les données de la démonstration.'),
    ('sales_insert_limit', 'Le nombre d''ajouts de ventes autorisés par jour sur cette démonstration est atteint. Les données sont réinitialisées chaque nuit.');

COMMENT ON TABLE constraint_messages IS 'Readable message for each database rule, shown by the application.';

-- Period of the demonstration data --------------------------------------------

-- The source data covers 2023; keeping new and modified sales in that year
-- keeps the dashboards readable.
ALTER TABLE sales ADD CONSTRAINT sales_date_in_demo_period
    CHECK (transaction_date BETWEEN DATE '2023-01-01' AND DATE '2023-12-31');

-- Limit on sales added through the application -------------------------------

-- Counts insert attempts by the application role since the last load. The
-- load runs every night on the hosted demo, which resets the counter.
CREATE SEQUENCE app_insert_counter;

CREATE OR REPLACE FUNCTION limit_app_inserts() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
    IF current_user = 'cafe_app' AND nextval('app_insert_counter') > 500 THEN
        -- Worded like a constraint violation so the application shows the
        -- message stored in constraint_messages.
        RAISE EXCEPTION 'new row for relation "sales" violates constraint "sales_insert_limit"'
            USING ERRCODE = 'check_violation';
    END IF;
    RETURN NEW;
END;
$$;

CREATE TRIGGER sales_insert_limit
    BEFORE INSERT ON sales
    FOR EACH ROW EXECUTE FUNCTION limit_app_inserts();

COMMENT ON SEQUENCE app_insert_counter IS 'Insert attempts by the application role since the last load.';
COMMENT ON FUNCTION limit_app_inserts() IS 'Refuses inserts by the application role beyond 500 per load.';

-- Dashboard views --------------------------------------------------------------

CREATE VIEW sales_kpis AS
SELECT
    count(*)                                 AS sales_count,
    coalesce(sum(total_amount), 0)           AS revenue,
    coalesce(sum(quantity), 0)               AS quantity,
    round(avg(total_amount), 2)              AS average_basket,
    min(transaction_date)                    AS first_date,
    max(transaction_date)                    AS last_date
FROM sales;

CREATE VIEW sales_by_month AS
SELECT
    date_trunc('month', transaction_date)::date AS month,
    count(*)                                    AS sales_count,
    sum(total_amount)                           AS revenue,
    sum(quantity)                               AS quantity
FROM sales
GROUP BY 1;

CREATE VIEW sales_by_item AS
SELECT
    item,
    count(*)           AS sales_count,
    sum(total_amount)  AS revenue,
    sum(quantity)      AS quantity
FROM sales
GROUP BY item;

CREATE VIEW sales_by_payment_method AS
SELECT
    coalesce(payment_method, 'Non renseigné')  AS payment_method,
    count(*)                                   AS sales_count,
    sum(total_amount)                          AS revenue
FROM sales
GROUP BY 1;

CREATE VIEW sales_by_location AS
SELECT
    coalesce(location, 'Non renseigné')  AS location,
    count(*)                             AS sales_count,
    sum(total_amount)                    AS revenue
FROM sales
GROUP BY 1;

COMMENT ON VIEW sales_kpis IS 'Headline indicators over all sales.';
COMMENT ON VIEW sales_by_month IS 'Sales, revenue and quantities per month.';
COMMENT ON VIEW sales_by_item IS 'Sales, revenue and quantities per menu item.';
COMMENT ON VIEW sales_by_payment_method IS 'Sales and revenue per payment method.';
COMMENT ON VIEW sales_by_location IS 'Sales and revenue per location.';

-- Privileges of the application role --------------------------------------------

-- Read access to reference data, messages and dashboards.
GRANT USAGE ON SCHEMA public TO cafe_app;
GRANT SELECT ON menu_items, payment_methods, locations, constraint_messages TO cafe_app;
GRANT SELECT ON sales_kpis, sales_by_month, sales_by_item,
    sales_by_payment_method, sales_by_location TO cafe_app;

-- Read access to the operations log (db/operations.sql).
GRANT SELECT ON backup_log TO cafe_app;

-- Sales can be read, added and modified, but not deleted. The identifiers
-- (sale_id, source_transaction_id) cannot be written by the application.
GRANT SELECT ON sales TO cafe_app;
GRANT USAGE ON SEQUENCE app_insert_counter TO cafe_app;
GRANT INSERT (item, quantity, unit_price, total_amount, payment_method, location, transaction_date)
    ON sales TO cafe_app;
GRANT UPDATE (item, quantity, unit_price, total_amount, payment_method, location, transaction_date)
    ON sales TO cafe_app;
