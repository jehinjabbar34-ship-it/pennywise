"""Monthly available-balance targets, separate from spending budgets."""
from alembic import op
import sqlalchemy as sa
revision = '002'
down_revision = '001'
branch_labels = None
depends_on = None

def upgrade():
    op.create_table('income_goals',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('user_id', sa.Integer(), sa.ForeignKey('users.id'), nullable=False),
        sa.Column('month', sa.String(7), nullable=False),
        sa.Column('amount', sa.Numeric(14, 2), nullable=False),
        sa.UniqueConstraint('user_id', 'month'))
    op.create_index('ix_income_goals_user_id', 'income_goals', ['user_id'])

def downgrade():
    op.drop_index('ix_income_goals_user_id', table_name='income_goals')
    op.drop_table('income_goals')
