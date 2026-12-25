-- =========================================================
-- 0. Подготовка: таблица логов и таблица для демонстрации
-- =========================================================
USE flask_blog;

-- Таблица для логирования (для AFTER INSERT)
CREATE TABLE IF NOT EXISTS logs (
    id INT AUTO_INCREMENT PRIMARY KEY,
    event_type VARCHAR(50) NOT NULL,
    table_name VARCHAR(50) NOT NULL,
    row_id INT NOT NULL,
    message VARCHAR(255),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB;

-- (Если уже есть таблица users из предыдущего задания — пропустите этот блок)
-- CREATE TABLE IF NOT EXISTS users (
--     id INT AUTO_INCREMENT PRIMARY KEY,
--     username VARCHAR(50) NOT NULL UNIQUE,
--     email VARCHAR(120) NOT NULL UNIQUE,
--     password_hash VARCHAR(255) NOT NULL
-- ) ENGINE=InnoDB;


-- =========================================================
-- 1. ТРИГГЕР BEFORE INSERT
-- Нормализация данных до записи в таблицу:
--  - обрезаем пробелы в username
--  - приводим email к нижнему регистру
-- =========================================================
DROP TRIGGER IF EXISTS trg_users_before_insert;

DELIMITER //
CREATE TRIGGER trg_users_before_insert
BEFORE INSERT ON users
FOR EACH ROW
BEGIN
    -- Normalization: trim username, lowercase email
    SET NEW.username = TRIM(NEW.username);
    SET NEW.email = LOWER(TRIM(NEW.email));
END //
DELIMITER ;


-- =========================================================
-- 2. ТРИГГЕР AFTER INSERT
-- Побочное действие после успешной вставки:
-- записываем строку в журнал / таблицу logs
-- =========================================================
DROP TRIGGER IF EXISTS trg_users_after_insert;

DELIMITER //
CREATE TRIGGER trg_users_after_insert
AFTER INSERT ON users
FOR EACH ROW
BEGIN
    INSERT INTO logs (event_type, table_name, row_id, message)
    VALUES ('INSERT', 'users', NEW.id, CONCAT('Created user: ', NEW.username, ' (', NEW.email, ')'));
END //
DELIMITER ;
