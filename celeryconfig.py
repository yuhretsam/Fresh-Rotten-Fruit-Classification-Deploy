# Cấu hình broker - sử dụng Redis
broker_url = 'redis://redis:6379/0'
result_backend = 'redis://redis:6379/0'

# Định dạng serialization
task_serializer = 'json'
result_serializer = 'json'
accept_content = ['json']

# Múi giờ
timezone = 'Asia/Ho_Chi_Minh'
enable_utc = True

# Cấu hình worker
worker_concurrency = 4  # Tăng số lượng worker con lên 4 để tận dụng tất cả CPU
task_acks_late = True   # Task chỉ được đánh dấu hoàn thành sau khi xử lý xong 
worker_prefetch_multiplier = 1
task_time_limit = 120  # 120 giây
task_soft_time_limit = 100
worker_max_tasks_per_child = 200  # Khởi động lại worker sau 200 tasks
broker_connection_retry_on_startup = True

# Thêm cài đặt cho acks
task_reject_on_worker_lost = True
task_acks_on_failure_or_timeout = False

# Cấu hình tối ưu cho các task nặng về CPU
task_compression = 'gzip'
result_compression = 'gzip'
worker_proc_alive_timeout = 60.0 