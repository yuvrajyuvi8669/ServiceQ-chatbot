"""
Follow-ups Endpoints - Manages ticket follow-up scheduling and tracking
"""

import logging
from fastapi import APIRouter, Depends, HTTPException
from datetime import datetime

from dependencies import get_current_user
from db import get_db
from models import FollowupCreate, FollowupUpdate
from services.notification_service import NotificationService

logger = logging.getLogger("ServiceQ FollowUps API")

router = APIRouter(prefix="/api/followups", tags=["followups"])


# ============================================================
# POST /api/followups - SCHEDULE FOLLOW-UP
# ============================================================
@router.post("")
async def schedule_followup(
    followup_request: FollowupCreate,
    user_data=Depends(get_current_user)
):
    """
    Schedule a follow-up for a ticket
    """
    db = await get_db()
    user_id = user_data["user_id"]
    
    try:
        # Verify ticket exists
        cursor = await db.execute(
            "SELECT id, ticket_no, subject FROM tickets WHERE id = ?",
            (followup_request.ticket_id,)
        )
        ticket = await cursor.fetchone()
        
        if not ticket:
            raise HTTPException(404, "Ticket not found")
        
        # Create follow-up
        now = datetime.utcnow().isoformat()
        scheduled_for = followup_request.scheduled_for.isoformat()
        
        cursor = await db.execute("""
            INSERT INTO ticket_followups 
            (ticket_id, scheduled_for, followup_type, status, created_by, notes, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (
            followup_request.ticket_id,
            scheduled_for,
            followup_request.followup_type,
            "pending",
            user_id,
            followup_request.notes,
            now
        ))
        
        await db.commit()
        followup_id = cursor.lastrowid
        
        logger.info(f"Follow-up scheduled: ticket_id={followup_request.ticket_id}, type={followup_request.followup_type}")
        
        return {
            "success": True,
            "message": "Follow-up scheduled",
            "followup": {
                "id": followup_id,
                "ticket_id": followup_request.ticket_id,
                "ticket_no": ticket[1],
                "scheduled_for": scheduled_for,
                "followup_type": followup_request.followup_type,
                "status": "pending",
                "created_at": now
            }
        }
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error scheduling follow-up: {e}")
        raise HTTPException(500, f"Error scheduling follow-up: {str(e)}")


# ============================================================
# GET /api/followups/due - GET DUE FOLLOW-UPS
# ============================================================
@router.get("/due")
async def get_due_followups(user_data=Depends(get_current_user)):
    """
    Get all due follow-ups for today
    """
    db = await get_db()
    user_id = user_data["user_id"]
    
    try:
        now = datetime.utcnow().isoformat()
        today = now.split("T")[0]  # YYYY-MM-DD
        
        cursor = await db.execute("""
            SELECT 
                f.id, f.ticket_id, f.scheduled_for, f.followup_type, f.status, f.notes,
                t.ticket_no, t.subject
            FROM ticket_followups f
            JOIN tickets t ON f.ticket_id = t.id
            WHERE f.status = 'pending' 
            AND DATE(f.scheduled_for) <= DATE(?
)
            ORDER BY f.scheduled_for ASC
        """, (now,))
        
        rows = await cursor.fetchall()
        
        followups = []
        for row in rows:
            followups.append({
                "id": row[0],
                "ticket_id": row[1],
                "scheduled_for": row[2],
                "followup_type": row[3],
                "status": row[4],
                "notes": row[5],
                "ticket_no": row[6],
                "subject": row[7]
            })
        
        return {
            "success": True,
            "count": len(followups),
            "date": today,
            "followups": followups
        }
    
    except Exception as e:
        logger.error(f"Error fetching due follow-ups: {e}")
        raise HTTPException(500, f"Error fetching follow-ups: {str(e)}")


# ============================================================
# GET /api/tickets/{ticket_id}/followups - GET FOLLOWUPS FOR TICKET
# ============================================================
@router.get("tickets/{ticket_id}")
async def get_ticket_followups(
    ticket_id: int,
    user_data=Depends(get_current_user)
):
    """
    Get all follow-ups for a ticket
    """
    db = await get_db()
    
    try:
        # Verify ticket exists
        cursor = await db.execute(
            "SELECT id FROM tickets WHERE id = ?",
            (ticket_id,)
        )
        ticket = await cursor.fetchone()
        
        if not ticket:
            raise HTTPException(404, "Ticket not found")
        
        # Get follow-ups
        cursor = await db.execute("""
            SELECT id, ticket_id, scheduled_for, followup_type, status, notes, created_at, completed_at
            FROM ticket_followups
            WHERE ticket_id = ?
            ORDER BY scheduled_for DESC
        """, (ticket_id,))
        
        rows = await cursor.fetchall()
        
        followups = []
        for row in rows:
            followups.append({
                "id": row[0],
                "ticket_id": row[1],
                "scheduled_for": row[2],
                "followup_type": row[3],
                "status": row[4],
                "notes": row[5],
                "created_at": row[6],
                "completed_at": row[7]
            })
        
        return {
            "success": True,
            "ticket_id": ticket_id,
            "count": len(followups),
            "followups": followups
        }
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error fetching ticket follow-ups: {e}")
        raise HTTPException(500, f"Error fetching follow-ups: {str(e)}")


# ============================================================
# PATCH /api/followups/{followup_id} - UPDATE FOLLOW-UP
# ============================================================
@router.patch("/{followup_id}")
async def update_followup(
    followup_id: int,
    update_request: FollowupUpdate,
    user_data=Depends(get_current_user)
):
    """
    Update follow-up status (mark as completed, skipped, etc.)
    """
    db = await get_db()
    
    try:
        # Get follow-up
        cursor = await db.execute(
            "SELECT id, ticket_id, status FROM ticket_followups WHERE id = ?",
            (followup_id,)
        )
        followup = await cursor.fetchone()
        
        if not followup:
            raise HTTPException(404, "Follow-up not found")
        
        # Update follow-up
        now = datetime.utcnow().isoformat()
        completed_at = now if update_request.status == "completed" else None
        
        cursor = await db.execute("""
            UPDATE ticket_followups 
            SET status = ?, notes = ?, completed_at = ?
            WHERE id = ?
        """, (update_request.status, update_request.notes, completed_at, followup_id))
        
        await db.commit()
        
        logger.info(f"Follow-up updated: id={followup_id}, status={update_request.status}")
        
        return {
            "success": True,
            "message": "Follow-up updated",
            "followup": {
                "id": followup_id,
                "status": update_request.status,
                "completed_at": completed_at
            }
        }
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error updating follow-up: {e}")
        raise HTTPException(500, f"Error updating follow-up: {str(e)}")


# ============================================================
# POST /api/followups/{followup_id}/complete - MARK AS COMPLETE
# ============================================================
@router.post("/{followup_id}/complete")
async def complete_followup(
    followup_id: int,
    user_data=Depends(get_current_user)
):
    """
    Mark follow-up as completed
    """
    db = await get_db()
    
    try:
        # Get follow-up
        cursor = await db.execute(
            "SELECT id, ticket_id FROM ticket_followups WHERE id = ?",
            (followup_id,)
        )
        followup = await cursor.fetchone()
        
        if not followup:
            raise HTTPException(404, "Follow-up not found")
        
        # Mark as completed
        now = datetime.utcnow().isoformat()
        
        cursor = await db.execute("""
            UPDATE ticket_followups 
            SET status = ?, completed_at = ?
            WHERE id = ?
        """, ("completed", now, followup_id))
        
        await db.commit()
        
        logger.info(f"Follow-up completed: id={followup_id}")
        
        return {
            "success": True,
            "message": "Follow-up marked as completed",
            "followup_id": followup_id,
            "completed_at": now
        }
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error completing follow-up: {e}")
        raise HTTPException(500, f"Error completing follow-up: {str(e)}")
