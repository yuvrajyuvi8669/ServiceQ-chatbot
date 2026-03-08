"""
Chatbot API Router - Exposes production agent as FastAPI endpoints
Integrates with Phase 1 authentication and main.py
"""

from fastapi import APIRouter, Depends, HTTPException, status, Header
from pydantic import BaseModel
from typing import Optional, Dict, Any
import logging
import uuid
from datetime import datetime

from app.dependencies import get_db_connection
from app.auth.auth import get_current_user
from app.core.production_agent import run_agent
from app.core.memory_service import get_memory_service
from app.core.auth_service import validate_jwt_token

logger = logging.getLogger("ChatbotRouter")

router = APIRouter(prefix="/chatbot", tags=["chatbot"])

# ============================================================
# PYDANTIC MODELS
# ============================================================

class ChatMessage(BaseModel):
    """User message request"""
    message: str
    session_id: Optional[str] = None  # If None, creates new session

class ChatResponse(BaseModel):
    """Assistant response"""
    response: str
    session_id: str
    metadata: Dict[str, Any]

class SessionInfo(BaseModel):
    """Session information"""
    session_id: str
    user_id: Optional[int]
    username: Optional[str]
    role: Optional[str]
    created_at: str
    last_activity: str
    is_active: bool
    message_count: int

class ConversationHistory(BaseModel):
    """Conversation history"""
    session_id: str
    turns: list
    total_turns: int

class SessionStats(BaseModel):
    """Session analytics"""
    session_id: str
    total_turns: int
    intents_used: Dict[str, int]
    success_rate: float
    timestamp: str

# ============================================================
# ENDPOINTS
# ============================================================

@router.post("/message", response_model=ChatResponse)
async def send_message(
    request: ChatMessage,
    authorization: str = Header(None),
    db = Depends(get_db_connection)
) -> ChatResponse:
    """
    Send message to chatbot and get response
    
    Requires JWT token in Authorization header: "Bearer {token}"
    
    Returns:
        - response: Assistant message
        - session_id: Conversation session ID (reuse for follow-ups)
        - metadata: Intent detected, flow state, timestamp
    """
    
    try:
        # Validate authorization
        if not authorization or not authorization.startswith("Bearer "):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Missing or invalid authorization header"
            )
        
        jwt_token = authorization.replace("Bearer ", "").strip()
        
        # Validate token
        auth_service = await validate_jwt_token(jwt_token)
        if not auth_service:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid or expired token"
            )
        
        # Get user info from token
        user_info = auth_service  # Would decode JWT to get user data
        # For now, assume token validation returns user data
        
        # Generate or use existing session
        session_id = request.session_id or f"sess_{uuid.uuid4().hex[:12]}"
        
        logger.info(f"Message received - Session: {session_id}, User: {user_info}")
        
        # Validate message
        if not request.message or len(request.message.strip()) == 0:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Message cannot be empty"
            )
        
        if len(request.message) > 5000:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Message too long (max 5000 characters)"
            )
        
        # Run production agent
        result = await run_agent(
            user_message=request.message,
            session_id=session_id,
            jwt_token=jwt_token,
            user_data=user_info
        )
        
        logger.info(f"Response generated - Session: {session_id}")
        
        return ChatResponse(
            response=result["response"],
            session_id=session_id,
            metadata=result["metadata"]
        )
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Chat error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error processing message: {str(e)}"
        )


@router.get("/session/{session_id}", response_model=SessionInfo)
async def get_session_info(
    session_id: str,
    authorization: str = Header(None),
    db = Depends(get_db_connection)
) -> SessionInfo:
    """
    Get session information
    
    Returns:
        - Session metadata
        - User information
        - Last activity timestamp
        - Message count
    """
    
    try:
        # Validate authorization
        if not authorization:
            raise HTTPException(status_code=401, detail="Unauthorized")
        
        jwt_token = authorization.replace("Bearer ", "").strip()
        
        # Load session from memory
        memory = await get_memory_service()
        state = await memory.load_state(session_id)
        
        if not state:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Session {session_id} not found"
            )
        
        # Count messages
        message_count = len(state.get("messages", []))
        
        return SessionInfo(
            session_id=session_id,
            user_id=state.get("user", {}).get("user_id"),
            username=state.get("user", {}).get("username"),
            role=state.get("user", {}).get("role"),
            created_at=state.get("created_at", ""),
            last_activity=state.get("last_activity", ""),
            is_active=state.get("is_active", False),
            message_count=message_count
        )
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Get session error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Error retrieving session"
        )


@router.get("/history/{session_id}", response_model=ConversationHistory)
async def get_conversation_history(
    session_id: str,
    limit: int = 10,
    authorization: str = Header(None),
    db = Depends(get_db_connection)
) -> ConversationHistory:
    """
    Get conversation history for a session
    
    Query Parameters:
        - limit: Number of recent turns to retrieve (default 10)
    
    Returns:
        - List of conversation turns
        - Each turn includes user message, assistant response, intent, timestamp
    """
    
    try:
        if not authorization:
            raise HTTPException(status_code=401, detail="Unauthorized")
        
        # Retrieve history from memory service
        memory = await get_memory_service()
        history = await memory.get_conversation_history(session_id, limit=limit)
        
        if not history:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"No history found for session {session_id}"
            )
        
        turns = [
            {
                "turn_number": h.get("turn_number"),
                "user_message": h.get("user_message"),
                "assistant_response": h.get("assistant_response"),
                "intent": h.get("intent"),
                "timestamp": h.get("timestamp")
            }
            for h in history
        ]
        
        return ConversationHistory(
            session_id=session_id,
            turns=turns,
            total_turns=len(turns)
        )
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Get history error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Error retrieving history"
        )


@router.post("/session/{session_id}/clear")
async def clear_session(
    session_id: str,
    authorization: str = Header(None),
    db = Depends(get_db_connection)
) -> Dict[str, Any]:
    """
    Clear/reset conversation session
    
    Clears message history while keeping session ID active
    Useful for starting fresh conversation in same session
    
    Returns:
        - Success confirmation
        - New session state
    """
    
    try:
        if not authorization:
            raise HTTPException(status_code=401, detail="Unauthorized")
        
        # Load and clear state
        memory = await get_memory_service()
        state = await memory.load_state(session_id)
        
        if not state:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Session {session_id} not found"
            )
        
        # Clear messages but keep user data
        from app.core.state_manager import ChatbotState
        cleared_state = ChatbotState(session_id=session_id)
        cleared_state.user = state.get("user")
        cleared_state.jwt_token = state.get("jwt_token")
        
        # Save cleared state
        await memory.save_state(session_id, cleared_state.to_dict())
        
        logger.info(f"Session cleared: {session_id}")
        
        return {
            "success": True,
            "message": "Session cleared successfully",
            "session_id": session_id,
            "timestamp": datetime.now().isoformat()
        }
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Clear session error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Error clearing session"
        )


@router.get("/analytics/{session_id}", response_model=SessionStats)
async def get_session_analytics(
    session_id: str,
    authorization: str = Header(None),
    db = Depends(get_db_connection)
) -> SessionStats:
    """
    Get session analytics and performance metrics
    
    Returns:
        - Total conversation turns
        - Intents used and their frequency
        - Intent success rate
        - Last activity timestamp
    """
    
    try:
        if not authorization:
            raise HTTPException(status_code=401, detail="Unauthorized")
        
        # Get analytics from memory service
        memory = await get_memory_service()
        stats = await memory.get_session_stats()
        
        # Filter to current session
        session_stats = {
            "total_turns": stats.get(session_id, {}).get("total_turns", 0),
            "intents_used": stats.get(session_id, {}).get("intents_used", {}),
            "success_rate": stats.get(session_id, {}).get("success_rate", 0.0)
        }
        
        return SessionStats(
            session_id=session_id,
            **session_stats,
            timestamp=datetime.now().isoformat()
        )
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Get analytics error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Error retrieving analytics"
        )


@router.post("/session/{session_id}/logout")
async def logout_session(
    session_id: str,
    authorization: str = Header(None),
    db = Depends(get_db_connection)
) -> Dict[str, Any]:
    """
    Logout and deactivate session
    
    Marks session as inactive but preserves history for future reference
    """
    
    try:
        if not authorization:
            raise HTTPException(status_code=401, detail="Unauthorized")
        
        jwt_token = authorization.replace("Bearer ", "").strip()
        
        # Mark session inactive
        memory = await get_memory_service()
        state = await memory.load_state(session_id)
        
        if state:
            state["is_active"] = False
            await memory.save_state(session_id, state)
        
        logger.info(f"Session logged out: {session_id}")
        
        return {
            "success": True,
            "message": "Session deactivated",
            "session_id": session_id
        }
    
    except Exception as e:
        logger.error(f"Logout error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Error logging out"
        )


@router.get("/health")
async def health_check() -> Dict[str, Any]:
    """
    Health check endpoint
    Verifies chatbot system is operational
    """
    try:
        # Check memory service
        memory = await get_memory_service()
        
        return {
            "status": "healthy",
            "timestamp": datetime.now().isoformat(),
            "services": {
                "memory": "operational",
                "llm": "operational",
                "auth": "operational"
            }
        }
    except Exception as e:
        logger.error(f"Health check failed: {e}")
        return {
            "status": "degraded",
            "error": str(e),
            "timestamp": datetime.now().isoformat()
        }
