BEGIN;

CREATE TABLE alembic_version (
    version_num VARCHAR(32) NOT NULL, 
    CONSTRAINT alembic_version_pkc PRIMARY KEY (version_num)
);

-- Running upgrade  -> 39dd35767795

CREATE TABLE products (
    id SERIAL NOT NULL, 
    name VARCHAR(255) NOT NULL, 
    sku VARCHAR(64) NOT NULL, 
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    is_active BOOLEAN NOT NULL, 
    is_deleted BOOLEAN NOT NULL, 
    PRIMARY KEY (id), 
    UNIQUE (sku)
);

CREATE INDEX ix_products_sku ON products (sku);

CREATE TABLE users (
    id SERIAL NOT NULL, 
    email VARCHAR(320) NOT NULL, 
    hashed_password VARCHAR(255) NOT NULL, 
    role VARCHAR(20) NOT NULL, 
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    is_active BOOLEAN NOT NULL, 
    is_deleted BOOLEAN NOT NULL, 
    PRIMARY KEY (id), 
    CONSTRAINT ck_users_role CHECK (role IN ('admin', 'staff')), 
    UNIQUE (email)
);

CREATE INDEX ix_users_email ON users (email);

CREATE TABLE batches (
    id SERIAL NOT NULL, 
    product_id INTEGER NOT NULL, 
    batch_number VARCHAR NOT NULL, 
    expiry_date DATE NOT NULL, 
    quantity INTEGER NOT NULL, 
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    is_active BOOLEAN NOT NULL, 
    is_deleted BOOLEAN NOT NULL, 
    PRIMARY KEY (id), 
    CONSTRAINT ck_batches_quantity_non_negative CHECK (quantity >= 0), 
    FOREIGN KEY(product_id) REFERENCES products (id), 
    CONSTRAINT uq_batches_product_batch_number UNIQUE (product_id, batch_number)
);

INSERT INTO alembic_version (version_num) VALUES ('39dd35767795') RETURNING alembic_version.version_num;

-- Running upgrade 39dd35767795 -> 8b3cc9cf7adb

CREATE TABLE customers (
    id SERIAL NOT NULL, 
    name VARCHAR(255) NOT NULL, 
    phone VARCHAR(32) NOT NULL, 
    email VARCHAR(320), 
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    is_active BOOLEAN NOT NULL, 
    is_deleted BOOLEAN NOT NULL, 
    PRIMARY KEY (id)
);

CREATE INDEX ix_customers_email ON customers (email);

CREATE INDEX ix_customers_phone ON customers (phone);

CREATE TABLE invoices (
    id SERIAL NOT NULL, 
    customer_id INTEGER NOT NULL, 
    status VARCHAR(16) NOT NULL, 
    total_amount NUMERIC(12, 2) NOT NULL, 
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    is_active BOOLEAN NOT NULL, 
    is_deleted BOOLEAN NOT NULL, 
    PRIMARY KEY (id), 
    CONSTRAINT ck_invoices_status CHECK (status IN ('DRAFT', 'CONFIRMED', 'CANCELLED')), 
    FOREIGN KEY(customer_id) REFERENCES customers (id)
);

CREATE INDEX ix_invoices_customer_id ON invoices (customer_id);

CREATE TABLE invoice_items (
    id SERIAL NOT NULL, 
    invoice_id INTEGER NOT NULL, 
    batch_id INTEGER NOT NULL, 
    quantity INTEGER NOT NULL, 
    unit_price NUMERIC(12, 2) NOT NULL, 
    line_total NUMERIC(12, 2) NOT NULL, 
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    is_active BOOLEAN NOT NULL, 
    is_deleted BOOLEAN NOT NULL, 
    PRIMARY KEY (id), 
    CONSTRAINT ck_invoice_items_line_total_non_negative CHECK (line_total >= 0), 
    CONSTRAINT ck_invoice_items_quantity_non_negative CHECK (quantity >= 0), 
    CONSTRAINT ck_invoice_items_unit_price_non_negative CHECK (unit_price >= 0), 
    FOREIGN KEY(batch_id) REFERENCES batches (id), 
    FOREIGN KEY(invoice_id) REFERENCES invoices (id)
);

CREATE INDEX ix_invoice_items_batch_id ON invoice_items (batch_id);

CREATE INDEX ix_invoice_items_invoice_id ON invoice_items (invoice_id);

UPDATE alembic_version SET version_num='8b3cc9cf7adb' WHERE alembic_version.version_num = '39dd35767795';

-- Running upgrade 8b3cc9cf7adb -> 66b9580be77b

ALTER TABLE customers ALTER COLUMN phone DROP NOT NULL;

UPDATE alembic_version SET version_num='66b9580be77b' WHERE alembic_version.version_num = '8b3cc9cf7adb';

-- Running upgrade 66b9580be77b -> 9f2a1d6b4c2a

ALTER TABLE customers ADD COLUMN address VARCHAR(512);

ALTER TABLE customers ADD COLUMN gstin VARCHAR(15);

ALTER TABLE customers ADD COLUMN dl_no_1 VARCHAR(64);

ALTER TABLE customers ADD COLUMN dl_no_2 VARCHAR(64);

CREATE INDEX ix_customers_gstin ON customers (gstin);

UPDATE alembic_version SET version_num='9f2a1d6b4c2a' WHERE alembic_version.version_num = '66b9580be77b';

-- Running upgrade 9f2a1d6b4c2a -> b2e5a2f4c0d1

ALTER TABLE products ADD COLUMN mrp NUMERIC(12, 2);

ALTER TABLE products ADD COLUMN purchase_price NUMERIC(12, 2);

ALTER TABLE products ADD CONSTRAINT ck_products_mrp_non_negative CHECK (mrp IS NULL OR mrp >= 0);

ALTER TABLE products ADD CONSTRAINT ck_products_purchase_price_non_negative CHECK (purchase_price IS NULL OR purchase_price >= 0);

UPDATE alembic_version SET version_num='b2e5a2f4c0d1' WHERE alembic_version.version_num = '9f2a1d6b4c2a';

-- Running upgrade b2e5a2f4c0d1 -> c4c8f0e1a2b3

ALTER TABLE invoices ADD COLUMN discount_amount NUMERIC(12, 2) DEFAULT 0.00 NOT NULL;

ALTER TABLE invoices ADD CONSTRAINT ck_invoices_discount_amount_non_negative CHECK (discount_amount >= 0 AND discount_amount <= 100);

UPDATE alembic_version SET version_num='c4c8f0e1a2b3' WHERE alembic_version.version_num = 'b2e5a2f4c0d1';

COMMIT;

