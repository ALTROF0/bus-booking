"""Add manual payment, document review, route stops, and trip locations.

Revision ID: 4f9c2a7b1d6e
Revises: 71bc945a6de2
Create Date: 2026-12-01 10:00:00
"""
from alembic import op
import sqlalchemy as sa


revision = "4f9c2a7b1d6e"
down_revision = "71bc945a6de2"
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table("operators", schema=None) as batch_op:
        batch_op.add_column(sa.Column("license_document_filename", sa.String(length=100), nullable=True))
        batch_op.add_column(
            sa.Column(
                "license_review_status",
                sa.String(length=20),
                nullable=False,
                server_default="not_submitted",
            )
        )
        batch_op.add_column(sa.Column("payment_method", sa.String(length=20), nullable=True))
        batch_op.add_column(sa.Column("payment_account_name", sa.String(length=120), nullable=True))
        batch_op.add_column(sa.Column("payment_account_number", sa.String(length=100), nullable=True))
        batch_op.add_column(sa.Column("payment_instructions", sa.String(length=500), nullable=True))

    op.create_table(
        "drivers",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("operator_id", sa.Integer(), nullable=False),
        sa.Column("full_name", sa.String(length=120), nullable=False),
        sa.Column("phone", sa.String(length=30), nullable=False),
        sa.Column("license_number", sa.String(length=80), nullable=False),
        sa.Column("license_document_filename", sa.String(length=100), nullable=False),
        sa.Column("review_status", sa.String(length=20), nullable=False, server_default="pending"),
        sa.ForeignKeyConstraint(["operator_id"], ["operators.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("license_number", name="uq_driver_license_number"),
    )
    op.create_index("ix_drivers_operator_id", "drivers", ["operator_id"])

    with op.batch_alter_table("trips", schema=None) as batch_op:
        batch_op.add_column(sa.Column("driver_id", sa.Integer(), nullable=True))
        batch_op.create_foreign_key(
            "fk_trips_driver_id_drivers",
            "drivers",
            ["driver_id"],
            ["id"],
        )

    op.create_table(
        "route_stops",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("route_id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("sequence", sa.Integer(), nullable=False),
        sa.Column("latitude", sa.Float(), nullable=False),
        sa.Column("longitude", sa.Float(), nullable=False),
        sa.ForeignKeyConstraint(["route_id"], ["routes.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_route_stops_route_id", "route_stops", ["route_id"])

    with op.batch_alter_table("bookings", schema=None) as batch_op:
        batch_op.add_column(sa.Column("pickup_stop_id", sa.Integer(), nullable=True))
        batch_op.add_column(sa.Column("dropoff_stop_id", sa.Integer(), nullable=True))
        batch_op.create_foreign_key(
            "fk_bookings_pickup_stop_id_route_stops",
            "route_stops",
            ["pickup_stop_id"],
            ["id"],
        )
        batch_op.create_foreign_key(
            "fk_bookings_dropoff_stop_id_route_stops",
            "route_stops",
            ["dropoff_stop_id"],
            ["id"],
        )

    with op.batch_alter_table("payments", schema=None) as batch_op:
        batch_op.add_column(sa.Column("proof_filename", sa.String(length=100), nullable=True))
        batch_op.add_column(sa.Column("operator_note", sa.String(length=255), nullable=True))
        batch_op.add_column(sa.Column("confirmed_by_operator_id", sa.Integer(), nullable=True))
        batch_op.create_foreign_key(
            "fk_payments_confirmed_by_operator_id_operators",
            "operators",
            ["confirmed_by_operator_id"],
            ["id"],
        )

    op.create_table(
        "trip_locations",
        sa.Column("trip_id", sa.Integer(), nullable=False),
        sa.Column("latitude", sa.Float(), nullable=False),
        sa.Column("longitude", sa.Float(), nullable=False),
        sa.Column("accuracy_m", sa.Float(), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("is_sharing", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.ForeignKeyConstraint(["trip_id"], ["trips.id"]),
        sa.PrimaryKeyConstraint("trip_id"),
    )


def downgrade():
    op.drop_table("trip_locations")
    with op.batch_alter_table("payments", schema=None) as batch_op:
        batch_op.drop_constraint("fk_payments_confirmed_by_operator_id_operators", type_="foreignkey")
        batch_op.drop_column("confirmed_by_operator_id")
        batch_op.drop_column("operator_note")
        batch_op.drop_column("proof_filename")
    with op.batch_alter_table("bookings", schema=None) as batch_op:
        batch_op.drop_constraint("fk_bookings_dropoff_stop_id_route_stops", type_="foreignkey")
        batch_op.drop_constraint("fk_bookings_pickup_stop_id_route_stops", type_="foreignkey")
        batch_op.drop_column("dropoff_stop_id")
        batch_op.drop_column("pickup_stop_id")
    op.drop_index("ix_route_stops_route_id", table_name="route_stops")
    op.drop_table("route_stops")
    op.drop_index("ix_drivers_operator_id", table_name="drivers")
    with op.batch_alter_table("trips", schema=None) as batch_op:
        batch_op.drop_constraint("fk_trips_driver_id_drivers", type_="foreignkey")
        batch_op.drop_column("driver_id")
    op.drop_table("drivers")
    with op.batch_alter_table("operators", schema=None) as batch_op:
        batch_op.drop_column("payment_instructions")
        batch_op.drop_column("payment_account_number")
        batch_op.drop_column("payment_account_name")
        batch_op.drop_column("payment_method")
        batch_op.drop_column("license_review_status")
        batch_op.drop_column("license_document_filename")
