from datetime import datetime
from pandas import DataFrame
from selenium.webdriver.chrome.webdriver import WebDriver
from selenium.webdriver.common.action_chains import ActionChains
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support import expected_conditions
from selenium.webdriver.support.ui import WebDriverWait
from sqlalchemy.sql import select, Select, update, Update, and_, func, case
from time import sleep

import os.path
import re
import json
import pandas

from app.config.databaseManager import DatabaseManager
from app.config.timeHandler import TimeHandler
from app.config.schema import New_DataSource, TaskSource
from app.siteBBCrawler.schema import New_Category, New_Progress, New_PageUILayout, New_ProductType, ServiceCountry, New_ImageSelector, New_SpecBtnSelector, New_SpecRowSelector, New_VariantElmtSelector, DOMAIN_NAME, New_NotesHandler
from models.bbTables import ProdTask, ProdRecord
from models.mapTables import MapTask


class New_SQLStatement:
    @staticmethod
    def query_map_tasks(source: str = None) -> Select:
        query_stmt = (
            select(
                MapTask.category, 
                MapTask.prod_sku, 
                MapTask.prod_url, 
            )
            .where(and_(
                MapTask.create_time>=TimeHandler.start_date(), 
                MapTask.prod_sku!="not_found", 
            ))
        )
        if source:
            query_stmt = query_stmt.where(MapTask.src==source)
        return query_stmt
    
    @staticmethod
    def query_map_tasks_for_update_rtings_tasks() -> Select:
        query_stmt = (
            select(
                MapTask.id, 
                case(
                    (ProdRecord.prod_sku==None, "not_found"), 
                    else_=ProdRecord.prod_sku
                ).label("updated_prod_sku"), 
                case(
                    (ProdRecord.prod_sku==None, "not_found"), 
                    else_=ProdRecord.prod_id
                ).label("updated_prod_id"), 
            )
            .join(
                ProdRecord, 
                and_(
                    MapTask.prod_sku==ProdRecord.prod_sku, 
                    MapTask.prod_sku!="not_found", 
                    MapTask.src==New_DataSource.rt, 
                    MapTask.create_time>=TimeHandler.start_date(), 
                    ProdRecord.create_time>=TimeHandler.start_date(), 
                )
            )
        )
        return query_stmt

    @staticmethod
    def query_prod_tasks(source: str = None, category: str = None, progress: str = None) -> Select:
        query_stmt = (select(ProdTask)
                      .where(ProdTask.create_time>=TimeHandler.start_date()))
        if source:
            query_stmt = query_stmt.where(ProdTask.task_src==source)
        if category:
            query_stmt = query_stmt.where(ProdTask.category==category)
        if progress:
            query_stmt = query_stmt.where(ProdTask.progress==progress)
        return query_stmt
    
    @staticmethod
    def query_duplicated_sku_prod_tasks() -> Select:
        # subquery: asigning row_number on the same prod_sku in the order of create_time
        subquery_stmt = (
            select(
                ProdTask.id, 
                ProdTask.notes, 
                (
                    func.row_number()
                    .over(
                        partition_by=ProdTask.prod_sku, 
                        order_by=ProdTask.create_time
                    )
                    .label("row_number")
                )
            )
            .where(and_(
                ProdTask.create_time>=TimeHandler.start_date(), 
                ProdTask.progress==New_Progress.NEW.display_name, 
                ProdTask.prod_sku!="not_found", 
            ))
            .subquery()
        )
        # query: row_number > 1
        query_stmt = (
            select(subquery_stmt.c.id, subquery_stmt.c.notes)
            .where(subquery_stmt.c.row_number>1)
        )
        return query_stmt
    
    @staticmethod
    def query_prod_records() -> Select:
        query_stmt = (select(ProdRecord)
                      .where(and_(
                          ProdRecord.create_time>=TimeHandler.start_date(), 
                          ProdRecord.type!=New_ProductType.GSCR.display_name, 
                      )))
        return query_stmt
    
    @staticmethod
    def query_prod_records_with_category() -> Select:
        query_stmt = (
            select(
                ProdTask.category, 
                ProdRecord.task_id, 
                ProdRecord.prod_sku, 
                ProdRecord.prod_id, 
                ProdRecord.type, 
                ProdRecord.url, 
            )
            .join(ProdTask, ProdRecord.task_id==ProdTask.id)
            .where(and_(
                ProdTask.create_time>=TimeHandler.start_date(), 
                ProdRecord.create_time>=TimeHandler.start_date(), 
                ProdRecord.type!=New_ProductType.GSCR.display_name, 
            ))
        )
        return query_stmt
    
    @staticmethod
    def query_duplicated_sku_prod_records() -> Select:
        subquery_stmt = (
            select(
                ProdRecord.task_id, 
                ProdRecord.prod_sku, 
                ProdRecord.prod_id, 
                (
                    func.row_number()
                    .over(
                        partition_by=ProdRecord.prod_sku, 
                        order_by=ProdRecord.create_time
                    )
                    .label("row_number")
                )
            )
            .where(and_(
                ProdRecord.create_time>=TimeHandler.start_date(), 
                ProdRecord.type!=New_ProductType.GSCR.display_name, 
            ))
            .subquery()
        )
        query_stmt = (
            select(
                subquery_stmt.c.task_id, 
                subquery_stmt.c.prod_sku, 
                subquery_stmt.c.prod_id, 
            )
            .where(subquery_stmt.c.row_number>1)
            .order_by(subquery_stmt.c.prod_sku, subquery_stmt.c.prod_id, subquery_stmt.c.task_id)
        )
        return query_stmt
    
    @staticmethod
    def query_prod_sku_is_crawled(prod_sku: str) -> Select:
        query_stmt = (
            select(ProdRecord)
            .where(
                and_(
                    ProdRecord.create_time>TimeHandler.start_date(), 
                    ProdRecord.prod_sku==prod_sku
                )
            )
        )
        return query_stmt

    @staticmethod
    def update_prod_task(id: str, progress: str, notes: dict | str = None) -> Update:
        update_value = {
            "update_time": datetime.now(), 
            "progress": progress
        }
        if notes:
            update_value["notes"] = (notes if isinstance(notes, str) 
                                     else json.dumps(notes))
        update_stmt = (
            update(ProdTask)
            .where(ProdTask.id==id)
            .values(update_value)
        )
        return update_stmt



class New_DatabaseHandler:
    def __init__(self, db_manager: DatabaseManager) -> None:
        self.db_manager = db_manager
        return
    
    def query_map_tasks(self, source: str = None) -> list[tuple[str, str, str]]:
        query_stmt = New_SQLStatement.query_map_tasks(source)
        records: list[tuple[int, str, str, str]] = self.db_manager.query_records(query_stmt, True)
        return records

    def query_prod_tasks(
            self, source: str = None, category: str = None, progress: str = None
    ) -> list[ProdTask] | list[None]:
        query_stmt = New_SQLStatement.query_prod_tasks(source, category, progress)
        tasks = self.db_manager.query_records(query_stmt)
        return tasks
    
    def query_prod_records(self) -> list[ProdRecord] | list[None]:
        query_stmt = New_SQLStatement.query_prod_records()
        records = self.db_manager.query_records(query_stmt)
        return records
    
    def query_prod_records_with_category(self) -> list[tuple[str, int, str, str, str, str]]:
        query_stmt = New_SQLStatement.query_prod_records_with_category()
        records = self.db_manager.query_records(query_stmt, True)
        return records
    
    def query_duplicated_sku_prod_records(self) -> list[tuple[int, str, str]]:
        query_stmt = New_SQLStatement.query_duplicated_sku_prod_records()
        records = self.db_manager.query_records(query_stmt, True)
        return records

    def query_no_upc_prod_records(self) -> list[ProdRecord] | list[None]:
        records = self.query_prod_records()
        no_upc_records = []
        if len(records) > 0:
            for record in records:
                specs: dict = json.loads(record.specs)
                if not specs.get("upc", None):
                    no_upc_records.append(record)
        return no_upc_records
    
    def query_is_prod_sku_crawled(self, prod_sku: str) -> tuple[bool, int | None]:
        query_stmt = New_SQLStatement.query_prod_sku_is_crawled(prod_sku)
        records: list[ProdRecord] = self.db_manager.query_records(query_stmt)
        if len(records) == 0:
            return (False, None)
        return (True, records[0].task_id)
    
    def insert_prod_tasks(self, tasks: ProdTask | list[ProdTask]) -> None:
        tasks_ = tasks if isinstance(tasks, list) else [tasks]
        self.db_manager.insert_records(tasks_)
        # print(f"[{TimeHandler.current_time()}] Created {len(tasks_)} records in 'cwl_prod_tasks'.")
        return
    
    def insert_prod_record(self, record: ProdRecord | list[ProdRecord]) -> None:
        self.db_manager.insert_records(record)
        return
    
    def insert_map_tasks(self, tasks: DataFrame) -> None:
        print(f"[{TimeHandler.current_time()}] Created {tasks.shape[0]} map tasks for BestBuy.")
        tasks.to_sql(
            name=MapTask.__tablename__, 
            con=self.db_manager.connection.engine, 
            if_exists="append", 
            index=False
        )
        return
    
    def update_prod_task(self, task: ProdTask, progress: New_Progress, task_id: str = None) -> None:
        match progress:
            case New_Progress.DONE:
                update_stmt = New_SQLStatement.update_prod_task(task.id, progress.display_name)
            case New_Progress.SKIPPED:
                if task_id:
                    # prod_sku is duplicated
                    notes = (New_NotesHandler.skipped_for_duplicated_task_id(task_id)
                             .update_to_raw_notes(task.notes))
                else:
                    # product page is not found
                    notes = (New_NotesHandler.skipped_for_page_not_found()
                             .update_to_raw_notes(task.notes))
                update_stmt = New_SQLStatement.update_prod_task(task.id, progress.display_name, notes)
        self.db_manager.update_records(update_stmt)
        return
    
    def update_duplicated_prod_tasks_as_skipped(self) -> None:
        query_stmt = New_SQLStatement.query_duplicated_sku_prod_tasks()
        tasks: list[tuple[int, str]] = (self.db_manager
                                          .query_records(query_stmt, True))
        updated_tasks = []
        for id, notes in tasks:
            new_notes = (New_NotesHandler.skipped_for_duplicated_sku()
                         .update_to_raw_notes(notes))
            updated_tasks.append({
                "id": id, 
                "updated_time": datetime.now(), 
                "progress": New_Progress.SKIPPED.display_name, 
                "notes": new_notes
            })
        self.db_manager.update_records(update(ProdTask), updated_tasks)
        return
    
    def update_map_tasks(self):
        print(f"[{TimeHandler.current_time()}] Trying to update prod_id created from RTINGS in map tasks ...")
        query_stmt = New_SQLStatement.query_map_tasks_for_update_rtings_tasks()
        updated_tasks = self.db_manager.query_records(query_stmt, True)
        update_data = []
        for (id, updated_prod_sku, updated_prod_id) in updated_tasks:
            update_data.append({
                "id": id, 
                "update_time": datetime.now(), 
                "prod_sku": updated_prod_sku, 
                "prod_id": updated_prod_id, 
            })
        self.db_manager.update_records(update(MapTask), update_data)
        print(f"[{TimeHandler.current_time()}] Updated {len(update_data)} rows of prod_sku/prod_id created from RTINGS in map tasks")
        return



class BlockHandler:
    def __init__(self, driver: WebDriver) -> None:
        self.driver = driver
        return
    
    def select_service_country(self, destination: ServiceCountry = ServiceCountry.united_states) -> None:
        self.driver.get(f"https://{DOMAIN_NAME}/")
        self.check_request_access()
        match destination:
            case ServiceCountry.canada:
                country_number = 1
            case ServiceCountry.united_states:
                country_number = 2
        country_btn_xpath = f"//div[@class='country-selection']/a[{country_number}]"
        ec = expected_conditions.element_to_be_clickable((By.XPATH, country_btn_xpath))
        country_btn = WebDriverWait(self.driver, 120).until(ec)
        country_btn.click()
        print(f"[{TimeHandler.current_time()}] Selected '{destination}' as serveice country.")
        sleep(6)
        return

    def _is_request_denied(self) -> bool:
        denied_elmts = self.driver.find_elements(By.XPATH, "//h1[contains(text(), 'Access Denied')]")
        if len(denied_elmts) > 0:
            return True
        return False
    
    def check_request_access(self) -> None:
        while self._is_request_denied():
            print(f"[{TimeHandler.current_time()}] The request was denied. Auto-refresh after 30 seconds...")
            sleep(30)
            self.driver.refresh()
        return
    
    def _is_page_blocked(self) -> bool:
        servey_window_css = "div#survey_window"
        servey_window_elmts = self.driver.find_elements(By.CSS_SELECTOR, servey_window_css)
        is_blocked = True if len(servey_window_elmts)>0 else False
        return is_blocked
    
    def _close_page_blocker(self) -> None:
        close_btn_css = "div#survey_window button#survey_invite_no"
        close_btn_elmts = self.driver.find_element(By.CSS_SELECTOR, close_btn_css)
        close_btn_elmts.click()
        print(f"[{TimeHandler.current_time()}] Closed servey window.")
        return

    def check_page_unblocked(self) -> None:
        if self._is_page_blocked():
            self._close_page_blocker()
            sleep(1)
        return
    


class New_SearchPageHandler:
    def __init__(self, driver: WebDriver, block_handler: BlockHandler) -> None:
        self.driver = driver
        self.block_handler = block_handler
        return
    
    def scroll_to_pagination(self) -> None:
        print(f"[{TimeHandler.current_time()}] Waiting for page loading...")
        sleep(15)
        ActionChains(self.driver).send_keys(Keys.HOME).perform()
        
        loaded_products = 0
        product_elemts = self.driver.find_elements(By.CSS_SELECTOR, "ul.product-grid-view-container>li.product-list-item a.product-list-item-link")
        products_count = len(product_elemts)
        print(f"[{TimeHandler.current_time()}] Starting to scroll to load more products...")
        while products_count != loaded_products:
            loaded_products = products_count
            for _ in range(3):
                ActionChains(self.driver).scroll_by_amount(delta_x=0, delta_y=300).perform()
                sleep(0.5)
                ActionChains(self.driver).scroll_by_amount(delta_x=0, delta_y=300).perform()
                sleep(0.5)
            sleep(3)
            product_elemts = self.driver.find_elements(By.CSS_SELECTOR, "ul.product-grid-view-container>li.product-list-item a.product-list-item-link")
            products_count = len(product_elemts)
            print(f"[{TimeHandler.current_time()}] Found {products_count} slots, loaded {loaded_products} products")
        
        pagination_elemt = self.driver.find_element(By.CSS_SELECTOR, "div.pagination-container")
        ActionChains(self.driver).move_to_element(pagination_elemt).perform()
        
        return

    def crawl_search_results_info(self, category: str, page: int) -> list[ProdTask]:
        prod_tasks = []
        result_types = [
            {
                "type": "typical", 
                "css": "ul.product-grid-view-container>li", 
                "notes": New_NotesHandler.search_page(page).attributes_dict
            }, 
            # ### Sponsored products are not included temporarily due to already being included in typical products
            # {
            #     "type": "sponsored", 
            #     "css": "ul.product-grid-view-container div.sponsored-content>li", 
            #     "notes": New_NotesHandler.is_sponsored(True).attributes_dict
            # }
        ]
        for type in result_types:
            result_css = f"{type['css']}"
            result_elmts = self.driver.find_elements(By.CSS_SELECTOR, result_css)
            for result in result_elmts:
                url = (result.find_element(By.CSS_SELECTOR, "a.product-list-item-link")
                    .get_attribute("href").strip())
                if url.__contains__("/combo/"):
                    continue
                sku = re.search(r"\/([A-Z0-9]+)($|\/sku|\.p\?skuId|\/openbox)", url).group(1)
                task = ProdTask(
                    task_src=TaskSource.bb_prod_list, 
                    data_src="to_be_deleted_column!!!", 
                    progress=New_Progress.NEW.display_name, 
                    category=category, 
                    prod_sku=sku if sku else "not_found", 
                    url=url, 
                    notes=type["notes"], 
                )
                prod_tasks.append(task)
        print(f"[{TimeHandler.current_time()}] Found {len(prod_tasks)} results in page {page}.")
        return prod_tasks
    
    def check_if_next_page_btn_exists(self, category_url: str, page: int) -> tuple[bool, str | None]:
        current_page_url = category_url if page==1 else self.driver.current_url
        current_page_number = int(self.driver.find_element(By.CSS_SELECTOR, "div.pagination-container span.current-page").text)
        next_page_url = current_page_url.replace(f"cp={current_page_number}&", f"cp={current_page_number+1}&")
        page_btns = self.driver.find_elements(By.CSS_SELECTOR, "div.pagination-container a.pagination-arrow")
        if len(page_btns) == 2:   # when the page is between 2 and the last page
            return (True, next_page_url)
        elif len(page_btns) == 1: # when the page is the first or the last page
            btn_str = page_btns[0].find_element(By.CSS_SELECTOR, "span.sr-only").text
            if btn_str == "Next":
                return (True, next_page_url)
            else:
                return (False, None)
        else:
            print(f"[{TimeHandler.current_time()}] Couldn't find the page buttons!!!")
            return (False, None)



class New_ProductPageHandler:
    def __init__(self, driver: WebDriver, block_handler: BlockHandler) -> None:
        self.driver = driver
        self.block_handler = block_handler
        return
    
    def check_prod_page_ui_layout(self, url: str) -> str:
        self.driver.get(url)
        sleep(6)
        configs = [
            New_PageUILayout.PAGE_NOT_FOUND, 
            New_PageUILayout.PAGE_NOT_FOUND_PG, 
            New_PageUILayout.NOT_AVAILABLE, 
            New_PageUILayout.VARIANT, 
        ]
        for config in configs:
            elmts = self.driver.find_elements(config.method, config.selector)
            if len(elmts) > 0:
                return config.display_name
        return New_PageUILayout.TYPICAL.display_name
    
    def crawl_prod_info(self, task_id: str, category: str) -> ProdRecord:
        specs = self._parse_specs()
        selected_specs = self._parse_selected_specs(category, specs)
        type_ = self._parse_prod_type()
        images = self._parse_images()
        title = self.driver.find_element(By.CSS_SELECTOR, "h1.h4").text.strip()
        url = self.driver.current_url
        prod_sku = specs.get("bsin", specs.get("sku", "no_sku_or_bsin_found"))
        record = ProdRecord(
            task_id=task_id, 
            prod_sku=prod_sku, 
            prod_id = prod_sku, 
            type=type_, 
            brand=specs.get("brand", None), 
            title=title, 
            url=url, 
            images=images, 
            specs=specs, 
            selected_specs=selected_specs, 
        )
        return record

    def crawl_variant_prod_info(self, task_id: str, category: str) -> list[ProdRecord]:
        records = []
        configs = [
            New_VariantElmtSelector.VARIANT_LIST, 
            New_VariantElmtSelector.LEFT_BTN, 
            New_VariantElmtSelector.RIGHT_BTN
        ]

        variants = self.driver.find_elements(configs[0].method, configs[0].selector)
        (variants_cnt, i, sku_set) = (len(variants), 0, set())
        while len(sku_set) < variants_cnt:
            while True:
                try:
                    # preparing for crawling
                    [left_btn, right_btn] = [
                        self.driver.find_element(cfg.method, cfg.selector) 
                        for cfg in configs[1:]
                    ]
                    variants = self.driver.find_elements(configs[0].method, configs[0].selector)
                    target_elmt = variants[i]
                    # click left_btn to make sure the target_elmt is visible when i=0
                    # ActionChains(self.driver).scroll_to_element(left_btn).perform()
                    self.driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", left_btn)
                    while (i==0) and left_btn.is_enabled():
                        self.block_handler.check_page_unblocked()
                        left_btn.click()
                        sleep(1)
                    # click right_btn to make sure the target_elmt is visible
                    ActionChains(self.driver).scroll_to_element(right_btn).perform()
                    while (not target_elmt.is_displayed()) and (right_btn.is_enabled()):
                        self.block_handler.check_page_unblocked()
                        right_btn.click()
                        sleep(1)
                    # click the target_elmt
                    while not target_elmt.is_displayed():
                        ActionChains(self.driver).scroll_to_element(target_elmt).perform()
                    self.block_handler.check_page_unblocked()
                    target_elmt.find_element(By.CSS_SELECTOR, "button").click()
                    print(f"[{TimeHandler.current_time()}] Clicked variant {i+1}/{variants_cnt}")
                    sleep(6)
                    break
                except:
                    print(f"[{TimeHandler.current_time()}] Try to reloacte the variant image button...")
                    ActionChains(self.driver).send_keys(Keys.HOME).perform()
            # crawl the product info
            record: ProdRecord = self.crawl_prod_info(task_id, category)
            prod_id = record.prod_sku if i == 0 else prod_id
            record.prod_id = prod_id
            urlize_title = (
                record.title.lower()
                .replace("(", "").replace(")", "")
                .replace('"', "").replace("™", "")
                .replace(",", "")
                .replace(" ", "-").replace("/", "-")
                .replace(".", "-").replace("---", "-")
                .replace("–", "-").replace("³", "3")
            )
            record.url = f"https://{DOMAIN_NAME}/product/{urlize_title}/{record.prod_sku}"
            records.append(record)
            sku_set.add(record.prod_sku)
            i += 1
            print(f"[{TimeHandler.current_time()}] Crawled prod_sku={record.prod_sku} with prod_id={record.prod_id} ({len(sku_set)}/{variants_cnt})")
            # check duplicated sku
            if len(sku_set) == i:
                continue
            else:
                print("Detected duplicated prod_sku, restart parsing all variants...")
                i = 0
                sku_set.clear()
                records.clear()
        
        return records
    
    def _parse_prod_type(self) -> str:
        configs = [New_ProductType.OPENBOX, New_ProductType.GSCR]
        for config in configs:
            elmts = self.driver.find_elements(config.method, config.selector)
            if len(elmts) > 0:
                return config.display_name
        return New_ProductType.PRODUCT.display_name
    
    def _parse_images(self) -> list[str]:
        configs = [
            New_ImageSelector.PGUI_NOT_AVAILABLE, 
            New_ImageSelector.PGUI_TYPICAL_OR_VARIANT
        ]
        images = []
        for config in configs:
            elmts = self.driver.find_elements(config.method, config.selector)
            if len(elmts) == 0:
                continue
            for elmt in elmts:
                src = elmt.get_attribute("src")
                pattern = r";maxHeight=[0-9]+;maxWidth=[0-9]+\?"
                replace = ";maxHeight=720;maxWidth=720?"
                image = re.sub(pattern, replace, src)
                images.append(image)
            break
        return images
    
    def _parse_specs(self) -> dict:
        spec_btn_configs = [New_SpecBtnSelector.TYPE1, New_SpecBtnSelector.TYPE2]
        for btn_config in spec_btn_configs:
            btn_elmts = self.driver.find_elements(btn_config.method, btn_config.selector)
            if len(btn_elmts) == 0:
                continue
            while True:
                try:
                    self.driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", btn_elmts[0])
                    self.block_handler.check_page_unblocked()
                    btn_elmts[0].click()
                    sleep(1)
                    report_elmt = self.driver.find_elements(By.CSS_SELECTOR, "a#pdp_spec_launch_button")
                    if len(report_elmt) > 0:
                        break
                    else:
                        raise Exception("Failed to click the spec button")
                except Exception as e:
                    print(f"[{TimeHandler.current_time()}] {e}")
                    print(f"[{TimeHandler.current_time()}] Trying to reloacte the spec button...")
                    close_btns = self.driver.find_elements(By.XPATH, "//button[@aria-label='Close Sheet']")
                    if len(close_btns)>0:
                        for btn in close_btns:
                            btn.click()
                    ActionChains(self.driver).send_keys(Keys.HOME).perform()
                    sleep(1)

        spec_row_configs = [New_SpecRowSelector.TYPE1]
        specs = {}
        for row_config in spec_row_configs:
            row_elmts = self.driver.find_elements(row_config.method, row_config.selector)

            if len(row_elmts) == 0:
                continue
            for row in row_elmts:
                key = (row.find_element(By.CSS_SELECTOR, "div.grow:nth-child(1)")
                       .text.strip().lower())
                value = (row.find_element(By.CSS_SELECTOR, "div.grow:nth-child(2)")
                         .text.strip())
                specs[key] = value # note: some keys may be duplicated!!!
            break
        
        self.block_handler.check_page_unblocked()
        self.driver.find_element(By.XPATH, "//div[@aria-label='Specifications']//button[@aria-label='Close Sheet']").click()
        ActionChains(self.driver).send_keys(Keys.HOME).perform()

        return specs
    
    def _parse_selected_specs(self, category: str, specs: dict) -> dict:
        selected_specs = {}
        match category:
            case New_Category.ALL_HEADPHONES.display_name:
                columns = New_Category.ALL_HEADPHONES.selected_specs
            case New_Category.OEOE_HEADPHONES.display_name:
                columns = New_Category.OEOE_HEADPHONES.selected_specs
            case New_Category.SOUND_BARS.display_name:
                columns = New_Category.SOUND_BARS.selected_specs
            case New_Category.BW_SPEAKERS.display_name:
                columns = New_Category.BW_SPEAKERS.selected_specs
        for column in columns:
            selected_specs[column] = specs.get(column.lower(), None)
        return selected_specs



class New_MapHandler:
    def __init__(self) -> None:
        self.map_file_name = (f"upcs_"
                              f"{TimeHandler.recent_month(1)[0].strftime('%y-%m')}"
                              f".xlsx")
        self.map_result_file_name = f"result_{self.map_file_name}"
        return

    def create_prod_tasks_fm_map_tasks(self, map_tasks: list[tuple[str, str, str]]) -> list[ProdTask]:
        tasks = []
        for (category, prod_sku, url) in map_tasks:
            tasks.append(ProdTask(
                task_src=TaskSource.mapped_fm_rt, 
                data_src="to_be_deleted_column!!!", 
                progress=New_Progress.NEW.display_name, 
                category=category, 
                prod_sku=prod_sku, 
                url=url, 
                notes=None, 
            ))
        return tasks
    
    def create_map_tasks(self, prod_records: list[tuple[str, int, str, str, str, str]]) -> DataFrame:
        print(f"[{TimeHandler.current_time()}] Trying to create Map tasks for BestBuy.")
        # transform product reocrds to dataframe
        prod_records_dict = [
            {
                "create_time": datetime.now(), 
                "category": category, 
                "src": New_DataSource.bb, 
                "src_id": task_id, 
                "prod_sku": prod_sku, 
                "prod_id": prod_id, 
                "prod_type": type_, 
                "prod_url": url, 
                "prod_img": "to_be_deleted!!!", 
                "progress": "crawled", 
                "is_active": True, 
            } for (category, task_id, prod_sku, prod_id, type_, url) in prod_records
        ]
        prod_records_df = pandas.DataFrame(prod_records_dict)
        # read map result file
        result = pandas.read_excel(
            io=f"result_{self.map_file_name}", 
            sheet_name="Products 1", 
            usecols=["bb_sku", "upc", "Product ASIN", "Amazon Url", "Brand"], 
            converters={
                "bb_sku": str, "upc": str, "Product ASIN": str, "Amazon Url": str, "Brand": str
            }
        )
        result.columns = ["prod_sku", "upc", "asin", "amz_url", "amz_brand_fm_upc"]
        # adjuest columns
        result.pop("upc")
        result["asin"] = result["asin"].replace("-", "not_found")
        result["amz_url"] = result["amz_url"].fillna("not_found")
        # merge
        merged_df = pandas.merge(left=result, right=prod_records_df, on="prod_sku", how="left")
        return merged_df

    def is_file_existed(self, file_name: str) -> bool:
        is_file_exist = os.path.isfile(file_name)
        return is_file_exist
    
    def is_having_prod_records(self, records: list[ProdRecord]) -> tuple[bool, str | None]:
        if len(records) > 0:
            return (True, None)
        else:
            return (False, "No product records.")
    
    def is_no_duplicated_prod_records(self, duplicated_records: list[tuple[int, str, str]]) -> tuple[bool, str | None]:
        if len(duplicated_records) == 0:
            return (True, None)
        else:
            prod_sku_set = set()
            for (task_id, prod_sku, prod_id) in duplicated_records:
                prod_sku_set.add(prod_sku)
            print(f"prod_skus: {prod_sku_set}")
            return (False, f"Found {len(duplicated_records)}  records with duplicated prod_sku")
    
    def is_all_prod_records_with_upc(self, no_upc_records: list[ProdRecord]) -> tuple[bool, str | None]:
        if len(no_upc_records) == 0:
            return (True, None)
        else:
            return (False, f"Found {len(no_upc_records)}  records without UPC.")
    
    def create_map_file(self, records: list[ProdRecord]) -> None:
        data = []
        for record in records:
            specs: dict = json.loads(record.specs)
            upc = specs.get("upc", None)
            if not upc:
                print((f"[{TimeHandler.current_time()}] WARNING: found a "
                       f"prod_sku={record.prod_sku} without any UPC number"))
            data.append({"bb_sku": record.prod_sku, "upc": upc})
        dataframe = pandas.DataFrame(data)
        dataframe.to_excel(self.map_file_name, index=False)
        return



    class ProgressValidator:
        def __init__(self, db_manager: DatabaseManager) -> None:
            self.db_manager = db_manager
            return
        
        def has_tasks_created_fm_rt_map_tasks(self) -> bool:
            return
        
        def has_tasks_created_fm_search_pages(self, category: New_Category) -> bool:
            return
        
        def has_new_tasks(self) -> tuple[bool, list[ProdTask] | None]:
            return
        
        def has_map_tasks(self) -> bool:
            return
        
        def has_map_file(self) -> bool:
            return
        
        def has_prod_records(self) -> tuple[bool, str | None]:
            return
        
        def has_distinc_prod_records(self) -> tuple[bool, str | None]:
            return
        
        def are_all_prod_records_having_upc(self) -> tuple[bool, str | None]:
            return