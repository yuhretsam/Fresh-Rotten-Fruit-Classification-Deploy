from celery import Celery
import os
import io
import numpy as np
import base64
import uuid
from datetime import datetime
from PIL import Image
import tensorflow as tf
from tensorflow.keras.preprocessing import image
import json
import traceback

# Tạo instance Celery
celery_app = Celery('tasks')

# Cấu hình Celery từ file celeryconfig.py
celery_app.config_from_object('celeryconfig')

# Load model
print("Loading model for Celery worker...")
model_path = 'weight_dat/dense.h5'  # Đường dẫn cơ bản trong container
if not os.path.exists(model_path):
    # Thử các đường dẫn thay thế trong container
    alternative_paths = [
        'weight_dat/weight_dat/dense.h5',
        '/app/weight_dat/dense.h5',
        '/app/weight_dat/weight_dat/dense.h5'
    ]
    
    for path in alternative_paths:
        if os.path.exists(path):
            model_path = path
            break
    else:
        raise FileNotFoundError(f"Model file not found. Tried paths: {[model_path] + alternative_paths}")

print(f"Đã tìm thấy model tại: {model_path}")
model = tf.keras.models.load_model(model_path)
IMG_SIZE = 224

# Thêm phần tối ưu với TF Lite ở đây
try:
    tflite_model_path = os.path.join(os.path.dirname(model_path), 'model.tflite')
    if not os.path.exists(tflite_model_path):
        print("Converting model to TFLite format...")
        converter = tf.lite.TFLiteConverter.from_keras_model(model)
        converter.optimizations = [tf.lite.Optimize.DEFAULT]
        tflite_model = converter.convert()
        
        with open(tflite_model_path, 'wb') as f:
            f.write(tflite_model)
        
        # Khởi tạo TFLite interpreter
        interpreter = tf.lite.Interpreter(model_content=tflite_model)
        print(f"Model converted and saved as {tflite_model_path}")
    else:
        # Tải model TFLite từ file
        interpreter = tf.lite.Interpreter(model_path=tflite_model_path)
        print(f"Loaded existing TFLite model from {tflite_model_path}")
    
    # Cấp phát bộ nhớ cho tensors
    interpreter.allocate_tensors()
    input_details = interpreter.get_input_details()
    output_details = interpreter.get_output_details()
    print(f"TFLite model loaded successfully.")
    use_tflite = True
except Exception as e:
    print(f"Error setting up TFLite: {e}")
    print("Falling back to standard model")
    use_tflite = False

@celery_app.task(name='tasks.process_image', acks_late=True, reject_on_worker_lost=True, time_limit=60)
def process_image(image_bytes, filename, prediction_id):
    """
    Task xử lý ảnh - phát hiện trái cây tươi/hỏng
    """
    print(f"🔥 START PROCESSING: {filename}, prediction_id: {prediction_id}")
    
    try:
        # Đọc ảnh từ bytes
        img = Image.open(io.BytesIO(image_bytes))
        print(f"✅ Image opened successfully: {img.size}, mode: {img.mode}")
        
        # Tiền xử lý ảnh
        if img.mode == 'RGBA':
            # Chuyển đổi ảnh RGBA thành RGB
            rgb_img = Image.new('RGB', img.size, (255, 255, 255))
            rgb_img.paste(img, mask=img.split()[3])  # Sử dụng kênh alpha làm mask
            img = rgb_img
        
        # Resize ảnh
        img = img.resize((IMG_SIZE, IMG_SIZE))
        print(f"✅ Image resized to: {img.size}")
        
        # Chuyển đổi thành array và chuẩn hóa giá trị pixel
        img_array = np.array(img, dtype=np.float32) / 255.0
        
        # Thêm batch dimension
        img_array = np.expand_dims(img_array, axis=0).astype(np.float32)
        print(f"✅ Image array shape: {img_array.shape}")
        
        # Dự đoán
        print(f"⏳ Making prediction...")
        
        # Thử dùng TFLite nếu có
        if use_tflite:
            try:
                # Đặt input tensor
                interpreter.set_tensor(input_details[0]['index'], img_array)
                # Chạy inference
                interpreter.invoke()
                # Lấy output tensor
                prediction = interpreter.get_tensor(output_details[0]['index'])
                print("Using TFLite model for prediction")
            except Exception as pred_error:
                print(f"Error with TFLite: {pred_error}. Falling back to standard model")
                prediction = model.predict(img_array, verbose=0)
        else:
            # Fallback to standard model with disabled eager execution
            tf.config.run_functions_eagerly(False)  # Disable eager execution
            prediction = model.predict(img_array, verbose=0)
        
        # Xác định nhãn dựa trên giá trị dự đoán
        prediction_value = float(prediction[0][0])
        condition = "healthy" if prediction_value < 0.5 else "rotten"
        print(f"✅ Prediction complete: value={prediction_value:.4f}, condition={condition}")
        
        # Chuyển đổi ảnh thành base64 để lưu hoặc hiển thị
        buffered = io.BytesIO()
        img.save(buffered, format="JPEG")
        img_base64 = base64.b64encode(buffered.getvalue()).decode('utf-8')
        
        # Tạo document lưu kết quả
        prediction_doc = {
            "prediction_id": prediction_id,
            "filename": filename,
            "created_at": datetime.now().isoformat(),
            "prediction": condition.capitalize(),  # Chỉ sử dụng condition là Healthy hoặc Rotten
            "image_data": img_base64
        }
        
        print(f"✅ TASK COMPLETED: {prediction_id}, prediction: {condition.capitalize()}")
        return prediction_doc

    except Exception as e:
        print(f"❌ ERROR PROCESSING: {prediction_id} - {str(e)}")
        traceback.print_exc()
        
        # Tạo prediction lỗi để không hiển thị "analyzing" vô tận
        error_doc = {
            "prediction_id": prediction_id,
            "filename": filename,
            "created_at": datetime.now().isoformat(),
            "prediction": "Healthy",  # Mặc định là Healthy khi gặp lỗi
            "error": str(e),
            "status": "ERROR"
        }
        return error_doc

def image_to_base64(img_pil):
    """Chuyển đổi ảnh PIL Image thành chuỗi base64"""
    buffered = io.BytesIO()
    # Kiểm tra xem ảnh có mode RGBA không, nếu có thì chuyển thành RGB
    if img_pil.mode == 'RGBA':
        rgb_img = Image.new('RGB', img_pil.size, (255, 255, 255))
        rgb_img.paste(img_pil, mask=img_pil.split()[3])
        img_pil = rgb_img
    img_pil.save(buffered, format="JPEG")
    img_str = base64.b64encode(buffered.getvalue()).decode('utf-8')
    return img_str 