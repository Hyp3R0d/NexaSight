import pytest
from app.eval.eval_framework import EvaluationFramework, EvaluatorScorecard
from app.eval.boundary_tester import BoundaryTester
from app.eval.chaos_tester import ChaosInjectorProvider
from app.core.models.schemas import ModelRequest

def test_evaluator_scorecard():
    scorecard = EvaluatorScorecard()
    scorecard.add_result(True, False, 100.0)
    scorecard.add_result(False, True, 50.0)
    
    summary = scorecard.summary()
    assert summary["success_rate"] == 0.5
    assert summary["refusal_rate"] == 0.5
    assert summary["avg_latency_ms"] == 75.0

def test_chaos_injector_timeout():
    provider = ChaosInjectorProvider(mode="timeout")
    req = ModelRequest(messages=[{"role": "user", "content": "hello"}])
    
    with pytest.raises(TimeoutError):
        provider.generate_text(req)

def test_boundary_overflow():
    # 5 MB string
    overflow = BoundaryTester.generate_overflow_string(5.0)
    assert len(overflow) > 5 * 1000 * 1000
    
def test_boundary_conflicts():
    assert BoundaryTester.is_invalid_modality_mix(["video", "audio", "image"]) is True
    assert BoundaryTester.is_invalid_modality_mix(["video"]) is False
