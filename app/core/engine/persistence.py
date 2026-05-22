import os
import json
from datetime import datetime
from pydantic import ValidationError
from app.core.schemas import TaskState, Checkpoint
from app.core.exceptions import ComponentRegistrationError

class CheckpointManager:
    """Handles serialization and deserialization of execution state for interruption resilience."""
    
    def __init__(self, save_dir: str = "data/checkpoints/"):
        self.save_dir = save_dir
        os.makedirs(self.save_dir, exist_ok=True)
        
    def save_checkpoint(self, state: TaskState) -> str:
        """Pydantic dump dict logic flushing state snapshot to generic persistence."""
        checkpoint_id = f"chkpt_{state.plan_id}_{datetime.now().strftime('%Y%m%d%H%M%S')}"
        chkpt = Checkpoint(checkpoint_id=checkpoint_id, state=state)
        
        filepath = os.path.join(self.save_dir, f"{checkpoint_id}.json")
        try:
            with open(filepath, 'w', encoding='utf-8') as f:
                f.write(chkpt.model_dump_json(indent=2))
            return checkpoint_id
        except Exception as e:
            raise ComponentRegistrationError(f"Failed to persist state checkpoint: {str(e)}")
            
    def load_checkpoint(self, checkpoint_id: str) -> TaskState:
        """Reconstruct exactly a strict TaskState schema from persistent layer."""
        filepath = os.path.join(self.save_dir, f"{checkpoint_id}.json")
        if not os.path.exists(filepath):
            raise ComponentRegistrationError(f"No checkpoint found matching ID {checkpoint_id}")
            
        try:
            with open(filepath, 'r', encoding='utf-8') as f:
                data = json.load(f)
            chkpt = Checkpoint.model_validate(data)
            return chkpt.state
        except ValidationError as ve:
            raise ComponentRegistrationError("Persistent state corrupted. Pydantic schema validation failed during resume.")
        except Exception as e:
            raise ComponentRegistrationError(f"Resume IO failure: {str(e)}")
