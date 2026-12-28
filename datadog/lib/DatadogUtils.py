import json
import threading
from concurrent.futures import ThreadPoolExecutor

from .DatadogClient import DatadogClient

_client_local = threading.local()


def _get_client(api_key, application_key, site):
    client = getattr(_client_local, "client", None)
    if client is None:
        client = DatadogClient(api_key, application_key, site)
        _client_local.client = client
    return client


def get_individual_dashboard_json(dash_id, api_key, application_key, site):
    response = _get_client(api_key, application_key, site).get_dashboard(dash_id)
    return json.loads(response.content)


def get_raw_dashboards(api_key, application_key, site=None, max_workers=8):
    """Fetch every dashboard in the org as raw JSON dicts.

    Raises on any API error rather than returning a partial backup.
    """
    client = DatadogClient(api_key, application_key, site)
    all_dashboards = client.get_dashboard_list().json()["dashboards"]
    dash_ids = [d["id"] for d in all_dashboards]
    if not dash_ids:
        return []

    with ThreadPoolExecutor(max_workers=max_workers) as pool:
        return list(
            pool.map(
                lambda dash_id: get_individual_dashboard_json(
                    dash_id, api_key, application_key, site
                ),
                dash_ids,
            )
        )
