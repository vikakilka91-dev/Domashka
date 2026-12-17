import os
import sqlite3
from flask import Flask, g, render_template_string, request, redirect, url_for

app = Flask(__name__)
DATABASE = "flaskr.sqlite"


# ---------- Работа с БД ----------
def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(DATABASE)
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db


@app.teardown_appcontext
def close_db(exception):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db():
    db = get_db()
    db.executescript(
        """
        DROP TABLE IF EXISTS post_tags;
        DROP TABLE IF EXISTS tags;
        DROP TABLE IF EXISTS posts;

        CREATE TABLE posts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            body TEXT NOT NULL,
            created TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE tags (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL UNIQUE
        );

        CREATE TABLE post_tags (
            post_id INTEGER NOT NULL,
            tag_id INTEGER NOT NULL,
            PRIMARY KEY (post_id, tag_id),
            FOREIGN KEY (post_id) REFERENCES posts (id) ON DELETE CASCADE,
            FOREIGN KEY (tag_id) REFERENCES tags (id) ON DELETE CASCADE
        );
        """
    )

    # Шаг 2: заполняем справочник тегов заранее
    default_tags = ["flask", "sqlite", "python", "web", "tutorial"]
    for name in default_tags:
        db.execute("INSERT OR IGNORE INTO tags (name) VALUES (?)", (name,))

    db.commit()


# ---------- Шаблоны ----------
BASE = """
<!doctype html>
<html lang="ru">
<head>
<meta charset="utf-8">
<title>Flaskr — теги</title>
<style>
  body { font-family: system-ui, sans-serif; background:#0f1f17; color:#e8f5ee; margin:0; padding:2rem; }
  .wrap { max-width: 760px; margin: 0 auto; }
  h1 { color:#7cf29c; }
  a { color:#7cf29c; }
  form { display:flex; flex-direction:column; gap:.8rem; background:#16291e; padding:1.5rem; border-radius:14px; }
  input[type=text], textarea { padding:.6rem; border-radius:8px; border:1px solid #2f5a41; background:#0f1f17; color:#e8f5ee; }
  textarea { min-height:120px; }
  fieldset { border:1px solid #2f5a41; border-radius:10px; padding:.8rem 1rem; }
  button { background:#7cf29c; color:#0f1f17; border:none; padding:.7rem 1.2rem; border-radius:8px; font-weight:700; cursor:pointer; }
  article { background:#16291e; padding:1.2rem; border-radius:12px; margin:1rem 0; }
  .tag { display:inline-block; background:#1f4a33; color:#7cf29c; padding:.2rem .6rem; border-radius:999px; font-size:.85rem; margin-right:.4rem; }
  .empty { color:#8fb8a0; }
</style>
</head>
<body>
<div class="wrap">
  <h1>Flaskr: посты с тегами</h1>
  <p><a href="{{ url_for('index') }}">Все посты</a> | <a href="{{ url_for('create') }}">Создать пост</a></p>
  {% block content %}{% endblock %}
</div>
</body>
</html>
"""

INDEX_TMPL = BASE.replace(
    "{% block content %}{% endblock %}",
    """
    {% if posts %}
      {% for post in posts %}
      <article>
        <h2>{{ post.title }}</h2>
        <p>{{ post.body }}</p>
        <div>
          {% for tag in post.tags %}
            <span class="tag">{{ tag.name }}</span>
          {% endfor %}
        </div>
      </article>
      {% endfor %}
    {% else %}
      <p class="empty">Постов пока нет.</p>
    {% endif %}
    """
)

CREATE_TMPL = BASE.replace(
    "{% block content %}{% endblock %}",
    """
    <form method="post">
      <label>Заголовок
        <input type="text" name="title" required>
      </label>
      <label>Текст
        <textarea name="body" required></textarea>
      </label>
      <fieldset>
        <legend>Выберите теги</legend>
        {% for tag in tags %}
          <label style="display:inline-block; margin-right:1rem;">
            <input type="checkbox" name="tags" value="{{ tag.id }}">
            {{ tag.name }}
          </label>
        {% endfor %}
      </fieldset>
      <button type="submit">Опубликовать</button>
    </form>
    """
)


# ---------- Роуты ----------
@app.route("/")
def index():
    db = get_db()
    posts = db.execute("SELECT id, title, body, created FROM posts ORDER BY created DESC").fetchall()

    result = []
    for post in posts:
        tags = db.execute(
            """
            SELECT t.id, t.name
            FROM tags t
            JOIN post_tags pt ON pt.tag_id = t.id
            WHERE pt.post_id = ?
            ORDER BY t.name
            """,
            (post["id"],),
        ).fetchall()
        p = dict(post)
        p["tags"] = tags
        result.append(p)

    return render_template_string(INDEX_TMPL, posts=result)


@app.route("/create", methods=("GET", "POST"))
def create():
    db = get_db()

    if request.method == "POST":
        title = request.form["title"].strip()
        body = request.form["body"].strip()
        selected = request.form.getlist("tags")

        cur = db.execute(
            "INSERT INTO posts (title, body) VALUES (?, ?)",
            (title, body),
        )
        post_id = cur.lastrowid

        for tag_id in selected:
            db.execute(
                "INSERT OR IGNORE INTO post_tags (post_id, tag_id) VALUES (?, ?)",
                (post_id, tag_id),
            )

        db.commit()
        return redirect(url_for("index"))

    tags = db.execute("SELECT id, name FROM tags ORDER BY name").fetchall()
    return render_template_string(CREATE_TMPL, tags=tags)


# ---------- Запуск ----------
if __name__ == "__main__":
    with app.app_context():
        init_db()
    app.run(debug=True)
