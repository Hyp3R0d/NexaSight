FROM python:3.10-slim

WORKDIR /app

# System dependencies for audio/video processing
RUN apt-get update && apt-get install -y \
    ffmpeg \
    libsm6 \
    libxext6 \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy Agent Source
COPY . .

# Set default Environment variables
ENV PYTHONPATH=/app
ENV LLM_TIMEOUT=180

# Default entry to the CLI interface
ENTRYPOINT ["python", "app/run_video_audio.py"]
