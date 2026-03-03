"""Add featured_video to Post

Revision ID: af8e4bcd7f04
Revises: 
Create Date: 2026-02-26 11:01:50.209582

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = 'af8e4bcd7f04'
down_revision = None
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table('post', schema=None) as batch_op:
        batch_op.add_column(sa.Column('featured_video', sa.String(length=200), nullable=True))


def downgrade():
    with op.batch_alter_table('post', schema=None) as batch_op:
        batch_op.drop_column('featured_video')
