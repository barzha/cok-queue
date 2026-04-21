"""001_initial — створення таблиць users та appointments
 
Revision ID: 001
Revises: 
Create Date: 2024-01-01 00:00:00
"""
from alembic import op
import sqlalchemy as sa
 
revision = "001"
down_revision = None
branch_labels = None
depends_on = None
 
 
def upgrade() -> None:
    # ── users ──────────────────────────────────────────────────────────────
    op.create_table(
        "users",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("telegram_id", sa.BigInteger(), nullable=True),
        sa.Column("telegram_username", sa.String(64), nullable=True),
        sa.Column("viber_id", sa.String(64), nullable=True),
        sa.Column("viber_name", sa.String(128), nullable=True),
        sa.Column("phone", sa.String(20), nullable=True),
        sa.Column("full_name", sa.String(256), nullable=True),
        sa.Column("is_blocked", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_users_telegram_id", "users", ["telegram_id"], unique=True)
    op.create_index("ix_users_viber_id", "users", ["viber_id"], unique=True)
    op.create_index("ix_users_phone", "users", ["phone"])
 
    # ── enums ──────────────────────────────────────────────────────────────
    appointment_status = sa.Enum(
        "pending", "confirmed", "cancelled", "missed", "completed",
        name="appointment_status",
    )
    platform_enum = sa.Enum("telegram", "viber", name="platform")
 
    # ── appointments ───────────────────────────────────────────────────────
    op.create_table(
        "appointments",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("user_id", sa.BigInteger(), nullable=False),
        sa.Column("phone", sa.String(20), nullable=False),
        sa.Column("service_group_id", sa.String(64), nullable=False),
        sa.Column("service_group_name", sa.String(256), nullable=False),
        sa.Column("appointment_date", sa.Date(), nullable=False),
        sa.Column("appointment_time", sa.Time(), nullable=False),
        sa.Column("ticket_number", sa.String(32), nullable=True),
        sa.Column("queue_booking_id", sa.String(64), nullable=True),
        sa.Column("status", appointment_status, nullable=False, server_default="pending"),
        sa.Column("platform", platform_enum, nullable=False),
        sa.Column("cancel_reason", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("phone", "appointment_date", name="uq_phone_date"),
        sa.UniqueConstraint("queue_booking_id"),
    )
    op.create_index("ix_appointments_user_id", "appointments", ["user_id"])
    op.create_index("ix_appointments_phone", "appointments", ["phone"])
    op.create_index("ix_appointments_status", "appointments", ["status"])
 
 
def downgrade() -> None:
    op.drop_table("appointments")
    op.drop_table("users")
    sa.Enum(name="appointment_status").drop(op.get_bind())
    sa.Enum(name="platform").drop(op.get_bind())