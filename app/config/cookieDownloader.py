import pickle

from browser import set_chrom_driver
from app.config.timeHandler import TimeHandler



class CookieDownloader:
    def __init__(self):
        self.driver = set_chrom_driver()
        self.file_name = (
            f"cookies_"
            f"{TimeHandler.recent_month()[0].strftime('%y-%m-%d_%h-%M')}.pkl"
        )

    def create_cookie_manually(self):
        print((f"[{TimeHandler.current_time()}] A blank browser has been "
               f"created. Please response with string 【go】 after logining "
               f"the website or surfing with the browser."))
        result = input("Do you finish the operation with browser? ")
        while result:
            if result == "go":
                print((f"[{TimeHandler.current_time()}] Creating cookies..."))
                break
            else:
                result = input("Do you finish the operation with browser? ")
        return

    def create_cookie_file(self):
        cookies = self.driver.get_cookies()
        with open(self.file_name, "wb") as file:
            pickle.dump(cookies, file)
            print((f"[{TimeHandler.current_time()}] Saves cookies as file "
                   f"with name = {self.file_name}"))
        self.driver.quit()



if __name__ == "__main__":
    cookie_downloader = CookieDownloader()
    cookie_downloader.create_cookie_manually()
    cookie_downloader.create_cookie_file()