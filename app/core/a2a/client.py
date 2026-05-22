"""A2A (Agent-to-Agent) Client: cross-agent task delegation.

Implements the A2A protocol for discovering and calling external agents
via their Agent Card (.well-known/agent.json).

Based on Google's A2A specification:
- Agent Card discovery
- Task submission with inputs
- Artifact retrieval
- Message passing
"""
from __future__ import annotations

import json
import logging
import urllib.parse
import urllib.request
from dataclasses import dataclass
from typing import Any, Optional

logger = logging.getLogger(__name__)


@dataclass
class AgentCard:
    """A2A Agent Card describing an external agent's capabilities."""
    name: str
    description: str
    url: str
    version: str = "1.0"
    capabilities: list[str] = None
    skills: list[dict] = None
    protocols: list[str] = None

    def __post_init__(self):
        if self.capabilities is None:
            self.capabilities = []
        if self.skills is None:
            self.skills = []
        if self.protocols is None:
            self.protocols = []


@dataclass
class A2ATask:
    """A task submitted to an external agent."""
    task_id: str
    status: str  # pending, running, completed, failed
    artifacts: list[dict] = None
    message: str = ""

    def __post_init__(self):
        if self.artifacts is None:
            self.artifacts = []


class A2AClient:
    """Client for the A2A protocol.

    Usage:
        client = A2AClient(agent_card_url="https://slides-agent.corp/.well-known/agent.json")
        # Or directly:
        client = A2AClient(base_url="https://slides-agent.corp")

        result = client.send_task(
            message="Create a presentation from this report",
            inputs={"report_url": "https://..."}
        )
    """

    def __init__(self, agent_card_url: Optional[str] = None,
                 base_url: Optional[str] = None,
                 agent_card: Optional[AgentCard] = None):
        self.base_url = base_url
        self.agent_card = agent_card

        if agent_card_url:
            self.agent_card = self._discover_card(agent_card_url)
            if self.agent_card:
                self.base_url = self.agent_card.url

    def _discover_card(self, url: str) -> Optional[AgentCard]:
        """Discover an agent card from a .well-known URL."""
        try:
            # Normalize URL
            if not url.startswith("http"):
                url = f"https://{url}"

            req = urllib.request.Request(url, headers={"Accept": "application/json"})
            with urllib.request.urlopen(req, timeout=15) as response:
                data = json.loads(response.read().decode("utf-8"))

            return AgentCard(
                name=data.get("name", "Unknown"),
                description=data.get("description", ""),
                url=data.get("url", url.rsplit("/", 1)[0]),
                version=data.get("version", "1.0"),
                capabilities=data.get("capabilities", []),
                skills=data.get("skills", []),
                protocols=data.get("protocols", []),
            )
        except Exception as e:
            logger.warning(f"Failed to discover agent card at {url}: {e}")
            return None

    def send_task(self, message: str, *,
                  inputs: Optional[dict[str, Any]] = None,
                  context_id: Optional[str] = None) -> A2ATask:
        """Send a task to the remote agent.

        Args:
            message: Natural language task description.
            inputs: Structured input parameters.
            context_id: Optional context for related tasks.

        Returns:
            A2ATask with the result.
        """
        if not self.base_url:
            raise ValueError("No agent URL configured. Provide agent_card_url or base_url.")

        payload = {
            "message": message,
            "inputs": inputs or {},
        }
        if context_id:
            payload["contextId"] = context_id

        task_id = self._generate_task_id()

        try:
            url = f"{self.base_url}/tasks"
            data = json.dumps(payload).encode("utf-8")
            req = urllib.request.Request(
                url, data=data,
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=120) as response:
                result_data = json.loads(response.read().decode("utf-8"))

            return A2ATask(
                task_id=task_id,
                status=result_data.get("status", "completed"),
                artifacts=result_data.get("artifacts", []),
                message=result_data.get("message", ""),
            )

        except Exception as e:
            logger.error(f"A2A task failed: {e}")
            return A2ATask(
                task_id=task_id,
                status="failed",
                message=f"Task execution failed: {e}",
            )

    def get_task_status(self, task_id: str) -> A2ATask:
        """Get the status of a previously submitted task."""
        if not self.base_url:
            raise ValueError("No agent URL configured.")

        try:
            url = f"{self.base_url}/tasks/{task_id}"
            req = urllib.request.Request(url, headers={"Accept": "application/json"})
            with urllib.request.urlopen(req, timeout=30) as response:
                data = json.loads(response.read().decode("utf-8"))

            return A2ATask(
                task_id=task_id,
                status=data.get("status", "unknown"),
                artifacts=data.get("artifacts", []),
                message=data.get("message", ""),
            )
        except Exception as e:
            logger.error(f"Failed to get task status: {e}")
            return A2ATask(task_id=task_id, status="error", message=str(e))

    def get_capabilities(self) -> AgentCard:
        """Get the agent's capabilities (cached card)."""
        if not self.agent_card:
            if self.base_url:
                card_url = f"{self.base_url}/.well-known/agent.json"
                self.agent_card = self._discover_card(card_url)

        if not self.agent_card:
            return AgentCard(name="Unknown", description="", url=self.base_url or "")

        return self.agent_card

    @staticmethod
    def _generate_task_id() -> str:
        import uuid
        return str(uuid.uuid4())

    def create_agent_card(self, name: str, description: str,
                          capabilities: Optional[list[str]] = None,
                          skills: Optional[list[dict]] = None) -> dict:
        """Create an agent card JSON for this agent (for .well-known/agent.json)."""
        return {
            "name": name,
            "description": description,
            "url": self.base_url or "http://localhost:8000",
            "version": "1.0",
            "capabilities": capabilities or ["text_generation", "tool_use"],
            "skills": skills or [],
            "protocols": ["task", "message"],
        }
