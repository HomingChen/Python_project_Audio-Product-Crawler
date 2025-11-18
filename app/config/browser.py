from selenium.webdriver import Chrome
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service

import pickle


def set_chrom_driver(
        blink: bool = False, 
        defaultDriver: bool = True, 
        detach: bool = False, 
        engPref: bool = True, 
        log: bool = True, 
        maxWindow: bool = True, 
        cookie_path: str = None, 
        cookie_domain: str = None
    ) -> Chrome:
    
    # setting options
    chrome_options = Options()
    # to avoid being deteched as a crawler
    if blink == False: chrome_options.add_argument('--disable-blink-features=AutomationControlled')
    # to keep browser opening after the clrawer scripts ended
    if detach == True: chrome_options.add_experimental_option("detach", True)
    # to set English as preferred language
    if engPref == True: chrome_options.add_experimental_option('prefs', {'intl.accept_languages': 'en,en_US'})
    # to supress the error messages/logs
    if log == True: chrome_options.add_experimental_option('excludeSwitches', ['enable-logging'])
    # maximized window to aviod RWD efect
    if maxWindow == True: chrome_options.add_argument("--start-maximized")

    # workaround to fix the bug that driver manager can not request for newer version of chromedriver
    if defaultDriver == True:
        driver = Chrome(options=chrome_options)
    else:
        chrome_service = Service("./chromedriver-win64-122.0.6261.94-r1250580/chromedriver.exe")
        driver = Chrome(options=chrome_options, service=chrome_service)    
    
    if cookie_path:
        driver.get(cookie_domain)
        with open(cookie_path, "rb") as file:
            cookies = pickle.load(file)
            for cookie in cookies:
                driver.add_cookie(cookie)

    return driver