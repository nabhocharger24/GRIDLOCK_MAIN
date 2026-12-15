from __future__ import annotations

import json
import logging
from urllib import request
from urllib.error import HTTPError


logger = logging.getLogger("api_client")


class ApiClient:
    def __init__(self, base_url: str) -> None:
        self.base_url = base_url.rstrip("/")

    def get(self, path: str) -> dict[str, object] | list[dict[str, object]]:
        return self._request("GET", path)

    def post(self, path: str, body: dict[str, object] | None = None) -> dict[str, object]:
        result = self._request("POST", path, body or {})
        assert isinstance(result, dict)
        return result

    def delete(self, path: str) -> dict[str, object]:
        result = self._request("DELETE", path)
        assert isinstance(result, dict)
        return result

    def _request(self, method: str, path: str, body: dict[str, object] | None = None) -> dict[str, object] | list[dict[str, object]]:
        data = json.dumps(body).encode("utf-8") if body is not None else None
        req = request.Request(f"{self.base_url}{path}", data=data, method=method, headers={"Content-Type": "application/json"})
        logger.info("REST %s %s body=%s", method, path, body)
        try:
            with request.urlopen(req, timeout=5) as response:
                payload = response.read()
        except HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")
            logger.error("REST %s %s failed status=%s detail=%s", method, path, exc.code, detail)
            raise RuntimeError(f"{method} {path} failed: {exc.code} {detail}") from exc
        return json.loads(payload or b"{}")
