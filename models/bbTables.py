from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.schema import ForeignKey
from sqlalchemy.types import BigInteger, String, Text
from typing import Optional, Any

import json

from models.base import Record, Task



class ProdTask(Task):
    __tablename__ = "cwl_prod_tasks"
    
    task_src: Mapped[str] = mapped_column(String(50))
    data_src: Mapped[str] = mapped_column(String(50))
    prod_sku: Mapped[str] = mapped_column(String(50))
    url: Mapped[str] = mapped_column(String(1000))
    
    # def __init__(self, **kw: Any):
    #     super().__init__(**kw)
    #     return



class ProdRecord(Record):
    __tablename__ = "cwl_prod_records"
    
    task_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("cwl_prod_tasks.id"))
    task: Mapped["ProdTask"] = relationship()
    prod_sku: Mapped[str] = mapped_column(String(50))
    prod_id: Mapped[str] = mapped_column(String(50))
    type: Mapped[str] = mapped_column(String(50))
    brand: Mapped[str] = mapped_column(String(100))
    title: Mapped[str] = mapped_column(String(1000))
    url: Mapped[str] = mapped_column(String(1000))
    images: Mapped[Optional[str]] = mapped_column(Text(), nullable=True)
    specs: Mapped[Optional[str]] = mapped_column(Text(), nullable=True)
    selected_specs: Mapped[Optional[str]] = mapped_column(Text(), nullable=True)
    
    def __init__(self, **kw: Any):
        super().__init__(**kw)
        self.prod_id = self.prod_sku if self.prod_id == None else self.prod_id

        # images
        images = kw.get("images", None)
        if isinstance(images, list):
            self.images = ",".join(images)
        
        # specs
        specs: dict = kw.get("specs", {})
        match len(specs):
            case 0:
                self.specs = None
            case _:
                self.specs = json.dumps(specs)
        
        # selected_specs
        selected_specs: dict = kw.get("selected_specs", {})
        match len(selected_specs):
            case 0:
                self.selected_specs = None
            case _:
                self.selected_specs = json.dumps(selected_specs)
        
        # brand
        if "brand" in specs.keys():
            self.brand = specs["brand"]
        else:
            self.brand = self.title.split(" - ", 1)[0]
        
        return