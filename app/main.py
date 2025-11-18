from app.config.databaseManager import DatabaseManager
from app.config.browser import set_chrom_driver
from app.siteAmzCrawler.crawler import AmzProdCrawler
from app.siteBBCrawler.crawler import BBCrawler
from app.siteJSCrawler.crawler import JSCrawler
from app.siteRTCrawler.crawler import RTCrawler
from app.mapManager.manager import MapManager
from app.dashboardManager.manager import DashboardManager



def main():
    print("Hello from patpat-data-application!")


if __name__ == "__main__":
    # crawling data
    db_manager = DatabaseManager()
    browser_driver = set_chrom_driver()
    crawlers = [
        RTCrawler(db_manager=db_manager), 
        BBCrawler(db_manager=db_manager, driver=browser_driver), 
        AmzProdCrawler(db_manager=db_manager), 
        # JSCrawler()
    ]
    for crawler in crawlers:
        crawler.create_tasks()
        crawler.crawl_tasks()
        crawler.create_map_tasks()
        crawler.crawl_map_tasks()
    # # summarizing crawled data
    # map_manager = MapManager()
    # map_manager.create_map_records()
    # # creating dashboard data
    # dsb_manager = DashboardManager()
    # dsb_manager.create_tasks()
    # dsb_manager.create_monthly_trends()
    # dsb_manager.create_revenue_shares()
    # dsb_manager.create_revenue_of_price_ranges()
    # dsb_manager.create_top_10()