from datetime import date, datetime
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.schema import Index
from sqlalchemy.types import Boolean, BigInteger, Date, DECIMAL, Integer, String, Text
from typing import Optional

from models.base import Record, Task



class BaseMapTask(Task):
    __abstract__ = True
    
    src: Mapped[str] = mapped_column(String(50))
    src_id: Mapped[int] = mapped_column(BigInteger)
    prod_sku: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    prod_id: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    prod_type: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    prod_url: Mapped[Optional[str]] = mapped_column(String(1000), nullable=True)
    prod_img: Mapped[Optional[str]] = mapped_column(String(1000), nullable=True)
    rt_sku: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    rt_id: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    rt_url: Mapped[Optional[str]] = mapped_column(String(1000), nullable=True)
    rt_img: Mapped[Optional[str]] = mapped_column(String(1000), nullable=True)
    rt_variation: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    rt_is_represent: Mapped[Optional[bool]] = mapped_column(Boolean, nullable=True)
    asin: Mapped[str] = mapped_column(String(50))
    amz_url: Mapped[Optional[str]] = mapped_column(String(1000), nullable=True)
    amz_img: Mapped[Optional[str]] = mapped_column(String(1000), nullable=True)
    amz_rating: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    amz_avail_date: Mapped[Optional[datetime]] = mapped_column(Date, nullable=True)
    amz_brand_fm_upc: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    js_count: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    group: Mapped[Optional[float]] = mapped_column(DECIMAL(7, 2), nullable=True)
    
    # def __init__(self, **kw: Any) -> None:
    #     super().__init__(**kw)
    #     return



class MapTask(BaseMapTask):
    __tablename__ = "cwl_map_tasks"
    
    # def __init__(self, **kw: Any) -> None:
    #     super().__init__(**kw)
    #     return



class TempMapTask(BaseMapTask):
    __tablename__ = "temp_map_tasks"
    
    # def __init__(self, **kw: Any) -> None:
    #     super().__init__(**kw)
    #     return



class BaseMapRecord(Record):
    __abstract__ = True
    
    prod_skus: Mapped[str] = mapped_column(String(500))
    prod_id: Mapped[str] = mapped_column(String(50))
    rt_skus: Mapped[str] = mapped_column(String(500))
    rt_id: Mapped[str] = mapped_column(String(50))
    asins: Mapped[str] = mapped_column(String(500))
    asin: Mapped[str] = mapped_column(String(50))
    amz_rating: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    amz_avail_date: Mapped[Optional[datetime]] = mapped_column(Date, nullable=True)
    
    def __init__(self, **kw) -> None:
        
        def check_duplicate(kw: dict, column_name: str) -> str:
            str_list: str = kw.get(column_name, None)
            if not str_list:
                return "not_found"
            else:
                orig_list = list(set(str_list.split(",")))
                new_list = [item for item in orig_list if item!="not_found"]
                new_str_list = ",".join(new_list) if len(new_list)>0 else "not_found"
                return new_str_list
        
        super().__init__(**kw)
        
        self.prod_skus = check_duplicate(kw, "prod_skus")
        self.prod_id = check_duplicate(kw, "prod_id")
        self.rt_skus = check_duplicate(kw, "rt_skus")
        self.rt_id = check_duplicate(kw, "rt_id")
        self.asins = check_duplicate(kw, "asins")
        self.asin = check_duplicate(kw, "asin")
        
        return



class MapSkuRecord(BaseMapRecord):
    __tablename__ = "cwl_map_sku_records"
    
    group: Mapped[float] = mapped_column(DECIMAL(7, 2))
    prod_type: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    prod_is_represent: Mapped[Optional[bool]] = mapped_column(Boolean, nullable=True)
    rt_is_represent: Mapped[Optional[bool]] = mapped_column(Boolean, nullable=True)
    
    # def __init__(self, **kw) -> None:
    #     super().__init__(**kw)
    #     return



class MapRecord(BaseMapRecord):
    __tablename__ = "cwl_map_records"
    __table_args__ = (
        Index('idx_cwl_map_records_asin', 'asin'),
        Index('idx_cwl_map_records_category', 'category'),
        Index('idx_cwl_map_records_category_brand', 'category', 'brand'),
    )

    category: Mapped[str] = mapped_column(String(100), default="not_update_yet")
    brand: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    title: Mapped[Optional[str]] = mapped_column(String(1000), nullable=True)
    last_month_price: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    last_month_sales: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    last_month_revenue: Mapped[Optional[int]] = mapped_column(BigInteger, nullable=True)
    last_year_price: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    last_year_sales: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    last_year_revenue: Mapped[Optional[int]] = mapped_column(BigInteger, nullable=True)
    last_year_trends: Mapped[Optional[str]] = mapped_column(Text(), nullable=True)
    prod_specs: Mapped[Optional[str]] = mapped_column(Text(), nullable=True)
    rt_specs: Mapped[Optional[str]] = mapped_column(Text(), nullable=True)
    create_month: Mapped[Optional[date]] = mapped_column(Date)

    # def __init__(self, **kw) -> None:
    #     super().__init__(**kw)
    #     return