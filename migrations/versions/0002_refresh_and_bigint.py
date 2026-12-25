"""add refresh sessions and widen file size columns"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import UUID

revision = "0002_refresh_and_bigint"
down_revision = "0001_initial"
branch_labels = None
depends_on = None

def upgrade():
    op.create_table(
        "refresh_sessions",
        sa.Column("id", UUID(as_uuid=True), server_default=sa.text("gen_random_uuid()"), primary_key=True),
        sa.Column("user_id", UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("token_hash", sa.String(64), nullable=False, unique=True),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("revoked_at", sa.DateTime(timezone=True)),
    )
    op.create_index("ix_refresh_sessions_user_id", "refresh_sessions", ["user_id"])
    op.alter_column("uploads", "expected_bytes", type_=sa.BigInteger(), existing_type=sa.Integer())
    op.alter_column("uploads", "uploaded_bytes", type_=sa.BigInteger(), existing_type=sa.Integer())
    op.alter_column("upload_files", "size_bytes", type_=sa.BigInteger(), existing_type=sa.Integer())
    op.alter_column("upload_files", "actual_size_bytes", type_=sa.BigInteger(), existing_type=sa.Integer())

def downgrade():
    op.alter_column("upload_files", "actual_size_bytes", type_=sa.Integer(), existing_type=sa.BigInteger())
    op.alter_column("upload_files", "size_bytes", type_=sa.Integer(), existing_type=sa.BigInteger())
    op.alter_column("uploads", "uploaded_bytes", type_=sa.Integer(), existing_type=sa.BigInteger())
    op.alter_column("uploads", "expected_bytes", type_=sa.Integer(), existing_type=sa.BigInteger())
    op.drop_index("ix_refresh_sessions_user_id", table_name="refresh_sessions")
    op.drop_table("refresh_sessions")
