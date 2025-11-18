from dotenv import load_dotenv
from datetime import datetime, timedelta
from sqlalchemy import and_, func, literal, insert, Insert, select, Select, update, Update, case

import copy
import json
import os
import requests

from db_tables import Progress
from db_tables import JSTask, JSRecord, MapTask
from db_config import DatabaseHandler
from time_handler import TimeHandler



class JSRequester:
    def __init__(self) -> None:
        load_dotenv()
        self.default_headers = {
            "Authorization": os.getenv("jungleScout_API_name_key"), 
            "X-API-Type": "junglescout", 
            "Accept": "application/vnd.junglescout.v1+json", 
            "Content-Type": "application/vnd.api+json"
        }
        return

    def request_sales_estimates(
            self, 
            asin: str, 
            start_date: str, 
            end_date: str, 
            marketplace: str = "us"
    ) -> dict:
        api_url = (
            f"https://developer.junglescout.com/api/sales_estimates_query?"
            f"marketplace={marketplace}&asin={asin}&"
            f"start_date={start_date}&end_date={end_date}"
        )
        response = requests.get(url=api_url, headers=self.default_headers)
        data = response.json()
        return data



class JSResponseHandler:
    def __init__(self, response: dict):
        self.raw_response = response
        self.result = self._parse_result_type(response)
        self.data = self._parse_data(response)
        self.notes = self._parse_error_notes(response)
        return
    
    def _parse_result_type(self, response: dict) -> bool:
        if response.get("errors", None):
            return False
        data_list = response["data"][0]["attributes"]["data"]
        if len(data_list) == 0:
            return False
        return True

    def _parse_data(self, response: dict) -> list[JSRecord]:
        if not self._parse_result_type(response):
            return []
        records = []
        asin = response["data"][0]["attributes"]["asin"]
        data_list: list[dict] = response["data"][0]["attributes"]["data"]
        for data in data_list:
            p = data.get("last_known_price", None)
            records.append(JSRecord(
                asin=asin, 
                date=data.get("date", None), 
                price=float(p)*100 if p else None, 
                sales=float(data.get("estimated_units_sold", 0))
            ))
        return records

    def _parse_error_notes(self, response: dict) -> None | dict:
        if self._parse_result_type(response):
            return None
        if response.get("errors", None):
            notes = {
                "label": response["errors"][0]["title"], 
                "content": response["errors"][0]["detail"]
            }
        else:
            notes = {
                "label": "EMPTY_DATA", 
                "content": ("The request was successful with data response, "
                            "but there was no useful data in the response.")
            }
        return notes



class SQLStatements:
    def __init__(self):
        pass

    def query_new_tasks_with_null_dates(self) -> Select:
        query_stmt = (
            select(JSTask)
            .where(and_(
                JSTask.create_time>=TimeHandler.start_date(), 
                JSTask.progress==Progress.new, 
                JSTask.start_date==None, 
                JSTask.end_date==None
            ))
        )
        return query_stmt
    
    def update_and_insert_new_tasks_with_dates(self) -> tuple[Insert, Update]:
        tasks_w_null_dates_cte = (self.query_new_tasks_with_null_dates()
                                     .cte("tasks_with_null_date"))
        last_date_base = TimeHandler.recent_month(13)[1]
        records_w_last_date_cte = (
            select(
                JSRecord.asin, 
                # func.max(JSRecord.date).label("last_date")
                case(
                    (func.max(JSRecord.date)<last_date_base, last_date_base),
                    else_=func.max(JSRecord.date)
                ).label("last_date")
            )
            .group_by(JSRecord.asin)
        ).cte("records_with_last_date")
        tasks_in_records_w_dates_cte = (
            select(
                tasks_w_null_dates_cte.c.id, 
                tasks_w_null_dates_cte.c.asin, 
                (records_w_last_date_cte.c.last_date + timedelta(days=1)).label("start_date"), 
                (literal(TimeHandler.recent_month(1)[1])
                 .label("end_date")), 
            )
            .join(
                records_w_last_date_cte, 
                records_w_last_date_cte.c.asin==tasks_w_null_dates_cte.c.asin
            )
        ).cte("tasks_in_records_with_dates")
        new_tasks_not_in_records_cte = (
            select(tasks_w_null_dates_cte.c.asin)
            .join(
                records_w_last_date_cte, 
                records_w_last_date_cte.c.asin==tasks_w_null_dates_cte.c.asin, 
                isouter=True
            )
            .where(records_w_last_date_cte.c.asin==None)
        ).cte("new_tasks_not_in_records")
        new_tasks_w_last_1_year_dates_cte = (
            select(
                tasks_w_null_dates_cte.c.id, 
                new_tasks_not_in_records_cte.c.asin, 
                (literal(TimeHandler.recent_month(12)[0])
                 .label("start_date")), 
                (literal(TimeHandler.recent_month(1)[1])
                 .label("end_date")), 
            )
            .join(
                tasks_w_null_dates_cte, 
                tasks_w_null_dates_cte.c.asin==new_tasks_not_in_records_cte.c.asin
            )
        ).cte("new_tasks_with_last_1_year_dates")
        update_tasks_cte = (
            select(tasks_in_records_w_dates_cte)
            .union(select(new_tasks_w_last_1_year_dates_cte))
        ).cte("update_tasks")
        update_stmt = (
            update(JSTask).where(JSTask.id==update_tasks_cte.c.id)
            .values(
                update_time=datetime.now(), 
                start_date=update_tasks_cte.c.start_date, 
                end_date=update_tasks_cte.c.end_date
            )
        )
        
        new_tasks_w_last_2_year_dates_cte = (
            select(
                literal(datetime.now()).label("create_time"), 
                tasks_w_null_dates_cte.c.category, 
                tasks_w_null_dates_cte.c.progress, 
                tasks_w_null_dates_cte.c.map_task_id, 
                new_tasks_not_in_records_cte.c.asin, 
                (literal(TimeHandler.recent_month(23)[0])
                 .label("start_date")), 
                (literal(TimeHandler.recent_month(13)[1])
                 .label("end_date")), 
            )
            .join(
                tasks_w_null_dates_cte, 
                tasks_w_null_dates_cte.c.asin==new_tasks_not_in_records_cte.c.asin
            )
        ).cte("new_tasks_with_last_2_year_dates")
        insert_stmt = (
            insert(JSTask).from_select(
                names=[
                    JSTask.create_time, 
                    JSTask.category, 
                    JSTask.progress, 
                    JSTask.map_task_id, 
                    JSTask.asin, 
                    JSTask.start_date, 
                    JSTask.end_date
                ], 
                select=select(new_tasks_w_last_2_year_dates_cte)
            )
        )

        return (insert_stmt, update_stmt) # return insert statement before update statement
    
    def query_js_tasks(self) -> Select:
        query_stmt = (
            select(JSTask)
            .where(and_(
                JSTask.create_time>=TimeHandler.start_date(), 
                JSTask.progress==Progress.new, 
                JSTask.start_date!=None, 
                JSTask.end_date!=None
            ))
        )
        return query_stmt
    
    def update_js_task(
            self, 
            task_id: str, 
            progress: Progress, 
            notes: dict | None
    ) -> Update:
        update_stmt = (
            update(JSTask)
            .where(JSTask.id==task_id)
            .values(
                update_time=datetime.now(), 
                progress=progress, 
                notes=json.dumps(notes)
            )
        )
        return update_stmt



class JSHandler:
    def __init__(self) -> None:
        self.db_handler = DatabaseHandler()
        self.sql_stmts = SQLStatements()
        return
    
    def check_if_exist_new_tasks_with_null_dates(self) -> bool:
        query_stmt = self.sql_stmts.query_new_tasks_with_null_dates()
        asins = self.db_handler.query_records(query_stmt)
        return True if len(asins) > 0 else False
    
    def update_dates_of_new_tasks(self) -> None:
        for stmt in self.sql_stmts.update_and_insert_new_tasks_with_dates():
            self.db_handler.update_records(stmt)
        return

    def query_js_tasks(self) -> list[JSTask]:
        query_stmt = self.sql_stmts.query_js_tasks()
        tasks = self.db_handler.query_records(query_stmt)
        print((f"[{TimeHandler.current_time()}] Found {len(tasks)} new tasks "
               f"for crawling JungleScout estimated price and sales data"))
        return tasks

    def insert_js_records(self, data: list[JSRecord]) -> None:
        asin = copy.deepcopy(data[0].asin)
        self.db_handler.insert_records(data)
        print((f"[{TimeHandler.current_time()}] Inserted {len(data)} records "
               f"of asin={asin}"))
        return
    
    def update_js_task(self, task: JSTask, response: JSResponseHandler) -> None:
        progress = Progress.done if response.result else Progress.skipped
        update_stmt = self.sql_stmts.update_js_task(
            task.id, progress, response.notes
        )
        self.db_handler.update_records(update_stmt)
        if response.result:
            print((f"[{TimeHandler.current_time()}] Updated a {progress} "
                   f"JungleScout task of asin={task.asin}"))
        else:
            print((f"[{TimeHandler.current_time()}] Updated a {progress} "
                   f"JungleScout task of asin={task.asin}, notes="
                   f"{response.notes}"))
        return
    


class MapHandler:
    def __init__(self) -> None:
        self.db_handler = DatabaseHandler()
        return
    
    def update_js_info_in_map_tasks(self) -> None:
        js_cnt_subq = (
            select(
                JSRecord.asin, 
                func.count(JSRecord.asin).label("count")
            )
            .group_by(JSRecord.asin)
            .subquery()
        )
        query_stmt = (
            select(
                MapTask.id, 
                js_cnt_subq.c.count
            )
            .join(js_cnt_subq, and_(
                js_cnt_subq.c.asin==MapTask.asin, 
                MapTask.create_time>=TimeHandler.start_date(), 
                MapTask.asin!=None
            ))
        )
        records = self.db_handler.query_records(query_stmt, True)
        update_data = [{"id": id, "js_count": count} for id, count in records]
        self.db_handler.update_records(update(MapTask), update_data)
        return