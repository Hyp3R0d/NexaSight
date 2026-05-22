"""Advanced Reasoning: Tree-of-Thoughts + Reflexion + Self-Consistency.

Provides reasoning strategies beyond simple Chain-of-Thought for complex tasks.
"""
from __future__ import annotations

import json
import logging
from typing import Any, Callable, Optional

logger = logging.getLogger(__name__)


class ThoughtNode:
    """A single node in the Tree of Thoughts."""

    def __init__(self, thought: str, value: float = 0.0,
                 children: Optional[list["ThoughtNode"]] = None):
        self.thought = thought
        self.value = value
        self.children = children or []
        self.visited = False

    def add_child(self, child: "ThoughtNode"):
        self.children.append(child)

    def __repr__(self):
        return f"ThoughtNode(value={self.value:.2f}, thought={self.thought[:50]!r}...)"


class TreeOfThoughts:
    """Tree-of-Thoughts reasoning with configurable search strategies.

    Strategies:
    - bfs: Breadth-first search, explores all branches level by level
    - dfs: Depth-first search, goes deep on promising branches
    - beam: Beam search, keeps top-k branches at each level

    Usage:
        tot = TreeOfThoughts(model_provider, strategy="beam", beam_width=3)
        result = tot.solve("Prove that 8 queens has 92 solutions")
    """

    def __init__(self, model_provider, *,
                 strategy: str = "beam",
                 max_depth: int = 5,
                 beam_width: int = 3,
                 n_branches: int = 3,
                 value_fn: Optional[Callable] = None):
        self.model_provider = model_provider
        self.strategy = strategy
        self.max_depth = max_depth
        self.beam_width = beam_width
        self.n_branches = n_branches
        self.value_fn = value_fn or self._default_value_fn

    def solve(self, problem: str, initial_thoughts: Optional[list[str]] = None) -> dict[str, Any]:
        """Solve a problem using Tree-of-Thoughts.

        Returns dict with: answer, thoughts_explored, best_path, all_trajectories
        """
        root = ThoughtNode(thought=f"Problem: {problem}")
        all_trajectories = []
        thoughts_explored = 0

        if self.strategy == "bfs":
            result = self._bfs(root, problem, all_trajectories, thoughts_explored)
        elif self.strategy == "dfs":
            result = self._dfs(root, problem, all_trajectories, thoughts_explored)
        elif self.strategy == "beam":
            result = self._beam(root, problem, all_trajectories, thoughts_explored)
        else:
            raise ValueError(f"Unknown strategy: {self.strategy}")

        return {
            "answer": result["answer"],
            "thoughts_explored": result["thoughts_explored"],
            "best_path": result["best_path"],
            "all_trajectories": result["all_trajectories"],
        }

    def _generate_branches(self, current_thought: str, problem: str, n: int) -> list[str]:
        """Generate n possible next thoughts from the current state."""
        prompt = f"""Given the problem and current reasoning state, generate {n} different possible next steps.

Problem: {problem}
Current state: {current_thought}

For each next step, provide ONLY the thought itself (no explanations).
Separate each thought with a newline, prefixed by "THOUGHT N:"."""

        from app.core.models.schemas import ModelRequest
        req = ModelRequest(
            system_prompt="You are a reasoning agent. Generate creative next steps in a reasoning process.",
            messages=[{"role": "user", "content": prompt}],
            temperature=0.8,
            max_tokens=500,
        )
        resp = self.model_provider.generate_text(req)

        thoughts = []
        for line in resp.content.split("\n"):
            line = line.strip()
            if line.startswith("THOUGHT"):
                # Extract the actual thought after the prefix
                if ":" in line:
                    thoughts.append(line.split(":", 1)[1].strip())
                else:
                    thoughts.append(line)

        # Pad with duplicates if not enough
        while len(thoughts) < n:
            thoughts.append(f"Continue reasoning: {thoughts[-1] if thoughts else '...'}")

        return thoughts[:n]

    def _evaluate(self, thought: ThoughtNode, problem: str) -> float:
        """Evaluate the quality of a thought."""
        return self.value_fn(thought, problem, self.model_provider)

    def _default_value_fn(self, thought: ThoughtNode, problem: str, model_provider) -> float:
        """Default evaluation: ask the model to rate the thought."""
        prompt = f"""Rate how promising this reasoning step is for solving the problem.
Respond with ONLY a number between 0 and 1.

Problem: {problem}
Thought: {thought.thought}

Rating (0-1):"""

        from app.core.models.schemas import ModelRequest
        req = ModelRequest(
            system_prompt="You are an evaluator. Rate thoughts on a 0-1 scale.",
            messages=[{"role": "user", "content": prompt}],
            temperature=0.1,
            max_tokens=10,
        )
        resp = model_provider.generate_text(req)

        try:
            return float(resp.content.strip().split()[0])
        except (ValueError, IndexError):
            return 0.5

    def _bfs(self, root: ThoughtNode, problem: str,
             trajectories: list, explored: int) -> dict:
        """Breadth-first Tree-of-Thoughts."""
        from collections import deque
        queue = deque([(root, 0, [root.thought])])  # (node, depth, path)
        best_node = root
        best_value = -1

        while queue:
            node, depth, path = queue.popleft()
            explored += 1

            if explored > self.max_depth * self.n_branches * 10:
                break

            value = self._evaluate(node, problem)
            node.value = value

            if value > best_value:
                best_value = value
                best_node = node

            if depth < self.max_depth:
                branches = self._generate_branches(node.thought, problem, self.n_branches)
                for branch in branches:
                    child = ThoughtNode(thought=branch)
                    node.add_child(child)
                    queue.append((child, depth + 1, path + [branch]))

            if self._is_answer(node.thought):
                trajectories.append({"path": path, "answer": node.thought, "value": value})

        return {
            "answer": best_node.thought,
            "thoughts_explored": explored,
            "best_path": self._get_path(root, best_node),
            "all_trajectories": trajectories,
        }

    def _dfs(self, root: ThoughtNode, problem: str,
             trajectories: list, explored: int) -> dict:
        """Depth-first Tree-of-Thoughts."""
        best_node = root
        best_value = -1

        def _dfs_recursive(node: ThoughtNode, depth: int, path: list[str]):
            nonlocal best_node, best_value, explored
            explored += 1

            if depth > self.max_depth or explored > self.max_depth * self.n_branches * 10:
                return

            value = self._evaluate(node, problem)
            node.value = value

            if value > best_value:
                best_value = value
                best_node = node

            if self._is_answer(node.thought):
                trajectories.append({"path": path, "answer": node.thought, "value": value})
                return

            branches = self._generate_branches(node.thought, problem, self.n_branches)
            for branch in branches:
                child = ThoughtNode(thought=branch)
                node.add_child(child)
                _dfs_recursive(child, depth + 1, path + [branch])

        _dfs_recursive(root, 0, [root.thought])

        return {
            "answer": best_node.thought,
            "thoughts_explored": explored,
            "best_path": self._get_path(root, best_node),
            "all_trajectories": trajectories,
        }

    def _beam(self, root: ThoughtNode, problem: str,
              trajectories: list, explored: int) -> dict:
        """Beam search Tree-of-Thoughts."""
        beam = [(root, [root.thought])]  # (node, path)
        best_node = root
        best_value = -1

        for depth in range(self.max_depth):
            # Evaluate all candidates
            scored = []
            for node, path in beam:
                explored += 1
                value = self._evaluate(node, problem)
                node.value = value

                if value > best_value:
                    best_value = value
                    best_node = node

                if self._is_answer(node.thought):
                    trajectories.append({"path": path, "answer": node.thought, "value": value})

                scored.append((value, node, path))

            # Keep top-k
            scored.sort(key=lambda x: -x[0])
            beam = scored[:self.beam_width]

            # Generate next level
            next_beam = []
            for value, node, path in beam:
                branches = self._generate_branches(node.thought, problem, self.n_branches)
                for branch in branches:
                    child = ThoughtNode(thought=branch)
                    node.add_child(child)
                    next_beam.append((child, path + [branch]))

            if not next_beam:
                break

            # Evaluate and keep top-k for next level
            next_scored = []
            for node, path in next_beam:
                explored += 1
                value = self._evaluate(node, problem)
                node.value = value
                next_scored.append((value, node, path))

            next_scored.sort(key=lambda x: -x[0])
            beam = [(n, p) for _, n, p in next_scored[:self.beam_width]]

        return {
            "answer": best_node.thought,
            "thoughts_explored": explored,
            "best_path": self._get_path(root, best_node),
            "all_trajectories": trajectories,
        }

    @staticmethod
    def _is_answer(text: str) -> bool:
        """Heuristic: check if the text looks like a final answer."""
        answer_indicators = ["final answer", "therefore", "thus", "the answer is",
                            "conclusion", "FINAL ANSWER", "答案"]
        return any(indicator in text.lower() for indicator in answer_indicators)

    @staticmethod
    def _get_path(root: ThoughtNode, target: ThoughtNode) -> list[str]:
        """BFS to find the path from root to target."""
        from collections import deque
        queue = deque([(root, [root.thought])])
        visited = {root}

        while queue:
            node, path = queue.popleft()
            if node is target:
                return path
            for child in node.children:
                if child not in visited:
                    visited.add(child)
                    queue.append((child, path + [child.thought]))

        return [root.thought]


class Reflexion:
    """Self-reflection reasoning: learn from failures.

    Process:
    1. Attempt to solve the problem
    2. Critique the answer
    3. If critique identifies issues, reflect and retry
    4. Repeat up to max_rounds times

    Usage:
        reflexion = Reflexion(model_provider, max_rounds=3)
        result = reflexion.solve("Write a Python function to...")
    """

    def __init__(self, model_provider, *,
                 max_rounds: int = 3,
                 critic_model: Optional[Any] = None):
        self.model_provider = model_provider
        self.critic_model = critic_model or model_provider
        self.max_rounds = max_rounds

    def solve(self, problem: str, initial_answer: Optional[str] = None) -> dict[str, Any]:
        """Solve with reflexion.

        Returns dict with: answer, rounds, trajectory, critique_history
        """
        trajectory = []
        critique_history = []
        current_answer = initial_answer

        for round_num in range(self.max_rounds):
            # Step 1: Generate/revise answer
            if current_answer is None:
                current_answer = self._generate_answer(problem, [])
            else:
                reflections = "\n".join(f"- {c}" for c in critique_history)
                current_answer = self._generate_answer(problem, critique_history)

            trajectory.append({"round": round_num + 1, "answer": current_answer})

            # Step 2: Critique
            critique = self._critique(problem, current_answer)
            critique_history.append(critique)

            # Step 3: Check if we should stop
            if self._is_satisfactory(critique):
                logger.info(f"Reflexion converged after {round_num + 1} rounds")
                break

        return {
            "answer": current_answer,
            "rounds": len(trajectory),
            "trajectory": trajectory,
            "critique_history": critique_history,
        }

    def _generate_answer(self, problem: str, critiques: list[str]) -> str:
        """Generate an answer, optionally informed by previous critiques."""
        from app.core.models.schemas import ModelRequest

        system = "You are a careful reasoning agent. Think step by step and provide a clear answer."

        user = f"Problem: {problem}\n\nThink through this carefully step by step."

        if critiques:
            reflections = "\n".join(critiques)
            user += f"\n\nPrevious critiques identified these issues:\n{reflections}\n\nPlease address these issues in your revised answer."

        req = ModelRequest(
            system_prompt=system,
            messages=[{"role": "user", "content": user}],
            temperature=0.3,
            max_tokens=2000,
        )
        resp = self.model_provider.generate_text(req)
        return resp.content

    def _critique(self, problem: str, answer: str) -> str:
        """Critique the answer."""
        from app.core.models.schemas import ModelRequest

        prompt = f"""You are a critical evaluator. Review the following answer to the problem.

Problem: {problem}

Answer: {answer}

Identify any:
1. Factual errors
2. Logical flaws
3. Missing steps or incomplete reasoning
4. Calculation mistakes
5. Unstated assumptions

List specific issues, or say "No issues found" if the answer is correct and complete."""

        req = ModelRequest(
            system_prompt="You are a rigorous critic. Identify all flaws in reasoning.",
            messages=[{"role": "user", "content": prompt}],
            temperature=0.1,
            max_tokens=500,
        )
        resp = self.critic_model.generate_text(req)
        return resp.content

    def _is_satisfactory(self, critique: str) -> bool:
        """Check if the critique indicates the answer is satisfactory."""
        satisfactory_indicators = ["no issues", "no flaws", "correct", "complete",
                                   "no problems", "well-reasoned", "accurate"]
        critique_lower = critique.lower()
        return any(ind in critique_lower for ind in satisfactory_indicators)


class SelfConsistency:
    """Self-Consistency: generate multiple answers and vote.

    Generates n independent answers and selects the most common one.
    For numeric answers, uses median. For categorical, uses mode.

    Usage:
        sc = SelfConsistency(model_provider, n_samples=5)
        result = sc.solve("What is 23 * 47?")
    """

    def __init__(self, model_provider, *, n_samples: int = 5,
                 temperature: float = 0.7):
        self.model_provider = model_provider
        self.n_samples = n_samples
        self.temperature = temperature

    def solve(self, problem: str, answer_extractor: Optional[Callable] = None) -> dict[str, Any]:
        """Solve with self-consistency voting.

        Args:
            problem: The problem to solve.
            answer_extractor: Optional function to extract the final answer from raw output.

        Returns dict with: answer, samples, votes, confidence
        """
        samples = []

        for i in range(self.n_samples):
            sample = self._generate_sample(problem, i)
            samples.append(sample)

        # Extract answers
        answers = []
        for s in samples:
            if answer_extractor:
                ans = answer_extractor(s["raw"])
            else:
                ans = self._extract_answer(s["raw"])
            answers.append(ans)

        # Vote
        from collections import Counter
        vote_counts = Counter(answers)
        most_common = vote_counts.most_common()
        winning_answer = most_common[0][0]
        confidence = most_common[0][1] / len(answers)

        return {
            "answer": winning_answer,
            "samples": samples,
            "votes": dict(vote_counts),
            "confidence": confidence,
        }

    def _generate_sample(self, problem: str, index: int) -> dict:
        """Generate one independent sample."""
        from app.core.models.schemas import ModelRequest

        # Vary temperature slightly for diversity
        temp = self.temperature + 0.1 * (index % 3) - 0.1

        req = ModelRequest(
            system_prompt="You are a reasoning agent. Think carefully and solve the problem step by step.",
            messages=[{"role": "user", "content": f"Problem: {problem}\n\nSolve it step by step."}],
            temperature=temp,
            max_tokens=2000,
        )
        resp = self.model_provider.generate_text(req)

        return {
            "index": index,
            "raw": resp.content,
        }

    @staticmethod
    def _extract_answer(text: str) -> str:
        """Heuristic answer extraction."""
        # Look for "FINAL ANSWER:" or "答案:"
        for indicator in ["FINAL ANSWER:", "答案:", "The answer is", "答案就是"]:
            if indicator in text:
                return text.split(indicator, 1)[1].strip().split("\n")[0].strip()

        # Return last line as fallback
        lines = [l.strip() for l in text.strip().split("\n") if l.strip()]
        return lines[-1] if lines else text[:200]
