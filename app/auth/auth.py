import logging
from fastapi import APIRouter, HTTPException
from db import get_db
from models import LoginRequest
from auth_utils import create_token

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger("ServiceQ API")

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/login")
async def login(data: LoginRequest):
    logger.info(f"Login attempt for username/email: {data.username}")
    print(f"Login attempt for username/email: {data.username}")

    db = await get_db()

    logger.info(f"Executing DB query for username/email: {data.username}")

    cursor = await db.execute(
        "SELECT id, username, email, password, role, name, company_id, team_name FROM users WHERE username=? OR email=?",
        (data.username, data.username)
    )

    user = await cursor.fetchone()

    logger.info(f"DB query result: user found = {user is not None}")

    # If username/email not found
    if not user:
        logger.warning(f"Login failed for username/email: {data.username} - User not found")
        raise HTTPException(401, "Username or email does not exist")

    # Password incorrect
    if user[3] != data.password:
        logger.warning(f"Login failed for username/email: {data.username} - Incorrect password")
        raise HTTPException(401, "Incorrect password")

    # Get company name
    company_name = "Unknown"
    if user[6]:
        company_cursor = await db.execute(
            "SELECT name FROM companies WHERE id = ?",
            (user[6],)
        )
        company = await company_cursor.fetchone()
        if company:
            company_name = company[0]

    # Generate token
    token = create_token(user[0])
    logger.info(f"Login successful for user_id: {user[0]}")

    # -----------------------------
    # Fetch Tickets for Summary
    # -----------------------------

    ticket_cursor = await db.execute(
        """
        SELECT ticket_no, subject, status, priority, sla_breached
        FROM tickets
        WHERE company_id = ?
        """,
        (user[6],)
    )

    tickets = await ticket_cursor.fetchall()

    open_tickets = []
    sla_breached_tickets = []

    for t in tickets:
        ticket_data = {
            "ticket_no": t[0],
            "subject": t[1],
            "status": t[2],
            "priority": t[3]
        }

        if t[2] == "open":
            open_tickets.append(ticket_data)

        if t[4] == 1:
            sla_breached_tickets.append(ticket_data)

    # -----------------------------
    # Ticket Summary
    # -----------------------------

    ticket_summary = {
        "total_tickets": len(tickets),
        "open_tickets": len(open_tickets),
        "sla_breached_tickets": len(sla_breached_tickets)
    }

    # -----------------------------
    # LLM Friendly Summary
    # -----------------------------

    llm_account_summary = (
        f"User {user[5]} from {company_name} currently has "
        f"{len(open_tickets)} open tickets and "
        f"{len(sla_breached_tickets)} tickets have breached SLA."
    )

    # -----------------------------
    # Response
    # -----------------------------

    return {
        "success": True,
        "data": {
            "user": {
                "id": user[0],
                "username": user[1],
                "email": user[2],
                "role": user[4],
                "name": user[5],
                "company_id": user[6],
                "company_name": company_name,
                "team_name": user[7] if len(user) > 7 else None
            },
            "access_token": token,

            # Ticket Insights
            "ticket_summary": ticket_summary,

            # Ticket Lists
            "open_tickets": open_tickets[:10],
            "sla_breached_tickets": sla_breached_tickets,

            # LLM Context
            "llm_account_summary": llm_account_summary
        }
    }