from fastapi import APIRouter, Depends
from sqlalchemy import select

from core.audit import record
from core.auth import actor, allow
from core.db import transaction
from core.records import scan
from domain import weigh_tickets_service as service
from domain.weigh_tickets_model import weigh_batches, weigh_tickets
from domain.weigh_tickets_schemas import AutoPost, ClaimTicket, IntakeTicket

router = APIRouter()


@router.get('/weigh_batches')
def list_weigh_batches(user=Depends(actor)):
    with transaction() as conn:
        return scan(conn, weigh_batches)


@router.get('/weigh_tickets')
def list_weigh_tickets(batch: str | None = None, user=Depends(actor)):
    with transaction() as conn:
        query = select(weigh_tickets).order_by(weigh_tickets.c.code)
        if batch:
            query = query.where(weigh_tickets.c.batch == batch)
        return [dict(row) for row in conn.execute(query).mappings()]


@router.post('/weigh_tickets/intake')
def intake_ticket(data: IntakeTicket, user=Depends(actor)):
    allow(user, ('operator', 'reviewer'))
    with transaction() as conn:
        output = service.intake(conn, user, data)
        record(conn, user, 'weigh_tickets.intake')
        return output


@router.post('/weigh_tickets/auto-post')
def auto_post(data: AutoPost, user=Depends(actor)):
    allow(user, ('operator', 'reviewer'))
    with transaction() as conn:
        output = service.auto_post(conn, user, data)
        record(conn, user, 'weigh_tickets.auto_post')
        return output


@router.post('/weigh_tickets/claim')
def claim_ticket(data: ClaimTicket, user=Depends(actor)):
    allow(user, ('reviewer',))
    with transaction() as conn:
        output = service.claim(conn, user, data)
        record(conn, user, 'weigh_tickets.claim')
        return output
