# Recipe to build an image that contains everything needed to run the project:
# Python, the libraries and our code. Anyone with Docker gets the same environment.

# 1. Start from an official image with Python 3.14 already installed.
#    "slim" = a minimal Debian Linux, smaller and faster to download.
FROM python:3.14-slim

# 2. Every next command runs inside /app in the container.
WORKDIR /app

# 3. Install the libraries first, BEFORE copying the code.
#    Docker caches each step: as long as requirements.txt does not change,
#    this slow step is reused, even if we edit the code.
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# 4. Copy the code (the files listed in .dockerignore are left out).
COPY . .

# 5. Document the port used by Streamlit.
EXPOSE 8501

# 6. Default command when the container starts: the dashboard.
#    --server.address=0.0.0.0 makes it reachable from outside the container.
CMD ["streamlit", "run", "streamlit_app.py", "--server.address=0.0.0.0", "--server.port=8501"]
