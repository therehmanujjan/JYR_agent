"""Initial migration - create all tables

Revision ID: 001_initial
Revises: 
Create Date: 2025-12-12 00:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic
revision: str = "001_initial"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Create all initial tables."""
    # Create clients table
    op.create_table(
        "clients",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("wa_number", sa.String(), nullable=False),
        sa.Column("name", sa.String(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("wa_number"),
    )

    # Create junkyard_reps table
    op.create_table(
        "junkyard_reps",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("wa_number", sa.String(), nullable=False),
        sa.Column("name", sa.String(), nullable=True),
        sa.Column("yard_name", sa.String(), nullable=True),
        sa.Column("location", sa.String(), nullable=True),
        sa.Column("makes", sa.ARRAY(sa.String()), nullable=True),
        sa.Column("active", sa.Boolean(), nullable=False, server_default="true"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("wa_number"),
    )

    # Create requests table
    op.create_table(
        "requests",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("client_id", sa.Integer(), nullable=False),
        sa.Column("car_make", sa.String(), nullable=True),
        sa.Column("car_model", sa.String(), nullable=True),
        sa.Column("year", sa.Integer(), nullable=True),
        sa.Column("part_description", sa.Text(), nullable=True),
        sa.Column("transmission_type", sa.String(), nullable=True),
        sa.Column("extra_notes", sa.Text(), nullable=True),
        sa.Column("status", sa.String(), nullable=False, server_default="NEW"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "status IN ('NEW', 'COLLECTING_OFFERS', 'NEGOTIATING', 'COMPLETED', 'CANCELLED')"
        ),
        sa.ForeignKeyConstraint(["client_id"], ["clients.id"]),
        sa.PrimaryKeyConstraint("id"),
    )

    # Create offers table
    op.create_table(
        "offers",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("request_id", sa.Integer(), nullable=False),
        sa.Column("junkyard_rep_id", sa.Integer(), nullable=False),
        sa.Column("price", sa.Numeric(10, 2), nullable=True),
        sa.Column("currency", sa.String(), nullable=True, server_default="USD"),
        sa.Column("condition", sa.String(), nullable=True),
        sa.Column("mileage", sa.Integer(), nullable=True),
        sa.Column("warranty", sa.String(), nullable=True),
        sa.Column("photo_urls", sa.ARRAY(sa.String()), nullable=True),
        sa.Column("status", sa.String(), nullable=False, server_default="PENDING_CLIENT"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "status IN ('PENDING_CLIENT', 'CLIENT_SELECTED', 'REJECTED', 'ACCEPTED', 'LOST')"
        ),
        sa.ForeignKeyConstraint(["request_id"], ["requests.id"]),
        sa.ForeignKeyConstraint(["junkyard_rep_id"], ["junkyard_reps.id"]),
        sa.PrimaryKeyConstraint("id"),
    )

    # Create negotiations table
    op.create_table(
        "negotiations",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("offer_id", sa.Integer(), nullable=False),
        sa.Column("client_last_offer", sa.Numeric(10, 2), nullable=True),
        sa.Column("jyr_last_offer", sa.Numeric(10, 2), nullable=True),
        sa.Column("final_price", sa.Numeric(10, 2), nullable=True),
        sa.Column("status", sa.String(), nullable=False, server_default="ONGOING"),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("status IN ('ONGOING', 'AGREED', 'CANCELLED')"),
        sa.ForeignKeyConstraint(["offer_id"], ["offers.id"]),
        sa.PrimaryKeyConstraint("id"),
    )


def downgrade() -> None:
    """Drop all tables."""
    op.drop_table("negotiations")
    op.drop_table("offers")
    op.drop_table("requests")
    op.drop_table("junkyard_reps")
    op.drop_table("clients")
