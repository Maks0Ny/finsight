"""organizations datasets and processing

Revision ID: 9ae87b2c4310
Revises: 0cb28eedb0ac
Create Date: 2026-12-18 01:38:06.122915

"""
from typing import Sequence, Union

from alembic import context, op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = '9ae87b2c4310'
down_revision: Union[str, Sequence[str], None] = '0cb28eedb0ac'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    # В учебной БД часть таблиц была создана вручную до этой миграции.
    inspector = None if context.is_offline_mode() else sa.inspect(op.get_bind())
    existing = set(inspector.get_table_names()) if inspector else set()
    op.alter_column("users", "middle_name", nullable=True)
    op.alter_column("users", "last_login_at", nullable=True)

    if "organizations" not in existing:
        op.create_table('organizations',
            sa.Column('id', sa.Integer(), sa.Identity(always=False), nullable=False),
            sa.Column('name', sa.String(length=200), nullable=False),
            sa.Column('slug', sa.String(length=100), nullable=False),
            sa.Column('base_currency', sa.String(length=3), nullable=False),
            sa.Column('status', sa.String(length=20), nullable=False),
            sa.Column('created_by_user_id', sa.Integer(), nullable=False),
            sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
            sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
            sa.Column('timezone', sa.String(length=64), nullable=False),
            sa.Column('language', sa.String(length=16), nullable=False),
            sa.Column('legal_name', sa.String(length=300), nullable=True),
            sa.Column('registration_country', sa.String(length=2), nullable=True),
            sa.Column('tax_identifier', sa.String(length=80), nullable=True),
            sa.Column('description', sa.Text(), nullable=True),
            sa.Column('logo_storage_key', sa.Text(), nullable=True),
            sa.Column('archived_at', sa.DateTime(timezone=True), nullable=True),
            sa.Column('suspended_at', sa.DateTime(timezone=True), nullable=True),
            sa.Column('status_reason_code', sa.String(length=80), nullable=True),
            sa.ForeignKeyConstraint(['created_by_user_id'], ['users.id'], ),
            sa.PrimaryKeyConstraint('id'),
            sa.UniqueConstraint('slug')
        )

    if "datasets" not in existing:
        op.create_table('datasets',
            sa.Column('id', sa.BigInteger(), sa.Identity(always=False), nullable=False),
            sa.Column('organization_id', sa.Integer(), nullable=False),
            sa.Column('uploaded_by_user_id', sa.Integer(), nullable=False),
            sa.Column('name', sa.String(length=200), nullable=False),
            sa.Column('original_filename', sa.String(length=255), nullable=False),
            sa.Column('storage_key', sa.Text(), nullable=False),
            sa.Column('file_sha256', sa.String(length=64), nullable=False),
            sa.Column('file_size_bytes', sa.BigInteger(), nullable=False),
            sa.Column('source_type', sa.String(length=30), nullable=False),
            sa.Column('format', sa.String(length=20), nullable=False),
            sa.Column('adapter_name', sa.String(length=80), nullable=True),
            sa.Column('adapter_version', sa.String(length=40), nullable=True),
            sa.Column('status', sa.String(length=20), nullable=False),
            sa.Column('attempt_number', sa.Integer(), server_default='0', nullable=False),
            sa.Column('total_rows', sa.BigInteger(), server_default='0', nullable=False),
            sa.Column('valid_rows', sa.BigInteger(), server_default='0', nullable=False),
            sa.Column('invalid_rows', sa.BigInteger(), server_default='0', nullable=False),
            sa.Column('imported_rows', sa.BigInteger(), server_default='0', nullable=False),
            sa.Column('raw_rows_saved', sa.BigInteger(), server_default='0', nullable=False),
            sa.Column('error_code', sa.String(length=100), nullable=True),
            sa.Column('error_message', sa.Text(), nullable=True),
            sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
            sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
            sa.Column('started_at', sa.DateTime(timezone=True), nullable=True),
            sa.Column('completed_at', sa.DateTime(timezone=True), nullable=True),
            sa.Column('archived_at', sa.DateTime(timezone=True), nullable=True),
            sa.CheckConstraint("status IN ('uploaded', 'validating', 'importing', 'ready', 'invalid', 'failed')", name='ck_datasets_status'),
            sa.CheckConstraint('file_size_bytes >= 0', name='ck_datasets_file_size'),
            sa.ForeignKeyConstraint(['organization_id'], ['organizations.id'], ),
            sa.ForeignKeyConstraint(['uploaded_by_user_id'], ['users.id'], ),
            sa.PrimaryKeyConstraint('id'),
            sa.UniqueConstraint('id', 'organization_id', name='uq_dataset_organization'),
            sa.UniqueConstraint('storage_key')
        )
        op.create_index('ix_datasets_organization_created', 'datasets', ['organization_id', 'created_at'], unique=False)
    else:
        constraints = inspector.get_unique_constraints("datasets")
        if not any(set(item["column_names"]) == {"id", "organization_id"} for item in constraints):
            op.create_unique_constraint("uq_dataset_organization", "datasets", ["id", "organization_id"])

    if "organization_memberships" not in existing:
        op.create_table('organization_memberships',
            sa.Column('id', sa.Integer(), sa.Identity(always=False), nullable=False),
            sa.Column('organization_id', sa.Integer(), nullable=False),
            sa.Column('user_id', sa.Integer(), nullable=False),
            sa.Column('role', sa.String(length=20), nullable=False),
            sa.Column('status', sa.String(length=20), nullable=False),
            sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
            sa.CheckConstraint("role IN ('owner', 'analyst', 'viewer')", name='ck_membership_role'),
            sa.ForeignKeyConstraint(['organization_id'], ['organizations.id'], ondelete='CASCADE'),
            sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
            sa.PrimaryKeyConstraint('id'),
            sa.UniqueConstraint('organization_id', 'user_id', name='uq_membership_organization_user')
        )
        op.create_index('ix_memberships_user_id', 'organization_memberships', ['user_id'], unique=False)
    else:
        columns = {column["name"] for column in inspector.get_columns("organization_memberships")}
        if "created_at" not in columns:
            op.add_column("organization_memberships", sa.Column(
                "created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False,
            ))
            if "joined_at" in columns:
                op.execute("UPDATE organization_memberships SET created_at = joined_at WHERE joined_at IS NOT NULL")
        constraints = inspector.get_unique_constraints("organization_memberships")
        if not any(set(item["column_names"]) == {"organization_id", "user_id"} for item in constraints):
            op.create_unique_constraint(
                "uq_membership_organization_user", "organization_memberships", ["organization_id", "user_id"],
            )

    op.create_table('dataset_import_issues',
        sa.Column('id', sa.BigInteger(), sa.Identity(always=False), nullable=False),
        sa.Column('organization_id', sa.Integer(), nullable=False),
        sa.Column('dataset_id', sa.BigInteger(), nullable=False),
        sa.Column('row_number', sa.Integer(), nullable=False),
        sa.Column('message', sa.String(length=250), nullable=False),
        sa.ForeignKeyConstraint(['dataset_id', 'organization_id'], ['datasets.id', 'datasets.organization_id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('dataset_id', 'row_number', name='uq_issue_row')
    )

    op.create_table('ml_experiments',
        sa.Column('id', sa.BigInteger(), sa.Identity(always=False), nullable=False),
        sa.Column('organization_id', sa.Integer(), nullable=False),
        sa.Column('dataset_id', sa.BigInteger(), nullable=False),
        sa.Column('created_by_user_id', sa.Integer(), nullable=False),
        sa.Column('model_type', sa.String(length=40), nullable=False),
        sa.Column('currency', sa.String(length=3), nullable=True),
        sa.Column('train_rows', sa.Integer(), nullable=False),
        sa.Column('test_rows', sa.Integer(), nullable=False),
        sa.Column('hyperparameters', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column('parameters', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column('metrics', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column('deviations', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['created_by_user_id'], ['users.id'], ),
        sa.ForeignKeyConstraint(['dataset_id', 'organization_id'], ['datasets.id', 'datasets.organization_id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index('ix_experiment_dataset', 'ml_experiments', ['dataset_id', 'created_at'], unique=False)

    op.create_table('transactions',
        sa.Column('id', sa.BigInteger(), sa.Identity(always=False), nullable=False),
        sa.Column('organization_id', sa.Integer(), nullable=False),
        sa.Column('dataset_id', sa.BigInteger(), nullable=False),
        sa.Column('source_row_number', sa.Integer(), nullable=False),
        sa.Column('source_transaction_id', sa.String(length=255), nullable=True),
        sa.Column('transaction_time', sa.DateTime(timezone=True), nullable=True),
        sa.Column('amount', sa.Numeric(precision=20, scale=4), nullable=False),
        sa.Column('currency', sa.String(length=3), nullable=True),
        sa.Column('category', sa.String(length=150), nullable=True),
        sa.Column('description', sa.String(length=500), nullable=True),
        sa.Column('source_label', sa.SmallInteger(), nullable=True),
        sa.CheckConstraint('source_label IN (0, 1)', name='ck_transaction_label'),
        sa.ForeignKeyConstraint(['dataset_id', 'organization_id'], ['datasets.id', 'datasets.organization_id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('dataset_id', 'source_row_number', name='uq_transaction_row')
    )
    op.create_index('ix_transaction_currency', 'transactions', ['dataset_id', 'currency'], unique=False)
    op.create_index('ix_transaction_time', 'transactions', ['dataset_id', 'transaction_time'], unique=False)


def downgrade() -> None:
    # Не удаляем организации, участников и CSV, которые могли существовать до миграции.
    op.drop_table("ml_experiments")
    op.drop_table("dataset_import_issues")
    op.drop_table("transactions")
