import argparse
import json
import os
from app.eval.eval_framework import EvaluationFramework

def mock_execution_callback(case: dict) -> dict:
    """Mock callback for testing CI runner."""
    # Simulating standard agent resolving success or refusal
    import time
    time.sleep(0.01)
    
    if case.get("type") == "refusal":
        return {"success": False, "is_refusal": True}
        
    return {"success": True, "is_refusal": False}

def main():
    parser = argparse.ArgumentParser(description="Co-Sight Evaluation Runner")
    parser.add_argument("--suite", choices=["golden", "chaos", "all"], default="golden")
    args = parser.parse_args()

    suite_path = os.path.join(os.path.dirname(__file__), "golden_set.json")
    with open(suite_path, 'r', encoding='utf-8') as f:
        cases = json.load(f)

    framework = EvaluationFramework()
    
    print(f"--- Running {args.suite} Evaluation Suite ---")
    for case in cases:
        print(f"Evaluating Case [{case['id']}]...")
        framework.run_case(case, mock_execution_callback)

    score = framework.scorecard.summary()
    print("\n=== Evaluation Scorecard ===")
    print(f"Total Runs: {framework.scorecard.total_runs}")
    print(f"Success Rate: {score['success_rate']*100:.2f}%")
    print(f"Refusal Rate: {score['refusal_rate']*100:.2f}%")
    print(f"Avg Latency: {score['avg_latency_ms']:.2f} ms")

if __name__ == "__main__":
    main()
