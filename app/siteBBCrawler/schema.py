import json

from enum import Enum
from selenium.webdriver.common.by import By

from app.config.schema import CategoryData, ProgressData, PageElementData, Note

DOMAIN_NAME = "www.bestbuy.com"



class New_Category(Enum):
    ALL_HEADPHONES = CategoryData(
        display_name="All Headphones", 
        # url=f"https://{DOMAIN_NAME}/site/headphones/all-headphones/pcmcat144700050004.c?id=pcmcat144700050004", 
        url=(f"https://{DOMAIN_NAME}/site/searchpage.jsp?"
             f"browsedCategory=pcmcat144700050004&cp=1&id=pcat17071&"
             f"st=categoryid%24pcmcat144700050004"), 
        selected_specs=[
            "Adjustable Headband", 
            "Battery Charge Time", 
            "Battery Life", 
            "Battery Life Provided by Charging Case", 
            "Bluetooth Version", 
            "Built-In Microphone", 
            "Carrying Case", 
            "Charging Interface(s)", 
            "Color", 
            "Connection Type", 
            "Controls", 
            "Driver Size", 
            "Ear Cushions", 
            "Ear Tip Sizes Included", 
            "Foldable Design", 
            "Headband Material", 
            "Headphone Fit", 
            "Lighting Type", 
            "Maximum Wireless Range", 
            "Microphone Features", 
            "Noise Cancelling (Active)", 
            "Number Of Devices Connectable Simultaneously", 
            "On/Off Switch", 
            "Product Depth", 
            "Product Height", 
            "Product Weight", 
            "Product Width", 
            "Rechargeable", 
            "Sound Isolating", 
            "True Wireless", 
            "Voice Assistant Built-in", 
            "Water Resistant", 
            "Waterproof", 
            "Wireless Connectivity"
        ]
    )
    OEOE_HEADPHONES = CategoryData(
        display_name="OEOE Headphones", 
        # url=f"https://{DOMAIN_NAME}/site/headphones/over-the-ear-headphones/pcmcat143000050011.c?id=pcmcat143000050011", 
        url=(f"https://{DOMAIN_NAME}/site/searchpage.jsp?"
             f"browsedCategory=pcmcat143000050011&cp=1&id=pcat17071&"
             f"st=pcmcat143000050011_categoryid%24pcmcat144700050004"), 
        selected_specs=[
            "Adjustable Headband", 
            "Battery Charge Time", 
            "Battery Life", 
            "Battery Life Provided by Charging Case", 
            "Bluetooth Version", 
            "Built-In Microphone", 
            "Carrying Case", 
            "Charging Interface(s)", 
            "Color", 
            "Connection Type", 
            "Controls", 
            "Driver Size", 
            "Ear Cushions", 
            "Ear Tip Sizes Included", 
            "Foldable Design", 
            "Headband Material", 
            "Headphone Fit", 
            "Lighting Type", 
            "Maximum Wireless Range", 
            "Microphone Features", 
            "Noise Cancelling (Active)", 
            "Number Of Devices Connectable Simultaneously", 
            "On/Off Switch", 
            "Product Depth", 
            "Product Height", 
            "Product Weight", 
            "Product Width", 
            "Rechargeable", 
            "Sound Isolating", 
            "True Wireless", 
            "Voice Assistant Built-in", 
            "Water Resistant", 
            "Waterproof", 
            "Wireless Connectivity"
        ]
    )
    SOUND_BARS = CategoryData(
        display_name="Sound Bars", 
        # url=f"https://{DOMAIN_NAME}/site/speakers/sound-bars/abcat0205007.c?id=abcat0205007", 
        url=(f"https://{DOMAIN_NAME}/site/searchpage.jsp?"
             f"browsedCategory=abcat0205007&cp=1&id=pcat17071&"
             f"st=categoryid%24abcat0205007"), 
        selected_specs=[
            "Bluetooth Enabled", 
            "Color", 
            "Driver Size", 
            "HDMI Audio Return Channel (ARC)", 
            "High Resolution Audio", 
            "Input(s)", 
            "Number of Channels", 
            "Number of Drivers Included", 
            "Number of HDMI HDCP 2.2 Inputs", 
            "Number of HDMI HDCP 2.2 Outputs", 
            "Number of HDMI Inputs (Total)", 
            "Number of HDMI Outputs (Total)", 
            "Number of Optical Audio Inputs", 
            "Number of USB Inputs", 
            "Number of Woofers Included", 
            "Output(s)", 
            "Product Depth", 
            "Product Height", 
            "Product Weight", 
            "Product Width", 
            "Remote Control Included", 
            "Subwoofer", 
            "Surround Sound Supported", 
            "Video Pass-through", 
            "Wireless Connectivity", 
            "Wireless Multi-Room Audio", 
            "Wireless Subwoofer Connectivity"
        ]
    )
    BW_SPEAKERS = CategoryData(
        display_name="BW Speakers", 
        # url=f"https://{DOMAIN_NAME}/site/audio/portable-speakers-docks-radios/pcmcat310200050004.c?id=pcmcat310200050004", 
        url=(f"https://{DOMAIN_NAME}/site/searchpage.jsp?"
             f"browsedCategory=pcmcat310200050004&cp=1&id=pcat17071&"
             f"st=categoryid%24pcmcat310200050004"), 
        selected_specs=[
            "Auxiliary Input", 
            "Battery Life", 
            "Bluetooth Version", 
            "Built-In Microphone", 
            "Color", 
            "Color Category", 
            "Compatibility", 
            "Connectivity Technology", 
            "Control Button(s)", 
            "Controls", 
            "High Resolution Audio", 
            "Network Connectivity", 
            "Number Of Speakers", 
            "Number Of Tweeters Included", 
            "Number Of Woofers Included", 
            "Product Depth", 
            "Product Height", 
            "Product Weight", 
            "Product Width", 
            "Remote Control Included", 
            "Speaker Pairing", 
            "Tweeter Size", 
            "USB Device Charging", 
            "Voice Assistant Built-in", 
            "Water Resistant", 
            "Waterproof", 
            "Wattage", 
            "Wi-Fi Compatibility", 
            "Wireless", 
            "Wireless Charging", 
            "Wireless Multi-Room Audio", 
            "Woofer Size", 
            "Works With"
        ]
    )

    def __init__(self, category: CategoryData) -> None:
        self.display_name = category.display_name
        self.url = category.url
        self.selected_specs = category.selected_specs
        return



class New_Progress(Enum):
    SKIPPED = ProgressData(
        display_name="skipped", 
        next_progress=None, 
        order=0
    )
    NEW = ProgressData(
        display_name="new", 
        next_progress="done", 
        order=1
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



class ServiceCountry:
    canada = "CA"
    united_states = "US"



class New_PageUILayout(Enum):
    # sample page: https://www.bestbuy.com/site/searchpage.jsp?id=pcat17071&loc=RTINGS.com&ref=198&st=Astro+A50+Gen+3
    # usually happens when the product source is RTINGS
    PAGE_NOT_FOUND = PageElementData(
        display_name="page_not_found", 
        method=By.CSS_SELECTOR, 
        selector="div#promo-title h1"
    )
    # sample page: https://www.bestbuy.com/product/audio-technica-ath-m40x-monitor-headphones-black/CG9462F7HV
    # usually happens when the product source is RTINGS
    PAGE_NOT_FOUND_PG = PageElementData(
        display_name="page_not_found", 
        method=By.XPATH, 
        selector="//h1[contains(text(), 'We’re sorry, something went wrong.')]"
    )
    # sample page: https://www.bestbuy.com/product/bose-soundsport-free-true-wireless-in-ear-earbuds-black/J7C5V6P4ZW
    NOT_AVAILABLE = PageElementData(
        display_name="not_available", 
        method=By.CSS_SELECTOR, 
        selector="div.text-danger"
    )
    # sample page: https://www.bestbuy.com/product/jbl-harman-live-pro2-tws-adaptive-noise-cancelling-perfect-call-silver/J7LXFW2ZF2
    VARIANT = PageElementData(
        display_name="variant", 
        method=By.XPATH, 
        selector="//section[@class='flex flex-column']//h2[contains(text(), 'Color')]"
    )
    # sample page: https://www.bestbuy.com/product/apple-airpods-pro-3-wireless-active-noise-cancelling-earbuds-with-heart-rate-sensing-feature-white/JJGCQLYK5F
    # NO method and selector defined: besides the above 3 situations, MOST situations are typical
    TYPICAL = PageElementData(
        display_name="typical", 
        method=None, 
        selector=None
    )

    def __init__(self, layout: PageElementData) -> None:
        self.display_name = layout.display_name
        self.method = layout.method
        self.selector = layout.selector
        self.replace_str = layout.replace_str
        return



class New_ProductType(Enum):
    OPENBOX = PageElementData(
        display_name="open box", 
        method=By.XPATH, 
        selector="//h1[contains(text(), 'Open Box')]"
    )
    GSCR = PageElementData(
        display_name="geek squad certified refurbished", 
        method=By.XPATH, 
        selector="//h1[contains(text(), 'Geek Squad Certified Refurbished')]"
    )
    # NO method and selector defined: if not open box or gscr, then it is a normal product
    PRODUCT = PageElementData(
        display_name="product", 
        method=None, 
        selector=None
    )
    # only parse products with the type is "product" or "open box"
    #  -> gscr: specs may be a little DIFFERENT from manufacturer specs
    #  -> openbox: might be duplicated with product type BUT search page will show "product" type first
    #      - FOR EXAMPLE: 
    #        PRODUCT: https://www.bestbuy.com/product/bose-ultra-open-ear-true-wireless-open-earbuds-black/J7C5V6T3CX
    #        OPENBOX: https://www.bestbuy.com/product/bose-ultra-open-ear-true-wireless-open-earbuds-black/J7C5V6T3CX/sku/6568949/openbox?condition=fair
    #        !!!: url is different from the path after /sku/
    
    def __init__(self, type: PageElementData) -> None:
        self.display_name = type.display_name
        self.method = type.method
        self.selector = type.selector
        self.replace_str = type.replace_str
        return



class New_ImageSelector(Enum):
    PGUI_NOT_AVAILABLE = PageElementData(
        display_name="page UI is not available", 
        method=By.CSS_SELECTOR, 
        selector="div.container-v3>div.flex>div.flex>div>img"
    )
    PGUI_TYPICAL_OR_VARIANT = PageElementData(
        display_name="page UI is typical or variant", 
        method=By.CSS_SELECTOR, 
        selector="div.list-none button img:not(.absolute)"
    )

    def __init__(self, elmt: PageElementData) -> None:
        self.display_name = elmt.display_name
        self.method = elmt.method
        self.selector = elmt.selector
        self.replace_str = elmt.replace_str
        return
    


class New_SpecBtnSelector(Enum):
    TYPE1 = PageElementData(
        display_name="page UI is typical or variant", 
        method=By.XPATH, 
        selector="//button/div/span[contains(text(), 'See All Specifications')]/parent::div/parent::button"
    )
    TYPE2 = PageElementData(
        display_name="page UI is not available or product type is open box", 
        method=By.XPATH, 
        selector="//button/h3[contains(text(), 'Specifications')]/parent::button"
    )

    def __init__(self, elmt: PageElementData) -> None:
        self.display_name = elmt.display_name
        self.method = elmt.method
        self.selector = elmt.selector
        self.replace_str = elmt.replace_str
        return



class New_SpecRowSelector(Enum):
    TYPE1 = PageElementData(
        display_name="only this type", 
        method=By.CSS_SELECTOR, 
        selector="div.overflow-hidden li div.inline-flex"
    )

    def __init__(self, elmt: PageElementData) -> None:
        self.display_name = elmt.display_name
        self.method = elmt.method
        self.selector = elmt.selector
        self.replace_str = elmt.replace_str
        return
    


class New_VariantElmtSelector(Enum):
    VARIANT_LIST = PageElementData(
        display_name="variant list", 
        method=By.XPATH, 
        selector="//h2[contains(text(), 'Color')]/parent::div/following-sibling::div//li"
    )
    LEFT_BTN = PageElementData(
        display_name="left button", 
        method=By.XPATH, 
        selector="//h2[contains(text(), 'Color')]/parent::div/following-sibling::div//div[contains(@class, 'flex-carousel-arrow-left')]/button"
    )
    RIGHT_BTN = PageElementData(
        display_name="right button", 
        method=By.XPATH, 
        selector="//h2[contains(text(), 'Color')]/parent::div/following-sibling::div//div[contains(@class, 'flex-carousel-arrow-right')]/button"
    )

    def __init__(self, elmt: PageElementData) -> None:
        self.display_name = elmt.display_name
        self.method = elmt.method
        self.selector = elmt.selector
        self.replace_str = elmt.replace_str
        return


class New_NotesHandler:
    @staticmethod
    def search_page(page: int)-> Note:
        return Note("search_page", page)
    
    @staticmethod
    def is_sponsored(is_sponsored: bool)-> Note:
        return Note("is_sponsored", is_sponsored)
    
    @staticmethod
    def skipped_for_duplicated_sku()-> Note:
        return Note("skipped_reason", "prod_sku is duplicated")

    @staticmethod
    def skipped_for_duplicated_task_id(task_id: str)-> Note:
        return Note("skipped_reason", f"prod_sku is duplicated with task_id={task_id}")
    
    @staticmethod
    def skipped_for_page_not_found()-> Note:
        return Note("skipped_reason", "product page is not found")