"""Real VideoParser: actual frame extraction using ffmpeg/OpenCV.

Replaces the mock VideoParser with real video processing capabilities.
"""
from __future__ import annotations

import logging
import os
import subprocess
import tempfile
from pathlib import Path
from typing import Optional
from urllib.parse import urlparse

from app.core.parsers.base_parser import BaseInputParser
from app.core.schemas import MultimodalFragment, UnifiedContext

logger = logging.getLogger(__name__)


class VideoParser(BaseInputParser):
    """Parse video files and extract keyframes + audio track.

    Supports:
    - Local video files (mp4, avi, mkv, mov, etc.)
    - Remote video URLs (downloaded to temp file first)
    - Keyframe extraction at configurable intervals
    - Audio track extraction for separate audio analysis

    Dependencies: ffmpeg (system package)
    """

    SUPPORTED_FORMATS = {".mp4", ".avi", ".mkv", ".mov", ".webm", ".flv", ".wmv", ".m4v"}

    def __init__(self, keyframe_interval: float = 10.0, max_frames: int = 20,
                 extract_audio: bool = True):
        """
        Args:
            keyframe_interval: Seconds between extracted keyframes.
            max_frames: Maximum number of keyframes to extract.
            extract_audio: Whether to extract the audio track.
        """
        self.keyframe_interval = keyframe_interval
        self.max_frames = max_frames
        self.extract_audio = extract_audio
        self._has_ffmpeg = self._check_ffmpeg()

    @staticmethod
    def _check_ffmpeg() -> bool:
        """Check if ffmpeg is available."""
        try:
            result = subprocess.run(
                ["ffmpeg", "-version"],
                capture_output=True,
                timeout=5,
            )
            return result.returncode == 0
        except (FileNotFoundError, subprocess.TimeoutExpired):
            return False

    def accepts(self, content: str) -> bool:
        """Check if this parser can handle the content."""
        if self._is_local_file(content):
            return Path(content).suffix.lower() in self.SUPPORTED_FORMATS

        # Check URL
        try:
            parsed = urlparse(content)
            path = parsed.path.lower()
            return any(path.endswith(ext) for ext in self.SUPPORTED_FORMATS)
        except Exception:
            return False

    def parse(self, content: str) -> UnifiedContext:
        """Parse a video and extract frames + audio.

        Args:
            content: Local file path or URL to the video.

        Returns:
            UnifiedContext with video URI, keyframes, and optionally audio fragments.
        """
        video_path = self._resolve_path(content)
        if not video_path:
            return self._quality_assessment(
                UnifiedContext(modality="video", uri=content, fragments=[]),
                quality=0.0,
                reason="Could not resolve video path",
            )

        fragments = []

        # Extract video URI
        fragments.append(MultimodalFragment(
            modality="video",
            content=content,
            metadata={"type": "video_uri"},
        ))

        # Extract keyframes if ffmpeg is available
        if self._has_ffmpeg:
            try:
                keyframes = self._extract_keyframes(video_path)
                for i, frame_path in enumerate(keyframes):
                    fragments.append(MultimodalFragment(
                        modality="image",
                        content=f"file://{frame_path}",
                        metadata={
                            "type": "video_keyframe",
                            "frame_index": i,
                            "timestamp_seconds": i * self.keyframe_interval,
                        },
                    ))
            except Exception as e:
                logger.warning(f"Failed to extract keyframes: {e}")
                # Fallback: try to extract first frame
                try:
                    first_frame = self._extract_first_frame(video_path)
                    if first_frame:
                        fragments.append(MultimodalFragment(
                            modality="image",
                            content=f"file://{first_frame}",
                            metadata={"type": "video_first_frame"},
                        ))
                except Exception as e2:
                    logger.warning(f"Failed to extract first frame: {e2}")
        else:
            logger.warning("ffmpeg not available, skipping keyframe extraction")
            # Fallback: just return the video URI
            fragments.append(MultimodalFragment(
                modality="video",
                content=content,
                metadata={"type": "video_uri_no_frames", "note": "ffmpeg not available"},
            ))

        # Extract audio track
        if self.extract_audio and self._has_ffmpeg:
            try:
                audio_path = self._extract_audio(video_path)
                if audio_path:
                    fragments.append(MultimodalFragment(
                        modality="audio",
                        content=f"file://{audio_path}",
                        metadata={"type": "video_audio_track"},
                    ))
            except Exception as e:
                logger.warning(f"Failed to extract audio: {e}")

        # Get video metadata
        metadata = self._get_video_metadata(video_path)

        context = UnifiedContext(
            modality="video",
            uri=content,
            fragments=fragments,
            metadata=metadata,
        )

        return self._quality_assessment(
            context,
            quality=0.9 if fragments else 0.3,
            reason="Video parsed successfully" if fragments else "No frames extracted",
        )

    def _resolve_path(self, content: str) -> Optional[str]:
        """Resolve content to a local file path."""
        if self._is_local_file(content):
            return content

        # Download from URL
        try:
            import urllib.request
            parsed = urlparse(content)
            ext = Path(parsed.path).suffix or ".mp4"
            temp_file = tempfile.NamedTemporaryFile(suffix=ext, delete=False)
            logger.info(f"Downloading video from {content} to {temp_file.name}")
            urllib.request.urlretrieve(content, temp_file.name)
            return temp_file.name
        except Exception as e:
            logger.error(f"Failed to download video: {e}")
            return None

    def _extract_keyframes(self, video_path: str) -> list[str]:
        """Extract keyframes at regular intervals."""
        output_dir = tempfile.mkdtemp(prefix="nexasight_frames_")
        frame_paths = []

        # Get video duration
        duration = self._get_duration(video_path)
        if not duration:
            return []

        # Calculate timestamps
        num_frames = min(int(duration / self.keyframe_interval), self.max_frames)
        timestamps = [i * self.keyframe_interval for i in range(num_frames)]

        for i, ts in enumerate(timestamps):
            output_path = os.path.join(output_dir, f"frame_{i:04d}.jpg")
            cmd = [
                "ffmpeg", "-y", "-ss", str(ts), "-i", video_path,
                "-vframes", "1", "-q:v", "2", output_path,
            ]
            result = subprocess.run(cmd, capture_output=True, timeout=30)
            if result.returncode == 0 and os.path.exists(output_path):
                frame_paths.append(output_path)

        return frame_paths

    def _extract_first_frame(self, video_path: str) -> Optional[str]:
        """Extract the first frame as fallback."""
        output_dir = tempfile.mkdtemp(prefix="nexasight_frame_")
        output_path = os.path.join(output_dir, "first_frame.jpg")

        cmd = [
            "ffmpeg", "-y", "-i", video_path,
            "-vframes", "1", "-q:v", "2", output_path,
        ]
        result = subprocess.run(cmd, capture_output=True, timeout=30)
        if result.returncode == 0 and os.path.exists(output_path):
            return output_path
        return None

    def _extract_audio(self, video_path: str) -> Optional[str]:
        """Extract audio track from video."""
        output_dir = tempfile.mkdtemp(prefix="nexasight_audio_")
        output_path = os.path.join(output_dir, "audio.wav")

        cmd = [
            "ffmpeg", "-y", "-i", video_path,
            "-vn", "-acodec", "pcm_s16le", "-ar", "16000", "-ac", "1",
            output_path,
        ]
        result = subprocess.run(cmd, capture_output=True, timeout=120)
        if result.returncode == 0 and os.path.exists(output_path):
            return output_path
        return None

    def _get_duration(self, video_path: str) -> Optional[float]:
        """Get video duration in seconds."""
        cmd = [
            "ffprobe", "-v", "error", "-show_entries", "format=duration",
            "-of", "default=noprint_wrappers=1:nokey=1", video_path,
        ]
        try:
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=10)
            if result.returncode == 0:
                return float(result.stdout.strip())
        except (ValueError, subprocess.TimeoutExpired):
            pass
        return None

    def _get_video_metadata(self, video_path: str) -> dict:
        """Get video metadata (duration, resolution, codec)."""
        metadata = {}
        try:
            duration = self._get_duration(video_path)
            if duration:
                metadata["duration_seconds"] = duration

            # Get resolution
            cmd = [
                "ffprobe", "-v", "error", "-select_streams", "v:0",
                "-show_entries", "stream=width,height",
                "-of", "csv=s=x:p=0", video_path,
            ]
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=10)
            if result.returncode == 0 and "x" in result.stdout:
                w, h = result.stdout.strip().split("x")
                metadata["resolution"] = f"{w}x{h}"
        except Exception:
            pass

        return metadata

    @staticmethod
    def _is_local_file(path: str) -> bool:
        """Check if path is a local file."""
        return os.path.isfile(path)
