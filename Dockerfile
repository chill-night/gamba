FROM python:3.10-slim

# Install system dependencies required for compilation and healthcheck
RUN apt-get update && apt-get install -y \
    gcc \
    procps \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Copy requirements
COPY requirements.txt .

# Install Python dependencies
RUN pip install --no-cache-dir -r requirements.txt

# Create necessary directories
RUN mkdir -p /app/logs /app/data

# Copy application code
COPY src/ ./src/
COPY config.yaml .env* ./

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=5s --retries=3 \
    CMD pgrep -f "python.*src" || exit 1

# Run application
CMD ["python3", "-m", "src"]
