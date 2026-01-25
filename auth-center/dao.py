from models import DbUser
import asyncpg
from asyncpg import Pool, Connection
from fastapi import FastAPI, Request, HTTPException, Depends
from contextlib import asynccontextmanager




# im too lazy to waste time for env again
DATABASE_URL = "postgresql://postgres:random_password2@auth_postgres:5432/users"
# создаем пул подключений к БД для эфективного использования конектов к БД
db_pool: Pool | None = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Функция жизненного цикла приложения: 
    создает пул при старте и закрывает при остановке.
    """
    global db_pool
    db_pool = await asyncpg.create_pool(DATABASE_URL, min_size=1, max_size=20) # Настройка пула
    yield
    if db_pool:
        await db_pool.close()

async def get_db_conn(request: Request) -> Connection:
    # app.state.pool доступен через объект request, 
    # если вы используете app.state в функции lifespan
    global db_pool
    if db_pool is None:
        raise HTTPException(status_code=503, detail="Database connection pool not available")
        
    # async with гарантирует возврат соединения в пул после завершения запроса (yield)
    async with db_pool.acquire() as conn:
        # плюсы реализовывать через транзакции:
        # один запрос - одна транзация, которая в случае ошибке откатывается
        # минусы: доп нагрузка на сеть, ухудшения DB performance
        tr = conn.transaction()
        try:
            await tr.start()
            yield conn  # Предоставляем соединение
            await tr.commit()
        except Exception as e:
            # Обработка ошибок при коммите/роллбэке (если вы используете транзакции здесь)
            await tr.rollback()
            print("DB error. Rollback was called.")
            print("An error occurred:", e) 
            raise  HTTPException(status_code=500, detail="Database error")
        finally:
            # Соединение автоматически возвращается в пул после выхода из async with блока
            pass 



class Pgdao:
    def __init__(self, conn: asyncpg.Connection):
        self.conn = conn    
    
    def __del__(self):
        self.conn.close()

    def add_user(self, 
                 username: str,
                 email: str,
                 password_hash: str,
                 totp_secret: str,
                 first_name: str,
                 last_name: str):
        with self.conn.cursor() as cursor:
            cursor.execute("""INSERT INTO users (username, email, password_hash, totp_secret, first_name, last_name)
                              VALUES(%s, %s, %s, %s, %s, %s) RETURNING id""",
                            (username,
                            email,
                            password_hash,
                            totp_secret,
                            first_name,
                            last_name))
            id = cursor.fetchone()
            print(f"Created user {username} with id {id}")

    # вообще в postgres можно унести хеш в БД (pgcrypto), и возможно так было бы даже лучше...
    async def get_user(self, username: str) -> DbUser:
        result = await self.conn.fetchrow("""SELECT
                                id,
                                username,
                                email,
                                password_hash,
                                totp_secret,
                                first_name,
                                last_name,
                                is_active
                              FROM USERS
                              WHERE username = $1 """, username)
        if result is None:
            return None
        return DbUser(**dict(result))

def get_users_dao(conn: Connection = Depends(get_db_conn)) -> Pgdao:
    return Pgdao(conn)