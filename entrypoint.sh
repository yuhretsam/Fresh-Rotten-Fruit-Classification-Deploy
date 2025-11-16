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

echo "📂 Kiểm tra nội dung thư mục frontend:"
ls -la $STATIC_DIR 2>/dev/null || echo "❌ Không thể liệt kê thư mục frontend"

# Kiểm tra nội dung thư mục CSS và JS
if [ -d "$STATIC_DIR/css" ]; then
    echo "✅ Tìm thấy thư mục CSS"
    ls -la "$STATIC_DIR/css/" 2>/dev/null || echo "❌ Không thể liệt kê nội dung CSS"
    
    # Kiểm tra file CSS cụ thể
    if [ -f "$STATIC_DIR/css/style.css" ]; then
        echo "✅ Tìm thấy file style.css - Hiển thị một phần nội dung:"
        head -n 5 "$STATIC_DIR/css/style.css" 2>/dev/null || echo "❌ Không thể đọc file CSS"
    else
        echo "❌ Không tìm thấy file style.css trong thư mục CSS"
    fi
else
    echo "❌ Không tìm thấy thư mục CSS"
fi

if [ -d "$STATIC_DIR/js" ]; then
    echo "✅ Tìm thấy thư mục JS"
    ls -la "$STATIC_DIR/js/" 2>/dev/null || echo "❌ Không thể liệt kê JS"
    
    # Kiểm tra file JS cụ thể
    if [ -f "$STATIC_DIR/js/main.js" ]; then
        echo "✅ Tìm thấy file main.js"
    else
        echo "❌ Không tìm thấy file main.js trong thư mục JS"
    fi
else
    echo "❌ Không tìm thấy thư mục JS"
fi

# Tạo CSS mặc định nếu không có
if [ ! -f "$STATIC_DIR/css/style.css" ]; then
    echo "⚠️ Không có file CSS, đang tạo file CSS mặc định..."
    # Tạo file CSS mặc định với nội dung từ static/css/style.css
    cat > $STATIC_DIR/css/style.css << 'EOF'
/* Main Styles */
body {
    font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
    line-height: 1.6;
    margin: 0;
    padding: 0;
    background-color: #f4f7f6;
    color: #333;
    background-image: url('../images/theme2.webp');
    background-size: cover;
    background-attachment: fixed;
    background-position: center;
}

.container {
    max-width: 960px;
    margin: 0 auto;
    padding: 20px;
    background-color: rgba(255, 255, 255, 0.9);
    box-shadow: 0 0 20px rgba(0, 0, 0, 0.1);
    border-radius: 10px;
    margin-top: 20px;
    margin-bottom: 20px;
}

header {
    background-color: #4CAF50;
    color: white;
    padding: 1.5rem;
    text-align: center;
    box-shadow: 0 2px 5px rgba(0, 0, 0, 0.1);
    border-radius: 10px 10px 0 0;
    margin-bottom: 20px;
    background-image: linear-gradient(to right, #43a047, #2e7d32);
}

/* Thêm nhiều CSS cần thiết khác... */
EOF
    echo "✅ Đã tạo CSS mặc định tại $STATIC_DIR/css/style.css"
fi

# Tạo JavaScript mặc định nếu không có
if [ ! -f "$STATIC_DIR/js/main.js" ]; then
    echo "⚠️ Không có file JS, đang tạo file JS mặc định..."
    # Tạo file JS mặc định
    cat > $STATIC_DIR/js/main.js << 'EOF'
document.addEventListener('DOMContentLoaded', function() {
    const uploadForm = document.getElementById('upload-form');
    const fileInput = document.getElementById('file-input');
    
    // Hiển thị preview ảnh khi chọn file
    if (fileInput) {
        fileInput.addEventListener('change', function() {
            // Xử lý khi người dùng chọn file
            console.log("File selected:", this.files[0]?.name);
        });
    }
    
    // Thêm nhiều JS cần thiết khác...
});
EOF
    echo "✅ Đã tạo JS mặc định tại $STATIC_DIR/js/main.js"
fi

# Sao chép ảnh theme từ static folder nếu có
if [ -d "/app/static/images" ]; then
    echo "✅ Tìm thấy thư mục images trong static, sao chép ảnh theme..."
    cp -v "/app/static/images/"* "$STATIC_DIR/images/" 2>/dev/null || echo "⚠️ Không thể sao chép ảnh theme"
fi

# Hiển thị nội dung thư mục tĩnh cuối cùng
echo "📂 Nội dung thư mục frontend cuối cùng:"
ls -la $STATIC_DIR/css/ 2>/dev/null || echo "❌ Không thể liệt kê CSS"
ls -la $STATIC_DIR/js/ 2>/dev/null || echo "❌ Không thể liệt kê JS"
ls -la $STATIC_DIR/images/ 2>/dev/null || echo "❌ Không thể liệt kê images"

# Chạy ứng dụng
echo "🚀 Khởi động ứng dụng FastAPI..."
uvicorn main:app --host 0.0.0.0 --port 8000