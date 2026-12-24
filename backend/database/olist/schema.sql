-- The full Olist data: 9 e-commerce tables + 2 marketing-funnel tables.
-- load_olist.py runs this inside the "olist" database only. Safe to rerun:
-- it drops these 11 tables first, so a rerun starts clean.
-- Column names are exactly as Olist published them, including its own
-- misspellings product_name_lenght and product_description_lenght.

DROP TABLE IF EXISTS closed_deals, marketing_qualified_leads, geolocation,
    order_reviews, payments, order_items, orders, products, sellers,
    customers, category_translation CASCADE;

-- 1. Tables. PRIMARY KEY = the column(s) that identify one row.
--    REFERENCES = a link to another table; Postgres refuses rows that
--    point at something that does not exist.

CREATE TABLE category_translation (
    product_category_name         VARCHAR(50) PRIMARY KEY,
    product_category_name_english VARCHAR(50) NOT NULL
);

CREATE TABLE customers (
    customer_id              VARCHAR(32)  PRIMARY KEY,
    customer_unique_id       VARCHAR(32)  NOT NULL,
    customer_zip_code_prefix VARCHAR(5)   NOT NULL,
    customer_city            VARCHAR(100) NOT NULL,
    customer_state           CHAR(2)      NOT NULL
);

CREATE TABLE sellers (
    seller_id              VARCHAR(32)  PRIMARY KEY,
    seller_zip_code_prefix VARCHAR(5)   NOT NULL,
    seller_city            VARCHAR(100) NOT NULL,
    seller_state           CHAR(2)      NOT NULL
);

CREATE TABLE products (
    product_id                 VARCHAR(32) PRIMARY KEY,
    product_category_name      VARCHAR(50),
    product_name_lenght        INTEGER,
    product_description_lenght INTEGER,
    product_photos_qty         INTEGER,
    product_weight_g           INTEGER,
    product_length_cm          INTEGER,
    product_height_cm          INTEGER,
    product_width_cm           INTEGER
);

CREATE TABLE orders (
    order_id                      VARCHAR(32) PRIMARY KEY,
    customer_id                   VARCHAR(32) NOT NULL REFERENCES customers,
    order_status                  VARCHAR(20) NOT NULL,
    order_purchase_timestamp      TIMESTAMP   NOT NULL,
    order_approved_at             TIMESTAMP,
    order_delivered_carrier_date  TIMESTAMP,
    order_delivered_customer_date TIMESTAMP,
    order_estimated_delivery_date TIMESTAMP   NOT NULL
);

CREATE TABLE order_items (
    order_id            VARCHAR(32)   NOT NULL REFERENCES orders,
    order_item_id       INTEGER       NOT NULL,
    product_id          VARCHAR(32)   NOT NULL REFERENCES products,
    seller_id           VARCHAR(32)   NOT NULL REFERENCES sellers,
    shipping_limit_date TIMESTAMP     NOT NULL,
    price               NUMERIC(10,2) NOT NULL,
    freight_value       NUMERIC(10,2) NOT NULL,
    PRIMARY KEY (order_id, order_item_id)
);

CREATE TABLE payments (
    order_id             VARCHAR(32)   NOT NULL REFERENCES orders,
    payment_sequential   INTEGER       NOT NULL,
    payment_type         VARCHAR(20)   NOT NULL,
    payment_installments INTEGER       NOT NULL,
    payment_value        NUMERIC(10,2) NOT NULL,
    PRIMARY KEY (order_id, payment_sequential)
);

CREATE TABLE order_reviews (
    review_id               VARCHAR(32) NOT NULL,
    order_id                VARCHAR(32) NOT NULL REFERENCES orders,
    review_score            INTEGER     NOT NULL,
    review_comment_title    TEXT,
    review_comment_message  TEXT,
    review_creation_date    TIMESTAMP   NOT NULL,
    review_answer_timestamp TIMESTAMP   NOT NULL,
    PRIMARY KEY (review_id, order_id)
);

-- No primary key: the same zip prefix appears many times on purpose.
CREATE TABLE geolocation (
    geolocation_zip_code_prefix VARCHAR(5)       NOT NULL,
    geolocation_lat             DOUBLE PRECISION NOT NULL,
    geolocation_lng             DOUBLE PRECISION NOT NULL,
    geolocation_city            VARCHAR(100)     NOT NULL,
    geolocation_state           CHAR(2)          NOT NULL
);

CREATE TABLE marketing_qualified_leads (
    mql_id             VARCHAR(32) PRIMARY KEY,
    first_contact_date DATE        NOT NULL,
    landing_page_id    VARCHAR(32) NOT NULL,
    origin             VARCHAR(30)
);

-- seller_id has no REFERENCES: only 380 of the 842 values exist in sellers.
CREATE TABLE closed_deals (
    mql_id                        VARCHAR(32)   PRIMARY KEY REFERENCES marketing_qualified_leads,
    seller_id                     VARCHAR(32)   NOT NULL,
    sdr_id                        VARCHAR(32)   NOT NULL,
    sr_id                         VARCHAR(32)   NOT NULL,
    won_date                      TIMESTAMP     NOT NULL,
    business_segment              VARCHAR(50),
    lead_type                     VARCHAR(30),
    lead_behaviour_profile        VARCHAR(30),
    has_company                   BOOLEAN,
    has_gtin                      BOOLEAN,
    average_stock                 VARCHAR(20),
    business_type                 VARCHAR(20),
    declared_product_catalog_size NUMERIC(10,1),
    declared_monthly_revenue      NUMERIC(14,2) NOT NULL
);

-- 2. Indexes on the columns used for joins and date filters, so joins
--    over 100,000+ rows finish well inside the 10-second query limit.

CREATE INDEX ON customers (customer_unique_id);
CREATE INDEX ON customers (customer_zip_code_prefix);
CREATE INDEX ON products (product_category_name);
CREATE INDEX ON orders (customer_id);
CREATE INDEX ON orders (order_purchase_timestamp);
CREATE INDEX ON order_items (product_id);
CREATE INDEX ON order_items (seller_id);
CREATE INDEX ON order_reviews (order_id);
CREATE INDEX ON geolocation (geolocation_zip_code_prefix);
CREATE INDEX ON closed_deals (seller_id);

-- 3. Descriptions, stored inside Postgres (Step 5 puts them into Chroma).

COMMENT ON TABLE category_translation IS 'English names for the Portuguese product categories used in products. Two categories in products have no row here: pc_gamer and portateis_cozinha_e_preparadores_de_alimentos (13 products).';
COMMENT ON COLUMN category_translation.product_category_name IS 'Category name in Portuguese, the same text as products.product_category_name, e.g. beleza_saude.';
COMMENT ON COLUMN category_translation.product_category_name_english IS 'The same category in English, lower case with underscores, e.g. health_beauty.';

COMMENT ON TABLE customers IS 'One row per order, not per person: every order gets a new customer_id. Use customer_unique_id to count real people (99,441 rows, 96,096 people).';
COMMENT ON COLUMN customers.customer_id IS 'Customer record for one order. Joins to orders.customer_id (exactly one order each).';
COMMENT ON COLUMN customers.customer_unique_id IS 'The real person. Someone who ordered 3 times has 3 customer_id values but one customer_unique_id. Use it for repeat-customer questions.';
COMMENT ON COLUMN customers.customer_zip_code_prefix IS 'First 5 digits of the Brazilian zip code, as text with leading zeros, e.g. 01151. Matches geolocation.geolocation_zip_code_prefix.';
COMMENT ON COLUMN customers.customer_city IS 'City name in lower case without accents, e.g. sao paulo, rio de janeiro.';
COMMENT ON COLUMN customers.customer_state IS 'Two-letter Brazilian state code, e.g. SP = Sao Paulo, RJ = Rio de Janeiro, MG = Minas Gerais. Use this column for questions about customer states; no join to geolocation is needed.';

COMMENT ON TABLE sellers IS 'Sellers on the Olist marketplace that appear in order_items (3,095 rows).';
COMMENT ON COLUMN sellers.seller_id IS 'Seller ID. Joins to order_items.seller_id and closed_deals.seller_id.';
COMMENT ON COLUMN sellers.seller_zip_code_prefix IS 'First 5 digits of the seller zip code, as text with leading zeros.';
COMMENT ON COLUMN sellers.seller_city IS 'City name, mostly lower case without accents. Some values are messy, e.g. "sbc/sp" or "sao paulo / sao paulo".';
COMMENT ON COLUMN sellers.seller_state IS 'Two-letter Brazilian state code, e.g. SP = Sao Paulo, PR = Parana, MG = Minas Gerais. Use this column for questions about seller states; no join to geolocation is needed.';

COMMENT ON TABLE products IS 'One row per product. There is no product name and no price here: prices are in order_items.price.';
COMMENT ON COLUMN products.product_id IS 'Product ID. Joins to order_items.product_id.';
COMMENT ON COLUMN products.product_category_name IS 'Category in Portuguese, e.g. beleza_saude. Join category_translation for the English name. Empty for 610 products.';
COMMENT ON COLUMN products.product_name_lenght IS 'Number of characters in the product name (the name itself is not in the data). The spelling lenght comes from the original dataset.';
COMMENT ON COLUMN products.product_description_lenght IS 'Number of characters in the product description. The spelling lenght comes from the original dataset.';
COMMENT ON COLUMN products.product_photos_qty IS 'Number of photos in the product listing.';
COMMENT ON COLUMN products.product_weight_g IS 'Weight in grams.';
COMMENT ON COLUMN products.product_length_cm IS 'Length in centimetres.';
COMMENT ON COLUMN products.product_height_cm IS 'Height in centimetres.';
COMMENT ON COLUMN products.product_width_cm IS 'Width in centimetres.';

COMMENT ON TABLE orders IS 'One row per order, placed between September 2016 and October 2018 (99,441 rows).';
COMMENT ON COLUMN orders.order_id IS 'Order ID. Joins to order_items, payments and order_reviews.';
COMMENT ON COLUMN orders.customer_id IS 'Joins to customers.customer_id.';
COMMENT ON COLUMN orders.order_status IS 'Current state of the order: delivered, shipped, canceled, unavailable, invoiced, processing, created or approved. Delivered orders are the ones with order_status delivered.';
COMMENT ON COLUMN orders.order_purchase_timestamp IS 'When the customer placed the order. Use it for orders per month or per year.';
COMMENT ON COLUMN orders.order_approved_at IS 'When the payment was approved. Empty if it never was.';
COMMENT ON COLUMN orders.order_delivered_carrier_date IS 'When the seller handed the order to the delivery company. Empty if not yet.';
COMMENT ON COLUMN orders.order_delivered_customer_date IS 'When the customer received the order. Empty if not delivered.';
COMMENT ON COLUMN orders.order_estimated_delivery_date IS 'Delivery date promised at purchase. Its time is always 00:00, so compare days, not timestamps: an order was late if order_delivered_customer_date::date is after order_estimated_delivery_date::date.';

COMMENT ON TABLE order_items IS 'One row per item in an order: an order with 3 items has 3 rows. There is no quantity column; count the rows instead (112,650 rows).';
COMMENT ON COLUMN order_items.order_id IS 'Joins to orders.order_id.';
COMMENT ON COLUMN order_items.order_item_id IS 'Position of the item in its order: 1, 2, 3 and so on. The largest value is the number of items in the order.';
COMMENT ON COLUMN order_items.product_id IS 'Joins to products.product_id.';
COMMENT ON COLUMN order_items.seller_id IS 'Joins to sellers.seller_id.';
COMMENT ON COLUMN order_items.shipping_limit_date IS 'Deadline for the seller to hand the item to the delivery company.';
COMMENT ON COLUMN order_items.price IS 'Price of this one item in Brazilian reais (BRL), without shipping.';
COMMENT ON COLUMN order_items.freight_value IS 'Shipping cost for this item in BRL. When an order has several items, the shipping cost is split across them.';

COMMENT ON TABLE payments IS 'How each order was paid. Most orders have one row, but an order can be paid in parts, e.g. a voucher plus a credit card. Sum payment_value per order for the total paid (103,886 rows).';
COMMENT ON COLUMN payments.order_id IS 'Joins to orders.order_id.';
COMMENT ON COLUMN payments.payment_sequential IS 'Number of this payment within its order: 1, 2, 3 and so on.';
COMMENT ON COLUMN payments.payment_type IS 'Payment method: credit_card, boleto (a Brazilian bank payment slip), voucher, debit_card or not_defined.';
COMMENT ON COLUMN payments.payment_installments IS 'Number of monthly installments chosen; 1 means paid at once.';
COMMENT ON COLUMN payments.payment_value IS 'Amount of this payment in BRL.';

COMMENT ON TABLE order_reviews IS 'Customer satisfaction reviews, usually one per order. 547 orders have more than one review and 789 review_id values are shared by several orders, so review_id alone is not unique (99,224 rows).';
COMMENT ON COLUMN order_reviews.review_id IS 'Review ID. Not unique on its own.';
COMMENT ON COLUMN order_reviews.order_id IS 'Joins to orders.order_id.';
COMMENT ON COLUMN order_reviews.review_score IS 'Rating from 1 (worst) to 5 (best).';
COMMENT ON COLUMN order_reviews.review_comment_title IS 'Short title written by the customer, in Portuguese. Empty for most reviews.';
COMMENT ON COLUMN order_reviews.review_comment_message IS 'Comment written by the customer, in Portuguese. Empty for about 59 percent of reviews.';
COMMENT ON COLUMN order_reviews.review_creation_date IS 'Date the satisfaction survey was sent (the time is always 00:00).';
COMMENT ON COLUMN order_reviews.review_answer_timestamp IS 'When the customer answered the survey.';

COMMENT ON TABLE geolocation IS 'Map coordinates for Brazilian zip code prefixes. Warning: each prefix appears many times (1,000,163 rows for 19,015 prefixes), so joining on the prefix multiplies rows. Reduce it to one row per prefix first, e.g. AVG(geolocation_lat) grouped by prefix.';
COMMENT ON COLUMN geolocation.geolocation_zip_code_prefix IS 'First 5 digits of the zip code, as text with leading zeros. Matches customers.customer_zip_code_prefix and sellers.seller_zip_code_prefix.';
COMMENT ON COLUMN geolocation.geolocation_lat IS 'Latitude in degrees.';
COMMENT ON COLUMN geolocation.geolocation_lng IS 'Longitude in degrees.';
COMMENT ON COLUMN geolocation.geolocation_city IS 'City name. The spelling is not consistent: the same city can appear with and without accents.';
COMMENT ON COLUMN geolocation.geolocation_state IS 'Two-letter Brazilian state code.';

COMMENT ON TABLE marketing_qualified_leads IS 'Businesses that asked to sell on Olist through a landing page, first contact June 2017 to May 2018. MQL means marketing qualified lead (8,000 rows).';
COMMENT ON COLUMN marketing_qualified_leads.mql_id IS 'Lead ID. Joins to closed_deals.mql_id.';
COMMENT ON COLUMN marketing_qualified_leads.first_contact_date IS 'Date of the first contact with Olist.';
COMMENT ON COLUMN marketing_qualified_leads.landing_page_id IS 'ID of the web page where the lead signed up.';
COMMENT ON COLUMN marketing_qualified_leads.origin IS 'Marketing channel the lead came from: organic_search, paid_search, social, unknown, direct_traffic, email, referral, other, display or other_publicities. Empty for 60 leads.';

COMMENT ON TABLE closed_deals IS 'Leads that signed a contract and became Olist sellers: 842 of the 8,000 leads. Only 380 of their seller_id values appear in sellers; the rest have no orders in this data.';
COMMENT ON COLUMN closed_deals.mql_id IS 'Joins to marketing_qualified_leads.mql_id.';
COMMENT ON COLUMN closed_deals.seller_id IS 'Seller ID given to the new seller. Matches sellers.seller_id for 380 of 842 deals, so an inner join drops the rest.';
COMMENT ON COLUMN closed_deals.sdr_id IS 'ID of the sales development representative who first qualified the lead.';
COMMENT ON COLUMN closed_deals.sr_id IS 'ID of the sales representative who closed the deal.';
COMMENT ON COLUMN closed_deals.won_date IS 'When the deal was closed.';
COMMENT ON COLUMN closed_deals.business_segment IS 'Market the new seller works in, e.g. home_decor, health_beauty, car_accessories.';
COMMENT ON COLUMN closed_deals.lead_type IS 'Type and size of business: online_medium, online_big, industry, offline, online_small, online_beginner, online_top or other.';
COMMENT ON COLUMN closed_deals.lead_behaviour_profile IS 'Personality type noted by the sales rep: cat, eagle, wolf, shark, or two of them such as "cat, wolf". Empty for 177 deals.';
COMMENT ON COLUMN closed_deals.has_company IS 'Whether the lead has a registered company. Empty for most deals.';
COMMENT ON COLUMN closed_deals.has_gtin IS 'Whether the products have GTIN barcodes. Empty for most deals.';
COMMENT ON COLUMN closed_deals.average_stock IS 'Declared stock size as a range: 1-5, 5-20, 20-50, 50-200, 200+ or unknown. Empty for most deals.';
COMMENT ON COLUMN closed_deals.business_type IS 'reseller, manufacturer or other.';
COMMENT ON COLUMN closed_deals.declared_product_catalog_size IS 'Number of products the lead said it sells. Empty for most deals.';
COMMENT ON COLUMN closed_deals.declared_monthly_revenue IS 'Monthly revenue the lead declared, in BRL. It is 0 for 797 of 842 deals, which most likely means it was not given.';
