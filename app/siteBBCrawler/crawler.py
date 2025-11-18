from selenium.webdriver.chrome.webdriver import WebDriver
from time import sleep

from app.config.schema import TaskSource, New_DataSource
from app.config.browser import set_chrom_driver
from app.config.databaseManager import DatabaseManager
from app.config.timeHandler import TimeHandler
from app.siteBBCrawler.handlers import BlockHandler, New_SearchPageHandler, New_ProductPageHandler, New_DatabaseHandler, New_MapHandler
from app.siteBBCrawler.schema import New_Category, New_Progress, New_PageUILayout, DOMAIN_NAME

from models.bbTables import ProdTask



class BBCrawler:
    def __init__(
            self, db_manager: DatabaseManager = None, driver: WebDriver = None
    ) -> None:
        self.categories = [
            New_Category.ALL_HEADPHONES, 
            New_Category.OEOE_HEADPHONES, 
            New_Category.SOUND_BARS, 
            New_Category.BW_SPEAKERS, 
        ]
        self.db_handler = (New_DatabaseHandler(db_manager) if db_manager 
                           else New_DatabaseHandler(DatabaseManager()))
        self.driver = driver if driver else set_chrom_driver()
        self.block_handler = BlockHandler(self.driver)
        self.block_handler.select_service_country()
        return

    def create_tasks(self) -> None:
        # create from RTINGS map results
        tasks_fm_map = self.db_handler.query_prod_tasks(source=TaskSource.mapped_fm_rt)
        if len(tasks_fm_map) == 0:
            map_handler = New_MapHandler()
            map_tasks = self.db_handler.query_map_tasks(New_DataSource.rt)
            tasks = map_handler.create_prod_tasks_fm_map_tasks(map_tasks)
            self.db_handler.insert_prod_tasks(tasks)
        # create from BestBuy search pages results
        crawler = New_SearchPageHandler(self.driver, self.block_handler)
        for category in self.categories:
            rows = self.db_handler.query_prod_tasks(source=TaskSource.bb_prod_list, category=category.display_name)
            if len(rows) > 0:
                continue
            self.driver.get(category.url)
            (trigger, page, is_crawled) = (True, 1, False)
            while trigger:
                while not is_crawled:
                    try:
                        crawler.scroll_to_pagination()
                        tasks = crawler.crawl_search_results_info(category.display_name, page)
                        self.db_handler.insert_prod_tasks(tasks)
                        is_crawled = True
                        print(f"[{TimeHandler.current_time()}] Created {len(tasks)} records in 'cwl_prod_tasks'.")
                    except:
                        print(f"[{TimeHandler.current_time()}] Error occurred and refreshing page ...")
                        self.driver.refresh()
                        sleep(3)
                (trigger, next_page_url) = crawler.check_if_next_page_btn_exists(category.url, page)
                if trigger:
                    self.driver.get(next_page_url)
                    page += 1
                    is_crawled = False
        return

    def crawl_tasks(self) -> None:
        crawler = New_ProductPageHandler(self.driver, self.block_handler)
        # list crawl tasks
        self.db_handler.update_duplicated_prod_tasks_as_skipped()
        tasks: list[ProdTask] = self.db_handler.query_prod_tasks(progress=New_Progress.NEW.display_name)
        if len(tasks) == 0:
            return
        # crawl tasks
        for task in tasks:
            (is_crawled, task_id) = self.db_handler.query_is_prod_sku_crawled(task.prod_sku)
            if is_crawled:
                self.db_handler.update_prod_task(task, New_Progress.SKIPPED, task_id)
                continue
            print(f"[{TimeHandler.current_time()}] Start to parse task_id={task.id}, prod_sku={task.prod_sku}")
            ui_layout = crawler.check_prod_page_ui_layout(task.url)
            match ui_layout:
                case New_PageUILayout.PAGE_NOT_FOUND.display_name:
                    self.db_handler.update_prod_task(task, New_Progress.SKIPPED)
                    continue
                case New_PageUILayout.VARIANT.display_name:
                    record = crawler.crawl_variant_prod_info(task.id, task.category)
                case _:
                    record = crawler.crawl_prod_info(task.id, task.category)
            self.db_handler.insert_prod_record(record)
            self.db_handler.update_prod_task(task, New_Progress.DONE)
        return
    
    def parse_records(self) -> None:
        ### NULL METHOD
        return
    
    def create_map_tasks(self, is_overwriting: bool = False) -> None:
        handler = New_MapHandler()
        # # check map tasks if it's exiested -> do nothing
        map_tasks = self.db_handler.query_map_tasks(New_DataSource.bb)
        if len(map_tasks) > 0:
            print(f"[{TimeHandler.current_time()}] Map tasks for BestBuy are already existed.")
            return
        # check map file result if it's existed -> load map result file and create map tasks
        if handler.is_file_existed(handler.map_result_file_name):
            prod_records = self.db_handler.query_prod_records_with_category()
            new_map_tasks = handler.create_map_tasks(prod_records)
            self.db_handler.insert_map_tasks(new_map_tasks)
            self.db_handler.update_map_tasks()
            return
        # check map file if it's existed -> create map file
        if is_overwriting or (not handler.is_file_existed(handler.map_file_name)):
            print(f"[{TimeHandler.current_time()}] Checking if it is ready to create map tasks for BestBuy.")
            check_points = [
                handler.is_having_prod_records, 
                handler.is_no_duplicated_prod_records, 
                handler.is_all_prod_records_with_upc, 
            ]
            data = [
                self.db_handler.query_prod_records(), 
                self.db_handler.query_duplicated_sku_prod_records(), 
                self.db_handler.query_no_upc_prod_records(), 
            ]
            try:
                for (check, d) in zip(check_points, data):
                    (is_pass, warning) = check(d)
                    if not is_pass:
                        raise(warning)
                records = self.db_handler.query_prod_records()
                handler.create_map_file(records)
                print(f"[{TimeHandler.current_time()}] Map file for BestBuy is created. Please upload to ASINScope and tans UPC to ASIN.")
            except Exception as e:
                print(e)
        return
    
    def crawl_map_tasks(self) -> None:
        ### NULL METHOD
        return



if __name__ == "__main__":
    crawler = BBCrawler()
    crawler.create_tasks()
    crawler.crawl_tasks()
    crawler.parse_records()
    crawler.create_map_tasks()
    crawler.crawl_map_tasks()