from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from src.db.psqldb import psql_connect

db_router = APIRouter(
    prefix="/api/db"
)

@db_router.get("/fetch_days")
async def get_saved_days(conn=Depends(psql_connect)):
    row = await conn.fetchrow("SELECT * FROM saved_days")
    if row is None:
        raise 

    return row

@db_router.post("/save_day")
async def save_day(day: str, conn=Depends(psql_connect)):
    row = await conn.fetchrow(
        "INSERT INTO saved_days (day) VALUES ($1) RETURNING *",
        day
    )