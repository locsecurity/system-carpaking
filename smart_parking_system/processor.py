import cv2
import easyocr
from ultralytics import YOLO
import numpy as np
import re

# --- Cấu hình ---
MODEL_PATH = './models/bestm.pt'  # đường dẫn đã tải về google drive

# Danh sách ký tự cho phép (Chỉ số và chữ cái viết hoa)
ALLOW_LIST = '0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ'

# Mapping sửa lỗi nhầm lẫn phổ biến
# Chữ -> Số (Dùng cho vị trí bắt buộc là số)
DICT_CHAR_TO_INT = {'O': '0', 'I': '1', 'J': '3', 'B': '8', 'G': '6', 'S': '5', 'Z': '2', 'Q': '0', 'D': '0'}
# Số -> Chữ (Dùng cho vị trí bắt buộc là chữ)
DICT_INT_TO_CHAR = {'0': 'O', '1': 'I', '3': 'J', '8': 'B', '6': 'G', '5': 'S', '2': 'Z', '4': 'A'}

try:
    YOLO_MODEL = YOLO(MODEL_PATH)
    # Bỏ 'vi', chỉ dùng 'en' vì biển số không có dấu. Thêm gpu=True
    READER = easyocr.Reader(['en'])
    print("AI Core: Models loaded successfully.")
except Exception as e:
    print(f"AI Core: ERROR loading models: {e}")
    YOLO_MODEL = None
    READER = None


def fix_plate_format(text):
    """
    Hàm sửa lỗi logic dựa trên quy chuẩn biển số xe máy/ô tô Việt Nam.
    Định dạng chung: NN-C-NNNNN (2 Số - 1 Chữ - N Số)
    Ví dụ: 29H1-12345 hoặc 30A-123.45
    """
    text_list = list(text)
    n = len(text_list)

    # Nếu quá ngắn hoặc quá dài, trả về nguyên gốc (hoặc lọc bỏ)
    if n < 7 or n > 10:
        return text

    # Quy tắc heuristic cơ bản cho biển dân sự:
    # 2 ký tự đầu luôn là Số (Mã tỉnh: 29, 30, 60...)
    for i in [0, 1]:
        if text_list[i] in DICT_CHAR_TO_INT:
            text_list[i] = DICT_CHAR_TO_INT[text_list[i]]

    # Ký tự thứ 3 thường là Chữ (Series: A, B, C...)
    # Lưu ý: Biển xe máy điện có thể khác, đây là logic cho xe xăng phổ thông
    if n > 2:
        if text_list[2] in DICT_INT_TO_CHAR:
            text_list[2] = DICT_INT_TO_CHAR[text_list[2]]

    # Các ký tự cuối thường là Số
    # Bắt đầu từ ký tự thứ 3 hoặc 4 trở đi tùy format
    start_check_num = 3
    # Một số biển 4 số cũ hoặc biển xe máy có thêm 1 chữ cái ở vị trí 3 (index 3),
    # ta có thể du di check từ index 4 trở đi
    for i in range(start_check_num, n):
        if text_list[i] in DICT_CHAR_TO_INT:
            text_list[i] = DICT_CHAR_TO_INT[text_list[i]]

    return "".join(text_list)


def preprocess_image(img):
    """Tăng cường chất lượng ảnh biển số trước khi OCR"""
    # Chuyển xám
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)

    # Resize: Nếu ảnh quá nhỏ, phóng to lên để OCR dễ đọc
    h, w = gray.shape
    if h < 100:
        scale = 3
        gray = cv2.resize(gray, None, fx=scale, fy=scale, interpolation=cv2.INTER_CUBIC)
    elif h < 200:
        scale = 2
        gray = cv2.resize(gray, None, fx=scale, fy=scale, interpolation=cv2.INTER_CUBIC)

    # Tăng tương phản (Optional - thử nghiệm nếu cần)
    # gray = cv2.equalizeHist(gray)

    return gray


def process_license_plate(image_bytes: bytes):
    if not YOLO_MODEL or not READER:
        return ["System Error"], b""

    np_array = np.frombuffer(image_bytes, np.uint8)
    image = cv2.imdecode(np_array, cv2.IMREAD_COLOR)
    if image is None:
        return ["Invalid Image"], b""

    # Detect
    results = YOLO_MODEL.predict(source=image, conf=0.4, verbose=False)  # conf=0.4 để lọc bớt nhiễu
    recognized_plates = []

    for res in results:
        boxes = res.boxes.xyxy
        for box in boxes:
            x1, y1, x2, y2 = map(int, box)

            # Crop ảnh
            plate_crop = image[y1:y2, x1:x2]
            if plate_crop.size == 0: continue

            # Pre-process
            processed_crop = preprocess_image(plate_crop)

            # OCR Detect
            # detail=1 để lấy cả tọa độ text, giúp sắp xếp dòng trên/dòng dưới
            ocr_result = READER.readtext(processed_crop, detail=1, allowlist=ALLOW_LIST)

            # Xử lý kết quả OCR (Quan trọng cho biển 2 dòng)
            if ocr_result:
                # Sắp xếp kết quả theo tọa độ Y (từ trên xuống dưới)
                # item[0] là box, item[0][0][1] là y của điểm trên cùng bên trái
                ocr_result.sort(key=lambda item: item[0][0][1])

                # Nối các đoạn text lại với nhau
                raw_text = "".join([item[1] for item in ocr_result])

                # Làm sạch lần cuối (chỉ giữ alnum)
                clean_text = re.sub(r'[\W_]+', '', raw_text).upper()

                # Áp dụng logic sửa lỗi thông minh
                final_text = fix_plate_format(clean_text)

                recognized_plates.append(final_text)

                # Vẽ lên ảnh gốc
                cv2.rectangle(image, (x1, y1), (x2, y2), (0, 255, 0), 2)
                cv2.putText(image, final_text, (x1, y1 - 10),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.9, (0, 255, 0), 2)

    success, encoded_image = cv2.imencode('.jpg', image)
    return recognized_plates, encoded_image.tobytes()