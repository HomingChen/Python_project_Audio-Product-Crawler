from enum import Enum
from sqlalchemy.sql import Select, select, Update, update, and_, or_, func

from app.config.schema import Note, ProgressData
from app.config.timeHandler import TimeHandler
from models.amzTables import AmzProdTask, AmzProdRecord, AmzRevTask, AmzRevCntRecord, AmzRevRecord
from models.mapTables import MapTask



class Progress(Enum):
    SKIPPED = ProgressData(
        display_name="skipped", 
        next_progress=None, 
        order=0
    )
    NEW = ProgressData(
        display_name="new", 
        next_progress="done", 
        order=1
    )
    DONE = ProgressData(
        display_name="done", 
        next_progress=None, 
        order=2
    )

    def __init__(self, progress: ProgressData) -> None:
        self.display_name = progress.display_name
        self.next_progress = progress.next_progress
        self.order = progress.order
        return



class SQLStatement:
    @staticmethod
    def query_asins_fm_map_tasks() -> Select:
        query_asins_with_row_number_cte = (
            select(
                MapTask.id, 
                MapTask.category, 
                MapTask.asin, 
                MapTask.amz_url, 
                func.row_number().over(
                    partition_by=MapTask.asin, 
                    order_by=MapTask.id
                ).label("rn")
            )
            .where(and_(
                MapTask.create_time>=TimeHandler.start_date(), 
                MapTask.asin!="not_found", 
                MapTask.is_active==True
            ))
        ).cte("asins_with_rn")
        query_stmt = (
            select(
                query_asins_with_row_number_cte.c.id, 
                query_asins_with_row_number_cte.c.category, 
                query_asins_with_row_number_cte.c.asin, 
                query_asins_with_row_number_cte.c.amz_url
            )
            .where(query_asins_with_row_number_cte.c.rn==1)
        )
        return query_stmt
    
    @staticmethod
    def query_prod_tasks(progress: Progress = None) -> Select:
        query_stmt = (select(AmzProdTask).where(AmzProdTask.create_time>=TimeHandler.start_date()))
        if progress:
            query_stmt = query_stmt.where(AmzProdTask.progress==progress.display_name)
        return query_stmt
    
    @staticmethod
    def update_prod_task() -> Update:
        update_stmt = update(AmzProdTask)
        return update_stmt



class NotesHandler:
    @staticmethod
    def skipped_for_page_not_found() -> Note:
        return Note("skipped_reason", "product page is not found")
    
    @staticmethod
    def skipped_for_been_redirected(asin: str) -> Note:
        return Note("skipped_reason", f"product page was forced to redirect to ASIN={asin}")
    
    @staticmethod
    def effective_spec_selectors(selector_types: list[str]) -> Note:
        return Note("effective_spec_selectors", ",".join(selector_types))