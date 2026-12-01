"""Named mini goals under monthly income goals."""
from alembic import op
import sqlalchemy as sa
revision='004'
down_revision='003'
branch_labels=None
depends_on=None

def upgrade():
    op.create_table('mini_goals',
        sa.Column('id',sa.Integer(),primary_key=True),
        sa.Column('user_id',sa.Integer(),sa.ForeignKey('users.id'),nullable=False),
        sa.Column('goal_id',sa.Integer(),sa.ForeignKey('income_goals.id',ondelete='CASCADE'),nullable=False),
        sa.Column('name',sa.String(80),nullable=False),
        sa.Column('amount',sa.Numeric(14,2),nullable=False))
    op.create_index('ix_mini_goals_user_id','mini_goals',['user_id'])
    op.create_index('ix_mini_goals_goal_id','mini_goals',['goal_id'])

def downgrade():
    op.drop_table('mini_goals')
