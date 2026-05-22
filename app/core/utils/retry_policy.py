import time
import functools
from typing import Callable, Any
from app.core.exceptions import ToolExecutionError
from app.core.observability.logger import logger

def retry_with_fallback(max_retries: int = 3, delay: float = 1.0, fallback_return: Any = None):
    """
    Decorator to wrap error prone inference models or external tools.
    Provides generic exception hooking and graceful static downgrade if all attempts exhaust.
    """
    def decorator(func: Callable):
        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            last_error = None
            for attempt in range(max_retries):
                try:
                    return func(*args, **kwargs)
                except Exception as e:
                    last_error = e
                    logger.warning(
                        f"Attempt {attempt + 1}/{max_retries} failed for {func.__name__}: {str(e)}"
                    )
                    time.sleep(delay)
            
            logger.error(f"Exhausted retries for {func.__name__}. Error: {str(last_error)}")
            if fallback_return is not None:
                return fallback_return
            raise ToolExecutionError(f"Retry mechanics exhausted: {str(last_error)}")
        return wrapper
    return decorator
