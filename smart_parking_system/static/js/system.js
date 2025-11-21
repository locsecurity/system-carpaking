// static/js/system.js - PHIÊN BẢN CUỐI CÙNG VÀ HOÀN THIỆN LOGIC

const API_BASE_URL = 'http://localhost:5000/api';

// --- HÀM 1: XỬ LÝ TIMEZONE (Đã fix lỗi lệch giờ) ---
function formatFullDateTime(dtString) {
    if (!dtString) return '---';

    const parts = dtString.split(' ');
    const dateParts = parts[0].split('/');

    // Chuyển thành định dạng chuẩn MM/DD/YYYY HH:MM:SS để JS hiểu
    const safeString = `${dateParts[1]}/${dateParts[0]}/${dateParts[2]} ${parts[1]}`;

    // Tạo đối tượng Date (sử dụng giờ địa phương)
    const date = new Date(safeString);

    return date.toLocaleString('vi-VN', {
        year: 'numeric',
        month: '2-digit',
        day: '2-digit',
        hour: '2-digit',
        minute: '2-digit',
        second: '2-digit',
        hour12: false
    });
}

// --- HÀM 2: QUẢN LÝ ĐỒNG HỒ THỜI GIAN THỰC ---
function updateClock() {
    const now = new Date();
    const formattedTime = now.toLocaleString('vi-VN', {
        year: 'numeric',
        month: '2-digit',
        day: '2-digit',
        hour: '2-digit',
        minute: '2-digit',
        second: '2-digit',
        hour12: false
    });

    const clockElement = document.getElementById('currentClock');
    if (clockElement) {
        clockElement.innerText = formattedTime;
    }
}

// --- HÀM 3: QUẢN LÝ PLACEHOLDER ẢNH ---
function toggleImagePlaceholder(imgElementId, showPlaceholder) {
    const imgElement = document.getElementById(imgElementId);
    if (!imgElement) return;

    const parentBox = imgElement.closest('.result-image-box');
    if (!parentBox) return;

    const placeholder = parentBox.querySelector('.placeholder-text');

    if (showPlaceholder) {
        imgElement.style.display = 'none';
        if (placeholder) placeholder.style.display = 'block';
    } else {
        imgElement.style.display = 'block';
        if (placeholder) placeholder.style.display = 'none';
    }
}

// --- HÀM CHÍNH: XỬ LÝ API (sendImageToAPI) ---
// static/js/system.js (Thay thế hàm sendImageToAPI)

async function sendImageToAPI(endpoint, fileInputId, loadingId, resultContainerId, imageContainerId) {
    const fileInput = document.getElementById(fileInputId);
    const file = fileInput.files[0];
    const loading = document.getElementById(loadingId);
    const resultContainer = document.getElementById(resultContainerId);
    const imageContainer = document.getElementById(imageContainerId);

    if (!file) {
        alert("Vui lòng chọn file ảnh để nhận diện!");
        return;
    }

    loading.classList.remove('d-none');
    resultContainer.innerHTML = 'Đang nhận diện...';
    imageContainer.src = '';
    toggleImagePlaceholder(imageContainerId, true); // Hiện placeholder

    try {
        const formData = new FormData();
        formData.append('file', file);

        const response = await fetch(`${API_BASE_URL}/${endpoint}`, {
            method: 'POST',
            body: formData
        });

        const data = await response.json();

        // 4. XỬ LÝ KẾT QUẢ TRẢ VỀ (CHỦ YẾU LÀ VẼ LẠI GIAO DIỆN)

        // --- 4.1. KHAI BÁO CÁC BIẾN CẦN THIẾT ---
        const isSuccessOrWarning = data.status === 'success' || data.status === 'warning';
        const sourceData = data.data || data;

        const plate = sourceData.plate || "KHÔNG TÌM THẤY";
        const timeIn = sourceData.time_in;

        // --- 4.2. XỬ LÝ TRƯỜNG HỢP THÀNH CÔNG/CẢNH BÁO ---
        if (isSuccessOrWarning) {

            // Cập nhật biển số (Chung)
            document.getElementById(`${endpoint.split('_')[1]}_plate_result`).innerText = plate;

            // Xử lý hiển thị ảnh
            if (data.processed_image_base64) {
                 imageContainer.src = `data:image/jpeg;base64,${data.processed_image_base64}`;
                 toggleImagePlaceholder(imageContainerId, false); // Ẩn placeholder
            } else {
                 toggleImagePlaceholder(imageContainerId, true);
            }

            if (endpoint === 'check_in') {
                const msg = data.status === 'warning'
                            ? `⚠️ Xe đã ở trong bãi! (${sourceData.message})`
                            : '✅ Biển số đã được ghi nhận!';

                document.getElementById('in_status_msg').innerText = msg;
                document.getElementById('in_time_result').innerText = formatFullDateTime(timeIn);
                document.getElementById('in_db_status').innerText = 'Đã lưu thành công';

            } else if (endpoint === 'check_out') {
                // Logic Check-Out - Dữ liệu đã được Backend tính toán
                const fee = sourceData.fee;
                const timeOut = sourceData.time_out;

                document.getElementById('out_status_msg').innerText = '✅ Thanh toán thành công!';

                const formattedTimeIn = formatFullDateTime(timeIn);
                const formattedTimeOut = formatFullDateTime(timeOut);

                // Cập nhật các trường chính
                document.getElementById('out_time_result').innerHTML = `<i class="far fa-clock me-2"></i>Vào: ${formattedTimeIn}<br><i class="far fa-clock me-2"></i>Ra: ${formattedTimeOut}`;
                document.getElementById('out_fee_result').innerText = `${fee.toLocaleString('vi-VN')} VNĐ`;
            }
        } else {
            // --- XỬ LÝ LỖI LOGIC (Status: 'error' từ Backend) ---
            resultContainer.innerHTML = `❌ Lỗi Logic: ${data.message || 'Lỗi không xác định.'}`;
            document.getElementById(`${endpoint.split('_')[1]}_plate_result`).innerText = 'KHÔNG TÌM THẤY';
             toggleImagePlaceholder(imageContainerId, true);
        }

    } catch (error) {
        // Khối catch chỉ bắt lỗi mạng/kết nối. Nếu code trên bị lỗi (crash), nó sẽ rơi vào đây.
        console.error('LỖI KHI XỬ LÝ JSON (JavaScript Crash):', error);
        resultContainer.innerHTML = '❌ Lỗi Server. Kiểm tra Console F12!';
    } finally {
        loading.classList.add('d-none');
    }
}


// --- HÀM PUBLIC VÀ KHỞI TẠO ---

function handleCheckIn() {
    sendImageToAPI('check_in', 'fileInputIn', 'loadingIn', 'in_status_msg', 'in_processed_image');
}

function handleCheckOut() {
    sendImageToAPI('check_out', 'fileInputOut', 'loadingOut', 'out_status_msg', 'out_processed_image');
}

document.addEventListener('DOMContentLoaded', function() {
    // 1. Khởi động đồng hồ
    updateClock();
    setInterval(updateClock, 1000);

    // 2. Listener cho input file (Ẩn/Hiện placeholder)
    document.getElementById('fileInputIn').addEventListener('change', function() {
        document.getElementById('in_status_msg').innerText = 'Ảnh đã sẵn sàng. Nhấn CHẠY NHẬN DIỆN.';
        toggleImagePlaceholder('in_processed_image', true);
    });
    document.getElementById('fileInputOut').addEventListener('change', function() {
        document.getElementById('out_status_msg').innerText = 'Ảnh đã sẵn sàng. Nhấn CHẠY NHẬN DIỆN.';
        toggleImagePlaceholder('out_processed_image', true);
    });

    // 3. Khởi tạo trạng thái placeholder ban đầu
    toggleImagePlaceholder('in_processed_image', true);
    toggleImagePlaceholder('out_processed_image', true);
});