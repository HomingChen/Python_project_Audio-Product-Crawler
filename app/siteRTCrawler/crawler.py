from app.config.browser import set_chrom_driver
from app.config.databaseManager import DatabaseManager
from app.siteBBCrawler.handlers import BlockHandler as BBBlockHandler
from app.siteRTCrawler.handlers import Progress, RTINGSRequester, DatabaseHandler
from app.siteRTCrawler.schema import Category


class RTCrawler:
    def __init__(self, db_manager: DatabaseManager = None) -> None:
        self.db_handler = (DatabaseHandler(db_manager) if db_manager
                           else DatabaseHandler(DatabaseManager()))
        self.crawler = RTINGSRequester()
        return

    def create_tasks(self) -> None:
        for category in Category:
            tasks = self.db_handler.query_tbltool_tasks(category=category)
            if len(tasks) > 0:
                continue
            (task, columns) = self.crawler.create_tbltool_task(
                category.display_name)
            id = self.db_handler.insert_tbltool_task(task)
            self.db_handler.insert_tbltool_records(
                record=None, task_id=id, columns=columns)
            task.id = id
            self.db_handler.update_tbltool_task(
                task=task, next_progress=Progress.CRAWL_TBLTOOL_PRODUCT_COLUMN)
        return

    def crawl_tasks(self) -> None:
        tasks = self.db_handler.query_tbltool_tasks(progresses=[
            Progress.CRAWL_TBLTOOL_PRODUCT_COLUMN, 
            Progress.CRAWL_TBLTOOL_PRICE_COLUMN, 
            Progress.CRAWL_TBLTOOL_RATING_COLUMN, # will crawl with orig_id
            Progress.CRAWL_TBLTOOL_TEST_COLUMN,   # will crawl with orig_id
        ])
        if len(tasks) == 0:
            return
        else:
            for task in tasks:
                while task.progress != Progress.PARSE_SPEC_DATA.display_name:
                    (records, orig_id) = self.crawler.crawl_tbltool_task(task)
                    self.db_handler.insert_tbltool_records(records)
                    self.db_handler.update_tbltool_task(
                        task=task, crawled_orig_id=orig_id)
            return

    def parse_records(self) -> None:
        tasks = self.db_handler.query_tbltool_tasks(progresses=[
            Progress.PARSE_SPEC_DATA,
            Progress.PARSE_PRODUCTS,
        ])
        if len(tasks) == 0:
            return
        else:
            for task in tasks:
                while task.progress != Progress.CREATE_MAP_TASKS.display_name:
                    match task.progress:
                        case Progress.PARSE_SPEC_DATA.display_name:
                            self.db_handler.insert_spec_col_record(
                                task.id, task.category)
                            self.db_handler.update_tbltool_task(task=task)
                        case Progress.PARSE_PRODUCTS.display_name:
                            self.db_handler.insert_prod_record(
                                task.id, task.category)
                            self.db_handler.update_bb_category_in_prod_record(
                                task.id, task.category)
                            self.db_handler.update_selected_specs_in_prod_record(
                                task.id)
                            self.db_handler.update_tbltool_task(task=task)
            return

    def create_map_tasks(self) -> None:
        tasks = self.db_handler.query_tbltool_tasks(
            progresses=Progress.CREATE_MAP_TASKS)
        if len(tasks) == 0:
            return
        else:
            for task in tasks:
                self.db_handler.insert_map_tasks(task.id)
                self.db_handler.update_category_in_map_tasks(task.id)
                self.db_handler.update_tbltool_task(task=task)
        return

    def crawl_map_tasks(self) -> None:
        (tasks, pending_update) = self.db_handler.query_map_tasks()
        if len(tasks) > 0:
            driver = set_chrom_driver()
            bb_blockHandler = BBBlockHandler(driver)
            bb_blockHandler.select_service_country()
        while len(tasks) > 0:
            try:
                update_data = []
                for task in tasks:
                    data = self.crawler.crawl_map_task(
                        task, pending_update, driver)
                    update_data.extend(data)
                    if len(update_data) >= 20:
                        raise ValueError
            except ValueError:
                pass
            except Exception as e:
                print(e)
            finally:
                self.db_handler.update_map_tasks(update_data)
                (tasks, pending_update) = self.db_handler.query_map_tasks()
        return



if __name__ == "__main__":
    crawler = RTCrawler()
    crawler.create_tasks()
    crawler.crawl_tasks()
    crawler.parse_records()
    crawler.create_map_tasks()
    crawler.crawl_map_tasks()