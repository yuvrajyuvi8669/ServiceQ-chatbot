"""
Session management for the chatbot
Stores user authentication state and tokens
"""

import logging
from typing import Optional, Dict, Any
from datetime import datetime

logger = logging.getLogger("ChatbotSession")

_sessions: Dict[str, Dict[str, Any]] = {}


def create_session(session_id: str, user_info: Dict[str, Any], token: str) -> None:

    _sessions[session_id] = {
        "user_id": user_info.get("id"),
        "username": user_info.get("username"),
        "name": user_info.get("name"),
        "email": user_info.get("email"),
        "role": user_info.get("role"),
        "company_id": user_info.get("company_id"),
        "company_name": user_info.get("company_name"),
        "team_name": user_info.get("team_name"),
        "token": token,
        "created_at": datetime.utcnow().isoformat(),
        "last_activity": datetime.utcnow().isoformat(),
    }
    print("===== SESSION CREATED =====")
    print("SESSION ID:", session_id)
    print("TOKEN:", token)
    print("SESSION DATA:", _sessions.get(session_id))
    print("===========================")
    logger.info(f"Session created for {user_info.get('username')}")
    logger.debug(f"Session data: {_sessions[session_id]}")
    logger.debug(f"Token stored for session {session_id}: {token[:8]} ...")


def get_session(session_id: str) -> Optional[Dict[str, Any]]:

    session = _sessions.get(session_id)

    if session:
        session["last_activity"] = datetime.utcnow().isoformat()

    return session


def get_token(session_id: str) -> Optional[str]:

    session = get_session(session_id)

    if session:
        return session.get("token")

    return None


def is_logged_in(session_id: str) -> bool:
    return session_id in _sessions


def get_user_info(session_id: str) -> Optional[Dict[str, Any]]:

    session = get_session(session_id)

    if not session:
        return None

    return {
        "user_id": session.get("user_id"),
        "username": session.get("username"),
        "name": session.get("name"),
        "email": session.get("email"),
        "role": session.get("role"),
        "company_id": session.get("company_id"),
        "company_name": session.get("company_name"),
        "team_name": session.get("team_name"),
    }


def clear_session(session_id: str):

    if session_id in _sessions:
        del _sessions[session_id]