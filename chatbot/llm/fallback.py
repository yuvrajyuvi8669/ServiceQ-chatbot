"""
Fallback response generator

Used when:
- LLM fails
- Tool result is unclear
- System errors occur

Ensures the chatbot always returns a safe response.
"""

from typing import Dict, Any, Optional


def generate_fallback_response(
    tool_result: Dict[str, Any],
    user_info: Optional[Dict[str, Any]] = None
) -> str:

    user_name = "there"

    if user_info:
        user_name = user_info.get("name", "there")

    if not isinstance(tool_result, dict):
        return f"Sorry {user_name}, I couldn't process that request. Please try again."

    tool_type = tool_result.get("type")
    status = tool_result.get("status")
    message = tool_result.get("message")

    # ------------------------------------------------
    # LOGIN FAILURE
    # ------------------------------------------------

    if tool_type == "login" and status == "error":

        return (
            message
            or "Login failed. Please check your username and password and try again."
        )

    # ------------------------------------------------
    # AUTH REQUIRED
    # ------------------------------------------------

    if tool_type == "auth" and status == "required":

        return (
            f"Hi {user_name}, you'll need to log in first so I can access your tickets."
        )

    # ------------------------------------------------
    # TICKET LIST
    # ------------------------------------------------

    if tool_type == "tickets":

        tickets = tool_result.get("data", [])
        count = len(tickets)

        if count == 0:

            return f"Hi {user_name}, you currently don't have any tickets."

        return f"I found {count} ticket(s) associated with your account."

    # ------------------------------------------------
    # SINGLE TICKET
    # ------------------------------------------------

    if tool_type == "ticket":

        ticket = tool_result.get("data")

        if ticket and isinstance(ticket, dict):

            ticket_no = ticket.get("ticket_no", "N/A")
            status = ticket.get("status", "unknown")

            return f"Ticket {ticket_no} is currently {status}."

    # ------------------------------------------------
    # CREATE TICKET SUCCESS
    # ------------------------------------------------

    if tool_type == "create_ticket" and status == "success":

        data = tool_result.get("data", {})

        ticket_no = data.get("ticket_no", "your ticket")

        return f"Your ticket {ticket_no} has been created successfully."

    # ------------------------------------------------
    # GENERIC MESSAGE
    # ------------------------------------------------

    if message:

        return message

    # ------------------------------------------------
    # FINAL FALLBACK
    # ------------------------------------------------

    return (
        f"Sorry {user_name}, something went wrong while processing your request."
        " Please try again."
    )