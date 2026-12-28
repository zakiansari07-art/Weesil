"""Add append-only procurement audit events."""

import sqlalchemy as sa
from alembic import op

revision = "0018_procurement_audit"
down_revision = "0017_document_screening"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "procurement_audit_events",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("tenant_id", sa.Uuid(), nullable=False),
        sa.Column("actor_id", sa.Uuid(), nullable=False),
        sa.Column("purchase_order_id", sa.Uuid(), nullable=False),
        sa.Column("purchase_order_number", sa.String(100), nullable=False),
        sa.Column("event_type", sa.String(40), nullable=False),
        sa.Column("details", sa.JSON(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.CheckConstraint(
            "event_type IN ('purchase_order_deleted')",
            name="ck_procurement_audit_events_event_type",
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id"],
            ["tenants.id"],
            name="fk_procurement_audit_events_tenant_id_tenants",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id", "actor_id"],
            ["memberships.tenant_id", "memberships.user_id"],
            name="fk_procurement_audit_events_tenant_actor",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_procurement_audit_events_tenant_created",
        "procurement_audit_events",
        ["tenant_id", "created_at"],
    )
    op.execute(
        """
        CREATE OR REPLACE FUNCTION prevent_procurement_audit_mutation()
        RETURNS TRIGGER AS $$
        BEGIN
            RAISE EXCEPTION 'procurement_audit_events are append-only';
        END;
        $$ LANGUAGE plpgsql;
        """
    )
    op.execute(
        """
        CREATE TRIGGER procurement_audit_events_append_only
        BEFORE UPDATE OR DELETE ON procurement_audit_events
        FOR EACH ROW EXECUTE FUNCTION prevent_procurement_audit_mutation();
        """
    )
    op.execute(
        """
        CREATE TRIGGER procurement_audit_events_append_only_no_truncate
        BEFORE TRUNCATE ON procurement_audit_events
        FOR EACH STATEMENT EXECUTE FUNCTION prevent_procurement_audit_mutation();
        """
    )


def downgrade() -> None:
    op.execute(
        "DROP TRIGGER procurement_audit_events_append_only_no_truncate ON procurement_audit_events"
    )
    op.execute("DROP TRIGGER procurement_audit_events_append_only ON procurement_audit_events")
    op.execute("DROP FUNCTION prevent_procurement_audit_mutation()")
    op.drop_index(
        "ix_procurement_audit_events_tenant_created", table_name="procurement_audit_events"
    )
    op.drop_table("procurement_audit_events")
