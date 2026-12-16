import os
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from psycopg.conninfo import make_conninfo
from psycopg_pool import AsyncConnectionPool


@asynccontextmanager
async def database(schema: str, tables: str) -> AsyncIterator[AsyncConnectionPool]:
    """Open a connection pool for one service's schema, creating its tables if needed."""
    conninfo = make_conninfo(
        host=os.getenv("POSTGRES_HOST", "localhost"),
        dbname="cleanlogs",
        user="cleanlogs",
        password=os.getenv("POSTGRES_PASSWORD", "cleanlogs"),
        options=f"-c search_path={schema}",
    )
    async with AsyncConnectionPool(conninfo, min_size=1, max_size=5) as pool:
        async with pool.connection() as connection:
            await connection.execute(f"CREATE SCHEMA IF NOT EXISTS {schema}")
            await connection.execute(tables)
        yield pool
