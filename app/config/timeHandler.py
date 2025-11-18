from datetime import datetime, timedelta



class TimeHandler:
    def __init__(self) -> None:
        pass
    
    @staticmethod
    def current_time() -> str:
        return datetime.now().strftime('%m/%d %H:%M')

    @staticmethod
    def start_date() -> datetime:
        d = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
        (month, year) = (d.month, d.year) if d.month != 1 else (12, d.year-1)
        start_date = d.replace(day=1, month=month, year=year).strftime('%Y-%m-%d')
        return start_date
    
    @staticmethod
    def recent_month(
        months: int = 1, start_day: int = 1
    ) -> list[datetime, datetime]:
        d = datetime.now()
        (month_rounds, month_remains) = divmod(months, 12)
        is_over_year = 0 if d.month > month_remains else 1
        month = d.month - month_remains + 12*is_over_year
        year = d.year - month_rounds - is_over_year
        start_date = d.replace(day=start_day, month=month, year=year).date()
        end_date = (
            d.replace(
                day=1, 
                month=month+1 if month<12 else 1, 
                year=year if month<12 else year+1
            ).date() - timedelta(days=1)
        )
        return [start_date, end_date]
    
    @staticmethod
    def recent_year(
        years: int = 1, start_day: int = 1
    ) -> list[datetime, datetime]:
        d = datetime.now()
        month = d.month-1 if d.month!=1 else 12
        year = d.year-years
        start_date = d.replace(day=start_day, month=month, year=year).date()
        end_date = (
            d.replace(
                day=1, 
                month=d.month, 
                year=d.year
            ).date() - timedelta(days=1)
        )
        return [start_date, end_date]