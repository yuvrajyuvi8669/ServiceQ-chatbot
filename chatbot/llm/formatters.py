from typing import List
from datetime import datetime


def format_ticket_list(tickets: List[dict]) -> str:
    """
    Format ticket list for LLM consumption.
    Focuses on essential info: ticket number, subject, status, and priority.
    """

    if not tickets:
        return "No tickets found."

    blocks = []
    blocks.append(f"Total tickets: {len(tickets)}\n")

    for idx, t in enumerate(tickets, 1):

        status_emoji = {
            "open": "🔴",
            "in_progress": "🟡",
            "closed": "🟢",
            "pending": "🟠"
        }.get(t.get('status', 'open'), "⚪")

        priority_label = {
            "low": "🟢 Low",
            "medium": "🟡 Medium",
            "high": "🔴 High",
            "critical": "🔴 Critical"
        }.get(t.get('priority', 'medium'), t.get('priority', 'Medium'))

        blocks.append(
f"""{idx}. {status_emoji} Ticket: {t.get('ticket_no')}
   Subject: {t.get('subject')}
   Status: {t.get('status').capitalize()}
   Priority: {priority_label}"""
        )

    return "\n".join(blocks)


def format_single_ticket(ticket: dict) -> str:
    """
    Format a single ticket for LLM consumption.
    Shows complete details about a specific ticket.
    """

    if not ticket:
        return "Ticket not found."

    assigned_info = "Not assigned yet"
    if ticket.get('assigned_to_name'):
        assigned_info = f"{ticket.get('assigned_to_name')}"
        if ticket.get('assigned_team'):
            assigned_info += f" ({ticket.get('assigned_team')} team)"

    created_date = ""
    if ticket.get('created_at'):
        try:
            date_obj = datetime.fromisoformat(ticket.get('created_at'))
            created_date = date_obj.strftime("%B %d, %Y at %I:%M %p")
        except:
            created_date = ticket.get('created_at')

    status_emoji = {
        "open": "🔴",
        "in_progress": "🟡",
        "closed": "🟢",
        "pending": "🟠"
    }.get(ticket.get('status', 'open'), "⚪")

    priority_label = {
        "low": "🟢 Low",
        "medium": "🟡 Medium",
        "high": "🔴 High",
        "critical": "🔴 Critical"
    }.get(ticket.get('priority', 'medium'), ticket.get('priority', 'Medium'))

    return f"""
{status_emoji} **Ticket Details**

Ticket Number: {ticket.get('ticket_no')}
Subject: {ticket.get('subject')}
Status: {ticket.get('status').capitalize()}
Priority: {priority_label}

Description:
{ticket.get('description')}

Assigned To: {assigned_info}
Created: {created_date}
"""