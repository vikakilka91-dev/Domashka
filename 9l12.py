import redis
from fastapi import FastAPI
from fastapi.responses import HTMLResponse

app = FastAPI()

# Подключение к Redis
try:
    r = redis.Redis(
        host="localhost",
        port=6379,
        db=0,
        decode_responses=True
    )

    r.ping()
    redis_status = True

except redis.RedisError:
    redis_status = False


@app.get("/", response_class=HTMLResponse)
async def home():
    if redis_status:
        status = "Redis подключён ✅"
        color = "green"
    else:
        status = "Redis недоступен ❌"
        color = "red"

    return f"""
    <!DOCTYPE html>
    <html lang="ru">
    <head>
        <meta charset="UTF-8">
        <title>Redis + FastAPI</title>
        <style>
            body {{
                font-family: Arial, sans-serif;
                background: #222;
                color: white;
                text-align: center;
                padding-top: 100px;
            }}

            .status {{
                color: {color};
                font-size: 30px;
                font-weight: bold;
            }}
        </style>
    </head>
    <body>
        <h1>Подключение Redis к FastAPI</h1>
        <p>Статус подключения:</p>
        <div class="status">{status}</div>
    </body>
    </html>
    """


@app.get("/check")
async def check_redis():
    try:
        r.ping()
        return {
            "status": "Redis подключён",
            "connected": True
        }
    except redis.RedisError:
        return {
            "status": "Redis недоступен",
            "connected": False
        }


# Запуск: uvicorn main:app --reload
