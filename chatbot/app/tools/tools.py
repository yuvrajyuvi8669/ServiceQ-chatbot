"""
Tools for the ServicQ Chatbot
"""
import httpx
import logging
from typing import Optional, Dict, Any, List
from datetime import datetime
from langchain_core.tools import tool
from pydantic import BaseModel

from app.config.config import (
    AUTH_LOGIN_URL,
    API_TICKETS_URL,
    API_TICKETS_MY_URL,
    API_TICKET_BY_ID_URL,
    API_TICKET_BY_NO_URL,
    API_TICKET_ESCALATE_URL
)

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("ChatbotTools")

# Debug flag
DEBUG_TOOLS = True


def tool_debug_print(step: str, details: str = ""):
    """Print debug info for tools"""
    if not DEBUG_TOOLS:
        return
    timestamp = datetime.now().strftime("%H:%M:%S.%f")[:-3]
    print(f"\n 🔧 [{timestamp}] {step}")
    if details:
        print(f"{details}")


class LoginInput(BaseModel):
    username: str
    password: str
    session_id: str

from app.core.session import create_session
from app.core.session import _sessions

# =====================================================
# DATA CLEANING UTILITIES
# =====================================================

def clean_ticket_data(ticket: Dict[str, Any]) -> Dict[str, Any]:
    """
    Extract only essential ticket fields for LLM processing.
    Removes internal IDs, emails, and unnecessary metadata.
    """
    return {
        "ticket_no": ticket.get("ticket_no"),
        "subject": ticket.get("subject"),
        "description": ticket.get("description"),
        "status": ticket.get("status"),
        "priority": ticket.get("priority"),
        "created_at": ticket.get("created_at"),
        "assigned_team": ticket.get("assigned_team"),
        "assigned_to_name": ticket.get("assigned_to_name"),
    }


def clean_ticket_list(tickets: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """
    Clean a list of tickets, removing unnecessary fields.
    """
    return [clean_ticket_data(ticket) for ticket in tickets]


@tool("login_tool", args_schema=LoginInput)
def login_tool(username: str, password: str, session_id: str) -> Dict[str, Any]:
    """
    Authenticate user using username/email and password.
    """

    print("🔐 LOGIN TOOL CALLED")
    print(f"Username: {username}")
    print("===========================")

    try:
        with httpx.Client(timeout=30.0) as client:

            response = client.post(
                AUTH_LOGIN_URL,
                json={
                    "username": username,
                    "password": password
                },
            )

        # ----------------------------
        # SUCCESS RESPONSE
        # ----------------------------
        if response.status_code == 200:

            data = response.json()
            print("Login API response:", data)

            if data.get("success"):

                user_info = data["data"].get("user", {})
                token = data["data"].get("access_token")

                # Ticket insights
                ticket_summary = data["data"].get("ticket_summary", {})
                open_tickets = data["data"].get("open_tickets", [])
                sla_breached_tickets = data["data"].get("sla_breached_tickets", [])
                llm_account_summary = data["data"].get("llm_account_summary", "")

                # Create user session
                create_session(session_id, user_info, token)

                tool_debug_print("LOGIN SUCCESS", user_info.get("name"))
                tool_debug_print("TICKET SUMMARY", ticket_summary)

                return {
    "type": "login",
    "status": "success",
    "data": {

        "user": {
            "name": user_info.get("name"),
            "company_name": user_info.get("company_name"),
            "email": user_info.get("email"),
            "role": user_info.get("role")
        },

        "ticket_summary": ticket_summary,
        "open_tickets": open_tickets,
        "sla_breached_tickets": sla_breached_tickets,
        "llm_account_summary": llm_account_summary
    }
}

        # ----------------------------
        # AUTH ERROR
        # ----------------------------
        if response.status_code == 401:

            error_message = response.json().get(
                "detail", "Invalid username or password"
            )

            return {
                "type": "login",
                "status": "error",
                "message": error_message
            }

        # ----------------------------
        # OTHER SERVER ERRORS
        # ----------------------------
        return {
            "type": "login",
            "status": "error",
            "message": f"Login failed with status {response.status_code}"
        }

    except httpx.RequestError as e:

        print("Login API connection error:", str(e))

        return {
            "type": "login",
            "status": "error",
            "message": "Authentication service is currently unavailable"
        }
    # @tool("login_tool", args_schema=LoginInput)
# def login_tool(username: str, password: str, session_id: str) -> Dict[str, Any]:
def get_token(session_id: str):

    print("===== GET TOKEN DEBUG =====")
    print("REQUESTED SESSION:", session_id)
    print("ALL SESSIONS:", _sessions)

    session = _sessions.get(session_id)

    print("SESSION FOUND:", session)

    if session:
        print("TOKEN FOUND:", session.get("token"))
        return session.get("token")

    print("TOKEN NOT FOUND")
    print("===========================")

    return None

@tool("get_my_tickets_tool")
def get_my_tickets_tool(session_id: str) -> Dict[str, Any]:
    """
    Retrieve all support tickets created by the currently logged-in user.

    This tool fetches the list of tickets associated with the authenticated user.

    Returns:
        Dictionary containing:
        - success: Boolean status
        - tickets: List of ticket objects
    """
    token = get_token(session_id)
    print(f"DEBUG: get_my_tickets_tool called with session_id={session_id}, token={token}")
    if not token:

        return {
            "type": "auth",
            "status": "required",
        }

    return fetch_my_tickets(token)

def fetch_my_tickets(token: str) -> Dict[str, Any]:

    try:

        with httpx.Client(timeout=30.0) as client:

            response = client.get(
                API_TICKETS_MY_URL,
                headers={"Authorization": f"Bearer {token}"}
            )

            if response.status_code == 200:

                data = response.json()

                if data.get("success"):

                    tickets = data.get("data", [])
                    cleaned_tickets = clean_ticket_list(tickets)

                    return {
                        "type": "tickets",
                        "status": "success",
                        "data": cleaned_tickets
                    }

    except Exception:

        pass

    return {
        "type": "tickets",
        "status": "error",
        "message": "Unable to fetch tickets."
    }

class GetTicketStatusInput(BaseModel):
    ticket_identifier: str




@tool("get_ticket_status_tool", args_schema=GetTicketStatusInput)
def get_ticket_status_tool(ticket_identifier: str, session_id: str):
    """
    Retrieve detailed information for a specific ticket.

    This tool fetches the status and metadata for a given ticket number.

    Args:
        ticket_identifier: Ticket number (example: TCK-12345)

    Returns:
        Dictionary containing:
        - success: Boolean status
        - ticket: Ticket information object
    """
    token = get_token(session_id)

    if not token:

        return {
            "type": "auth",
            "status": "required"
        }

    return fetch_ticket_status(token, ticket_identifier)

def fetch_ticket_status(token: str, ticket_identifier: str) -> Dict[str, Any]:
    """Internal function to fetch single ticket with auth token"""
    tool_debug_print("FETCH TICKET STATUS", f"ID: {ticket_identifier}")
    
    # Clean the ticket identifier - remove "TCK-" prefix if present
    clean_identifier = ticket_identifier.strip()
    if clean_identifier.upper().startswith("TCK-"):
        clean_identifier = clean_identifier[4:]  # Remove "TCK-" prefix
    
    # Also handle case where there's no prefix but starts with "TCK"
    if clean_identifier.upper().startswith("TCK"):
        # Try to extract numeric part
        import re
        match = re.search(r'\d+', clean_identifier)
        if match:
            clean_identifier = match.group()
    
    tool_debug_print("CLEANED TICKET ID", f"Original: {ticket_identifier} -> Clean: {clean_identifier}")
    
    try:
        with httpx.Client(timeout=30.0) as client:
            # First try by ticket_no (with TCK- prefix if original had it)
            ticket_no = f"TCK-{clean_identifier}" if not clean_identifier.upper().startswith("TCK") else clean_identifier
            
            # Try by numeric ID first (most reliable)
            response = client.get(
                f"{API_TICKET_BY_ID_URL}/{clean_identifier}",
                headers={"Authorization": f"Bearer {token}"}
            )
            
            # If not found by ID, try by ticket_no
            if response.status_code == 404:
                response = client.get(
                    f"{API_TICKET_BY_NO_URL}/{ticket_no}",
                    headers={"Authorization": f"Bearer {token}"}
                )
            
            # If still not found, try with just the clean identifier as ticket_no
            if response.status_code == 404:
                response = client.get(
                    f"{API_TICKET_BY_NO_URL}/{clean_identifier}",
                    headers={"Authorization": f"Bearer {token}"}
                )
            
            if response.status_code == 200:
                data = response.json()
                if data.get("success"):
                    ticket = data.get("data", {})
                    cleaned_ticket = clean_ticket_data(ticket)
                    tool_debug_print("TICKET FOUND", f"No: {cleaned_ticket.get('ticket_no')}")
                    return {
                        "success": True,
                        "ticket": cleaned_ticket
                    }
            elif response.status_code == 404:
                tool_debug_print("TICKET NOT FOUND", ticket_identifier)
                return {
                    "success": False,
                    "message": f"Ticket '{ticket_identifier}' not found. Please check the ticket number and try again."
                }
            elif response.status_code == 422:
                tool_debug_print("INVALID TICKET FORMAT", f"Status: {response.status_code}")
                return {
                    "success": False,
                    "message": "Invalid ticket format. Please provide a valid ticket number (e.g., TCK-202401050123) or ticket ID."
                }
            
            tool_debug_print("FETCH FAILED", f"Status: {response.status_code}")
            return {
                "success": False,
                "message": "Failed to fetch ticket details. Please try again."
            }
            
    except Exception as e:
        tool_debug_print("FETCH ERROR", str(e))
        return {
            "success": False,
            "message": f"Unable to fetch ticket details. Please try again later."
        }


class CreateTicketInput(BaseModel):
    subject: str
    description: str
    priority: str = "medium"


@tool("create_ticket_tool", args_schema=CreateTicketInput)

def create_ticket_tool(subject: str, description: str, priority: str, session_id: str):
    """
    Create a new support ticket in ServiceQ.

    This tool submits a ticket request to the ServiceQ support system.

    Args:
        subject: Short title describing the issue
        description: Detailed explanation of the issue
        priority: Ticket priority (low, medium, high)

    Returns:
        Dictionary containing:
        - success: Boolean status
        - ticket_no: Created ticket number
    """
    token = get_token(session_id)

    if not token:

        return {
            "type": "auth",
            "status": "required"
        }

    return create_ticket(token, subject, description, priority)

def create_ticket(token: str, subject: str, description: str, priority: str = "medium") -> Dict[str, Any]:
    """Internal function to create ticket with auth token"""
    tool_debug_print("CREATE TICKET", f"Subject: {subject}")
    
    try:
        with httpx.Client(timeout=30.0) as client:
            response = client.post(
                API_TICKETS_URL,
                json={"subject": subject, "description": description, "priority": priority},
                headers={"Authorization": f"Bearer {token}"}
            )
            
            if response.status_code == 200:
                data = response.json()
                if data.get("success"):
                    ticket_data = data.get("data", {})
                    tool_debug_print("TICKET CREATED", f"No: {ticket_data.get('ticket_no')}")
                    return {
                        "success": True,
                        "message": f"Ticket created successfully! Ticket No: {ticket_data.get('ticket_no')}",
                        "ticket": ticket_data
                    }
            
            tool_debug_print("CREATE FAILED", f"Status: {response.status_code}")
            return {
                "success": False,
                "message": "Failed to create ticket. Please try again."
            }
            
    except Exception as e:
        tool_debug_print("CREATE ERROR", str(e))
        return {
            "success": False,
            "message": f"Error: {str(e)}"
        }
class EscalateTicketInput(BaseModel):
    ticket_id: int
    reason: Optional[str] = "User requested escalation"


@tool("escalate_ticket_tool", args_schema=EscalateTicketInput)
def escalate_ticket_tool(ticket_id: int, reason: str, session_id: str) -> Dict[str, Any]:
    """
    Escalate a support ticket to the next level in the support hierarchy.

    Escalation flow:
    Developer → Team Lead → Manager
    """

    token = get_token(session_id)

    if not token:
        return {
            "type": "auth",
            "status": "required"
        }

    return escalate_ticket(token, ticket_id, reason)    


def escalate_ticket(token: str, ticket_id: int, reason: str) -> Dict[str, Any]:

    tool_debug_print("ESCALATE TICKET", f"Ticket ID: {ticket_id}")

    try:

        with httpx.Client(timeout=30.0) as client:

            url = API_TICKET_ESCALATE_URL.format(ticket_id=ticket_id)

            response = client.post(
                url,
                json={"reason": reason},
                headers={"Authorization": f"Bearer {token}"}
            )

            if response.status_code == 200:

                data = response.json()

                if data.get("success"):

                    escalation_data = data.get("data", {})

                    tool_debug_print(
                        "ESCALATION SUCCESS",
                        f"Escalated to: {escalation_data.get('escalated_to')}"
                    )

                    return {
                        "type": "ticket_escalation",
                        "status": "success",
                        "data": {
                            "ticket_no": escalation_data.get("ticket_no"),
                            "escalated_to": escalation_data.get("escalated_to"),
                            "role": escalation_data.get("role"),
                            "level": escalation_data.get("level")
                        }
                    }

            return {
                "type": "ticket_escalation",
                "status": "error",
                "message": "Failed to escalate ticket."
            }

    except Exception as e:

        tool_debug_print("ESCALATE ERROR", str(e))

        return {
            "type": "ticket_escalation",
            "status": "error",
            "message": "Unable to escalate ticket."
        }