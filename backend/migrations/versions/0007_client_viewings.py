"""Favorite links and viewing requests assigned to the administrator inbox."""

from alembic import op

revision = "0007"
down_revision = "0006"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        CREATE TABLE favorites (
            account_id uuid NOT NULL REFERENCES accounts(id) ON DELETE CASCADE,
            property_id uuid NOT NULL REFERENCES properties(id),
            created_at timestamptz NOT NULL DEFAULT now(),
            PRIMARY KEY (account_id, property_id)
        )
    """)
    op.execute("""
        CREATE TABLE viewing_requests (
            id uuid PRIMARY KEY,
            property_id uuid NOT NULL REFERENCES properties(id),
            property_title varchar(140) NOT NULL,
            account_id uuid REFERENCES accounts(id),
            guest_id uuid,
            idempotency_key uuid NOT NULL,
            contact_name varchar(100) NOT NULL CHECK (btrim(contact_name) <> ''),
            email varchar(254) NOT NULL,
            phone varchar(16),
            note varchar(600),
            status text NOT NULL DEFAULT 'new'
                CHECK (status IN ('new', 'in_progress', 'completed', 'cancelled')),
            created_at timestamptz NOT NULL DEFAULT now(),
            updated_at timestamptz NOT NULL DEFAULT now(),
            CHECK (num_nonnulls(account_id, guest_id) = 1),
            UNIQUE NULLS NOT DISTINCT (account_id, guest_id, idempotency_key)
        )
    """)
    op.execute("""
        CREATE UNIQUE INDEX uq_viewing_open ON viewing_requests
            (account_id, guest_id, property_id) NULLS NOT DISTINCT
            WHERE status IN ('new', 'in_progress')
    """)
    op.execute("CREATE INDEX ix_viewings_created ON viewing_requests (created_at DESC, id)")


def downgrade() -> None:
    op.drop_table("viewing_requests")
    op.drop_table("favorites")
