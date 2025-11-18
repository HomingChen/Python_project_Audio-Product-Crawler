# import importlib

# modules = [
#     "browser", 
#     "crl_amz_main", 
#     "crl_bb_main", 
#     "crl_rt_main", 
#     "crl_js_main", 
# ]  # 所有模型檔案名

# for module in modules:
#     imported_module = importlib.import_module(f".{module}", package=__name__)
#     globals().update({name: getattr(imported_module, name) for name in dir(imported_module) if not name.startswith("_")})