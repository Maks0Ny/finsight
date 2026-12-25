"""worker experiments predictions reports audit and rates

Revision ID: 254fd2a06cbd
Revises: 9ae87b2c4310
Create Date: 2026-12-18 02:24:46.165360

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = '254fd2a06cbd'
down_revision: Union[str, Sequence[str], None] = '9ae87b2c4310'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table('currency_rates',
        sa.Column('currency', sa.String(length=3), nullable=False),
        sa.Column('requested_date', sa.Date(), nullable=False),
        sa.Column('rate_date', sa.Date(), nullable=False),
        sa.Column('nominal', sa.Integer(), nullable=False),
        sa.Column('rubles', sa.Numeric(precision=20, scale=6), nullable=False),
        sa.PrimaryKeyConstraint('currency', 'requested_date')
    )
    op.create_table('audit_events',
        sa.Column('id', sa.Integer(), sa.Identity(always=False), nullable=False),
        sa.Column('organization_id', sa.Integer(), nullable=False),
        sa.Column('actor_user_id', sa.Integer(), nullable=False),
        sa.Column('action', sa.String(length=64), nullable=False),
        sa.Column('resource_id', sa.BigInteger(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['actor_user_id'], ['users.id'], ),
        sa.ForeignKeyConstraint(['organization_id'], ['organizations.id'], ),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index('ix_audit_organization', 'audit_events', ['organization_id', 'created_at'], unique=False)
    op.create_table('reports',
        sa.Column('id', sa.BigInteger(), sa.Identity(always=False), nullable=False),
        sa.Column('organization_id', sa.Integer(), nullable=False),
        sa.Column('dataset_id', sa.BigInteger(), nullable=False),
        sa.Column('created_by_user_id', sa.Integer(), nullable=False),
        sa.Column('report_type', sa.String(length=24), nullable=False),
        sa.Column('filters', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column('status', sa.String(length=20), nullable=False),
        sa.Column('error_message', sa.String(length=350), nullable=True),
        sa.Column('storage_key', sa.String(length=120), nullable=True),
        sa.Column('file_size_bytes', sa.BigInteger(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('started_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('completed_at', sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint("status IN ('pending', 'running', 'succeeded', 'failed')", name='ck_report_status'),
        sa.ForeignKeyConstraint(['created_by_user_id'], ['users.id'], ),
        sa.ForeignKeyConstraint(['dataset_id', 'organization_id'], ['datasets.id', 'datasets.organization_id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('storage_key')
    )
    op.create_index('ix_report_dataset', 'reports', ['dataset_id', 'created_at'], unique=False)
    op.create_index('ix_report_status', 'reports', ['status'], unique=False)
    op.create_unique_constraint('uq_experiment_dataset', 'ml_experiments', ['id', 'dataset_id', 'organization_id'])
    op.create_table('predictions',
        sa.Column('experiment_id', sa.BigInteger(), nullable=False),
        sa.Column('source_row_number', sa.Integer(), nullable=False),
        sa.Column('dataset_id', sa.BigInteger(), nullable=False),
        sa.Column('organization_id', sa.Integer(), nullable=False),
        sa.Column('sample', sa.String(length=12), nullable=False),
        sa.Column('predicted_amount', sa.Float(), nullable=True),
        sa.Column('probability', sa.Float(), nullable=True),
        sa.CheckConstraint('(probability IS NULL) <> (predicted_amount IS NULL)', name='ck_prediction_type'),
        sa.CheckConstraint('probability BETWEEN 0 AND 1', name='ck_prediction_probability'),
        sa.ForeignKeyConstraint(['dataset_id', 'source_row_number'], ['transactions.dataset_id', 'transactions.source_row_number'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['experiment_id', 'dataset_id', 'organization_id'], ['ml_experiments.id', 'ml_experiments.dataset_id', 'ml_experiments.organization_id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('experiment_id', 'source_row_number')
    )
    op.create_index('ix_prediction_risk', 'predictions', ['experiment_id', 'probability'], unique=False)
    op.create_index('ix_prediction_source', 'predictions', ['dataset_id', 'source_row_number'], unique=False)
    op.create_index('ix_datasets_status', 'datasets', ['status'], unique=False)
    op.add_column('ml_experiments', sa.Column('status', sa.String(length=20), server_default='succeeded', nullable=False))
    op.add_column('ml_experiments', sa.Column('error_message', sa.String(length=350), nullable=True))
    op.add_column('ml_experiments', sa.Column('started_at', sa.DateTime(timezone=True), nullable=True))
    op.add_column('ml_experiments', sa.Column('completed_at', sa.DateTime(timezone=True), nullable=True))
    op.add_column('ml_experiments', sa.Column('prediction_rows', sa.Integer(), server_default='0', nullable=False))
    op.create_index('ix_experiment_status', 'ml_experiments', ['status'], unique=False)
    op.create_check_constraint("ck_experiment_status", "ml_experiments",
                               "status IN ('pending', 'running', 'succeeded', 'failed')")
    # Старые эксперименты уже выполнены. Новые ожидают воркера.
    op.alter_column("ml_experiments", "status", server_default="pending")


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_constraint('ck_experiment_status', 'ml_experiments', type_='check')
    op.drop_index('ix_experiment_status', table_name='ml_experiments')
    op.drop_column('ml_experiments', 'prediction_rows')
    op.drop_column('ml_experiments', 'completed_at')
    op.drop_column('ml_experiments', 'started_at')
    op.drop_column('ml_experiments', 'error_message')
    op.drop_column('ml_experiments', 'status')
    op.drop_index('ix_datasets_status', table_name='datasets')
    op.drop_index('ix_prediction_source', table_name='predictions')
    op.drop_index('ix_prediction_risk', table_name='predictions')
    op.drop_table('predictions')
    op.drop_constraint('uq_experiment_dataset', 'ml_experiments', type_='unique')
    op.drop_index('ix_report_status', table_name='reports')
    op.drop_index('ix_report_dataset', table_name='reports')
    op.drop_table('reports')
    op.drop_index('ix_audit_organization', table_name='audit_events')
    op.drop_table('audit_events')
    op.drop_table('currency_rates')
