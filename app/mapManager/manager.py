from app.config.schema import DataSource
from app.mapManager.handlers import MapHandler
from app.mapManager.schema import Progress



class MapManager:
    def __init__(self):
        self.map_handler = MapHandler()
        return

    def create_manual_review_tasks_file(self, is_overwriting: bool = False) -> None:
        if self.map_handler.is_progress_under(Progress.done):
            is_file_existing = self.map_handler.check_if_file_exists(self.map_handler.file_name)
            if is_overwriting or (not is_file_existing):
                self.map_handler.check_mapping_results()
                self.map_handler.create_manual_review_tasks_file()
        return
    
    def is_manual_review_tasks_checked(self) -> bool:
        return self.map_handler.check_if_file_exists(f"checked_{self.map_handler.file_name}")

    def update_map_tasks_with_checked_manual_review(self) -> None:
        if self.map_handler.is_progress_under(Progress.map_need_review):
            checked_tasks = self.map_handler.read_checked_manual_review_tasks_file()
            self.map_handler.update_checked_manual_review_tasks(checked_tasks)
        return

    def create_prod_asins_tasks(self) -> None:
        asins = self.map_handler.query_asins_of_this_month()
        if not self.map_handler.check_if_asins_tasks_exist(DataSource.amz):
                self.map_handler.create_amz_or_js_tasks(DataSource.amz, asins)
        return 

    def create_asins_tasks(self) -> None:
        if self.map_handler.is_progress_under(Progress.map_grouped):
            asins = self.map_handler.query_asins_of_this_month()
            table_tasks = [
                # DataSource.amz, 
                DataSource.amz_rev, 
                DataSource.js
            ]
            for t in table_tasks:
                if not self.map_handler.check_if_asins_tasks_exist(t):
                    self.map_handler.create_amz_or_js_tasks(t, asins)
            self.map_handler.update_tasks_progress(Progress.map_create_asin)
        return
    
    def create_map_records(self) -> None:
        progress = self.map_handler.is_progress_under(Progress.map_create_asin)
        ready = self.map_handler.is_ready_to_create_map_records()
        if progress and ready:
            self.map_handler.create_map_sku_records()
            self.map_handler.update_map_sku_records()
            self.map_handler.create_map_records()
            self.map_handler.udpate_map_records()
            self.map_handler.update_tasks_progress(Progress.map_mapped)
        return



if __name__ == "__main__":
    map = MapManager()
    map.create_prod_asins_tasks()
    map.create_manual_review_tasks_file(True)
    if map.is_manual_review_tasks_checked():
        map.update_map_tasks_with_checked_manual_review()
        map.create_asins_tasks()
        map.create_map_records()
    else:
        raise FileNotFoundError(
            (f"Can not find the file 'checked_{map.map_handler.file_name}' "
             f"in the current directory.")
        )