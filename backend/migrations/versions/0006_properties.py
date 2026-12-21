"""Minsk housing listings and their ordered, private S3 photo references."""

from alembic import op

revision = "0006"
down_revision = "0005"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        CREATE TABLE properties (
            id uuid PRIMARY KEY,
            title varchar(140) NOT NULL CHECK (btrim(title) <> ''),
            description varchar(3000) NOT NULL CHECK (btrim(description) <> ''),
            deal text NOT NULL CHECK (deal IN ('rent', 'sale')),
            kind text NOT NULL CHECK (kind IN ('apartment', 'house', 'room')),
            district text NOT NULL CHECK (district IN (
                'Центральный', 'Советский', 'Первомайский', 'Партизанский',
                'Заводской', 'Ленинский', 'Октябрьский', 'Московский', 'Фрунзенский'
            )),
            address varchar(200) NOT NULL CHECK (btrim(address) <> ''),
            price integer NOT NULL CHECK (price BETWEEN 1 AND 999999999),
            rooms smallint NOT NULL CHECK (rooms BETWEEN 1 AND 30),
            area numeric(6,1) NOT NULL CHECK (area BETWEEN 1 AND 10000),
            floor smallint CHECK (floor BETWEEN 1 AND 100),
            floors smallint CHECK (floors BETWEEN 1 AND 100 AND floors >= floor),
            furnished boolean,
            pets boolean CHECK (deal = 'rent' OR pets IS NULL),
            balcony boolean,
            parking boolean,
            status text NOT NULL DEFAULT 'draft' CHECK (
                status IN ('draft','active','inactive','sold','rented','archived')
                AND (status <> 'sold' OR deal = 'sale')
                AND (status <> 'rented' OR deal = 'rent')
            ),
            version integer NOT NULL DEFAULT 1 CHECK (version > 0),
            created_at timestamptz NOT NULL DEFAULT now(),
            updated_at timestamptz NOT NULL DEFAULT now()
        )
    """)
    op.execute("""
        CREATE INDEX ix_properties_public ON properties (deal, kind, price, id)
        WHERE status = 'active'
    """)
    op.execute("""
        CREATE TABLE property_media (
            id smallint PRIMARY KEY,
            storage_key text NOT NULL UNIQUE
        )
    """)
    op.execute("""
        CREATE TABLE property_photos (
            property_id uuid NOT NULL REFERENCES properties(id) ON DELETE CASCADE,
            media_id smallint NOT NULL REFERENCES property_media(id),
            position smallint NOT NULL CHECK (position BETWEEN 0 AND 19),
            PRIMARY KEY (property_id, position),
            UNIQUE (property_id, media_id)
        )
    """)


def downgrade() -> None:
    op.drop_table("property_photos")
    op.drop_table("property_media")
    op.drop_table("properties")
