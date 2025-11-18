# import importlib

# modules = [
#     "amazon_tables", 
#     "base", # for alembic/env.py metadata setting
#     "bestbuy_tables", 
#     "dashboard_tables", 
#     "mapper_tables", 
#     "rtings_tables",     
# ]  # 所有模型檔案名

# for module in modules:
#     imported_module = importlib.import_module(f".{module}", package=__name__)
#     globals().update({name: getattr(imported_module, name) for name in dir(imported_module) if not name.startswith("_")})

# from .rtings_tables import RTProgress

# __all__ = [RTProgress]