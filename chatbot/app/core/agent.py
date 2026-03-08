"""
ServiceQ Production Agent using LangGraph
"""

# =====================================================
# IMPORTS
# =====================================================

import json
from typing import TypedDict, Optional

from pydantic import BaseModel

from langchain_core.messages import (
    HumanMessage,
    AIMessage,
    SystemMessage,
    ToolMessage,
    BaseMessage
)

from langgraph.graph import StateGraph, END

from langgraph.checkpoint.memory import MemorySaver

from app.tools.tools import create_ticket_tool, login_tool, get_my_tickets_tool, get_ticket_status_tool,escalate_ticket_tool
from app.core.session import is_logged_in
from app.core.llm_config import get_time_greeting, get_llm
from llm.response_builder import build_llm_context, build_llm_response
from llm.prompts import ROUTER_PROMPT

# =====================================================
# MEMORY / LLM
# =====================================================

memory = MemorySaver()

llm = get_llm()

# =====================================================
# DEBUG LOGGER
# =====================================================

DEBUG = True

def log_flow(step: str):
    if DEBUG:
        print(f"\n🔁 FLOW → {step}")

def log_prompt(prompt):
    if DEBUG:
        print("\n🧠 LLM PROMPT\n")
        print(prompt)
        print("\n------------------------\n")




# =====================================================
# TOOLS
# =====================================================

TOOLS = {
    "login_tool": login_tool,
    "get_my_tickets_tool": get_my_tickets_tool,
    "get_ticket_status_tool": get_ticket_status_tool,
    "create_ticket_tool": create_ticket_tool,
    "escalate_ticket_tool": escalate_ticket_tool
}

# =====================================================
# STATE
# =====================================================

class ChatState(TypedDict):
    session_id: str
    messages: list[BaseMessage]

    current_flow: str

    auth_status: str
    auth_slots: dict
    auth_missing_fields: list
    auth_error: Optional[str]

    user_info: dict

    tool_result: dict
    response: str
    ticket_index_map: dict
    last_ticket_id: Optional[str]
    ticket_summary: dict
    open_tickets: list
    sla_breached_tickets: list

# =====================================================
# STRUCTURED MODELS
# =====================================================

class RouterIntent(BaseModel):
    intent: str


class CredentialExtract(BaseModel):
    username: Optional[str] = None
    password: Optional[str] = None


class TicketExtract(BaseModel):
    subject: Optional[str] = None
    description: Optional[str] = None
    priority: Optional[str] = "medium"


class TicketIdentifierExtract(BaseModel):
    ticket_identifier: Optional[str] = None


# =====================================================
# UTILITIES
# =====================================================
import re

def mask_sensitive_data(text: str) -> str:
    """
    Mask passwords or sensitive values before sending to LLM
    """

    # mask patterns like: password is xxx
    text = re.sub(
        r"(password\s*(is|:)?\s*)(\S+)",
        r"\1********",
        text,
        flags=re.IGNORECASE
    )

    # mask patterns like: pass xxx
    text = re.sub(
        r"(pass\s*)(\S+)",
        r"\1********",
        text,
        flags=re.IGNORECASE
    )

    return text
def format_conversation_history(messages, max_turns=2):

    cleaned = []

    for msg in messages:

        if isinstance(msg, HumanMessage):

            user_text = msg.content.strip()

            # Mask sensitive info
            user_text = mask_sensitive_data(user_text)

            cleaned.append(f"User: {user_text}")

        elif isinstance(msg, AIMessage):

            if msg.tool_calls:
                continue

            if msg.content.strip():
                cleaned.append(f"Assistant: {msg.content.strip()}")

    cleaned = cleaned[-max_turns * 2:]

    return "\n".join(cleaned)


def extract_credentials(message: str):

    extractor = llm.with_structured_output(CredentialExtract)

    result = extractor.invoke([
        SystemMessage(
            content="""
Extract login credentials from the user message.

Rules:
- Extract username if present
- Extract password if present
- Password may appear alone like "Client@123"
- If missing return null
"""
        ),
        HumanMessage(content=message)
    ])

    return result


def extract_ticket_details(message: str):
    """Extract ticket creation details from user message"""
    extractor = llm.with_structured_output(TicketExtract)

    result = extractor.invoke([
        SystemMessage(
            content="""
Extract ticket creation details from the user message.

Rules:
- subject: Main issue title or problem summary (short, required)
- description: Detailed explanation of the problem (detailed, required)
- priority: Ticket priority level (low, medium, high; default: medium)
- If any information is missing, return null for that field
- User may say "my printer isn't working" → subject="Printer Issue", description="Printer not working"
- User may say "high priority" → priority="high"
- Extract keywords like: urgent/critical → high priority, important → medium priority
"""
        ),
        HumanMessage(content=message)
    ])

    return result


def extract_ticket_identifier(message: str):
    """Extract ticket number/ID from user message"""
    extractor = llm.with_structured_output(TicketIdentifierExtract)

    result = extractor.invoke([
        SystemMessage(
            content="""
Extract ticket identifier (ticket number or ID) from the user message.

Rules:
- Look for patterns like: TCK-12345, TCK-20260307183102, ticket 123, ID 45, etc.
- ticket_identifier: Extract the ticket number or ID if present (e.g., "TCK-12345" or "12345")
- If no ticket identifier found, return null
- User may say "check ticket TCK-20260307183102" → ticket_identifier="TCK-20260307183102"
- User may say "show me ticket 123" → ticket_identifier="123"
- User may say "check my first ticket" → ticket_identifier=null (no specific ticket identifier)
"""
        ),
        HumanMessage(content=message)
    ])

    return result


# =====================================================
# NODE: START
# =====================================================
def start_node(state: ChatState):

    log_flow("start_node")

    messages = state.get("messages", [])

    if not messages:
        return state

    if len(messages) == 1:

        text = messages[-1].content.lower()

        greetings = ["hi", "hello", "hey"]

        if any(g in text for g in greetings):

            greeting = get_time_greeting()

            msg = f"{greeting}! I am the ServiceQ Intelligent Support Assistant. How may I assist you?"

            state["messages"].append(AIMessage(content=msg))
            state["response"] = msg

    return state

def auth_guard_node(state: ChatState):

    log_flow("auth_guard")

    if is_logged_in(state.get("session_id")):
        state["auth_status"] = "LOGGED_IN"
        return state

    state["current_flow"] = "login"
    return state

# =====================================================
# NODE: ROUTER
# =====================================================

def router_node(state: ChatState) -> ChatState:

    log_flow("router")

    messages = state.get("messages", [])
    if not messages:
        return state

    last_message = messages[-1].content

    router = llm.with_structured_output(RouterIntent)

    result = router.invoke([
        SystemMessage(content=ROUTER_PROMPT),
        HumanMessage(content=last_message)
    ])

    state["current_flow"] = result.intent

    return state

# =====================================================
# FLOW ROUTER
# =====================================================
def flow_router(state: ChatState):

    flow = state.get("current_flow")

    log_flow(f"flow_router → {flow}")

    if flow == "login":
        return "login_flow"

    if flow in ["create_ticket", "my_tickets", "ticket_status"]:
        return "auth_guard"

    return "auth_guard"

def inject_session_id(result, session_id):

    if not hasattr(result, "tool_calls"):
        return

    for call in result.tool_calls:

        if "args" not in call:
            call["args"] = {}

        call["args"]["session_id"] = session_id

def resolve_ticket_reference(message, state):

    message = message.lower()

    index_map = state.get("ticket_index_map", {})

    if "first" in message:
        return index_map.get("1")

    if "second" in message:
        return index_map.get("2")

    if "third" in message:
        return index_map.get("3")

    if "fourth" in message:
        return index_map.get("4")

    return None

def assistant_agent_node(state: ChatState):

    log_flow("assistant_agent")

    messages = state.get("messages", [])
    session_id = state.get("session_id")
    flow = state.get("current_flow")

    if not messages:
        return state

    last_message = messages[-1].content

    # =========================================
    # CREATE TICKET
    # =========================================
    if flow == "create_ticket":

        extracted = extract_ticket_details(last_message)

        context_msg = f"""
User wants to create a support ticket.

Subject: {extracted.subject or "missing"}
Description: {extracted.description or "missing"}
Priority: {extracted.priority or "medium"}

If any information is missing ask the user.
If all details are available call create_ticket_tool.
"""

        agent_llm = llm.bind_tools([create_ticket_tool])

        result = agent_llm.invoke(
            messages + [SystemMessage(content=context_msg)]
        )

        inject_session_id(result, session_id)

        state["messages"].append(result)

        return state

    # =========================================
    # MY TICKETS
    # =========================================
    if flow == "my_tickets":

        agent_llm = llm.bind_tools([get_my_tickets_tool])

        result = agent_llm.invoke(messages)

        inject_session_id(result, session_id)

        state["messages"].append(result)

        return state

    # =========================================
    # TICKET STATUS
    # =========================================
    if flow == "ticket_status":

        # try explicit ticket number
        extracted = extract_ticket_identifier(last_message)

        ticket_id = extracted.ticket_identifier

        # resolve first/second ticket
        if not ticket_id:
            ticket_id = resolve_ticket_reference(last_message, state)

        if ticket_id:

            agent_llm = llm.bind_tools([get_ticket_status_tool])

            result = agent_llm.invoke(messages)

            inject_session_id(result, session_id)

            if result.tool_calls:
                result.tool_calls[0]["args"]["ticket_identifier"] = ticket_id

            state["last_ticket_id"] = ticket_id

            state["messages"].append(result)

            return state

# =========================================
# ESCALATE TICKET
# =========================================
    if flow == "escalate_ticket":

        extracted = extract_ticket_identifier(last_message)

        ticket_id = extracted.ticket_identifier

        # fallback to previous ticket in conversation
        if not ticket_id:
            ticket_id = state.get("last_ticket_id")

        if not ticket_id:
            state["messages"].append(
                AIMessage(content="Please tell me which ticket you want to escalate.")
            )
            return state

        # Reason from user message
        reason = last_message.strip()

        if not reason:
            reason = "User requested escalation"

        agent_llm = llm.bind_tools([escalate_ticket_tool])

        result = agent_llm.invoke(messages)

        inject_session_id(result, session_id)

        if result.tool_calls:
            result.tool_calls[0]["args"]["ticket_id"] = ticket_id
            result.tool_calls[0]["args"]["reason"] = reason

        state["messages"].append(result)

        return state
    # =========================================
    # DEFAULT
    # =========================================
    return state
def login_state_router(state: ChatState):

    log_flow("login_state_router")

    status = state.get("auth_status")

    if status == "COLLECTING_CREDENTIALS":
        return "response"

    if status == "READY_FOR_LOGIN":
        return "execute_tools"

    if status == "LOGGED_IN":
        return "response"

    if status == "FAILED":
        return "login_flow"

    return "response"
def tool_state_router(state: ChatState):

    log_flow("tool_state_router")

    status = state.get("auth_status")

    if status == "LOGGED_IN":
        return "response"

    if status == "FAILED":
        return "login_flow"

    return "response"

# =====================================================
# LOGIN FLOW
# =====================================================

def login_flow(state: ChatState) -> ChatState:

    log_flow("login_flow")

    messages = state.get("messages", [])
    session_id = state.get("session_id")

    slots = state.get("auth_slots", {"username": None, "password": None})

    user_message = messages[-1].content

    extracted = extract_credentials(user_message)

    if extracted.username:
        slots["username"] = extracted.username

    if extracted.password:
        slots["password"] = extracted.password

    state["auth_slots"] = slots

    missing = [k for k, v in slots.items() if not v]
    state["auth_missing_fields"] = missing

    if missing:
        state["auth_status"] = "COLLECTING_CREDENTIALS"
        return state

    state["auth_status"] = "READY_FOR_LOGIN"

    state["messages"].append(
        AIMessage(
            content="",
            tool_calls=[{
                "name": "login_tool",
                "args": {
                    "username": slots["username"],
                    "password": slots["password"],
                    "session_id": session_id
                },
                "id": "login_call"
            }]
        )
    )

    return state

# =====================================================
# TOOL EXECUTION
# =====================================================
def execute_tools(state: ChatState):

    log_flow("execute_tools")

    messages = state.get("messages", [])
    last_message = messages[-1]

    if not getattr(last_message, "tool_calls", None):
        return state

    for call in last_message.tool_calls:

        tool_name = call.get("name")
        tool_args = call.get("args", {})

        tool = TOOLS.get(tool_name)

        if not tool:
            continue

        log_flow(f"running tool → {tool_name}")

        result = tool.func(**tool_args)

        state["tool_result"] = result

        messages.append(
            ToolMessage(
                content=json.dumps(result),
                tool_call_id=call["id"]
            )
        )

        # =========================================
        # LOGIN RESULT
        # =========================================
        if result.get("type") == "login":

            if result.get("status") == "success":

                login_data = result.get("data", {})

                state["auth_status"] = "LOGGED_IN"

                state["user_info"] = login_data.get("user", {})
                state["ticket_summary"] = login_data.get("ticket_summary", {})
                state["open_tickets"] = login_data.get("open_tickets", [])
                state["sla_breached_tickets"] = login_data.get("sla_breached_tickets", [])

            else:

                state["auth_status"] = "FAILED"
                state["auth_error"] = result.get("message")

        # =========================================
        # MY TICKETS RESULT
        # =========================================
        elif result.get("type") == "tickets" and result.get("status") == "success":

            tickets = result.get("data", [])

            # store ticket list
            state["open_tickets"] = tickets

            # build index mapping for natural language references
            index_map = {}

            for i, t in enumerate(tickets):
                index_map[str(i + 1)] = t.get("ticket_no")

            state["ticket_index_map"] = index_map

        # =========================================
        # SINGLE TICKET RESULT
        # =========================================
        elif result.get("type") == "ticket" and result.get("status") == "success":

            ticket = result.get("data", {})

            # remember last referenced ticket
            state["last_ticket_id"] = ticket.get("ticket_no")

        # =========================================
        # CREATE TICKET RESULT
        # =========================================
        elif result.get("type") == "create_ticket" and result.get("status") == "success":

            ticket = result.get("ticket", {})

            state["last_ticket_id"] = ticket.get("ticket_no")

        # =========================================
        # ESCALATION RESULT
        # =========================================
        elif result.get("type") == "escalate_ticket":

            # keep reference to escalated ticket
            state["last_ticket_id"] = result.get("ticket_no")

    state["messages"] = messages

    return state
# =====================================================
# RESPONSE NODE
# =====================================================

def generate_response_node(state: ChatState):

    log_flow("response")

    messages = state.get("messages", [])

    conversation_history = format_conversation_history(messages)

    context = build_llm_context(state)

    prompt_stream = build_llm_response(
        context=context,
        conversation_history=conversation_history
    )

    response = ""

    for chunk in prompt_stream:
        if hasattr(chunk, "content") and chunk.content:
            response += chunk.content

    state["response"] = response

    state["messages"].append(AIMessage(content=response))

    state["tool_result"] = None

    return state






















def auth_router(state: ChatState):

    log_flow("auth_router")

    status = state.get("auth_status")
    flow = state.get("current_flow")

    if status == "LOGGED_IN":
        return "assistant_agent"

    return "login_flow"
# =====================================================
# GRAPH BUILDER
# =====================================================
import os
import subprocess


def export_graph_png(graph):

    try:

        # Directory where this file exists
        base_dir = os.path.dirname(os.path.abspath(__file__))

        mermaid_file = os.path.join(base_dir, "serviceq_agent_graph.mmd")
        png_file = os.path.join(base_dir, "serviceq_agent_graph.png")

        mermaid_text = graph.get_graph().draw_mermaid()

        with open(mermaid_file, "w") as f:
            f.write(mermaid_text)

        subprocess.run(
            ["mmdc", "-i", mermaid_file, "-o", png_file],
            check=True
        )

        print(f"\n📊 LangGraph diagram generated → {png_file}")

    except Exception as e:

        print("Graph export skipped:", str(e))
def get_graph():

    builder = StateGraph(ChatState)

    # =========================
    # NODES
    # =========================

    builder.add_node("start", start_node)
    builder.add_node("router", router_node)
    builder.add_node("auth_guard", auth_guard_node)
    builder.add_node("login_flow", login_flow)
    builder.add_node("assistant_agent", assistant_agent_node)
    builder.add_node("execute_tools", execute_tools)
    builder.add_node("response", generate_response_node)

    # =========================
    # ENTRY
    # =========================

    builder.set_entry_point("start")

    # =========================
    # BASIC FLOW
    # =========================

    builder.add_edge("start", "router")

    # =========================
    # LOGIN STATE MACHINE
    # =========================

    builder.add_conditional_edges(
        "login_flow",
        login_state_router,
        {
            "response": "response",
            "execute_tools": "execute_tools"
        }
    )

    # =========================
    # INTENT ROUTER
    # =========================

    builder.add_conditional_edges(
        "router",
        flow_router,
        {
            "login_flow": "login_flow",
            "auth_guard": "auth_guard"
        }
    )

    # =========================
    # AUTH GUARD
    # =========================

    builder.add_conditional_edges(
        "auth_guard",
        auth_router,
        {
            "assistant_agent": "assistant_agent",
            "login_flow": "login_flow"
        }
    )

    # =========================
    # AGENT → TOOLS
    # =========================

    builder.add_edge("assistant_agent", "execute_tools")

    # =========================
    # TOOL ROUTER
    # =========================

    builder.add_conditional_edges(
        "execute_tools",
        tool_state_router,
        {
            "response": "response",
            "login_flow": "login_flow"
        }
    )

    # =========================
    # FINAL RESPONSE
    # =========================

    builder.add_edge("response", END)

    # =========================
    # COMPILE GRAPH
    # =========================

    graph = builder.compile(checkpointer=memory)

    # =========================
    # EXPORT GRAPH VISUAL
    # =========================

    export_graph_png(graph)

    return graph