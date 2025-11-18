from dotenv import load_dotenv
from enum import Enum
from os import getenv
from sqlalchemy import create_engine, inspect, Update, URL, Select, Sequence
from sqlalchemy.orm import DeclarativeBase, Session
from sqlalchemy.sql import text



class DriverVer(Enum):
    DEFAULT = "SQL Server"
    SQLServer17 = "ODBC Driver 17 for SQL Server"



class Connection:
    def __init__(self, username: str = None, password: str = None, host: str = None, port: int = None, database: str = None) -> None:
        load_dotenv()
        self.cnx_url = URL.create(
            drivername="postgresql+psycopg2", 
            username=username if username else getenv("db_user"), 
            password=password if password else getenv("db_password"), 
            host=host if host else getenv("db_server"), 
            port=port if port else getenv("db_port"), 
            database=database if database else getenv("db_name")
        )
        self.engine = create_engine(self.cnx_url)
        return



class DatabaseManager:
    def __init__(self, connection: Connection = None) -> None:
        self.connection = connection if connection else Connection()
        return
    
    def create_table(self, base: DeclarativeBase) -> None:
        if not inspect(self.connection.engine).has_table(base.__tablename__):
            with Session(self.connection.engine):
                base.metadata.create_all(self.connection.engine)
        return
    
    def drop_temp_table(self, base: DeclarativeBase) -> None:
        if "temp" in str(base.__tablename__):
            with Session(self.connection.engine):
                base.metadata.drop_all(
                    self.connection.engine, 
                    tables=[base.__table__]
                )
        return
    
    def insert_records(
            self, 
            records: DeclarativeBase | list[DeclarativeBase], 
            return_ids: bool = False
    ) -> None | list[str]:
        if not isinstance(records, list):
            records = [records]
        with Session(self.connection.engine) as session:
            session.add_all(records)
            session.commit()
            if return_ids:
                new_ids = []
                for record in records:
                    session.refresh(record)
                    print(f"add a task with id: {record.id}")
                    new_ids.append(record.id)
                return new_ids
            return
    
    def query_records(
            self, 
            statement: Select, 
            is_column_filtered: bool = False
    ) -> Sequence:
        with Session(self.connection.engine) as session:
            if is_column_filtered and len(statement.selected_columns) > 1:
                records = session.execute(statement=statement).all()
            else:
                records = session.execute(statement=statement).scalars().all()
            return records if records else []
    
    def update_records(
            self, statement: Update, params: list[dict] = None
    ) -> None:
        with Session(self.connection.engine) as session:
            session.execute(statement=statement, params=params)
            session.commit()
        return
    
    def empty_temp_table(self, base: DeclarativeBase) -> None:
        if "temp" in str(base.__tablename__):
            with Session(self.connection.engine) as session:
                stmt = text(f"TRUNCATE TABLE {base.__tablename__};")
                session.execute(stmt)
                session.commit()
        return