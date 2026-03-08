from pydantic import BaseModel
from typing import Optional


# ---------- CREATE ----------
class CreateTicketRequest(BaseModel):
    subject: str
    description: str
    priority: str
    company_id: int
    created_by: int   # user id


class TicketResponse(BaseModel):
    id: int
    ticket_no: str
    subject: str
    description: str
    status: str
    priority: str
    company_id: int
    created_by: int
    assigned_to: Optional[int]
    assigned_team: Optional[str]



from db import get_connection
from datetime import datetime


def generate_ticket_number():
    now = datetime.now()
    return f"TCK-{now.strftime('%Y%m%d%H%M%S')}"


def create_ticket(data: CreateTicketRequest):
    conn = get_connection()

    ticket_no = generate_ticket_number()

    cur = conn.execute("""
        INSERT INTO tickets
        (ticket_no, subject, description, status, priority,
         company_id, created_by)
        VALUES (?, ?, ?, 'open', ?, ?, ?)
    """, (
        ticket_no,
        data.subject,
        data.description,
        data.priority,
        data.company_id,
        data.created_by
    ))

    ticket_id = cur.lastrowid

    # Activity log
    conn.execute("""
        INSERT INTO ticket_activity
        (ticket_id, action, performed_by, note)
        VALUES (?, 'created', ?, 'Ticket created')
    """, (ticket_id, data.created_by))

    conn.commit()

    ticket = conn.execute("""
        SELECT * FROM tickets WHERE id=?
    """, (ticket_id,)).fetchone()

    conn.close()
    return dict(ticket)
