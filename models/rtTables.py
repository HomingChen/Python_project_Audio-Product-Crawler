from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.schema import ForeignKey
from sqlalchemy.types import BigInteger, Boolean, Integer, String, Text
from typing import Any, Optional

import copy
import json
import re

from models.base import Record, Task

from app.siteRTCrawler.schema import Progress as RTProgress



class TblToolTask(Task):
    __tablename__ = "cwl_tbltool_tasks"
    
    bench_ids: Mapped[str] = mapped_column(String(50))
    rating_orig_ids: Mapped[str] = mapped_column(Text())
    unscraped_rating_orig_ids: Mapped[Optional[str]] = mapped_column(Text(), nullable=True)
    test_orig_ids: Mapped[str] = mapped_column(Text())
    unscraped_test_orig_ids: Mapped[Optional[str]] = mapped_column(Text(), nullable=True)
    
    def __init__(self, **kw: Any):
        super().__init__(**kw)
        
        # bench_ids
        bench_ids = kw.get("bench_ids")
        if isinstance(bench_ids, str):
            self.bench_ids = bench_ids
        else:
            self.bench_ids = ",".join(bench_ids)
        
        # rating_orig_ids
        rating_orig_ids = kw.get("rating_orig_ids")
        if isinstance(rating_orig_ids, str):
            self.rating_orig_ids = rating_orig_ids
        else:
            self.rating_orig_ids = ",".join(rating_orig_ids)
        
        # unscraped_rating_orig_ids
        unscraped_rating_orig_ids = kw.get("unscraped_rating_orig_ids", 
                                           self.rating_orig_ids)
        match unscraped_rating_orig_ids:
            case str():
                self.unscraped_rating_orig_ids = unscraped_rating_orig_ids
            case None:
                self.unscraped_rating_orig_ids = None
            case list():
                self.unscraped_rating_orig_ids = (",".join(unscraped_rating_orig_ids))
        
        # test_orig_ids
        test_orig_ids = kw.get("test_orig_ids")
        if isinstance(test_orig_ids, str):
            self.test_orig_ids = test_orig_ids
        else:
            self.test_orig_ids = ",".join(test_orig_ids)
        
        # unscraped_test_orig_ids
        unscraped_test_orig_ids = kw.get("unscraped_test_orig_ids", self.test_orig_ids)
        match unscraped_test_orig_ids:
            case str():
                self.unscraped_test_orig_ids = unscraped_test_orig_ids
            case None | []:
                self.unscraped_test_orig_ids = None
            case list():
                self.unscraped_test_orig_ids = ",".join(unscraped_test_orig_ids)
        
        return
    
    def New_extra_an_unscraped_orig_id(self, progress: str) -> str | None:
        match progress:
            case RTProgress.CRAWL_TBLTOOL_RATING_COLUMN.display_name:
                unscraped_orig_ids = self.unscraped_rating_orig_ids.replace(" ", "").split(",")
                id = unscraped_orig_ids.pop(0)
            case RTProgress.CRAWL_TBLTOOL_TEST_COLUMN.display_name:
                unscraped_orig_ids = self.unscraped_test_orig_ids.replace(" ", "").split(",")
                id = unscraped_orig_ids.pop(0)
            case _:
                id = None
        return id
    
    def New_update_uncrawled_orig_ids(self, item: str, crawled_orig_id: str = None) -> bool:
        # define sub method: remove the scraped orignal id from unscraped_ids
        def remove_crawled_orig_id(orig_ids: str) -> str:
            return re.sub(
                pattern=fr"(^{crawled_orig_id},)|({crawled_orig_id}$)", 
                repl="", 
                string=orig_ids, 
                count=1
            )
        
        # main method:
        if item not in [
            RTProgress.CRAWL_TBLTOOL_RATING_COLUMN.display_name, 
            RTProgress.CRAWL_TBLTOOL_TEST_COLUMN.display_name, 
        ]:
            return False
        else:
            match item:
                case RTProgress.CRAWL_TBLTOOL_RATING_COLUMN.display_name:
                    self.unscraped_rating_orig_ids = remove_crawled_orig_id(self.unscraped_rating_orig_ids)
                    if self.unscraped_rating_orig_ids == "":
                        self.unscraped_rating_orig_ids = None
                        return True
                    else:
                        return False
                case RTProgress.CRAWL_TBLTOOL_TEST_COLUMN.display_name:
                    self.unscraped_test_orig_ids = remove_crawled_orig_id(self.unscraped_test_orig_ids)
                    if self.unscraped_test_orig_ids == "":
                        self.unscraped_test_orig_ids = None
                        return True
                    else:
                        return False



class TblToolRecord(Record):
    __tablename__ = "cwl_tbltool_records"
    
    task_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("cwl_tbltool_tasks.id"))
    task: Mapped["TblToolTask"] = relationship()
    item: Mapped[str] = mapped_column(String(50))
    orig_id: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    content: Mapped[str] = mapped_column(Text)
    page: Mapped[int] = mapped_column(Integer)
    
    def __init__(self, **kw: Any):
        super().__init__(**kw)
        self.page = kw.get("page", 1)
        
        # content
        content = kw.get("content")
        if isinstance(content, str):
            self.content = content
        else:
            self.content = json.dumps(content)
        
        return
    
    def split(self, chunk_size: int = 100) -> list:
        new_list = []
        content = json.loads(copy.deepcopy(self.content))
        page = 1
        while len(content) > 0:
            chunk, content = content[:chunk_size], content[chunk_size:]
            new_table_tool = TblToolRecord(
                id=self.id, 
                task_id=self.task_id, 
                item=self.item, 
                content=chunk, 
                orig_id=self.orig_id, 
                page=page
            )
            new_list.append(new_table_tool)
            page += 1
        return new_list



class RTSpecColRecord(Record):
    __tablename__ = "cwl_rt_spec_col_records"
    
    task_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("cwl_tbltool_tasks.id"))
    task: Mapped["TblToolTask"] = relationship()
    orig_id: Mapped[str] = mapped_column(String(50))
    parent_orig_id: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    kind: Mapped[str] = mapped_column(String(100))
    category_name: Mapped[str] = mapped_column(String(100))
    group_name: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    column_name: Mapped[str] = mapped_column(String(100))
    order: Mapped[Optional[str]] = mapped_column(Integer, nullable=True)
    is_selected: Mapped[bool] = mapped_column(Boolean, default=False)
    
    # def __init__(self, **kw):
    #     super().__init__(**kw)
    #     return



class RTRecord(Record):
    __tablename__ = "cwl_rt_prod_records"
    
    task_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("cwl_tbltool_tasks.id"))
    task: Mapped["TblToolTask"] = relationship()
    rt_category: Mapped[str] = mapped_column(String(100))
    bb_category: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    rt_id: Mapped[str] = mapped_column(String(50))
    reviewed_sku: Mapped[str] = mapped_column(String(50))
    variant_skus: Mapped[Optional[str]] = mapped_column(Text(), nullable=True)
    brand: Mapped[str] = mapped_column(String(100))
    model: Mapped[str] = mapped_column(String(1000))
    url: Mapped[str] = mapped_column(String(1000))
    image: Mapped[Optional[str]] = mapped_column(String(1000), nullable=True)
    selected_specs: Mapped[Optional[str]] = mapped_column(Text(), nullable=True)
    
    def __init__(self, **kw):
        super().__init__(**kw)

        # variant_skus
        variant_skus = kw.get("variant_skus", None)
        match variant_skus:
            case None:
                self.variant_skus = None
            case _:
                self.variant_skus = json.dumps(variant_skus)
        return