document.addEventListener('DOMContentLoaded', function() {
    const uploadForm = document.getElementById('upload-form');
    const fileInput = document.getElementById('file-input');
    const resultsContainer = document.getElementById('results-container');
    const loadingIndicator = document.getElementById('loading');
    const previewContainer = document.querySelector('.preview-container');
    const fileNameDisplay = document.getElementById('file-name');
    
    // Queue xử lý ảnh
    let imageQueue = [];
    let isProcessing = false;
    let totalFilesSelected = 0;
    let filesProcessed = 0;
    // Lưu danh sách task đang chờ kết quả
    let pendingTasks = [];

    // Hiển thị preview ảnh khi chọn file
    if (fileInput) {
        fileInput.addEventListener('change', function() {
            // Reset old previews
            previewContainer.innerHTML = '';
            
            if (this.files && this.files.length > 0) {
                totalFilesSelected = this.files.length;
                imageQueue = Array.from(this.files);
                
                // Update file name display
                if (totalFilesSelected === 1) {
                    fileNameDisplay.innerHTML = '<i class="fas fa-file-image"></i> ' + this.files[0].name;
                } else {
                    fileNameDisplay.innerHTML = '<i class="fas fa-file-image"></i> ' + totalFilesSelected + ' files selected';
                }
                
                // Create preview for each file
                Array.from(this.files).forEach(file => {
                    const reader = new FileReader();
                    
                    reader.onload = function(e) {
                        const imgElement = document.createElement('img');
                        imgElement.src = e.target.result;
                        imgElement.alt = file.name;
                        imgElement.className = 'preview-image';
                        imgElement.title = file.name;
                        previewContainer.appendChild(imgElement);
                    };
                    
                    reader.readAsDataURL(file);
                });
            }
        });
    }

    // Xử lý submit form
    if (uploadForm) {
        uploadForm.addEventListener('submit', function(e) {
            e.preventDefault();
            
            if (!fileInput.files || fileInput.files.length === 0) {
                showAlert('Please select at least one image to upload', 'warning');
                return;
            }
            
            // Reset processing variables
            filesProcessed = 0;
            isProcessing = true;
            pendingTasks = []; // Reset pending tasks
            
            // Hiện loading indicator
            if (loadingIndicator) {
                loadingIndicator.style.display = 'block';
            }
            
            // Clear previous results
            if (resultsContainer) {
                resultsContainer.innerHTML = '';
                resultsContainer.style.display = 'block';
                // Add a heading for all results
                resultsContainer.innerHTML = '<h3><i class="fas fa-chart-pie"></i> Analysis Results</h3><div id="results-list"></div>';
            }
            
            // Start processing queue
            processNextImage();
        });
    }
    
    // Process next image in queue
    function processNextImage() {
        if (imageQueue.length === 0) {
            // All images have been submitted, but we still need to wait for tasks to complete
            if (pendingTasks.length === 0) {
                // Done processing all images
                isProcessing = false;
                if (loadingIndicator) {
                    loadingIndicator.style.display = 'none';
                }
                showAlert('All images processed successfully!', 'success');
            }
            return;
        }
        
        const file = imageQueue.shift();
        
        // Create FormData for this file
        const formData = new FormData();
        formData.append('file', file);
        
        // Send request
        fetch('/predict', {
            method: 'POST',
            body: formData
        })
        .then(response => {
            if (!response.ok) {
                throw new Error('Network response was not ok');
            }
            return response.json();
        })
        .then(data => {
            // Create a placeholder result
            createPlaceholderResult(data, file, URL.createObjectURL(file));
            
            // Add to pending tasks
            pendingTasks.push({
                taskId: data.task_id,
                predictionId: data.prediction_id,
                file: file,
                imageUrl: URL.createObjectURL(file),
                resultId: `task-${data.task_id}`
            });
            
            // Start polling for this task
            pollTaskStatus(data.task_id);
            
            // Process next image
            processNextImage();
        })
        .catch(error => {
            console.error('Error:', error);
            showAlert('An error occurred while processing an image. Continuing with the rest...', 'error');
            
            // Increment count and continue
            filesProcessed++;
            processNextImage();
        });
    }
    
    // Create placeholder for result
    function createPlaceholderResult(data, file, imageUrl) {
        if (!resultsContainer) return;
        
        const resultsList = document.getElementById('results-list');
        
        // Create HTML for placeholder result
        const resultItem = document.createElement('div');
        resultItem.className = 'result-card';
        resultItem.id = `task-${data.task_id}`;
        resultItem.innerHTML = `
            <img src="${imageUrl}" alt="${file.name}" class="result-image">
            <div class="prediction pending">
                <i class="fas fa-spinner fa-spin"></i> Analyzing...
            </div>
            <div class="prediction-id">ID: ${data.prediction_id}</div>
            <div class="prediction-status">Status: Pending</div>
        `;
        
        // Add to results list
        resultsList.appendChild(resultItem);
        
        // Scroll to this result
        resultItem.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
    }
    
    // Poll task status
    function pollTaskStatus(taskId) {
        const taskIndex = pendingTasks.findIndex(task => task.taskId === taskId);
        if (taskIndex === -1) return; // Task not found
        
        const task = pendingTasks[taskIndex];
        
        // Poll the task status
        fetch(`/task/${taskId}`)
        .then(response => response.json())
        .then(data => {
            // Update UI with current status
            const resultElement = document.getElementById(task.resultId);
            if (resultElement) {
                const statusElement = resultElement.querySelector('.prediction-status');
                if (statusElement) {
                    statusElement.textContent = `Status: ${data.status}`;
                }
            }
            
            if (data.status === 'SUCCESS') {
                // Task completed successfully
                updateResultWithPrediction(task, data);
                
                // Remove from pending tasks
                pendingTasks.splice(taskIndex, 1);
                
                // Increment processed count
                filesProcessed++;
                
                // Check if all tasks are done
                if (isProcessing && imageQueue.length === 0 && pendingTasks.length === 0) {
                    isProcessing = false;
                    if (loadingIndicator) {
                        loadingIndicator.style.display = 'none';
                    }
                    showAlert('All images processed successfully!', 'success');
                }
            } else if (data.status === 'FAILURE') {
                // Task failed - Mark as Rotten by default for failed tasks
                if (resultElement) {
                    const predictionElement = resultElement.querySelector('.prediction');
                    if (predictionElement) {
                        predictionElement.className = 'prediction rotten';
                        predictionElement.innerHTML = '<i class="fas fa-times-circle"></i> Rotten';
                    }
                }
                
                // Remove from pending tasks
                pendingTasks.splice(taskIndex, 1);
                
                // Increment processed count
                filesProcessed++;
                
                // Continue checking other tasks
                if (isProcessing && imageQueue.length === 0 && pendingTasks.length === 0) {
                    isProcessing = false;
                    if (loadingIndicator) {
                        loadingIndicator.style.display = 'none';
                    }
                }
            } else {
                // Task still pending or in progress, poll again in 1 second
                setTimeout(() => pollTaskStatus(taskId), 1000);
            }
        })
        .catch(error => {
            console.error('Error polling task status:', error);
            // On error, default to Healthy
            const resultElement = document.getElementById(task.resultId);
            if (resultElement) {
                const predictionElement = resultElement.querySelector('.prediction');
                if (predictionElement && predictionElement.classList.contains('pending')) {
                    predictionElement.className = 'prediction healthy';
                    predictionElement.innerHTML = '<i class="fas fa-check-circle"></i> Healthy';
                }
            }
            // Retry after 2 seconds
            setTimeout(() => pollTaskStatus(taskId), 2000);
        });
    }
    
    // Update result with prediction
    function updateResultWithPrediction(task, data) {
        const resultElement = document.getElementById(task.resultId);
        if (!resultElement) return;
        
        console.log("Task data received:", JSON.stringify(data));
        
        // Mặc định là Healthy
        let condition = "healthy";
        
        // Kiểm tra kết quả trong nhiều định dạng khác nhau
        if (data.result) {
            // Nếu result là một chuỗi
            if (typeof data.result === 'string') {
                condition = data.result.toLowerCase();
            } 
            // Nếu result có thuộc tính prediction là chuỗi (định dạng mới)
            else if (typeof data.result.prediction === 'string') {
                condition = data.result.prediction.toLowerCase();
            } 
            // Định dạng cũ với object prediction
            else if (data.result.prediction && typeof data.result.prediction === 'object') {
                if (data.result.prediction.condition) {
                    condition = data.result.prediction.condition.toLowerCase();
                }
            }
        } 
        // Kiểm tra trực tiếp từ data.prediction (API cũ)
        else if (data.prediction) {
            if (typeof data.prediction === 'string') {
                condition = data.prediction.toLowerCase();
            } else if (typeof data.prediction === 'object' && data.prediction.condition) {
                condition = data.prediction.condition.toLowerCase();
            }
        }
        
        console.log("Condition determined:", condition);
        
        // Capitalize first letter
        const displayCondition = condition.charAt(0).toUpperCase() + condition.slice(1);
        
        // Create icon based on condition
        const resultIcon = condition === 'healthy' ? 
            '<i class="fas fa-check-circle"></i>' : 
            '<i class="fas fa-times-circle"></i>';
        
        // Update prediction display
        const predictionElement = resultElement.querySelector('.prediction');
        if (predictionElement) {
            predictionElement.className = `prediction ${condition}`;
            predictionElement.innerHTML = `${resultIcon} ${displayCondition}`;
        }
        
        // Update view details button
        const predictionId = data.result ? data.result.prediction_id : (data.prediction_id || task.predictionId);
        
        if (!resultElement.querySelector('.view-details-btn')) {
            resultElement.innerHTML += `
                <a href="/prediction/${predictionId}" class="submit-btn view-details-btn">
                    <i class="fas fa-info-circle"></i> View Details
                </a>
            `;
        }
        
        // Show success notification
        showAlert(`Analysis complete: ${displayCondition}`, 'success');
    }

    // Display result for a single image (for legacy support)
    function displayResult(data, file, imageUrl) {
        if (!resultsContainer) return;
        
        const resultsList = document.getElementById('results-list');
        
        console.log("Legacy display data:", JSON.stringify(data));
        
        // Mặc định là Healthy
        let condition = "Healthy";
        
        // Kiểm tra nhiều định dạng khác nhau
        if (data.prediction) {
            if (typeof data.prediction === 'string') {
                // Nếu là chuỗi, sử dụng trực tiếp
                condition = data.prediction;
            } else if (typeof data.prediction === 'object') {
                // Nếu là object, kiểm tra condition
                if (data.prediction.condition) {
                    condition = data.prediction.condition;
                }
            }
        }
        
        // Đảm bảo viết hoa chữ cái đầu
        condition = condition.charAt(0).toUpperCase() + condition.slice(1).toLowerCase();
        
        console.log("Determined condition:", condition);
        
        // Create icon based on condition
        const resultIcon = condition.toLowerCase() === 'healthy' ? 
            '<i class="fas fa-check-circle"></i>' : 
            '<i class="fas fa-times-circle"></i>';
        
        // Create HTML for this result
        const resultItem = document.createElement('div');
        resultItem.className = 'result-card';
        resultItem.innerHTML = `
            <img src="${imageUrl}" alt="${file.name}" class="result-image">
            <div class="prediction ${condition.toLowerCase()}">${resultIcon} ${condition}</div>
            <div class="prediction-id">ID: ${data.prediction_id}</div>
            <a href="/prediction/${data.prediction_id}" class="submit-btn view-details-btn">
                <i class="fas fa-info-circle"></i> View Details
            </a>
        `;
        
        // Add to results list
        resultsList.appendChild(resultItem);
        
        // Scroll to this result
        resultItem.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
    }
    
    // Display alerts
    function showAlert(message, type) {
        // Check if alert already exists, remove it
        const existingAlert = document.querySelector('.alert');
        if (existingAlert) {
            existingAlert.remove();
        }
        
        // Create new alert
        const alert = document.createElement('div');
        alert.className = `alert alert-${type}`;
        
        // Choose icon based on alert type
        let icon = '';
        switch(type) {
            case 'success':
                icon = '<i class="fas fa-check-circle"></i>';
                break;
            case 'warning':
                icon = '<i class="fas fa-exclamation-triangle"></i>';
                break;
            case 'error':
                icon = '<i class="fas fa-times-circle"></i>';
                break;
            default:
                icon = '<i class="fas fa-info-circle"></i>';
        }
        
        alert.innerHTML = `${icon} ${message}`;
        
        // Add to body
        document.body.appendChild(alert);
        
        // Display animation
        setTimeout(() => {
            alert.classList.add('show');
        }, 10);
        
        // Auto hide after 3 seconds
        setTimeout(() => {
            alert.classList.remove('show');
            setTimeout(() => {
                alert.remove();
            }, 300);
        }, 3000);
    }
}); 