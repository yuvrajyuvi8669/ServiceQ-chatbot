from .prompts import *
from .formatters import *
from app.core.llm_config import get_llm


# =====================================================
# MAP TOOL RESULTS TO PROMPTS
# =====================================================
# from app.core.agent import log_prompt

def build_prompt_context(tool_result, is_status_query=False):
    """Map tool results to specific prompts"""

    if not tool_result:
        return "", ""

    tool_type = tool_result.get("type")
    status = tool_result.get("status")

    # LOGIN SUCCESS
    if tool_type == "login" and status == "success":
        return LOGIN_PROMPT, ""

    # LIST OF TICKETS
    if tool_type == "tickets":

        tickets = tool_result.get("data", [])

        if is_status_query:
            return TICKET_STATUS_INTELLIGENT_PROMPT, format_ticket_list(tickets)

        return TICKET_LIST_PROMPT, format_ticket_list(tickets)

    # SINGLE TICKET DETAILS
    if tool_type == "ticket":

        ticket = tool_result.get("data")

        return TICKET_SINGLE_PROMPT, format_single_ticket(ticket)

    # AUTH REQUIRED
    if tool_type == "auth":

        return AUTH_REQUIRED_PROMPT, ""

    return "", ""


# =====================================================
# BUILD LLM RESPONSE
# =====================================================

def build_llm_response(context, conversation_history):
    """Generate LLM response given context and conversation history"""

    llm = get_llm()

    prompt = f"""
{RESPONSE_PROMPT}

==============================
SYSTEM CONTEXT
==============================
{context.get("system_context")}

==============================
STATE CONTEXT
==============================
{context.get("state_context")}

==============================
CONVERSATION HISTORY
==============================
{conversation_history}

Generate a helpful response for the user based on the above context.
"""

    print(prompt, "LLM PROMPT")

    return llm.stream(prompt)


# =====================================================
# BUILD LLM CONTEXT
# =====================================================

def build_llm_context(state):
    """Build complete context from agent state"""

    context = {}

    # =====================================================
    # STATE CONTEXT (SESSION STATE)
    # =====================================================

    state_context = {
        "current_flow": state.get("current_flow"),
        "authentication": {
            "status": state.get("auth_status"),
            "missing_fields": state.get("auth_missing_fields"),
            "error": state.get("auth_error")
        }
    }

    # =====================================================
    # SYSTEM CONTEXT (FACTUAL DATA)
    # =====================================================

    system_context = {}

    # USER INFORMATION
    user_info = state.get("user_info")

    if user_info:

        system_context["user_identity"] = {
            "name": user_info.get("name"),
            "email": user_info.get("email"),
            "role": user_info.get("role"),   # fixed key
            "company": user_info.get("company_name")
        }

    else:
        system_context["user_identity"] = None


    # TICKET SUMMARY (if available)
    ticket_summary = state.get("ticket_summary")

    if ticket_summary:

        system_context["ticket_summary"] = {
            "total_tickets": ticket_summary.get("total_tickets"),
            "open_tickets": ticket_summary.get("open_tickets"),
            "sla_breached_tickets": ticket_summary.get("sla_breached_tickets")
        }

    else:
        system_context["ticket_summary"] = None


    # IMPORTANT TICKET ALERTS
    open_tickets = state.get("open_tickets", [])
    breached = state.get("sla_breached_tickets", [])

    system_context["important_ticket_alerts"] = {
        "open_ticket_sample": open_tickets[:3],
        "sla_breached_sample": breached[:3],
        "sla_breached_count": len(breached)
    }


    # TOOL RESULT
    tool_result = state.get("tool_result")

    if tool_result:
        system_context["tool_result"] = tool_result
    else:
        system_context["tool_result"] = None


    # =====================================================
    # FINAL CONTEXT
    # =====================================================

    context["state_context"] = state_context
    context["system_context"] = system_context

    return context  