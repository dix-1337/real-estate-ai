"""Bind an interrupted password reset to the token and chosen password."""

from alembic import op

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        ALTER TABLE accounts ADD COLUMN pending_reset_token_id uuid,
        ADD COLUMN pending_reset_password_hash text,
        ADD CONSTRAINT ck_accounts_pending_reset CHECK (
            (pending_reset_token_id IS NULL AND pending_reset_password_hash IS NULL) OR
            (pending_reset_token_id IS NOT NULL AND pending_reset_password_hash IS NOT NULL
                AND pending_change_id IS NOT NULL AND applied_change_id IS NOT NULL
                AND status = 'active')
        )
    """)


def downgrade() -> None:
    op.execute("""
        ALTER TABLE accounts DROP CONSTRAINT ck_accounts_pending_reset,
        DROP COLUMN pending_reset_token_id, DROP COLUMN pending_reset_password_hash
    """)
