import pytest
from app.core.parsers.media_parsers import TextParser, ImageParser, VideoParser

def test_text_parser():
    parser = TextParser()
    ctx = parser.parse(source="user_input", input_data="Hello multi-modal")
    
    assert len(ctx.fragments) == 1
    assert ctx.fragments[0].modality == "text"
    assert ctx.fragments[0].content == "Hello multi-modal"
    assert "quality_warning" not in ctx.fragments[0].metadata

def test_text_parser_degraded_quality():
    parser = TextParser()
    ctx = parser.parse(source="system", input_data="   ")
    assert "quality_warning" in ctx.fragments[0].metadata
    assert "empty" in ctx.fragments[0].metadata["quality_warning"].lower()

def test_video_parser_hierarchical():
    parser = VideoParser()
    ctx = parser.parse(
        source="s3_bucket", 
        input_data="s3://videos/sample.mp4", 
        metadata={"extract_frames": True, "extract_audio": True}
    )
    
    # Needs to emit 1 root video representation, 3 frames, 1 audio
    assert len(ctx.fragments) == 5
    modalities = [f.modality for f in ctx.fragments]
    
    assert modalities.count("video") == 1
    assert modalities.count("image") == 3
    assert modalities.count("audio") == 1
    
    # Checking references backward mapping
    audio_frag = next(f for f in ctx.fragments if f.modality == "audio")
    assert audio_frag.metadata["parent_video"] == "s3://videos/sample.mp4"
