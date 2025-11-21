# database.py - Quản lý CSDL MongoDB (Phiên bản Cuối cùng)

from pymongo import MongoClient
import datetime
import os

# --- THIẾT LẬP KẾT NỐI MONGODB ---
MONGO_URI = os.environ.get('MONGO_URI', 'mongodb://localhost:27017/')
DB_NAME = 'smart_parking_db'

try:
    CLIENT = MongoClient(MONGO_URI)
    DB = CLIENT[DB_NAME]
    LOGS_COLLECTION = DB['parking_logs']
    print("Database: MongoDB kết nối thành công.")
except Exception as e:
    print(f"Database: LỖI KẾT NỐI MONGODB: {e}")
    LOGS_COLLECTION = None


def init_db():
    """Khởi tạo Index để tìm kiếm nhanh hơn."""
    if LOGS_COLLECTION is None:
        return {"status": "error", "message": "Lỗi DB."}

    LOGS_COLLECTION.create_index([("plate_number", 1), ("status", 1)])
    return {"status": "ready"}


def log_vehicle_in(plate_number, image_base64, time_in):
    """
    Ghi log khi xe vào (Sử dụng time_in được truyền vào từ app.py).
    """
    if LOGS_COLLECTION is None:
        return {"status": "error", "message": "Lỗi DB."}

    # 1. Kiểm tra xe đang 'IN'
    existing_log = LOGS_COLLECTION.find_one({
        "plate_number": plate_number,
        "status": "IN"
    })

    if existing_log:
        existing_log['_id'] = str(existing_log['_id'])
        return {
            "status": "warning",
            "message": f"Xe {plate_number} đã ở trong bãi.",
            "plate": existing_log['plate_number'],
            "time_in": existing_log['time_in']
        }

    # 2. Tạo Document mới
    log_doc = {
        "plate_number": plate_number,
        "time_in": time_in,  # SỬ DỤNG THỜI GIAN ĐÃ CỐ ĐỊNH TỪ APP.PY
        "time_out": None,
        "fee": 0,
        "status": "IN",
        "image_in_base64": image_base64
    }

    LOGS_COLLECTION.insert_one(log_doc)

    # Chuyển ObjectId sang string cho JSON
    log_doc['_id'] = str(log_doc['_id'])
    log_doc['plate'] = plate_number

    print(f"Database: Đã ghi log xe VÀO (MongoDB): {plate_number}")

    return log_doc


def log_vehicle_out(plate_number, time_out):
    """
    Ghi log khi xe ra (Sử dụng time_out được truyền vào từ app.py).
    """
    if LOGS_COLLECTION is None:
        return {"status": "error", "message": "Lỗi DB."}

    # 1. Tìm bản ghi 'IN' gần nhất
    log_to_update = LOGS_COLLECTION.find_one({
        "plate_number": plate_number,
        "status": "IN"
    }, sort=[('time_in', -1)])

    if not log_to_update:
        return {"status": "error", "message": f"Xe {plate_number} không có trong bãi."}

    # 2. Tính toán thời gian và chi phí
    time_in = log_to_update['time_in']

    # Tính toán dựa trên time_out MỚI được truyền vào
    duration_hours = (time_out - time_in).total_seconds() / 3600
    fee = round(duration_hours * 10000, 0)

    # 3. Cập nhật Document
    LOGS_COLLECTION.update_one(
        {"_id": log_to_update['_id']},
        {"$set": {
            "time_out": time_out,  # SỬ DỤNG THỜI GIAN ĐÃ CỐ ĐỊNH
            "fee": fee,
            "status": "OUT"
        }}
    )

    log_to_update['time_out'] = time_out
    log_to_update['fee'] = fee
    log_to_update['status'] = 'OUT'

    # Chuyển ObjectId sang string
    log_to_update['_id'] = str(log_to_update['_id'])
    log_to_update['plate'] = plate_number

    print(f"Database: Đã ghi log xe RA (MongoDB): {plate_number}, Phí: {fee} VNĐ")

    return log_to_update



def get_all_logs():
    """
    Truy vấn và lấy tất cả các bản ghi, xử lý lỗi byte serialization.
    """
    if LOGS_COLLECTION is None:
        return {"status": "error", "message": "Lỗi DB."}

    logs = list(LOGS_COLLECTION.find({}).sort('time_in', -1))

    # Chuyển đổi ObjectId, định dạng datetime và sửa lỗi bytes
    for log in logs:
        # 1. Fix: Chuyển ObjectId
        log['_id'] = str(log['_id'])

        # 2. Fix: Chuyển Datetime sang string
        if log.get('time_in'):
            log['time_in'] = log['time_in'].strftime("%d/%m/%Y %H:%M:%S")
        if log.get('time_out'):
            log['time_out'] = log['time_out'].strftime("%d/%m/%Y %H:%M:%S")

        # 3. FIX QUAN TRỌNG: Xử lý lỗi bytes (image_in_base64)
        if log.get('image_in_base64') and isinstance(log['image_in_base64'], bytes):
            # Decode bytes object trở lại thành chuỗi string (UTF-8)
            log['image_in_base64'] = log['image_in_base64'].decode('utf-8')

        if 'fee' not in log:
            log['fee'] = 0

    return logs