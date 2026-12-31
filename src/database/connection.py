"""
CreditIQ — PostgreSQL Connection Manager
"""

import os
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL


ROOT = Path(__file__).resolve().parents[2]

load_dotenv(ROOT / ".env.database", interpolate=False)


def get_engine():

    url = URL.create(
        drivername="postgresql+psycopg",
        username=os.environ["DB_USER"],
        password=os.environ["DB_PASSWORD"],
        host=os.environ["DB_HOST"],
        port=int(os.environ["DB_PORT"]),
        database=os.environ["DB_NAME"]
    )

    return create_engine(
        url,
        pool_pre_ping=True,
        pool_size=5,
        max_overflow=10,
        pool_recycle=1800
    )


def test_connection():

    engine = get_engine()

    try:

        with engine.connect() as conn:

            result = conn.execute(text("""
                SELECT
                    current_database() AS database,
                    current_user AS username,
                    current_setting('port') AS port,
                    version() AS server_version
            """)).mappings().one()

            print("\nCREDITIQ DATABASE CONNECTION")
            print("=" * 60)

            for key, value in result.items():
                print(f"{key:20}: {value}")

            print("\nConnection successful.")

    finally:
        engine.dispose()


if __name__ == "__main__":
    test_connection()
