"""
Chatbot Configuration
"""
import os

# API Configuration
API_BASE_URL = "http://localhost:8000"

# LLM Configuration - Using Ollama with mistral
LLM_MODEL = "ministral-3:3b"
LLM_BASE_URL = "http://localhost:11434"

# API Endpoints
AUTH_LOGIN_URL = f"{API_BASE_URL}/auth/login"
API_TICKETS_URL = f"{API_BASE_URL}/api/tickets"
API_TICKETS_MY_URL = f"{API_BASE_URL}/api/tickets/my"
API_TICKET_BY_ID_URL = f"{API_BASE_URL}/api/tickets"
API_TICKET_BY_NO_URL = f"{API_BASE_URL}/api/tickets/by-ticket-no"
API_TICKET_ESCALATE_URL = f"{API_TICKETS_URL}/{{ticket_id}}/escalate"

# Session Configuration
SESSION_TIMEOUT = 3600  # 1 hour
