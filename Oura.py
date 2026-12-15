"""Oura API v2 client with OAuth2 support.

Setup and run
-------------
1. Use Python 3.10 or newer.
2. Install the optional requests package for a faster HTTP implementation:
       python3 -m pip install requests
   The file will use only Python's standard library if requests is not installed.
3. Set an access token in the shell before running:
       export OURA_ACCESS_TOKEN="your_personal_access_token"
   Never put the token directly in this source file or commit it to Git.
4. Optionally set a descriptive User-Agent:
       export OURA_USER_AGENT="YourAppName/1.0"
5. Run the example from the directory that contains this file:
       python3 Oura.py

The request dates in the example's __main__ block can be changed to an inclusive
ISO-8601 date range (YYYY-MM-DD). Use the OAuth2 helper classes instead of a
personal access token when the application needs to authorize other users.
"""

from __future__ import annotations

import json
import os
from datetime import date, datetime, timedelta, timezone
from typing import Any, Iterator, Mapping
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urljoin, urlsplit, urlunsplit
from urllib.request import Request, urlopen

try:
    import requests
except ImportError:
    requests = None


BASE_URL = "https://api.ouraring.com/v2"
AUTHORIZE_URL = "https://cloud.ouraring.com/oauth/authorize"
TOKEN_URL = "https://api.ouraring.com/oauth/token"
USER_AGENT = os.getenv("OURA_USER_AGENT", "YourAppName/1.0")

COLLECTIONS = {
    "daily_activity",
    "daily_cardiovascular_age",
    "daily_readiness",
    "daily_resilience",
    "daily_sleep",
    "daily_spo2",
    "daily_stress",
    "enhanced_tag",
    "heartrate",
    "personal_info",
    "rest_mode_period",
    "ring_battery",
    "ring_configuration",
    "session",
    "sleep",
    "sleep_time",
    "tag",
    "vO2_max",
    "workout",
}


class OuraAPIError(RuntimeError):
    """Unsuccessful HTTP response from Oura."""

    def __init__(
        self, status_code: int, details: str, headers: Mapping[str, Any]
    ) -> None:
        super().__init__(f"Oura API HTTP {status_code}: {details}")
        self.status_code = status_code
        self.headers = headers


def _error_details(body: str) -> str:
    try:
        return str(json.loads(body))
    except (ValueError, TypeError):
        return body


def _request_json(
    method: str,
    url: str,
    *,
    headers: Mapping[str, str] | None = None,
    params: Mapping[str, Any] | None = None,
    data: Mapping[str, Any] | None = None,
    timeout: float = 30,
    session: Any = None,
) -> Any:
    """Make an HTTP request with requests, or urllib when requests is unavailable."""
    if requests is not None:
        requester = session or requests
        response = requester.request(
            method,
            url,
            headers=dict(headers or {}),
            params=params,
            data=data,
            timeout=timeout,
        )
        if not response.ok:
            try:
                details = str(response.json())
            except ValueError:
                details = response.text
            raise OuraAPIError(response.status_code, details, response.headers)
        return response.json()

    if params:
        parts = urlsplit(url)
        query = urlencode(params, doseq=True)
        url = urlunsplit(
            (parts.scheme, parts.netloc, parts.path,
             "&".join(filter(None, (parts.query, query))), parts.fragment)
        )

    request_headers = dict(headers or {})
    body = urlencode(data).encode() if data is not None else None
    if body is not None:
        request_headers.setdefault(
            "Content-Type", "application/x-www-form-urlencoded"
        )

    request = Request(url, data=body, headers=request_headers, method=method)
    try:
        with urlopen(request, timeout=timeout) as response:
            return json.loads(response.read().decode("utf-8"))
    except HTTPError as err:
        details = err.read().decode("utf-8", errors="replace")
        raise OuraAPIError(
            err.code, _error_details(details), err.headers
        ) from err


class OuraAuth:
    """OAuth2 authorization-code and refresh-token helper."""

    def __init__(
        self, client_id: str, client_secret: str, *, timeout: float = 30
    ) -> None:
        self.client_id = client_id
        self.client_secret = client_secret
        self.timeout = timeout

    def authorize_url(
        self,
        *,
        redirect_uri: str,
        state: str,
        scope: str | None = None,
    ) -> str:
        params = {
            "response_type": "code",
            "client_id": self.client_id,
            "redirect_uri": redirect_uri,
            "state": state,
        }
        if scope:
            params["scope"] = scope
        return f"{AUTHORIZE_URL}?{urlencode(params)}"

    def exchange_code(self, code: str, *, redirect_uri: str) -> dict[str, Any]:
        return _request_json(
            "POST",
            TOKEN_URL,
            data={
                "grant_type": "authorization_code",
                "code": code,
                "redirect_uri": redirect_uri,
                "client_id": self.client_id,
                "client_secret": self.client_secret,
            },
            timeout=self.timeout,
        )

    def refresh_token(self, refresh_token: str) -> dict[str, Any]:
        return _request_json(
            "POST",
            TOKEN_URL,
            data={
                "grant_type": "refresh_token",
                "refresh_token": refresh_token,
                "client_id": self.client_id,
                "client_secret": self.client_secret,
            },
            timeout=self.timeout,
        )


class OuraClient:
    """Authenticated client for Oura API v2 user-collection routes."""

    def __init__(
        self,
        access_token: str | None = None,
        *,
        user_agent: str = USER_AGENT,
        timeout: float = 30,
        sandbox: bool = False,
    ) -> None:
        token = access_token or os.getenv("OURA_ACCESS_TOKEN")
        if not token:
            raise ValueError("Pass access_token or set OURA_ACCESS_TOKEN.")
        if not user_agent.strip():
            raise ValueError("Requests require a descriptive User-Agent.")

        prefix = "/sandbox" if sandbox else ""
        self.url = f"{BASE_URL}{prefix}/usercollection"
        self.timeout = timeout
        self.headers = {
            "Authorization": f"Bearer {token}",
            "User-Agent": user_agent,
            "Accept": "application/json",
        }
        self.session = requests.Session() if requests is not None else None

    def _get(self, path: str, params: Mapping[str, Any] | None = None) -> Any:
        url = f"{self.url}/{path}"
        if self.session is not None:
            return _request_json(
                "GET", url, headers=self.headers, params=params,
                timeout=self.timeout, session=self.session,
            )
        return _request_json(
            "GET", url, headers=self.headers, params=params,
            timeout=self.timeout,
        )

    def collection(self, name: str, **params: Any) -> dict[str, Any]:
        """Return one raw page from a collection."""
        if name not in COLLECTIONS:
            raise ValueError(f"Unsupported collection: {name!r}")
        return self._get(name, params or None)

    def document(self, name: str, document_id: str) -> dict[str, Any]:
        """Fetch one document by ID."""
        if name not in COLLECTIONS or name == "personal_info":
            raise ValueError(f"No document route for collection: {name!r}")
        return self._get(f"{name}/{document_id}")

    def iter_collection(
        self, name: str, **params: Any
    ) -> Iterator[dict[str, Any]]:
        """Yield records from all pages of a collection."""
        query = dict(params)
        seen_tokens: set[str] = set()

        while True:
            page = self.collection(name, **query)
            yield from page.get("data", [])

            token = page.get("next_token")
            if not token:
                break
            if token in seen_tokens:
                raise RuntimeError(f"Repeated pagination cursor: {token!r}")

            seen_tokens.add(token)
            query["next_token"] = token

    def _all(self, name: str, **params: Any) -> list[dict[str, Any]]:
        return list(self.iter_collection(name, **params))

    @staticmethod
    def _date_params(
        start_date: str | None, end_date: str | None
    ) -> dict[str, str]:
        end = date.fromisoformat(end_date) if end_date else date.today()
        start = (
            date.fromisoformat(start_date)
            if start_date
            else end - timedelta(days=1)
        )
        return {"start_date": start.isoformat(), "end_date": end.isoformat()}

    def _dated(
        self,
        name: str,
        start_date: str | None,
        end_date: str | None,
        document_id: str | None,
    ) -> list[dict[str, Any]] | dict[str, Any]:
        if document_id:
            return self.document(name, document_id)
        return self._all(name, **self._date_params(start_date, end_date))

    def get_personal_info(self) -> dict[str, Any]:
        return self._get("personal_info")

    def get_daily_sleep(
        self, start_date: str | None = None, end_date: str | None = None,
        document_id: str | None = None,
    ) -> Any:
        return self._dated("daily_sleep", start_date, end_date, document_id)

    def get_daily_activity(
        self, start_date: str | None = None, end_date: str | None = None,
        document_id: str | None = None,
    ) -> Any:
        return self._dated("daily_activity", start_date, end_date, document_id)

    def get_daily_readiness(
        self, start_date: str | None = None, end_date: str | None = None,
        document_id: str | None = None,
    ) -> Any:
        return self._dated("daily_readiness", start_date, end_date, document_id)

    def get_daily_spo2(
        self, start_date: str | None = None, end_date: str | None = None,
        document_id: str | None = None,
    ) -> Any:
        return self._dated("daily_spo2", start_date, end_date, document_id)

    def get_daily_stress(
        self, start_date: str | None = None, end_date: str | None = None,
        document_id: str | None = None,
    ) -> Any:
        return self._dated("daily_stress", start_date, end_date, document_id)

    def get_daily_resilience(
        self, start_date: str | None = None, end_date: str | None = None,
        document_id: str | None = None,
    ) -> Any:
        return self._dated("daily_resilience", start_date, end_date, document_id)

    def get_daily_cardiovascular_age(
        self, start_date: str | None = None, end_date: str | None = None,
        document_id: str | None = None,
    ) -> Any:
        return self._dated(
            "daily_cardiovascular_age", start_date, end_date, document_id
        )

    def get_vo2_max(
        self, start_date: str | None = None, end_date: str | None = None,
        document_id: str | None = None,
    ) -> Any:
        return self._dated("vO2_max", start_date, end_date, document_id)

    def get_enhanced_tag(
        self, start_date: str | None = None, end_date: str | None = None,
        document_id: str | None = None,
    ) -> Any:
        return self._dated("enhanced_tag", start_date, end_date, document_id)

    def get_rest_mode_period(
        self, start_date: str | None = None, end_date: str | None = None,
        document_id: str | None = None,
    ) -> Any:
        return self._dated("rest_mode_period", start_date, end_date, document_id)

    def get_sleep_periods(
        self, start_date: str | None = None, end_date: str | None = None,
        document_id: str | None = None,
    ) -> Any:
        return self._dated("sleep", start_date, end_date, document_id)

    def get_sleep_time(
        self, start_date: str | None = None, end_date: str | None = None,
        document_id: str | None = None,
    ) -> Any:
        return self._dated("sleep_time", start_date, end_date, document_id)

    def get_sessions(
        self, start_date: str | None = None, end_date: str | None = None,
        document_id: str | None = None,
    ) -> Any:
        return self._dated("session", start_date, end_date, document_id)

    def get_tags(
        self, start_date: str | None = None, end_date: str | None = None,
        document_id: str | None = None,
    ) -> Any:
        return self._dated("tag", start_date, end_date, document_id)

    def get_workouts(
        self, start_date: str | None = None, end_date: str | None = None,
        document_id: str | None = None,
    ) -> Any:
        return self._dated("workout", start_date, end_date, document_id)

    def get_ring_configuration(
        self, document_id: str | None = None
    ) -> Any:
        if document_id:
            return self.document("ring_configuration", document_id)
        return self._all("ring_configuration")

    def _datetime_params(
        self, start_datetime: str | None, end_datetime: str | None
    ) -> dict[str, str]:
        end = (
            datetime.fromisoformat(end_datetime)
            if end_datetime
            else datetime.now(timezone.utc)
        )
        start = (
            datetime.fromisoformat(start_datetime)
            if start_datetime
            else end - timedelta(days=1)
        )
        return {
            "start_datetime": start.isoformat(),
            "end_datetime": end.isoformat(),
        }

    def _sample_collection(
        self,
        name: str,
        start_datetime: str | None,
        end_datetime: str | None,
        latest: bool | None,
    ) -> list[dict[str, Any]]:
        if latest:
            return self._all(name)
        return self._all(
            name, **self._datetime_params(start_datetime, end_datetime)
        )

    def get_heart_rate(
        self,
        start_datetime: str | None = None,
        end_datetime: str | None = None,
        latest: bool | None = None,
    ) -> list[dict[str, Any]]:
        return self._sample_collection(
            "heartrate", start_datetime, end_datetime, latest
        )

    def get_ring_battery_level(
        self,
        start_datetime: str | None = None,
        end_datetime: str | None = None,
        latest: bool | None = None,
    ) -> list[dict[str, Any]]:
        return self._sample_collection(
            "ring_battery", start_datetime, end_datetime, latest
        )

    def close(self) -> None:
        if self.session is not None:
            self.session.close()

    def __enter__(self) -> OuraClient:
        return self

    def __exit__(self, *_: object) -> None:
        self.close()


if __name__ == "__main__":
    # Run this example only after exporting OURA_ACCESS_TOKEN in the shell.
    # For production, pass the token explicitly to OuraClient(access_token=...)
    # and keep it out of source control.
    with OuraClient() as oura:
        for record in oura.get_daily_sleep(
            start_date="2023-01-01", end_date="2023-01-07"
        ):
            print(record)
