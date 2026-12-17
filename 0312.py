import os
import sqlite3
from functools import wraps

from flask import (
    Flask, flash, g, redirect, render_template_string,
    request, session, url_for
)
from werkzeug.security import check_password_hash, generate_password_hash

app = Flask(__name__)
app.config.update(SECRET_KEY="dev", DATABASE="flaskr.sqlite")


# ================= БД =================
def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(app.config["DATABASE"])
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db


@app.teardown_appcontext
def close_db(exc):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db():
    db = get_db()
    db.executescript(
        """
        DROP TABLE IF EXISTS post;
        DROP TABLE IF EXISTS user;

        CREATE TABLE user (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL
        );

        CREATE TABLE post (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            author_id INTEGER NOT NULL,
            created TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
            title TEXT NOT NULL,
            body TEXT NOT NULL,
            FOREIGN KEY (author_id) REFERENCES user (id)
        );
        """
    )
    db.execute(
        "INSERT INTO user (username, password) VALUES (?, ?)",
        ("admin", generate_password_hash("admin")),
    )
    db.commit()


# ================= Авторизация =================
def login_required(view):
    @wraps(view)
    def wrapped(**kwargs):
        if g.user is None:
            return redirect(url_for("login"))
        return view(**kwargs)
    return wrapped


@app.before_request
def load_user():
    user_id = session.get("user_id")
    g.user = (
        get_db().execute("SELECT * FROM user WHERE id = ?", (user_id,)).fetchone()
        if user_id else None
    )


# ================= Шаблоны =================
BASE = """
<!doctype html>
<html lang="ru">
<head>
<meta charset="utf-8">
<title>Flaskr</title>
<style>
  body { font-family: system-ui, sans-serif; background:#0f1720; color:#e6edf3;
         margin:0; padding:2rem; }
  .wrap { max-width: 760px; margin: 0 auto; }
  header { display:flex; justify-content:space-between; align-items:center;
           margin-bottom:1.5rem; }
  header h1 { color:#7cf29c; margin:0; }
  a { color:#7cf29c; text-decoration:none; }
  .user { margin-right:1rem; color:#9fb3c8; }
  form { display:flex; flex-direction:column; gap:.7rem; background:#16202b;
         padding:1.4rem; border-radius:12px; }
  input, textarea { padding:.6rem; border-radius:8px; border:1px solid #2b3a4a;
                    background:#0f1720; color:#e6edf3; }
  textarea { min-height:110px; }
  button, input[type=submit] { background:#7cf29c; color:#0f1720; border:none;
         padding:.7rem 1.2rem; border-radius:8px; font-weight:700; cursor:pointer; }
  article { background:#16202b; padding:1.1rem; border-radius:12px; margin:1rem 0; }
  .post-meta { color:#9fb3c8; font-size:.85rem; }
  .post-count { color:#9fb3c8; }
  /* Шаг 5: стили flash-сообщений */
  .flash { padding:.6rem 1rem; border-radius:6px; margin-bottom:1rem; }
  .flash.error { background:#3b1418; color:#ff8a8a; border:1px solid #7a2630; }
  .flash.message { background:#16321f; color:#7cf29c; border:1px solid #2f6b42; }
</style>
</head>
<body>
<div class="wrap">
  <header>
    <h1><a href="{{ url_for('index') }}">Flaskr</a></h1>
    <div>
      {% if g.user %}
        <span class="user">{{ g.user['username'] }}</span>
        <a href="{{ url_for('logout') }}">Log Out</a>
      {% else %}
        <a href="{{ url_for('login') }}">Log In</a>
      {% endif %}
    </div>
  </header>

  {% for category, message in get_flashed_messages(with_categories=true) %}
    <div class="flash {{ category }}">{{ message }}</div>
  {% endfor %}

  {% block content %}{% endblock %}
</div>
</body>
</html>
"""

INDEX_TMPL = BASE.replace(
    "{% block content %}{% endblock %}",
    """
    <h2>Посты</h2>
    <p class="post-count">Всего постов: {{ posts|length }}</p>

    {% for post in posts %}
      <article>
        <header>
          <h3>{{ post['title'] }}</h3>
          <span class="post-meta">автор {{ post['username'] }}, {{ post['created'] }}</span>
        </header>
        <p>{{ post['body'] }}</p>
      </article>
    {% else %}
      <p>Постов пока нет.</p>
    {% endfor %}
    """
)

CREATE_TMPL = BASE.replace(
    "{% block content %}{% endblock %}",
    """
    <h2>Создать пост</h2>
    <form method="post">
      <label for="title">Заголовок</label>
      <input name="title" id="title" required
             value="{{ request.form['title'] or '' }}">
      <label for="body">Текст</label>
      <textarea name="body" id="body">{{ request.form['body'] or '' }}</textarea>
      <input type="submit" value="Сохранить">
    </form>
    """
)

LOGIN_TMPL = BASE.replace(
    "{% block content %}{% endblock %}",
    """
    <h2>Вход</h2>
    <form method="post">
      <label for="username">Логин</label>
      <input name="username" id="username" required>
      <label for="password">Пароль</label>
      <input type="password" name="password" id="password" required>
      <input type="submit" value="Войти">
    </form>
    <p class="post-meta">Тестовый пользователь: admin / admin</p>
    """
)


# ================= Роуты =================
@app.route("/")
def index():
    posts = get_db().execute(
        """SELECT p.id, p.title, p.body, p.created, p.author_id, u.username
           FROM post p JOIN user u ON p.author_id = u.id
           ORDER BY p.created DESC"""
    ).fetchall()
    return render_template_string(INDEX_TMPL, posts=posts)


@app.route("/create", methods=("GET", "POST"))
@login_required
def create():
    if request.method == "POST":
        title = request.form["title"]
        body = request.form["body"]
        error = None

        if not title:
            error = "Заголовок обязателен."

        if error is not None:
            flash(error, "error")
        else:
            db = get_db()
            try:
                db.execute(
                    "INSERT INTO post (title, body, author_id) VALUES (?, ?, ?)",
                    (title, body, g.user["id"]),
                )
                db.commit()
            except sqlite3.Error:
                db.rollback()
                flash("Не удалось сохранить пост.", "error")
                return redirect(url_for("create"))
            return redirect(url_for("index"))

    return render_template_string(CREATE_TMPL)


@app.route("/login", methods=("GET", "POST"))
def login():
    if request.method == "POST":
        username = request.form["username"]
        password = request.form["password"]
        user = get_db().execute(
            "SELECT * FROM user WHERE username = ?", (username,)
        ).fetchone()

        if user is None or not check_password_hash(user["password"], password):
            flash("Неверный логин или пароль.", "error")
        else:
            session.clear()
            session["user_id"] = user["id"]
            return redirect(url_for("index"))

    return render_template_string(LOGIN_TMPL)


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("index"))


# ================= Запуск =================
if __name__ == "__main__":
    with app.app_context():
        init_db()
    app.run(debug=True)
