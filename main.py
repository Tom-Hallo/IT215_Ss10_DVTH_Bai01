from fastapi import FastAPI, Depends, HTTPException, status
from fastapi.responses import JSONResponse
from sqlalchemy import create_engine, Column, Integer, String, DateTime
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker, Session
from datetime import datetime

# 1. Phân tích Input/Output:
# - Input: Path Parameter 'shipment_id' (int), Phương thức GET, Endpoint: /shipments/{shipment_id}
# - Output thành công (200 OK): JSON chứa status_code, message và object data chi tiết của vận đơn.
# - Output thất bại (404 Not Found): JSON trả về thông báo lỗi sạch sẽ bằng tiếng Việt, data là null.

# 2. So sánh giải pháp (Kịch bản bảng shipments có 100.000 bản ghi):
# - Giải pháp 1 (.all() + lọc Python): Kéo toàn bộ 100.000 bản ghi lên RAM Server, sinh câu lệnh SELECT không điều kiện. 
#   Hậu quả: Tiêu tốn hàng trăm MB RAM, gây nghẽn băng thông mạng (I/O) và dễ làm crash hệ thống (OOM) khi có nhiều request.
# - Giải pháp 2 (.first() từ DB): Chỉ kéo đúng 1 bản ghi duy nhất lên RAM, sinh câu lệnh SQL có 'WHERE id = :id LIMIT 1'.
#   Hiệu năng: Tốc độ xử lý cực nhanh, chỉ tốn vài KB RAM do tận dụng tối đa cơ chế quét Index có sẵn của MySQL.
# - Kết luận: Bắt buộc chọn Giải pháp 2 vì nguyên tắc tối ưu truy vấn cốt lõi là luôn lọc dữ liệu ở tầng Database.

DATABASE_URL = "mysql+pymysql://user:password@localhost:3306/warehouse_db"

engine = create_engine(DATABASE_URL, pool_size=10, max_overflow=20, pool_pre_ping=True)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()

class ShipmentModel(Base):
    __tablename__ = "shipments"

    id = Column(Integer, primary_key=True, index=True)
    tracking_number = Column(String(50), unique=True, index=True)
    status = Column(String(50))
    sender = Column(String(100))
    receiver = Column(String(100))
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

app = FastAPI(title="Warehouse Management System API")

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

@app.exception_handler(HTTPException)
async def custom_http_exception_handler(request, exc: HTTPException):
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "status_code": exc.status_code,
            "message": exc.detail,
            "data": None
        }
    )

@app.exception_handler(Exception)
async def global_exception_handler(request, exc: Exception):
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={
            "status_code": 500,
            "message": "Hệ thống gặp sự cố trong quá trình xử lý truy vấn.",
            "data": None
        }
    )

@app.get("/shipments/{shipment_id}")
async def get_shipment_by_id(shipment_id: int, db: Session = Depends(get_db)):
    shipment = db.query(ShipmentModel).filter(ShipmentModel.id == shipment_id).first()
    
    if not shipment:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Không tìm thấy mã vận đơn yêu cầu trên hệ thống."
        )
        
    return {
        "status_code": 200,
        "message": "Tra cứu thông tin vận đơn thành công.",
        "data": {
            "id": shipment.id,
            "tracking_number": shipment.tracking_number,
            "status": shipment.status,
            "sender": shipment.sender,
            "receiver": shipment.receiver,
            "updated_at": shipment.updated_at.isoformat() + "Z" if shipment.updated_at else None
        }
    }