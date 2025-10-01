from alembic import op
import sqlalchemy as sa

revision = '0001_init'
down_revision = None
branch_labels = None
depends_on = None

def upgrade():
    op.create_table('symbols',
        sa.Column('id', sa.Integer, primary_key=True),
        sa.Column('ticker', sa.String, nullable=False, unique=True, index=True),
        sa.Column('name', sa.String),
        sa.Column('exchange', sa.String),
        sa.Column('currency', sa.String),
        sa.Column('created_at', sa.DateTime, server_default=sa.text('CURRENT_TIMESTAMP'))
    )

    op.create_table('prices',
        sa.Column('id', sa.Integer, primary_key=True),
        sa.Column('symbol_id', sa.Integer, sa.ForeignKey('symbols.id'), nullable=False, index=True),
        sa.Column('date', sa.Date, nullable=False, index=True),
        sa.Column('open', sa.Float, nullable=False),
        sa.Column('high', sa.Float, nullable=False),
        sa.Column('low', sa.Float, nullable=False),
        sa.Column('close', sa.Float, nullable=False),
        sa.Column('volume', sa.Float),
        sa.UniqueConstraint('symbol_id','date', name='uix_prices_symbol_date')
    )

    op.create_table('indicators',
        sa.Column('id', sa.Integer, primary_key=True),
        sa.Column('symbol_id', sa.Integer, sa.ForeignKey('symbols.id'), nullable=False, index=True),
        sa.Column('date', sa.Date, nullable=False, index=True),
        sa.Column('name', sa.String, nullable=False, index=True),
        sa.Column('value', sa.Float, nullable=False),
        sa.Column('params_hash', sa.String, nullable=False, server_default='default'),
        sa.UniqueConstraint('symbol_id','date','name','params_hash', name='uix_ind_symbol_date_name_params')
    )

    op.create_table('backtests',
        sa.Column('id', sa.Integer, primary_key=True),
        sa.Column('created_at', sa.DateTime, server_default=sa.text('CURRENT_TIMESTAMP')),
        sa.Column('ticker', sa.String, nullable=False, index=True),
        sa.Column('start_date', sa.Date, nullable=False),
        sa.Column('end_date', sa.Date, nullable=False),
        sa.Column('strategy_type', sa.String, nullable=False),
        sa.Column('strategy_params_json', sa.JSON),
        sa.Column('initial_cash', sa.Float, nullable=False, server_default='100000'),
        sa.Column('commission', sa.Float),
        sa.Column('status', sa.String, nullable=False, server_default='queued')
    )

    op.create_table('trades',
        sa.Column('id', sa.Integer, primary_key=True),
        sa.Column('backtest_id', sa.Integer, sa.ForeignKey('backtests.id'), index=True),
        sa.Column('date', sa.Date, nullable=False),
        sa.Column('side', sa.String, nullable=False),
        sa.Column('price', sa.Float, nullable=False),
        sa.Column('size', sa.Float, nullable=False),
        sa.Column('commission', sa.Float),
        sa.Column('pnl', sa.Float)
    )

    op.create_table('daily_positions',
        sa.Column('id', sa.Integer, primary_key=True),
        sa.Column('backtest_id', sa.Integer, sa.ForeignKey('backtests.id'), index=True),
        sa.Column('date', sa.Date, nullable=False),
        sa.Column('position_size', sa.Float, nullable=False),
        sa.Column('cash', sa.Float, nullable=False),
        sa.Column('equity', sa.Float, nullable=False),
        sa.Column('drawdown', sa.Float, nullable=False)
    )

    op.create_table('metrics',
        sa.Column('id', sa.Integer, primary_key=True),
        sa.Column('backtest_id', sa.Integer, sa.ForeignKey('backtests.id'), index=True),
        sa.Column('total_return', sa.Float),
        sa.Column('sharpe', sa.Float),
        sa.Column('max_drawdown', sa.Float),
        sa.Column('win_rate', sa.Float),
        sa.Column('avg_trade_return', sa.Float)
    )

    op.create_table('job_runs',
        sa.Column('id', sa.Integer, primary_key=True),
        sa.Column('job_name', sa.String, index=True),
        sa.Column('started_at', sa.DateTime, server_default=sa.text('CURRENT_TIMESTAMP')),
        sa.Column('finished_at', sa.DateTime),
        sa.Column('status', sa.String, server_default="started"),
        sa.Column('message', sa.String)
    )

def downgrade():
    op.drop_table('job_runs')
    op.drop_table('metrics')
    op.drop_table('daily_positions')
    op.drop_table('trades')
    op.drop_table('backtests')
    op.drop_table('indicators')
    op.drop_table('prices')
    op.drop_table('symbols')
