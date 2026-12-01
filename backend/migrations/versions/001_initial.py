"""Initial user-owned financial schema."""
from alembic import op
from pathlib import Path
import runpy
Base = runpy.run_path(str(Path(__file__).parent.parent / "initial_schema.py"))["Base"]
revision='001'
down_revision=None
branch_labels=None
depends_on=None
def upgrade(): Base.metadata.create_all(op.get_bind())
def downgrade(): Base.metadata.drop_all(op.get_bind())
