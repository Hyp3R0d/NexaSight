"""Multi-Agent Crew System: Supervisor / Swarm / Debate / Hierarchical topologies.

Provides collaborative multi-agent reasoning for complex tasks.
"""
from __future__ import annotations

import logging
import uuid
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Callable, Optional

logger = logging.getLogger(__name__)


class Topology(str, Enum):
    SUPERVISOR = "supervisor"
    SWARM = "swarm"
    DEBATE = "debate"
    HIERARCHICAL = "hierarchical"


@dataclass
class AgentRole:
    """Definition of a worker agent in a crew."""
    name: str
    description: str
    system_prompt: str
    model: Optional[str] = None
    tools: list[str] = field(default_factory=list)
    reasoning_effort: str = "medium"  # low, medium, high


@dataclass
class AgentMessage:
    """Message passed between agents in a crew."""
    sender: str
    content: str
    round_num: int = 0
    metadata: dict = field(default_factory=dict)


class WorkerAgent:
    """A single worker agent within a crew."""

    def __init__(self, role: AgentRole, model_provider):
        self.role = role
        self.model_provider = model_provider
        self.message_history: list[AgentMessage] = []

    def process(self, task: str, context: str = "") -> str:
        """Process a task and return a response."""
        from app.core.models.schemas import ModelRequest

        messages = [{"role": "system", "content": self.role.system_prompt}]

        user_content = f"Task: {task}"
        if context:
            user_content += f"\n\nContext:\n{context}"
        messages.append({"role": "user", "content": user_content})

        req = ModelRequest(
            system_prompt=self.role.system_prompt,
            messages=messages,
            temperature=0.3 if self.role.reasoning_effort == "low" else 0.7,
            max_tokens=2000,
        )
        resp = self.model_provider.generate_text(req)
        return resp.content


class SupervisorAgent:
    """Supervisor that coordinates worker agents."""

    def __init__(self, model_provider):
        self.model_provider = model_provider

    def decide_next(self, task: str, worker_outputs: list[AgentMessage],
                    workers: list[AgentRole]) -> Optional[str]:
        """Decide which worker should act next, or None if done."""
        from app.core.models.schemas import ModelRequest

        context = "\n".join(
            f"[{m.sender}]: {m.content[:200]}" for m in worker_outputs[-5:]
        )
        worker_list = "\n".join(f"- {w.name}: {w.description}" for w in workers)

        prompt = f"""You are the supervisor of a multi-agent team.

Task: {task}

Team:
{worker_list}

Previous outputs:
{context or "(none yet)"}

Which worker should act next? Respond with ONLY the worker name, or "DONE" if the task is complete."""

        req = ModelRequest(
            system_prompt="You are a supervisor coordinating agents. Choose the next worker.",
            messages=[{"role": "user", "content": prompt}],
            temperature=0.1,
            max_tokens=50,
        )
        resp = self.model_provider.generate_text(req)
        next_worker = resp.content.strip()
        if next_worker.upper() == "DONE":
            return None
        # Match to a worker name
        for w in workers:
            if w.name.lower() in next_worker.lower():
                return w.name
        return None

    def synthesize(self, task: str, all_outputs: list[AgentMessage]) -> str:
        """Synthesize all worker outputs into a final answer."""
        from app.core.models.schemas import ModelRequest

        context = "\n".join(
            f"[{m.sender} round {m.round_num}]: {m.content}" for m in all_outputs
        )

        prompt = f"""Based on the team's work below, provide a comprehensive final answer to the task.

Task: {task}

Team outputs:
{context}

Provide the final answer, synthesizing all contributions."""

        req = ModelRequest(
            system_prompt="You are a supervisor synthesizing the final answer.",
            messages=[{"role": "user", "content": prompt}],
            temperature=0.2,
            max_tokens=2000,
        )
        resp = self.model_provider.generate_text(req)
        return resp.content


class Crew:
    """Multi-agent crew with configurable topology.

    Topologies:
    - supervisor: Single supervisor assigns tasks to workers sequentially
    - swarm: Workers collaborate, each building on others' outputs
    - debate: Workers with different perspectives argue, judge decides
    - hierarchical: Manager-employee two-level structure

    Usage:
        crew = Crew(
            roles=[
                AgentRole("researcher", "...", "..."),
                AgentRole("coder", "...", "..."),
                AgentRole("critic", "...", "..."),
            ],
            topology="supervisor",
            max_rounds=10,
        )
        result = crew.run("Research and implement X")
    """

    def __init__(self, roles: list[AgentRole], topology: str = "supervisor",
                 max_rounds: int = 10, model_provider=None):
        self.roles = roles
        self.topology = Topology(topology)
        self.max_rounds = max_rounds
        self.model_provider = model_provider
        self.crew_id = str(uuid.uuid4())[:8]

    def run(self, task: str) -> dict[str, Any]:
        """Execute the crew on a task.

        Returns dict with: answer, messages, rounds, topology
        """
        logger.info(f"Crew[{self.crew_id}] running task with {self.topology.value} topology")

        if self.topology == Topology.SUPERVISOR:
            return self._run_supervisor(task)
        elif self.topology == Topology.SWARM:
            return self._run_swarm(task)
        elif self.topology == Topology.DEBATE:
            return self._run_debate(task)
        elif self.topology == Topology.HIERARCHICAL:
            return self._run_hierarchical(task)
        else:
            raise ValueError(f"Unknown topology: {self.topology}")

    def _run_supervisor(self, task: str) -> dict[str, Any]:
        """Supervisor topology: supervisor assigns, workers execute."""
        supervisor = SupervisorAgent(self.model_provider)
        workers = {r.name: WorkerAgent(r, self.model_provider) for r in self.roles}
        all_messages: list[AgentMessage] = []

        for round_num in range(self.max_rounds):
            next_worker_name = supervisor.decide_next(task, all_messages, self.roles)
            if next_worker_name is None:
                logger.info(f"Crew[{self.crew_id}] supervisor signaled DONE at round {round_num}")
                break

            if next_worker_name not in workers:
                logger.warning(f"Unknown worker: {next_worker_name}")
                break

            # Build context from previous messages
            context = "\n".join(
                f"[{m.sender}]: {m.content}" for m in all_messages[-10:]
            )

            output = workers[next_worker_name].process(task, context)
            msg = AgentMessage(sender=next_worker_name, content=output, round_num=round_num)
            all_messages.append(msg)
            logger.info(f"  Round {round_num}: {next_worker_name} -> {output[:80]}...")

        answer = supervisor.synthesize(task, all_messages)
        return {
            "answer": answer,
            "messages": all_messages,
            "rounds": len(all_messages),
            "topology": "supervisor",
        }

    def _run_swarm(self, task: str) -> dict[str, Any]:
        """Swarm topology: each worker builds on all previous outputs."""
        workers = [WorkerAgent(r, self.model_provider) for r in self.roles]
        all_messages: list[AgentMessage] = []

        for round_num in range(self.max_rounds):
            round_messages = []
            for worker in workers:
                context = "\n".join(f"[{m.sender}]: {m.content}" for m in all_messages[-15:])
                output = worker.process(task, context)
                msg = AgentMessage(sender=worker.role.name, content=output, round_num=round_num)
                round_messages.append(msg)
                all_messages.append(msg)

            logger.info(f"  Round {round_num}: {len(round_messages)} workers contributed")

        # Final synthesis by the last worker
        context = "\n".join(f"[{m.sender}]: {m.content}" for m in all_messages[-20:])
        final = workers[-1].process(
            f"Based on all the work above, provide the final answer to: {task}",
            context,
        )

        return {
            "answer": final,
            "messages": all_messages,
            "rounds": len(all_messages) // len(workers),
            "topology": "swarm",
        }

    def _run_debate(self, task: str) -> dict[str, Any]:
        """Debate topology: agents argue different perspectives, judge decides."""
        workers = {r.name: WorkerAgent(r, self.model_provider) for r in self.roles}
        all_messages: list[AgentMessage] = []

        # Round 1: Each agent gives their position
        for worker_name, worker in workers.items():
            prompt = f"State your position and reasoning on: {task}"
            output = worker.process(prompt)
            msg = AgentMessage(sender=worker_name, content=output, round_num=0)
            all_messages.append(msg)

        # Rounds 2-N: Agents critique others' positions
        for round_num in range(1, self.max_rounds):
            context = "\n".join(f"[{m.sender}]: {m.content[:300]}" for m in all_messages[-10:])
            for worker_name, worker in workers.items():
                prompt = f"""Review the debate so far and provide your rebuttal or concession.

Task: {task}

Debate history:
{context}

Respond with your updated position, addressing the points raised by others."""
                output = worker.process(prompt)
                msg = AgentMessage(sender=worker_name, content=output, round_num=round_num)
                all_messages.append(msg)

        # Judge: pick the best position or synthesize
        context = "\n".join(f"[{m.sender}]: {m.content}" for m in all_messages)
        judge_prompt = f"""You are the judge of this debate.

Task: {task}

Full debate:
{context}

Provide the final verdict, incorporating the strongest arguments from all sides."""

        judge = SupervisorAgent(self.model_provider)
        answer = judge.synthesize(task, all_messages)

        return {
            "answer": answer,
            "messages": all_messages,
            "rounds": self.max_rounds,
            "topology": "debate",
        }

    def _run_hierarchical(self, task: str) -> dict[str, Any]:
        """Hierarchical: manager delegates to employees."""
        if len(self.roles) < 2:
            return self._run_supervisor(task)

        manager_role = self.roles[0]
        employee_roles = self.roles[1:]

        # Manager decomposes task
        manager = WorkerAgent(manager_role, self.model_provider)
        decomposition = manager.process(
            f"Break down this task into subtasks for your team members. "
            f"Format each subtask as 'NAME: subtask description'.\n\nTask: {task}"
        )

        # Parse subtasks
        subtasks = []
        for line in decomposition.split("\n"):
            line = line.strip()
            if ":" in line:
                name = line.split(":", 1)[0].strip()
                subtask = line.split(":", 1)[1].strip()
                subtasks.append((name, subtask))

        # Execute subtasks
        employees = {r.name: WorkerAgent(r, self.model_provider) for r in employee_roles}
        all_messages: list[AgentMessage] = []

        for name, subtask in subtasks:
            if name in employees:
                output = employees[name].process(subtask)
                msg = AgentMessage(sender=name, content=output, round_num=0)
                all_messages.append(msg)

        # Manager synthesizes
        context = "\n".join(f"[{m.sender}]: {m.content}" for m in all_messages)
        final = manager.process(
            f"Based on your team's work, provide the final answer.\n\nTeam results:\n{context}"
        )

        return {
            "answer": final,
            "messages": all_messages,
            "rounds": 1,
            "topology": "hierarchical",
        }
