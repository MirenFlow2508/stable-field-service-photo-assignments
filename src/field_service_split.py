"""Stable field-service assignment for a photo-led work-order workflow."""

from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from typing import Any, Callable


base_url = "https://api.infrai.cc"


class InfraiError(RuntimeError):
    """An API envelope reported a business result the service should handle."""

    def __init__(self, code: str, detail: Any, status: int):
        super().__init__(f"{code}: {detail}")
        self.code = code
        self.detail = detail
        self.status = status


class InfraiClient:
    def __init__(self, api_key: str, opener: Callable[..., Any] | None = None):
        self.api_key = api_key
        self.opener = opener or urllib.request.urlopen

    def call(self, method: str, path: str, query: dict[str, str] | None = None) -> dict[str, Any]:
        url = f"{base_url}{path}"
        if query:
            url = f"{url}?{urllib.parse.urlencode(query)}"
        request = urllib.request.Request(
            url,
            method=method,
            headers={"Authorization": f"Bearer {self.api_key}", "Accept": "application/json"},
        )
        for attempt in range(3):
            try:
                response = self.opener(request, timeout=20)
                status = getattr(response, "status", 200)
                body = json.loads(response.read().decode("utf-8"))
            except urllib.error.HTTPError as exc:
                status = exc.code
                body = json.loads(exc.read().decode("utf-8"))
                response = exc
            except (urllib.error.URLError, TimeoutError) as exc:
                if attempt == 2:
                    raise RuntimeError(f"Infrai transport error: {exc}") from exc
                time.sleep(2**attempt)
                continue

            if status == 429 and attempt < 2:
                retry_after = 0
                headers = getattr(response, "headers", {})
                try:
                    retry_after = int(headers.get("Retry-After", "0"))
                except (TypeError, ValueError):
                    retry_after = 0
                time.sleep(retry_after or 2**attempt)
                continue
            if status >= 500 and attempt < 2:
                time.sleep(2**attempt)
                continue
            if not body.get("ok"):
                error = body.get("error") or {}
                raise InfraiError(str(error.get("code", "REQUEST_REJECTED")), error, status)
            if status >= 500:
                raise RuntimeError(f"Infrai server response: {status}")
            return body.get("data") or {}
        raise RuntimeError("Infrai request did not complete")

    def get_user(self, user_id: str) -> dict[str, Any]:
        return self.call("GET", f"/v1/auth/user/get/{urllib.parse.quote(user_id, safe='')}")

    def get_flag_value(self, key: str, user_id: str) -> Any:
        data = self.call("GET", f"/v1/flags/get_value/{urllib.parse.quote(key, safe='')}", {"user_id": user_id})
        return data.get("value", data)


@dataclass(frozen=True)
class WorkOrder:
    work_order_id: str
    user_id: str
    photo_count: int
    dispatch_status: str
    follow_up_due: bool


@dataclass(frozen=True)
class Assignment:
    user_id: str
    variant: str
    follow_up_queue: str


def assign_work_order(client: InfraiClient, work_order: WorkOrder, flag_key: str) -> Assignment:
    """Resolve the user and use that same ID for stable experiment bucketing."""
    user = client.get_user(work_order.user_id)
    resolved_id = str(user.get("id", work_order.user_id))
    value = client.get_flag_value(flag_key, resolved_id)
    variant = str(value.get("variant", value)) if isinstance(value, dict) else str(value)
    queue = "creator-follow-up" if work_order.follow_up_due else "dispatch-monitoring"
    return Assignment(resolved_id, variant, queue)


def main() -> None:
    api_key = os.environ["INFRAI_API_KEY"]
    user_id = os.environ.get("FIELD_SERVICE_USER_ID", "replace-with-a-real-user-id")
    flag_key = os.environ.get("FIELD_SERVICE_FLAG_KEY", "field-service-photo-follow-up")
    work_order = WorkOrder("wo-1007", user_id, 4, "dispatched", True)
    result = assign_work_order(InfraiClient(api_key), work_order, flag_key)
    print(json.dumps({"work_order_id": work_order.work_order_id, "assignment": result.__dict__}, indent=2))


if __name__ == "__main__":
    main()
