from datetime import datetime
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.schema import ForeignKey, Index
from sqlalchemy.types import Boolean, BigInteger, Date, Integer, String, Text
from typing import Any, Optional

import json
import re

from models.base import Task, Record



class BaseAmzTask(Task):
    __abstract__ = True
    
    map_task_id: Mapped[int] = mapped_column(BigInteger)
    asin: Mapped[str] = mapped_column(String(50))
    url: Mapped[str] = mapped_column(String(1000))
    
    # def __init__(self, **kw: Any) -> None:
    #     super().__init__(**kw)
    #     return



class AmzProdTask(BaseAmzTask):
    __tablename__ = "cwl_amz_prod_tasks"
    
    # def __init__(self, **kw: Any) -> None:
    #     super().__init__(**kw)
    #     return



class AmzProdRecord(Record):
    __tablename__ = "cwl_amz_prod_records"
    __table_args__ = (Index("idx_cwl_amz_prod_records_asin", "asin"),)
    
    task_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("cwl_amz_prod_tasks.id"))
    task: Mapped["AmzProdTask"] = relationship()
    asin: Mapped[str] = mapped_column(String(50))
    type: Mapped[str] = mapped_column(String(50))
    brand: Mapped[str] = mapped_column(String(100))
    title: Mapped[str] = mapped_column(String(1000))
    url: Mapped[str] = mapped_column(String(1000))
    images: Mapped[Optional[str]] = mapped_column(Text(), nullable=True)
    specs: Mapped[Optional[str]] = mapped_column(Text(), nullable=True)
    avail_date: Mapped[Optional[datetime]] = mapped_column(Date, nullable=True)
    rating: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    reviews: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    
    def __init__(self, **kw: Any) -> None:
        super().__init__(**kw)
        
        # images
        images = kw.get("images", None)
        if isinstance(images, list):
            self.images = ",".join(images)
        
        # specs
        specs: dict = kw.get("specs", {})
        self.specs = json.dumps(specs)
        
        # avail_date
        date_first_available = specs.get("date first available", None)
        if date_first_available:
            self.avail_date = (datetime
                               .strptime(date_first_available, "%B %d, %Y")
                               .strftime("%Y-%m-%d"))
        
        # rating & reviews
        rating = specs.get("rating", None)
        reviews = specs.get("reviews", None)
        if not rating or not reviews:
            customer_reviews = specs.get("customer reviews", None)
            if customer_reviews:
                rating_pattern = r"([0-5].[0-9]) out of 5 stars"
                rating_str = re.search(rating_pattern, customer_reviews).group(1)
                rating = int(rating_str.replace(".", ""))
                reviews_pattern = r"([0-9,]+) rating"
                reviews_str = re.search(reviews_pattern, customer_reviews).group(1)
                reviews = int(reviews_str.replace(".", "").replace(",", ""))
        self.rating = rating
        self.reviews = reviews
        
        return



class AmzRevTask(BaseAmzTask):
    __tablename__ = "cwl_amz_rev_tasks"
    
    last_review_asin: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    
    # def __init__(self, **kw: Any) -> None:
    #     super().__init__(**kw)
    #     return



class AmzRevRecord(Record):
    __tablename__ = "cwl_amz_rev_records"
    __table_args__ = (Index("idx_cwl_amz_rev_records_asin", "asin"),)
    
    task_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("cwl_amz_rev_tasks.id"))
    task: Mapped["AmzRevTask"] = relationship()
    asin: Mapped[str] = mapped_column(String(50))
    rating: Mapped[int] = mapped_column(Integer)
    review_date: Mapped[datetime] = mapped_column(Date)
    review_asin: Mapped[str] = mapped_column(String(50))
    review_url: Mapped[Optional[str]] = mapped_column(String(1000), nullable=True)
    reviewer_url: Mapped[Optional[str]] = mapped_column(String(1000), nullable=True)
    reviewer_country: Mapped[str] = mapped_column(String(50))
    reviewer_type: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    format_asin: Mapped[str] = mapped_column(String(50))
    format_color: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    short_review: Mapped[str] = mapped_column(String(1000))
    long_review: Mapped[str] = mapped_column(Text)
    images: Mapped[Optional[str]] = mapped_column(String(1000), nullable=True)
    videos: Mapped[Optional[str]] = mapped_column(String(1000), nullable=True)
    helpful_votes: Mapped[int] = mapped_column(Integer, default=0)
    is_english: Mapped[bool] = mapped_column(Boolean, default=True)
    
    def __init__(self, **kw: Any) -> None:
        super().__init__(**kw)
        
        # images
        images = kw.get("images", None)
        if isinstance(images, list):
            self.images = ",".join(images)
        
        # videos
        videos = kw.get("videos", None)
        if isinstance(videos, list):
            self.videos = ",".join(videos)
        
        return



class AmzRevCntRecord(Record):
    __tablename__ = "cwl_amz_rev_cnt_records"
    
    task_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("cwl_amz_rev_tasks.id"))
    task: Mapped["AmzRevTask"] = relationship()
    asin: Mapped[str] = mapped_column(String(50))
    rating_count: Mapped[int] = mapped_column(Integer, default=0)
    rating_5star_count: Mapped[int] = mapped_column(Integer, default=0)
    rating_4star_count: Mapped[int] = mapped_column(Integer, default=0)
    rating_3star_count: Mapped[int] = mapped_column(Integer, default=0)
    rating_2star_count: Mapped[int] = mapped_column(Integer, default=0)
    rating_1star_count: Mapped[int] = mapped_column(Integer, default=0)
    review_count: Mapped[int] = mapped_column(Integer, default=0)
    review_w_5star_count: Mapped[int] = mapped_column(Integer, default=0)
    review_w_4star_count: Mapped[int] = mapped_column(Integer, default=0)
    review_w_3star_count: Mapped[int] = mapped_column(Integer, default=0)
    review_w_2star_count: Mapped[int] = mapped_column(Integer, default=0)
    review_w_1star_count: Mapped[int] = mapped_column(Integer, default=0)
    
    # def __init__(self, **kw: Any) -> None:
    #     super().__init__(**kw)
    #     return