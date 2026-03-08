"""
Escalation Service - Handles automatic escalation logic and workflow
Manages escalation decisions, notifications, and tracking
"""

import logging
from datetime import datetime, timedelta
from typing import Dict, List, Optional
from models import EscalationStatusEnum

logger = logging.getLogger("ServiceQ Escalations")

# Escalation levels
ESCALATION_LEVELS = {
    "support": 1,
    "team_lead": 2,
    "manager": 3,
    "director": 4
}

LEVEL_ROLES = {
    1: "support",
    2: "team_lead",
    3: "manager",
    4: "director"
}


class EscalationService:
    """Handles escalation business logic"""
    
    @staticmethod
    async def should_auto_escalate(ticket_data: Dict) -> tuple:
        """
        Determine if ticket should be automatically escalated
        
        Returns: (should_escalate: bool, reason: str, target_level: int)
        """
        
        # Trigger 1: Critical/High Severity Auto-Escalate
        if ticket_data.get("severity") == "critical":
            return (True, "Critical severity", ESCALATION_LEVELS["team_lead"])
        
        if ticket_data.get("priority") == "high" and ticket_data.get("severity") in ["critical", "high"]:
            return (True, "High priority + severity", ESCALATION_LEVELS["team_lead"])
        
        # Trigger 2: SLA Breach Approaching (< 4 hours remaining)
        sla_deadline = ticket_data.get("sla_deadline")
        if sla_deadline:
            try:
                deadline = datetime.fromisoformat(sla_deadline.replace('Z', '+00:00'))
                time_remaining = deadline - datetime.utcnow()
                
                if time_remaining < timedelta(hours=4) and time_remaining > timedelta(0):
                    current_level = ticket_data.get("escalation_level", 0)
                    if current_level < ESCALATION_LEVELS["team_lead"]:
                        return (True, "SLA deadline in < 4 hours", ESCALATION_LEVELS["team_lead"])
                
                # SLA Already Breached
                if time_remaining <= timedelta(0):
                    current_level = ticket_data.get("escalation_level", 0)
                    if current_level < ESCALATION_LEVELS["manager"]:
                        return (True, "SLA deadline breached", ESCALATION_LEVELS["manager"])
            
            except (ValueError, TypeError) as e:
                logger.error(f"Error parsing SLA deadline: {e}")
        
        # Trigger 3: Age-based escalation
        created_at = ticket_data.get("created_at")
        if created_at:
            try:
                created = datetime.fromisoformat(created_at.replace('Z', '+00:00'))
                age_days = (datetime.utcnow() - created).days
                current_level = ticket_data.get("escalation_level", 0)
                
                # 3+ days without resolution -> Team Lead
                if age_days >= 3 and current_level < ESCALATION_LEVELS["team_lead"]:
                    status = ticket_data.get("status", "")
                    if status in ["open", "assigned"]:
                        return (True, f"Ticket unresolved for {age_days} days", ESCALATION_LEVELS["team_lead"])
                
                # 5+ days without resolution -> Manager
                if age_days >= 5 and current_level < ESCALATION_LEVELS["manager"]:
                    status = ticket_data.get("status", "")
                    if status in ["open", "assigned"]:
                        return (True, f"Ticket unresolved for {age_days} days (critical age)", ESCALATION_LEVELS["manager"])
            
            except (ValueError, TypeError) as e:
                logger.error(f"Error parsing created_at: {e}")
        
        return (False, "", 0)
    
    @staticmethod
    def get_escalation_target_role(target_level: int) -> str:
        """Get the role for escalation level"""
        return LEVEL_ROLES.get(target_level, "support")
    
    @staticmethod
    async def find_escalation_target_user(
        db,
        ticket_data: Dict,
        target_level: int,
        company_id: int
    ) -> Optional[Dict]:
        """
        Find the user to escalate ticket to
        
        Escalation hierarchy:
        Level 1 (Support): developers
        Level 2 (Team Lead): team leads
        Level 3 (Manager): managers
        Level 4 (Director): directors
        """
        target_role = LEVEL_ROLES.get(target_level)
        
        if not target_role:
            return None
        
        try:
            # Find available user with target role from the company
            role_map = {
                "support": "developer",
                "team_lead": "team_lead",
                "manager": "manager",
                "director": "manager"  # If no director, escalate to manager
            }
            
            search_role = role_map.get(target_role, "developer")
            
            cursor = await db.execute("""
                SELECT id, name, email, role
                FROM users
                WHERE role = ? AND company_id IS NULL AND is_active = 1
                LIMIT 1
            """, (search_role,))
            
            user = await cursor.fetchone()
            
            if user:
                return {
                    "user_id": user[0],
                    "name": user[1],
                    "email": user[2],
                    "role": user[3]
                }
        
        except Exception as e:
            logger.error(f"Error finding escalation target: {e}")
        
        return None
    
    @staticmethod
    async def create_escalation(
        db,
        ticket_id: int,
        from_user_id: Optional[int],
        to_user_id: int,
        escalation_level: int,
        reason: str,
        notes: Optional[str] = None
    ) -> Dict:
        """
        Create an escalation record in database
        
        Returns: escalation data with ID
        """
        try:
            now = datetime.utcnow().isoformat()
            
            cursor = await db.execute("""
                INSERT INTO ticket_escalations 
                (ticket_id, from_user_id, to_user_id, escalation_level, reason, status, notes, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """, (ticket_id, from_user_id, to_user_id, escalation_level, reason, "pending", notes, now))
            
            await db.commit()
            escalation_id = cursor.lastrowid
            
            logger.info(f"Escalation created: ticket={ticket_id}, to_level={escalation_level}, reason={reason}")
            
            return {
                "id": escalation_id,
                "ticket_id": ticket_id,
                "escalation_level": escalation_level,
                "status": "pending",
                "created_at": now
            }
        
        except Exception as e:
            logger.error(f"Error creating escalation: {e}")
            return {"error": str(e)}
    
    @staticmethod
    async def update_ticket_escalation(
        db,
        ticket_id: int,
        escalation_level: int,
        escalated_to_user_id: int,
        escalation_reason: str
    ) -> bool:
        """Update ticket with escalation info"""
        try:
            now = datetime.utcnow().isoformat()
            
            cursor = await db.execute("""
                UPDATE tickets 
                SET escalation_level = ?, escalated_to = ?, escalation_reason = ?, escalated_at = ?
                WHERE id = ?
            """, (escalation_level, escalated_to_user_id, escalation_reason, now, ticket_id))
            
            await db.commit()
            
            logger.info(f"Ticket escalated: ticket_id={ticket_id}, level={escalation_level}")
            return True
        
        except Exception as e:
            logger.error(f"Error updating ticket escalation: {e}")
            return False
    
    @staticmethod
    async def accept_escalation(db, escalation_id: int) -> bool:
        """Manager/TL accepts an escalation"""
        try:
            now = datetime.utcnow().isoformat()
            
            cursor = await db.execute("""
                UPDATE ticket_escalations 
                SET status = ?, responded_at = ?
                WHERE id = ?
            """, ("accepted", now, escalation_id))
            
            await db.commit()
            logger.info(f"Escalation accepted: escalation_id={escalation_id}")
            return True
        
        except Exception as e:
            logger.error(f"Error accepting escalation: {e}")
            return False
    
    @staticmethod
    async def reject_escalation(db, escalation_id: int, notes: Optional[str] = None) -> bool:
        """Manager/TL rejects an escalation"""
        try:
            now = datetime.utcnow().isoformat()
            
            cursor = await db.execute("""
                UPDATE ticket_escalations 
                SET status = ?, responded_at = ?, notes = ?
                WHERE id = ?
            """, ("rejected", now, notes, escalation_id))
            
            await db.commit()
            logger.info(f"Escalation rejected: escalation_id={escalation_id}")
            return True
        
        except Exception as e:
            logger.error(f"Error rejecting escalation: {e}")
            return False
    
    @staticmethod
    async def get_pending_escalations(db, user_id: int) -> List[Dict]:
        """Get all pending escalations for a user"""
        try:
            cursor = await db.execute("""
                SELECT 
                    e.id, e.ticket_id, e.from_user_id, e.to_user_id,
                    e.escalation_level, e.reason, e.status, e.notes, e.created_at,
                    t.ticket_no, t.subject, t.priority, t.severity,
                    creator.name as created_by_name
                FROM ticket_escalations e
                JOIN tickets t ON e.ticket_id = t.id
                LEFT JOIN users creator ON e.from_user_id = creator.id
                WHERE e.to_user_id = ? AND e.status = 'pending'
                ORDER BY e.created_at DESC
            """, (user_id,))
            
            rows = await cursor.fetchall()
            
            escalations = []
            for row in rows:
                escalations.append({
                    "id": row[0],
                    "ticket_id": row[1],
                    "from_user_id": row[2],
                    "to_user_id": row[3],
                    "escalation_level": row[4],
                    "reason": row[5],
                    "status": row[6],
                    "notes": row[7],
                    "created_at": row[8],
                    "ticket_no": row[9],
                    "subject": row[10],
                    "priority": row[11],
                    "severity": row[12],
                    "created_by": row[13]
                })
            
            return escalations
        
        except Exception as e:
            logger.error(f"Error getting pending escalations: {e}")
            return []
    
    @staticmethod
    async def get_escalation_history(db, ticket_id: int) -> List[Dict]:
        """Get all escalations for a ticket"""
        try:
            cursor = await db.execute("""
                SELECT 
                    id, ticket_id, from_user_id, to_user_id, escalation_level, 
                    reason, status, notes, created_at, responded_at
                FROM ticket_escalations
                WHERE ticket_id = ?
                ORDER BY created_at DESC
            """, (ticket_id,))
            
            rows = await cursor.fetchall()
            
            history = []
            for row in rows:
                history.append({
                    "id": row[0],
                    "ticket_id": row[1],
                    "from_user_id": row[2],
                    "to_user_id": row[3],
                    "level": row[4],
                    "reason": row[5],
                    "status": row[6],
                    "notes": row[7],
                    "created_at": row[8],
                    "responded_at": row[9]
                })
            
            return history
        
        except Exception as e:
            logger.error(f"Error getting escalation history: {e}")
            return []
