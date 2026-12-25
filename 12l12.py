import os
import mysql.connector
from mysql.connector import Error
from flask import Flask, request, jsonify

app = Flask(__name__)

# ==========================================
# 1. КОНФИГУРАЦИЯ (Пароль и данные из окружения)
# ==========================================
DB_CONFIG = {
    "host": os.getenv("DB_HOST", "127.0.0.1"),
    "port": int(os.getenv("DB_PORT", 3306)),
    "user": os.getenv("DB_USER", "blog_user"),
    "password": os.getenv("DB_PASSWORD"),  # Пароль строго в переменных окружения!
    "database": os.getenv("DB_NAME", "flask_blog"),
    "autocommit": True
}

def get_db_connection(include_db=True):
    cfg = DB_CONFIG.copy()
    if not include_db:
        cfg.pop("database", None)
    return mysql.connector.connect(**cfg)

# ==========================================
# 2. ПОДНЯТИЕ БД И ПРОЕКТИРОВАНИЕ ТАБЛИЦ
# ==========================================
def init_db():
    # Сначала подключаемся без указания БД, чтобы создать её, если нет
    conn = get_db_connection(include_db=False)
    cur = conn.cursor()
    cur.execute(f"CREATE DATABASE IF NOT EXISTS `{DB_CONFIG['database']}` CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;")
    cur.close()
    conn.close()

    # Подключаемся к созданной БД и создаём таблицы
    conn = get_db_connection(include_db=True)
    cur = conn.cursor()

    # Таблица пользователей
    cur.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INT AUTO_INCREMENT PRIMARY KEY,
            username VARCHAR(50) NOT NULL UNIQUE,
            email VARCHAR(120) NOT NULL UNIQUE,
            password_hash VARCHAR(255) NOT NULL
        ) ENGINE=InnoDB;
    """)

    # Таблица постов (удаление пользователя каскадно удаляет посты)
    cur.execute("""
        CREATE TABLE IF NOT EXISTS posts (
            id INT AUTO_INCREMENT PRIMARY KEY,
            user_id INT NOT NULL,
            title VARCHAR(200) NOT NULL,
            content TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
        ) ENGINE=InnoDB;
    """)

    # Таблица тегов
    cur.execute("""
        CREATE TABLE IF NOT EXISTS tags (
            id INT AUTO_INCREMENT PRIMARY KEY,
            name VARCHAR(50) NOT NULL UNIQUE
        ) ENGINE=InnoDB;
    """)

    # Связь пост <-> тег (каскадное удаление при удалении поста)
    cur.execute("""
        CREATE TABLE IF NOT EXISTS post_tags (
            post_id INT NOT NULL,
            tag_id INT NOT NULL,
            PRIMARY KEY (post_id, tag_id),
            FOREIGN KEY (post_id) REFERENCES posts(id) ON DELETE CASCADE,
            FOREIGN KEY (tag_id) REFERENCES tags(id) ON DELETE CASCADE
        ) ENGINE=InnoDB;
    """)

    # Таблица лайков: составной PK гарантирует, что повторный лайк не пройдёт на уровне БД!
    cur.execute("""
        CREATE TABLE IF NOT EXISTS likes (
            user_id INT NOT NULL,
            post_id INT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            PRIMARY KEY (user_id, post_id),
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
            FOREIGN KEY (post_id) REFERENCES posts(id) ON DELETE CASCADE
        ) ENGINE=InnoDB;
    """)

    # Тестовый запрос к таблицам при старте
    cur.execute("SELECT table_name FROM information_schema.tables WHERE table_schema = %s;", (DB_CONFIG["database"],))
    tables = [row[0] for row in cur.fetchall()]
    print("✅ MySQL готова. Таблицы в БД:", tables)

    cur.close()
    conn.close()

# ==========================================
# 3. МАРШРУТЫ ПРИЛОЖЕНИЯ (API)
# ==========================================

@app.route('/users', methods=['POST'])
def create_user():
    data = request.json
    conn = get_db_connection()
    cur = conn.cursor()
    try:
        cur.execute(
            "INSERT INTO users (username, email, password_hash) VALUES (%s, %s, %s)",
            (data['username'], data['email'], data['password_hash'])
        )
        return jsonify({"id": cur.lastrowid, "status": "created"}), 201
    except Error as e:
        return jsonify({"error": str(e)}), 400
    finally:
        cur.close()
        conn.close()

@app.route('/posts', methods=['POST'])
def create_post():
    data = request.json
    conn = get_db_connection()
    cur = conn.cursor()
    try:
        cur.execute(
            "INSERT INTO posts (user_id, title, content) VALUES (%s, %s, %s)",
            (data['user_id'], data['title'], data['content'])
        )
        post_id = cur.lastrowid

        # Привязка тегов, если переданы
        for tag_name in data.get('tags', []):
            cur.execute("INSERT IGNORE INTO tags (name) VALUES (%s)", (tag_name,))
            cur.execute("SELECT id FROM tags WHERE name = %s", (tag_name,))
            tag_id = cur.fetchone()[0]
            cur.execute("INSERT IGNORE INTO post_tags (post_id, tag_id) VALUES (%s, %s)", (post_id, tag_id))

        return jsonify({"id": post_id, "status": "created"}), 201
    except Error as e:
        return jsonify({"error": str(e)}), 400
    finally:
        cur.close()
        conn.close()

@app.route('/posts/<int:post_id>', methods=['DELETE'])
def delete_post(post_id):
    conn = get_db_connection()
    cur = conn.cursor()
    try:
        # Благодаря ON DELETE CASCADE лайки и связи с тегами удалятся сами — мусора не останется
        cur.execute("DELETE FROM posts WHERE id = %s", (post_id,))
        if cur.rowcount == 0:
            return jsonify({"error": "Post not found"}), 404
        return jsonify({"status": "deleted", "post_id": post_id}), 200
    finally:
        cur.close()
        conn.close()

@app.route('/likes', methods=['POST'])
def add_like():
    data = request.json
    conn = get_db_connection()
    cur = conn.cursor()
    try:
        # INSERT IGNORE + PRIMARY KEY (user_id, post_id) гарантирует защиту от повторного лайка самой БД
        cur.execute(
            "INSERT IGNORE INTO likes (user_id, post_id) VALUES (%s, %s)",
            (data['user_id'], data['post_id'])
        )
        if cur.rowcount == 0:
            return jsonify({"status": "already liked (ignored by DB)"}), 200
        return jsonify({"status": "liked"}), 201
    except Error as e:
        return jsonify({"error": str(e)}), 400
    finally:
        cur.close()
        conn.close()

@app.route('/test-query', methods=['GET'])
def test_query():
    """Тестовый запрос к таблицам (по условию задания)"""
    conn = get_db_connection()
    cur = conn.cursor(dictionary=True)
    cur.execute("""
        SELECT p.id, p.title, u.username, COUNT(l.user_id) AS likes_count
        FROM posts p
        JOIN users u ON p.user_id = u.id
        LEFT JOIN likes l ON p.id = l.post_id
        GROUP BY p.id, p.title, u.username;
    """)
    result = cur.fetchall()
    cur.close()
    conn.close()
    return jsonify({"test_query_result": result})

if __name__ == '__main__':
    if not os.getenv("DB_PASSWORD"):
        raise RuntimeError("❌ Ошибка: задайте переменную окружения DB_PASSWORD!")
    init_db()
    app.run(debug=True)
