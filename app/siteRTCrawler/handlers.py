import json
import re
import requests

from datetime import datetime
from selenium.webdriver import Chrome
from sqlalchemy.sql import select, Select, update, Update, and_

from app.config.databaseManager import DatabaseManager
from app.config.schema import DataSource
from app.config.timeHandler import TimeHandler
from app.siteBBCrawler.schema import New_Category as BBCategory
from app.siteRTCrawler.schema import Category, Progress, DOMAIN_NAME, TblToolColumns, Product, Deals
from app.mapManager.schema import New_Progress as MapProgress

from models.rtTables import TblToolTask, TblToolRecord, RTSpecColRecord, RTRecord
from models.mapTables import MapTask


class RTINGSRequester:
    def __init__(self) -> None:
        self._default_headers = {
            "Host": DOMAIN_NAME,
            "Origin": f"https://{DOMAIN_NAME}",
            "Referer": f"https://{DOMAIN_NAME}",
            "Sec-Fetch-Dest": "empty",
            "Sec-Fetch-Mode": "cors",
            "Sec-Fetch-Site": "same-origin",
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36 Edg/124.0.0.0",
            "sec-ch-ua": '"Chromium";v="124", "Microsoft Edge";v="124", "Not-A.Brand";v="99"',
            "sec-ch-ua-mobile": "?0",
            "sec-ch-ua-platform": "Windows"
        }
        return

    def _request(self, progress: str, category: str = None,
                 bench_ids: list[str] = None, orig_id: str = None,
                 rt_id: str = None, rt_url: str = None) -> dict:
        # requests arguments
        headers = self._default_headers
        # when item = Progress.CRAWL_MAP_TASKS.display_name
        headers["Referer"] = rt_url if rt_url else f"https://{DOMAIN_NAME}/{category}"
        (url, body) = (self._set_args(progress=progress, category=category,
                                      bench_ids=bench_ids, orig_id=orig_id,
                                      rt_id=rt_id))
        # request & return
        response = requests.post(url=url, json=body, headers=headers)
        data = response.json()
        match progress:
            case Progress.NEW.display_name:
                return data["data"]["silo"]
            case Progress.CRAWL_MAP_TASKS.display_name:
                return data["data"]["batch_prices"][1]
            case _:
                return data["data"]

    def _set_args(self, progress: str, category: str = None,
                  bench_ids: list[str] = None, orig_id: str = None,
                  rt_id: str = None) -> tuple[str, dict]:
        match progress:
            case Progress.NEW.display_name:
                url = f"https://{DOMAIN_NAME}/api/v2/safe/table_tool__column_options"
                body = {
                    "variables": {
                        "silo_url_part": category,
                        "named_version": "public"
                    }
                }
            case Progress.CRAWL_TBLTOOL_PRODUCT_COLUMN.display_name:
                url = f"https://{DOMAIN_NAME}/api/v2/safe/table_tool__products_list"
                body = {
                    "variables": {
                        "test_bench_ids": bench_ids,
                        "named_version": "public",
                        "is_admin": False
                    }
                }
            case Progress.CRAWL_TBLTOOL_RATING_COLUMN.display_name:
                url = f"https://{DOMAIN_NAME}/api/v2/safe/table_tool__ratings"
                body = {
                    "variables": {
                        "original_ids": orig_id,
                        "test_bench_ids": bench_ids,
                        "named_version": "public",
                        "performance_usage": True
                    }
                }
            case Progress.CRAWL_TBLTOOL_TEST_COLUMN.display_name:
                url = f"https://{DOMAIN_NAME}/api/v2/safe/table_tool__test_results"
                body = {
                    "variables": {
                        "original_ids": orig_id,
                        "test_bench_ids": bench_ids,
                        "named_version": "public",
                        "is_admin": False
                    }
                }
            case Progress.CRAWL_TBLTOOL_PRICE_COLUMN.display_name:
                url = f"https://{DOMAIN_NAME}/api/v2/safe/table_tool__prices"
                match category:
                    case Category.SOUNDBAR.display_name:
                        page_id = "3909"
                    case Category.SPEAKER.display_name:
                        page_id = "5133"
                    case Category.HEADPHONES.display_name:
                        page_id = "3442"
                body = {
                    "variables": {
                        "country_id": "8",
                        "store_id": None,
                        "page_id": page_id,
                        "test_bench_ids": bench_ids
                    }
                }
            case Progress.CRAWL_MAP_TASKS.display_name:
                url = f"https://{DOMAIN_NAME}/api/v2/safe/price_box__batch_prices"
                body = {
                    "variables": {
                        "attributes": [
                            {
                                "country_id": None,
                                "product_id": rt_id,
                                "sku_id": None,
                                "store_id": None
                            },
                            {
                                "country_id": "2",
                                "product_id": rt_id,
                                "group": "product_table"
                            }
                        ],
                        "page_id": None
                    }
                }
        return (url, body)

    def create_tbltool_task(self, category: str) -> tuple[TblToolRecord, TblToolColumns]:
        response = self._request(
            progress=Progress.NEW.display_name, category=category)
        columns = TblToolColumns(req_response=response)
        task = TblToolTask(
            progress=Progress.NEW.display_name,
            category=category,
            bench_ids=columns.test_bench_ids,
            rating_orig_ids=columns.rating_orig_ids,
            test_orig_ids=columns.test_orig_ids
        )
        return (task, columns)

    def crawl_tbltool_task(self, task: TblToolTask) -> tuple[TblToolRecord, str | None]:
        bench_ids = task.bench_ids.replace(" ", "").split(",")
        orig_id = task.New_extra_an_unscraped_orig_id(task.progress)
        response = self._request(
            progress=task.progress,
            category=task.category,
            bench_ids=bench_ids,
            orig_id=orig_id,
        )
        print(f"[{datetime.now().strftime('%m/%d %H:%M')}] Requested an item={task.progress}, orig_id={orig_id}")
        record = TblToolRecord(task_id=task.id, item=task.progress,
                               orig_id=orig_id, content=list(response.values())[0])
        return (record, orig_id)

    def crawl_map_task(
            self,
            task: tuple[str, str],
            pending_update: dict,
            bb_crawler: Chrome
    ) -> list[dict]:
        # task
        (rt_id, rt_url) = task
        # deals
        response = self._request(
            progress=Progress.CRAWL_MAP_TASKS.display_name,
            rt_id=rt_id,
            rt_url=rt_url
        )
        deals = Deals(rt_id=rt_id, req_response=response)
        # crawl amazon(asin, url) & bestbuy(sku, url)
        update_data = []
        for deal in deals.deals:
            asin = self._parse_amazon_asin(deal)
            (bb_sku, bb_url) = self._crawl_bestbuy_page(deal, bb_crawler)
            bb_id = "to_be_updated" if bb_sku != "not_found" else "not_found"
            if pending_update.get(deal.rt_id, None) and pending_update[deal.rt_id].get(deal.rt_sku, None):
                id = pending_update[deal.rt_id][deal.rt_sku]
                data = {
                    "id": id,
                    "update_time": datetime.now(),
                    "progress": Progress.CRAWL_MAP_TASKS.display_name,
                    "asin": asin,
                    "amz_url": deal.amz_url,
                    "prod_sku": bb_sku,
                    "prod_id": bb_id,
                    "prod_url": bb_url,
                }
                update_data.append(data)
            else:
                continue
        return update_data

    def _parse_amazon_asin(self, deal: Deals.Deal) -> str:
        pattern = r"\/product\/([0-9A-Z]+)\?"
        regex = re.search(pattern, deal.amz_url)
        asin = regex.group(1) if regex else "not_found"
        return asin

    def _crawl_bestbuy_page(
            self,
            deal: Deals.Deal,
            driver: Chrome
    ) -> tuple[str, str]:
        driver.get(deal.bb_url)
        bb_url = driver.current_url
        patterns = [
            r"\/product\/.*\/([A-Z0-9]*)",
            r"\/site\/.*\/([0-9]*)\.p\?skuId=",
        ]
        for pattern in patterns:
            is_found = re.search(pattern, bb_url)
            if is_found:
                break
            else:
                continue
        bb_sku = is_found.group(1) if is_found else "not_found"
        return (bb_sku, bb_url)


class SQLStatement:
    @staticmethod
    def query_tbltool_tasks(
            category: Category = None,
            progresses: Progress | list[Progress] = None
    ) -> Select:
        query_stmt = (select(TblToolTask)
                      .where(TblToolTask.create_time >= TimeHandler.start_date()))
        if category:
            query_stmt = query_stmt.where(
                TblToolTask.category == category.display_name)
        if progresses:
            if isinstance(progresses, list):
                progresses_list = [
                    progress.display_name for progress in progresses]
            else:
                progresses_list = [progresses.display_name]
            query_stmt = query_stmt.where(
                TblToolTask.progress.in_(progresses_list))
        return query_stmt

    @staticmethod
    def update_task(task: TblToolTask) -> Update:
        update_stmt = (
            update(TblToolTask)
            .where(TblToolTask.id == task.id)
            .values(
                update_time=datetime.now(),
                progress=task.progress,
                notes=task.notes,
                unscraped_rating_orig_ids=task.unscraped_rating_orig_ids,
                unscraped_test_orig_ids=task.unscraped_test_orig_ids,
            )
        )
        return update_stmt

    @staticmethod
    def query_tbltool_spec_columns(
            task_id: int, orig_ids: str | list[str] = None
    ) -> Select:
        if isinstance(orig_ids, str):
            where_clause = and_(
                TblToolRecord.task_id == task_id,
                TblToolRecord.orig_id == orig_ids
            )
        elif isinstance(orig_ids, list):
            where_clause = and_(
                TblToolRecord.task_id == task_id,
                TblToolRecord.orig_id.in_(orig_ids)
            )
        else:
            where_clause = and_(
                TblToolRecord.task_id == task_id,
                TblToolRecord.item == Progress.NEW.display_name
            )
        query_stmt = select(TblToolRecord.content).where(where_clause)
        return query_stmt

    @staticmethod
    def query_tbltool_prod_list(task_id: int) -> Select:
        query_stmt = (
            select(TblToolRecord.content)
            .where(
                and_(
                    TblToolRecord.task_id == task_id,
                    TblToolRecord.item == Progress.CRAWL_TBLTOOL_PRODUCT_COLUMN.display_name
                )
            )
        )
        return query_stmt

    @staticmethod
    def _create_update_stmt_for_update_bb_category(
        task_id: int, bb_category: str, rt_ids: str | list[str] = None
    ) -> Update:
        if isinstance(rt_ids, str):
            where_clause = and_(
                RTRecord.task_id == task_id, RTRecord.rt_id == rt_ids
            )
        elif isinstance(rt_ids, list):
            where_clause = and_(
                RTRecord.task_id == task_id, RTRecord.rt_id.in_(rt_ids)
            )
        else:
            where_clause = RTRecord.task_id == task_id
        update_stmt = (update(RTRecord).where(where_clause)
                       .values(bb_category=bb_category))
        return update_stmt

    @staticmethod
    def update_headphones_category_in_prod_record(
        task_id: int, specs: list[dict]
    ) -> list[Update]:
        all_headphones, oeoe_headphones = [], []
        for spec in specs:
            if spec["value"] in ["On-ear", "Over-ear"]:
                oeoe_headphones.append(spec["product_id"])
            else:
                all_headphones.append(spec["product_id"])
        update_stmts = [
            SQLStatement._create_update_stmt_for_update_bb_category(
                task_id=task_id,
                bb_category=BBCategory.ALL_HEADPHONES.display_name,
                rt_ids=all_headphones
            ),
            SQLStatement._create_update_stmt_for_update_bb_category(
                task_id=task_id,
                bb_category=BBCategory.OEOE_HEADPHONES.display_name,
                rt_ids=oeoe_headphones
            )
        ]
        return update_stmts

    @staticmethod
    def update_soundbars_category_in_prod_record(task_id: int) -> list[Update]:
        update_stmts = [
            SQLStatement._create_update_stmt_for_update_bb_category(
                task_id=task_id,
                bb_category=BBCategory.SOUND_BARS.display_name
            )
        ]
        return update_stmts

    @staticmethod
    def update_speakers_category_in_prod_record(
        task_id: int, specs: list[dict]
    ) -> list[Update]:
        speakers = {}
        for spec in specs:
            if spec["value"] != "Yes" and speakers.get(spec["product_id"]) == None:
                speakers[spec["product_id"]] = 0
            elif spec["value"] == "Yes" and speakers.get(spec["product_id"]) == None:
                speakers[spec["product_id"]] = 1
            elif spec["value"] == "Yes" and speakers.get(spec["product_id"]) != None:
                speakers[spec["product_id"]] += 1
            else:
                continue
        update_stmts = [
            SQLStatement._create_update_stmt_for_update_bb_category(
                task_id=task_id,
                bb_category=BBCategory.BW_SPEAKERS.display_name,
                rt_ids=[key for key, value in speakers.items() if value >= 1]
            ),
            SQLStatement._create_update_stmt_for_update_bb_category(
                task_id=task_id,
                bb_category="All Speakers",
                rt_ids=[key for key, value in speakers.items() if value == 0]
            )
        ]
        return update_stmts

    @staticmethod
    def query_ids_in_prod_record(task_id: int) -> Select:
        query_stmt = select(RTRecord.id, RTRecord.rt_id).where(
            RTRecord.task_id == task_id)
        return query_stmt

    @staticmethod
    def query_spec_col_record(task_id: int) -> Select:
        query_stmt = (
            select(
                RTSpecColRecord.task_id,
                RTSpecColRecord.orig_id,
                RTSpecColRecord.group_name,
                RTSpecColRecord.column_name,
                RTSpecColRecord.order,
                TblToolRecord.content
            )
            .join(
                TblToolRecord,
                and_(
                    TblToolRecord.task_id == task_id,
                    RTSpecColRecord.task_id == task_id,
                    RTSpecColRecord.task_id == TblToolRecord.task_id,
                    RTSpecColRecord.orig_id == TblToolRecord.orig_id
                ),
                isouter=True
            )
            .where(RTSpecColRecord.is_selected == True)
            .order_by(RTSpecColRecord.order.asc())
        )
        return query_stmt

    @staticmethod
    def update_prod_records() -> Update:
        update_stmt = update(RTRecord)
        return update_stmt

    @staticmethod
    def query_join_data_to_update_category_in_map_tasks(task_id: int) -> Select:
        query_stmt = (
            select(MapTask.id, RTRecord.bb_category)
            .join(
                RTRecord,
                and_(
                    MapTask.src_id == RTRecord.task_id,
                    MapTask.rt_id == RTRecord.rt_id,
                )
            )
            .where(and_(
                MapTask.src_id == task_id,
                RTRecord.task_id == task_id,
            ))
        )
        return query_stmt

    @staticmethod
    def query_map_tasks() -> Select:
        query_stmt = (
            select(MapTask)
            .where(and_(
                MapTask.create_time >= TimeHandler.start_date(),
                MapTask.src == DataSource.rt,
                MapTask.progress == MapProgress.NEW.display_name,
            ))
            .order_by(MapTask.rt_id, MapTask.rt_sku)
        )
        return query_stmt

    @staticmethod
    def update_map_tasks() -> Update:
        update_stmt = update(MapTask)
        return update_stmt


class DatabaseHandler:
    def __init__(self, db_manager: DatabaseManager) -> None:
        self.db_manager = db_manager
        return

    def query_tbltool_tasks(
            self,
            category: Category = None,
            progresses: Progress | list[Progress] = None
    ) -> list[TblToolTask] | list[None]:
        query_stmt = SQLStatement.query_tbltool_tasks(category, progresses)
        tasks = self.db_manager.query_records(query_stmt)
        return tasks

    def insert_tbltool_task(self, task: TblToolTask) -> int:
        id = self.db_manager.insert_records(task, True)[0]
        return id

    def insert_tbltool_records(
            self,
            record: TblToolRecord,
            task_id: int = None,
            columns: TblToolColumns = None
    ) -> None:
        if (not record) and task_id and columns:
            record = TblToolRecord(
                task_id=task_id,
                item=Progress.NEW.display_name,
                content=columns.orig_id_dict
            )
        subrecords = record.split(100)
        self.db_manager.insert_records(subrecords)
        return

    def update_tbltool_task(
            self,
            task: TblToolTask,
            next_progress: Progress = None,
            crawled_orig_id: str = None
    ) -> None:
        # progress
        if next_progress:
            task.progress = next_progress.display_name
        else:
            match task.progress:
                case Progress.CRAWL_TBLTOOL_PRODUCT_COLUMN.display_name:
                    task.progress = Progress.CRAWL_TBLTOOL_PRICE_COLUMN.display_name
                case Progress.CRAWL_TBLTOOL_PRICE_COLUMN.display_name:
                    task.progress = Progress.CRAWL_TBLTOOL_RATING_COLUMN.display_name
                # to update a task in rating or test progress must need a orig_id
                case Progress.CRAWL_TBLTOOL_RATING_COLUMN.display_name:
                    if crawled_orig_id:
                        is_done = task.New_update_uncrawled_orig_ids(
                            item=task.progress, crawled_orig_id=crawled_orig_id)
                        if is_done:
                            task.progress = Progress.CRAWL_TBLTOOL_TEST_COLUMN.display_name
                # to update a task in rating or test progress must need a orig_id
                case Progress.CRAWL_TBLTOOL_TEST_COLUMN.display_name:
                    if crawled_orig_id:
                        is_done = task.New_update_uncrawled_orig_ids(
                            item=task.progress, crawled_orig_id=crawled_orig_id)
                        if is_done:
                            task.progress = Progress.PARSE_SPEC_DATA.display_name
                case Progress.PARSE_SPEC_DATA.display_name:
                    task.progress = Progress.PARSE_PRODUCTS.display_name
                case Progress.PARSE_PRODUCTS.display_name:
                    task.progress = Progress.CREATE_MAP_TASKS.display_name
                case Progress.CREATE_MAP_TASKS.display_name:
                    task.progress = Progress.CRAWL_MAP_TASKS.display_name
                case Progress.CRAWL_MAP_TASKS.display_name:
                    task.progress = Progress.DONE.display_name
        # update task
        update_stmt = SQLStatement.update_task(task)
        self.db_manager.update_records(update_stmt)
        return

    def insert_spec_col_record(self, task_id: int, category: str):
        query_stmt = SQLStatement.query_tbltool_spec_columns(task_id)
        records = self.db_manager.query_records(query_stmt, True)
        spec_columns: list[dict] = sum([json.loads(r) for r in records], [])
        match category:
            case Category.SOUNDBAR.display_name:
                selected_specs = Category.SOUNDBAR.selected_specs
            case Category.SPEAKER.display_name:
                selected_specs = Category.SPEAKER.selected_specs
            case Category.HEADPHONES.display_name:
                selected_specs = Category.HEADPHONES.selected_specs
        spec_records = []
        for spec in spec_columns:
            record = RTSpecColRecord(
                task_id=task_id,
                orig_id=spec["orig_id"],
                parent_orig_id=spec.get("parent_original_id", None),
                kind=spec["kind"],
                category_name=spec["category"],
                group_name=spec["group"],
                column_name=spec["name"],
                order=(selected_specs.index(spec["orig_id"])
                       if spec["orig_id"] in selected_specs else None),
                is_selected=(True if spec["orig_id"] in selected_specs
                             else False),
            )
            spec_records.append(record)
        self.db_manager.insert_records(spec_records)
        return

    def insert_prod_record(self, task_id: int, category: str):
        query_stmt = SQLStatement.query_tbltool_prod_list(task_id)
        records = self.db_manager.query_records(query_stmt, True)
        products = sum([json.loads(content) for content in records], [])
        prod_records = []
        for p in products:
            record = RTRecord(
                task_id=task_id,
                rt_category=category,
                rt_id=p["id"],
                reviewed_sku=p["reviewed_sku_id"] if p["reviewed_sku_id"] != None else p["variant_skus"][0]["id"],
                variant_skus=p["variant_skus"],
                brand=p["brand_name"],
                model=p["fullname"],
                url=f"https://www.rtings.com{p['page']['url']}",
                image=p["image"],
                # release_date=p["release_date"], # !!!
            )
            prod_records.append(record)
        self.db_manager.insert_records(prod_records)
        return

    def update_bb_category_in_prod_record(self, task_id: int, category: str):
        match category:
            case Category.HEADPHONES.display_name:
                query_stmt = SQLStatement.query_tbltool_spec_columns(
                    task_id, "285")
                records = self.db_manager.query_records(query_stmt, True)
                specs: list[dict] = sum([json.loads(record)
                                        for record in records], [])
                update_stmts = SQLStatement.update_headphones_category_in_prod_record(
                    task_id, specs)
            case Category.SOUNDBAR.display_name:
                update_stmts = SQLStatement.update_soundbars_category_in_prod_record(
                    task_id)
            case Category.SPEAKER.display_name:
                query_stmt = SQLStatement.query_tbltool_spec_columns(
                    task_id, ["4509", "4510"])
                records = self.db_manager.query_records(query_stmt, True)
                specs: list[dict] = sum([json.loads(record)
                                        for record in records], [])
                update_stmts = SQLStatement.update_speakers_category_in_prod_record(
                    task_id, specs)
            case _:
                print(
                    f"[{datetime.now().strftime('%m/%d %H:%M')}] No matched category for task_id={task_id}")
                return
        for stmt in update_stmts:
            self.db_manager.update_records(stmt)
        print(
            f"[{datetime.now().strftime('%m/%d %H:%M')}] Updated RTINGS category for task_id={task_id}")
        return

    def update_selected_specs_in_prod_record(self, task_id: int):
        # query products records
        query_ids_stmt = SQLStatement.query_ids_in_prod_record(task_id)
        ids = self.db_manager.query_records(query_ids_stmt, True)
        # query specs columns records
        query_spec_stmt = SQLStatement.query_spec_col_record(task_id)
        specs = self.db_manager.query_records(query_spec_stmt, True)
        # parse selected specs
        update_data = self._parse_selected_specs(ids=ids, specs=specs)
        # update products records
        update_stmt = SQLStatement.update_prod_records()
        self.db_manager.update_records(update_stmt, update_data)
        return

    def _parse_selected_specs(self, ids: list[tuple[int, str]], specs: list) -> list[dict]:
        collector = {}
        for (id, rt_id) in ids:
            collector[rt_id] = {"id": id, "selected_specs": []}
        for spec in specs:
            orig_id = spec.orig_id
            order = spec.order
            column = spec.column_name
            group = spec.group_name
            contents: list[dict] = (json.loads(spec.content)
                                    if spec.content else None)
            if contents == None:
                continue
            for content in contents:
                if collector.get(content["product_id"], None) == None:
                    continue
                kind = content.get("kind", "usage")
                match kind:
                    case "freeform" | "number" | "word":
                        value = content.get("rendered_value", None)
                        format = "string"
                    case "graph":
                        value = "https://www.rtings.com" + \
                            content.get("graph_tool_url", None)
                        format = "url"
                    case "picture":
                        value = content.get("asset_url", None)
                        format = "url"
                    case "usage" | "score":
                        value = content.get("score", None)
                        format = "number"
                    case "video":
                        value = "https://www.rtings.com" + \
                            content.get("asset_url", None)
                        format = "url"
                collector[content["product_id"]]["selected_specs"].append({
                    "orig_id": orig_id,
                    "order": order,
                    "column": column,
                    "group": group,
                    "format": format,
                    "value": value
                })
        listized_collector: list[dict] = list(collector.values())
        update_data = [
            {
                "id": id_and_specs["id"],
                "selected_specs": json.dumps(id_and_specs["selected_specs"])
            } for id_and_specs in listized_collector
        ]
        return update_data

    def insert_map_tasks(self, task_id: int) -> None:
        query_stmt = SQLStatement.query_tbltool_prod_list(task_id)
        records = self.db_manager.query_records(query_stmt)
        products: list[dict] = sum([json.loads(record)
                                   for record in records], [])
        map_tasks = []
        for p in products:
            product = Product(p)
            map_tasks.extend([
                MapTask(
                    category="to_be_updated",
                    src=DataSource.rt,
                    src_id=task_id,
                    rt_sku=sku.rt_sku,
                    rt_id=product.rt_id,
                    rt_url=product.url,
                    rt_img=product.images,
                    rt_variation=sku.variantion,
                    rt_is_represent=sku.is_represent,
                    progress="new"  # map progress!!!
                ) for sku in product.skus
            ])
        self.db_manager.insert_records(map_tasks)
        return

    def update_category_in_map_tasks(self, task_id: int) -> None:
        query_stmt = SQLStatement.query_join_data_to_update_category_in_map_tasks(
            task_id)
        records = self.db_manager.query_records(query_stmt, True)
        update_data = [{
            "id": id,
            "category": category
        } for (id, category) in records]
        update_stmt = SQLStatement.update_map_tasks()
        self.db_manager.update_records(update_stmt, update_data)
        return

    def query_map_tasks(self) -> tuple[list[tuple[str, str]], dict]:
        query_stmt = SQLStatement.query_map_tasks()
        tasks: list[MapTask] = self.db_manager.query_records(query_stmt)
        deal_tasks = set()
        pending_update = {}
        for task in tasks:
            is_full = len(deal_tasks) >= 20
            is_new_rt_id = (pending_update.get(task.rt_id, None) == None)
            if is_full and is_new_rt_id:
                break
            deal_tasks.add((task.rt_id, task.rt_url))
            if not pending_update.get(task.rt_id, None):
                pending_update[task.rt_id] = {task.rt_sku: task.id}
            else:
                pending_update[task.rt_id][task.rt_sku] = task.id
        return (deal_tasks, pending_update)

    def update_map_tasks(self, update_data: list[dict]) -> None:
        update_stmt = SQLStatement.update_map_tasks()
        self.db_manager.update_records(update_stmt, update_data)
        print(f"[{TimeHandler.current_time()}] Updated {len(update_data)} map tasks.")
        return



class ProgressValidator:
    def __init__(self, db_manager: DatabaseManager) -> None:
        self.db_manager = db_manager
        return
    
    def has_tasks(self, progress: Progress) -> tuple[bool, list[TblToolTask] | None]:
        return
    
    # def has_tasks_to_crawl(self) -> tuple[bool, list[TblToolTask] | None]:
    #     return
    
    # def has_tasks_to_parse(self) -> tuple[bool, list[TblToolTask] | None]:
    #     return
    
    # def has_tasks_to_create_map_task(self) -> tuple[bool, list[TblToolTask] | None]:
    #     return
    
    def has_map_tasks(self) -> tuple[bool, list[tuple[str, str]], dict]:
        return