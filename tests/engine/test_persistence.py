import pytest
import os
import shutil
from app.core.schemas import TaskState
from app.core.engine.persistence import CheckpointManager

def test_checkpoint_save_and_load():
    test_dir = "data/test_checkpoints/"
    if os.path.exists(test_dir):
        shutil.rmtree(test_dir)
        
    manager = CheckpointManager(save_dir=test_dir)
    state = TaskState(plan_id="plan_123", current_step_id="step_2")
    state.global_context["test_key"] = "test_val"
    
    chkpt_id = manager.save_checkpoint(state)
    assert chkpt_id is not None
    assert os.path.exists(os.path.join(test_dir, f"{chkpt_id}.json"))
    
    # Reload
    loaded_state = manager.load_checkpoint(chkpt_id)
    assert loaded_state.plan_id == "plan_123"
    assert loaded_state.current_step_id == "step_2"
    assert loaded_state.global_context["test_key"] == "test_val"

    # Cleanup
    shutil.rmtree(test_dir)
