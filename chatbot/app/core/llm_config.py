"""
LLM Configuration and Initialization
Core LLM setup for ServiceQ chatbot
"""

from datetime import datetime
from langchain_ollama import ChatOllama


# =====================================================
# LLM SINGLETON
# =====================================================

_llm = None


def get_llm():
    """Get or create the LLM instance"""
    global _llm

    if _llm is None:
        _llm = ChatOllama(
            model="ministral-3:3b",
            base_url="http://localhost:11434",
            temperature=0
        )

    return _llm


# =====================================================
# TIME BASED GREETING
# =====================================================

def get_time_greeting():
    """Get greeting based on current time"""
    hour = datetime.now().hour

    if hour < 12:
        return "Good morning"
    elif hour < 17:
        return "Good afternoon"
    return "Good evening"
