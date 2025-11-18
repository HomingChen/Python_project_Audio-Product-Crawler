from app.siteBBCrawler.handlers import New_Category as Category
from app.dashboardManager.handlers import Calculator, DashboardHandler, MonthlyTrendsHandler, Progress, RevenueSharesHandler, RevOfPriRangeHandler, Top10Handler
from app.config.timeHandler import TimeHandler


class DashboardManager:
    def __init__(self):
        self.categories = [
            Category.OEOE_HEADPHONES, # OEOE Headphones first
            Category.ALL_HEADPHONES,  # All Headphones after
            Category.BW_SPEAKERS, 
            Category.SOUND_BARS
        ]
        self.dsb_handler = DashboardHandler()
        self.time_handler = TimeHandler()
        [self.cur_m_start_date, self.cur_m_end_date] = self.time_handler.recent_month(1)
        [self.cur_y_start_date, self.cur_y_end_date] = [self.time_handler.recent_month(12)[0], self.time_handler.recent_month(1)[1]]
        self.calculator = Calculator()
        return
    
    def create_tasks(self) -> None:
        for category in self.categories:
            if not self.dsb_handler.check_if_task_exists(
                category=category.display_name, 
                cur_m_start_date=self.cur_m_start_date, 
                cur_m_end_date=self.cur_m_end_date, 
                cur_y_start_date=self.cur_y_start_date, 
                cur_y_end_date=self.cur_y_end_date
            ):
                self.dsb_handler.create_task(
                    category=category.display_name, 
                    cur_m_start_date=self.cur_m_start_date, 
                    cur_m_end_date=self.cur_m_end_date, 
                    cur_y_start_date=self.cur_y_start_date, 
                    cur_y_end_date=self.cur_y_end_date
                )
                print(f"Created task for {category.display_name}")
        return

    def create_monthly_trends(self) -> None:
        tasks = self.dsb_handler.query_task(progress=Progress.new_tasks)
        handler = MonthlyTrendsHandler()
        for task in tasks:
            asins = handler.query_asins_in_category(category=task.category)
            records = handler.calculate_monthly_trends(task=task, asins=asins)
            self.dsb_handler.insert_records(records=records)
            self.dsb_handler.update_task_progress(task=task, progress=Progress.monthly_trends)
        return
    
    def create_revenue_shares(self) -> None:
        tasks = self.dsb_handler.query_task(progress=Progress.monthly_trends)
        handler = RevenueSharesHandler()
        for task in tasks:
            asins_with_brands = handler.query_asins_with_brands(category=task.category)
            records = handler.calculate_revenue_shares(task=task, asins_with_brands=asins_with_brands)
            self.dsb_handler.insert_records(records=records)
            handler.update_rank(task=task)
            self.dsb_handler.update_task_progress(task=task, progress=Progress.revenue_shares)
        return
    
    def create_revenue_of_price_ranges(self) -> None:
        tasks = self.dsb_handler.query_task(progress=Progress.revenue_shares)
        handler = RevOfPriRangeHandler()
        for task in tasks:
            # model level
            models = handler.query_models(task=task)
            model_records = handler.calculate_model_level_price_ranges(task=task, models=models)
            self.dsb_handler.insert_records(records=model_records)
            handler.update_rank_and_rev_pct(task=task, level="model")
            # brand level
            brand_records = handler.calculate_brand_level_price_ranges(task=task)
            self.dsb_handler.insert_records(records=brand_records)
            handler.update_rank_and_rev_pct(task=task, level="brand")
            # chart lavel
            chart_records = handler.calculate_chart_level_price_ranges(task=task)
            self.dsb_handler.insert_records(records=chart_records)
            handler.update_rank_and_rev_pct(task=task, level="chart")

            self.dsb_handler.update_task_progress(task=task, progress=Progress.revenue_of_price_ranges)
        return
    
    def create_top_10(self) -> None:
        tasks = self.dsb_handler.query_task(progress=Progress.revenue_of_price_ranges)
        handler = Top10Handler()
        for task in tasks:
            records = handler.calculate_top_10_models(task=task)
            self.dsb_handler.insert_records(records=records)
            self.dsb_handler.update_task_progress(task=task, progress=Progress.done)
        return



if __name__ == "__main__":
    dashboard = Dashboard()
    dashboard.create_tasks()
    dashboard.create_monthly_trends()
    dashboard.create_revenue_shares()
    dashboard.create_revenue_of_price_ranges()
    dashboard.create_top_10()