"""loyalty working values

Turns the loyalty programme on: 5% bonus, up to 30% of the food paid with
points, discount tiers 5/15/30 completed orders -> 3/5/10%, premium on sale.
New databases get these as column defaults; an existing settings row is updated.

Revision ID: b5d1c2e3f4a5
Revises: a477ece0b4b9
Create Date: 2026-12-05 12:00:00

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "b5d1c2e3f4a5"
down_revision: Union[str, Sequence[str], None] = "a477ece0b4b9"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

TIERS = "'[[5, 3], [15, 5], [30, 10]]'::jsonb"


def upgrade() -> None:
    op.alter_column("settings", "bonus_percent", server_default="5")
    op.alter_column("settings", "bonus_max_share", server_default="0.30")
    op.alter_column("settings", "discount_tiers", server_default=sa.text(TIERS))
    op.alter_column("settings", "premium_enabled", server_default=sa.text("true"))
    op.execute(
        f"UPDATE settings SET bonus_percent = 5, bonus_max_share = 0.30, "
        f"discount_tiers = {TIERS}, premium_enabled = true"
    )


def downgrade() -> None:
    op.alter_column("settings", "bonus_percent", server_default="0")
    op.alter_column("settings", "bonus_max_share", server_default="0")
    op.alter_column("settings", "discount_tiers", server_default=sa.text("'[]'::jsonb"))
    op.alter_column("settings", "premium_enabled", server_default=sa.text("false"))
    op.execute(
        "UPDATE settings SET bonus_percent = 0, bonus_max_share = 0, "
        "discount_tiers = '[]'::jsonb, premium_enabled = false"
    )
