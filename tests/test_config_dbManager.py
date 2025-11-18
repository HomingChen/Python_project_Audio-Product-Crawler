import pytest
import time

from pytest_postgresql import factories
from sqlalchemy.sql import select, update
from sqlalchemy.inspection import inspect

from app.config.databaseManager import Connection, DatabaseManager

from models.mapTables import TempMapTask

# after reading the log, please modified pytest-postgresql package with following instruction: 
# path: .venv\Lib\pytest_postgresql\executor.py
#  > line 51: BASE_PROC_START_COMMAND
#  > line 53: "-o \"-F -p {port} -c log_destination=stderr " -> No "'" embrancing stderr
#  > line 55: "-c unix_socket_directories={unixsocketdir} {postgres_options}\" " -> No "'" embrancing {unixsocketdir}
# path: .venv\Lib\mirakuru\base.py
#  > line 336: os.killpg(self.process.pid, stop_signal) -> killgp should be kill

def create_test_task() -> TempMapTask:
    randon_num = str(round(time.time() * 1000))
    return TempMapTask(
        category="test_category", 
        asin=f"test_asin{randon_num}", 
        src="test_src", 
        src_id=1234567890
    )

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
def db_handler_with_tbl(db_handler: DatabaseManager) -> DatabaseManager:
    db_handler.create_table(TempMapTask)
    return db_handler

@pytest.fixture(scope="function")
def db_handler_with_rcd(db_handler_with_tbl: DatabaseManager) -> DatabaseManager:
    records = [create_test_task(), create_test_task()]
    db_handler_with_tbl.insert_records(records)
    return db_handler_with_tbl

class TestDatabaseManager:
    def test_create_table(self, db_handler: DatabaseManager):
        db_handler.create_table(TempMapTask)
        assert inspect(db_handler.connection.engine).has_table(TempMapTask.__tablename__)
    
    def test_insert_records(self, db_handler_with_tbl: DatabaseManager):
        # without return id
        db_handler_with_tbl.insert_records(create_test_task())
        stmt = select(TempMapTask).where(TempMapTask.id==1)
        query: list[TempMapTask] = db_handler_with_tbl.query_records(stmt)
        assert len(query) == 1 and query[0].asin.__contains__("test_asin")
        # with return id
        id = db_handler_with_tbl.insert_records(create_test_task(), True)
        stmt = select(TempMapTask).where(TempMapTask.id==2)
        query = db_handler_with_tbl.query_records(stmt)
        assert len(query) == 1 and query[0].asin.__contains__("test_asin") and query[0].id == id[0]
    
    def test_query_records(self, db_handler_with_rcd: DatabaseManager):
        # without selected columns
        stmt = select(TempMapTask)
        query = db_handler_with_rcd.query_records(stmt)
        assert len(query) == 2
        # with selected columns
        stmt = select(TempMapTask.id, TempMapTask.asin)
        query = db_handler_with_rcd.query_records(stmt, True)
        assert len(query) == 2 and all(len(record) == 2 for record in query)

    def test_update_records(self, db_handler_with_rcd: DatabaseManager):
        # without params
        update_stmt = update(TempMapTask).where(TempMapTask.id==1).values(category="updated_category")
        db_handler_with_rcd.update_records(update_stmt)
        query_stmt = select(TempMapTask).where(TempMapTask.category=="updated_category")
        query = db_handler_with_rcd.query_records(query_stmt)
        assert len(query) == 1 and query[0].category == "updated_category"
        # with params
        updated_records = [
            {"id": 1, "asin": "updated_asin1"}, 
            {"id": 2, "asin": "updated_asin2"}
        ]
        db_handler_with_rcd.update_records(update(TempMapTask), updated_records)
        query: list[TempMapTask] = db_handler_with_rcd.query_records(select(TempMapTask))
        assert len(query) == 2 and all(record.asin.__contains__("updated_") for record in query)
    
    def test_empty_temp_table(self, db_handler_with_rcd: DatabaseManager):
        db_handler_with_rcd.empty_temp_table(TempMapTask)
        query = db_handler_with_rcd.query_records(select(TempMapTask))
        assert len(query) == 0
    
    def test_drop_temp_table(self, db_handler_with_tbl: DatabaseManager):
        db_handler_with_tbl.drop_temp_table(TempMapTask)
        assert not inspect(db_handler_with_tbl.connection.engine).has_table(TempMapTask.__tablename__)