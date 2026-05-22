"""
Standardized exceptions for the Agent System.
"""

class AgentException(Exception):
    """Base exception for all agent-related errors."""
    pass

class SchemaValidationError(AgentException):
    """Raised when structured output fails schema validation."""
    pass

class ToolExecutionError(AgentException):
    """Raised when a tool fails to execute properly."""
    pass

class PlanParsingError(AgentException):
    """Raised when a planner's output cannot be parsed."""
    pass

class ComponentRegistrationError(AgentException):
    """Raised during module registry errors."""
    pass

class CapabilityMismatchError(AgentException):
    """Raised when an agent lacks required capabilities for a task."""
    pass

class TaskAssignmentError(AgentException):
    """Raised when a task cannot be assigned to any agent."""
    pass

class HandoffError(AgentException):
    """Raised when a handoff is invalid or cannot be completed."""
    pass

class ArbitrationError(AgentException):
    """Raised when arbitration fails to resolve a conflict."""
    pass

class TeamCompositionError(AgentException):
    """Raised when team members or structure is invalid."""
    pass
