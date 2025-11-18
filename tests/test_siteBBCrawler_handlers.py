import pytest
import json

from enum import Enum
from pytest_postgresql import factories
from selenium.webdriver import Chrome
from selenium.webdriver.common.by import By
from sqlalchemy.types import Integer, String
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.sql import select
from time import sleep

from app.config.browser import set_chrom_driver
from app.config.databaseManager import Connection, DatabaseManager
from app.siteBBCrawler.handlers import BlockHandler, New_SearchPageHandler, New_ProductPageHandler, New_DatabaseHandler
from app.siteBBCrawler.schema import DOMAIN_NAME, New_Category, New_Progress, New_PageUILayout, New_ProductType, New_NotesHandler

from models.bbTables import ProdRecord, ProdTask



postgresql_proc = factories.postgresql_proc(port=8888)

@pytest.fixture(scope="function")
def db_handler(postgresql):
    connection = Connection(
        postgresql.info.user, 
        postgresql.info.password, 
        postgresql.info.host, 
        postgresql.info.port, 
        postgresql.info.dbname, 
    )
    db_handler = DatabaseManager(connection)
    yield db_handler
    connection.engine.dispose()

@pytest.fixture(scope="function")
def task_handler(db_handler: DatabaseManager) -> DatabaseManager:
    db_handler.create_table(ProdTask)
    db_handler.insert_records(ProdTask(
            category="test_category", 
            progress=New_Progress.NEW.display_name, 
            task_src="test_task_src", 
            data_src="test_data_src", 
            prod_sku="test_bsin", 
            url="test_url"
        ))
    return New_DatabaseHandler(db_handler)

@pytest.fixture(scope="function")
def record_handler(db_handler: DatabaseManager):
    db_handler.create_table(ProdTask)
    db_handler.insert_records(ProdTask(
            category="test_category", 
            progress=New_Progress.NEW.display_name, 
            task_src="test_task_src", 
            data_src="test_data_src", 
            prod_sku="test_bsin", 
            url="test_url"
        ))
    db_handler.create_table(ProdRecord)
    db_handler.insert_records(ProdRecord(
        task_id=1, 
        prod_sku="J7C5V6P4ZW", 
        prod_id="J7C5V6P4ZW", 
        type=New_ProductType.PRODUCT.display_name, 
        brand="BOSE", 
        title="Bose - SoundSport Free True Wireless In-Ear Earbuds - Black", 
        url="https://www.bestbuy.com/product/bose-soundsport-free-true-wireless-in-ear-earbuds-black/J7C5V6P4ZW", 
        images="url", 
        specs={"key": "value"}, 
    ))
    record_handler = New_DatabaseHandler(db_handler)
    return record_handler



class TestDatabaseHandler:
    def test_query_map_tasks(self):
        # !!!
        assert False

    def test_query_prod_tasks(self, task_handler: New_DatabaseHandler):
        query_results = [
            task_handler.query_prod_tasks(), 
            task_handler.query_prod_tasks(source="test_task_src"), 
            task_handler.query_prod_tasks(category="test_category"), 
            task_handler.query_prod_tasks(progress=New_Progress.NEW.display_name), 
        ]
        for result in query_results:
            assert len(result) == 1

    def test_query_prod_records(self):
        # !!!
        assert False

    def test_query_prod_records_with_category(self):
        # !!!
        assert False

    def test_query_duplicated_sku_prod_records(self):
        # !!!
        assert False

    def test_query_no_upc_prod_records(self):
        # !!!
        assert False

    def test_query_is_prod_sku_crawled(self, record_handler: New_DatabaseHandler):
        (is_duplicated, task_id) = record_handler.query_is_prod_sku_crawled("J7C5V6P4ZW")
        assert is_duplicated == True and task_id == 1

    def test_insert_prod_tasks(self):
        # !!!
        assert False

    def test_insert_prod_record(self, record_handler: New_DatabaseHandler):
        record_handler.insert_prod_record(ProdRecord(
            task_id=1, 
            prod_sku="test_prod_sku", 
            prod_id="test_prod_id", 
            type=New_ProductType.PRODUCT.display_name, 
            brand="test_brand", 
            title="test_title", 
            url="test_url", 
            images="test_img_url", 
            specs={"key": "value"}, 
        ))
        query_results: list[ProdRecord] = record_handler.db_manager.query_records(select(ProdRecord))
        assert len(query_results) == 2 and query_results[1].prod_sku == "test_prod_sku"

    def test_insert_map_tasks(self):
        # !!!
        assert False

    def test_update_prod_task(self, task_handler: New_DatabaseHandler):
        tests = [
            (New_Progress.DONE, None, New_Progress.DONE.display_name, New_Progress.DONE.display_name, None), 
            (New_Progress.SKIPPED, 1, New_Progress.SKIPPED.display_name, New_Progress.SKIPPED.display_name, New_NotesHandler.skipped_for_duplicated_task_id(1).__dict__), 
            (New_Progress.SKIPPED, None, New_Progress.SKIPPED.display_name, New_Progress.SKIPPED.display_name, New_NotesHandler.skipped_for_page_not_found().__dict__), 
        ]
        for (update_progress, task_id, filter_progress, assert_progress, notes) in tests:
            task = task_handler.query_prod_tasks()[0]
            task_handler.update_prod_task(task, update_progress, task_id)
            tasks = task_handler.query_prod_tasks(progress=filter_progress)
            assert len(tasks) == 1
            assert tasks[0].progress == assert_progress
            assert True if (tasks[0].notes==None) and (assert_progress==New_Progress.DONE.display_name) else json.loads(tasks[0].notes) == notes

    def test_update_duplicated_prod_tasks_as_skipped(self, task_handler: New_DatabaseHandler):
        task_handler.insert_prod_tasks(ProdTask(
            category="test_category", 
            progress=New_Progress.NEW.display_name, 
            task_src="test_task_src", 
            data_src="test_data_src", 
            prod_sku="test_bsin", 
            url="test_url"
        ))
        task_handler.insert_prod_tasks(ProdTask(
            category="test_category", 
            progress=New_Progress.NEW.display_name, 
            task_src="test_task_src", 
            data_src="test_data_src", 
            prod_sku="not_found", 
            url="test_url"
        ))
        task_handler.update_duplicated_prod_tasks_as_skipped()
        query_results: list[ProdTask] = task_handler.query_prod_tasks(progress=New_Progress.SKIPPED.display_name)
        assert len(query_results) == 1 and json.loads(query_results[0].notes) == New_NotesHandler.skipped_for_duplicated_sku().__dict__

    def test_update_map_tasks(self):
        # !!!
        assert False



# -----------------------------------------------------------------------------

@pytest.fixture(scope="module")
def driver() -> Chrome:
    return set_chrom_driver()

@pytest.fixture(scope="module")
def block_handler(driver):
    handler = BlockHandler(driver)
    yield handler



class TestBlockHandler:
    def test_select_service_country(self, block_handler: BlockHandler):
        block_handler.driver.get(f"https://{DOMAIN_NAME}")
        block_handler.select_service_country()
        current_url = block_handler.driver.current_url
        assert current_url == f"https://{DOMAIN_NAME}/?intl=nosplash"

    # def test__is_request_denied(self, block_handler: BlockHandler):
    #     # mock
    #     assert False

    # def test_check_request_access(self, block_handler: BlockHandler):
    #     # mock
    #     assert False

    # def test__is_page_blocked(self, block_handler: BlockHandler):
    #     # mock
    #     assert False

    # def test__close_page_blocker(self, block_handler: BlockHandler):
    #     # mock
    #     assert False
        
    # def test_check_page_unblocked(self, block_handler: BlockHandler):
    #     # mock
    #     assert False



# -----------------------------------------------------------------------------

@pytest.fixture(scope="class")
def search_page_handler(driver, block_handler: BlockHandler):
    handler = New_SearchPageHandler(driver, block_handler)
    handler.driver.get(f"https://{DOMAIN_NAME}")
    handler.block_handler.select_service_country()
    yield handler



class TestSearchPageHandler:
    @pytest.mark.run(order=1)
    def test_scroll_to_pagination(self, search_page_handler: New_SearchPageHandler):
        search_page_handler.driver.get(New_Category.ALL_HEADPHONES.url)
        search_page_handler.scroll_to_pagination()
        prod_selector = "ul.product-grid-view-container>li.product-list-item a.product-list-item-link"
        prod_elemts = search_page_handler.driver.find_elements(By.CSS_SELECTOR, prod_selector)
        assert len(prod_elemts) >= 18
    
    @pytest.mark.run(order=2)
    def test_crawl_search_results_info(self, search_page_handler: New_SearchPageHandler):
        prod_tasks = search_page_handler.crawl_search_results_info(category="test", page=1)
        assert len(prod_tasks) >= 18
    
    @pytest.mark.run(order=3)
    def test_check_if_next_page_btn_exists(self, search_page_handler: New_SearchPageHandler):
        (is_next, next_page_url) = search_page_handler.check_if_next_page_btn_exists(category_url=New_Category.ALL_HEADPHONES.url, page=1)
        assert (is_next, next_page_url) == (True, (f"https://{DOMAIN_NAME}/site/searchpage.jsp?"
                                                   f"browsedCategory=pcmcat144700050004&cp=2&id=pcat17071&"
                                                   f"st=categoryid%24pcmcat144700050004"))
        last_page = search_page_handler.driver.find_element(By.CSS_SELECTOR, "div.pagination-container>a:nth-last-child(2)").text
        search_page_handler.driver.get(next_page_url.replace("&cp=2&id=", f"&cp={last_page}&id="))
        (is_next, next_page_url) = search_page_handler.check_if_next_page_btn_exists(category_url=New_Category.ALL_HEADPHONES.url, page=int(last_page))
        assert (is_next, next_page_url) == (False, None)



# -----------------------------------------------------------------------------

@pytest.fixture(scope="class")
def product_page_handler(driver, block_handler: BlockHandler):
    handler = New_ProductPageHandler(driver, block_handler)
    handler.driver.get(f"https://{DOMAIN_NAME}")
    handler.block_handler.select_service_country()
    yield handler



class SampleProdRecord(ProdRecord):
    page_ui_layout: Mapped[str] = mapped_column(String(100), nullable=True)
    images_length: Mapped[int] = mapped_column(Integer, nullable=True)
    specs_length: Mapped[int] = mapped_column(Integer, nullable=True)
    selected_specs_length: Mapped[int] = mapped_column(Integer, nullable=True)
    
    def __init__(self, **kw):
        super().__init__(**kw)
        self.page_ui_layout = kw.get("page_ui_layout", "")
        self.images_length = kw.get("images_length", 0)
        self.specs_length = kw.get("specs_length", 0)
        self.selected_specs_length = kw.get("selected_specs_length", 0)



class SamplePage(Enum):
    PAGE_NOT_FOUND = SampleProdRecord(
        page_ui_layout=New_PageUILayout.PAGE_NOT_FOUND.display_name,
        task_id=1, 
        prod_sku="this page should not have any record due to no product info", 
        prod_id="this page should not have any record due to no product info", 
        type="this page should not have any record due to no product info", 
        brand="this page should not have any record due to no product info", 
        title="this page should not have any record due to no product info", 
        url="https://www.bestbuy.com/site/searchpage.jsp?id=pcat17071&loc=RTINGS.com&ref=198&st=Astro+A50+Gen+3", 
        images_length=0, 
        specs_length=0, 
        selected_specs_length=34, 
    )
    NOT_AVAILABLE = SampleProdRecord(
        page_ui_layout=New_PageUILayout.NOT_AVAILABLE.display_name,
        task_id=2, 
        prod_sku="J7C5V6P4ZW", 
        prod_id="J7C5V6P4ZW", 
        type=New_ProductType.PRODUCT.display_name, 
        brand="BOSE", 
        title="Bose - SoundSport Free True Wireless In-Ear Earbuds - Black", 
        url="https://www.bestbuy.com/product/bose-soundsport-free-true-wireless-in-ear-earbuds-black/J7C5V6P4ZW", 
        images_length=1, 
        specs_length=34, 
        selected_specs_length=34, 
    )
    VARIANT_WITH_PROD = SampleProdRecord(
        page_ui_layout=New_PageUILayout.VARIANT.display_name, 
        task_id=3, 
        prod_sku="J7LXFW2Z5S", 
        prod_id="J7LXFW2Z5S", 
        type=New_ProductType.PRODUCT.display_name, 
        brand="JBL", 
        title="JBL - Harman Live Pro2 TWS Adaptive Noise Cancelling Perfect Call - Black", 
        url="https://www.bestbuy.com/product/jbl-harman-live-pro2-tws-adaptive-noise-cancelling-perfect-call-black/J7LXFW2Z5S", 
        images_length=4, 
        specs_length=17, 
        selected_specs_length=34, 
    )
    VARIANT_WITH_PROD_2 = SampleProdRecord(
        page_ui_layout=New_PageUILayout.VARIANT.display_name, 
        task_id=3, 
        prod_sku="J7LXFW2ZF2", 
        prod_id="J7LXFW2Z5S", 
        type=New_ProductType.PRODUCT.display_name, 
        brand="JBL", 
        title="JBL - Harman Live Pro2 TWS Adaptive Noise Cancelling Perfect Call - Silver", 
        url="https://www.bestbuy.com/product/jbl-harman-live-pro2-tws-adaptive-noise-cancelling-perfect-call-silver/J7LXFW2ZF2", 
        images_length=6, 
        specs_length=19, 
        selected_specs_length=34, 
    )
    VARIANT_WITH_GSCR = SampleProdRecord(
        page_ui_layout=New_PageUILayout.VARIANT.display_name,
        task_id=4, 
        prod_sku="JCQ6HWKZG2", 
        prod_id="JCQ6HWKZG2", 
        type=New_ProductType.GSCR.display_name, 
        brand="Beats", 
        title="Beats - Geek Squad Certified Refurbished Solo Buds True Wireless Earbuds - Matte Black", 
        url="https://www.bestbuy.com/product/beats-geek-squad-certified-refurbished-solo-buds-true-wireless-earbuds-matte-black/JCQ6HWKZG2", 
        images_length=4, 
        specs_length=23, 
        selected_specs_length=34, 
    )
    VARIANT_WITH_GSCR_2 = SampleProdRecord(
        page_ui_layout=New_PageUILayout.VARIANT.display_name,
        task_id=4, 
        prod_sku="JCQ6HWKZP6", 
        prod_id="JCQ6HWKZG2", 
        type=New_ProductType.GSCR.display_name, 
        brand="Beats", 
        title="Beats - Geek Squad Certified RefurbishedSolo Buds True Wireless Earbuds - Transparent Red", 
        url="https://www.bestbuy.com/product/beats-geek-squad-certified-refurbished-solo-buds-true-wireless-earbuds-transparent-red/JCQ6HWKZP6", 
        images_length=4, 
        specs_length=27, 
        selected_specs_length=34, 
    )
    TYPICAL_WITH_PROD = SampleProdRecord(
        page_ui_layout=New_PageUILayout.TYPICAL.display_name,
        task_id=5, 
        prod_sku="JJGCQLYK5F", 
        prod_id="JJGCQLYK5F", 
        type=New_ProductType.PRODUCT.display_name, 
        brand="Apple", 
        title="Apple - AirPods Pro 3, Wireless Active Noise Cancelling Earbuds with Heart Rate Sensing Feature - White", 
        url="https://www.bestbuy.com/product/apple-airpods-pro-3-wireless-active-noise-cancelling-earbuds-with-heart-rate-sensing-feature-white/JJGCQLYK5F", 
        images_length=4, 
        specs_length=39, 
        selected_specs_length=34, 
    )
    TYPICAL_WITH_GSCR = SampleProdRecord(
        page_ui_layout=New_PageUILayout.TYPICAL.display_name,
        task_id=6, 
        prod_sku="JCQ6H6RXRK", 
        prod_id="JCQ6H6RXRK", 
        type=New_ProductType.GSCR.display_name, 
        brand="Beats", 
        title="Beats - Geek Squad Certified Refurbished Powerbeats Pro Totally Wireless Earphones - Navy", 
        url="https://www.bestbuy.com/product/beats-geek-squad-certified-refurbished-powerbeats-pro-totally-wireless-earphones-navy/JCQ6H6RXRK", 
        images_length=4, 
        specs_length=36, 
        selected_specs_length=34, 
    )
    TYPICAL_WITH_OPENBOX = SampleProdRecord(
        page_ui_layout=New_PageUILayout.TYPICAL.display_name,
        task_id=7, 
        prod_sku="JJGCQ83JQ5", 
        prod_id="JJGCQ83JQ5", 
        type=New_ProductType.OPENBOX.display_name, 
        brand="Apple", 
        title="Apple - AirPods 4 - White - Open Box - Fair", 
        url="https://www.bestbuy.com/product/apple-airpods-4-white/JJGCQ83JQ5/sku/6447384/openbox?condition=fair", 
        images_length=4, 
        specs_length=32, 
        selected_specs_length=34, 
    )

    def __init__(self, test: SampleProdRecord):
        super().__init__()
        self.page_ui_layout = test.page_ui_layout
        self.task_id = test.task_id
        self.prod_sku = test.prod_sku
        self.prod_id = test.prod_id
        self.type = test.type
        self.brand = test.brand
        self.title = test.title
        self.url = test.url
        self.images = "do NOT use this field in the test, USE 'images_length' instead"
        self.specs = "do NOT use this field in the test, USE 'specs_length' instead"
        self.selected_specs = "do NOT use this field in the test, USE 'selected_specs_length' instead"
        self.images_length = test.images_length
        self.specs_length = test.specs_length
        self.selected_specs_length = test.selected_specs_length



class TestProductPageHandler:
    def test_check_prod_page_ui_layout(self, product_page_handler: New_ProductPageHandler):
        tests = [
            SamplePage.PAGE_NOT_FOUND, 
            SamplePage.NOT_AVAILABLE, 
            SamplePage.VARIANT_WITH_PROD, 
            SamplePage.TYPICAL_WITH_PROD, 
        ]
        for test in tests:
            ui_layout = product_page_handler.check_prod_page_ui_layout(test.url)
            assert ui_layout == test.page_ui_layout

    def test__parse_prod_type(self, product_page_handler: New_ProductPageHandler):
        tests = [
            SamplePage.NOT_AVAILABLE, 
            SamplePage.VARIANT_WITH_PROD, 
            SamplePage.VARIANT_WITH_GSCR, 
            SamplePage.TYPICAL_WITH_PROD, 
            SamplePage.TYPICAL_WITH_GSCR, 
            SamplePage.TYPICAL_WITH_OPENBOX, 
        ]
        for test in tests:
            product_page_handler.driver.get(test.url)
            prod_type = product_page_handler._parse_prod_type()
            assert prod_type == test.type
        

    def test__parse_images(self, product_page_handler: New_ProductPageHandler):
        tests = [
            SamplePage.NOT_AVAILABLE, 
            SamplePage.VARIANT_WITH_PROD, 
            SamplePage.VARIANT_WITH_GSCR, 
            SamplePage.TYPICAL_WITH_PROD, 
            SamplePage.TYPICAL_WITH_GSCR, 
            SamplePage.TYPICAL_WITH_OPENBOX, 
        ]
        for test in tests:
            product_page_handler.driver.get(test.url)
            sleep(2)
            images = product_page_handler._parse_images()
            assert len(images) == test.images_length

    def test__parse_specs(self, product_page_handler: New_ProductPageHandler):
        tests = [
            SamplePage.NOT_AVAILABLE, 
            SamplePage.VARIANT_WITH_PROD, 
            SamplePage.VARIANT_WITH_GSCR, 
            SamplePage.TYPICAL_WITH_PROD, 
            SamplePage.TYPICAL_WITH_GSCR, 
            SamplePage.TYPICAL_WITH_OPENBOX, 
        ]
        for test in tests:
            product_page_handler.driver.get(test.url)
            specs = product_page_handler._parse_specs()
            assert len(specs) == test.specs_length
    
    def test__parse_selected_specs(self, product_page_handler: New_ProductPageHandler):
        tests = [
            SamplePage.NOT_AVAILABLE, 
            SamplePage.VARIANT_WITH_PROD, 
            SamplePage.VARIANT_WITH_GSCR, 
            SamplePage.TYPICAL_WITH_PROD, 
            SamplePage.TYPICAL_WITH_GSCR, 
            SamplePage.TYPICAL_WITH_OPENBOX, 
        ]
        for test in tests:
            product_page_handler.driver.get(test.url)
            specs = product_page_handler._parse_specs()
            selected_specs = product_page_handler._parse_selected_specs(New_Category.ALL_HEADPHONES.display_name, specs)
            assert len(selected_specs) == test.selected_specs_length
    
    def test_crawl_prod_info(self, product_page_handler: New_ProductPageHandler):
        tests = [
            SamplePage.NOT_AVAILABLE, 
            SamplePage.TYPICAL_WITH_PROD, 
            SamplePage.TYPICAL_WITH_GSCR, 
            SamplePage.TYPICAL_WITH_OPENBOX, 
        ]
        for test in tests:
            product_page_handler.driver.get(test.url)
            prod_record: ProdRecord = product_page_handler.crawl_prod_info(task_id=test.task_id, category=New_Category.ALL_HEADPHONES.display_name)
            assert prod_record.task_id == test.task_id
            assert prod_record.prod_sku == test.prod_sku
            assert prod_record.prod_id == test.prod_id
            assert prod_record.type == test.type
            assert prod_record.brand == test.brand
            assert prod_record.url == test.url
            assert len(prod_record.images.split(",")) == test.images_length
            assert len(json.loads(prod_record.specs)) == test.specs_length
            # assert selected_specs !!!

    def test_crawl_variant_prod_info(self, product_page_handler: New_ProductPageHandler):
        tests = [
            [
                SamplePage.VARIANT_WITH_PROD, 
                SamplePage.VARIANT_WITH_PROD_2, 
            ], 
            [
                SamplePage.VARIANT_WITH_GSCR, 
                SamplePage.VARIANT_WITH_GSCR_2, 
            ], 
        ]
        for test in tests:
            product_page_handler.driver.get(test[-1].url)
            prod_records: list[ProdRecord] = product_page_handler.crawl_variant_prod_info(task_id=test[0].task_id, category=New_Category.ALL_HEADPHONES.display_name)
            for record, t in zip(prod_records, test):
                assert record.task_id == t.task_id
                assert record.prod_sku == t.prod_sku
                assert record.prod_id == t.prod_id
                assert record.type == t.type
                assert record.brand == t.brand
                assert record.url == t.url
                assert len(record.images.split(",")) == t.images_length
                assert len(json.loads(record.specs)) == t.specs_length
                # assert selected_specs !!!



class TestMapHandler:
    def test_create_prod_tasks_fm_map_tasks(self):
        assert False

    def test_create_map_tasks(self):
        assert False
        
    def test_is_file_existed(self):
        assert False
        
    def test_is_having_prod_records(self):
        assert False
        
    def test_is_no_duplicated_prod_records(self):
        assert False
        
    def test_is_all_prod_records_with_upc(self):
        assert False
        
    def test_create_map_file(self):
        assert False