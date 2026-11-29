"""sessions and shopping settings

Revision ID: 0002
Revises: 0001
Create Date: 2026-11-28 00:00:00+00:00
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "0002"
down_revision: Union[str, None] = "0001"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "sessions",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("token_hash", sa.String(length=64), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name=op.f("fk_sessions_user_id_users"), ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_sessions")),
        sa.UniqueConstraint("token_hash", name=op.f("uq_sessions_token_hash")),
    )
    with op.batch_alter_table("sessions", schema=None) as batch_op:
        batch_op.create_index(batch_op.f("ix_sessions_user_id"), ["user_id"], unique=False)

    op.create_table(
        "shopping_settings",
        sa.Column("profile_id", sa.Integer(), autoincrement=False, nullable=False),
        sa.Column("street", sa.String(length=128), nullable=False),
        sa.Column("city", sa.String(length=128), nullable=False),
        sa.Column("district", sa.String(length=128), nullable=False),
        sa.Column("postal_code", sa.String(length=16), nullable=True),
        sa.Column("country_code", sa.String(length=2), nullable=False),
        sa.Column("latitude", sa.Float(), nullable=True),
        sa.Column("longitude", sa.Float(), nullable=True),
        sa.Column("delivery_notes", sa.Text(), nullable=True),
        sa.Column(
            "purchase_mode",
            sa.Enum(
                "delivery",
                "pickup",
                "both",
                name="purchase_mode",
                native_enum=False,
                length=16,
                create_constraint=True,
            ),
            nullable=False,
        ),
        sa.Column("search_radius_km", sa.Float(), nullable=False),
        sa.Column("preferred_stores", sa.JSON(), nullable=False),
        sa.Column("excluded_stores", sa.JSON(), nullable=False),
        sa.Column("max_stores", sa.Integer(), nullable=False),
        sa.Column("min_net_saving_for_extra_store", sa.Numeric(precision=10, scale=2), nullable=False),
        sa.Column("include_delivery_fee", sa.Boolean(), nullable=False),
        sa.Column("include_minimum_order_cost", sa.Boolean(), nullable=False),
        sa.Column("include_travel_cost", sa.Boolean(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("max_stores >= 1", name=op.f("ck_shopping_settings_max_stores_min")),
        sa.CheckConstraint(
            "search_radius_km > 0", name=op.f("ck_shopping_settings_search_radius_positive")
        ),
        sa.ForeignKeyConstraint(
            ["profile_id"],
            ["profiles.id"],
            name=op.f("fk_shopping_settings_profile_id_profiles"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("profile_id", name=op.f("pk_shopping_settings")),
    )


def downgrade() -> None:
    op.drop_table("shopping_settings")
    with op.batch_alter_table("sessions", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_sessions_user_id"))
    op.drop_table("sessions")
