from ingestion.workday import WorkdayClient
from base import BasePipeline

class WorkdayPipeline(BasePipeline):
    def __init__(self, companies):
        self.client = WorkdayClient(max_retries=1)
        self.companies = companies

    # def run(self):
