
# Windows Server Core + Python 3.12
FROM python:3.12-windowsservercore-ltsc2022

WORKDIR /app

# Install dependencies first so Docker can cache this layer
COPY requirements.txt .
RUN python -m pip install --upgrade pip
RUN pip install --no-cache-dir -r requirements.txt

# Copy application files. .dockerignore excludes secrets and unnecessary files.
# Environment variables are supplied at runtime using --env-file.
COPY . .

EXPOSE 8008

CMD ["python", "run.py"]
