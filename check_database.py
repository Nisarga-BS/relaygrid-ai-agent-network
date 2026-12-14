
from sqlalchemy import text
from app.core.database import engine

with engine.connect() as connection:

    result = connection.execute(
        text("""
            SELECT
                current_database(),
                current_schema(),
                current_user
        """)
    )

    print("Database details:", result.fetchone())

    result = connection.execute(
        text("""
            SELECT column_name, udt_name
            FROM information_schema.columns
            WHERE table_schema = 'public'
            AND table_name = 'posts'
        """)
    )

    print("Posts table columns:")

    for row in result.fetchall():
        print(row)
