"""create users, uploads, files and events"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import UUID

revision = "0001_initial"
down_revision = None
branch_labels = None
depends_on = None

def upgrade():
    op.execute('CREATE EXTENSION IF NOT EXISTS pgcrypto')
    op.create_table('users', sa.Column('id', UUID(as_uuid=True), server_default=sa.text('gen_random_uuid()'), primary_key=True), sa.Column('login', sa.String(255), nullable=False, unique=True), sa.Column('password_hash', sa.String(255), nullable=False), sa.Column('first_name_enc', sa.String(1024), nullable=False), sa.Column('last_name_enc', sa.String(1024), nullable=False), sa.Column('patronymic_enc', sa.String(1024)), sa.Column('workplace_enc', sa.String(1024)), sa.Column('role', sa.String(100), nullable=False, server_default='user'), sa.Column('is_active', sa.Boolean(), nullable=False, server_default=sa.true()), sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now()), sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.func.now()), sa.Column('last_login_at', sa.DateTime(timezone=True)))
    op.create_index('ix_users_login', 'users', ['login'], unique=False)
    op.create_table('uploads', sa.Column('id', UUID(as_uuid=True), server_default=sa.text('gen_random_uuid()'), primary_key=True), sa.Column('user_id', UUID(as_uuid=True), sa.ForeignKey('users.id'), nullable=False), sa.Column('folder_name', sa.String(255), nullable=False), sa.Column('status', sa.String(30), nullable=False, server_default='pending'), sa.Column('expected_file_count', sa.Integer(), nullable=False), sa.Column('expected_bytes', sa.BigInteger(), nullable=False), sa.Column('uploaded_file_count', sa.Integer(), nullable=False, server_default='0'), sa.Column('uploaded_bytes', sa.BigInteger(), nullable=False, server_default='0'), sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now()), sa.Column('last_activity_at', sa.DateTime(timezone=True), server_default=sa.func.now()), sa.Column('completed_at', sa.DateTime(timezone=True)), sa.Column('cleanup_retry_at', sa.DateTime(timezone=True)), sa.Column('last_error_code', sa.String(100)))
    op.create_index('ix_uploads_user_id', 'uploads', ['user_id'])
    op.create_table('upload_files', sa.Column('id', UUID(as_uuid=True), server_default=sa.text('gen_random_uuid()'), primary_key=True), sa.Column('upload_id', UUID(as_uuid=True), sa.ForeignKey('uploads.id', ondelete='CASCADE'), nullable=False), sa.Column('relative_path', sa.String(1024), nullable=False), sa.Column('size_bytes', sa.BigInteger(), nullable=False), sa.Column('actual_size_bytes', sa.BigInteger()), sa.Column('object_key', sa.String(1200), nullable=False, unique=True), sa.Column('status', sa.String(30), nullable=False, server_default='pending'), sa.Column('etag', sa.String(255)), sa.Column('uploaded_at', sa.DateTime(timezone=True)), sa.Column('verified_at', sa.DateTime(timezone=True)), sa.UniqueConstraint('upload_id', 'relative_path'))
    op.create_index('ix_upload_files_upload_id', 'upload_files', ['upload_id'])
    op.create_table('upload_events', sa.Column('id', UUID(as_uuid=True), server_default=sa.text('gen_random_uuid()'), primary_key=True), sa.Column('upload_id', UUID(as_uuid=True), sa.ForeignKey('uploads.id', ondelete='CASCADE'), nullable=False), sa.Column('file_id', UUID(as_uuid=True), sa.ForeignKey('upload_files.id', ondelete='SET NULL')), sa.Column('event_type', sa.String(100), nullable=False), sa.Column('payload_json', sa.Text()), sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now()))
    op.create_index('ix_upload_events_upload_id', 'upload_events', ['upload_id'])

def downgrade():
    op.drop_table('upload_events'); op.drop_table('upload_files'); op.drop_index('ix_uploads_user_id', table_name='uploads'); op.drop_table('uploads'); op.drop_index('ix_users_login', table_name='users'); op.drop_table('users')
