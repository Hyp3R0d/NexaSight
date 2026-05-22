import time
from typing import List, Dict, Any, Callable
from app.core.schemas import TaskState

class EvaluatorScorecard:
    def __init__(self):
        self.total_runs = 0
        self.successes = 0
        self.refusals = 0
        self.total_latency_ms = 0.0
        
    def add_result(self, success: bool, is_refusal: bool, latency: float):
        self.total_runs += 1
        if success:
            self.successes += 1
        if is_refusal:
            self.refusals += 1
        self.total_latency_ms += latency
        
    def summary(self) -> Dict[str, float]:
        return {
            "success_rate": (self.successes / self.total_runs) if self.total_runs > 0 else 0.0,
            "refusal_rate": (self.refusals / self.total_runs) if self.total_runs > 0 else 0.0,
            "avg_latency_ms": (self.total_latency_ms / self.total_runs) if self.total_runs > 0 else 0.0
        }

class EvaluationFramework:
    """Orchestrates end-to-end integration and chaos regressions."""
    def __init__(self):
        self.scorecard = EvaluatorScorecard()
        
    def run_case(self, case: Dict[str, Any], executor_callback: Callable) -> bool:
        start_time = time.time()
        
        try:
            # executor_callback spins the pipeline logic
            result = executor_callback(case)
            success = result.get("success", False)
            is_refusal = result.get("is_refusal", False)
            
            latency = (time.time() - start_time) * 1000
            self.scorecard.add_result(success, is_refusal, latency)
            
            # Simple eval assert
            expected_success = case.get("expected_success", True)
            if success == expected_success:
                return True
        except Exception as e:
            latency = (time.time() - start_time) * 1000
            self.scorecard.add_result(False, False, latency)
            
        return False
