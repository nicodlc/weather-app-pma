import asyncpg
from fastapi import Request

async def psql_connect(db_src: str) -> asyncpg.Pool:
    return await asyncpg.create_pool(dsn=db_src)

async def psql_close(pool: asyncpg.Pool) -> None:
    await pool.close()

async def get_conn(request: Request):
    async with request.app.state.pool.acquire() as conn:
        yield conn
