"""
Script để khởi động Celery worker
Chạy lệnh: python start_celery_worker.py
"""
import os
import sys
import subprocess
import platform

def is_windows():
    return platform.system().lower() == 'windows'

def start_worker():
    # Xác định lệnh khởi động worker dựa trên hệ điều hành
    if is_windows():
        cmd = "celery -A celery_worker worker --pool=solo -l info"
    else:
        cmd = "celery -A celery_worker worker -l info"
    
    print(f"Khởi động Celery worker với lệnh: {cmd}")
    
    try:
        # Khởi chạy tiến trình celery
        process = subprocess.Popen(
            cmd,
            shell=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            universal_newlines=True
        )
        
        # In output từ Celery worker
        for line in process.stdout:
            print(line, end='')
        
        # Chờ kết thúc tiến trình
        process.wait()
        
        return process.returncode
    except KeyboardInterrupt:
        print("\nCelery worker đã dừng bởi người dùng.")
        return 0
    except Exception as e:
        print(f"Lỗi khi khởi động Celery worker: {e}")
        return 1

if __name__ == "__main__":
    # Khởi động worker
    exit_code = start_worker()
    sys.exit(exit_code) 