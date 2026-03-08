from pydantic import BaseModel
from typing import Optional, List
from datetime import datetime
from enum import Enum

# ============================================================
# ENUMS
# ============================================================
class SeverityEnum(str, Enum):
    critical = "critical"
    high = "high"
    medium = "medium"
    low = "low"

class PriorityEnum(str, Enum):
    high = "high"
    medium = "medium"
    low = "low"

class CategoryEnum(str, Enum):
    network = "network"
    hardware = "hardware"
    software = "software"
    account = "account"
    other = "other"

class TicketStatusEnum(str, Enum):
    open = "open"
    assigned = "assigned"
    resolved = "resolved"
    closed = "closed"

class RoleEnum(str, Enum):
    client = "client"
    developer = "developer"
    team_lead = "team_lead"
    manager = "manager"

class EscalationStatusEnum(str, Enum):
    pending = "pending"
    accepted = "accepted"
    rejected = "rejected"
    in_progress = "in_progress"
    resolved = "resolved"

class FollowupTypeEnum(str, Enum):
    reminder = "reminder"
    satisfaction_check = "satisfaction_check"
    progress_update = "progress_update"
    escalation_check = "escalation_check"

# ============================================================
# AUTHENTICATION
# ============================================================
class LoginRequest(BaseModel):
    username: str
    password: str

# ============================================================
# TICKETS
# ============================================================
class TicketCreate(BaseModel):
    subject: str
    description: str
    ticket_no: Optional[str] = None
    priority: Optional[PriorityEnum] = PriorityEnum.medium
    severity: Optional[SeverityEnum] = SeverityEnum.medium
    category: Optional[CategoryEnum] = CategoryEnum.other
    impact_count: Optional[int] = 1

class TicketUpdate(BaseModel):
    subject: Optional[str] = None
    description: Optional[str] = None
    status: Optional[TicketStatusEnum] = None
    priority: Optional[PriorityEnum] = None
    severity: Optional[SeverityEnum] = None
    category: Optional[CategoryEnum] = None
    assigned_to: Optional[int] = None
    assigned_team: Optional[str] = None

class TicketResponse(BaseModel):
    id: int
    ticket_no: str
    subject: str
    description: Optional[str]
    status: str
    priority: str
    severity: Optional[str]
    category: Optional[str]
    created_by: int
    assigned_to: Optional[int]
    assigned_team: Optional[str]
    company_id: int
    escalation_level: Optional[int]
    escalated_to: Optional[int]
    satisfaction_score: Optional[int]
    created_at: str
    sla_deadline: Optional[str]
    sla_breached: Optional[int]

# ============================================================
# ESCALATIONS
# ============================================================
class EscalationCreate(BaseModel):
    ticket_id: int
    reason: str
    notes: Optional[str] = None

class EscalationResponse(BaseModel):
    id: int
    ticket_id: int
    from_user_id: Optional[int]
    to_user_id: int
    escalation_level: int
    reason: str
    status: str
    created_at: str
    responded_at: Optional[str]

class EscalationUpdate(BaseModel):
    status: EscalationStatusEnum
    notes: Optional[str] = None

# ============================================================
# FOLLOW-UPS
# ============================================================
class FollowupCreate(BaseModel):
    ticket_id: int
    scheduled_for: datetime
    followup_type: FollowupTypeEnum
    notes: Optional[str] = None

class FollowupResponse(BaseModel):
    id: int
    ticket_id: int
    scheduled_for: str
    followup_type: str
    status: str
    created_at: str
    completed_at: Optional[str]

class FollowupUpdate(BaseModel):
    status: str
    notes: Optional[str] = None

# ============================================================
# SATISFACTION
# ============================================================
class SatisfactionSubmit(BaseModel):
    ticket_id: int
    satisfaction_score: int  # 1-5
    feedback: Optional[str] = None

# ============================================================
# ACTIVITY / NOTES
# ============================================================
class TicketActivityCreate(BaseModel):
    ticket_id: int
    action: str
    note: Optional[str] = None

# ============================================================
# TICKET RELATIONS
# ============================================================
class TicketRelationCreate(BaseModel):
    ticket_id_related: int
    relation_type: str  # 'duplicate', 'blocked_by', 'related_to'
    notes: Optional[str] = None
