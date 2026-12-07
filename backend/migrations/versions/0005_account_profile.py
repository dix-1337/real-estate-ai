"""Support durable password and confirmed email changes."""

from alembic import op

revision = "0005"
down_revision = "0004"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        ALTER TABLE accounts
        ADD COLUMN pending_profile_session_id uuid,
        ADD COLUMN pending_password_hash text,
        ADD COLUMN pending_email_token_id uuid,
        ADD COLUMN pending_email varchar(254) UNIQUE,
        ADD CONSTRAINT ck_accounts_pending_profile CHECK (
            (pending_profile_session_id IS NULL AND pending_password_hash IS NULL
                AND pending_email_token_id IS NULL AND pending_email IS NULL)
            OR (pending_profile_session_id IS NOT NULL AND pending_change_id IS NOT NULL
                AND applied_change_id IS NOT NULL AND status = 'active'
                AND pending_reset_token_id IS NULL
                AND ((pending_password_hash IS NOT NULL AND pending_email_token_id IS NULL
                        AND pending_email IS NULL)
                    OR (pending_password_hash IS NULL AND pending_email_token_id IS NOT NULL
                        AND pending_email IS NOT NULL)))
        )
    """)
    op.execute("""
        CREATE TABLE email_change_notices (
            id uuid PRIMARY KEY,
            account_id uuid NOT NULL REFERENCES accounts(id) ON DELETE CASCADE,
            recipient varchar(254) NOT NULL,
            expires_at timestamptz NOT NULL
        )
    """)
    op.execute("CREATE INDEX ix_email_change_notices_account ON email_change_notices (account_id)")
    op.execute("CREATE INDEX ix_email_change_notices_expires ON email_change_notices (expires_at)")


def downgrade() -> None:
    op.execute("""
        DO $$
        BEGIN
            IF EXISTS (SELECT 1 FROM accounts WHERE pending_profile_session_id IS NOT NULL) THEN
                RAISE EXCEPTION 'Finish pending profile changes before downgrading';
            END IF;
        END
        $$
    """)
    op.execute("DROP TABLE email_change_notices")
    op.execute("""
        ALTER TABLE accounts DROP CONSTRAINT ck_accounts_pending_profile,
        DROP COLUMN pending_profile_session_id, DROP COLUMN pending_password_hash,
        DROP COLUMN pending_email_token_id, DROP COLUMN pending_email
    """)
