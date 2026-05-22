import pytest
from app.core.schemas import MemoryRecord, UnifiedContext, MultimodalFragment
from app.core.memory.local_memory import LocalMemory

def test_local_memory_sliding_window():
    mem = LocalMemory(window_size=3)
    
    # Store 5 items
    for i in range(5):
        frag = MultimodalFragment(modality="text", content=f"msg_{i}")
        rec = MemoryRecord(
            record_id=f"rec_{i}",
            content=UnifiedContext(fragments=[frag])
        )
        mem.add_record("sess_1", rec)
        
    records = mem.search("sess_1", query="")
    
    # Needs to truncate to 3
    assert len(records) == 3
    
    # Must be the last 3 items: msg_2, msg_3, msg_4
    assert records[0].content.fragments[0].content == "msg_2"
    assert records[2].content.fragments[0].content == "msg_4"
