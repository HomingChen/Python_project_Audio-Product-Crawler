from enum import Enum

from app.config.schema import CategoryData, ProgressData



DOMAIN_NAME = "www.rtings.com"



class Category(Enum):
    HEADPHONES = CategoryData(
        display_name="headphones", 
        url=f"https://{DOMAIN_NAME}/headphones", 
        selected_specs=[
            "16", "19", "17", "8831", "18", "8864", "8865", "24459", "552", 
            "548", "1574", "551", "1609", "554", "553", "4197", "1962", "1961", 
            "1952", "3307", "594", "407", "408", "3087", "3242", "648", "3308", 
            "22157", "1944", "22143", "22144", "596", "22197", "595", "405", 
            "1945", "22200", "22201", "22141", "22140", "634", "288", "524", 
            "522", "526", "525", "523", "539", "304", "307", "292", "2187", 
            "652", "653", "1434", "654", "655", "294", "411", "316", "314", 
            "318", "352", "353", "2182", "2183", "2181", "2180", "424", "8133", 
            "24460", "24436", "412", "348", "1946", "8123", "8125", "3274", 
            "3268", "3285", "7823", "7824", "300", "298", "296", "656", "301", 
            "299", "379", "378", "3992", "302", "286", "287", "285", "413", 
            "320", "4193", "4196", "4195", "4194", "4107", "1947", "22151", 
            "4129", "22146", "1948", "3323", "3324", "22145", "3290", "3275", 
            "3286", "7826", "7827"
        ]
    )
    SOUNDBAR = CategoryData(
        display_name="soundbar", 
        url=f"https://{DOMAIN_NAME}/soundbar", 
        selected_specs=[
            "8494", "8767", "7486", "8495", "2982", "2907", "2911", "2913", 
            "2914", "2916", "2915", "2912", "2917", "19150", "2928", "2930", 
            "2932", "2933", "2931", "2929", "2934", "19151", "2924", "2793", 
            "2799", "2798", "2797", "2800", "2801", "2802", "2904", "2905", 
            "2902", "19162", "2903", "2901", "7104", "18276", "2938", "2918", 
            "2935", "2923", "2859", "2675", "2645", "2886", "2891", "2890", 
            "2892", "2943", "2885", "18287", "2944", "2908"
            
        ]
    )
    SPEAKER = CategoryData(
        display_name="speaker", 
        url=f"https://{DOMAIN_NAME}/speaker", 
        selected_specs=[
            "10159", "10278", "10157", "10160", "10161", "4610", "4613", 
            "5035", "4615", "4614", "4584", "4513", "4580", "4582", "4583", 
            "5033", "4604", "4605", "4603", "4588", "4606", "4530", "4533", 
            "4535", "4534", "4532", "5090", "4537", "4539", "4542", "4540", 
            "5091", "4541", "4565", "4566", "4553", "4529", "4524", "4526", 
            "4527", "4560", "5029", "4591", "5047", "5046", "4592", "4598", 
            "4593", "4511", "4594", "4590", "4512", "4600", "4601", "5092", 
            "4602", "5045", "4599", "4589", "4608", "5267"
        ]
    )

    def __init__(self, category: CategoryData) -> None:
        self.display_name = category.display_name
        self.url = category.url
        self.selected_specs = category.selected_specs
        return



class Progress(Enum):
    SKIPPED = ProgressData(
        display_name="skipped", 
        next_progress=None, 
        order=0
    )
    NEW = ProgressData(
        display_name="orig_id_name", 
        next_progress="product_list", 
        order=1
    )
    CRAWL_TBLTOOL_PRODUCT_COLUMN = ProgressData(
        display_name="product_list", 
        next_progress="price", 
        order=2
    )
    CRAWL_TBLTOOL_PRICE_COLUMN = ProgressData(
        display_name="price", 
        next_progress="rating", 
        order=3
    )
    CRAWL_TBLTOOL_RATING_COLUMN = ProgressData(
        display_name="rating", 
        next_progress="test", 
        order=4
    )
    CRAWL_TBLTOOL_TEST_COLUMN = ProgressData(
        display_name="test", 
        next_progress="parse_spec_col", 
        order=5
    )
    PARSE_SPEC_DATA = ProgressData(
        display_name="parse_spec_col", 
        next_progress="parse_prod", 
        order=6
    )
    PARSE_PRODUCTS = ProgressData(
        display_name="parse_prod", 
        next_progress="create_map_tasks", 
        order=7
    )
    CREATE_MAP_TASKS = ProgressData(
        display_name="create_map_tasks", 
        next_progress="deal", 
        order=8
    )
    CRAWL_MAP_TASKS = ProgressData(
        display_name="deal", 
        next_progress="done", 
        order=9
    )
    DONE = ProgressData(
        display_name="done", 
        next_progress=None, 
        order=999
    )

    def __init__(self, progress: ProgressData) -> None:
        self.display_name = progress.display_name
        self.next_progress = progress.next_progress
        self.order = progress.order
        return



class TblToolColumns:
    def __init__(self, req_response: dict) -> None:
        self.raw_data: dict = req_response
        self.test_benches: list[dict] = [{}]
        self.test_bench_ids: list[str] = []
        self.rating_orig_ids: list[str] = []
        self.test_orig_ids: list[str] = []
        self.orig_id_dict: list[dict] = []
        self._parse_columns()
        return

    def _parse_columns(self) -> None:
        # test_benches
        self.test_benches = self.raw_data.get("test_benches", [{}])

        # test_bench_ids
        self.test_bench_ids = [d["id"] for d in self.test_benches]

        # rating_orig_ids
        rating_contents = self.raw_data.get("test_bench", {}).get("usages", [])
        self._parse_orig_id(contents=rating_contents, is_test=False, is_legacy=False)

        # test_orig_ids
        test_contents = self.raw_data.get("test_bench", {}).get("tests", [])
        self._parse_orig_id(contents=test_contents, is_test=True, is_legacy=False)

        # rating_orig_ids form legacy_usages
        legacy_rating_contents = self.raw_data.get("legacy_usages", [])
        if legacy_rating_contents:
            self._parse_orig_id(contents=legacy_rating_contents, is_test=False, is_legacy=True)

        # test_orig_ids form legacy_tests
        legacy_test_contents = self.raw_data.get("legacy_tests", [])
        if legacy_test_contents:
            self._parse_orig_id(contents=legacy_test_contents, is_test=True, is_legacy=True)
        return

    def _parse_orig_id(self, contents: list[dict], is_test: bool, is_legacy: bool) -> None:
        (category, group) = ("default_category", "default_group")
        for content in contents:
            if is_test:
                # test
                t = self.TestColumns(content=content, is_legacy=is_legacy, category=category, group=group)
                self.test_orig_ids.append(t.orig_id)
                self.orig_id_dict.append(t.__dict__)
                (category, group) = (t.category, t.group)
            else:
                # rating
                r = self.RatingColumns(content=content, is_legacy=is_legacy)
                self.rating_orig_ids.append(r.orig_id)
                self.orig_id_dict.append(r.__dict__)
        return

    class RatingColumns:
        def __init__(self, content: dict, is_legacy: bool) -> None:
            self.orig_id = content["original_id"]
            self.name = content["name"]
            self.kind = content["kind"]
            self.category = "RT_Rating"
            self.group = "RT_Rating"
            self.is_legacy = is_legacy
            return
    
    class TestColumns(RatingColumns):
        def __init__(self, content: dict, is_legacy: bool, category: str, group: str) -> None:
            super().__init__(content, is_legacy)
            self.parent_original_id = content["parent_original_id"]
            self.has_score = content["has_score"]
            self._set_category_and_group(category=category, group=group)
            return

        def _set_category_and_group(self, category: str, group: str) -> None:
            match self.kind:
                case "category":
                    self.category = self.name
                    self.group = None
                case "group":
                    self.category = category
                    self.group = self.name
                case _:
                    self.category = category
                    self.group = group
            return



class Product:
    def __init__(self, req_response: dict) -> None:
        self.raw_data = req_response
        self.rt_id = req_response["id"]
        self.model = req_response["fullname"]
        self.brand = req_response["brand_name"]
        self.url = f'https://www.rtings.com{req_response["page"]["url"]}'
        self.category = str(req_response["page"]["url"]).split("/")[1]
        self.skus: list[Product.SKU] = self._parse_skus()
        self.images = req_response["image"]
        return

    def _parse_skus(self) -> list:
        skus = []
        represent_sku = self.raw_data["reviewed_sku_id"]
        for s in self.raw_data["variant_skus"]:
            sku = self.SKU(
                product=s, 
                is_represent=True if s["id"]==represent_sku else False
            )
            skus.append(sku)
        return skus
    
    class SKU:
        def __init__(self, product: dict, is_represent: bool) -> None:
            self.rt_sku = product["id"]
            self.variantion = product["variation"]
            self.is_represent = is_represent
            return



class Deals:
    def __init__(self, rt_id: str, req_response: dict) -> None:
        self.raw_data = req_response
        self.rt_id = rt_id
        self.deals: list[Deals.Deal] = []
        self._parse_deals()
        return
    
    def _parse_deals(self) -> None:
        prod = {}
        for i in self.raw_data:
            sku = i["sku_id"]
            source = i["ecommerce"]["id"]
            url = i["tracking"]["url"]

            if sku not in prod:
                prod[sku] = {"rt_id": self.rt_id, "rt_sku": sku, "asin": None, "amz_url": None, "bb_id": None, "bb_sku": None, "bb_url": None}

            match source:
                case "1":
                    prod[sku]["bb_url"] = url
                case "2":
                    prod[sku]["amz_url"] = url
                case _:
                    continue
        
        deals_dict = list(prod.values())
        
        self.deals = [self.Deal(d) for d in deals_dict]
        return 

    class Deal:
        def __init__(self, deal: dict) -> None:
            self.rt_id = deal.get("rt_id", None)
            self.rt_sku = deal.get("rt_sku", None)
            self.asin = deal.get("asin", None)
            self.amz_url = deal.get("amz_url", None)
            self.bb_id = deal.get("bb_id", None)
            self.bb_sku = deal.get("bb_sku", None)
            self.bb_url = deal.get("bb_url", None)
            return