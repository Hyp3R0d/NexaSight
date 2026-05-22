import os
from abc import ABC, abstractmethod
from typing import Any, Dict
from app.core.schemas import MultimodalFragment, UnifiedContext
from app.core.exceptions import ToolExecutionError

class BaseInputParser(ABC):
    """Base parser converting raw inputs into structured UnifiedContext mappings."""

    def __init__(self, check_quality: bool = True):
        self.check_quality = check_quality

    def parse(self, source: str, input_data: Any, metadata: Dict[str, Any] = None) -> UnifiedContext:
        """Core parsing method producing a UnifiedContext."""
        if metadata is None:
            metadata = {}
            
        if self.check_quality:
            quality_check_msg = self.assess_quality(input_data)
            if quality_check_msg:
                # Store fallback/degraded quality warnings inside metadata
                metadata['quality_warning'] = quality_check_msg
                
        fragments = self._extract_fragments(source, input_data, metadata)
        return UnifiedContext(fragments=fragments)
        
    @abstractmethod
    def _extract_fragments(self, source: str, input_data: Any, metadata: Dict[str, Any]) -> list[MultimodalFragment]:
        """Specific extraction logic overriden by media parsers."""
        pass
        
    def assess_quality(self, input_data: Any) -> str:
        """Optional hook. Returns error message if bad quality, otherwise None."""
        return ""
