// static/js/auth.js

document.addEventListener('DOMContentLoaded', function() {
    const loginForm = document.getElementById('loginForm');
    const messageDiv = document.getElementById('message');

    if (loginForm) {
        // Ngăn chặn form gửi đi theo cách truyền thống
        loginForm.addEventListener('submit', function(event) {
            event.preventDefault();

            // Lấy giá trị từ form
            const username = document.getElementById('username').value;
            const password = document.getElementById('password').value;

            // Xóa thông báo lỗi cũ
            messageDiv.classList.add('d-none');

            // Gửi dữ liệu dưới dạng JSON đến API Flask
            fetch('/api/auth/login', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                },
                body: JSON.stringify({ username: username, password: password })
            })
            .then(response => {
                if (response.ok) {
                    return response.json(); // Đăng nhập thành công
                } else {
                    // Xử lý lỗi 401
                    throw new Error("Thông tin đăng nhập không hợp lệ.");
                }
            })
            .then(data => {
                // Chuyển hướng khi đăng nhập thành công
                window.location.href = data.redirect_url || '/dashboard';
            })
            .catch(error => {
                // Hiển thị lỗi ra màn hình
                messageDiv.innerText = error.message || "Đã xảy ra lỗi kết nối.";
                messageDiv.classList.remove('d-none');
            });
        });
    }
});