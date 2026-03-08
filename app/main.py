import logging
import sys
import os
from fastapi import FastAPI, Depends, HTTPException
from datetime import datetime

from db import get_db
from models import TicketCreate, TicketUpdate
from dependencies import get_current_user
from auth.auth import router as auth_router

# ------------------------------------------------
# Logging
# ------------------------------------------------
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s"
)

logger = logging.getLogger("ServiceQ API")

# ------------------------------------------------
# FastAPI App
# ------------------------------------------------
app = FastAPI(title="ServiceQ Async API")

# ------------------------------------------------
# Chatbot Router
# ------------------------------------------------
try:
    from chatbot.app.routers.chatbot_router import router as chatbot_router
    app.include_router(chatbot_router)
    logger.info("✓ Chatbot router registered")
except Exception as e:
    logger.warning(f"Chatbot router not available: {e}")

app.include_router(auth_router)

# ------------------------------------------------
# CREATE TICKET
# ------------------------------------------------
@app.post("/api/tickets")
async def create_ticket(data: TicketCreate, user_data=Depends(get_current_user)):

    db = await get_db()

    user_id = user_data["user_id"]
    company_id = user_data["company_id"]

    ticket_no = f"TCK-{datetime.now().strftime('%Y%m%d%H%M%S')}"

    now = datetime.utcnow().isoformat()

    cursor = await db.execute(
        """
        INSERT INTO tickets
        (ticket_no, subject, description, created_by, company_id, created_at, status, priority)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            ticket_no,
            data.subject,
            data.description,
            user_id,
            company_id,
            now,
            "open",
            data.priority or "medium",
        )
    )

    await db.commit()

    ticket_id = cursor.lastrowid

    return {
        "success": True,
        "data": {
            "ticket_id": ticket_id,
            "ticket_no": ticket_no,
            "message": "Ticket created successfully"
        }
    }


# ------------------------------------------------
# GET MY TICKETS
# ------------------------------------------------
@app.get("/api/tickets/my")
async def get_my_tickets(user_data=Depends(get_current_user)):

    db = await get_db()

    user_id = user_data["user_id"]

    cursor = await db.execute(
        """
        SELECT
        t.id,
        t.ticket_no,
        t.subject,
        t.description,
        t.status,
        t.priority,
        t.created_at,
        t.assigned_team,
        assignee.name as assigned_to_name
        FROM tickets t
        LEFT JOIN users assignee ON t.assigned_to = assignee.id
        WHERE t.created_by = ?
        ORDER BY t.created_at DESC
        """,
        (user_id,)
    )

    rows = await cursor.fetchall()

    columns = [
        "id",
        "ticket_no",
        "subject",
        "description",
        "status",
        "priority",
        "created_at",
        "assigned_team",
        "assigned_to_name"
    ]

    tickets = [dict(zip(columns, row)) for row in rows]

    return {
        "success": True,
        "data": tickets
    }


# ------------------------------------------------
# GET TICKET BY ID
# ------------------------------------------------
@app.get("/api/tickets/{ticket_id}")
async def get_ticket(ticket_id: int, user_data=Depends(get_current_user)):

    db = await get_db()

    cursor = await db.execute(
        """
        SELECT
        t.*,
        assignee.name as assigned_to_name
        FROM tickets t
        LEFT JOIN users assignee ON t.assigned_to = assignee.id
        WHERE t.id = ?
        """,
        (ticket_id,)
    )

    ticket = await cursor.fetchone()

    if not ticket:
        raise HTTPException(404, "Ticket not found")

    columns = [col[0] for col in cursor.description]

    ticket_dict = dict(zip(columns, ticket))

    return {
        "success": True,
        "data": ticket_dict
    }


# ------------------------------------------------
# GET TICKET BY TICKET NUMBER
# ------------------------------------------------
@app.get("/api/tickets/by-ticket-no/{ticket_no}")
async def get_ticket_by_ticket_no(ticket_no: str, user_data=Depends(get_current_user)):

    db = await get_db()

    cursor = await db.execute(
        """
        SELECT
        t.*,
        assignee.name as assigned_to_name
        FROM tickets t
        LEFT JOIN users assignee ON t.assigned_to = assignee.id
        WHERE t.ticket_no = ?
        """,
        (ticket_no,)
    )

    ticket = await cursor.fetchone()

    if not ticket:
        raise HTTPException(404, "Ticket not found")

    columns = [col[0] for col in cursor.description]

    ticket_dict = dict(zip(columns, ticket))

    return {
        "success": True,
        "data": ticket_dict
    }


# ------------------------------------------------
# UPDATE TICKET
# ------------------------------------------------
@app.patch("/api/tickets/{ticket_id}")
async def update_ticket(ticket_id: int, update_data: TicketUpdate, user_data=Depends(get_current_user)):

    db = await get_db()

    updates = []
    params = []

    if update_data.status:
        updates.append("status=?")
        params.append(update_data.status)

    if update_data.priority:
        updates.append("priority=?")
        params.append(update_data.priority)

    if update_data.assigned_team:
        updates.append("assigned_team=?")
        params.append(update_data.assigned_team)

    if not updates:
        return {"success": True, "message": "Nothing to update"}

    params.append(ticket_id)

    query = f"UPDATE tickets SET {', '.join(updates)} WHERE id=?"

    await db.execute(query, params)
    await db.commit()

    return {
        "success": True,
        "message": "Ticket updated"
    }


# ------------------------------------------------
# ESCALATE TICKET
# ------------------------------------------------
@app.post("/api/tickets/{ticket_id}/escalate")
async def escalate_ticket(ticket_id: int, reason: dict, user_data=Depends(get_current_user)):

    db = await get_db()

    cursor = await db.execute(
        """
        SELECT id, ticket_no, assigned_team, escalation_level
        FROM tickets
        WHERE id = ?
        """,
        (ticket_id,)
    )

    ticket = await cursor.fetchone()

    if not ticket:
        raise HTTPException(404, "Ticket not found")

    ticket_no = ticket[1]
    team = ticket[2]
    level = ticket[3] or 0

    if level == 0:
        role = "team_lead"
        new_level = 1
    elif level == 1:
        role = "manager"
        new_level = 2
    else:
        return {
            "success": False,
            "message": "Ticket already escalated to manager."
        }

    if role == "manager":

        cursor = await db.execute(
            "SELECT id, name FROM users WHERE role='manager' LIMIT 1"
        )

    else:

        cursor = await db.execute(
            "SELECT id, name FROM users WHERE team_name=? AND role=? LIMIT 1",
            (team, role)
        )

    target = await cursor.fetchone()

    if not target:
        raise HTTPException(404, "Escalation target not found")

    escalated_user_id = target[0]
    escalated_user_name = target[1]

    await db.execute(
        """
        UPDATE tickets
        SET escalation_level=?, assigned_to=?, escalated_to=?, escalated_at=?, escalation_reason=?
        WHERE id=?
        """,
        (
            new_level,
            escalated_user_id,
            escalated_user_id,
            datetime.utcnow().isoformat(),
            reason.get("reason", "User escalation"),
            ticket_id
        )
    )

    await db.commit()

    return {
        "success": True,
        "data": {
            "ticket_no": ticket_no,
            "escalated_to": escalated_user_name,
            "role": role,
            "level": new_level
        }
    }


# ------------------------------------------------
# ROOT
# ------------------------------------------------
@app.get("/")
async def root():
    return {"message": "ServiceQ API Running"}