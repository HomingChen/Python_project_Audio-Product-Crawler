import time

from app.config.browser import set_chrom_driver
from app.config.databaseManager import DatabaseManager
from app.siteAmzCrawler.handlers import New_BlockHandler, New_DatabaseHandler, New_ProductPageHandler, New_ProgressValidator
from app.siteAmzCrawler.handlers import AmzProdHandler, AmzRevHandler, AmzRevPageURLHandler, BlockHandler, MapHandler, RatingStar
from app.siteAmzCrawler.schema import Progress
from models.amzTables import AmzProdTask, AmzRevTask



class AmzProdCrawler:
    def __init__(self, db_manager: DatabaseManager = None) -> None:
        self.driver = set_chrom_driver(
            cookie_path="cookies_25-05-01_May-00.pkl", 
            cookie_domain="https://www.amazon.com/"
        )
        self.block_handler = New_BlockHandler(driver=self.driver)
        self.crawler = New_ProductPageHandler(self.driver)
        self.db_handler = (New_DatabaseHandler(db_manager) if db_manager
                           else New_DatabaseHandler(DatabaseManager()))
        self.validator = New_ProgressValidator(db_manager)
        return

    def create_tasks(self) -> None:
        if self.validator.has_tasks()[0]:
            return
        asins = self.db_handler.query_asins_fm_map_tasks()
        tasks = self.crawler.create_amz_prod_tasks(asins)
        self.db_handler.insert_prod_tasks(tasks)
        return
    
    def crawl_tasks(self) -> None:
        (should_crawl, tasks) = self.validator.has_tasks(progress=Progress.NEW)
        if not should_crawl:
            return
        for task in tasks:
            (record, updated_task) = self.crawler.crawl_prod_info(task)
            if record:
                self.db_handler.insert_prod_record(record)
            self.db_handler.update_prod_task(updated_task)
        return
    
    def parse_record(self) -> None:
        ### NULL METHOD
        return
    
    def create_map_task(self) -> None:
        ### NULL METHOD
        return
    
    def crawl_map_task(self) -> None:
        ### NULL METHOD
        return



class AmzRevCrawler:
    def __init__(self):
        pass
    
    def create_tasks(self) -> None:
        return
    
    def crawl_tasks(self) -> None:
        return
    
    def parse_record(self) -> None:
        ### NULL METHOD
        return
    
    def create_map_task(self) -> None:
        ### NULL METHOD
        return
    
    def crawl_map_task(self) -> None:
        ### NULL METHOD
        return
    


class Crawler:
    def __init__(self) -> None:
        self.driver = set_chrom_driver(
            cookie_path="cookies_25-05-01_May-00.pkl", 
            cookie_domain="https://www.amazon.com/"
        )
        self.block_handler = BlockHandler(driver=self.driver)
        return
    
    def crawl_amz_products(self) -> None:
        prod_handler = AmzProdHandler(self.driver)
        tasks: list[AmzProdTask] = prod_handler.query_tasks()
        for task in tasks:
            self.driver.get(task.url)
            time.sleep(3)
            self.block_handler.check_if_blocked_by_captcha()
            if not self.block_handler.is_page_found(task.asin):
                task.progress = Progress.skipped
                prod_handler.update_task(task, None)
                continue
            record = prod_handler.crawl_prod_info(task)
            task.progress = Progress.done
            prod_handler.update_task(task, record)      # The record needs to be updated before inserted, 
            prod_handler.insert_record(task, record)    # or the record will be deleted due to database session commited.
        return
    
    def update_map_tasks(self) -> None:
        map_handler = MapHandler()
        map_handler.update_amz_info_in_map_tasks()
        return
    
    def crawl_amz_reviews(self) -> None:
        
        rev_handler = AmzRevHandler(self.driver)
        rev_handler.update_last_review_asin()
        tasks: list[AmzRevTask] = rev_handler.query_tasks()
        
        for task in tasks:
            self.driver.get(task.url)
            time.sleep(3)
            self.block_handler.check_if_blocked_by_captcha()
            
            if not self.block_handler.is_page_found(task.asin):
                task.progress = Progress.skipped
                task.notes = {
                    "label": "skipped_reason", 
                    "content": "can not find the page"
                }
                rev_handler.update_task(task)
                continue
            
            # pre-setting urls with rating & review counts
            url_handler = AmzRevPageURLHandler(task)
            all_counts = rev_handler.crawl_rating_and_review_counts()
            # It's possible to make a rating without leaving any review, 
            # but a review must has a rating. 
            if all_counts.get("rating_cnt") == 0:
                task.progress = Progress.done
                task.notes = [
                    {
                        "label": "no_revivew_record", 
                        "content": "no review record"
                    }, 
                    {
                        "label": "no_rating_record", 
                        "content": "no rating record"
                    }
                ]
                rev_handler.update_task(task)
            elif all_counts.get("review_cnt") == 0:
                task.progress = Progress.cwl_amz_rev
                task.notes = {
                    "label": "no_revivew_record", 
                    "content": "no review record"
                }
                rev_handler.update_task(task)
            else:
                review_urls = url_handler.create_review_urls(
                    all_counts.get("review_cnt")
                )

            # reviews
            if task.progress == Progress.new:
                for url in review_urls:
                    self.driver.get(url)
                    rev_records, is_reached = rev_handler.crawl_reviews(task)
                    rev_handler.insert_rev_records(rev_records)
                    if is_reached:
                        break
                task.progress = Progress.cwl_amz_rev
                rev_handler.update_task(task)

            # rating
            if task.progress == Progress.cwl_amz_rev:
                rating = {}
                rating[RatingStar.all] = all_counts
                rating_stars = [
                    RatingStar.five_star, 
                    RatingStar.four_star, 
                    RatingStar.three_star, 
                    RatingStar.two_star, 
                    RatingStar.one_star
                ]
                for star in rating_stars:
                    self.driver.get(
                        url_handler.create_rating_and_review_counts_url(star)
                    )
                    rating[star] = rev_handler.crawl_rating_and_review_counts()
                rev_handler.insert_rat_record(task, rating)
                task.progress = Progress.done
                rev_handler.update_task(task)
        
        return



if __name__ == "__main__":
    crawler = Crawler()
    crawler.crawl_amz_products()
    crawler.update_map_tasks()
    # crawler.crawl_amz_reviews()