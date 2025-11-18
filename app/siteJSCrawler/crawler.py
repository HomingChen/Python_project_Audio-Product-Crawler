


from app.siteJSCrawler.handlers import JSRequester, JSResponseHandler, JSHandler, MapHandler

from models.jsTables import JSTask


class Crawler:
    def __init__(self) -> None:
        self.requester = JSRequester()
        self.js_handler = JSHandler()
        pass

    def update_new_tasks_dates(self) -> None:
        if not self.js_handler.check_if_exist_new_tasks_with_null_dates():
            return
        self.js_handler.update_dates_of_new_tasks()
        return

    def crawl_tasks(self) -> None:
        tasks: list[JSTask] = self.js_handler.query_js_tasks()
        for task in tasks:
            raw_response = self.requester.request_sales_estimates(
                task.asin, task.start_date, task.end_date
            )
            response = JSResponseHandler(raw_response)
            if response.result:
                self.js_handler.insert_js_records(response.data)
            self.js_handler.update_js_task(task, response)
        return
    
    def update_map_tasks(self) -> None:
        map_handler = MapHandler()
        map_handler.update_js_info_in_map_tasks()
        return



if __name__ == "__main__":
    crawler = Crawler()
    crawler.update_new_tasks_dates()
    crawler.crawl_tasks()
    crawler.update_map_tasks()