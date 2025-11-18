from datetime import date, datetime
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.types import BigInteger, Date, Integer, String
from typing import Optional

from models.base import Record, Task



class JSTask(Task):
    __tablename__ = "cwl_js_tasks"
    
    map_task_id: Mapped[int] = mapped_column(BigInteger)
    asin: Mapped[str] = mapped_column(String(50))
    start_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    end_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    
    # def __init__(self, **kw: Any) -> None:
    #     super().__init__(**kw)
    #     return



class JSRecord(Record):
    __tablename__ = "cwl_js_records"
    
    asin: Mapped[str] = mapped_column(String(50))
    date: Mapped[Optional[datetime]] = mapped_column(Date, nullable=True)
    price: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    sales: Mapped[int] = mapped_column(Integer, default=0)
    
    # def __init__(self, **kw: Any) -> None:
    #     super().__init__(**kw)
    #     return