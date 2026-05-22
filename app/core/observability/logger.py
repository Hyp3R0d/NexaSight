import logging
import json
import contextvars
from datetime import datetime
from typing import Any, Dict

# ContextVar for tracing
_trace_id_ctx_var: contextvars.ContextVar[str] = contextvars.ContextVar("trace_id", default="UNKNOWN_TRACE")

def set_trace_id(trace_id: str):
    _trace_id_ctx_var.set(trace_id)

def get_trace_id() -> str:
    return _trace_id_ctx_var.get()

class StructuredLogger(logging.Logger):
    def _log(self, level, msg, args, exc_info=None, extra=None, stack_info=False, stacklevel=1):
        if extra is None:
            extra = {}
        # Masking sensitive info naive approach before output
        if isinstance(msg, str) and "sk-" in msg:
            msg = msg.replace("sk-", "[REDACTED]-")
            
        extra_info = {
            "trace_id": get_trace_id(),
            "timestamp": datetime.utcnow().isoformat(),
            "extra": extra
        }
        
        # We append JSON to string for simplicty of standard handlers without complex formatter setups
        record_msg = f"[{level}] {msg} | TraceContext: {json.dumps(extra_info)}"
        super()._log(level, record_msg, args, exc_info, extra, stack_info, stacklevel)

logging.setLoggerClass(StructuredLogger)
# Initialize a globally accessible logger
logger = logging.getLogger("cosight_agent")
logger.setLevel(logging.DEBUG)

if not logger.handlers:
    ch = logging.StreamHandler()
    ch.setLevel(logging.INFO)
    logger.addHandler(ch)
