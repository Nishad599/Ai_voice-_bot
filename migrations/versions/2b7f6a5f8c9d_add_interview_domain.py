"""add interview domain column

Revision ID: 2b7f6a5f8c9d
Revises: 0f9a201fd52b
Create Date: 2026-06-08 17:45:00.000000
"""
from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision = '2b7f6a5f8c9d'
down_revision = '185ce5878f77'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column('interviews', sa.Column('domain', sa.String(length=100), nullable=True))


def downgrade() -> None:
    op.drop_column('interviews', 'domain')
