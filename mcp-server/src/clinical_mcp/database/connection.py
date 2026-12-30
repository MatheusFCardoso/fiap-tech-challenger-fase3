from contextlib import asynccontextmanager

import psycopg
from psycopg.rows import dict_row


@asynccontextmanager
async def snapshot():
    connection = await psycopg.AsyncConnection.connect(
        connect_timeout=4, row_factory=dict_row,
        options="-c statement_timeout=4000 -c timezone=UTC",
    )
    async with connection:
        await connection.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
        yield connection
