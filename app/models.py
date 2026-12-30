from sqlalchemy import Column, DateTime, Integer, String
from app.database import Base


class ServiceRequest(Base):
    __tablename__ = "service_requests"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    customer_id = Column(String(20), nullable=False, index=True)
    message = Column(String(500), nullable=False)
    pin_code = Column(String(6), nullable=False)
    status = Column(String(20), nullable=False, default="open")
    created_at = Column(DateTime, nullable=False)
    category = Column(String(30), nullable=True, default=None)
    priority = Column(String(10), nullable=True, default=None)
    draft_reply = Column(String(300), nullable=True, default=None)
