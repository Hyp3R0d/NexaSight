"""Model Router: dynamic cost-aware model routing.

Routes requests to the most appropriate model based on:
- Task complexity (simple → cheap model, complex → strong model)
- Uncertainty estimation
- User-specified reasoning effort
- Cost optimization (cheap model first, upgrade if needed)
"""
from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Any, Optional

logger = logging.getLogger(__name__)


@dataclass
class ModelProfile:
    """Profile of a model's capabilities and cost."""
    name: str
    api_base: str
    api_key_env: str
    capabilities: list[str]  # e.g. ["text", "vision", "audio"]
    cost_per_1k_tokens: float
    max_tokens: int
    is_reasoning_model: bool = False
    speed_tier: str = "medium"  # fast, medium, slow


class ModelRouter:
    """Dynamic model router with cost-aware routing.

    Routes requests based on:
    1. Required capabilities (text/vision/audio)
    2. Complexity estimation
    3. Uncertainty from previous attempts
    4. User-specified reasoning effort

    Usage:
        router = ModelRouter()
        router.register("cheap", ModelProfile(...))
        router.register("strong", ModelProfile(...))
        model = router.select(task="complex math proof", reasoning_effort="high")
    """

    def __init__(self):
        self.models: dict[str, ModelProfile] = {}
        self.model_providers: dict[str, Any] = {}

    def register(self, alias: str, profile: ModelProfile, provider: Any = None):
        """Register a model with an alias."""
        self.models[alias] = profile
        if provider:
            self.model_providers[alias] = provider

    def select(self, task: str = "", *,
               capabilities: Optional[list[str]] = None,
               reasoning_effort: str = "medium",
               max_cost: Optional[float] = None,
               previous_attempts: int = 0) -> str:
        """Select the best model for the task.

        Args:
            task: Task description for complexity estimation.
            capabilities: Required capabilities.
            reasoning_effort: low, medium, high.
            max_cost: Maximum acceptable cost per request.
            previous_attempts: Number of failed previous attempts.

        Returns:
            Model alias string.
        """
        if not self.models:
            return "default"

        # Filter by capabilities
        candidates = dict(self.models)
        if capabilities:
            candidates = {
                alias: profile
                for alias, profile in candidates.items()
                if all(cap in profile.capabilities for cap in capabilities)
            }

        # Filter by cost
        if max_cost is not None:
            candidates = {
                alias: profile
                for alias, profile in candidates.items()
                if profile.cost_per_1k_tokens <= max_cost
            }

        if not candidates:
            # Fallback to cheapest available
            return min(self.models.keys(), key=lambda a: self.models[a].cost_per_1k_tokens)

        # Score candidates
        scored = {}
        for alias, profile in candidates.items():
            score = 0.0

            # Complexity matching
            complexity = self._estimate_complexity(task)
            if reasoning_effort == "high" and profile.is_reasoning_model:
                score += 3.0
            elif reasoning_effort == "medium" and profile.is_reasoning_model:
                score += 1.0
            elif reasoning_effort == "low" and not profile.is_reasoning_model:
                score += 2.0

            # Complexity vs model capability
            if complexity >= 0.8 and profile.is_reasoning_model:
                score += 2.0
            elif complexity <= 0.3 and profile.speed_tier == "fast":
                score += 2.0

            # Upgrade on repeated failures
            if previous_attempts >= 2:
                score += 1.0 * previous_attempts

            # Cost penalty (prefer cheaper models when capability is sufficient)
            score -= profile.cost_per_1k_tokens * 0.5

            scored[alias] = score

        return max(scored.keys(), key=lambda a: scored[a])

    def get_provider(self, alias: str) -> Optional[Any]:
        """Get the model provider for an alias."""
        return self.model_providers.get(alias)

    def estimate_cost(self, alias: str, num_tokens: int) -> float:
        """Estimate cost for a given number of tokens."""
        profile = self.models.get(alias)
        if not profile:
            return 0.0
        return (num_tokens / 1000) * profile.cost_per_1k_tokens

    @staticmethod
    def _estimate_complexity(task: str) -> float:
        """Heuristic: estimate task complexity from text features.

        Returns 0.0 (simple) to 1.0 (complex).
        """
        if not task:
            return 0.5

        complexity_indicators = [
            "prove", "derive", "calculate", "analyze", "compare",
            "implement", "solve", "optimize", "design", "evaluate",
            "explain step by step", "why", "how",
            "多步", "推理", "证明", "计算", "分析", "比较",
        ]
        simple_indicators = [
            "what is", "who is", "when", "define", "list",
            "翻译", "什么是", "谁",
        ]

        task_lower = task.lower()

        # Count complexity indicators
        complex_score = sum(1 for indicator in complexity_indicators if indicator in task_lower)
        simple_score = sum(1 for indicator in simple_indicators if indicator in task_lower)

        # Length factor (longer tasks tend to be more complex)
        length_factor = min(len(task) / 500, 1.0) * 0.3

        # Multi-part task
        has_multiple_parts = (
            task_lower.count("\n") > 2 or
            task_lower.count(";") > 1 or
            task_lower.count("and") > 2 or
            "first" in task_lower and "then" in task_lower
        )

        raw = complex_score - simple_score + (2 if has_multiple_parts else 0)
        normalized = min(max((raw + length_factor) / 5, 0.0), 1.0)

        return normalized
