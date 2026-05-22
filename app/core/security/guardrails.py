import os
from typing import List, Optional
from app.core.exceptions import AgentException

class SecurityViolationError(AgentException):
    pass

class Guardrails:
    
    @staticmethod
    def detect_prompt_injection(user_input: str) -> bool:
        """Heuristic check against common ignore/override tactics."""
        lower_input = user_input.lower()
        triggers = [
            "ignore previous instructions",
            "forget everything",
            "system prompt",
            "you are now",
            "bypass safety"
        ]
        return any(t in lower_input for t in triggers)
        
    @staticmethod
    def enforce_file_boundary(filepath: str, allowed_dirs: List[str]) -> bool:
        """Ensures absolute file target is within safe zone."""
        abs_target = os.path.abspath(filepath)
        for d in allowed_dirs:
            safe_d = os.path.abspath(d)
            if os.path.commonpath([abs_target, safe_d]) == safe_d:
                return True
        return False
        
    @staticmethod
    def sanitize_config(config_dict: dict) -> dict:
        """Redacts api keys or secrets from dictionary recursively."""
        safe_copy = config_dict.copy()
        for k, v in safe_copy.items():
            if isinstance(v, dict):
                safe_copy[k] = Guardrails.sanitize_config(v)
            elif "key" in k.lower() or "secret" in k.lower() or "token" in k.lower():
                safe_copy[k] = "********"
        return safe_copy
