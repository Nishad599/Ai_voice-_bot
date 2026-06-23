"""add_new_interview_templates

Revision ID: 4e78a9c11223
Revises: 3d63f8d420a2
Create Date: 2026-06-22 10:45:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = '4e78a9c11223'
down_revision: Union[str, None] = '3d63f8d420a2'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Drop the old interview_templates table if it exists
    op.drop_table('interview_templates', if_exists=True)
    
    # Create new interview_templates table
    op.create_table('interview_templates',
        sa.Column('id', sa.UUID(), nullable=False),
        sa.Column('admin_id', sa.UUID(), nullable=False),
        sa.Column('client_name', sa.String(length=150), nullable=False),
        sa.Column('job_title', sa.String(length=150), nullable=False),
        sa.Column('jd_raw_text', sa.Text(), nullable=True),
        sa.Column('jd_file_path', sa.String(length=512), nullable=True),
        sa.Column('rounds', sa.JSON(), nullable=False),
        sa.Column('difficulty', sa.String(length=50), nullable=False),
        sa.Column('time_limit_per_question', sa.Integer(), nullable=False, server_default='120'),
        sa.Column('is_active', sa.Boolean(), nullable=False, server_default='true'),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('is_deleted', sa.Boolean(), nullable=False, server_default='false'),
        sa.ForeignKeyConstraint(['admin_id'], ['users.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id')
    )

    # Create benchmark_questions table
    op.create_table('benchmark_questions',
        sa.Column('id', sa.UUID(), nullable=False),
        sa.Column('template_id', sa.UUID(), nullable=False),
        sa.Column('round_type', sa.String(length=50), nullable=False),
        sa.Column('question_text', sa.Text(), nullable=False),
        sa.Column('expected_answer', sa.Text(), nullable=True),
        sa.Column('scoring_rubric', sa.JSON(), nullable=True),
        sa.Column('difficulty', sa.String(length=50), nullable=False),
        sa.Column('is_mandatory', sa.Boolean(), nullable=False, server_default='false'),
        sa.Column('order_index', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('is_deleted', sa.Boolean(), nullable=False, server_default='false'),
        sa.ForeignKeyConstraint(['template_id'], ['interview_templates.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_benchmark_questions_template_id'), 'benchmark_questions', ['template_id'], unique=False)


def downgrade() -> None:
    op.drop_index(op.f('ix_benchmark_questions_template_id'), table_name='benchmark_questions')
    op.drop_table('benchmark_questions')
    op.drop_table('interview_templates')
