import os

import requests


class DatadogClient(object):

    # Fields returned by GET /dashboard that must not be sent back on write
    READ_ONLY_DASHBOARD_FIELDS = {
        "id",
        "url",
        "author_handle",
        "author_name",
        "created_at",
        "modified_at",
    }

    def __init__(self, api_key, application_key, site=None):
        if not api_key or not application_key:
            raise ValueError("DATADOG_API_KEY and DATADOG_APP_KEY must be set")
        self.session = requests.Session()
        self.session.headers.update({"DD-API-KEY": api_key})
        self.session.headers.update({"DD-APPLICATION-KEY": application_key})
        site = site or os.getenv("DATADOG_SITE", "datadoghq.com")
        self.base_url = f"https://api.{site}/api/v1"

    def _request(self, method, path, **kwargs):
        response = self.session.request(method, f"{self.base_url}{path}", **kwargs)
        response.raise_for_status()
        return response

    def get_dashboard_list(self):
        return self._request("GET", "/dashboard")

    def get_dashboard(self, dashboard_id):
        return self._request("GET", f"/dashboard/{dashboard_id}")

    def create_dashboard(self, payload):
        return self._request("POST", "/dashboard", json=payload)

    def update_dashboard(self, dashboard_id, payload):
        return self._request("PUT", f"/dashboard/{dashboard_id}", json=payload)

    @classmethod
    def dashboard_payload(cls, dashboard):
        return {
            k: v for k, v in dashboard.items()
            if k not in cls.READ_ONLY_DASHBOARD_FIELDS
        }
