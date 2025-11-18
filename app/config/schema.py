import json

from dataclasses import dataclass



@dataclass
class CategoryData:
    display_name: str
    url: str
    selected_specs: list[str]

@dataclass
class ProgressData:
    display_name: str
    next_progress: str | None
    order: int

@dataclass
class PageElementData:
    display_name: str
    method: str | None
    selector: str | None
    replace_str: str | None = None



class New_DataSource:
    amz = "Amazon"
    amz_rev = "Amazon_review"
    bb = "BestBuy"
    js = "JungleScout"
    sw = "SweetWater"
    rt = "RTINGS"
    map = "manual_review"



class DataSource:
    amz = "Amazon"
    amz_rev = "Amazon_review"
    bb = "BestBuy"
    js = "JungleScout"
    sw = "SweetWater"
    rt = "RTINGS"
    map = "manual_review"



class TaskSource:
    bb_prod_list = "BestBuy product list"
    rt_table_tool = "RTINGS table tool"
    sw_prod_list = "SweetWater product list"
    mapped_fm_bb = "mapped from BestBuy"
    mapped_fm_rt = "mapped from RTINGS"
    mapped_fm_sw = "mapped from SweatWater"



class Note:
    def __init__(self, key: str, value: str | int | bool) -> None:
        self.key = key
        self.value = value
        self.attributes_dict = {key: value}
        self.serialized_dict = json.dumps(self.attributes_dict)
        return
    
    def update_to_raw_notes(self, raw_notes: str | dict | None = None) -> str:
        if not raw_notes:
            return self.serialized_dict
        else:
            raw_notes_dict: dict = (raw_notes if isinstance(raw_notes, dict) 
                                    else json.loads(raw_notes))
            raw_notes_dict.update(self.attributes_dict)
            return json.dumps(raw_notes_dict)