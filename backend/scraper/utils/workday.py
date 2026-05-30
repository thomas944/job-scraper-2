from general import *
from datetime import datetime
from constants import STATE_NAMES, STATE_ABBR, DESIRED_COUNTRY
from data_types import JobCardInfo, JobDescriptionInfo
import pandas as pd
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import (
    StaleElementReferenceException,
    NoSuchElementException
)

import re
from datetime import date, datetime, timedelta
from data_types import JobCardInfo, JobDescriptionInfo
from typing import Optional
import time


class WorkdayUtils:
    def passes_preliminary_filters(job: JobCardInfo, BLOCKED_TITLE_WORDS, BLOCKED_COUNTRIES) -> bool:
        if job.posted_date == datetime(1999, 1, 1):
            return False
        title = job.title.lower()
        for word in BLOCKED_TITLE_WORDS:
            if word in title:
                return False
        
        location = job.location.lower()
        for word in BLOCKED_COUNTRIES:
            if word in location:
                return False
        for abbr in STATE_ABBR:
            if abbr in location:
                return True
            
        for state in STATE_NAMES:
            if state in location:
                return True
            
        for country in DESIRED_COUNTRY:
            if country in location:
                return True
        
        return False

    def passes_secondary_filters(job: JobDescriptionInfo, DEGREES, MIN_YOE, MAX_YOE) -> bool:
        if "Master's" in job.degrees and "Master's" not in DEGREES:
            return False
        if "PhD" in job.degrees and "PhD" not in DEGREES:
            return False
        
        if job.min_yoe and job.max_yoe:
            if not max(job.min_yoe, MIN_YOE) <= min(job.max_yoe, MAX_YOE):
                return False
        
        return True

    def get_job_results_section(self):

        return WebDriverWait(self.driver, 20).until(
            EC.presence_of_element_located(
                (By.CSS_SELECTOR, "section[data-automation-id='jobResults']")
            )
        )
    
    def wait_for_valid_job_section(self):

        def section_is_ready(driver):

            try:
                section = driver.find_element(
                    By.CSS_SELECTOR,
                    "section[data-automation-id='jobResults']"
                )

                cards = section.find_elements(By.XPATH, ".//li")

                if len(cards) == 0:
                    return False

                titles = section.find_elements(
                    By.CSS_SELECTOR,
                    "a[data-automation-id='jobTitle']"
                )

                if len(titles) == 0:
                    return False

                # ensure at least some titles are non-empty
                for t in titles:
                    if t.text.strip():
                        return True

                return False

            except:
                return False

        WebDriverWait(self.driver, 30).until(section_is_ready)

        return self.driver.find_element(
            By.CSS_SELECTOR,
            "section[data-automation-id='jobResults']"
        )
   
    def get_pagination_info(self, section):
        try:
            ul = section.find_element(
                By.CSS_SELECTOR,
                "ul[role='list']"
            )
        except:
            return None


        aria_label = ul.get_attribute("aria-label")

        # Example:
        # "Page 1 of 54"

        match = re.search(r'Page\s+(\d+)\s+of\s+(\d+)', aria_label)

        if not match:
            return None

        current_page = int(match.group(1))
        total_pages = int(match.group(2))

        return current_page, total_pages
            # "current_page": current_page,
            # "total_pages": total_pages
        
    def get_job_cards(self, section):
        jobs_list = section.find_element(
            By.CSS_SELECTOR,
            "ul[role='list']"
        )

        cards = jobs_list.find_elements(
            By.XPATH,
            "./li"
        )

        return cards
    
    def parse_posted_date(self, date_text: str) -> Optional[date]:
        if not date_text:
            return None, None

        text = date_text.strip().lower()
        now = self.today.date()

        visited = None

        # Today
        if "today" in text:
            visited = now

        # Yesterday
        elif "yesterday" in text:
            visited = now - timedelta(days=1)

        # 30+ days ago
        elif "30+" in text:
            visited = date(1999, 1, 1)

        # X days ago
        elif match := re.search(r"(\d+)\s+day", text):
            days_old = int(match.group(1))
            visited = now - timedelta(days=days_old)

        # X weeks ago
        elif match := re.search(r"(\d+)\s+week", text):
            weeks = int(match.group(1))
            days_old = weeks * 7
            visited = now - timedelta(days=days_old)

        # X months ago
        elif match := re.search(r"(\d+)\s+month", text):
            months = int(match.group(1))
            days_old = months * 30
            visited = now - timedelta(days=days_old)

        if visited is None:
            return None, None

        return visited

    def parse_job_card(self, card, page) -> JobCardInfo:
        try:

            title_el = card.find_element(
                By.CSS_SELECTOR,
                "a[data-automation-id='jobTitle']"
            )

            title = title_el.text.strip()

            link = title_el.get_attribute("href")

        except:
            title = None
            link = None

        # LOCATION
        try:

            location_el = card.find_element(
                By.CSS_SELECTOR,
                "div[data-automation-id='locations'] dd"
            )

            location = location_el.text.strip()

        except:
            location = None

        # REMOTE TYPE
        try:

            remote_el = card.find_element(
                By.CSS_SELECTOR,
                "div[data-automation-id='remoteType'] dd"
            )

            remote_type = remote_el.text.strip()

        except:
            remote_type = None

        # POSTED DATE
        try:

            posted_el = card.find_element(
                By.CSS_SELECTOR,
                "div[data-automation-id='postedOn'] dd"
            )

            posted_date = posted_el.text.strip()

        except:
            posted_date = None

        # JOB ID
        try:

            job_id_el = card.find_element(
                By.CSS_SELECTOR,
                "ul[data-automation-id='subtitle'] li"
            )

            job_id = job_id_el.text.strip()

        except:
            job_id = None

        posted_date = self.parse_posted_date(posted_date)
        jobInfo = JobCardInfo(
            page=page,
            title=title,
            location=location,
            remote_type=remote_type,
            posted_date=posted_date,
            job_id=job_id,
            parsed_date=self.today.date(),
            link=link,
        )

        return jobInfo
    
    def navigate_to_next_page(self):
        try:
            old_section = self.get_job_results_section()

            old_cards = self.get_job_cards(old_section)

            next_button = old_section.find_element(
                By.CSS_SELECTOR,
                "button[aria-label='next']"
            )

            self.driver.execute_script(
                "arguments[0].scrollIntoView(true);",
                next_button
            )

            next_button.click()

            # wait for old DOM to disappear
            WebDriverWait(self.driver, 30).until(
                EC.staleness_of(old_cards[0])
            )

            return True

        except Exception as e:

            print(f"Failed to navigate: {e}")

            return False
        
    def parse_job_description(self, url: str) -> JobDescriptionInfo:
        self.driver.get(url)

        # wait for page load
        WebDriverWait(self.driver, 30).until(
            lambda d: d.execute_script("return document.readyState") == "complete"
        )
        
        selectors = [
            (By.CSS_SELECTOR, "div[data-automation-id='jobPostingDescription']"),
            (By.CSS_SELECTOR, "div.job-description"),
            (By.CSS_SELECTOR, "[data-automation-id*='description']")
        ]
         # wait for description container
        # description_el = WebDriverWait(self.driver, 30).until(
        #     EC.presence_of_element_located(
        #         (By.CSS_SELECTOR, "div[data-automation-id='jobPostingDescription']")
        #     )
        # )

        description_el = None
        for sel in selectors:
            try:
                description_el = WebDriverWait(self.driver, 10).until(
                    EC.presence_of_element_located(sel)
                )
                break
            except:
                continue

        if not description_el:
            print(url)
            raise Exception("Job description not found")

        raw_text = description_el.text
        yoe = self._yoe_parser.parse(raw_text)
        salary = self._salary_parser.parse(raw_text)

        jobDescriptionInfo = JobDescriptionInfo(
            end_date=None,
            min_yoe=yoe.min_years,
            max_yoe=yoe.max_years,
            degrees=yoe.degrees,
            min_salary=salary.min_salary,
            max_salary=salary.max_salary,
            pay_type=salary.pay_type
        )

        return jobDescriptionInfo
    
    def format_row(self, jobCard: JobCardInfo, jobDesc: JobDescriptionInfo):
        row = {}

        if jobCard.page:
            row["page"] = jobCard.page
        
        if jobCard.title:
            row["title"] = jobCard.title

        if jobCard.posted_date:
            row["posted_date"] = jobCard.posted_date

        if jobDesc.min_yoe and jobDesc.max_yoe:
            row["yoe_range"] = f"{jobDesc.min_yoe},{jobDesc.max_yoe}"
        elif jobDesc.min_yoe:
            row["yoe"] = jobDesc.min_yoe
        elif jobDesc.max_yoe:
            row["yoe"] = jobDesc.max_yoe

        if jobCard.link:
            row["link"] = jobCard.link

        if jobCard.job_id:
            row["id"] = jobCard.job_id
        
        if jobDesc.degrees:
            row["degree"] = jobDesc.degrees
        
        if jobCard.location:
            row["location"] = jobCard.location
        
        if jobDesc.min_salary and jobDesc.max_salary:
            row["salary_range"] = f"{jobDesc.min_salary},{jobDesc.max_salary}"
        elif jobDesc.min_salary:
            row["salary"] = jobDesc.min_salary
        elif jobDesc.max_salary:
            row["salary"] = jobDesc.max_salary
        
        if jobCard.parsed_date:
            row["parsed_date"] = jobCard.parsed_date

        return row
