"""Private conversations, recoverable turns and independent quota accounting."""

from alembic import op

revision = "0009"
down_revision = "0008"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        CREATE TABLE ai_usage (
            id uuid PRIMARY KEY,
            subject uuid NOT NULL,
            request_id uuid NOT NULL,
            mode text NOT NULL CHECK (mode IN ('demo', 'real')),
            model text NOT NULL,
            status text NOT NULL CHECK (status IN ('running','completed','failed')),
            calls smallint NOT NULL DEFAULT 0 CHECK (calls BETWEEN 0 AND 2),
            input_tokens integer NOT NULL DEFAULT 0 CHECK (input_tokens >= 0),
            output_tokens integer NOT NULL DEFAULT 0 CHECK (output_tokens >= 0),
            charged_tokens bigint NOT NULL CHECK (charged_tokens >= 0),
            created_at timestamptz NOT NULL DEFAULT now(),
            finished_at timestamptz,
            UNIQUE (subject, request_id),
            CHECK ((status = 'running') = (finished_at IS NULL))
        )
    """)
    op.execute("CREATE INDEX ix_ai_window ON ai_usage (created_at)")
    op.execute("""
        CREATE UNIQUE INDEX uq_ai_running ON ai_usage(subject) WHERE status = 'running'
    """)
    op.execute("""
        CREATE TABLE ai_conversations (
            id uuid PRIMARY KEY,
            account_id uuid REFERENCES accounts(id) ON DELETE CASCADE,
            session_id uuid,
            title varchar(100) NOT NULL,
            selection jsonb NOT NULL DEFAULT '{}',
            updated_at timestamptz NOT NULL DEFAULT now(),
            expires_at timestamptz,
            CHECK (num_nonnulls(account_id,session_id) = 1),
            CHECK ((expires_at IS NULL) = (account_id IS NOT NULL))
        )
    """)
    op.execute("""
        CREATE INDEX ix_ai_conversation_list ON ai_conversations(account_id, updated_at DESC, id)
    """)
    op.execute("CREATE INDEX ix_ai_expired ON ai_conversations(expires_at)")
    op.execute("""
        CREATE TABLE ai_turns (
            id uuid PRIMARY KEY REFERENCES ai_usage(id),
            conversation_id uuid NOT NULL REFERENCES ai_conversations(id) ON DELETE CASCADE,
            request_id uuid NOT NULL,
            new_conversation boolean NOT NULL,
            question varchar(800) NOT NULL CHECK (btrim(question) <> ''),
            focus_id uuid,
            answer text,
            listing_ids uuid[] NOT NULL DEFAULT '{}',
            source_ids uuid[] NOT NULL DEFAULT '{}',
            detail boolean NOT NULL DEFAULT false,
            created_at timestamptz NOT NULL DEFAULT now()
        )
    """)
    op.execute("CREATE INDEX ix_ai_turns_history ON ai_turns(conversation_id, created_at, id)")


def downgrade() -> None:
    op.drop_table("ai_turns")
    op.drop_table("ai_conversations")
    op.drop_table("ai_usage")
