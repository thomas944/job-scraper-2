from dataclasses import dataclass, field
from typing import Optional
from datetime import datetime

@dataclass
class JobCardInfo:
    page: Optional[str]
    title: Optional[str]
    location: Optional[str]
    remote_type: Optional[str]
    posted_date: Optional[datetime]
    job_id: Optional[str]
    parsed_date: datetime
    link: Optional[str]
    days_old: Optional[int]

@dataclass
class JobDescriptionInfo:
    end_date: Optional[str]
    min_yoe: Optional[float]
    max_yoe: Optional[float]
    degrees: list[str]
    min_salary: Optional[float]
    max_salary: Optional[float]
    pay_type: str

@dataclass
class Experience:
    """
    Parsed years-of-experience result from a job description.

    Attributes:
        min_years:  Lower bound (or exact value) of required experience.
                    Equals max_years when only a single value was found.
        max_years:  Upper bound; equals min_years for non-range results.
        degrees:    Detected degree requirements, highest first.
                    e.g. ["PhD", "Master's"] or ["Bachelor's"]
        source:     Which extraction level produced the result.
                    One of: "section" | "regex" | "probabilistic" |
                            "degree_only" | "not_found"
    """

    min_years: Optional[float] = None
    max_years: Optional[float] = None
    degrees: list[str] = field(default_factory=list)
    source: str = "not_found"

@dataclass
class Salary:
    """
    Parsed salary / compensation result from a job description.

    Attributes:
        min_salary:  Lowest salary value found (normalised to pay_type unit).
        max_salary:  Highest salary value found.
        pay_type:    "annual" | "hourly" | "unknown"
        all_values:  Every individual salary figure found, sorted ascending.
        source:      "found" | "not_found"
    """
    min_salary: Optional[float] = None
    max_salary: Optional[float] = None
    pay_type: str = "unknown"
    all_values: list[float] = field(default_factory=list)
    source: str = "not_found"
