"""add_device_keys_attestation_sigs_outbox_lease

Revision ID: ce3f74d14e93
Revises: e9bf55551e59
Create Date: 2026-12-17 16:26:22.086393
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'ce3f74d14e93'
down_revision: Union[str, None] = 'e9bf55551e59'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table('device_sessions', schema=None) as batch_op:
        batch_op.add_column(sa.Column('device_public_key', sa.String(length=128), nullable=True))

    with op.batch_alter_table('outbox_events', schema=None) as batch_op:
        batch_op.add_column(sa.Column('processing_started_at', sa.DateTime(timezone=True), nullable=True))

    with op.batch_alter_table('transaction_attestations', schema=None) as batch_op:
        batch_op.add_column(sa.Column('session_id', sa.Uuid(), nullable=True))
        batch_op.add_column(sa.Column('client_signature', sa.String(length=256), nullable=True))
        batch_op.add_column(sa.Column('key_verified', sa.Boolean(), nullable=False, server_default=sa.false()))
        batch_op.create_foreign_key(
            op.f('fk_transaction_attestations_session_id_device_sessions'),
            'device_sessions',
            ['session_id'],
            ['id'],
            ondelete='SET NULL',
        )


def downgrade() -> None:
    with op.batch_alter_table('transaction_attestations', schema=None) as batch_op:
        batch_op.drop_constraint(op.f('fk_transaction_attestations_session_id_device_sessions'), type_='foreignkey')
        batch_op.drop_column('key_verified')
        batch_op.drop_column('client_signature')
        batch_op.drop_column('session_id')

    with op.batch_alter_table('outbox_events', schema=None) as batch_op:
        batch_op.drop_column('processing_started_at')

    with op.batch_alter_table('device_sessions', schema=None) as batch_op:
        batch_op.drop_column('device_public_key')
