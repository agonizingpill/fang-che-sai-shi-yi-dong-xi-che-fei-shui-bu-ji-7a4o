"""SQLite-backed tests for ticket intake, posting and re-assignment."""

import math

import pytest
from sqlalchemy import create_engine, select

from core import db
from domain import weigh_tickets_service as service
from domain.wash_bays_model import wash_bays
from domain.water_checks_model import water_checks
from domain.weigh_tickets_schemas import AutoPost, ClaimTicket, IntakeTicket

import domain.overflow_cards_model  # noqa: F401  (FK targets)
import domain.water_handoffs_model  # noqa: F401

USER = {'sub': 'operator@demo.test', 'role': 'operator'}


@pytest.fixture()
def conn(tmp_path, monkeypatch):
    engine = create_engine(f'sqlite+pysqlite:///{tmp_path / "desk.db"}')
    db.metadata.create_all(engine)
    connection = engine.connect()
    yield connection
    connection.close()


def baseline(bay, code, diff, cloud, count=36):
    rows = []
    for index in range(count):
        difference = diff + 0.4 * math.sin(index / 3.3)
        turbidity = cloud + 1.2 * math.cos(index / 4.1)
        rows.append({'code': f'{code}-{index:02d}', 'bay': bay, 'expected_l': 40 + difference,
                     'actual_l': 40.0, 'cloud_ntu': turbidity, 'baseline': True})
    return rows


def setup_bays(conn, cloned=False):
    conn.execute(wash_bays.insert(), [
        {'code': 'BAY-P', 'tarp': 'L1', 'rated_l': 240, 'rubber_intact': True},
        {'code': 'BAY-R', 'tarp': 'L2', 'rated_l': 175, 'rubber_intact': True},
        {'code': 'BAY-S', 'tarp': 'L3', 'rated_l': 240, 'rubber_intact': True},
    ])
    conn.execute(water_checks.insert(), baseline('BAY-P', 'P', 1.0, 13.0))
    conn.execute(water_checks.insert(), baseline('BAY-R', 'R', 6.0, 26.0))
    if cloned:  # BAY-S looks exactly like BAY-P: tickets are genuinely ambiguous.
        rows = [dict(row) for row in baseline('BAY-P', 'S', 1.0, 13.0)]
        for row in rows:
            row['code'] = 'S' + row['code'][1:]
            row['bay'] = 'BAY-S'
        conn.execute(water_checks.insert(), rows)


def intake(conn, code, batch, diff, cloud):
    return service.intake(conn, USER, IntakeTicket(code=code, batch=batch, expected_l=40 + diff,
                                                   actual_l=40.0, cloud_ntu=cloud))


def test_auto_post_attributes_clear_tickets(conn):
    setup_bays(conn)
    intake(conn, 'WT-1', 'WB', 1.1, 13.0)
    intake(conn, 'WT-2', 'WB', 6.1, 26.0)
    summary = service.auto_post(conn, USER, AutoPost(batch='WB'))
    assert summary['pending'] == 0
    assert {ticket['code']: ticket['bay'] for ticket in summary['tickets']} == {
        'WT-1': 'BAY-P', 'WT-2': 'BAY-R'}
    assert all(ticket['state'] == '已入账' for ticket in summary['tickets'])


def test_interrupted_intake_can_resume_without_duplicating(conn):
    setup_bays(conn)
    intake(conn, 'WT-1', 'WB', 1.1, 13.0)
    service.auto_post(conn, USER, AutoPost(batch='WB'))
    # Re-sending the same ticket after a dropped connection must be a no-op.
    again = intake(conn, 'WT-1', 'WB', 1.1, 13.0)
    assert again['state'] == '已入账'
    with pytest.raises(Exception):
        intake(conn, 'WT-1', 'WB', 9.0, 9.0)
    assert service.auto_post(conn, USER, AutoPost(batch='WB'))['posted'] == 0
    samples = conn.execute(select(water_checks).where(water_checks.c.code == 'WT-1')).mappings().all()
    assert len(samples) == 1


def test_ambiguous_tickets_stay_pending_until_claimed(conn):
    setup_bays(conn, cloned=True)
    intake(conn, 'WT-1', 'WB', 1.2, 13.1)
    intake(conn, 'WT-2', 'WB', 1.2, 13.1)
    summary = service.auto_post(conn, USER, AutoPost(batch='WB'))
    assert summary['posted'] == 0
    assert {ticket['state'] for ticket in summary['tickets']} == {'待认'}
    # The reviewer pins one ticket; the remaining one falls out of the optimum.
    summary = service.claim(conn, USER, ClaimTicket(ticket='WT-1', bay='BAY-S'))
    assert summary['pending'] == 0
    assert {ticket['code']: ticket['bay'] for ticket in summary['tickets']} == {
        'WT-1': 'BAY-S', 'WT-2': 'BAY-P'}


def test_cannot_claim_over_the_line(conn):
    setup_bays(conn)
    intake(conn, 'WT-1', 'WB', 1.1, 13.0)
    with pytest.raises(Exception, match='阈值'):
        service.claim(conn, USER, ClaimTicket(ticket='WT-1', bay='BAY-R'))
