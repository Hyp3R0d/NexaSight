import os
import uuid
from typing import Any, Dict, List
from app.core.schemas import MultimodalFragment
from .base_parser import BaseInputParser

class TextParser(BaseInputParser):
    def _extract_fragments(self, source: str, input_data: Any, metadata: Dict[str, Any]) -> List[MultimodalFragment]:
        content = str(input_data)
        
        return [MultimodalFragment(
            modality="text",
            content=content,
            metadata=metadata,
            confidence=1.0
        )]
        
    def assess_quality(self, input_data: Any) -> str:
        if not input_data or len(str(input_data).strip()) == 0:
            return "Text input is empty or illegible whitespace."
        return ""

class ImageParser(BaseInputParser):
    def _extract_fragments(self, source: str, input_data: Any, metadata: Dict[str, Any]) -> List[MultimodalFragment]:
        # input_data is assumed to be a URL, base64, or local path
        return [MultimodalFragment(
            modality="image",
            content=str(input_data),
            metadata=metadata,
            confidence=0.95
        )]
        
    def assess_quality(self, input_data: Any) -> str:
        # In actual system, check dimensions or byte sizes here.
        if not input_data:
            return "Image path or data is empty."
        return ""

class AudioParser(BaseInputParser):
    def _extract_fragments(self, source: str, input_data: Any, metadata: Dict[str, Any]) -> List[MultimodalFragment]:
        return [MultimodalFragment(
            modality="audio",
            content=str(input_data),
            metadata=metadata,
            confidence=0.90
        )]

class VideoParser(BaseInputParser):
    """
    Video Multi-Layered hierarchical parser.
    Exposes raw URI (Video Fragment), plus N keyframes (Image Fragment), plus 1 Audio/Transcript.
    """
    def _extract_fragments(self, source: str, input_data: Any, metadata: Dict[str, Any]) -> List[MultimodalFragment]:
        fragments = []
        video_uri = str(input_data)
        
        # 1. Provide Base Raw Video Fragment
        fragments.append(MultimodalFragment(
            modality="video",
            content=video_uri,
            metadata={**metadata, "role": "raw_video"},
            confidence=1.0
        ))
        
        # 2. Extract pseudo Keyframes (In future: integrated with OpenCV frame extraction)
        mock_frame_extracted = metadata.get("extract_frames", False)
        if mock_frame_extracted:
            for i in range(3):
                fragments.append(MultimodalFragment(
                    modality="image",
                    content=f"{video_uri}_frame_{i}.jpg",
                    metadata={"frame_index": i, "parent_video": video_uri},
                    confidence=0.85
                ))

        # 3. Extract pseudo Audio track
        mock_audio_extracted = metadata.get("extract_audio", False)
        if mock_audio_extracted:
            fragments.append(MultimodalFragment(
                modality="audio",
                content=f"{video_uri}_audio.mp3",
                metadata={"parent_video": video_uri},
                confidence=0.9
            ))
            
        return fragments
