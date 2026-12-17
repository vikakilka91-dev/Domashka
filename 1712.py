import uuid
import shutil
from pathlib import Path

from fastapi import FastAPI, Depends, HTTPException, Request, UploadFile, File, Form
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel
from sqlalchemy import Column, Integer, String, create_engine
from sqlalchemy.orm import sessionmaker, declarative_base, Session

# ================= БАЗА ДАННЫХ =================
DATABASE_URL = "sqlite:///./items.db"
engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


class Item(Base):
    __tablename__ = "items"
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, nullable=False)
    description = Column(String, default="")
    image_url = Column(String, default="")


Base.metadata.create_all(bind=engine)


# ================= PYDANTIC СХЕМЫ =================
class ItemCreate(BaseModel):
    name: str
    description: str = ""


class ItemUpdate(BaseModel):
    name: str | None = None
    description: str | None = None


class ItemResponse(BaseModel):
    id: int
    name: str
    description: str
    image_url: str

    class Config:
        from_attributes = True


# ================= ПРИЛОЖЕНИЕ =================
app = FastAPI(title="FastAPI CRUD Items")

BASE_DIR = Path(__file__).resolve().parent
STATIC_DIR = BASE_DIR / "static"
TEMPLATES_DIR = BASE_DIR / "templates"
UPLOAD_DIR = BASE_DIR / "uploads"

STATIC_DIR.mkdir(exist_ok=True)
TEMPLATES_DIR.mkdir(exist_ok=True)
UPLOAD_DIR.mkdir(exist_ok=True)

# Задание 2: статика и шаблоны
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")
app.mount("/uploads", StaticFiles(directory=str(UPLOAD_DIR)), name="uploads")
templates = Jinja2Templates(directory=str(TEMPLATES_DIR))

# Задание 3: разрешённые типы файлов
ALLOWED_TYPES = {"image/png": ".png", "image/jpeg": ".jpg", "image/jpg": ".jpg"}


# Автоматически создаём style.css и HTML-шаблоны при старте
CSS = """
* { box-sizing: border-box; }
body { font-family: system-ui, sans-serif; background:#0f1720; color:#e6edf3; margin:0; padding:2rem; }
.container { max-width: 900px; margin: 0 auto; }
h1 { color:#7cf29c; margin-bottom:1rem; }
a { color:#7cf29c; text-decoration:none; }
.btn { display:inline-block; background:#7cf29c; color:#0f1720; padding:.6rem 1.2rem;
       border-radius:8px; font-weight:700; margin-bottom:1rem; }
table { width:100%; border-collapse:collapse; background:#16202b; border-radius:12px; overflow:hidden; }
th, td { padding:.8rem; border-bottom:1px solid #2b3a4a; text-align:left; vertical-align:middle; }
th { background:#1c2a38; color:#7cf29c; }
.thumb { max-width:80px; max-height:80px; border-radius:6px; object-fit:cover; }
.actions { display:flex; gap:.6rem; align-items:center; }
.actions form { display:inline; }
button { background:#7cf29c; color:#0f1720; border:none; padding:.4rem .8rem;
         border-radius:6px; font-weight:600; cursor:pointer; }
button.danger { background:#ff8a8a; color:#3b1418; }
form.main-form { display:flex; flex-direction:column; gap:.8rem; background:#16202b;
                 padding:1.4rem; border-radius:12px; margin-bottom:1.5rem; }
input, textarea { padding:.6rem; border-radius:8px; border:1px solid #2b3a4a;
                  background:#0f1720; color:#e6edf3; font-family:inherit; }
textarea { min-height:100px; }
"""

INDEX_HTML = """
<!DOCTYPE html>
<html lang="ru">
<head>
    <meta charset="utf-8">
    <title>FastAPI CRUD — Items</title>
    <link rel="stylesheet" href="/static/style.css">
</head>
<body>
<div class="container">
    <h1>Items</h1>
    <a class="btn" href="/create">+ Создать item</a>

    {% if items %}
    <table>
        <thead>
            <tr>
                <th>ID</th><th>Название</th><th>Описание</th><th>Картинка</th><th>Действия</th>
            </tr>
        </thead>
        <tbody>
        {% for item in items %}
            <tr>
                <td>{{ item.id }}</td>
                <td>{{ item.name }}</td>
                <td>{{ item.description }}</td>
                <td>
                    {% if item.image_url %}
                        <img src="{{ item.image_url }}" class="thumb" alt="{{ item.name }}">
                    {% else %}—{% endif %}
                </td>
                <td class="actions">
                    <a href="/edit/{{ item.id }}">Изменить</a>
                    <form method="post" action="/delete/{{ item.id }}">
                        <button type="submit" class="danger">Удалить</button>
                    </form>
                </td>
            </tr>
        {% endfor %}
        </tbody>
    </table>
    {% else %}
        <p>Пока нет ни одного item.</p>
    {% endif %}
</div>
</body>
</html>
"""

FORM_HTML = """
<!DOCTYPE html>
<html lang="ru">
<head>
    <meta charset="utf-8">
    <title>{{ title }}</title>
    <link rel="stylesheet" href="/static/style.css">
</head>
<body>
<div class="container">
    <h1>{{ title }}</h1>

    <form class="main-form" method="post" action="{{ action }}" enctype="multipart/form-data">
        <label>Название
            <input type="text" name="name" required value="{{ item.name if item else '' }}">
        </label>
        <label>Описание
            <textarea name="description">{{ item.description if item else '' }}</textarea>
        </label>
        <label>Картинка (PNG / JPG)
            <input type="file" name="file" accept="image/png,image/jpeg">
        </label>
        {% if item and item.image_url %}
            <p>Текущая картинка:</p>
            <img src="{{ item.image_url }}" class="thumb">
        {% endif %}
        <button type="submit">Сохранить</button>
    </form>

    <a href="/">← Назад</a>
</div>
</body>
</html>
"""

# Записываем статику и шаблоны на диск
(STATIC_DIR / "style.css").write_text(CSS, encoding="utf-8")
(TEMPLATES_DIR / "index.html").write_text(INDEX_HTML, encoding="utf-8")
(TEMPLATES_DIR / "item_form.html").write_text(FORM_HTML, encoding="utf-8")


# ================= ЗАВИСИМОСТЬ БД =================
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


# ================= ЗАДАНИЕ 1: CRUD ДЛЯ ITEMS =================
@app.post("/items/", response_model=ItemResponse)
def create_item(item: ItemCreate, db: Session = Depends(get_db)):
    db_item = Item(name=item.name, description=item.description or "")
    db.add(db_item)
    db.commit()
    db.refresh(db_item)
    return db_item


@app.get("/items/", response_model=list[ItemResponse])
def read_items(db: Session = Depends(get_db)):
    return db.query(Item).order_by(Item.id).all()


@app.get("/items/{item_id}", response_model=ItemResponse)
def read_item(item_id: int, db: Session = Depends(get_db)):
    db_item = db.query(Item).filter(Item.id == item_id).first()
    if db_item is None:
        raise HTTPException(status_code=404, detail="Item not found")
    return db_item


@app.put("/items/{item_id}", response_model=ItemResponse)
def update_item(item_id: int, item: ItemUpdate, db: Session = Depends(get_db)):
    db_item = db.query(Item).filter(Item.id == item_id).first()
    if db_item is None:
        raise HTTPException(status_code=404, detail="Item not found")

    if item.name is not None:
        db_item.name = item.name
    if item.description is not None:
        db_item.description = item.description

    db.commit()
    db.refresh(db_item)
    return db_item


@app.delete("/items/{item_id}")
def delete_item(item_id: int, db: Session = Depends(get_db)):
    db_item = db.query(Item).filter(Item.id == item_id).first()
    if db_item is None:
        raise HTTPException(status_code=404, detail="Item not found")

    db.delete(db_item)
    db.commit()
    return {"message": "Item deleted"}


# ================= ЗАДАНИЕ 2: HTML-СТРАНИЦЫ =================
@app.get("/", response_class=HTMLResponse)
def index_page(request: Request, db: Session = Depends(get_db)):
    items = db.query(Item).order_by(Item.id).all()
    return templates.TemplateResponse(
        request=request,
        name="index.html",
        context={"items": items},
    )


@app.get("/create", response_class=HTMLResponse)
def create_page(request: Request):
    return templates.TemplateResponse(
        request=request,
        name="item_form.html",
        context={"item": None, "action": "/create", "title": "Создать item"},
    )


@app.get("/edit/{item_id}", response_class=HTMLResponse)
def edit_page(item_id: int, request: Request, db: Session = Depends(get_db)):
    item = db.query(Item).filter(Item.id == item_id).first()
    if item is None:
        raise HTTPException(status_code=404, detail="Item not found")
    return templates.TemplateResponse(
        request=request,
        name="item_form.html",
        context={"item": item, "action": f"/edit/{item_id}", "title": "Редактировать item"},
    )


# ================= ЗАДАНИЕ 3: ЗАГРУЗКА ФАЙЛА =================
def save_upload(file: UploadFile) -> str:
    if file.content_type not in ALLOWED_TYPES:
        raise HTTPException(status_code=400, detail="Разрешены только PNG и JPG файлы")

    ext = ALLOWED_TYPES[file.content_type]
    safe_name = f"{uuid.uuid4().hex}{ext}"
    dest = UPLOAD_DIR / safe_name

    with dest.open("wb") as buffer:
        shutil.copyfileobj(file.file, buffer)

    return f"/uploads/{safe_name}"


@app.post("/create")
async def create_item_with_file(
    name: str = Form(...),
    description: str = Form(""),
    file: UploadFile | None = File(None),
    db: Session = Depends(get_db),
):
    image_url = ""
    if file is not None and file.filename:
        image_url = save_upload(file)

    db_item = Item(name=name, description=description, image_url=image_url)
    db.add(db_item)
    db.commit()
    return RedirectResponse(url="/", status_code=303)


@app.post("/edit/{item_id}")
async def update_item_with_file(
    item_id: int,
    name: str = Form(...),
    description: str = Form(""),
    file: UploadFile | None = File(None),
    db: Session = Depends(get_db),
):
    db_item = db.query(Item).filter(Item.id == item_id).first()
    if db_item is None:
        raise HTTPException(status_code=404, detail="Item not found")

    db_item.name = name
    db_item.description = description

    if file is not None and file.filename:
        db_item.image_url = save_upload(file)

    db.commit()
    return RedirectResponse(url="/", status_code=303)


@app.post("/delete/{item_id}")
def delete_item_page(item_id: int, db: Session = Depends(get_db)):
    db_item = db.query(Item).filter(Item.id == item_id).first()
    if db_item is None:
        raise HTTPException(status_code=404, detail="Item not found")
    db.delete(db_item)
    db.commit()
    return RedirectResponse(url="/", status_code=303)
