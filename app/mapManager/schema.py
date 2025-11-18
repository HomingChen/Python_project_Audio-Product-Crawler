from enum import Enum

from app.config.schema import ProgressData


class New_Progress(Enum):
    SKIPPED = ProgressData(
        display_name="skipped", 
        next_progress=None, 
        order=0
    )
    NEW = ProgressData(
        display_name="new", 
        next_progress="???", 
        order=1
    )
    # map_grouped = "grouped"
    # map_need_review = "pending_review"
    # map_reviewed = "reviewed"
    # map_rev_inactive = "reviewed_inactive"
    # map_rev_regroup = "reviewed_regroup"
    # map_rev_correction = "reviewed_correction"
    # map_create_asin = "asins_created"
    # map_check_qualification = "qualifcation_checked"
    # map_mapped = "mapped"

    def __init__(self, progress: ProgressData) -> None:
        self.display_name = progress.display_name
        self.next_progress = progress.next_progress
        self.order = progress.order
        return