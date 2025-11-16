import sqlite3
import json
from datetime import datetime
import os

# Đường dẫn đến file SQLite
DB_PATH = os.path.join(os.path.dirname(__file__), 'predictions.db')

# Flag để kiểm tra kết nối DB
db_available = True

def dict_factory(cursor, row):
    """Convert SQLite row to dictionary"""
    d = {}
    for idx, col in enumerate(cursor.description):
        d[col[0]] = row[idx]
    return d

def get_connection():
    try:
        # Tạo thư mục nếu chưa tồn tại
        os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
        
        # Tạo kết nối
        conn = sqlite3.connect(DB_PATH)
        conn.row_factory = dict_factory
        
        # Tạo bảng nếu chưa tồn tại
        cursor = conn.cursor()
        cursor.execute('''
        CREATE TABLE IF NOT EXISTS predictions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            prediction_id TEXT UNIQUE,
            prediction TEXT,
            confidence REAL,
            filename TEXT,
            created_at TEXT,
            metadata TEXT
        )
        ''')
        conn.commit()
        
        return conn
    except Exception as e:
        print(f"SQLite connection error: {e}")
        global db_available
        db_available = False
        return None

# Tạo và test kết nối khi import module
try:
    conn = get_connection()
    if conn:
        conn.close()
        print("SQLite database initialized successfully")
except Exception as e:
    print(f"Failed to initialize SQLite database: {e}")
    db_available = False

# Các hàm để thao tác với database
def insert_prediction(prediction_data):
    """Insert a prediction into the SQLite database"""
    if not db_available:
        return None
        
    try:
        conn = get_connection()
        cursor = conn.cursor()
        
        # Chuẩn bị dữ liệu
        metadata = {}
        for key, value in prediction_data.items():
            if key not in ['prediction_id', 'prediction', 'confidence', 'filename', 'created_at']:
                metadata[key] = value
        
        cursor.execute(
            '''
            INSERT INTO predictions 
            (prediction_id, prediction, confidence, filename, created_at, metadata)
            VALUES (?, ?, ?, ?, ?, ?)
            ''',
            (
                prediction_data.get('prediction_id'),
                prediction_data.get('prediction'),
                prediction_data.get('confidence'),
                prediction_data.get('filename'),
                prediction_data.get('created_at').isoformat() if isinstance(prediction_data.get('created_at'), datetime) else prediction_data.get('created_at'),
                json.dumps(metadata)
            )
        )
        conn.commit()
        last_id = cursor.lastrowid
        conn.close()
        return last_id
    except Exception as e:
        print(f"Error inserting into SQLite: {e}")
        return None

def get_prediction_by_id(prediction_id):
    """Get a prediction from the database by prediction_id"""
    if not db_available:
        return None
        
    try:
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute('SELECT * FROM predictions WHERE prediction_id = ?', (prediction_id,))
        result = cursor.fetchone()
        conn.close()
        
        if result and 'metadata' in result:
            # Parse metadata JSON
            metadata = json.loads(result['metadata'])
            # Remove metadata field and merge its contents
            del result['metadata']
            result.update(metadata)
            
        return result
    except Exception as e:
        print(f"Error getting prediction from SQLite: {e}")
        return None

def get_predictions(limit=10, skip=0):
    """Get multiple predictions with pagination"""
    if not db_available:
        return []
        
    try:
        conn = get_connection()
        cursor = conn.cursor()
        
        # Get total count
        cursor.execute('SELECT COUNT(*) as count FROM predictions')
        total = cursor.fetchone()['count']
        
        # Get paginated results
        cursor.execute(
            'SELECT * FROM predictions ORDER BY created_at DESC LIMIT ? OFFSET ?', 
            (limit, skip)
        )
        results = cursor.fetchall()
        conn.close()
        
        # Process each result
        for result in results:
            if 'metadata' in result:
                # Parse metadata JSON
                metadata = json.loads(result['metadata'])
                # Remove metadata field and merge its contents
                del result['metadata']
                result.update(metadata)
        
        return {
            'total': total,
            'skip': skip,
            'limit': limit,
            'predictions': results
        }
    except Exception as e:
        print(f"Error getting predictions from SQLite: {e}")
        return {
            'total': 0,
            'skip': skip,
            'limit': limit,
            'predictions': []
        } 