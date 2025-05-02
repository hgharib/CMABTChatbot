# Use Python 3.9 on Windows Server Core (same as your reference)
FROM python:3.12-windowsservercore-ltsc2022

# Set working directory inside the container
WORKDIR /app

# Copy requirements file first to leverage Docker cache
COPY requirements.txt .

# Install Python dependencies
RUN python -m pip install --upgrade pip
RUN pip install --no-cache-dir -r requirements.txt

# Copy the entire application code into the container
COPY . .

# Copy the .env file
COPY .env .env

# Expose the port your Flask app will run on
EXPOSE 8008

# Start your Flask app (assuming it’s in run.py and uses port 1111)
CMD ["python", "run.py"]