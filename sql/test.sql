BEGIN;

-- Insert product
INSERT INTO products (name, sku, created_at, updated_at, is_active, is_deleted)
VALUES ('Test Product', 'TEST-SKU-001', now(), now(), true, false)
RETURNING id;

-- Insert batch with limited stock
INSERT INTO batches (
    product_id,
    batch_number,
    expiry_date,
    quantity,
    created_at,
    updated_at,
    is_active,
    is_deleted
)
VALUES (
    1,
    'BATCH-001',
    now() + interval '30 days',
    5,
    now(),
    now(),
    true,
    false
)
RETURNING id, quantity;

-- Lock batch row
SELECT id, quantity
FROM batches
WHERE batch_number = 'BATCH-001'
FOR UPDATE;

-- Attempt to oversell
UPDATE batches
SET quantity = quantity - 10
WHERE batch_number = 'BATCH-001';

-- Verify inside transaction
SELECT id, quantity
FROM batches
WHERE batch_number = 'BATCH-001';

-- Rollback everything
ROLLBACK;

-- Final verification (should return zero rows)
SELECT * FROM products WHERE sku = 'TEST-SKU-001';
SELECT * FROM batches WHERE batch_number = 'BATCH-001';
