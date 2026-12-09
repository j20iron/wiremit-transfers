import os

import psycopg
from psycopg.rows import dict_row


def get_connection():
    """Open a connection using settings from environment variables."""
    return psycopg.connect(
        host=os.getenv("POSTGRES_HOST", "localhost"),
        port=os.getenv("POSTGRES_PORT", "5432"),
        dbname=os.getenv("POSTGRES_DB", "transfers"),
        user=os.getenv("POSTGRES_USER", "wiremit"),
        password=os.getenv("POSTGRES_PASSWORD", ""),
        row_factory=dict_row,
        connect_timeout=3,
    )
