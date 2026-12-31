"""фото квартиры"""
from alembic import op
import sqlalchemy as sa

revision = '0002'
down_revision = '0001'
branch_labels = None
depends_on = None


def upgrade():
    op.add_column('flats', sa.Column('photo', sa.String(length=80), nullable=True))


def downgrade():
    op.drop_column('flats', 'photo')
