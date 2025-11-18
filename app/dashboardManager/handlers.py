from sqlalchemy import select, update, and_, func, cast, Integer, BigInteger
from sqlalchemy.sql.expression import literal

from datetime import datetime

from crl_bb_handlers import Category
from db_tables import DashboardTask, JSRecord, MapRecord, MonthlyTrends, RevenueShares, RevOfPriRange, TempASINS, Top10
from db_config import DatabaseHandler
from time_handler import TimeHandler



class Progress:
    new_tasks = "new_task"
    monthly_trends = "monthly_trends"
    revenue_shares = "revenue_shares"
    revenue_of_price_ranges = "revenue_of_price_ranges"
    top_10_seller = "top_10_seller"
    top_10_new_products = "top_10_new_products"
    done = "done"



class Calculator:
    def __init__(self):
        self.db_handler = DatabaseHandler()
        return

    def total_sales(
            self, 
            asins: list[str], 
            start_date: datetime, 
            end_date: datetime
    ) -> int:
        asin_rows = [TempASINS(asin=asin) for asin in asins]
        self.db_handler.empty_temp_table(TempASINS)
        self.db_handler.insert_records(asin_rows)
        query_stmt = (
            select(func.sum(JSRecord.sales))
            .join(
                TempASINS, 
                and_(
                    TempASINS.asin==JSRecord.asin, 
                    JSRecord.date>=start_date, 
                    JSRecord.date<=end_date, 
                    JSRecord.sales!=None, 
                    JSRecord.sales!=0
                )
            )
        )
        total_sales = self.db_handler.query_records(query_stmt, True)[0]
        self.db_handler.empty_temp_table(TempASINS)
        return total_sales

    def total_revenues(
            self, 
            asins: list[str], 
            start_date: datetime, 
            end_date: datetime
    ) -> int:
        asin_rows = [TempASINS(asin=asin) for asin in asins]
        self.db_handler.empty_temp_table(TempASINS)
        self.db_handler.insert_records(asin_rows)
        query_stmt = (
            select(
                func.sum(cast(JSRecord.price, BigInteger)*cast(JSRecord.sales, BigInteger)).label("total_revenues")
            )
            .join(
                TempASINS, 
                and_(
                    TempASINS.asin==JSRecord.asin, 
                    JSRecord.date>=start_date, 
                    JSRecord.date<=end_date, 
                    JSRecord.price!=None, 
                    JSRecord.sales!=None, 
                    JSRecord.sales!=0, 
                )
            )
        )
        total_revenues = self.db_handler.query_records(query_stmt, True)[0]
        if not total_revenues:
            total_revenues = 0
        self.db_handler.empty_temp_table(TempASINS)
        return total_revenues

    def average_price(
            self, 
            asins: list[str], 
            start_date: datetime, 
            end_date: datetime, 
            total_sales: int | None = None
    ) -> int | None:
        if total_sales == None:
            total_sales = self.total_sales(asins, start_date, end_date)
        if (total_sales == None) or (total_sales == 0):
            return None
        asin_rows = [TempASINS(asin=asin) for asin in asins]
        self.db_handler.empty_temp_table(TempASINS)
        self.db_handler.insert_records(asin_rows)
        query_stmt = (
            select(
                # cast(
                #     func.round(
                #         func.sum(JSRecord.price*(JSRecord.sales/total_sales)), 
                #         0
                #     ), 
                #     Integer
                # )                
                cast(
                    func.sum(JSRecord.price*(JSRecord.sales/total_sales)), 
                    Integer
                )
            )
            .join(
                TempASINS, 
                and_(
                    TempASINS.asin==JSRecord.asin, 
                    JSRecord.date>=start_date, 
                    JSRecord.date<=end_date
                )
            )
        )
        average_price = self.db_handler.query_records(query_stmt, True)[0]
        self.db_handler.empty_temp_table(TempASINS)
        return average_price
    
    def trends(self, asins: list[str], start_date: datetime, end_date: datetime) -> dict:
        asin_rows = [TempASINS(asin=asin) for asin in asins]
        self.db_handler.empty_temp_table(TempASINS)
        self.db_handler.insert_records(asin_rows)
        query_records_cte = (
            select(
                func.date_trunc("month", JSRecord.date).label("month"),
                JSRecord.price, 
                JSRecord.sales, 
                cast(JSRecord.price * JSRecord.sales, BigInteger).label("revenue")
            )
            .join(
                TempASINS, 
                and_(
                    TempASINS.asin==JSRecord.asin, 
                    JSRecord.date>=start_date, 
                    JSRecord.date<=end_date, 
                    JSRecord.price!=None, 
                    JSRecord.sales!=None, 
                    JSRecord.sales!=0, 
                )
            )
            .cte("raw_data")
        )
        totals_cte = (
            select(
                query_records_cte.c.month, 
                func.sum(query_records_cte.c.sales).label("total_sales"), 
                func.sum(query_records_cte.c.revenue).label("total_revenue")
            )
            .group_by(query_records_cte.c.month)
            .cte("totals")
        )
        draft_avg_pri_cte = (
            select(
                query_records_cte.c.month, 
                query_records_cte.c.price, 
                query_records_cte.c.sales, 
                (func.round(
                    cast(
                        (query_records_cte.c.price*query_records_cte.c.sales / 
                         totals_cte.c.total_sales), 
                        BigInteger
                    ), 
                    0
                ).label("avg_pri_p")), 
                totals_cte.c.total_sales, 
                # totals_cte.c.total_revenue, 
            )
            .join(totals_cte, totals_cte.c.month==query_records_cte.c.month)
            .cte("draft_avg_pri")
        )
        avg_pri_cte = (
            select(
                draft_avg_pri_cte.c.month, 
                func.sum(draft_avg_pri_cte.c.avg_pri_p).label("average_price")
            )
            .group_by(draft_avg_pri_cte.c.month)
            .cte("average_price")
        )
        trends = (
            select(
                avg_pri_cte.c.month, 
                avg_pri_cte.c.average_price, 
                totals_cte.c.total_sales, 
                totals_cte.c.total_revenue, 
            )
            .join(totals_cte, totals_cte.c.month==avg_pri_cte.c.month)
        )
        records = self.db_handler.query_records(trends, True)
        # summary
        summary = {"price": [], "sales": [], "revenue": []}
        for (month, avg_pri, ttl_sls, ttl_rev) in records:
            summary.get("price").append({"month": datetime.strftime(month, "%Y-%m-%d"), "value": int(avg_pri)})
            summary.get("sales").append({"month": datetime.strftime(month, "%Y-%m-%d"), "value": int(ttl_sls)})
            summary.get("revenue").append({"month": datetime.strftime(month, "%Y-%m-%d"), "value": int(ttl_rev)})
        self.db_handler.empty_temp_table(TempASINS)
        return summary
    
    def find_price_group_and_range(self, category: str, price: int, max_price_in_category: int) -> list[int, int]:
        all_headphones = Category.all_headphones()
        oeoe_headphones = Category.over_ear_and_on_ear_headphones()
        bw_speakers = Category.bluetooth_and_wireless_speakers()
        sound_bars = Category.sound_bars()
        match category:
            case all_headphones.name | oeoe_headphones.name:
                [interval, max_group] = [10000, 4]
            case bw_speakers.name:
                [interval, max_group] = [10000, 5]
            case sound_bars.name:
                [interval, max_group] = [5000, 10]
            case _:
                return None
        quotient = price // interval
        remainder = price % interval
        if quotient >= max_group:
            price_group = max_group
            max_price = ((max_price_in_category//interval)+1)*interval
            price_range = f"[{max_group*interval}, {max_price}]"
        elif (quotient<max_group) and (remainder==0) and (quotient>0):
            price_group = quotient + 1
            price_range = f"[{quotient*interval}, {(quotient+1)*interval}]"
        else:
            price_group = quotient
            price_range = f"[{quotient*interval}, {(quotient+1)*interval}]"
        return [price_group, price_range]



class DashboardHandler:
    def __init__(self):
        self.db_handler = DatabaseHandler()
        self.calculator = Calculator()
        return
    
    def check_if_task_exists(self, category: str, cur_m_start_date: str, cur_m_end_date: str, cur_y_start_date: str, cur_y_end_date: str) -> bool:
        query_stmt = (
            select(DashboardTask)
            .where(and_(
                DashboardTask.category==category, 
                DashboardTask.cur_m_start_date==cur_m_start_date, 
                DashboardTask.cur_m_end_date==cur_m_end_date, 
                DashboardTask.cur_y_start_date==cur_y_start_date, 
                DashboardTask.cur_y_end_date==cur_y_end_date
            ))
        )
        task = self.db_handler.query_records(query_stmt, True)
        return False if len(task) == 0 else True
    
    def create_task(self, category: str, cur_m_start_date: str, cur_m_end_date: str, cur_y_start_date: str, cur_y_end_date: str) -> DashboardTask:
        new_task = DashboardTask(
            category=category,
            cur_m_start_date=cur_m_start_date,
            cur_m_end_date=cur_m_end_date,
            cur_y_start_date=cur_y_start_date,
            cur_y_end_date=cur_y_end_date
        )
        self.db_handler.insert_records(new_task)
        return new_task
    
    def query_task(self, progress: Progress) -> list[DashboardTask]:
        query_stmt = (
            select(DashboardTask)
            .where(DashboardTask.progress==progress)
        )
        tasks = self.db_handler.query_records(query_stmt)
        return tasks

    def insert_records(self, records: list) -> None:
        self.db_handler.insert_records(records)
        return
    
    def update_task_progress(self, task: DashboardTask, progress: Progress) -> None:
        update_stmt = (
            update(DashboardTask)
            .where(DashboardTask.id==task.id)
            .values(
                update_time=datetime.now(), 
                progress=progress
            )
        )
        self.db_handler.update_records(update_stmt)
        return



class MonthlyTrendsHandler:
    def __init__(self):
        self.db_handler = DatabaseHandler()
        self.calculator = Calculator()
        return
    
    def query_asins_in_category(self, category: str) -> list[str]:
        select_cte = (
            select(
                MapRecord.asins, 
                func.rank().over(
                    partition_by=MapRecord.asin, 
                    order_by=MapRecord.create_time.desc()
                ).label("order")
            )
            .where(and_(
                MapRecord.category==category, 
                MapRecord.create_time>=TimeHandler.start_date()
            ))
            .cte("ordered_asins")
        )
        query_stmt = (
            select(select_cte.c.asins)
            .where(select_cte.c.order==1)
        )
        raw_asins: list[str] = self.db_handler.query_records(query_stmt, True)
        asins = []
        for a in raw_asins:
            splited_a = a.split(",") if "," in a else [a]
            asins.extend(splited_a)
        return asins
    
    def calculate_monthly_trends(self, task: DashboardTask, asins: list[str]) -> list[MonthlyTrends]:
        records = []
        i = 1
        while True:
            [start_date, end_date] = TimeHandler.recent_month(i)
            if start_date > task.cur_m_start_date:
                i += 1
                continue
            elif end_date < task.cur_y_start_date:
                break
            else:
                i += 1
            total_sales = self.calculator.total_sales(asins, start_date, end_date)
            average_price = self.calculator.average_price(asins, start_date, end_date, total_sales)
            total_revenues = self.calculator.total_revenues(asins, start_date, end_date)
            records.append(MonthlyTrends(
                task_id=task.id, 
                category=task.category, 
                month=start_date, 
                ttl_sal=total_sales, 
                ttl_rev=total_revenues, 
                avg_pri=average_price, 
                create_month=TimeHandler.start_date()
            ))
        return records



class RevenueSharesHandler:
    def __init__(self):
        self.db_handler = DatabaseHandler()
        self.calculator = Calculator()
        return

    def query_asins_with_brands(self, category: str) -> list[dict]:
        select_cte = (
            select(
                MapRecord.asins, 
                MapRecord.brand, 
                func.rank().over(
                    partition_by=MapRecord.asin, 
                    order_by=MapRecord.create_time.desc()
                ).label("order")
            )
            .where(and_(
                MapRecord.category==category, 
                MapRecord.create_time>=TimeHandler.start_date(), 
                MapRecord.brand!=None, 
                MapRecord.asin!=None, 
                MapRecord.asin!="not_found", 
            ))
            .cte("ordered_asins")
        )
        query_stmt = (
            select(
                select_cte.c.brand, 
                func.aggregate_strings(select_cte.c.asins, ",").label("agg_asins"), 
            )
            .where(select_cte.c.order==1)
            .group_by(select_cte.c.brand)
        )
        records = self.db_handler.query_records(query_stmt, True)
        asins_with_brands = []
        for record in records:
            asins = record.agg_asins.split(",") if "," in record.agg_asins else [record.agg_asins]
            asins_with_brands.append({
                "brand": record.brand, 
                "asins": list(set(asins)) # remove duplicates
            })
        return asins_with_brands
    
    def calculate_revenue_shares(self, task: DashboardTask, asins_with_brands: list[dict]) -> list[RevenueShares]:
        records: list[RevenueShares] = []
        [m_ttl_rev, y_ttl_rev] = [0, 0]
        # calculate revenues for each brand
        for r in asins_with_brands:
            brand = r["brand"]
            m_rev = self.calculator.total_revenues(r["asins"], task.cur_m_start_date, task.cur_m_end_date)
            y_rev = self.calculator.total_revenues(r["asins"], task.cur_y_start_date, task.cur_y_end_date)
            records.extend([
                RevenueShares(
                    task_id=task.id, 
                    category=task.category, 
                    brand=brand, 
                    month=task.cur_m_start_date, 
                    time_based="current month", 
                    ttl_rev=m_rev, 
                    create_month=TimeHandler.start_date()
                ), 
                RevenueShares(
                    task_id=task.id, 
                    category=task.category, 
                    brand=brand, 
                    month=task.cur_m_start_date, 
                    time_based="current year", 
                    ttl_rev=y_rev, 
                    create_month=TimeHandler.start_date()
                )
            ])
            m_ttl_rev += 0 if m_rev==None else m_rev
            y_ttl_rev += 0 if y_rev==None else y_rev
        # calculate revenue shares
        for r in records:
            all_brands_revenues = m_ttl_rev if r.time_based == "current month" else y_ttl_rev
            if not r.ttl_rev:
                r.rev_shares = 0
            else:
                r.rev_shares = round(r.ttl_rev/all_brands_revenues, 4) * 10000
        return records
    
    def update_rank(self, task: DashboardTask) -> None:
        select_stmt = (
            select(
                RevenueShares.id, 
                func.rank().over(
                    partition_by=RevenueShares.time_based, 
                    order_by=RevenueShares.ttl_rev.desc()
                ).label("rank")
            )
            .where(RevenueShares.task_id==task.id)
        )
        records = self.db_handler.query_records(select_stmt, True)
        update_data = [
            {
                "id": record.id, 
                "rank": record.rank
            }
            for record in records
        ]
        self.db_handler.update_records(update(RevenueShares), update_data)
        return



class RevOfPriRangeHandler:
    def __init__(self):
        self.db_handler = DatabaseHandler()
        self.calculator = Calculator()
        return
    
    def query_models(self, task: DashboardTask) -> dict:
        # models
        ordered_models_cte = (
            select(
                MapRecord.brand, 
                MapRecord.title, 
                MapRecord.last_month_price, 
                MapRecord.last_month_revenue, 
                MapRecord.last_year_price, 
                MapRecord.last_year_revenue, 
                MapRecord.asin, 
                MapRecord.asins, 
                func.concat("https://www.amazon.com/dp/", MapRecord.asin).label("url"), 
                func.rank().over(
                    partition_by=MapRecord.asin, 
                    order_by=MapRecord.create_time.desc()
                ).label("order")
            )
            .where(and_(
                MapRecord.category==task.category, 
                MapRecord.last_month_price!=None, 
                MapRecord.last_year_price!=None, 
                MapRecord.asin!=None, 
                MapRecord.asins!=None, 
                MapRecord.create_time>=TimeHandler.start_date()
            ))
            .cte("ordered_models")
        )
        query_models_stmt = (
            select(
                ordered_models_cte.c.brand, 
                ordered_models_cte.c.title, 
                ordered_models_cte.c.last_month_price, 
                ordered_models_cte.c.last_month_revenue, 
                ordered_models_cte.c.last_year_price, 
                ordered_models_cte.c.last_year_revenue, 
                ordered_models_cte.c.asin, 
                ordered_models_cte.c.asins, 
                ordered_models_cte.c.url
            )
            .where(ordered_models_cte.c.order==1)
        )
        models = self.db_handler.query_records(query_models_stmt, True)
        # max last month price
        query_max_m_price_stmt = (
            select(
                func.max(ordered_models_cte.c.last_month_price).label("max_last_month_price")
            )
            .where(ordered_models_cte.c.order==1)
        )
        max_m_price = self.db_handler.query_records(query_max_m_price_stmt, True)[0]
        # max last year price
        query_max_y_price_stmt = (
            select(
                func.max(ordered_models_cte.c.last_year_price).label("max_last_year_price")
            )
            .where(ordered_models_cte.c.order==1)
        )
        max_y_price = self.db_handler.query_records(query_max_y_price_stmt, True)[0]
        return {
            "models": models, 
            "max_m_price": max_m_price, 
            "max_y_price": max_y_price
        }
    
    def calculate_model_level_price_ranges(self, task: DashboardTask, models: dict) -> list[RevenueShares]:
        records = []
        models_data = models["models"]
        max_m_price = models["max_m_price"]
        max_y_price = models["max_y_price"]
        for model in models_data:
            asins = model.asins.split(",") if "," in model.asins else [model.asins]
            [m_price_group, m_price_range] = self.calculator.find_price_group_and_range(
                task.category, 
                model.last_month_price, 
                max_m_price
            )
            [y_price_group, y_price_range] = self.calculator.find_price_group_and_range(
                task.category, 
                model.last_year_price, 
                max_y_price
            )
            records.extend([
                RevOfPriRange(
                    task_id=task.id, 
                    month=task.cur_m_start_date, 
                    category=task.category, 
                    time_based="current month", 
                    level="model", 
                    asin=model.asin, 
                    brand=model.brand, 
                    title=model.title, 
                    url=model.url, 
                    prod_cnt=1, 
                    price_group=m_price_group, 
                    price_range=m_price_range, 
                    avg_pri=model.last_month_price, 
                    ttl_rev=model.last_month_revenue, 
                    create_month=TimeHandler.start_date()
                ), 
                RevOfPriRange(
                    task_id=task.id, 
                    month=task.cur_m_start_date, 
                    category=task.category, 
                    time_based="current year", 
                    level="model", 
                    asin=model.asin, 
                    brand=model.brand, 
                    title=model.title, 
                    url=model.url, 
                    prod_cnt=1, 
                    price_group=y_price_group, 
                    price_range=y_price_range, 
                    avg_pri=model.last_year_price, 
                    ttl_rev=model.last_year_revenue, 
                    create_month=TimeHandler.start_date()
                )
            ])
        return records
    
    def update_rank_and_rev_pct(self, task: DashboardTask, level: str) -> None:
        ttl_rev_in_price_group_cte = (
            select(
                RevOfPriRange.time_based, 
                RevOfPriRange.price_group, 
                func.sum(RevOfPriRange.ttl_rev).label("ttl_rev_in_price_group")
            )
            .where(and_(
                RevOfPriRange.task_id==task.id, 
                RevOfPriRange.level==level
            ))
            .group_by(
                RevOfPriRange.time_based, 
                RevOfPriRange.price_group
            )
            .cte("ttl_rev_in_price_group")
        )
        rank_level_cte = (
            select(
                RevOfPriRange.id, 
                RevOfPriRange.time_based, 
                RevOfPriRange.price_group, 
                RevOfPriRange.ttl_rev, 
                func.rank().over(
                    partition_by=(RevOfPriRange.time_based, RevOfPriRange.price_group), 
                    order_by=RevOfPriRange.ttl_rev.desc()
                ).label("rank")
            )
            .where(and_(
                RevOfPriRange.task_id==task.id, 
                RevOfPriRange.level==level
            ))
            .cte("ranked_level")
        )
        update_query_stmt = (
            select(
                rank_level_cte.c.id, 
                rank_level_cte.c.rank, 
                ((func.round(
                    rank_level_cte.c.ttl_rev/ttl_rev_in_price_group_cte.c.ttl_rev_in_price_group*100, 0
                ))
                 .label("ttl_rev_pct")), 
            )
            .join(
                ttl_rev_in_price_group_cte, 
                and_(
                    rank_level_cte.c.time_based==ttl_rev_in_price_group_cte.c.time_based, 
                    rank_level_cte.c.price_group==ttl_rev_in_price_group_cte.c.price_group
                )
            )
        )
        records = self.db_handler.query_records(update_query_stmt, True)
        update_data = [
            {
                "id": record.id, 
                "ttl_rev_pct": record.ttl_rev_pct, 
                "rank": record.rank
            }
            for record in records
        ]
        self.db_handler.update_records(update(RevOfPriRange), update_data)
        return
    
    def calculate_brand_level_price_ranges(self, task: DashboardTask) -> list[RevenueShares]:
        query_stmt = (
            select(
                RevOfPriRange.time_based, 
                RevOfPriRange.brand, 
                func.count(RevOfPriRange.id).label("prod_cnt"), 
                RevOfPriRange.price_group, 
                RevOfPriRange.price_range, 
                func.round(func.avg(RevOfPriRange.avg_pri), 0).label("avg_pri"), 
                func.sum(RevOfPriRange.ttl_rev).label("ttl_rev")
            )
            .where(and_(
                RevOfPriRange.task_id==task.id, 
                RevOfPriRange.level=="model"
            ))
            .group_by(
                RevOfPriRange.time_based, 
                RevOfPriRange.brand, 
                RevOfPriRange.price_group, 
                RevOfPriRange.price_range, 
            )
        )
        records = self.db_handler.query_records(query_stmt, True)
        brand_records = [
            RevOfPriRange(
                task_id=task.id, 
                month=task.cur_m_start_date, 
                category=task.category, 
                time_based=record.time_based, 
                level="brand", 
                asin=None, 
                brand=record.brand, 
                title=None, 
                url=None, 
                prod_cnt=record.prod_cnt, 
                price_group=record.price_group, 
                price_range=record.price_range, 
                avg_pri=record.avg_pri, 
                ttl_rev=record.ttl_rev, 
                create_month=TimeHandler.start_date()
            )
            for record in records
        ]
        return brand_records
    
    def calculate_chart_level_price_ranges(self, task: DashboardTask) -> list[RevenueShares]:
        query_stmt = (
            select(
                RevOfPriRange.time_based, 
                func.count(RevOfPriRange.id).label("prod_cnt"), 
                RevOfPriRange.price_group, 
                RevOfPriRange.price_range, 
                func.round(func.avg(RevOfPriRange.avg_pri), 0).label("avg_pri"), 
                func.round(func.variance(RevOfPriRange.avg_pri), 0).label("variance"), 
                func.round(func.sqrt(func.variance(RevOfPriRange.avg_pri)), 0).label("std"), 
                func.sum(RevOfPriRange.ttl_rev).label("ttl_rev")
            )
            .where(and_(
                RevOfPriRange.task_id==task.id, 
                RevOfPriRange.level=="model"
            ))
            .group_by(
                RevOfPriRange.time_based, 
                RevOfPriRange.price_group, 
                RevOfPriRange.price_range, 
            )
        )
        records = self.db_handler.query_records(query_stmt, True)
        chart_records = [
            RevOfPriRange(
                task_id=task.id, 
                month=task.cur_m_start_date, 
                category=task.category, 
                time_based=record.time_based, 
                level="chart", 
                prod_cnt=record.prod_cnt, 
                price_group=record.price_group, 
                price_range=record.price_range, 
                avg_pri=record.avg_pri, 
                variance=record.variance, 
                std=record.std, 
                cv=round((record.std/record.avg_pri)*100, 0) if record.avg_pri!=0 and record.variance!=None else 0, 
                ttl_rev=record.ttl_rev, 
                create_month=TimeHandler.start_date()
            )
            for record in records
        ]
        return chart_records



class Top10Handler:
    def __init__(self):
        self.db_handler = DatabaseHandler()
        self.calculator = Calculator()
        return
    
    def calculate_top_10_models(self, task: DashboardTask) -> list[Top10]:
        select_model_cte = (
            select(
                MapRecord.asin, 
                MapRecord.brand, 
                MapRecord.title, 
                MapRecord.asins, 
                MapRecord.last_month_price.label("avg_pri"), 
                MapRecord.last_month_sales, 
                MapRecord.last_month_revenue, 
                MapRecord.amz_avail_date.label("avail_date"), 
                func.rank().over(
                    partition_by=MapRecord.asin, 
                    order_by=MapRecord.create_time.desc()
                ).label("order")
            )
            .where(and_(
                MapRecord.asin!=None, 
                MapRecord.asin!="not_found", 
                MapRecord.amz_avail_date!=None, 
                MapRecord.create_time>=TimeHandler.start_date(), 
            ))
            .cte("ordered_models")
        )
        # new products
        rank_with_avail_date_cte = (
            select(
                select_model_cte.c.asin, 
                select_model_cte.c.brand, 
                select_model_cte.c.title, 
                select_model_cte.c.asins, 
                select_model_cte.c.avg_pri, 
                select_model_cte.c.last_month_sales, 
                select_model_cte.c.last_month_revenue, 
                select_model_cte.c.avail_date, 
                func.rank().over(
                    order_by=select_model_cte.c.avail_date.desc()
                ).label("rank")
            )
            .where(select_model_cte.c.order==1)
            .cte("rank_with_avail_date")
        )
        query_new_products_stmt = (
            select(
                rank_with_avail_date_cte.c.asin, 
                rank_with_avail_date_cte.c.brand, 
                rank_with_avail_date_cte.c.title, 
                rank_with_avail_date_cte.c.asins, 
                rank_with_avail_date_cte.c.avg_pri, 
                rank_with_avail_date_cte.c.last_month_sales, 
                rank_with_avail_date_cte.c.last_month_revenue, 
                rank_with_avail_date_cte.c.avail_date, 
                rank_with_avail_date_cte.c.rank
            )
            .where(rank_with_avail_date_cte.c.rank<=10)
        )
        new_products_records = self.db_handler.query_records(query_new_products_stmt, True)
        top_10_models = [
            Top10(
                task_id=task.id, 
                month=task.cur_m_start_date, 
                category=task.category, 
                type="new product", 
                rank=record.rank, 
                brand=record.brand, 
                title=record.title, 
                amz_url=f"https://www.amazon.com/dp/{record.asin}", 
                avail_date=record.avail_date, 
                avg_pri=record.avg_pri, 
                ttl_sal=record.last_month_sales, 
                ttl_rev=record.last_month_revenue, 
                create_month=TimeHandler.start_date()
            )
            for record in new_products_records
        ]
        # top sellers
        rank_with_revenue_cte = (
            select(
                select_model_cte.c.asin, 
                select_model_cte.c.brand, 
                select_model_cte.c.title, 
                select_model_cte.c.asins, 
                select_model_cte.c.avg_pri, 
                select_model_cte.c.last_month_sales, 
                select_model_cte.c.last_month_revenue, 
                select_model_cte.c.avail_date, 
                func.rank().over(
                    order_by=select_model_cte.c.last_month_revenue.desc()
                ).label("rank")
            )
            .where(select_model_cte.c.order==1)
            .cte("rank_with_revenue")
        )
        query_top_sellers_stmt = (
            select(
                rank_with_revenue_cte.c.asin, 
                rank_with_revenue_cte.c.brand, 
                rank_with_revenue_cte.c.title, 
                rank_with_revenue_cte.c.asins, 
                rank_with_revenue_cte.c.avg_pri, 
                rank_with_revenue_cte.c.last_month_sales, 
                rank_with_revenue_cte.c.last_month_revenue, 
                rank_with_revenue_cte.c.avail_date, 
                rank_with_revenue_cte.c.rank
            )
            .where(rank_with_revenue_cte.c.rank<=10)
        )
        top_sellers_records = self.db_handler.query_records(query_top_sellers_stmt, True)
        top_10_models.extend([
            Top10(
                task_id=task.id, 
                month=task.cur_m_start_date, 
                category=task.category, 
                type="top seller", 
                rank=record.rank, 
                brand=record.brand, 
                title=record.title, 
                amz_url=f"https://www.amazon.com/dp/{record.asin}", 
                avail_date=record.avail_date, 
                avg_pri=record.avg_pri, 
                ttl_sal=record.last_month_sales, 
                ttl_rev=record.last_month_revenue, 
                create_month=TimeHandler.start_date()
            )
            for record in top_sellers_records
        ])
        return top_10_models