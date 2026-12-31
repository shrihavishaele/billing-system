CREATE USER billing_user WITH PASSWORD 'strongpassword';

ALTER ROLE billing_user SET client_encoding TO 'utf8';
ALTER ROLE billing_user SET default_transaction_isolation TO 'read committed';
ALTER ROLE billing_user SET timezone TO 'UTC';

GRANT ALL PRIVILEGES ON DATABASE billing_db TO billing_user;