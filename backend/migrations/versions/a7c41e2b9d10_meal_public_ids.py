"""opaque public ids for meals and meal items (no data removed)

Adds `public_id` to `meals` and `meal_items`, fills it for existing rows, then makes it NOT NULL + UNIQUE.
The integer primary keys stay as internal keys; the API exposes only `public_id`.

Revision ID: a7c41e2b9d10
Revises: 20302bdfc9ab
Create Date: 2026-11-15 06:05:00
"""
import secrets

import sqlalchemy as sa
from alembic import op

revision = "a7c41e2b9d10"
down_revision = "20302bdfc9ab"
branch_labels = None
depends_on = None

TABLES = ("meals", "meal_items")


def upgrade() -> None:
    conn = op.get_bind()
    for t in TABLES:
        op.add_column(t, sa.Column("public_id", sa.String(length=16), nullable=True))
        ids = [r[0] for r in conn.execute(sa.text(f"SELECT id FROM {t} WHERE public_id IS NULL"))]
        used: set[str] = set()
        for i in ids:
            pid = secrets.token_urlsafe(9)
            while pid in used:
                pid = secrets.token_urlsafe(9)
            used.add(pid)
            conn.execute(sa.text(f"UPDATE {t} SET public_id = :p WHERE id = :i"), {"p": pid, "i": i})
        op.alter_column(t, "public_id", existing_type=sa.String(length=16), nullable=False)
        op.create_index(f"ix_{t}_public_id", t, ["public_id"], unique=True)


def downgrade() -> None:
    for t in TABLES:
        op.drop_index(f"ix_{t}_public_id", table_name=t)
        op.drop_column(t, "public_id")
