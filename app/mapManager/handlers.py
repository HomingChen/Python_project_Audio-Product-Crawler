import json
import os.path
import pandas
import numpy

from sqlalchemy.sql import select, Select, update, Update, and_, or_, func, case
from sqlalchemy.sql.elements import literal
from sqlalchemy.sql.selectable import CTE, ScalarSelect
from sqlalchemy.orm import aliased
from pandas import DataFrame

from app.config.databaseManager import DatabaseManager
from app.config.schema import DataSource
from app.config.timeHandler import TimeHandler
from app.dashboardManager.handlers import Calculator
from app.mapManager.schema import Progress
from app.siteBBCrawler.schema import New_ProductType as BBProdType

from models.mapTables import MapTask, TempMapTask, MapSkuRecord, MapRecord
from models.amzTables import AmzProdTask, AmzRevTask, AmzProdRecord
from models.bbTables import ProdRecord
from models.jsTables import JSTask
from models.rtTables import RTRecord



class SQLStatements:
    def __init__(self):
        pass
    
    def query_progresses(self) -> Select:
        query_stmt = (
            select(MapTask.progress)
            .where(MapTask.create_time>TimeHandler.start_date())
            .group_by(MapTask.progress)
        )
        return query_stmt

    def _count_prod_skus_cte(self) -> CTE:
        count_prod_skus_cte = (
            select(
                MapTask.prod_sku, 
                case(
                    (MapTask.prod_sku=="not_found", 1), 
                    else_=func.count(MapTask.prod_sku)
                ).label("count")
            )
            .where(MapTask.create_time>=TimeHandler.start_date())
            .group_by(MapTask.prod_sku)
        ).cte("prod_sku_count")
        return count_prod_skus_cte

    def _count_asins_cte(self) -> CTE:
        count_asins_cte = (
            select(
                MapTask.asin, 
                case(
                    (MapTask.asin=="not_found", 1), 
                    else_=func.count(MapTask.asin)
                ).label("count")
            )
            .where(MapTask.create_time>=TimeHandler.start_date())
            .group_by(MapTask.asin)
        ).cte("asin_count")
        return count_asins_cte
    
    def _get_max_group_number_subq(self) -> ScalarSelect:
        max_group_number = (
            select(func.max(MapTask.group).label("max_group"))
            .where(MapTask.create_time>=TimeHandler.start_date())
            .scalar_subquery()
        )
        return max_group_number

    def update_type_one_tasks_stmt(self) -> Update:
        count_prod_skus_cte = self._count_prod_skus_cte()
        count_asins_cte = self._count_asins_cte()
        candidates_cte = (
            select(
                MapTask.id, 
                MapTask.prod_sku, 
                case(
                    (count_prod_skus_cte.columns.prod_sku=="not_found", 1), 
                    else_=count_prod_skus_cte.columns.count
                ).label("prod_sku_count"), 
                MapTask.asin, 
                case(
                    (count_asins_cte.columns.asin=="not_found", 1), 
                    else_=count_asins_cte.columns.count
                ).label("asin_count")
            )
            .join(
                count_prod_skus_cte, 
                count_prod_skus_cte.columns.prod_sku==MapTask.prod_sku
            )
            .join(
                count_asins_cte, 
                count_asins_cte.columns.asin==MapTask.asin
            )
            .where(and_(
                MapTask.create_time>=TimeHandler.start_date(), 
                or_(
                    count_prod_skus_cte.columns.count==1, 
                    count_prod_skus_cte.columns.prod_sku=="not_found"
                ), 
                or_(
                    count_asins_cte.columns.count==1, 
                    count_asins_cte.columns.asin=="not_found", 
                )
            ))
        ).cte("candidates")
        group_tasks_cte = (
            select(
                candidates_cte, 
                func.dense_rank().over(
                    order_by=candidates_cte.columns.id
                ).label("group")
            )
        ).cte("grouped_type_one_tasks")
        update_type_one_tasks_stmt = (
            update(MapTask)
            .where(MapTask.id==group_tasks_cte.columns.id)
            .values(
                progress=Progress.map_grouped, 
                group=group_tasks_cte.columns.group
            )
        )
        return update_type_one_tasks_stmt
    
    def update_type_two_tasks_stmt(self) -> Update:
        m1 = aliased(MapTask)
        m2 = aliased(MapTask)
        candidates_cte = (
            select(
                m1.prod_sku, 
                m1.asin, 
                case(
                    (or_(m1.asin=="not_found", m2.asin=="not_found"), 1), 
                    else_=2
                ).label("asin_count_cri")
            )
            .where(and_(
                m1.create_time>=TimeHandler.start_date(), 
                m2.create_time>=TimeHandler.start_date()
            ))
            .join(m2, and_(
                m1.id!=m2.id, 
                m1.src!=m2.src, 
                m1.prod_sku==m2.prod_sku, 
                m1.prod_sku!="not_found", 
                or_(
                    m1.asin==m2.asin, 
                    m1.asin=="not_found", 
                    m2.asin=="not_found"
                )
            ))
        ).cte("candidates")
        count_prod_skus_cte = self._count_prod_skus_cte()
        count_asins_cte = self._count_asins_cte()
        filter_candidates_cte = (
            select(candidates_cte.columns.prod_sku)
            .join(
                count_prod_skus_cte, 
                count_prod_skus_cte.columns.prod_sku==candidates_cte.columns.prod_sku
            )
            .join(
                count_asins_cte, 
                count_asins_cte.columns.asin==candidates_cte.columns.asin
            )
            .where(and_(
                count_prod_skus_cte.columns.count==2, 
                candidates_cte.columns.asin_count_cri==case(
                    (candidates_cte.columns.asin=="not_found", 1), 
                    else_=count_asins_cte.columns.count
                )
            ))
            .group_by(candidates_cte.columns.prod_sku)
            .having(func.count(candidates_cte.columns.prod_sku)==2)
        ).cte("type_two_tasks")
        group_tasks_cte = (
            select(
                filter_candidates_cte.columns.prod_sku, 
                func.dense_rank().over(
                    order_by=filter_candidates_cte.columns.prod_sku
                ).label("group")
            )
        ).cte("grouped_type_two_tasks")
        update_type_two_tasks_stmt = (
            update(MapTask)
            .where(
                MapTask.prod_sku==group_tasks_cte.columns.prod_sku
            )
            .values(
                progress=Progress.map_grouped, 
                group=(group_tasks_cte.columns.group + 
                       self._get_max_group_number_subq())
            )
        )
        return update_type_two_tasks_stmt

    def update_type_three_tasks_stmt(self) -> Update:
        m1 = aliased(MapTask)
        m2 = aliased(MapTask)
        candidates_cte = (
            select(
                m1.prod_sku, 
                case(
                    (or_(m1.prod_sku=="not_found", m2.prod_sku=="not_found"), 1), 
                    else_=2
                ).label("sku_count_cri"), 
                m1.asin
            )
            .where(and_(
                m1.create_time>=TimeHandler.start_date(), 
                m2.create_time>=TimeHandler.start_date()
            ))
            .join(m2, and_(
                m1.id!=m2.id, 
                m1.src!=m2.src, 
                or_(
                    m1.prod_sku=="not_found", 
                    m2.prod_sku=="not_found"
                ), 
                m1.asin==m2.asin, 
                m1.asin!="not_found"
            ))
        ).cte("candidates")
        count_prod_skus_cte = self._count_prod_skus_cte()
        count_asins_cte = self._count_asins_cte()
        filter_candidates_cte = (
            select(candidates_cte.columns.asin)
            .join(
                count_prod_skus_cte, 
                count_prod_skus_cte.c.prod_sku==candidates_cte.c.prod_sku
            )
            .join(
                count_asins_cte, 
                count_asins_cte.columns.asin==candidates_cte.columns.asin
            )
            .where(and_(
                count_asins_cte.columns.count==2, 
                candidates_cte.columns.sku_count_cri==case(
                    (candidates_cte.columns.prod_sku=="not_found", 1), 
                    else_=count_prod_skus_cte.columns.count
                )
            ))
            .group_by(candidates_cte.columns.asin)
            .having(func.count(candidates_cte.columns.asin)==2)
        ).cte("type_three_tasks")
        group_tasks_cte = (
            select(
                filter_candidates_cte.columns.asin, 
                func.dense_rank().over(
                    order_by=filter_candidates_cte.columns.asin
                ).label("group")
            )
        ).cte("grouped_type_three_tasks")
        update_type_three_tasks_stmt = (
            update(MapTask)
            .where(
                MapTask.asin==group_tasks_cte.columns.asin
            )
            .values(
                progress=Progress.map_grouped, 
                group=(group_tasks_cte.columns.group + 
                       self._get_max_group_number_subq())
            )
        )
        return update_type_three_tasks_stmt
    
    def update_type_four_tasks_stmt(self) -> Update:
        m1 = aliased(MapTask)
        m2 = aliased(MapTask)
        candidates_cte = (
            select(m1.prod_sku, m1.asin)
            .where(and_(
                m1.create_time>=TimeHandler.start_date(), 
                m2.create_time>=TimeHandler.start_date()
            ))
            .join(m2, and_(
                m1.id!=m2.id, 
                m1.src!=m2.src, 
                m1.prod_sku==m2.prod_sku, 
                m1.prod_sku!="not_found", 
                m1.asin!=m2.asin, 
                m1.asin!="not_found", 
                m2.asin!="not_found"
            ))
        ).cte("cadidates")
        count_prod_skus_cte = self._count_prod_skus_cte()
        count_asins_cte = self._count_asins_cte()
        filter_candidates_cte = (
            select(candidates_cte.columns.prod_sku)
            .join(
                count_prod_skus_cte, 
                count_prod_skus_cte.c.prod_sku==candidates_cte.c.prod_sku
            )
            .join(
                count_asins_cte, 
                count_asins_cte.columns.asin==candidates_cte.columns.asin
            )
            .where(and_(
                count_prod_skus_cte.columns.count==2, 
                count_asins_cte.columns.count==1
            ))
            .group_by(candidates_cte.columns.prod_sku)
            .having(func.count(candidates_cte.columns.prod_sku)==2)
        ).cte("type_four_tasks")
        group_tasks_cte = (
            select(
                filter_candidates_cte.columns.prod_sku, 
                func.dense_rank().over(
                    order_by=filter_candidates_cte.columns.prod_sku
                )
                .label("group")
            )
        ).cte("grouped_type_four_tasks")
        update_type_four_tasks_stmt = (
            update(MapTask)
            .where(
                MapTask.prod_sku==group_tasks_cte.columns.prod_sku
            ).
            values(
                progress=Progress.map_grouped, 
                group=(group_tasks_cte.columns.group + 
                       self._get_max_group_number_subq())
            )
        )
        return update_type_four_tasks_stmt
    
    def update_type_five_tasks_stmt(self) -> Update:
        m1 = aliased(MapTask)
        m2 = aliased(MapTask)
        candidates_cte = (
            select(m1.prod_sku, m1.asin)
            .where(and_(
                m1.create_time>=TimeHandler.start_date(), 
                m2.create_time>=TimeHandler.start_date()
            ))
            .join(m2, and_(
                m1.id!=m2.id, 
                m1.src==m2.src, 
                m1.src==DataSource.bb, 
                m1.prod_sku==m2.prod_sku, 
                m1.asin!=m2.asin, 
                m1.asin!="not_found", 
                m2.asin!="not_found", 
                m1.amz_brand_fm_upc==m2.amz_brand_fm_upc
            ))
        ).cte("candidates")
        count_prod_skus_cte = self._count_prod_skus_cte()
        count_asins_cte = self._count_asins_cte()
        filter_candidates_cte = (
            select(candidates_cte.columns.prod_sku)
            .join(
                count_prod_skus_cte, 
                count_prod_skus_cte.c.prod_sku==candidates_cte.c.prod_sku
            )
            .join(
                count_asins_cte, 
                count_asins_cte.columns.asin==candidates_cte.columns.asin
            )
            .where(and_(
                count_prod_skus_cte.columns.count==2, 
                count_asins_cte.columns.count==1
            ))
            .group_by(candidates_cte.columns.prod_sku)
            .having(func.count(candidates_cte.columns.prod_sku)==2)
        ).cte("type_five_tasks")
        group_tasks_cte = (
            select(
                filter_candidates_cte.columns.prod_sku, 
                func.dense_rank().over(
                    order_by=filter_candidates_cte.c.prod_sku
                ).label("group")
            )
        ).cte("grouped_type_five_tasks")
        update_type_five_tasks_stmt = (
            update(MapTask)
            .where(
                MapTask.prod_sku==group_tasks_cte.columns.prod_sku
            )
            .values(
                progress=Progress.map_grouped, 
                group=(group_tasks_cte.columns.group + 
                       self._get_max_group_number_subq())
            )
        )
        return update_type_five_tasks_stmt
    
    def update_type_six_tasks_stmt(self) -> Update:
        m1 = aliased(MapTask)
        m2 = aliased(MapTask)
        m3 = aliased(MapTask)
        candidates_cte = (
            select(
                m1.prod_sku.label("m1_prod_sku"), 
                m1.asin.label("m1_asin"), 
                m2.prod_sku.label("m2_prod_sku"), 
                case(
                    (m1.prod_sku=="not_found", 2), else_=3
                ).label("m2_prod_sku_cri"), 
                m2.asin.label("m2_asin"), 
                literal(2).label("m2_asin_cri"), 
                m3.prod_sku.label("m3_prod_sku"), 
                m3.asin.label("m3_asin"), 
                literal(1).label("m3_asin_cri")
            )
            .where(and_(
                m1.create_time>=TimeHandler.start_date(), 
                m2.create_time>=TimeHandler.start_date(), 
                m3.create_time>=TimeHandler.start_date(), 
                m1.id!=m2.id, 
                m2.id!=m3.id, 
                or_(m1.src==DataSource.rt, m2.src==DataSource.bb), 
                m2.src==m3.src, 
                or_(m1.prod_sku==m2.prod_sku, m1.prod_sku=="not_found"), 
                m2.prod_sku==m3.prod_sku, 
                m1.asin==m2.asin, 
                m2.asin!=m3.asin, 
                m2.amz_brand_fm_upc==m3.amz_brand_fm_upc
            ))
        ).cte("candidates")
        prod_skus_count = self._count_prod_skus_cte()
        asins_count = self._count_asins_cte()
        m2_asins_count = asins_count.alias("m2_asins_count")
        m3_asins_count = asins_count.alias("m3_asins_count")
        filter_cadidates_cte = (
            select(
                candidates_cte, 
                prod_skus_count.c.count.label("prod_sku_count"), 
                m2_asins_count.c.count.label("m2_asin_count"), 
                m3_asins_count.c.count.label("m3_asin_count"), 
            )
            .join(
                prod_skus_count, 
                prod_skus_count.c.prod_sku==candidates_cte.c.m2_prod_sku
            )
            .join(
                m2_asins_count, 
                m2_asins_count.c.asin==candidates_cte.c.m2_asin
            )
            .join(
                m3_asins_count, 
                m3_asins_count.c.asin==candidates_cte.c.m3_asin
            )
            .where(and_(
                prod_skus_count.c.count==candidates_cte.c.m2_prod_sku_cri, 
                m2_asins_count.c.count==candidates_cte.c.m2_asin_cri, 
                m3_asins_count.c.count==candidates_cte.c.m3_asin_cri, 
            ))
        ).cte("type_six_tasks")
        group_tasks_cte = (
            select(
                filter_cadidates_cte.c.m2_prod_sku.label("prod_sku"), 
                filter_cadidates_cte.c.m2_asin.label("asin1"), 
                filter_cadidates_cte.c.m3_asin.label("asin2"), 
                func.dense_rank().over(
                    order_by=filter_cadidates_cte.c.m1_prod_sku
                ).label("group")
            )
        ).cte("grouped_type_six_tasks")
        update_type_six_tasks_stmt = (
            update(MapTask)
            .where(or_(
                MapTask.prod_sku==group_tasks_cte.columns.prod_sku, 
                MapTask.asin==group_tasks_cte.columns.asin1, 
                MapTask.asin==group_tasks_cte.columns.asin2, 
            ))
            .values(
                progress=Progress.map_grouped, 
                group=(group_tasks_cte.columns.group + 
                       self._get_max_group_number_subq())
            )
        )
        return update_type_six_tasks_stmt
    
    def update_manual_review_tasks_stmt(self) -> Update:
        initial_gn_by_prod_sku_cte = (
            select(
                MapTask.id, 
                MapTask.prod_sku, 
                MapTask.asin, 
                func.dense_rank().over(order_by=MapTask.prod_sku).label("gn")
            )
            .where(and_(
                MapTask.create_time>TimeHandler.start_date(), 
                MapTask.progress!=Progress.map_grouped, 
                MapTask.prod_sku!="not_found"
            ))
        ).cte("initial_gn_by_prod_sku")
        initial_gn_by_asin_cte = (
            select(
                MapTask.id, 
                MapTask.prod_sku, 
                MapTask.asin, 
                (func.dense_rank().over(order_by=MapTask.asin) + 
                 (select(func.max(initial_gn_by_prod_sku_cte.c.gn))
                  .scalar_subquery())
                 ).label("gn")
            )
            .where(and_(
                MapTask.create_time>TimeHandler.start_date(), 
                MapTask.progress!=Progress.map_grouped, 
                MapTask.prod_sku=="not_found"
            ))
        ).cte("initial_gn_by_asin")
        initial_gn_cte = (
            select(initial_gn_by_prod_sku_cte).union(
                select(initial_gn_by_asin_cte)
            )
        ).cte("initial_gn")
        asins_with_gn_cte = (
            select(
                initial_gn_cte.c.asin, 
                initial_gn_cte.c.gn, 
                func.count(initial_gn_cte.c.asin).label("in_group_count")
            )
            .group_by(initial_gn_cte.c.asin, initial_gn_cte.c.gn)
        ).cte("asins_with_gn")
        asins_count_cte = self._count_asins_cte()
        asins_with_extra_mapping_cte = (
            select(
                asins_with_gn_cte.c.asin, 
                asins_with_gn_cte.c.gn, 
                asins_with_gn_cte.c.in_group_count, 
                asins_count_cte.c.count.label("total_count"), 
                (func.dense_rank().over(order_by=asins_with_gn_cte.c.asin) + 
                 select(func.max(initial_gn_cte.c.gn)).scalar_subquery()
                ).label("new_gn")
            )
            .join(
                asins_count_cte, 
                asins_count_cte.c.asin==asins_with_gn_cte.c.asin
            )
            .where(
                asins_count_cte.c.count>asins_with_gn_cte.c.in_group_count
            )
        ).cte("asins_with_extra_mapping")
        summary_gn_cte = (
            select(
                initial_gn_cte.c.id, 
                initial_gn_cte.c.prod_sku, 
                initial_gn_cte.c.asin, 
                initial_gn_cte.c.gn.label("initial_gn"), 
                case(
                    (
                        asins_with_extra_mapping_cte.c.new_gn==None, 
                        initial_gn_cte.c.gn
                    ), 
                    else_=asins_with_extra_mapping_cte.c.new_gn
                ).label("initial_or_new_gn")
            )
            .join(
                asins_with_extra_mapping_cte, 
                asins_with_extra_mapping_cte.c.gn==initial_gn_cte.c.gn, 
                isouter=True
            )
        ).cte("summary_gn")
        manual_review_tasks_cte = (
            select(
                summary_gn_cte.c.id, 
                summary_gn_cte.c.prod_sku, 
                summary_gn_cte.c.asin, 
                (func.dense_rank().over(
                    order_by=summary_gn_cte.c.initial_or_new_gn
                ).label("gn"))
            )
        ).cte("manual_review_tasks")
        update_manual_review_tasks_stmt = (
            update(MapTask)
            .where(MapTask.id==manual_review_tasks_cte.c.id)
            .values(
                progress=Progress.map_need_review, 
                group=(manual_review_tasks_cte.c.gn + 
                       self._get_max_group_number_subq())
            )
        )
        return update_manual_review_tasks_stmt
    
    def query_manual_review_tasks_stmt(self) -> Select:
        query_stmt = (
            select(MapTask)
            .where(and_(
                MapTask.create_time>TimeHandler.start_date(), 
                MapTask.progress==Progress.map_need_review
            ))
        )
        return query_stmt
    
    def update_reviewed_tasks_stmt(self, progress: Progress) -> Update:
        match progress:
            case Progress.map_reviewed:
                kwargs = {"progress": Progress.map_grouped}
            case Progress.map_rev_regroup:
                kwargs = {
                    "notes": func.concat(
                        '{"label": "map_regroup_reason", "content": "', 
                        TempMapTask.notes, 
                        '"}'
                    ), 
                    "group": TempMapTask.group, 
                    "progress": Progress.map_grouped
                }
            case Progress.map_rev_inactive:
                kwargs = {
                    "notes": func.concat(
                        '{"label": "map_inactive_reason", "content": "', 
                        TempMapTask.notes, 
                        '"}'
                    ), 
                    "is_active": False, 
                    "progress": Progress.map_rev_inactive
                }
        update_stmt = (
            update(MapTask)
            .where(and_(
                MapTask.id==TempMapTask.id, 
                TempMapTask.progress==progress
            ))
            .values(kwargs)
        )
        return update_stmt
    
    def query_reviewed_correction_tasks_stmt(self) -> Select:
        query_stmt = (
            select(TempMapTask)
            .where(TempMapTask.progress==Progress.map_rev_correction)
        )
        return query_stmt
    
    def query_no_duplicate_asins(self) -> Select:
        query_asins_with_row_number_cte = (
            select(
                MapTask.id, 
                MapTask.category, 
                MapTask.asin, 
                MapTask.amz_url, 
                func.row_number().over(
                    partition_by=MapTask.asin, 
                    order_by=MapTask.id
                ).label("rn")
            )
            .where(and_(
                MapTask.create_time>=TimeHandler.start_date(), 
                MapTask.asin!="not_found", 
                MapTask.is_active==True
            ))
        ).cte("asins_with_rn")
        query_stmt = (
            select(
                query_asins_with_row_number_cte.c.id, 
                query_asins_with_row_number_cte.c.category, 
                query_asins_with_row_number_cte.c.asin, 
                query_asins_with_row_number_cte.c.amz_url
            )
            .where(query_asins_with_row_number_cte.c.rn==1)
        )
        return query_stmt
    
    def query_amz_or_js_tasks_count(self, data_source: DataSource) -> Select:
        match data_source:
            case DataSource.amz:
                table = AmzProdTask
            case DataSource.amz_rev:
                table = AmzRevTask
            case DataSource.js:
                table = JSTask
        query_stmt = (
            select(func.count(table.id).label("count"))
            .where(table.create_time>=TimeHandler.start_date())
        )
        return query_stmt

    def update_tasks_with_progress(self, progress: Progress) -> None:
        update_stmt = (
            update(MapTask).where(and_(
                MapTask.create_time>=TimeHandler.recent_month(1)[0], 
                MapTask.is_active==True, 
            ))
            .values(progress=progress)
        )
        return update_stmt
    
    def query_aggregated_skus_by_group(self) -> Select:
        agg_ids_cte = (
            select(
                func.aggregate_strings(MapTask.prod_sku, ",").label("prod_skus"), 
                func.aggregate_strings(MapTask.prod_id, ",").label("prod_id"), 
                func.aggregate_strings(MapTask.rt_sku, ",").label("rt_skus"), 
                func.aggregate_strings(MapTask.rt_id, ",").label("rt_id"), 
                func.aggregate_strings(MapTask.asin, ",").label("asins"), 
                MapTask.group
            )
            .where(and_(
                MapTask.create_time>=TimeHandler.start_date(), 
                MapTask.is_active==True
            ))
            .group_by(MapTask.group)
        ).cte("agg_ids")
        main_asin_cte = (
            select(
                func.row_number().over(
                    partition_by=MapTask.group, 
                    order_by=(
                        MapTask.amz_rating.desc(), 
                        MapTask.js_count.desc()
                    )
                ).label("rn"), 
                MapTask.asin, 
                MapTask.amz_rating, 
                MapTask.amz_avail_date, 
                MapTask.group
            )
            .where(and_(
                MapTask.create_time>=TimeHandler.start_date(), 
                # MapTask.amz_rating!=None, 
                # MapTask.amz_avail_date!=None
            ))
        ).cte("main_asin")
        query_stmt = (
            select(
                agg_ids_cte.c.prod_skus, 
                agg_ids_cte.c.prod_id, 
                agg_ids_cte.c.rt_skus, 
                agg_ids_cte.c.rt_id, 
                agg_ids_cte.c.asins, 
                main_asin_cte.c.asin, 
                main_asin_cte.c.amz_rating, 
                main_asin_cte.c.amz_avail_date, 
                main_asin_cte.c.group
            )
            .join(
                main_asin_cte, 
                and_(
                    main_asin_cte.c.group==agg_ids_cte.c.group, 
                    main_asin_cte.c.rn==1
                )
            )
        )
        return query_stmt

    def update_map_skus_prod_type(self) -> Update:
        update_stmt = (
            update(MapSkuRecord)
            .where(and_(
                MapSkuRecord.create_time>=TimeHandler.start_date(), 
                MapSkuRecord.prod_id==MapTask.prod_sku
            ))
            .values(prod_type=MapTask.prod_type)
        )
        return update_stmt
    
    def update_map_skus_prod_is_represent(self) -> Update:
        update_stmt = (
            update(MapSkuRecord)
            .where(and_(
                MapSkuRecord.create_time>=TimeHandler.start_date(), 
                MapSkuRecord.prod_id!="not_found"
            ))
            .values(prod_is_represent=case(
                (MapSkuRecord.prod_id==MapSkuRecord.prod_skus, True), 
                else_=False
            ))
        )
        return update_stmt
    
    def update_map_skus_rt_is_represent(self) -> Update:
        update_stmt = (
            update(MapSkuRecord)
            .where(and_(
                MapTask.rt_id>=TimeHandler.start_date(), 
                MapSkuRecord.rt_skus==MapTask.rt_sku, 
                MapSkuRecord.create_time>=TimeHandler.start_date(), 
                MapSkuRecord.rt_id!="not_found", 
            ))
            .values(rt_is_represent=MapTask.rt_is_represent)
        )
        return update_stmt

    def query_aggregated_id_by_ids(self) -> Select:
        # situation 1: rt_id = not_found
        agg_by_prod_id_cte = (
            select(
                (func.aggregate_strings(MapSkuRecord.prod_skus, ",")
                 .label("prod_skus")), 
                MapSkuRecord.prod_id, 
                (func.aggregate_strings(MapSkuRecord.asins, ",")
                 .label("asins"))
            )
            .where(and_(
                MapSkuRecord.create_time>=TimeHandler.start_date(), 
                MapSkuRecord.rt_id=="not_found"
            ))
            .group_by(MapSkuRecord.prod_id)
        ).cte("agg_by_prod_id")
        rn_of_asin_by_prod_id_cte = (
            select(
                func.row_number().over(
                    partition_by=MapSkuRecord.prod_id, 
                    order_by=(
                        MapSkuRecord.amz_rating.desc(), 
                        case(
                            (MapSkuRecord.prod_is_represent==True, 1), else_=0
                        ).desc(), 
                        case(
                            (MapSkuRecord.prod_type==BBProdType.PRODUCT.display_name, 1), 
                            else_=0
                        ).desc(), 
                        MapSkuRecord.prod_id.desc()
                    )
                ).label("rn"), 
                MapSkuRecord.prod_id, 
                MapSkuRecord.asin, 
                MapSkuRecord.amz_rating, 
                MapSkuRecord.amz_avail_date
            )
            .where(and_(
                MapSkuRecord.create_time>=TimeHandler.start_date(), 
                MapSkuRecord.rt_id=="not_found", 
                MapSkuRecord.amz_rating!=None, 
                MapSkuRecord.amz_avail_date!=None
            ))
        ).cte("rn_of_asin_by_prod_id")
        map_records_by_prod_id_cte = (
            select(
                agg_by_prod_id_cte.c.prod_skus, 
                agg_by_prod_id_cte.c.prod_id, 
                literal("not_found").label("rt_skus"), 
                literal("not_found").label("rt_id"), 
                agg_by_prod_id_cte.c.asins, 
                rn_of_asin_by_prod_id_cte.c.asin, 
                rn_of_asin_by_prod_id_cte.c.amz_rating, 
                rn_of_asin_by_prod_id_cte.c.amz_avail_date
            )
            .join(
                rn_of_asin_by_prod_id_cte, 
                and_(
                    rn_of_asin_by_prod_id_cte.c.prod_id==agg_by_prod_id_cte.c.prod_id, 
                    rn_of_asin_by_prod_id_cte.c.rn==1
                )
            )
        ).cte("map_records_by_prod_id")

        # situation 2: rt_id = not_found
        agg_by_rt_id_cte = (
            select(
                (func.aggregate_strings(MapSkuRecord.prod_skus, ",")
                 .label("prod_skus")), 
                (func.aggregate_strings(MapSkuRecord.rt_skus, ",")
                 .label("rt_skus")), 
                MapSkuRecord.rt_id, 
                (func.aggregate_strings(MapSkuRecord.asins, ",")
                 .label("asins")))
            .where(and_(
                MapSkuRecord.create_time>=TimeHandler.start_date(), 
                MapSkuRecord.rt_id!="not_found"
            ))
            .group_by(MapSkuRecord.rt_id)
        ).cte("agg_by_rt_id")
        rn_of_asin_by_rt_id_cte = (
            select(
                func.row_number().over(
                    partition_by=MapSkuRecord.rt_id, 
                    order_by=(
                        MapSkuRecord.amz_rating, 
                        case(
                            (MapSkuRecord.rt_is_represent==True, 1), else_=0
                        ).desc()
                    )
                ).label("rn"), 
                MapSkuRecord.rt_id, 
                MapSkuRecord.asin, 
                MapSkuRecord.amz_rating, 
                MapSkuRecord.amz_avail_date
            )
            .where(and_(
                MapSkuRecord.create_time>=TimeHandler.start_date(), 
                MapSkuRecord.rt_id!="not_found", 
                MapSkuRecord.amz_rating!=None, 
                MapSkuRecord.amz_avail_date!=None
            ))
        ).cte("rn_of_asin_by_rt_id")
        rn_of_prod_id_by_rt_id_cte = (
            select(
                func.row_number().over(
                    partition_by=MapSkuRecord.rt_id, 
                    order_by=(
                        case(
                            (MapSkuRecord.rt_is_represent==True, 1), else_=0
                        ).desc(), 
                        case(
                            (MapSkuRecord.prod_is_represent==True, 1), else_=0
                        ).desc(), 
                        case(
                            (MapSkuRecord.prod_type==BBProdType.PRODUCT.display_name, 1), 
                            else_=0
                        ).desc(), 
                        MapSkuRecord.prod_id.asc()
                    )
                ).label("rn"), 
                MapSkuRecord.prod_id, 
                MapSkuRecord.rt_id
            )
            .where(and_(
                MapSkuRecord.create_time>=TimeHandler.start_date(), 
                MapSkuRecord.rt_id!="not_found", 
                MapSkuRecord.prod_id!="not_found"
            ))
        ).cte("rn_of_prod_id_by_rt_id")
        map_records_by_rt_id_cte = (
            select(
                agg_by_rt_id_cte.c.prod_skus, 
                rn_of_prod_id_by_rt_id_cte.c.prod_id, 
                agg_by_rt_id_cte.c.rt_skus, 
                agg_by_rt_id_cte.c.rt_id, 
                agg_by_rt_id_cte.c.asins, 
                rn_of_asin_by_rt_id_cte.c.asin, 
                rn_of_asin_by_rt_id_cte.c.amz_rating, 
                rn_of_asin_by_rt_id_cte.c.amz_avail_date
            )
            .join(
                rn_of_prod_id_by_rt_id_cte, 
                and_(
                    agg_by_rt_id_cte.c.rt_id==rn_of_prod_id_by_rt_id_cte.c.rt_id, 
                    rn_of_prod_id_by_rt_id_cte.c.rn==1
                ), 
                isouter=True
            )
            .join(
                rn_of_asin_by_rt_id_cte, 
                and_(
                    agg_by_rt_id_cte.c.rt_id==rn_of_asin_by_rt_id_cte.c.rt_id, 
                    rn_of_asin_by_rt_id_cte.c.rn==1
                ), 
                isouter=True
            )
        ).cte("map_records_by_rt_id")

        # union all
        map_records_cte = (
            select(map_records_by_prod_id_cte).union(
                select(map_records_by_rt_id_cte)
            )
        ).cte("map_records")

        query_stmt = (
            select(
                map_records_cte.c.prod_skus, 
                map_records_cte.c.prod_id, 
                map_records_cte.c.rt_skus, 
                map_records_cte.c.rt_id, 
                map_records_cte.c.asins, 
                map_records_cte.c.asin, 
                map_records_cte.c.amz_rating, 
                map_records_cte.c.amz_avail_date
            )
        )

        return query_stmt

    def update_map_record_category(self) -> Update:
        category_fm_prod_cte = (
            select(
                MapRecord.id, 
                MapRecord.prod_id, 
                MapTask.category
            )
            .join(
                MapTask, 
                and_(
                    MapTask.prod_id==MapRecord.prod_id, 
                    MapTask.prod_id!="not_found", 
                    MapRecord.create_time>=TimeHandler.start_date(), 
                    MapTask.create_time>=TimeHandler.start_date()
                ), 
                isouter=True
            )
            .group_by(MapRecord.id, MapRecord.prod_id, MapTask.category)
        ).cte("category_fm_prod")
        category_fm_rt_cte = (
            select(
                MapRecord.id, 
                MapRecord.rt_id, 
                MapTask.category
            )
            .join(
                MapTask, 
                and_(
                    MapTask.rt_id==MapRecord.rt_id, 
                    MapTask.rt_id!="not_found", 
                    MapRecord.create_time>=TimeHandler.start_date(), 
                    MapTask.create_time>=TimeHandler.start_date()
                ), 
                isouter=True
            )
            .group_by(MapRecord.id, MapRecord.rt_id, MapTask.category)
        ).cte("category_fm_rt")
        update_stmt = (
            update(MapRecord)
            .values(
                category=case(        
                    (
                        MapRecord.prod_id=="not_found", 
                        category_fm_rt_cte.c.category
                    ), 
                    else_=category_fm_prod_cte.c.category
                )
            )
            .where(and_(
                MapRecord.id==category_fm_prod_cte.c.id, 
                MapRecord.id==category_fm_rt_cte.c.id, 
                MapRecord.create_time>=TimeHandler.start_date()
            ))
        )
        return update_stmt
    
    def update_map_record_brand(self) -> Update:
        update_stmt = (
            update(MapRecord)
            .values(
                brand=AmzProdRecord.brand
            )
            .where(and_(
                MapRecord.asin==AmzProdRecord.asin, 
                AmzProdRecord.create_time>=TimeHandler.start_date(), 
            ))
        )
        return update_stmt
    
    def update_map_record_title(self) -> Update:
        query_map_records_with_title_cte = (
            select(
                MapRecord.id,
                MapRecord.prod_id, 
                ProdRecord.title.label("prod_title"), 
                MapRecord.asin, 
                AmzProdRecord.title.label("amz_title")
            )
            .join(
                ProdRecord, 
                and_(
                    ProdRecord.create_time>=TimeHandler.start_date(), 
                    ProdRecord.prod_sku==MapRecord.prod_id, 
                    MapRecord.create_time>=TimeHandler.start_date(), 
                ), 
                isouter=True
            )
            .join(
                AmzProdRecord, 
                and_(
                    AmzProdRecord.create_time>=TimeHandler.start_date(), 
                    AmzProdRecord.asin==MapRecord.asin, 
                    MapRecord.create_time>=TimeHandler.start_date()
                ), 
                isouter=True
            )
        ).cte("query_map_records_with_title")
        update_stmt = (
            update(MapRecord)
            .values(
                title=case(
                    (
                        MapRecord.prod_id=="not_found", 
                        query_map_records_with_title_cte.c.amz_title
                    ), 
                    else_=query_map_records_with_title_cte.c.prod_title
                )
            )
            .where(MapRecord.id==query_map_records_with_title_cte.c.id)
        )
        # # short version but only use amz title
        # update_stmt = (
        #     update(MapRecord)
        #     .values(
        #         title=AmzProdRecord.title
        #     )
        #     .where(and_(
        #         AmzProdRecord.create_time>=TimeHandler.start_date(), 
        #         MapRecord.asin==AmzProdRecord.asin, 
        #     ))
        # )
        return update_stmt
    
    def update_map_record_prod_specs(self) -> Update:
        query_cte = (
            select(
                MapRecord.id, 
                MapRecord.prod_id, 
                ProdRecord.selected_specs, 
            )
            .join(
                ProdRecord, 
                and_(
                    ProdRecord.create_time>=TimeHandler.start_date(), 
                    ProdRecord.prod_id==MapRecord.prod_id, 
                    MapRecord.create_time>=TimeHandler.start_date(), 
                    MapRecord.prod_id!="not_found"
                )
            )
            .cte("prod_selected_specs")
        )
        update_stmt = (
            update(MapRecord)
            .values(
                prod_specs=query_cte.c.selected_specs
            )
            .where(and_(
                MapRecord.id==query_cte.c.id, 
                MapRecord.prod_id==query_cte.c.prod_id, 
                MapRecord.create_time>=TimeHandler.start_date()
            ))
        )
        return update_stmt

    def update_map_record_rt_specs(self) -> Update:
        query_cte = (
            select(
                MapRecord.id, 
                MapRecord.rt_id, 
                RTRecord.selected_specs, 
            )
            .join(
                RTRecord, 
                and_(
                    RTRecord.create_time>=TimeHandler.start_date(), 
                    RTRecord.rt_id==MapRecord.rt_id, 
                    MapRecord.create_time>=TimeHandler.start_date(), 
                    MapRecord.rt_id!="not_found"
                )
            )
            .cte("rt_selected_specs")
        )
        update_stmt = (
            update(MapRecord)
            .values(
                rt_specs=query_cte.c.selected_specs
            )
            .where(and_(
                MapRecord.id==query_cte.c.id, 
                MapRecord.rt_id==query_cte.c.rt_id, 
                MapRecord.create_time>=TimeHandler.start_date()
            ))
        )
        return update_stmt
    
    def query_map_records_asins(self) -> Select:
        query_stmt = (
            select(
                MapRecord.id, 
                MapRecord.asins
            )
            .where(and_(
                MapRecord.create_time>=TimeHandler.start_date(), 
                MapRecord.last_year_trends==None
            ))
        )
        return query_stmt



class MapHandler:
    def __init__(self):
        self.db_manager = DatabaseManager()
        self.sql_stmts = SQLStatements()
        self.file_name = (
            f"manual_review_tasks_"
            f"{TimeHandler.recent_month()[0].strftime('%y-%m')}.xlsx"
        )
        return
    
    def is_progress_under(self, progress: Progress) -> bool:
        query_progresses_stmt = self.sql_stmts.query_progresses()
        progresses: list = self.db_manager.query_records(query_progresses_stmt)
        progresses.sort()
        match progress:
            case Progress.done | Progress.map_reviewed:
                if progresses == [progress]:
                    return True
            case Progress.map_need_review:
                if progresses == [Progress.map_grouped, Progress.map_need_review]:
                    return True
            case (Progress.map_grouped | Progress.map_create_asin | 
                  Progress.map_check_qualification):
                if progresses == [progress, Progress.map_rev_inactive]:
                    return True

        return False

    def check_mapping_results(self) -> None:
        update_stmts = [
            self.sql_stmts.update_type_one_tasks_stmt(), 
            self.sql_stmts.update_type_two_tasks_stmt(), 
            self.sql_stmts.update_type_three_tasks_stmt(), 
            self.sql_stmts.update_type_four_tasks_stmt(), 
            self.sql_stmts.update_type_five_tasks_stmt(), 
            self.sql_stmts.update_type_six_tasks_stmt(), 
            self.sql_stmts.update_manual_review_tasks_stmt(), 
        ]
        for stmt in update_stmts:
            self.db_manager.update_records(stmt)
        return

    def check_if_file_exists(self, file_name: str) -> bool:
        is_file_exist = os.path.isfile(file_name)
        return is_file_exist
    
    def create_manual_review_tasks_file(self) -> None:
        query_stmt = self.sql_stmts.query_manual_review_tasks_stmt()
        dataframe = pandas.read_sql(
            query_stmt, self.db_manager.connection.engine
        )
        if len(dataframe.index) == 0:
            print((f"[{TimeHandler.current_time()}] There is no need to review "
                   f"the results of mapping tasks"))
            return
        dataframe.to_excel(self.file_name, index=False)
        print((f"[{TimeHandler.current_time()}] Found {len(dataframe.index)} "
               f"rows of mapping tasks need to manual review. Please check the "
               f"file: {self.file_name} for more details."))
        return
    
    def read_checked_manual_review_tasks_file(self) -> DataFrame:
        # read file
        reviewed_results: DataFrame = pandas.read_excel(
            io=f"checked_{self.file_name}", 
            sheet_name="Sheet1", 
            converters={
                "id": int, 
                "prod_sku": str, 
                "prod_id": str, 
                "rt_sku": str, 
                "rt_id": str
            }
        )

        # fill null in id
        max_id = reviewed_results["id"].max()
        reviewed_results["id"] = numpy.where(
            reviewed_results["id"].isna(), 
            reviewed_results.index + max_id, 
            reviewed_results["id"]
        )

        # reset id as index
        reviewed_results.set_index("id", drop=True, inplace=True)
        
        return reviewed_results
    
    def update_checked_manual_review_tasks(self, reviewed_results: DataFrame) -> None:
        # create temp_map_tasks
        self.db_manager.create_table(TempMapTask)

        # insert reviewed_results
        reviewed_results.to_sql(
            name=TempMapTask.__tablename__, 
            con=self.db_manager.connection.engine, 
            if_exists="replace"
        )

        # update reviewed_regroup & reviewed_inactive & reviewed
        update_stmts = [
            self.sql_stmts.update_reviewed_tasks_stmt(Progress.map_rev_regroup), 
            self.sql_stmts.update_reviewed_tasks_stmt(Progress.map_rev_inactive), 
            self.sql_stmts.update_reviewed_tasks_stmt(Progress.map_reviewed)
        ]
        for stmt in update_stmts:
            self.db_manager.update_records(stmt)
    
        # insert reviewed_correction
        query_stmt = self.sql_stmts.query_reviewed_correction_tasks_stmt()
        records: list[TempMapTask] = self.db_manager.query_records(query_stmt)
        correction_tasks = []
        for record in records:
            correction_tasks.append(MapTask(
                category=record.category, 
                progress=Progress.map_grouped, 
                notes={"label": "map_correction", "content": record.notes}, 
                src=record.src, 
                src_id=record.src_id, 
                prod_sku=record.prod_sku, 
                prod_id=record.prod_id, 
                prod_url=record.prod_url, 
                rt_sku=record.rt_sku, 
                rt_id=record.rt_id, 
                rt_url=record.rt_url, 
                rt_variation=record.rt_variation, 
                rt_is_represent=record.rt_is_represent, 
                asin=record.asin, 
                amz_url=record.amz_url, 
                amz_brand_fm_upc=record.amz_brand_fm_upc, 
                group=record.group
            ))
        self.db_manager.insert_records(correction_tasks)

        # drop temp_map_tasks
        self.db_manager.drop_temp_table(TempMapTask)
        
        return

    def query_asins_of_this_month(self) -> list[str]:
        query_stmt = self.sql_stmts.query_no_duplicate_asins()
        asins = self.db_manager.query_records(query_stmt, True)
        return asins
    
    def check_if_asins_tasks_exist(self, data_source: DataSource) -> None:
        query_stmt = self.sql_stmts.query_amz_or_js_tasks_count(data_source)
        count = self.db_manager.query_records(query_stmt, True)[0]
        return True if count > 0 else False
    
    def create_amz_or_js_tasks(self, data_source: DataSource, 
                               asins: list[tuple[int, str, str]]):
        tasks = []
        for id, category, asin, amz_url in asins:
            match data_source:
                case DataSource.amz:
                    tasks.append(AmzProdTask(
                        category=category, map_task_id=id, asin=asin, url=amz_url
                    ))
                case DataSource.amz_rev:
                    rev_url = (f"https://www.amazon.com/dp/product-reviews/"
                               f"{asin}/ref=cm_cr_arp_d_viewopt_sr?"
                               f"sortBy=recent&"
                               f"reviewerType=all_reviews&"
                               f"filterByStar=all_stars&"
                               f"formatType=current_format")
                    tasks.append(AmzRevTask(
                        category=category, map_task_id=id, asin=asin, url=rev_url
                    ))
                case DataSource.js:
                    tasks.append(JSTask(
                        category=category, map_task_id=id, asin=asin
                    ))
        self.db_manager.insert_records(tasks)
        print((f"[{TimeHandler.current_time()}] Insert {len(tasks)} new tasks "
               f"for crawling {data_source} data"))
        return
    
    def update_tasks_progress(self, progress: Progress) -> None:
        update_stmt = self.sql_stmts.update_tasks_with_progress(progress)
        self.db_manager.update_records(update_stmt)
        return
    
    def is_ready_to_create_map_records(self) -> bool:

        ttl_records_stmt = (
            select(func.count(MapTask.id))
            .where(MapTask.create_time>=TimeHandler.start_date())
        )
        ttl_records = self.db_manager.query_records(ttl_records_stmt, True)[0]

        columns = [MapTask.prod_type, MapTask.amz_rating, MapTask.js_count]
        for column in columns:
            count_stmt = (
                select(func.count(MapTask.id))
                .where(and_(
                    MapTask.create_time>=TimeHandler.start_date(), 
                    column==None
                ))
            )
            count = self.db_manager.query_records(count_stmt, True)[0]
            if count == ttl_records:
                (print(f"[{TimeHandler.current_time()}] Please check "
                       f"{column} is updated."))
                return False
        
        (print(f"[{TimeHandler.current_time()}] All the info for creating "
               f"map records are ready"))
            
        return True
    
    def create_map_sku_records(self) -> None:
        query_stmt = self.sql_stmts.query_aggregated_skus_by_group()
        records = self.db_manager.query_records(query_stmt, True)
        map_sku_records = [
            MapSkuRecord(
                prod_skus=record.prod_skus, 
                prod_id=record.prod_id, 
                rt_skus=record.rt_skus, 
                rt_id=record.rt_id, 
                asins=record.asins, 
                asin=record.asin, 
                amz_rating=record.amz_rating, 
                amz_avail_date=record.amz_avail_date, 
                group=record.group
            ) for record in records
        ]
        self.db_manager.insert_records(map_sku_records)
        return
    
    def update_map_sku_records(self) -> None:
        update_stmts = [
            self.sql_stmts.update_map_skus_prod_type(), 
            self.sql_stmts.update_map_skus_prod_is_represent(), 
            self.sql_stmts.update_map_skus_rt_is_represent()
        ]
        for stmt in update_stmts:
            self.db_manager.update_records(stmt)
        return
    
    def create_map_records(self) -> None:
        query_stmt = self.sql_stmts.query_aggregated_id_by_ids()
        records = self.db_manager.query_records(query_stmt, True)
        map_records = [
            MapRecord(
                prod_skus=record.prod_skus, 
                prod_id=record.prod_id, 
                rt_skus=record.rt_skus, 
                rt_id=record.rt_id, 
                asins=record.asins, 
                asin=record.asin, 
                amz_rating=record.amz_rating, 
                amz_avail_date=record.amz_avail_date, 
                create_month=TimeHandler.start_date(),
            )
            for record in records
        ]
        self.db_manager.insert_records(map_records)
        return
    
    def udpate_map_records(self) -> None:
        # update category & brand & title & prod_specs & rt_specs
        update_stmts = [
            self.sql_stmts.update_map_record_category(), 
            self.sql_stmts.update_map_record_brand(), 
            self.sql_stmts.update_map_record_title(), 
            self.sql_stmts.update_map_record_prod_specs(), 
            self.sql_stmts.update_map_record_rt_specs()
        ]
        for stmt in update_stmts:
            self.db_manager.update_records(stmt)
        
        # update last month/year price/sales/revenue & trends
        calculator = Calculator()
        query_map_records_stmt = self.sql_stmts.query_map_records_asins()
        records = self.db_manager.query_records(query_map_records_stmt, True)
        last_month = TimeHandler.recent_month(1)
        last_year = TimeHandler.recent_year(1)
        # update_data = [
        #     {
        #         "id": id, 
        #         "last_month_price": calculator.average_price(asins.split(","), last_month[0], last_month[1]), 
        #         "last_month_sales": calculator.total_sales(asins.split(","), last_month[0], last_month[1]), 
        #         "last_month_revenue": calculator.total_revenues(asins.split(","), last_month[0], last_month[1]), 
        #         "last_year_price": calculator.average_price(asins.split(","), last_year[0], last_year[1]), 
        #         "last_year_sales": calculator.total_sales(asins.split(","), last_year[0], last_year[1]), 
        #         "last_year_revenue": calculator.total_revenues(asins.split(","), last_year[0], last_year[1]), 
        #         "last_year_trends": json.dumps(calculator.trends(asins.split(","), last_year[0], last_year[1]))
        #     }
        #     for id, asins in records
        # ]
        # self.db_manager.update_records(update(MapRecord), update_data)
        i = 0
        for id, asins in records:
            data = [{
                "id": id, 
                "last_month_price": calculator.average_price(asins.split(","), last_month[0], last_month[1]), 
                "last_month_sales": calculator.total_sales(asins.split(","), last_month[0], last_month[1]), 
                "last_month_revenue": calculator.total_revenues(asins.split(","), last_month[0], last_month[1]), 
                "last_year_price": calculator.average_price(asins.split(","), last_year[0], last_year[1]), 
                "last_year_sales": calculator.total_sales(asins.split(","), last_year[0], last_year[1]), 
                "last_year_revenue": calculator.total_revenues(asins.split(","), last_year[0], last_year[1]), 
                "last_year_trends": json.dumps(calculator.trends(asins.split(","), last_year[0], last_year[1]))
            }]
            self.db_manager.update_records(update(MapRecord), data)
            i += 1
            print((f"[{TimeHandler.current_time()}] Updated map records with id={id}. "
                   f"Remains: {i}/{len(records)}"))

        return