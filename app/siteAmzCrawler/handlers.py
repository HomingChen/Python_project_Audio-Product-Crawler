import json
import re

from bs4 import BeautifulSoup, Tag
from datetime import datetime
from selenium.webdriver.common.by import By
from selenium.webdriver.chrome.webdriver import WebDriver
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.wait import WebDriverWait
from sqlalchemy.sql import Select, select, update, and_, or_, func
from time import sleep

from app.config.databaseManager import DatabaseManager
from app.config.timeHandler import TimeHandler
from app.siteAmzCrawler.schema import Progress, NotesHandler, SQLStatement
from models.amzTables import AmzProdTask, AmzProdRecord, AmzRevTask, AmzRevCntRecord, AmzRevRecord
from models.mapTables import MapTask



class ProdType:
    product = "product"
    no_specs = "no specs"



class ReviewerType:
    purchased = "purchased" # verified purchased
    sponsored = "sponsored" # amazon vine (review with free priduct: https://www.amazon.com/vine/about?ie=UTF8)



class RatingStar:
    all = "all_stars"
    five_star = "five_star"
    four_star = "four_star"
    three_star = "three_star"
    two_star = "two_star"
    one_star = "one_star"



# class BlockHandler:
#     def __init__(self, driver: WebDriver) -> None:
#         self.driver = driver
#         return
    
#     def check_if_blocked_by_captcha(self) -> None:
#         soup = BeautifulSoup(self.driver.page_source, "html.parser")
#         while soup.select_one("form[action='/errors/validateCaptcha']"):
#             print((f"[{TimeHandler.current_time()}] get blocked by CAPTCHA! "
#                    f"Please check the browser MANUALLY."))
#             sleep(30)
#             soup = BeautifulSoup(self.driver.page_source, "html.parser")
#         return
    
#     def is_page_found(self, asin: str = None) -> bool:
#         soup = BeautifulSoup(self.driver.page_source, "html.parser")
#         dog_img = soup.find("img", id="d")
#         if dog_img:
#             print(
#                 f"[{TimeHandler.current_time()}] can not find the product ", 
#                 end="" if asin else "\n"
#             )
#             if asin:
#                print(f"with asin={asin}")
#             return False 
#         return True
    


class New_BlockHandler:
    def __init__(self, driver: WebDriver) -> None:
        self.driver = driver
        return
    
    def check_if_blocked_by_captcha(self) -> None:
        soup = BeautifulSoup(self.driver.page_source, "html.parser")
        while soup.select_one("form[action='/errors/validateCaptcha']"):
            print((f"[{TimeHandler.current_time()}] get blocked by CAPTCHA! "
                   f"Please check the browser MANUALLY."))
            sleep(30)
            soup = BeautifulSoup(self.driver.page_source, "html.parser")
        return
    
    def is_page_found(self, task: AmzProdTask) -> bool:
        soup = BeautifulSoup(self.driver.page_source, "html.parser")
        dog_img = soup.find("img", id="d")
        if dog_img:
            print(
                f"[{TimeHandler.current_time()}] can not find the product ", 
                f"with asin={task.asin} for task id={task.id}"
            )
            return False 
        return True
    
    def is_page_been_redirected(self, task_asin: str) -> tuple[bool, str]:
        url = self.driver.current_url
        patterns = [
            r"\/dp\/([A-Z0-9]+)", 
            r"\/gp\/product\/([A-Z0-9]+)\?"
        ]
        for pattern in patterns:
            result = re.search(pattern, url)
            if result:
                current_asin = result.group(1)
                break
        is_redirected = False if task_asin==current_asin else True
        return (is_redirected, current_asin)



class New_DatabaseHandler:
    def __init__(self, db_manager: DatabaseManager) -> None:
        self.db_manager = db_manager
        return
    
    def query_asins_fm_map_tasks(self) -> list[tuple[int, str, str, str]]:
        query_stmt = SQLStatement.query_asins_fm_map_tasks()
        tasks = self.db_manager.query_records(query_stmt)
        return tasks
    
    def query_prod_tasks(self, progress: Progress = None) -> list[AmzProdTask]:
        query_stmt = SQLStatement.query_prod_tasks(progress)
        tasks = self.db_manager.query_records(query_stmt)
        return tasks
    
    def insert_prod_tasks(self, tasks: list[AmzProdTask]) -> None:
        self.db_manager.insert_records(tasks)
        return
    
    def insert_prod_record(self, record: AmzProdRecord) -> None:
        self.db_manager.insert_records(record)
        return
    
    def update_prod_task(self, updated_tasks: list[dict]) -> None:
        update_stmt = SQLStatement.update_prod_task()
        self.db_manager.update_records(update_stmt, updated_tasks)
        return



class New_ProductPageHandler:
    def __init__(self, driver: WebDriver) -> None:
        self.driver = driver
        self.block_handler = New_BlockHandler(driver)
        return
    
    def create_amz_prod_tasks(self, asins: list[int, str, str, str, str]) -> list[AmzProdTask]:
        tasks = []
        for (map_task_id, category, asin, url) in asins:
            tasks.append(AmzProdTask(
                category=category, map_task_id=map_task_id, asin=asin, url=url
            ))
        return tasks

    def crawl_prod_info(self, task: AmzProdTask) -> tuple[AmzProdRecord | None, dict]:
        self.driver.get(task.url)
        sleep(1)
        # check is blocked by captcha?
        self.block_handler.check_if_blocked_by_captcha()
        # check is page found?
        if not self.block_handler.is_page_found(task):
            updated_task = {
                "id": task.id, 
                "update_time": datetime.now(),
                "progress": Progress.SKIPPED.display_name, 
                "notes": (NotesHandler.skipped_for_page_not_found()
                          .serialized_dict)
            }
            return (None, updated_task)
        # check is redirect?
        (is_redirected, current_asin) = self.block_handler.is_page_been_redirected(task.asin)
        if is_redirected:
            updated_task = {
                "id": task.id, 
                "update_time": datetime.now(),
                "progress": Progress.SKIPPED.display_name, 
                "notes": (NotesHandler.skipped_for_been_redirected(current_asin)
                          .serialized_dict)
            }
            return (None, updated_task)
        # parse info
        soup = BeautifulSoup(self.driver.page_source, "html.parser")
        title = self._parse_title(soup)
        url = self.driver.current_url
        images = self._parse_images(soup)
        (price, is_available) = self._parse_price_and_availability(soup)
        (rating, reviews) = self._parse_rating_and_reviews(soup)
        (has_specs, specs, effecive_spec_selectors) = self._parse_specs(soup)
        type_ = ProdType.product if has_specs else ProdType.no_specs
        specs.update({
            "price": price, 
            "is_available": is_available, 
            "rating": rating, 
            "reviews": reviews, 
        })
        # summarize as a record
        record = AmzProdRecord(
            task_id=task.id, 
            asin=specs.get("asin", current_asin), 
            type=type_, 
            brand=specs.get("brand", "not_found"), 
            title=title, 
            url=url, 
            images=images, 
            specs=specs
        )
        updated_task = {
            "id": task.id, 
            "update_time": datetime.now(),
            "progress": Progress.DONE.display_name, 
            "notes": NotesHandler.effective_spec_selectors(effecive_spec_selectors).update_to_raw_notes(task.notes)
        }
        return (record, updated_task)
    
    def _parse_title(self, soup: BeautifulSoup) -> str | None:
        title = soup.find("span", id="productTitle").get_text().strip()
        return title
    
    def _parse_images(self, soup: BeautifulSoup) -> list[str]:
        images = []
        containers = soup.select("div#altImages img")
        for container in containers[0:5]:
            img = container["src"]
            pattern = r"\._([A-Z0-9,_]*)_\.jpg"
            regexp = re.search(pattern, img)
            if not regexp:
                continue
            size = regexp.group(1)
            img = img.replace(size, "AC_SX750")
            images.append(img)
        return images
    
    def _parse_price_and_availability(self, soup: BeautifulSoup) -> tuple[str | None, bool]:
        has_price = soup.select_one("div#corePriceDisplay_desktop_feature_div span.aok-offscreen")
        price = (has_price.get_text().strip().replace("$", "").replace(",", "") 
                 if has_price else None)
        is_available = True if has_price else False
        return (price, is_available)

    def _parse_rating_and_reviews(self, soup: BeautifulSoup) -> tuple[int | None, int | None]:
        # rating
        rating_elmt = soup.select_one("span#acrPopover")
        if not rating_elmt:
            rating = None
        else:
            rating_title = rating_elmt.get("title").strip()
            rating_pattern = r"([0-5].[0-9]) out of 5 stars"
            rating_str = re.search(rating_pattern, rating_title).group(1)
            rating = int(rating_str.replace(".", ""))
        # reviews
        reviews_elmt = soup.select_one("span#acrCustomerReviewText")
        if not reviews_elmt:
            reviews = None
        else:
            reviews_text = reviews_elmt.get_text().strip()
            reviews_pattern = r"([0-9,]+)"
            reviews_str = re.search(reviews_pattern, reviews_text).group(1)
            reviews = int(reviews_str.replace(".", "").replace(",", ""))
        return (rating, reviews)

    def _parse_specs(self, soup: BeautifulSoup) -> tuple[bool, dict, list[str]]:
        specs = {
            "is_available": False, 
            "price": None, 
            "rating": None, 
            "reviews": None
        }
        effective_selectors = []
        overview_table = {
            "selector_type": "overview", 
            "rows_selector": "table.a-normal.a-spacing-micro tr", 
            "key_selector": "td:nth-child(1)", 
            "value_selector": "td:nth-child(2)", 
            "value_replacement": [("\u200e", "")]
        }
        details_expand_type_table = {
            "selector_type": "details_expand_type", 
            "rows_selector": "table.prodDetTable>tbody>tr", 
            "key_selector": "th", 
            "value_selector": "td", 
            "value_replacement": [("\u200e", "")]
        }
        # details_bullet_type_table = {
        #     "selector_type": "details_bullet_type", 
        #     "rows_selector": "div#detailBullets_feature_div>ul>li>span", 
        #     "key_selector": "", 
        #     "value_selector": "", 
        #     "value_replacement": []
        # }
        spec_tables = [overview_table, details_expand_type_table]
        for table in spec_tables:
            rows = soup.select(table["rows_selector"])
            if len(rows)>0:
                effective_selectors.append(table["selector_type"])
            for row in rows:
                key = row.select_one(table["key_selector"]).get_text().strip().lower()
                value = row.select_one(table["value_selector"]).get_text().strip()
                if len(table["value_replacement"])>0:
                    for (old, new) in table["value_replacement"]:
                        value.replace(old, new)
                specs[key] = value
        has_specs = True if len(specs)>4 else False
        return (has_specs, specs, effective_selectors)



class New_ProgressValidator:
    def __init__(self, db_manager: DatabaseManager) -> None:
        self.db_manager = db_manager
        return
    
    def has_tasks(self, progress: Progress = None) -> tuple[bool, list[AmzProdTask] | None]:
        query_stmt = SQLStatement.query_prod_tasks(progress)
        tasks = self.db_manager.query_records(query_stmt)
        if len(tasks) == 0:
            return (False, None)
        return (True, tasks)



# class AmzProductParser:
#     def __init__(self, soup: BeautifulSoup) -> None:
#         self.soup = soup
#         return
    
#     def parse_title(self) -> str | None:
#         title = self.soup.find("span", id="productTitle").get_text().strip()
#         return title
        
#     def parse_images(self) -> list[str]:
#         images = []
#         containers = self.soup.select("div#altImages img")
#         for container in containers[0:5]:
#             img = container["src"]
#             pattern = r"\._([A-Z0-9,_]*)_\.jpg"
#             regexp = re.search(pattern, img)
#             if not regexp:
#                 continue
#             size = regexp.group(1)
#             img = img.replace(size, "AC_SX750")
#             images.append(img)
#         return images
    
#     def parse_stock_and_price(self) -> tuple[bool, int | None]:
#         if len(self.soup.select("div#apex_desktop_newAccordionRow span.a-price-symbol")) > 0:
#             price_whole = (self.soup
#                            .select_one("div#apex_desktop_newAccordionRow span.a-price-whole")
#                            .get_text().strip().replace(",", "").replace(".", ""))
#             price_fraction = (self.soup
#                               .select_one("div#apex_desktop_newAccordionRow span.a-price-fraction")
#                               .get_text().strip())
#             price = int(price_whole + price_fraction)
#             return (True, price)
#         else:
#             return (False, None)
    
#     def parse_rating_and_reviews(self) -> tuple[int | None, int | None]:
#         rating_elmt = self.soup.select_one("span#acrPopover")
#         if not rating_elmt:
#             rating = None
#         else:
#             rating_title = rating_elmt.get("title").strip()
#             rating_pattern = r"([0-5].[0-9]) out of 5 stars"
#             rating_str = re.search(rating_pattern, rating_title).group(1)
#             rating = int(rating_str.replace(".", ""))
#         reviews_elmt = self.soup.select_one("span#acrCustomerReviewText")
#         if not reviews_elmt:
#             reviews = None
#         else:
#             reviews_text = reviews_elmt.get_text().strip()
#             reviews_pattern = r"([0-9,]+)"
#             reviews_str = re.search(reviews_pattern, reviews_text).group(1)
#             reviews = int(reviews_str.replace(".", "").replace(",", ""))
#         return (rating, reviews)

#     def parse_specs(self) -> tuple[bool, dict]:

#         specs = {}

#         # other information: parsing the info outside the specs table 
#         # but might be used in the future
#         (is_available, price) = self.parse_stock_and_price()
#         specs["is_available"] = is_available
#         specs["price"] = price
#         (rating, reviews) = self.parse_rating_and_reviews()
#         specs["rating"] = rating
#         specs["reviews"] = reviews
        
#         # overview table: the info near the product title, price, or images
#         # usually no id or other specific attribute besides class name
#         overview_table = self.soup.find("table", class_="a-normal a-spacing-micro")
#         if overview_table != None:
#             overview_table_rows = overview_table.find_all("tr")
#             for row in overview_table_rows:
#                 column = row.find_all("td")
#                 key = column[0].get_text().strip().lower()
#                 value = column[1].get_text().strip().replace("\u200e", "")
#                 specs[key] = value
        
#         # old version (after 2025-07-01)
#         # # details table: the info in the middle page
#         # # usually with id like productDetails_detailBullets_sections1, productDetails_techSpec_section_1
#         # details_tables = self.soup.find_all("table", id=re.compile("productDetails_"))
#         # if len(details_tables) > 0:
#         #     for details_table in details_tables:
#         #         details_table_rows = details_table.find_all("tr")
#         #         if len(details_table_rows)==0:
#         #             continue
#         #         else:
#         #             for row in details_table_rows:
#         #                 key = row.th.get_text().strip().strip("\u200e").lower()
#         #                 value = row.td.get_text().strip().strip("\u200e")
#         #                 specs[key] = value
#         #     # return (True, specs)
        
#         # details in bullets style: the info in the middle page
#         details_bullets = self.soup.select("div#detailBullets_feature_div>ul>li>span")
#         if len(details_bullets) > 0:
#             for bullet in details_bullets:
#                 key_text = bullet.select_one("span:nth-child(1)").get_text().strip().lower()
#                 key_pattern = r"^([a-z ]+)\n?"
#                 key = re.search(key_pattern, key_text).group(1)
#                 value_elements = bullet.select("span:nth-child(2)")
#                 if len(value_elements) == 0:
#                     value = bullet.get_text().strip().replace("\u200e", "")
#                 else:
#                     value = value_elements[0].get_text().strip()
#                 specs[key] = value
#             return (True, specs)
        
#         # prodDetails: new specs sice 2025-07-01
#         details_expanders_table_rows = self.soup.select("table.prodDetTable>tbody>tr")
#         if len(details_expanders_table_rows) == 0:
#             return (False, specs)
#         else:
#             for row in details_expanders_table_rows:
#                 key = row.select_one("th").get_text().strip().lower()
#                 value = row.select_one("td").get_text().strip().replace("\u200e", "")
#                 specs[key] = value
#             return (True, specs)



# class AmzProdHandler:
#     def __init__(self, driver: WebDriver) -> None:
#         self.driver = driver
#         self.db_handler = DatabaseHandler()
#         return

#     def query_tasks(self) -> list[AmzProdTask]:
#         query_stmt = (select(AmzProdTask)
#                       .where(and_(
#                           AmzProdTask.create_time>=TimeHandler.start_date(), 
#                           AmzProdTask.progress==Progress.new
#                       )))
#         tasks = self.db_handler.query_records(query_stmt)
#         print((f"[{TimeHandler.current_time()}] Found {len(tasks)} new tasks "
#                f"for crawling amazon product"))
#         return tasks
    
#     def crawl_prod_info(self, task: AmzProdTask) -> AmzProdRecord:
#         # waiting for completing loading
#         asin_xpath = ("//table[contains(@class, 'prodDetTable')]"
#                       "//th[contains(text(), 'ASIN')]")
#         # old version (after 2025-07-01))
#         # asin_xpath = ("//table[contains(@id, 'productDetails_')]"
#         #               "//th[contains(text(), 'ASIN')]")
#         try:
#             WebDriverWait(self.driver, 30).until(
#                 EC.presence_of_element_located((By.XPATH, asin_xpath))
#             )
#         except:
#             print((f"[{TimeHandler.current_time()}] Found a no specs product "
#                    f"with asin={task.asin}"))
#             # 下面的parse_specs()會把沒有規格的產品也當作是有規格的產品，因為有些產品的規格是空的!!!
#             # 所以下面的註解沒用...
#             # task.notes = json.dumps({
#             #     "label": "amz_prod_info", 
#             #     "content": "old version specs details"
#             # })

#         # parse info
#         soup = BeautifulSoup(self.driver.page_source, "html.parser")
#         parser = AmzProductParser(soup)
#         title = parser.parse_title()
#         url = self.driver.current_url
#         images = parser.parse_images()
#         (has_specs, specs) = parser.parse_specs()
#         # 這裡會把沒有規格的產品也當作是有規格的產品，因為有些產品的規格是空的!!!
#         type_ = ProdType.no_specs if not has_specs else ProdType.product
        
#         # create record
#         record = AmzProdRecord(
#             task_id=task.id, 
#             asin=specs.get("asin", self.get_asin_from_url(url)), 
#             type=type_, 
#             brand=specs.get("brand", "not_found"), 
#             title=title, 
#             url=url, 
#             images=images, 
#             specs=specs
#         )

#         return record
    
#     def get_asin_from_url(self, url: str) -> str:
#         patterns = [
#             r"\/dp\/([A-Z0-9]+)", 
#             r"\/gp\/product\/([A-Z0-9]+)\?"
#         ]
#         for pattern in patterns:
#             result = re.search(pattern, url)
#             if result:
#                 asin = result.group(1)
#                 return asin

#     def insert_record(self, task: AmzProdTask, record: AmzProdRecord) -> None:
#         if task.asin != record.asin:
#             return
#         self.db_handler.insert_records(record)
#         return
    
#     def update_task(self, task: AmzProdTask, record: AmzProdRecord | None) -> None:
#         if not record:
#             notes = json.dumps({
#                 "label": "skipped_reason", 
#                 "content": "can not find product page on Amazon"
#             })
#         elif task.asin != record.asin:
#             task.progress = Progress.skipped
#             notes = json.dumps({
#                 "label": "skipped_reason", 
#                 "content": (f"product page was forced to redirect to "
#                             f"ASIN={record.asin}")
#             })
#         elif record.type == ProdType.no_specs:
#             notes = json.dumps({
#                 "label": "amz_prod_info", 
#                 "content": "no specs details"
#             })
#         else:
#             notes = None
#         update_stmt = (
#                 update(AmzProdTask)
#                 .where(AmzProdTask.id==task.id)
#                 .values(
#                     update_time=datetime.now(), 
#                     progress=task.progress, 
#                     notes=notes
#                 )
#             )
#         self.db_handler.update_records(update_stmt)
#         print((f"[{TimeHandler.current_time()}] Updated an amazon task with "
#                f"asin={task.asin}, progress={task.progress}, notes={notes}"))
#         return



class New_ReviewPageHandler:
    def __init__(self):
        pass



class AmzReviewParser:
    def __init__(self, soup: BeautifulSoup):
        self.soup = soup
        return
    
    def parse_reviews(self) -> list[Tag]:
        review_tags = self.soup.select("div#cm_cr-review_list li.review")
        print((f"[{TimeHandler.current_time()}] Found {len(review_tags)} "
               f"reviews."))
        return review_tags
    
    def parse_asin(self) -> str:
        data: dict = json.loads(
            self.soup.select_one("span#cr-state-object").get("data-state")
        )
        asin = data["asin"]
        return asin
    
    def parse_review_asin(self, review_tag: Tag) -> str:
        review_asin = review_tag.get("id")
        return review_asin
    
    def parse_reviewer_url(self, review_tag: Tag) -> str:
        reviewer_tag = review_tag.select_one("a.a-profile")
        reviewer_url = reviewer_tag.get("href") if reviewer_tag else None
        return reviewer_url
        
    def parse_rating(self, review_tag: Tag) -> int:
        # The rating_string will be a string like "n.0 out of 5 stars" 
        # where n is ranged from 1 to 5. 
        # So just extract the first letter and that will be the rating.
        rating_string = (review_tag.select_one("i.review-rating>span")
                         .get_text().strip())
        rating = int(rating_string[0])
        return rating
    
    def parse_review_url_and_format_asin_and_short_review(
            self, review_tag: Tag
    ) -> dict[str, str, str]:
        # review_url & short_review
        review_url_tag = review_tag.select_one("a.review-title")
        if review_url_tag:
            review_url = review_url_tag.get("href").strip()
            short_review = (review_tag.select_one("a.review-title>span:last-child")
                            .get_text().strip())
            # for short review not written in English
            if short_review == "":
                css_selector = "a.review-title>span.cr-original-review-content"
                short_review = (review_tag.select_one(css_selector)
                                .get_text().strip())
        else:
            review_url = None
            short_review = (review_tag
                            .select_one("span.review-title>span:first-child")
                            .get_text().strip())

        # format_asin
        if review_url:
            asin_pattern = r"ASIN=([A-Z0-9]*)"
            format_asin = re.search(asin_pattern, review_url).group(1)
        else:
            try:
                css_selector = "div.review-format-strip>a:first-child"
                format_url = (review_tag.select_one(css_selector)
                              .get("href").strip())
                asin_pattern = r"product-reviews\/([A-Z0-9]*)[\/|\?]"
                format_asin = re.search(asin_pattern, format_url).group(1)
            except:
                # The exception includes: no format section, no format url in format section, or no format asin in format url
                format_asin = "no_info"

        return {
            "review_url":review_url, 
            "format_asin": format_asin, 
            "short_review": short_review
        }
        
    def parse_reviewer_country_and_review_date(
            self, review_tag: Tag
    ) -> dict[str, str]:
        country_and_date_str = (review_tag.select_one("span.review-date")
                                .get_text().strip())
        pattern = r"Reviewed in ([a-zA-Z ]*) on ([a-zA-Z0-9, ]*)"
        country_and_date_reg = re.search(pattern, country_and_date_str)
        country = country_and_date_reg.group(1)
        date_str = country_and_date_reg.group(2)
        date = datetime.strptime(date_str, "%B %d, %Y").strftime("%Y-%m-%d")
        return {"reviewer_country": country, "review_date": date}
    
    def parse_format_color_and_reviewer_type(
            self, review_tag: Tag
    ) -> dict[str, str]:
        
        tag: list[Tag] = review_tag.select("div.review-format-strip>a")
        if len(tag) == 0:
            return {"format_color": None, "reviewer_type": None}
        
        format = tag[0].get_text().strip()
        color_pattern = r"Color: ([a-zA-Z ]*)"
        color_reg = re.search(color_pattern, format)
        color = color_reg.group(1) if color_reg else None
        
        reviewer_type = tag[-1].get_text().strip()
        match reviewer_type:
            case "Verified Purchase":
                reviewer_type = ReviewerType.purchased
            case "What's this?":
                reviewer_type = ReviewerType.sponsored
            case _:
                reviewer_type = None
        
        return {"format_color": color, "reviewer_type": reviewer_type}
    
    def parse_long_review(self, review_tag: Tag) -> str:
        long_review = (review_tag.select_one("span.review-text-content")
                       .get_text().strip())
        return long_review
    
    def parse_videos(self, review_tag: Tag) -> list[str] | None:
        videos_elmts = review_tag.select("div.video-block video.vjs-tech")
        if len(videos_elmts) == 0:
            return None
        videos = [vdo.get("src") for vdo in videos_elmts]
        return videos
    
    def parse_images(self, review_tag: Tag) -> list[str] | None:
        images_tags = review_tag.select("div.review-image-tile-section img")
        if len(images_tags) == 0:
            return None
        images = [img.get("src").replace("._SY88.jpg", ".jpg") 
                  for img in images_tags[0:5]]
        return images
    
    def parse_helpful_votes(self, review_tag: Tag) -> int:
        votes_tags = review_tag.select("span.cr-vote-text")
        if len(votes_tags) == 0:
            return 0
        votes_str = (votes_tags[0].get_text().strip()
                     .split(" ")[0].replace(",", ""))
        # The votes_str will be like "n people found this helpful" 
        # or "One person found this helpful".
        match votes_str:
            case "One":
                votes = 1
            case _:
                votes = int(votes_str)
        return votes

    def parse_is_english(self, review_tag: Tag) -> bool:
        translate_btn = review_tag.select("div.cr-translate-this-review-section")
        return True if len(translate_btn) == 0 else False
    


class AmzRevPageURLHandler:
    def __init__(self, task: AmzRevTask):
        self.asin = task.asin
        self.is_descent = True if task.last_review_asin else False
        return

    def create_review_urls(self, review_count: int) -> list[str]:
        if review_count >= 100:
            pages=10
        else:
            pages, remainder = divmod(review_count, 10)
            if remainder > 0:
                pages += 1
        first_url = (f"https://www.amazon.com/dp/product-reviews/"
                     f"{self.asin}/ref=cm_cr_arp_d_viewopt_sr?"
                     f"sortBy=recent&"
                     f"reviewerType=all_reviews&"
                     f"filterByStar=all_star&"
                     f"formatType=current_format")
        urls = [first_url]
        if pages > 1:
            for page in range(2, pages+1):
                url = (f"https://www.amazon.com/dp/product-reviews/"
                    f"{self.asin}/ref=cm_cr_getr_d_paging_btm_next_{page}?"
                    f"sortBy=recent&"
                    f"reviewerType=all_reviews&"
                    f"filterByStar=all_star&"
                    f"formatType=current_format&"
                    f"pageNumber={page}")
                urls.append(url)
        if not self.is_descent:
            urls.reverse()
        return urls
    
    def create_rating_and_review_counts_url(self, star: RatingStar) -> str:
        url = (f"https://www.amazon.com/dp/product-reviews/"
               f"{self.asin}/ref=cm_cr_arp_d_viewopt_sr?"
               f"sortBy=recent&"
               f"reviewerType=all_reviews&"
               f"filterByStar={star}&"
               f"formatType=current_format")
        return url



class AmzRevHandler:
    def __init__(self, driver: WebDriver) -> None:
        self.driver = driver
        self.db_handler = DatabaseHandler()
        return
    
    def update_last_review_asin(self) -> None:
        reviews_with_rn_cte = (
            select(
                AmzRevRecord.asin, 
                AmzRevRecord.review_asin, 
                (func.row_number().over(
                    partition_by=AmzRevRecord.asin, 
                    order_by=(
                        AmzRevRecord.review_date.desc(), # If the lastest records are the same date, 
                        AmzRevRecord.create_time.asc()   # then select the earliest create_time as #1.
                    )
                ).label("rn"))
            )
        ).cte("reviews_with_rn")
        last_record_cte = (
            select(reviews_with_rn_cte).where(reviews_with_rn_cte.c.rn==1)
        ).cte("last_reviews_record")
        tasks_with_last_record_cte = (
            select(
                AmzRevTask.id, 
                AmzRevTask.asin, 
                last_record_cte.c.review_asin
            )
            .join(
                last_record_cte, 
                last_record_cte.c.asin==AmzRevTask.asin, 
                full=True
            )
        ).cte("review_tasks_with_last_record_cte")
        update_stmt = (
            update(AmzRevTask)
            .where(and_(
                AmzRevTask.asin==tasks_with_last_record_cte.c.asin, 
                AmzRevTask.progress==Progress.new
            ))
            .values(
                last_review_asin=tasks_with_last_record_cte.c.review_asin, 
            )
        )
        self.db_handler.update_records(update_stmt)
        return
    
    def query_tasks(self) -> list[AmzRevTask]:
        query_stmt = (select(AmzRevTask)
                      .where(and_(
                          AmzRevTask.create_time>=TimeHandler.start_date(), 
                          or_(
                              AmzRevTask.progress==Progress.new, 
                              AmzRevTask.progress==Progress.cwl_amz_rev, 
                          )
                      )))
        tasks = self.db_handler.query_records(query_stmt)
        print((f"[{TimeHandler.current_time()}] Found {len(tasks)} new tasks "
               f"for crawling amazon product"))
        return tasks
    
    def update_task(self, task: AmzRevTask) -> None:
        update_stmt = (
            update(AmzRevTask)
            .where(AmzRevTask.id==task.id)
            .values(
                update_time=datetime.now(), 
                progress=task.progress, 
                notes=json.dumps(task.notes)
            )
        )
        self.db_handler.update_records(update_stmt)
        print((f"[{TimeHandler.current_time()}] Updated an amazon review task "
               f"with asin={task.asin}, progress={task.progress}, "
               f"notes={task.notes}"))
        return
    
    def crawl_reviews(
            self, task: AmzRevTask
    ) -> tuple[list[AmzRevRecord], bool]:
        # waiting for completing loading
        WebDriverWait(self.driver, 30).until(
            EC.presence_of_element_located(
                (By.CSS_SELECTOR, "div#cm_cr-review_list span.review-text")
            )
        )

        # parse info
        records = []
        soup = BeautifulSoup(self.driver.page_source, "html.parser")
        parser = AmzReviewParser(soup)
        review_tags = parser.parse_reviews()
        is_reached = False
        for tag in review_tags:
            data_1 = parser.parse_reviewer_country_and_review_date(tag)
            data_2 = parser.parse_review_url_and_format_asin_and_short_review(tag)
            data_3 = parser.parse_format_color_and_reviewer_type(tag)
            parsed_data = {
                "task_id": task.id, 
                "asin": parser.parse_asin(), 
                "rating": parser.parse_rating(tag), 
                "review_date": data_1.get("review_date"), 
                "review_asin": parser.parse_review_asin(tag), 
                "review_url": data_2.get("review_url"), 
                "reviewer_url": parser.parse_reviewer_url(tag), 
                "reviewer_country": data_1.get("reviewer_country"), 
                "reviewer_type": data_3.get("reviewer_type"), 
                "format_asin": data_2.get("format_asin"), 
                "format_color": data_3.get("format_color"), 
                "short_review": data_2.get("short_review"), 
                "long_review": parser.parse_long_review(tag), 
                "images": parser.parse_images(tag), 
                "videos": parser.parse_videos(tag), 
                "helpful_votes": parser.parse_helpful_votes(tag), 
                "is_english": parser.parse_is_english(tag)
            }
            if parsed_data["review_asin"] == task.last_review_asin:
                is_reached = True
                print((f"[{TimeHandler.current_time()}] Has been reached "
                       f"the last review_asin! "))
                break
            records.append(AmzRevRecord(**parsed_data))
        
        return (records, is_reached)
    
    def insert_rev_records(self, records: list[AmzRevRecord]) -> None:
        self.db_handler.insert_records(records)
        return
    
    def crawl_rating_and_review_counts(self) -> dict:
        # waiting for completing loading
        rat_and_rev_cnts_elemt = WebDriverWait(self.driver, 30).until(
            EC.presence_of_element_located(
                (By.CSS_SELECTOR, "div#filter-info-section div.a-spacing-base")
            )
        )

        # parse info
        # old version
        # rat_and_rev_cnts_str = (rat_and_rev_cnts_elemt.text
        #                         .strip().replace(",", ""))
        # pattern = r"([0-9]*) total rating[s]* ([0-9]*) with review[s]*"
        # rating_cnt_str = re.search(pattern, rat_and_rev_cnts_str).group(1)
        # rating_cnt = int(rating_cnt_str)
        # review_cnt_str = re.search(pattern, rat_and_rev_cnts_str).group(2)
        # review_cnt = int(review_cnt_str)

        # new version
        reviews_filter_str = (rat_and_rev_cnts_elemt.text
                                .strip().replace(",", ""))
        pattern = r"([0-9,No]+) matching customer review[s]*"
        review_cnt_str = re.search(pattern, reviews_filter_str).group(1)
        if review_cnt_str == "No":
            review_cnt = 0
        else:
            review_cnt = int(review_cnt_str.replace(",", "").strip())
        ratings_summary_str = (self.driver
                               .find_element(By.CSS_SELECTOR, "div#cm_cr-product_info div.averageStarRatingNumerical span")
                               .text)
        pattern = r"([0-9,]+) global rating[s]*"
        rating_cnt_str = re.search(pattern, ratings_summary_str).group(1)
        rating_cnt = int(rating_cnt_str.replace(",", "").strip())

        return {"rating_cnt": rating_cnt, "review_cnt": review_cnt}

    def insert_rat_record(self, task: AmzRevTask, rating: dict) -> None:
        record = AmzRevCntRecord(
            task_id=task.id, 
            asin=task.asin, 
            rating_count=rating[RatingStar.all]["rating_cnt"], 
            rating_5star_count=rating[RatingStar.five_star]["rating_cnt"], 
            rating_4star_count=rating[RatingStar.four_star]["rating_cnt"], 
            rating_3star_count=rating[RatingStar.three_star]["rating_cnt"], 
            rating_2star_count=rating[RatingStar.two_star]["rating_cnt"], 
            rating_1star_count=rating[RatingStar.one_star]["rating_cnt"], 
            review_count=rating[RatingStar.all]["review_cnt"], 
            review_w_5star_count=rating[RatingStar.five_star]["review_cnt"], 
            review_w_4star_count=rating[RatingStar.four_star]["review_cnt"], 
            review_w_3star_count=rating[RatingStar.three_star]["review_cnt"], 
            review_w_2star_count=rating[RatingStar.two_star]["review_cnt"], 
            review_w_1star_count=rating[RatingStar.one_star]["review_cnt"]
        )
        self.db_handler.insert_records(record)
        return



class MapHandler:
    def __init__(self) -> None:
        self.db_handler = DatabaseHandler()
        return
    
    def update_amz_info_in_map_tasks(self) -> None:
        query_stm = (
            select(
                MapTask.id, 
                AmzProdRecord.images, 
                AmzProdRecord.rating, 
                AmzProdRecord.avail_date
            )
            .join(AmzProdRecord, and_(
                AmzProdRecord.asin==MapTask.asin, 
                AmzProdRecord.create_time>=TimeHandler.start_date(), 
                MapTask.asin!="not_found", 
                MapTask.create_time>=TimeHandler.start_date()
            ))
        )
        records = self.db_handler.query_records(query_stm, True)
        update_data = [
            {
                "id": id, 
                "amz_img": str(images).split(",")[0] if images else None, 
                "amz_rating": rating, 
                "amz_avail_date": avail_date
            }
            for id, images, rating, avail_date in records
        ]
        self.db_handler.update_records(update(MapTask), update_data)
        return