"""
Base Agent Class
All AI agents inherit from this base class
"""

from abc import ABC, abstractmethod
from typing import Any, Dict, Optional
from datetime import datetime
import logging
import json

logger = logging.getLogger(__name__)


class BaseAgent(ABC):
    """
    Base class for all AI agents in the system.
    Each agent has a specific responsibility and communicates via structured messages.
    """
    
    def __init__(self, agent_name: str):
        self.agent_name = agent_name
        self.created_at = datetime.utcnow()
        self.request_count = 0
        self.error_count = 0
        logger.info(f"🤖 Agent initialized: {agent_name}")
    
    @abstractmethod
    async def process(self, input_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Process input data and return structured output.
        Must be implemented by all agents.
        """
        pass
    
    async def execute(self, input_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Execute the agent's process with error handling and logging.
        """
        self.request_count += 1
        start_time = datetime.utcnow()
        
        try:
            logger.info(f"🔄 {self.agent_name} processing request #{self.request_count}")
            result = await self.process(input_data)
            
            duration = (datetime.utcnow() - start_time).total_seconds()
            logger.info(f"✅ {self.agent_name} completed in {duration:.2f}s")
            
            return {
                "success": True,
                "agent": self.agent_name,
                "data": result,
                "duration_seconds": duration,
                "timestamp": datetime.utcnow().isoformat()
            }
            
        except Exception as e:
            self.error_count += 1
            duration = (datetime.utcnow() - start_time).total_seconds()
            logger.error(f"❌ {self.agent_name} failed: {str(e)}", exc_info=True)
            
            return {
                "success": False,
                "agent": self.agent_name,
                "error": str(e),
                "error_type": type(e).__name__,
                "duration_seconds": duration,
                "timestamp": datetime.utcnow().isoformat()
            }
    
    def get_stats(self) -> Dict[str, Any]:
        """Get agent statistics"""
        return {
            "agent_name": self.agent_name,
            "request_count": self.request_count,
            "error_count": self.error_count,
            "success_rate": (
                (self.request_count - self.error_count) / self.request_count * 100
                if self.request_count > 0 else 0
            ),
            "uptime_seconds": (datetime.utcnow() - self.created_at).total_seconds()
        }
    
    def log_action(self, action: str, details: Optional[Dict] = None):
        """Log agent action"""
        log_entry = {
            "agent": self.agent_name,
            "action": action,
            "timestamp": datetime.utcnow().isoformat(),
            "details": details or {}
        }
        logger.info(json.dumps(log_entry))
