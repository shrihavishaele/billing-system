-- Generate a real bcrypt hash via Python (passlib/bcrypt) before running.
-- Never store plaintext passwords in SQL files.
INSERT INTO users (email, hashed_password, role, is_active, is_deleted, created_at, updated_at)
VALUES (
  'admin@billing.local',
  '<REPLACE_WITH_BCRYPT_HASH>',
  'admin',
  true,
  false,
  now(),
  now()
);

select * from users;