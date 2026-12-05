"""Create identity accounts, sessions, rate limits and security audit."""

from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        CREATE TABLE accounts (
            id uuid PRIMARY KEY,
            email varchar(254) UNIQUE NOT NULL,
            password_hash text,
            role text NOT NULL CHECK (role IN ('client', 'agent', 'admin')),
            status text NOT NULL CHECK (status IN ('pending', 'active', 'blocked', 'deleting')),
            email_verified_at timestamptz,
            first_name varchar(100),
            last_name varchar(100),
            phone varchar(16),
            consent_version varchar(64),
            consented_at timestamptz,
            security_version bigint NOT NULL DEFAULT 0 CHECK (security_version >= 0),
            applied_change_id uuid,
            pending_change_id uuid,
            created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
            updated_at timestamptz NOT NULL DEFAULT clock_timestamp(),
            pending_expires_at timestamptz,
            CHECK ((consent_version IS NULL) = (consented_at IS NULL)),
            CHECK (status <> 'active' OR
                   (password_hash IS NOT NULL AND email_verified_at IS NOT NULL)),
            CHECK (status <> 'pending' OR
                   (email_verified_at IS NULL AND pending_expires_at IS NOT NULL AND
                   ((role = 'client') = (password_hash IS NOT NULL)))),
            CHECK (status <> 'deleting' OR role = 'client')
        )
    """)
    op.execute("""
        CREATE TABLE guest_sessions (
            id uuid PRIMARY KEY,
            token_hash bytea UNIQUE NOT NULL CHECK (octet_length(token_hash) = 32),
            csrf_token bytea NOT NULL CHECK (octet_length(csrf_token) = 32),
            created_at timestamptz NOT NULL,
            last_seen_at timestamptz NOT NULL,
            expires_at timestamptz NOT NULL,
            revoked_at timestamptz
        )
    """)
    op.execute("""
        CREATE TABLE auth_sessions (
            id uuid PRIMARY KEY,
            account_id uuid NOT NULL REFERENCES accounts ON DELETE CASCADE,
            security_version bigint NOT NULL,
            token_hash bytea UNIQUE NOT NULL CHECK (octet_length(token_hash) = 32),
            csrf_token bytea NOT NULL CHECK (octet_length(csrf_token) = 32),
            created_at timestamptz NOT NULL,
            last_seen_at timestamptz NOT NULL,
            expires_at timestamptz NOT NULL,
            revoked_at timestamptz
        )
    """)
    op.create_index("ix_auth_sessions_account_id", "auth_sessions", ["account_id"])
    op.create_index("ix_auth_sessions_expiry", "auth_sessions", ["expires_at"])
    op.create_index("ix_guest_sessions_expiry", "guest_sessions", ["expires_at"])
    op.execute("""
        CREATE TABLE rate_limits (
            scope text NOT NULL,
            subject_key bytea NOT NULL CHECK (octet_length(subject_key) = 32),
            window_start timestamptz NOT NULL,
            window_end timestamptz NOT NULL,
            count integer NOT NULL CHECK (count >= 0),
            PRIMARY KEY (scope, subject_key, window_start)
        )
    """)
    op.create_index("ix_rate_limits_window_end", "rate_limits", ["window_end"])
    op.execute("""
        CREATE TABLE security_audit (
            id uuid PRIMARY KEY,
            actor_kind text NOT NULL,
            actor_account_id uuid,
            action text NOT NULL,
            resource_kind text,
            resource_id uuid,
            outcome text NOT NULL,
            occurred_at timestamptz NOT NULL DEFAULT clock_timestamp(),
            trace_id text
        )
    """)
    op.create_index("ix_security_audit_occurred_at", "security_audit", ["occurred_at"])
    op.create_index("ix_security_audit_account", "security_audit", ["actor_account_id"])


def downgrade() -> None:
    op.drop_table("security_audit")
    op.drop_table("rate_limits")
    op.drop_table("auth_sessions")
    op.drop_table("guest_sessions")
    op.drop_table("accounts")
