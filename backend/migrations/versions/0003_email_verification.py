"""Store one-time account tokens and track SMTP attempts."""

from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        CREATE TABLE account_tokens (
            id uuid PRIMARY KEY,
            account_id uuid NOT NULL REFERENCES accounts ON DELETE CASCADE,
            purpose text NOT NULL CHECK (purpose IN
                ('email_verification', 'password_reset', 'staff_invitation', 'email_change')),
            target_email varchar(254),
            security_version bigint NOT NULL CHECK (security_version >= 0),
            token_hash bytea UNIQUE CHECK (octet_length(token_hash) = 32),
            created_at timestamptz NOT NULL,
            operation_expires_at timestamptz NOT NULL,
            issued_at timestamptz,
            expires_at timestamptz,
            used_at timestamptz,
            revoked_at timestamptz,
            delivery_state text NOT NULL DEFAULT 'queued' CHECK (delivery_state IN
                ('queued', 'sending', 'sent', 'failed', 'cancelled')),
            delivery_attempt integer NOT NULL DEFAULT 0 CHECK (delivery_attempt >= 0),
            CHECK ((purpose = 'email_change') = (target_email IS NOT NULL)),
            CHECK ((token_hash IS NULL) = (issued_at IS NULL)),
            CHECK ((token_hash IS NULL) = (expires_at IS NULL)),
            CHECK (created_at < operation_expires_at),
            CHECK (issued_at < expires_at AND expires_at <= operation_expires_at)
        )
    """)
    op.execute("""
        CREATE UNIQUE INDEX uq_account_tokens_open_purpose ON account_tokens (account_id, purpose)
        WHERE used_at IS NULL AND revoked_at IS NULL
    """)
    op.create_index("ix_account_tokens_account", "account_tokens", ["account_id"])
    op.create_index("ix_account_tokens_deadline", "account_tokens", ["operation_expires_at"])
    op.create_index("ix_accounts_pending_expiry", "accounts", ["pending_expires_at"])

    # No FK cascade: an ambiguous SMTP attempt must survive account/token deletion.
    op.execute("""
        CREATE TABLE security_mail_attempts (
            id uuid PRIMARY KEY,
            account_id uuid NOT NULL,
            started_at timestamptz NOT NULL
        )
    """)
    op.create_index("ix_security_mail_attempts_account", "security_mail_attempts", ["account_id"])

    op.execute("""
        ALTER TABLE accounts ADD COLUMN pending_verification_id uuid,
        ADD COLUMN pending_verification_previous_id uuid,
        ADD CONSTRAINT ck_accounts_pending_verification CHECK (
            (pending_verification_id IS NULL AND pending_verification_previous_id IS NULL) OR
            (pending_verification_id IS NOT NULL AND pending_verification_previous_id IS NOT NULL
                AND pending_change_id IS NOT NULL AND applied_change_id IS NOT NULL
                AND status = 'pending' AND role = 'client')
        )
    """)


def downgrade() -> None:
    op.execute("""
        ALTER TABLE accounts DROP CONSTRAINT ck_accounts_pending_verification,
        DROP COLUMN pending_verification_id, DROP COLUMN pending_verification_previous_id
    """)
    op.drop_table("security_mail_attempts")
    op.drop_index("ix_accounts_pending_expiry", table_name="accounts")
    op.drop_table("account_tokens")
