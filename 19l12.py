from contextlib import asynccontextmanager

import redis.asyncio as redis
from fastapi import FastAPI
from fastapi.responses import HTMLResponse


# Подключение к Redis
redis_client = redis.Redis(
    host="localhost",
    port=6379,
    db=0,
    decode_responses=True
)


# Логика Redis
class RedisService:

    @staticmethod
    async def increment_visits():
        return await redis_client.incr("visits")

    @staticmethod
    async def get_visits():
        visits = await redis_client.get("visits")
        return int(visits) if visits else 0


# Запуск FastAPI
@asynccontextmanager
async def lifespan(app: FastAPI):
    yield
    await redis_client.aclose()


app = FastAPI(lifespan=lifespan)


# Главная страница
@app.get("/", response_class=HTMLResponse)
async def home():
    await RedisService.increment_visits()

    return """
    <!DOCTYPE html>
    <html lang="ru">
    <head>
        <meta charset="UTF-8">
        <title>Счётчик посещений</title>
    </head>
    <body>
        <h1>Счётчик посещений</h1>
        <h2>Количество посещений: <span id="visits">Загрузка...</span></h2>

        <script>
            async function getVisits() {
                const response = await fetch('/visits');
                const data = await response.json();

                document.getElementById('visits').textContent = data.visits;
            }

            getVisits();
        </script>
    </body>
    </html>
    """


# Получение количества посещений
@app.get("/visits")
async def get_visits():
    visits = await RedisService.get_visits()
    return {"visits": visits}
