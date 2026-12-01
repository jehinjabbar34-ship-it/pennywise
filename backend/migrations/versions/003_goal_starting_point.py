"""Exclude records that predate goal creation."""
from alembic import op
import sqlalchemy as sa
revision='003'
down_revision='002'
branch_labels=None
depends_on=None

def upgrade():
    op.add_column('income_goals',sa.Column('transaction_cutoff',sa.Integer(),nullable=False,server_default='0'))
    op.add_column('income_goals',sa.Column('payment_cutoff',sa.Integer(),nullable=False,server_default='0'))
    # Existing goals start fresh when this migration runs; creation history was not recorded.
    op.execute('UPDATE income_goals SET transaction_cutoff = COALESCE((SELECT MAX(id) FROM transactions WHERE transactions.user_id = income_goals.user_id),0), payment_cutoff = COALESCE((SELECT MAX(id) FROM payments WHERE payments.user_id = income_goals.user_id),0)')

def downgrade():
    op.drop_column('income_goals','payment_cutoff')
    op.drop_column('income_goals','transaction_cutoff')
