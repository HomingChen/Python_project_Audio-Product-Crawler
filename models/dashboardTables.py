from datetime import date
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.schema import ForeignKey, Index
from sqlalchemy.types import BigInteger, Date, Integer, String
from typing import Optional

from models.base import Base, Record, Task



class TempASINS(Base):
    __tablename__ = "temp_asins"

    asin: Mapped[str] = mapped_column(String(50), primary_key=True)

    # def __init__(self, **kw: Any):
    #     super().__init__(**kw)
    #     self.asin = kw.get("asin", None)



class DashboardTask(Task):
    __tablename__ = "dsb_tasks"

    cur_m_start_date: Mapped[date] = mapped_column(Date)
    cur_y_start_date: Mapped[date] = mapped_column(Date)
    cur_m_end_date: Mapped[date] = mapped_column(Date)
    cur_y_end_date: Mapped[date] = mapped_column(Date)
    
    # def __init__(self, **kw) -> None:
    #     super().__init__(**kw)
    #     return



class MonthlyTrends(Record):
    __tablename__ = "dsb_monthly_trends"
    __table_args__ = (Index('idx_dsb_monthly_trends_category', 'category'),)

    task_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("dsb_tasks.id"))
    task: Mapped["DashboardTask"] = relationship()
    month: Mapped[date] = mapped_column(Date)
    category: Mapped[str] = mapped_column(String(100))
    ttl_sal: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    ttl_rev: Mapped[Optional[int]] = mapped_column(BigInteger, nullable=True)
    avg_pri: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    create_month: Mapped[date] = mapped_column(Date)



class RevenueShares(Record):
    __tablename__ = "dsb_revenue_shares"
    __table_args__ = (Index('idx_dsb_revenue_shares_composite', 'create_month', 'category', 'time_based'),)

    task_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("dsb_tasks.id"))
    task: Mapped["DashboardTask"] = relationship()
    month: Mapped[date] = mapped_column(Date)
    category: Mapped[str] = mapped_column(String(100))
    brand: Mapped[str] = mapped_column(String(100))
    time_based: Mapped[str] = mapped_column(String(50))       # current month / current year
    ttl_rev: Mapped[Optional[int]] = mapped_column(BigInteger, nullable=True)
    rev_shares: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    rank: Mapped[Optional[int]] = mapped_column(Integer, nullable=True) # 1~6
    create_month: Mapped[date] = mapped_column(Date)



# class TempPriceRange(Base):
#     __tablename__ = "temp_price_range"

#     id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
#     category: Mapped[str] = mapped_column(String(100))
#     price_group: Mapped[int] = mapped_column(Integer)
#     price_range: Mapped[str] = mapped_column(String(100))
#     lower_bound: Mapped[int] = mapped_column(Integer)
#     upper_bound: Mapped[int] = mapped_column(Integer)



class RevOfPriRange(Record):
    __tablename__ = "dsb_revenue_of_price_range"
    __table_args__ = (Index('idx_dsb_revenue_of_price_range_composite', 'time_based', 'category', 'create_month'),)

    task_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("dsb_tasks.id"))
    task: Mapped["DashboardTask"] = relationship()
    month: Mapped[date] = mapped_column(Date)
    category: Mapped[str] = mapped_column(String(100))
    time_based: Mapped[str] = mapped_column(String(50))    # current month / current year
    level: Mapped[str] = mapped_column(String(50))         # brand / model
    asin: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)    # only for model level
    brand: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)  # for model / brand level
    title: Mapped[Optional[str]] = mapped_column(String(1000), nullable=True) # only for model level
    url: Mapped[Optional[str]] = mapped_column(String(1000), nullable=True)   # only for model level
    prod_cnt: Mapped[int] = mapped_column(Integer)
    price_group: Mapped[int] = mapped_column(Integer)
    price_range: Mapped[str] = mapped_column(String(100))
    avg_pri: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    variance: Mapped[Optional[int]] = mapped_column(BigInteger, nullable=True)
    std: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    cv: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    ttl_rev: Mapped[Optional[int]] = mapped_column(BigInteger, nullable=True)
    ttl_rev_pct: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    rank: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    create_month: Mapped[date] = mapped_column(Date)



class Top10(Record):
    __tablename__ = "dsb_top_10"
    __table_args__ = (Index('idx_dsb_top_10_composite', 'create_month', 'category'),)

    task_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("dsb_tasks.id"))
    task: Mapped["DashboardTask"] = relationship()
    month: Mapped[date] = mapped_column(Date)
    category: Mapped[str] = mapped_column(String(100))
    type: Mapped[str] = mapped_column(String(50))             # bestseller / new product
    rank: Mapped[Optional[int]] = mapped_column(Integer, nullable=True) # 1~10
    brand: Mapped[str] = mapped_column(String(100))
    title: Mapped[str] = mapped_column(String(1000))
    amz_url: Mapped[str] = mapped_column(String(1000))
    avail_date: Mapped[date] = mapped_column(Date)
    avg_pri: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    ttl_sal: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    ttl_rev: Mapped[Optional[int]] = mapped_column(BigInteger, nullable=True)
    create_month: Mapped[date] = mapped_column(Date)