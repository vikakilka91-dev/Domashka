import os

from flask import Flask, request, jsonify
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import UniqueConstraint
from sqlalchemy.exc import IntegrityError
from werkzeug.security import generate_password_hash

app = Flask(__name__)

# Подключение к MySQL через переменные окружения
app.config["SQLALCHEMY_DATABASE_URI"] = (
    f"mysql+pymysql://{os.getenv('MYSQL_USER', 'root')}:"
    f"{os.getenv('MYSQL_PASSWORD', '')}@"
    f"{os.getenv('MYSQL_HOST', 'localhost')}:"
    f"{os.getenv('MYSQL_PORT', '3306')}/"
    f"{os.getenv('MYSQL_DATABASE', 'flaskr')}"
)

app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

db = SQLAlchemy(app)


# Таблица пользователей
class User(db.Model):
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(100), unique=True, nullable=False)
    password = db.Column(db.String(255), nullable=False)

    posts = db.relationship(
        "Post",
        backref="author",
        cascade="all, delete-orphan"
    )


# Таблица постов
class Post(db.Model):
    __tablename__ = "posts"

    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    content = db.Column(db.Text, nullable=False)

    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False
    )

    likes = db.relationship(
        "Like",
        backref="post",
        cascade="all, delete-orphan"
    )

    tags = db.relationship(
        "Tag",
        secondary="post_tags",
        backref="posts"
    )


# Таблица лайков
class Like(db.Model):
    __tablename__ = "likes"

    id = db.Column(db.Integer, primary_key=True)

    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False
    )

    post_id = db.Column(
        db.Integer,
        db.ForeignKey("posts.id", ondelete="CASCADE"),
        nullable=False
    )

    # Один пользователь может поставить только один лайк посту
    __table_args__ = (
        UniqueConstraint(
            "user_id",
            "post_id",
            name="unique_user_post_like"
        ),
    )


# Таблица тегов
class Tag(db.Model):
    __tablename__ = "tags"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), unique=True, nullable=False)


# Связующая таблица постов и тегов
post_tags = db.Table(
    "post_tags",
    db.Column(
        "post_id",
        db.Integer,
        db.ForeignKey("posts.id", ondelete="CASCADE"),
        primary_key=True
    ),
    db.Column(
        "tag_id",
        db.Integer,
        db.ForeignKey("tags.id", ondelete="CASCADE"),
        primary_key=True
    )
)


# Создание таблиц
with app.app_context():
    db.create_all()


# Главная страница
@app.route("/")
def index():
    return "Flask + MySQL работает!"


# Создание пользователя
@app.route("/users", methods=["POST"])
def create_user():
    data = request.json

    user = User(
        username=data["username"],
        password=generate_password_hash(data["password"])
    )

    try:
        db.session.add(user)
        db.session.commit()

        return jsonify({
            "message": "Пользователь создан",
            "id": user.id
        }), 201

    except IntegrityError:
        db.session.rollback()
        return jsonify({"error": "Пользователь уже существует"}), 409


# Создание поста
@app.route("/posts", methods=["POST"])
def create_post():
    data = request.json

    post = Post(
        title=data["title"],
        content=data["content"],
        user_id=data["user_id"]
    )

    db.session.add(post)
    db.session.commit()

    return jsonify({
        "message": "Пост создан",
        "id": post.id
    }), 201


# Получение всех постов
@app.route("/posts", methods=["GET"])
def get_posts():
    posts = Post.query.all()

    return jsonify([
        {
            "id": p.id,
            "title": p.title,
            "content": p.content,
            "author": p.author.username,
            "likes": len(p.likes),
            "tags": [tag.name for tag in p.tags]
        }
        for p in posts
    ])


# Добавление лайка
@app.route("/posts/<int:post_id>/like/<int:user_id>", methods=["POST"])
def add_like(post_id, user_id):
    if not User.query.get(user_id):
        return jsonify({"error": "Пользователь не найден"}), 404

    if not Post.query.get(post_id):
        return jsonify({"error": "Пост не найден"}), 404

    like = Like(
        user_id=user_id,
        post_id=post_id
    )

    try:
        db.session.add(like)
        db.session.commit()

        return jsonify({"message": "Лайк добавлен"})

    except IntegrityError:
        db.session.rollback()
        return jsonify({"error": "Вы уже поставили лайк"}), 409


# Удаление поста
@app.route("/posts/<int:post_id>", methods=["DELETE"])
def delete_post(post_id):
    post = db.session.get(Post, post_id)

    if not post:
        return jsonify({"error": "Пост не найден"}), 404

    db.session.delete(post)
    db.session.commit()

    return jsonify({
        "message": "Пост и связанные лайки удалены"
    })


# Добавление тега
@app.route("/posts/<int:post_id>/tags", methods=["POST"])
def add_tag(post_id):
    post = db.session.get(Post, post_id)

    if not post:
        return jsonify({"error": "Пост не найден"}), 404

    data = request.json
    tag_name = data["name"]

    tag = Tag.query.filter_by(name=tag_name).first()

    if not tag:
        tag = Tag(name=tag_name)

    if tag not in post.tags:
        post.tags.append(tag)

    db.session.commit()

    return jsonify({"message": "Тег добавлен"})


# Проверка подключения и запрос к таблицам
@app.route("/test-db")
def test_db():
    try:
        users = User.query.count()
        posts = Post.query.count()
        likes = Like.query.count()
        tags = Tag.query.count()

        return jsonify({
            "status": "MySQL подключен",
            "users": users,
            "posts": posts,
            "likes": likes,
            "tags": tags
        })

    except Exception as e:
        return jsonify({
            "status": "Ошибка подключения",
            "error": str(e)
        }), 500


if __name__ == "__main__":
    app.run(debug=True)
