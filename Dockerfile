FROM python:3.11-slim

# Avoid prompts during apt-get
ENV DEBIAN_FRONTEND=noninteractive

# System dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    git \
    && rm -rf /var/lib/apt/lists/*

# Set working directory
WORKDIR /app

# Install Python dependencies
COPY requirements.txt .
RUN pip install no-cache-dir -r requirements.txt

# Copy project code
COPY . .

# Expose Streamlit port
EXPOSE 8501

# Command to run the app
# --server.port=8501 --server.address=0.0.0.0 for cloud deployment
CMD ["streamlit", "run", "app.py", "--server.port=8501", "--server.address=0.0.0.0"]