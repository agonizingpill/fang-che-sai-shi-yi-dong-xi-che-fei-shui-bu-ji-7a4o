from collections import defaultdict
from datetime import datetime, timezone
import math

from numpy.linalg import LinAlgError
from sqlalchemy import select

from core.records import get, insert, need, scan, update
from domain import learning, matching
from domain.wash_bays_model import wash_bays
from domain.water_checks_model import water_checks
from domain.weigh_tickets_model import weigh_batches, weigh_tickets

# A bay needs enough signed baseline rows to fit the robust model and hold out
# the nine cut-off rows (same minimum as the leak scoring rule).
MIN_BASELINE = 24
# "Over the line" is not assigned.  A ticket exactly on the cut-off still fits.
ASSIGN_LIMIT = 1.0


def _now():
    return datetime.now(timezone.utc)


def _batch_tickets(conn, batch, lock=False):
    query = (select(weigh_tickets).where(weigh_tickets.c.batch == batch)
             .order_by(weigh_tickets.c.code))
    if lock:
        query = query.with_for_update()
    return [dict(row) for row in conn.execute(query).mappings()]


def _models(conn):
    """Fit one robust model per bay from its signed baseline readings."""
    grouped = defaultdict(list)
    query = select(water_checks).where(water_checks.c.baseline.is_(True))
    for row in conn.execute(query).mappings():
        grouped[row['bay']].append(dict(row))
    known = {row['code'] for row in scan(conn, wash_bays)}
    models = {}
    for bay, rows in grouped.items():
        rows.sort(key=lambda row: row['code'])
        if len(rows) < MIN_BASELINE or bay not in known:
            continue
        try:
            model, cutoff = learning.fit(rows)
        except (ValueError, LinAlgError):
            continue
        if not math.isfinite(cutoff) or cutoff <= 0:
            continue
        models[bay] = (model, cutoff)
    return models


def _scores(models, ticket):
    """``{bay: (distance, cutoff, distance/cutoff)}`` for one ticket."""
    output = {}
    for bay, (model, cutoff) in models.items():
        distance = learning.distance(model, ticket)
        if not math.isfinite(distance):
            continue
        output[bay] = (distance, cutoff, distance / cutoff)
    return output


def _same_readings(left, right):
    return (left['batch'] == right['batch']
            and math.isclose(left['expected_l'], right['expected_l'], rel_tol=1e-9, abs_tol=1e-9)
            and math.isclose(left['actual_l'], right['actual_l'], rel_tol=1e-9, abs_tol=1e-9)
            and math.isclose(left['cloud_ntu'], right['cloud_ntu'], rel_tol=1e-9, abs_tol=1e-9))


def _settle(conn, ticket, bay, distance, cutoff, score, source, reviewer):
    """Attribute a ticket to a bay and materialise its bucket sample once."""
    sample = conn.execute(select(water_checks)
                          .where(water_checks.c.code == ticket['code'])).mappings().first()
    if sample is None:
        insert(conn, water_checks, code=ticket['code'], bay=bay,
               expected_l=ticket['expected_l'], actual_l=ticket['actual_l'],
               cloud_ntu=ticket['cloud_ntu'], baseline=False)
    else:
        # Resuming a run may find the sample already written; it must describe
        # the same ticket, otherwise the code is genuinely taken.
        need(not sample['baseline'] and sample['bay'] == bay
             and math.isclose(sample['expected_l'], ticket['expected_l'], rel_tol=1e-9, abs_tol=1e-9)
             and math.isclose(sample['actual_l'], ticket['actual_l'], rel_tol=1e-9, abs_tol=1e-9)
             and math.isclose(sample['cloud_ntu'], ticket['cloud_ntu'], rel_tol=1e-9, abs_tol=1e-9),
             '桶样编号已被其他记录占用')
    update(conn, weigh_tickets, ticket['code'], state='已入账', bay=bay,
           distance=round(distance, 5), cutoff=round(cutoff, 5), score=round(score, 5),
           source=source, reviewer=reviewer, updated_at=_now())


def _post_pending(conn, batch, models, lock=False):
    """Re-run the assignment over the still-待认 tickets of a batch."""
    rows = _batch_tickets(conn, batch, lock=lock)
    taken = {row['bay'] for row in rows if row['state'] == '已入账' and row['bay']}
    pending = {row['code']: row for row in rows if row['state'] == '待认'}
    bays = [bay for bay in models if bay not in taken]

    cache = {}
    scores = {}
    for code, row in pending.items():
        values = _scores(models, row)
        cache[code] = values
        for bay, (_, _, score) in values.items():
            if bay in bays and score <= ASSIGN_LIMIT:
                scores[(code, bay)] = score

    forced, _, _ = matching.forced_attributions(list(pending), bays, scores)
    for code, bay in forced.items():
        distance, cutoff, score = cache[code][bay]
        _settle(conn, pending[code], bay, distance, cutoff, score, '自动', None)
    return len(forced)


def _summary(conn, batch, posted):
    rows = _batch_tickets(conn, batch)
    booked = sum(1 for row in rows if row['state'] == '已入账')
    pending = len(rows) - booked
    return {'batch': batch, 'posted': posted, 'booked': booked, 'pending': pending,
            'status': f'本次入账 {posted} 单，累计已入账 {booked} 单，待认 {pending} 单',
            'tickets': rows}


def intake(conn, user, data):
    """Enter one rain-damaged ticket alongside the rest of its batch.

    Re-submitting an interrupted run is safe: an identical ticket returns the
    existing row instead of creating a second one.
    """
    need(data.expected_l > 0 and 0 <= data.actual_l and 0 <= data.cloud_ntu,
         '秤单读数超出有效量程')
    existing = conn.execute(select(weigh_tickets)
                            .where(weigh_tickets.c.code == data.code)).mappings().first()
    if existing is not None:
        existing = dict(existing)
        need(_same_readings(existing, data.model_dump()), '秤单编号已存在且读数不符')
        return existing
    batch = conn.execute(select(weigh_batches)
                         .where(weigh_batches.c.code == data.batch)).mappings().first()
    if batch is None:
        insert(conn, weigh_batches, code=data.batch, created_at=_now())
    return insert(conn, weigh_tickets, code=data.code, batch=data.batch,
                  expected_l=data.expected_l, actual_l=data.actual_l, cloud_ntu=data.cloud_ntu,
                  state='待认', bay=None, distance=None, cutoff=None, score=None,
                  source=None, reviewer=None, updated_at=_now())


def auto_post(conn, user, data):
    """Post every ticket whose bay is the same in all optimal assignments."""
    get(conn, weigh_batches, data.batch, lock=True)
    posted = _post_pending(conn, data.batch, _models(conn), lock=True)
    return _summary(conn, data.batch, posted)


def claim(conn, user, data):
    """A reviewer pins one ticket to a bay; the rest of the batch is re-run.

    Reviewers may claim while an auto-post is running: both operations take the
    batch row lock, so the second one always re-reads the remaining tickets and
    re-solves the assignment over them.
    """
    # Resolve the batch first; the batch lock is the serialisation point.
    batch = conn.execute(select(weigh_tickets.c.batch)
                         .where(weigh_tickets.c.code == data.ticket)).scalar()
    need(batch is not None, f'找不到 {data.ticket}')
    get(conn, weigh_batches, batch, lock=True)
    ticket = get(conn, weigh_tickets, data.ticket, lock=True)
    need(ticket['state'] == '待认', '该秤单已归属，不能重复认领')

    models = _models(conn)
    need(data.bay in models, '该工位可用基线不足，无法计算稳健距离')
    values = _scores(models, ticket).get(data.bay)
    need(values is not None and values[2] <= ASSIGN_LIMIT, '该秤单在此工位超过留出阈值')

    others = [row for row in _batch_tickets(conn, ticket['batch'])
              if row['code'] != ticket['code'] and row['state'] == '已入账' and row['bay'] == data.bay]
    need(not others, '该工位在本批已有秤单')

    _settle(conn, ticket, data.bay, values[0], values[1], values[2], '复核员', user['sub'])
    posted = _post_pending(conn, ticket['batch'], models, lock=True)
    return _summary(conn, ticket['batch'], posted + 1)
