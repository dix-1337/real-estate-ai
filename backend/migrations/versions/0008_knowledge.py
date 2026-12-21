"""Versioned short knowledge entries with exact vector and Russian full-text search."""

from alembic import op

revision = "0008"
down_revision = "0007"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        CREATE TABLE knowledge_chunks (
            id uuid PRIMARY KEY,
            topic text NOT NULL,
            version integer NOT NULL CHECK (version > 0),
            title text NOT NULL CHECK (btrim(title) <> ''),
            category text NOT NULL,
            body text NOT NULL CHECK (btrim(body) <> ''),
            source text NOT NULL,
            url text,
            checked_on date NOT NULL,
            processed boolean NOT NULL DEFAULT false,
            published boolean NOT NULL DEFAULT false,
            model text NOT NULL,
            embedding vector(384),
            fts tsvector GENERATED ALWAYS AS (
                setweight(to_tsvector('russian',title), 'A')
                || setweight(to_tsvector('russian',body), 'B')
            ) STORED,
            UNIQUE (topic, version),
            CHECK (NOT processed OR embedding IS NOT NULL),
            CHECK (NOT published OR processed)
        )
    """)
    op.execute("""
        CREATE UNIQUE INDEX uq_knowledge_live ON knowledge_chunks (topic) WHERE published
    """)
    op.execute("CREATE INDEX ix_knowledge_fts ON knowledge_chunks USING gin (fts)")


def downgrade() -> None:
    op.drop_table("knowledge_chunks")
