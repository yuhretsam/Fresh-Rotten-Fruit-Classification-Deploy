# Sử dụng Python 3.9 làm base image
FROM python:3.9

# Thiết lập working directory
WORKDIR /app

# Copy requirements và cài đặt dependencies
COPY requirements.txt .
RUN pip install --upgrade pip setuptools wheel
RUN pip install --no-cache-dir -r requirements.txt

# Copy source code và model
COPY main.py .
COPY Database/ ./Database/
COPY weight_dat/ ./weight_dat/

# Copy files cho Celery
COPY celery_worker.py .
COPY celeryconfig.py .

# Copy templates và static files cho Jinja2
COPY templates/ ./templates/
COPY frontend/ ./frontend/

# Copy entrypoint script và cấp quyền thực thi
COPY entrypoint.sh /entrypoint.sh
RUN chmod +x /entrypoint.sh

# Đảm bảo thư mục database và frontend tồn tại
RUN mkdir -p /app/Database
RUN mkdir -p /app/frontend/css /app/frontend/js /app/frontend/images

# Copy file .env vào container
COPY .env .

# Expose port
EXPOSE 8000

# Đặt entrypoint
ENTRYPOINT ["/entrypoint.sh"]

# Command để chạy ứng dụng
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"] 