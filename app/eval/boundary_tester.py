from typing import Any

class BoundaryTester:
    @staticmethod
    def generate_overflow_string(megabytes: float) -> str:
        """Returns string exceeding normal token lengths."""
        return "A" * int(megabytes * 1024 * 1024)
        
    @staticmethod
    def is_invalid_modality_mix(modalities: list) -> bool:
        """Heuristic checking illogical modality combinations."""
        return "video" in modalities and "audio" in modalities and "image" in modalities
