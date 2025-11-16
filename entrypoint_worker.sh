#!/bin/bash
set -e

# Hiển thị cấu trúc thư mục để debug
echo "📂 Kiểm tra thư mục hiện tại:"
pwd
echo "📂 Liệt kê nội dung thư mục /app:"
ls -la /app 2>/dev/null || echo "❌ Không thể liệt kê thư mục /app"

# Thiết lập thư mục frontend
STATIC_DIR="/app/frontend"
mkdir -p $STATIC_DIR/css
mkdir -p $STATIC_DIR/js
mkdir -p $STATIC_DIR/images

# Tối ưu môi trường cho TensorFlow
export TF_CPP_MIN_LOG_LEVEL=2  # Giảm log level của TensorFlow
export OMP_NUM_THREADS=4        # Tăng OpenMP threads lên 4 để sử dụng tất cả CPU cores
export TF_ENABLE_ONEDNN_OPTS=1  # Bật tối ưu oneDNN
export TF_NUM_INTEROP_THREADS=4  # Sử dụng 4 threads cho các hoạt động không tính toán
export TF_NUM_INTRAOP_THREADS=4  # Sử dụng 4 threads cho song song hóa các hoạt động

# Kiểm tra và hiển thị phiên bản CUDA và cuDNN nếu có
echo "🔍 Kiểm tra môi trường GPU:"
if command -v nvidia-smi &> /dev/null; then
    nvidia-smi
    echo "✅ Tìm thấy NVIDIA GPU"
else
    echo "❌ Không tìm thấy NVIDIA GPU, sẽ sử dụng CPU"
fi

echo "🚀 Khởi động Celery worker với 4 concurrency..."
celery -A celery_worker worker --loglevel=info --concurrency=4 --time-limit=120 --max-tasks-per-child=100 --prefetch-multiplier=1 