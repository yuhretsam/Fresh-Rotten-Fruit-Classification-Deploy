from fastapi import FastAPI, File, UploadFile, HTTPException, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import Response
import tensorflow as tf
from tensorflow.keras.models import load_model
from tensorflow.keras.preprocessing import image
import numpy as np
from PIL import Image
import io
import uuid
from datetime import datetime
from bson import ObjectId
from typing import Optional, List, Dict
import os
import base64
import json

# Middleware tùy chỉnh để thêm security headers
class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request, call_next):
        response = await call_next(request)
        # Thêm các security headers
        response.headers["Content-Security-Policy"] = "upgrade-insecure-requests"
        response.headers["X-Content-Type-Options"] = "nosniff"
        return response

# Import tác vụ Celery
from celery_worker import celery_app

# Import MongoDB connection
from Database.db import client, db_available

app = FastAPI()

# Thêm middleware security headers
app.add_middleware(SecurityHeadersMiddleware)

# Cấu hình CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mount static files - tìm kiếm trong các đường dẫn tiêu chuẩn
static_paths = [
    "frontend", 
    "/app/frontend", 
    "./frontend"
]
static_dir = None

# Tìm kiếm trong các đường dẫn có thể
for path in static_paths:
    if os.path.exists(path):
        # Kiểm tra xem thư mục có chứa CSS không
        css_path = os.path.join(path, "css", "style.css")
        js_path = os.path.join(path, "js", "main.js")
        
        static_dir = path
        print(f"✅ Đã tìm thấy thư mục frontend tại: {os.path.abspath(path)}")
        print(f"  - CSS file exists: {os.path.exists(css_path)} - {css_path}")
        print(f"  - JS file exists: {os.path.exists(js_path)} - {js_path}")
        break

if static_dir is None:
    print("⚠️ CẢNH BÁO: Không tìm thấy thư mục frontend nào. Đang tạo thư mục trống.")
    static_dir = "frontend"  # Chỉ sử dụng frontend viết thường
    os.makedirs(os.path.join(static_dir, "css"), exist_ok=True)
    os.makedirs(os.path.join(static_dir, "js"), exist_ok=True)
    os.makedirs(os.path.join(static_dir, "images"), exist_ok=True)

# Log đường dẫn tuyệt đối của thư mục static
print(f"📂 Sử dụng thư mục frontend tại đường dẫn tuyệt đối: {os.path.abspath(static_dir)}")

# Kiểm tra xem có CSS file không, nếu không, sẽ được tạo trong entrypoint.sh
if not os.path.exists(os.path.join(static_dir, "css", "style.css")):
    print("⚠️ Không tìm thấy file CSS. Sẽ tạo bởi entrypoint.sh")

# Mount static files - mount đường dẫn /static nhưng sử dụng thư mục frontend
print(f"📂 Mount static files: directory={static_dir}, url=/static")
app.mount("/static", StaticFiles(directory=static_dir, html=True), name="static")

# Configure Jinja2 templates
templates = Jinja2Templates(directory="templates")

# Thêm filter định dạng thời gian
def format_datetime(value):
    if isinstance(value, datetime):
        # Giữ nguyên định dạng ngày tháng năm, chỉ loại bỏ phần mili giây
        return value.strftime("%Y-%m-%d %H:%M:%S")
    return value

# Đăng ký filter với Jinja2
templates.env.filters["format_time"] = format_datetime

# Load model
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

print(f"Loading model from: {model_path}")
model = load_model(model_path)
IMG_SIZE = 224

# Fallback memory storage khi MongoDB không khả dụng
memory_predictions: Dict[str, dict] = {}
task_status: Dict[str, dict] = {}  # Lưu trạng thái của các tác vụ

# Kết nối với database nếu có thể
if db_available and client:
    # Tên database và collection
    DB_NAME = os.getenv('MONGODB_DB_NAME')
    COLLECTION_NAME = os.getenv('MONGODB_COLLECTION')
    TASKS_COLLECTION = 'tasks'  # Collection mới để lưu trạng thái task
    
    db = client[DB_NAME]
    predictions_collection = db[COLLECTION_NAME]
    tasks_collection = db[TASKS_COLLECTION]
    
    # Kiểm tra quyền ghi vào collection
    try:
        # Tạo document test
        test_doc = {
            "test": True,
            "created_at": datetime.now(),
            "message": "Test connection"
        }
        
        # Thử thêm và xóa document
        result = predictions_collection.insert_one(test_doc)
        print(f"Test document inserted with ID: {result.inserted_id}")
        
        # Xóa document test
        predictions_collection.delete_one({"_id": result.inserted_id})
        print("Test document deleted. Database write access confirmed.")
    except Exception as e:
        print(f"WARNING: Cannot write to database: {e}")
        print("App will continue but may not be able to save predictions to MongoDB")
else:
    print("WARNING: MongoDB not available. Using in-memory storage instead.")

# Các helper functions
def image_to_base64(img_pil):
    """Chuyển đổi ảnh PIL Image thành chuỗi base64"""
    buffered = io.BytesIO()
    # Kiểm tra xem ảnh có mode RGBA không, nếu có thì chuyển thành RGB
    if img_pil.mode == 'RGBA':
        # Chuyển đổi ảnh RGBA thành RGB
        rgb_img = Image.new('RGB', img_pil.size, (255, 255, 255))
        rgb_img.paste(img_pil, mask=img_pil.split()[3])  # Sử dụng kênh alpha làm mask
        img_pil = rgb_img
    img_pil.save(buffered, format="JPEG")
    img_str = base64.b64encode(buffered.getvalue()).decode('utf-8')
    return img_str

# Hàm lưu kết quả prediction
def save_prediction(prediction_doc):
    prediction_id = prediction_doc["prediction_id"]
    
    try:
        if db_available and client:
            print(f"Saving prediction to MongoDB: {DB_NAME}.{COLLECTION_NAME}")
            # Chuyển đổi ISO datetime string thành datetime object nếu cần
            if isinstance(prediction_doc["created_at"], str):
                prediction_doc["created_at"] = datetime.fromisoformat(prediction_doc["created_at"])
            
            inserted_id = predictions_collection.insert_one(prediction_doc).inserted_id
            print(f"Successfully saved to MongoDB with ID: {inserted_id}")
            return str(inserted_id)
        else:
            # Lưu vào memory khi không có DB
            print("MongoDB not available, saving to memory")
            memory_predictions[prediction_id] = prediction_doc
            return prediction_id
    except Exception as e:
        print(f"Error saving to database: {e}")
        import traceback
        traceback.print_exc()
        # Fallback to memory storage
        memory_predictions[prediction_id] = prediction_doc
        return prediction_id

@app.get("/", response_class=HTMLResponse)
async def index(request: Request):
    """Render trang chủ với form upload và lịch sử dự đoán"""
    # Lấy dự đoán gần nhất
    recent_predictions = []
    
    try:
        if db_available and client:
            # Lấy từ MongoDB
            cursor = predictions_collection.find().sort("created_at", -1).limit(6)
            for doc in cursor:
                doc["_id"] = str(doc["_id"])
                recent_predictions.append(doc)
        else:
            # Lấy từ memory storage
            predictions_list = list(memory_predictions.values())
            predictions_list.sort(key=lambda x: x.get("created_at", 0), reverse=True)
            recent_predictions = predictions_list[:6]
    except Exception as e:
        print(f"Error loading recent predictions: {e}")
    
    return templates.TemplateResponse(
        "index.html", 
        {"request": request, "predictions": recent_predictions}
    )

@app.get("/prediction/{prediction_id}", response_class=HTMLResponse)
async def view_prediction(request: Request, prediction_id: str):
    """Render trang chi tiết dự đoán"""
    prediction = None
    
    try:
        if db_available and client:
            prediction = predictions_collection.find_one({"prediction_id": prediction_id})
            if prediction:
                prediction["_id"] = str(prediction["_id"])
        
        # Fallback to memory if not found in database
        if not prediction and prediction_id in memory_predictions:
            prediction = memory_predictions[prediction_id]
        
        # Thêm base64 của ảnh nếu có
        if prediction and "image_data" in prediction:
            prediction["image_base64"] = prediction["image_data"]
    except Exception as e:
        print(f"Error retrieving prediction: {e}")
    
    return templates.TemplateResponse(
        "prediction.html", 
        {"request": request, "prediction": prediction}
    )

@app.get("/api/prediction/{prediction_id}")
async def get_prediction_api(prediction_id: str):
    """
    API - Lấy một dự đoán cụ thể theo ID (trả về JSON)
    """
    try:
        if db_available and client:
            prediction = predictions_collection.find_one({"prediction_id": prediction_id})
            if prediction:
                prediction["_id"] = str(prediction["_id"])
                # Loại bỏ dữ liệu ảnh base64 để giảm kích thước response
                if "image_data" in prediction:
                    del prediction["image_data"]
                return prediction
        
        # Fallback to memory
        if prediction_id in memory_predictions:
            prediction_copy = memory_predictions[prediction_id].copy()
            # Loại bỏ dữ liệu ảnh base64 để giảm kích thước response
            if "image_data" in prediction_copy:
                del prediction_copy["image_data"]
            return prediction_copy
            
        raise HTTPException(status_code=404, detail="Prediction not found")
    except Exception as e:
        print(f"Error retrieving prediction: {e}")
        # Check memory as last resort
        if prediction_id in memory_predictions:
            prediction_copy = memory_predictions[prediction_id].copy()
            if "image_data" in prediction_copy:
                del prediction_copy["image_data"]
            return prediction_copy
        raise HTTPException(status_code=404, detail="Prediction not found")

@app.post("/predict")
async def predict(file: UploadFile = File(...)):
    """
    Endpoint nhận file ảnh và tạo tác vụ phân tích qua Celery
    """
    # Đọc ảnh từ file upload
    contents = await file.read()
    
    # Tạo ID cho prediction
    prediction_id = str(uuid.uuid4())
    
    # Tạo task ID cho celery task
    task_id = str(uuid.uuid4())
    
    # Tạo document trạng thái task
    task_doc = {
        "task_id": task_id,
        "prediction_id": prediction_id,
        "status": "PENDING",
        "created_at": datetime.now(),
        "filename": file.filename,
    }
    
    # Lưu trạng thái task vào database hoặc memory
    try:
        if db_available and client:
            tasks_collection.insert_one(task_doc)
        else:
            task_status[task_id] = task_doc
    except Exception as e:
        print(f"Error saving task status: {e}")
        task_status[task_id] = task_doc
    
    # Gửi tác vụ đến Celery worker
    process_task = celery_app.send_task(
        'tasks.process_image',
        args=[contents, file.filename, prediction_id],
        task_id=task_id
    )
    
    # Trả về task ID và prediction ID để frontend có thể kiểm tra trạng thái
    return {
        "task_id": task_id,
        "prediction_id": prediction_id,
        "status": "PENDING",
        "message": "Đã nhận ảnh và đang phân tích"
    }

@app.get("/task/{task_id}")
async def get_task_status(task_id: str):
    """
    Kiểm tra trạng thái của một tác vụ
    """
    # Kiểm tra trạng thái task từ Celery
    task_result = celery_app.AsyncResult(task_id)
    
    # Chuẩn bị response
    response = {
        "task_id": task_id,
        "status": task_result.status,
    }
    
    # Nếu task đã hoàn thành, lấy thông tin prediction
    if task_result.ready():
        if task_result.successful():
            # Lấy kết quả của task
            prediction_doc = task_result.result
            
            # Lưu kết quả vào database nếu chưa được lưu
            save_prediction(prediction_doc)
            
            # Thêm thông tin cơ bản về kết quả dự đoán vào response
            response["prediction_id"] = prediction_doc["prediction_id"]
            response["result"] = {
                "prediction": prediction_doc["prediction"],
                "prediction_id": prediction_doc["prediction_id"]
            }
            response["filename"] = prediction_doc["filename"]
        else:
            # Nếu task thất bại
            response["status"] = "FAILED"
            response["error"] = str(task_result.result)
    
    return response

@app.get("/predictions")
async def get_predictions(
    limit: int = Query(10, ge=1, le=100),
    skip: int = Query(0, ge=0),
    prediction_id: Optional[str] = None
):
    """
    Lấy danh sách các dự đoán từ database.
    - limit: Số lượng kết quả tối đa trả về
    - skip: Số lượng kết quả bỏ qua (để phân trang)
    - prediction_id: ID cụ thể để lấy một dự đoán
    """
    try:
        if prediction_id:
            # Tìm dự đoán theo ID
            if db_available and client:
                prediction = predictions_collection.find_one({"prediction_id": prediction_id})
                if prediction:
                    prediction["_id"] = str(prediction["_id"])
                    # Loại bỏ dữ liệu ảnh base64 để giảm kích thước response
                    if "image_data" in prediction:
                        del prediction["image_data"]
                    return prediction
            
            # Fallback to memory
            if prediction_id in memory_predictions:
                prediction_copy = memory_predictions[prediction_id].copy()
                if "image_data" in prediction_copy:
                    del prediction_copy["image_data"]
                return prediction_copy
                
            raise HTTPException(status_code=404, detail="Prediction not found")
        
        # Lấy danh sách dự đoán
        if db_available and client:
            cursor = predictions_collection.find().sort("created_at", -1).skip(skip).limit(limit)
            predictions = []
            for doc in cursor:
                doc["_id"] = str(doc["_id"])
                # Loại bỏ dữ liệu ảnh base64 để giảm kích thước response
                if "image_data" in doc:
                    del doc["image_data"]
                predictions.append(doc)
            
            return {
                "total": predictions_collection.count_documents({}),
                "skip": skip,
                "limit": limit,
                "predictions": predictions
            }
        else:
            # Nếu không có MongoDB, dùng memory
            all_predictions = list(memory_predictions.values())
            # Sort mới nhất trước (dựa vào thời gian tạo nếu có)
            all_predictions.sort(key=lambda x: x.get("created_at", 0), reverse=True)
            
            # Loại bỏ dữ liệu ảnh base64 khỏi response
            filtered_predictions = []
            for pred in all_predictions[skip:skip+limit]:
                pred_copy = pred.copy()
                if "image_data" in pred_copy:
                    del pred_copy["image_data"]
                filtered_predictions.append(pred_copy)
            
            return {
                "total": len(all_predictions),
                "skip": skip,
                "limit": limit,
                "predictions": filtered_predictions
            }
    except Exception as e:
        print(f"Error retrieving predictions: {e}")
        # Fallback to memory in case of error
        all_predictions = list(memory_predictions.values())
        
        # Loại bỏ dữ liệu ảnh base64 khỏi response
        filtered_predictions = []
        for pred in all_predictions[:limit]:
            pred_copy = pred.copy()
            if "image_data" in pred_copy:
                del pred_copy["image_data"]
            filtered_predictions.append(pred_copy)
            
        return {
            "total": len(all_predictions),
            "skip": 0,
            "limit": limit,
            "predictions": filtered_predictions,
            "note": "Falling back to memory storage due to database error"
        }

@app.get("/api")
async def api_info():
    return {"message": "Welcome to Healthy Fruit Detection API"} 