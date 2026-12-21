"""durable property image storage in DB for serverless/ephemeral filesystems

Revision ID: f6a7b8c9d0e1
Revises: e5f6a7b8c9d0
Create Date: 2026-12-21 13:15:00.000000

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa


revision: str = "f6a7b8c9d0e1"
down_revision: Union[str, None] = "e5f6a7b8c9d0"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    img_cols = {c["name"] for c in inspector.get_columns("property_images")}
    with op.batch_alter_table("property_images") as batch_op:
        if "mime_type" not in img_cols:
            batch_op.add_column(sa.Column("mime_type", sa.String(length=80), nullable=True))
        if "image_data" not in img_cols:
            batch_op.add_column(sa.Column("image_data", sa.LargeBinary(), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("property_images") as batch_op:
        batch_op.drop_column("image_data")
        batch_op.drop_column("mime_type")
