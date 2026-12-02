-- Runs once, on first start of the database volume.
-- A separate database for pytest so tests never touch real data.
CREATE DATABASE helpdesk_test;
