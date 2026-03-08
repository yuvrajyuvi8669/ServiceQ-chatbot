"""
Escalation Endpoints - Manages ticket escalation workflow
"""

import logging
from fastapi import APIRouter, Depends, HTTPException
from datetime import datetime

from dependencies import get_current_user
from db import get_db
from models import EscalationCreate, EscalationUpdate
from services.escalation_service import EscalationService
from services.notification_service import NotificationService

logger = logging.getLogger("ServiceQ Escalations API")

router = APIRouter(prefix="/api/escalations", tags=["escalations"])


# ============================================================
# POST /api/tickets/{ticket_id}/escalate - CREATE ESCALATION
# ============================================================
@router.post("/tickets/{ticket_id}/escalate")
async def escalate_ticket(
    ticket_id: int,
    escalation_request: EscalationCreate,
    user_data=Depends(get_current_user)
):
    """
    Manually escalate a ticket to next level
    """
    db = await get_db()
    user_id = user_data["user_id"]
    
    try:
        # Get ticket
        cursor = await db.execute(
            "SELECT id, ticket_no, subject, priority, severity, escalation_level, escalated_to, created_at, sla_deadline FROM tickets WHERE id = ?",
            (ticket_id,)
        )
        ticket = await cursor.fetchone()
        
        if not ticket:
            raise HTTPException(404, "Ticket not found")
        
        ticket_data = {
            "id": ticket[0],
            "ticket_no": ticket[1],
            "subject": ticket[2],
            "priority": ticket[3],
            "severity": ticket[4],
            "escalation_level": ticket[5],
            "escalated_to": ticket[6],
            "created_at": ticket[7],
            "sla_deadline": ticket[8]
        }
        
        # Determine next escalation level
        current_level = ticket_data.get("escalation_level", 0)
        next_level = current_level + 1 if current_level < 4 else 4
        
        # Find target user
        target_user = await EscalationService.find_escalation_target_user(
            db, ticket_data, next_level, user_data["company_id"]
        )
        
        if not target_user:
            raise HTTPException(500, "No escalation target found")
        
        # Create escalation record
        escalation = await EscalationService.create_escalation(
            db,
            ticket_id=ticket_id,
            from_user_id=user_id,
            to_user_id=target_user["user_id"],
            escalation_level=next_level,
            reason=escalation_request.reason,
            notes=escalation_request.notes
        )
        
        # Update ticket with escalation info
        await EscalationService.update_ticket_escalation(
            db,
            ticket_id=ticket_id,
            escalation_level=next_level,
            escalated_to_user_id=target_user["user_id"],
            escalation_reason=escalation_request.reason
        )
        
        # Send notification
        escalation_info = {
            "ticket_no": ticket_data["ticket_no"],
            "subject": ticket_data["subject"],
            "priority": ticket_data["priority"],
            "severity": ticket_data["severity"],
            "recipient_name": target_user["name"],
            "escalation_level": next_level,
            "reason": escalation_request.reason
        }
        
        await NotificationService.notify_escalation(escalation_info, target_user["email"])
        
        logger.info(f"Ticket {ticket_id} escalated to level {next_level}")
        
        return {
            "success": True,
            "message": f"Ticket escalated to {target_user['role']}",
            "escalation": escalation,
            "target_user": {
                "id": target_user["user_id"],
                "name": target_user["name"],
                "email": target_user["email"],
                "role": target_user["role"]
            }
        }
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error escalating ticket: {e}")
        raise HTTPException(500, f"Error escalating ticket: {str(e)}")


# ============================================================
# GET /api/escalations/pending - LIST PENDING ESCALATIONS
# ============================================================
@router.get("/pending")
async def get_pending_escalations(user_data=Depends(get_current_user)):
    """
    Get pending escalations for current user (TL/Manager)
    """
    db = await get_db()
    user_id = user_data["user_id"]
    
    try:
        escalations = await EscalationService.get_pending_escalations(db, user_id)
        
        return {
            "success": True,
            "count": len(escalations),
            "data": escalations
        }
    
    except Exception as e:
        logger.error(f"Error fetching pending escalations: {e}")
        raise HTTPException(500, f"Error fetching escalations: {str(e)}")


# ============================================================
# POST /api/escalations/{escalation_id}/accept - ACCEPT ESCALATION
# ============================================================
@router.post("/{escalation_id}/accept")
async def accept_escalation(
    escalation_id: int,
    user_data=Depends(get_current_user)
):
    """
    Manager/TL accepts an escalation and takes ownership
    """
    db = await get_db()
    user_id = user_data["user_id"]
    
    try:
        # Get escalation
        cursor = await db.execute(
            "SELECT id, ticket_id, to_user_id FROM ticket_escalations WHERE id = ?",
            (escalation_id,)
        )
        escalation = await cursor.fetchone()
        
        if not escalation:
            raise HTTPException(404, "Escalation not found")
        
        if escalation[2] != user_id:
            raise HTTPException(403, "Not authorized to accept this escalation")
        
        # Accept escalation
        success = await EscalationService.accept_escalation(db, escalation_id)
        
        if not success:
            raise HTTPException(500, "Failed to accept escalation")
        
        logger.info(f"Escalation {escalation_id} accepted by user {user_id}")
        
        return {
            "success": True,
            "message": "Escalation accepted",
            "escalation_id": escalation_id,
            "status": "accepted"
        }
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error accepting escalation: {e}")
        raise HTTPException(500, f"Error accepting escalation: {str(e)}")


# ============================================================
# POST /api/escalations/{escalation_id}/reject - REJECT ESCALATION
# ============================================================
@router.post("/{escalation_id}/reject")
async def reject_escalation(
    escalation_id: int,
    reject_data: dict,
    user_data=Depends(get_current_user)
):
    """
    Manager/TL rejects an escalation (returns to previous level)
    """
    db = await get_db()
    user_id = user_data["user_id"]
    
    try:
        # Get escalation
        cursor = await db.execute(
            "SELECT id, ticket_id, to_user_id FROM ticket_escalations WHERE id = ?",
            (escalation_id,)
        )
        escalation = await cursor.fetchone()
        
        if not escalation:
            raise HTTPException(404, "Escalation not found")
        
        if escalation[2] != user_id:
            raise HTTPException(403, "Not authorized to reject this escalation")
        
        # Reject escalation
        notes = reject_data.get("notes", "Escalation rejected")
        success = await EscalationService.reject_escalation(db, escalation_id, notes)
        
        if not success:
            raise HTTPException(500, "Failed to reject escalation")
        
        logger.info(f"Escalation {escalation_id} rejected by user {user_id}")
        
        return {
            "success": True,
            "message": "Escalation rejected",
            "escalation_id": escalation_id,
            "status": "rejected"
        }
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error rejecting escalation: {e}")
        raise HTTPException(500, f"Error rejecting escalation: {str(e)}")


# ============================================================
# GET /api/tickets/{ticket_id}/escalations - ESCALATION HISTORY
# ============================================================
@router.get("/tickets/{ticket_id}/history")
async def get_escalation_history(
    ticket_id: int,
    user_data=Depends(get_current_user)
):
    """
    Get complete escalation history for a ticket
    """
    db = await get_db()
    
    try:
        # Verify ticket exists and user has access
        cursor = await db.execute(
            "SELECT id, created_by, company_id FROM tickets WHERE id = ?",
            (ticket_id,)
        )
        ticket = await cursor.fetchone()
        
        if not ticket:
            raise HTTPException(404, "Ticket not found")
        
        # Get escalation history
        history = await EscalationService.get_escalation_history(db, ticket_id)
        
        return {
            "success": True,
            "ticket_id": ticket_id,
            "count": len(history),
            "escalations": history
        }
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error fetching escalation history: {e}")
        raise HTTPException(500, f"Error fetching history: {str(e)}")
