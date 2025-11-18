from datetime import datetime
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column
from sqlalchemy.types import BigInteger, DateTime, String, Text
from typing import Any, Optional

import json



class Base(DeclarativeBase):
    pass



class Task(Base):
    __abstract__ = True
    
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True, sort_order=-6)
    create_time: Mapped[datetime] = mapped_column(DateTime, sort_order=-5)
    update_time: Mapped[datetime] = mapped_column(DateTime, nullable=True, sort_order=-4)
    category: Mapped[str] = mapped_column(String(100), sort_order=-3)
    progress: Mapped[str] = mapped_column(String(50), sort_order=-2)
    notes: Mapped[Optional[str]] = mapped_column(Text(), nullable=True, sort_order=-1)
    
    def __init__(self, **kw: Any):
        super().__init__(**kw)
        self.create_time = kw.get("create_time", datetime.now())
        self.progress = kw.get("progress", "new")

        # notes
        notes = kw.get("notes", None)
        match notes:
            case None:
                self.notes = None
            case _:
                self.notes = json.dumps(notes)
        
        return
    


class Record(Base):
    __abstract__ = True
    
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True, sort_order=-2)
    create_time: Mapped[datetime] = mapped_column(DateTime, sort_order=-1)
    
    def __init__(self, **kw: Any):
        super().__init__(**kw)
        self.create_time = kw.get("create_time", datetime.now())
        return