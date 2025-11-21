# app.py - PHIÊN BẢN CUỐI CÙNG VÀ ĐÃ TỐI ƯU HÓA

from flask import Flask, request, jsonify, render_template
import base64
import datetime
import database
from processor import process_license_plate

app = Flask(__name__)


# --- HÀM TIỆN ÍCH: FORMAT DATETIME (FIX TIMEZONE) ---
def format_datetime_for_json(dt_object):
    """Định dạng đối tượng datetime thành chuỗi text thuần, loại bỏ timezone."""
    if isinstance(dt_object, datetime.datetime):
        if dt_object.tzinfo is not None:
            dt_object = dt_object.replace(tzinfo=None)

        return dt_object.strftime("%d/%m/%Y %H:%M:%S")

    return dt_object


# --- KHỞI TẠO HỆ THỐNG ---

database.init_db()


# --- ROUTES HIỂN THỊ FRONTEND VÀ XÁC THỰC ---

@app.route('/login')
def login_page():
    return render_template('login.html')


@app.route('/dashboard')
def dashboard_page():
    return render_template('dashboard.html')


@app.route('/logs')
def logs_page():
    """Phục vụ trang lịch sử giao dịch."""
    return render_template('logs.html')


@app.route('/')
def index():
    return "Hệ thống Quản lý Bãi đỗ xe - API đang hoạt động! Truy cập /login"


@app.route('/api/auth/login', methods=['POST'])
def authenticate():
    """Xử lý yêu cầu đăng nhập."""
    data = request.get_json()
    username = data.get('username')
    password = data.get('password')

    if username == "admin" and password == "12345":
        return jsonify({
            "status": "success",
            "message": "Đăng nhập thành công",
            "redirect_url": "/dashboard"
        })
    else:
        return jsonify({
            "status": "error",
            "message": "Tên đăng nhập hoặc mật khẩu không đúng."
        }), 401


# --- ROUTES XỬ LÝ AI CORE VÀ DATABASE ---

@app.route('/api/check_in', methods=['POST'])
def check_in():
    """Xử lý xe VÀO: Ghi nhận thời gian HIỆN TẠI."""
    time_in = datetime.datetime.now()

    if 'file' not in request.files:
        return jsonify({"error": "Vui lòng gửi file với key là 'file'"}), 400

    file = request.files['file']
    image_bytes = file.read()

    try:
        recognized_plates, processed_img_bytes = process_license_plate(image_bytes)

        if not recognized_plates:
            return jsonify({
                "status": "error",
                "message": "Không nhận diện được biển số nào."
            }), 200

        main_plate = recognized_plates[0]
        img_base64 = base64.b64encode(processed_img_bytes).decode('utf-8')

        log_entry = database.log_vehicle_in(main_plate, img_base64, time_in)

        if 'time_in' in log_entry:
            log_entry['time_in'] = format_datetime_for_json(log_entry['time_in'])

        return jsonify({
            "status": "success",
            "data": log_entry,
            "plate": main_plate,
            "processed_image_base64": img_base64
        }), 200

    except Exception as e:
        app.logger.error(f"Lỗi API check_in: {e}", exc_info=True)
        return jsonify({"error": f"Lỗi máy chủ nội bộ: {str(e)}"}), 500


@app.route('/api/check_out', methods=['POST'])
def check_out():
    """Xử lý xe RA: Ghi nhận thời gian HIỆN TẠI."""
    time_out = datetime.datetime.now()

    if 'file' not in request.files:
        return jsonify({"error": "Vui lòng gửi file với key là 'file'"}), 400

    file = request.files['file']
    image_bytes = file.read()

    try:
        recognized_plates, processed_img_bytes = process_license_plate(image_bytes)

        if not recognized_plates:
            return jsonify({
                "status": "error",
                "message": "Không thể nhận diện biển số."
            }), 200

        main_plate = recognized_plates[0]
        log_result = database.log_vehicle_out(main_plate, time_out)

        if 'time_in' in log_result:
            log_result['time_in'] = format_datetime_for_json(log_result['time_in'])
        if 'time_out' in log_result:
            log_result['time_out'] = format_datetime_for_json(log_result['time_out'])

        return jsonify(log_result), 200

    except Exception as e:
        app.logger.error(f"Lỗi API check_out: {e}", exc_info=True)
        return jsonify({"error": f"Lỗi máy chủ nội bộ: {str(e)}"}), 500


@app.route('/api/admin/logs', methods=['GET'])
def get_parking_logs():
    """
    API lấy toàn bộ lịch sử ra/vào bãi xe.
    """
    try:
        logs = database.get_all_logs()
        return jsonify(logs), 200
    except Exception as e:
        app.logger.error(f"Lỗi API get_parking_logs: {e}", exc_info=True)
        return jsonify({"error": "Không thể truy vấn dữ liệu."}), 500


# --- ENTRY POINT ---

if __name__ == '__main__':
    app.run(debug=False, use_reloader=False, host='0.0.0.0', port=5000)