"""
Notification Service - Handles email notifications using Mailtrap
Sends emails for: ticket creation, escalation, SLA warnings, satisfaction surveys, etc.
"""

import aiohttp
import json
import logging
from typing import List, Optional, Dict
from datetime import datetime

logger = logging.getLogger("ServiceQ Notifications")

# ============================================================
# MAILTRAP CONFIGURATION
# ============================================================
MAILTRAP_API_TOKEN = "abff35257978e3f2d449e0e3715b7d2b"
MAILTRAP_INBOX_ID = "2968049"  # Test inbox ID (you'll need to add this)
MAILTRAP_API_BASE = "https://send.api.mailtrap.io/api"
SENDER_EMAIL = "hello@demomailtrap.co"
SENDER_NAME = "ServiceQ Support"

# ============================================================
# ROLE-BASED EMAIL CONFIGURATION
# ============================================================
ROLE_EMAILS = {
    "end_user": "yyamgar56@gmail.com",
    "team_lead": "yuvrajyamagar98@gmail.com",
    "manager": "yuvrajyamgar10@gmail.com"
}

# ============================================================
# EMAIL TEMPLATES
# ============================================================
EMAIL_TEMPLATES = {
    "ticket_created": {
        "subject": "Your ServiceQ Ticket Created: {{ticket_no}}",
        "body": """
Dear {{user_name}},

Your support ticket has been successfully created.

TICKET DETAILS:
- Ticket ID: {{ticket_no}}
- Subject: {{subject}}
- Priority: {{priority}}
- Status: {{status}}

We will review your request and get back to you shortly.

Best regards,
ServiceQ Support Team
        """
    },
    "ticket_assigned": {
        "subject": "Ticket {{ticket_no}} Assigned to You",
        "body": """
Dear {{assigned_to}},

A new ticket has been assigned to your team.

TICKET DETAILS:
- Ticket ID: {{ticket_no}}
- Subject: {{subject}}
- Priority: {{priority}}
- Severity: {{severity}}
- Created By: {{created_by}}
- Company: {{company_name}}

Please review and take action.

Best regards,
ServiceQ Support Team
        """
    },
    "escalation_alert": {
        "subject": "URGENT: Ticket {{ticket_no}} Escalated - Action Required",
        "body": """
Dear {{recipient_name}},

A ticket has been escalated and requires your immediate attention.

TICKET DETAILS:
- Ticket ID: {{ticket_no}}
- Subject: {{subject}}
- Priority: {{priority}}
- Severity: {{severity}}
- Escalation Level: {{escalation_level}}
- Escalation Reason: {{escalation_reason}}

Please log in to ServiceQ and review this ticket.

Best regards,
ServiceQ Support Team
        """
    },
    "sla_warning": {
        "subject": "SLA Warning: Ticket {{ticket_no}} Due Soon",
        "body": """
Dear {{recipient_name}},

ALERT: Ticket {{ticket_no}} is approaching its SLA deadline.

TICKET DETAILS:
- Ticket ID: {{ticket_no}}
- Subject: {{subject}}
- SLA Deadline: {{sla_deadline}}
- Time Remaining: {{time_remaining}}
- Priority: {{priority}}

Please prioritize resolution of this ticket.

Best regards,
ServiceQ Support Team
        """
    },
    "sla_breached": {
        "subject": "CRITICAL: SLA Breached - Ticket {{ticket_no}}",
        "body": """
Dear {{recipient_name}},

CRITICAL ALERT: Ticket {{ticket_no}} has exceeded its SLA deadline!

TICKET DETAILS:
- Ticket ID: {{ticket_no}}
- Subject: {{subject}}
- SLA Deadline: {{sla_deadline}}
- Current Time: {{current_time}}
- Priority: {{priority}}
- Time Overdue: {{time_overdue}}

Immediate action is required.

Best regards,
ServiceQ Support Team
        """
    },
    "ticket_resolved": {
        "subject": "Your Ticket {{ticket_no}} Has Been Resolved",
        "body": """
Dear {{user_name}},

Your support ticket has been resolved!

TICKET DETAILS:
- Ticket ID: {{ticket_no}}
- Subject: {{subject}}
- Resolution: {{resolution_notes}}

FEEDBACK REQUEST:
Please take a moment to provide feedback on our support service:
{{survey_link}}

Thank you for using ServiceQ!

Best regards,
ServiceQ Support Team
        """
    },
    "followup_reminder": {
        "subject": "Follow-up Reminder: Ticket {{ticket_no}}",
        "body": """
Dear {{recipient_name}},

This is a reminder about a scheduled follow-up for ticket {{ticket_no}}.

TICKET DETAILS:
- Ticket ID: {{ticket_no}}
- Subject: {{subject}}
- Follow-up Type: {{followup_type}}
- Notes: {{notes}}

Please take the necessary action.

Best regards,
ServiceQ Support Team
        """
    }
}


# ============================================================
# NOTIFICATION SERVICE CLASS
# ============================================================
class NotificationService:
    """Handles all email notifications through Mailtrap"""
    
    @staticmethod
    async def send_email(
        to_email: str,
        subject: str,
        body: str,
        cc_emails: Optional[List[str]] = None,
        bcc_emails: Optional[List[str]] = None
    ) -> Dict:
        """
        Send email using Mailtrap API
        
        Args:
            to_email: Recipient email address
            subject: Email subject
            body: Email body (HTML or plain text)
            cc_emails: List of CC email addresses
            bcc_emails: List of BCC email addresses
            
        Returns:
            Dict with status and message_id
        """
        try:
            to_addr = [{"email": to_email}]
            if cc_emails:
                to_addr.extend([{"email": email} for email in cc_emails])
            if bcc_emails:
                to_addr.extend([{"email": email} for email in bcc_emails])
            
            payload = {
                "from": {"email": SENDER_EMAIL, "name": SENDER_NAME},
                "to": to_addr,
                "subject": subject,
                "text": body
            }
            
            headers = {
                "Authorization": f"Bearer {MAILTRAP_API_TOKEN}",
                "Content-Type": "application/json"
            }
            
            async with aiohttp.ClientSession() as session:
                async with session.post(
                    f"{MAILTRAP_API_BASE}/send",
                    json=payload,
                    headers=headers
                ) as response:
                    result = await response.json()
                    
                    if response.status in [200, 201]:
                        logger.info(f"Email sent to {to_email}: {subject}")
                        return {
                            "success": True,
                            "message_id": result.get("id", ""),
                            "status": "sent"
                        }
                    else:
                        logger.error(f"Failed to send email: {result}")
                        return {
                            "success": False,
                            "message_id": "",
                            "status": "failed",
                            "error": result.get("message", "Unknown error")
                        }
        
        except Exception as e:
            logger.error(f"Exception sending email to {to_email}: {str(e)}")
            return {
                "success": False,
                "message_id": "",
                "status": "failed",
                "error": str(e)
            }
    
    @staticmethod
    def render_template(template_name: str, **variables) -> tuple:
        """
        Render email template with variables
        
        Args:
            template_name: Name of template ('ticket_created', 'escalation_alert', etc.)
            **variables: Template variables to substitute
            
        Returns:
            Tuple of (subject, body)
        """
        if template_name not in EMAIL_TEMPLATES:
            logger.error(f"Template not found: {template_name}")
            return ("", "")
        
        template = EMAIL_TEMPLATES[template_name]
        subject = template["subject"]
        body = template["body"]
        
        # Replace all variables
        for key, value in variables.items():
            placeholder = f"{{{{{key}}}}}"
            subject = subject.replace(placeholder, str(value))
            body = body.replace(placeholder, str(value))
        
        return (subject, body)
    
    @staticmethod
    async def notify_ticket_created(ticket_data: Dict) -> Dict:
        """Notify user when ticket is created"""
        subject, body = NotificationService.render_template(
            "ticket_created",
            ticket_no=ticket_data.get("ticket_no", "N/A"),
            user_name=ticket_data.get("user_name", "User"),
            subject=ticket_data.get("subject", "N/A"),
            priority=ticket_data.get("priority", "medium"),
            status=ticket_data.get("status", "open")
        )
        
        return await NotificationService.send_email(
            to_email=ticket_data.get("user_email", ROLE_EMAILS["end_user"]),
            subject=subject,
            body=body
        )
    
    @staticmethod
    async def notify_ticket_assigned(ticket_data: Dict, assigned_to_email: str) -> Dict:
        """Notify when ticket is assigned to a developer"""
        subject, body = NotificationService.render_template(
            "ticket_assigned",
            ticket_no=ticket_data.get("ticket_no", "N/A"),
            assigned_to=ticket_data.get("assigned_to", "Developer"),
            subject=ticket_data.get("subject", "N/A"),
            priority=ticket_data.get("priority", "medium"),
            severity=ticket_data.get("severity", "medium"),
            created_by=ticket_data.get("created_by", "N/A"),
            company_name=ticket_data.get("company_name", "N/A")
        )
        
        return await NotificationService.send_email(
            to_email=assigned_to_email,
            subject=subject,
            body=body
        )
    
    @staticmethod
    async def notify_escalation(escalation_data: Dict, to_email: str) -> Dict:
        """Notify when ticket is escalated"""
        subject, body = NotificationService.render_template(
            "escalation_alert",
            ticket_no=escalation_data.get("ticket_no", "N/A"),
            recipient_name=escalation_data.get("recipient_name", "Manager"),
            subject=escalation_data.get("subject", "N/A"),
            priority=escalation_data.get("priority", "high"),
            severity=escalation_data.get("severity", "high"),
            escalation_level=escalation_data.get("escalation_level", "2"),
            escalation_reason=escalation_data.get("reason", "High priority")
        )
        
        return await NotificationService.send_email(
            to_email=to_email,
            subject=subject,
            body=body
        )
    
    @staticmethod
    async def notify_sla_warning(ticket_data: Dict, to_email: str, hours_remaining: int) -> Dict:
        """Notify when SLA deadline is approaching"""
        template_name = "sla_warning" if hours_remaining > 0.5 else "sla_breached"
        
        subject, body = NotificationService.render_template(
            template_name,
            ticket_no=ticket_data.get("ticket_no", "N/A"),
            recipient_name=ticket_data.get("recipient_name", "Team"),
            subject=ticket_data.get("subject", "N/A"),
            priority=ticket_data.get("priority", "high"),
            sla_deadline=ticket_data.get("sla_deadline", "N/A"),
            time_remaining=f"{hours_remaining} hours",
            current_time=datetime.utcnow().isoformat()
        )
        
        return await NotificationService.send_email(
            to_email=to_email,
            subject=subject,
            body=body
        )
    
    @staticmethod
    async def notify_ticket_resolved(ticket_data: Dict, user_email: str) -> Dict:
        """Notify user when their ticket is resolved"""
        subject, body = NotificationService.render_template(
            "ticket_resolved",
            ticket_no=ticket_data.get("ticket_no", "N/A"),
            user_name=ticket_data.get("user_name", "User"),
            subject=ticket_data.get("subject", "N/A"),
            resolution_notes=ticket_data.get("resolution_notes", ""),
            survey_link=ticket_data.get("survey_link", "https://serviceq.local/survey")
        )
        
        return await NotificationService.send_email(
            to_email=user_email,
            subject=subject,
            body=body
        )
    
    @staticmethod
    async def notify_followup_reminder(followup_data: Dict, to_email: str) -> Dict:
        """Notify about scheduled follow-up"""
        subject, body = NotificationService.render_template(
            "followup_reminder",
            ticket_no=followup_data.get("ticket_no", "N/A"),
            recipient_name=followup_data.get("recipient_name", "User"),
            subject=followup_data.get("subject", "N/A"),
            followup_type=followup_data.get("followup_type", "reminder"),
            notes=followup_data.get("notes", "")
        )
        
        return await NotificationService.send_email(
            to_email=to_email,
            subject=subject,
            body=body
        )


# Test function for development
async def test_send_email():
    """Test email sending"""
    result = await NotificationService.send_email(
        to_email=ROLE_EMAILS["end_user"],
        subject="Test Email from ServiceQ",
        body="This is a test email from ServiceQ notification system."
    )
    print(f"Email test result: {result}")
    return result
