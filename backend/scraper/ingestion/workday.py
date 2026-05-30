import pandas as pd
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import (
    StaleElementReferenceException,
    NoSuchElementException
)

from base import BaseClient
from utils.data_types import JobCardInfo, JobDescriptionInfo
from utils.workday import WorkdayUtils
import re
from datetime import date, datetime, timedelta
from typing import Optional
import time



class WorkdayClient(BaseClient):
    def __init__(self, priority_dfs: dict[int, pd.DataFrame], max_retries):
        self.utils = WorkdayUtils()
        self.priority_dfs = priority_dfs
        self.max_retries = max_retries
    
    def open_jobs_page(self, url: str):
        self.driver.get(url)

    def process_job_card(self, item):
        card, current_page = item

        job = self.utils.parse_job_card(card, current_page)

        if self.utils.passes_preliminary_filters(
            job,
            self.config["BLOCKED_TITLE_WORDS"],
            self.config["BLOCKED_COUNTRIES"]
        ):
            return job

        return None

    def stage_one(self, url: str, max_retries):
        print("------------Proceeding with initial filtering------------")
        self.open_jobs_page(url)

        all_cards = []

        while True:
            section = self.utils.wait_for_valid_job_section()

            pagination = self.utils.get_pagination_info(section)
            if not pagination:
                break

            current_page, total_pages = pagination

            cards = self.utils.get_job_cards(section)

            all_cards.extend(
                (card, current_page)
                for card in cards
            )

            if current_page == total_pages:
                break

            self.utils.navigate_to_next_page()

        candidate_jobs, eliminated, failed = self.process_with_retries(
            items=all_cards,
            processor=self.process_job_card,
            max_retries=max_retries
        )

        print(f"------------Stage one permanent failures: {len(failed)}------------")
        print(f"------------Removed {eliminated} jobs at initial filtering------------")

        return candidate_jobs
    
    def process_job_description(self, job: JobCardInfo):
        job_description_info = self.utils.parse_job_description(job.link)

        if not self.utils.passes_secondary_filters(
            job_description_info,
            self.config["DEGREES"],
            self.config["MIN_YOE"],
            self.config["MAX_YOE"]
        ):
            return None

        return job
    
    def stage_two(self, candidate_jobs, max_retries):
        print(f"------------Proceeding with secondary filtering, {len(candidate_jobs)} remaining------------")
        filtered_jobs, eliminated, failed = self.process_with_retries(
            items=candidate_jobs,
            processor=self.process_job_description,
            max_retries=max_retries
        )
        print(f"------------Stage two permanent failures: {len(failed)}------------")
        print(f"------------Removed {eliminated} jobs at initial filtering------------")
        return filtered_jobs


    def run(self, url: str):
        try:
            candidate_jobs = self.stage_one(url,self. max_retries)
            filtered_jobs = self.stage_two(candidate_jobs, self.max_retries)
            return filtered_jobs
        
        except Exception as e:
            print("------------Encountered error while scraping for this company, returning empty array------------")
            print(e)
            