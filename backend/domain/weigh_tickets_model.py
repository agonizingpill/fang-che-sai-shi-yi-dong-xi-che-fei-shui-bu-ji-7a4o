from sqlalchemy import (CheckConstraint, Column, DateTime, Float, ForeignKey, String,
                        Table, UniqueConstraint)

from core.db import metadata

# A batch groups the tickets that were produced by one weighing round.  The
# field staff only record one ticket per bay per batch, so a batch also acts as
# the capacity limit of the assignment problem in ``weigh_tickets_service``.
weigh_batches = Table('weigh_batches', metadata,
    Column('code', String(64), primary_key=True),
    Column('created_at', DateTime, nullable=False),
)

# Raw ticket, before its washed-out bay number has been reconstructed.  Once the
# ticket is settled it is also written to ``water_checks`` as an ordinary
# (non-baseline) bucket sample, and the attribution is kept here for the
# workbench query.
weigh_tickets = Table('weigh_tickets', metadata,
    Column('code', String(64), primary_key=True),
    Column('batch', String(64), ForeignKey('weigh_batches.code'), nullable=False, index=True),
    Column('expected_l', Float, nullable=False),
    Column('actual_l', Float, nullable=False),
    Column('cloud_ntu', Float, nullable=False),
    Column('state', String(16), nullable=False),
    Column('bay', String(160), ForeignKey('wash_bays.code'), nullable=True),
    Column('distance', Float, nullable=True),
    Column('cutoff', Float, nullable=True),
    Column('score', Float, nullable=True),
    Column('source', String(16), nullable=True),
    Column('reviewer', String(100), nullable=True),
    Column('updated_at', DateTime, nullable=False),
    CheckConstraint('expected_l > 0'),
    CheckConstraint('actual_l >= 0'),
    CheckConstraint('cloud_ntu >= 0'),
    CheckConstraint("state IN ('待认', '已入账')"),
    # One ticket per bay per batch, even if two operators claim the same bay.
    UniqueConstraint('batch', 'bay', name='uq_weigh_tickets_batch_bay'),
)
