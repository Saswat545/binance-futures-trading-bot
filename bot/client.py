"""
Low-level Binance Futures Testnet REST client.
Handles authentication (HMAC-SHA256), request signing, and HTTP transport.
"""

from __future__ import annotations

import hashlib
import hmac
import time
from typing import Any, Dict, Optional
from urllib.parse import urlencode

import httpx

from bot.logging_config import setup_logger

BASE_URL = "https://testnet.binancefuture.com"
RECV_WINDOW = 5_000  # ms


class BinanceClientError(Exception):
    """Raised when the Binance API returns a non-2xx status or error payload."""

    def __init__(self, status_code: int, code: int, msg: str) -> None:
        self.status_code = status_code
        self.code = code
        self.msg = msg
        super().__init__(f"Binance API error {code}: {msg} (HTTP {status_code})")


class BinanceFuturesClient:
    """
    Thin wrapper around the Binance USDT-M Futures Testnet REST API.

    Parameters
    ----------
    api_key:    Testnet API key.
    api_secret: Testnet API secret.
    timeout:    HTTP request timeout in seconds.
    log_dir:    Directory for log files.
    """

    def __init__(
        self,
        api_key: str,
        api_secret: str,
        timeout: float = 10.0,
        log_dir: str = "logs",
    ) -> None:
        self._api_key = api_key
        self._api_secret = api_secret
        self._timeout = timeout
        self._log = setup_logger("binance_client", log_dir=log_dir)
        self._http = httpx.Client(
            base_url=BASE_URL,
            headers={
                "X-MBX-APIKEY": self._api_key,
                "Content-Type": "application/json",
            },
            timeout=self._timeout,
        )

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _sign(self, params: Dict[str, Any]) -> Dict[str, Any]:
        """Append timestamp + HMAC-SHA256 signature to a params dict."""
        params["timestamp"] = int(time.time() * 1_000)
        params["recvWindow"] = RECV_WINDOW
        query_string = urlencode(params)
        signature = hmac.new(
            self._api_secret.encode("utf-8"),
            query_string.encode("utf-8"),
            hashlib.sha256,
        ).hexdigest()
        params["signature"] = signature
        return params

    def _handle_response(self, response: httpx.Response) -> Dict[str, Any]:
        """Parse response JSON; raise BinanceClientError on failure."""
        self._log.debug("HTTP %s %s → %d", response.request.method, response.url, response.status_code)

        try:
            data = response.json()
        except Exception:
            response.raise_for_status()
            return {}

        if isinstance(data, dict) and "code" in data and data["code"] != 200:
            self._log.error("API error response: %s", data)
            raise BinanceClientError(
                status_code=response.status_code,
                code=data.get("code", -1),
                msg=data.get("msg", "Unknown error"),
            )

        if not response.is_success:
            self._log.error("Non-2xx HTTP response: %d — %s", response.status_code, data)
            response.raise_for_status()

        return data

    # ------------------------------------------------------------------
    # Public API methods
    # ------------------------------------------------------------------

    def get_server_time(self) -> Dict[str, Any]:
        """Ping the server and return server time (connectivity check)."""
        self._log.debug("Fetching server time")
        resp = self._http.get("/fapi/v1/time")
        return self._handle_response(resp)

    def get_exchange_info(self, symbol: Optional[str] = None) -> Dict[str, Any]:
        """Return exchange info, optionally filtered to one symbol."""
        params: Dict[str, Any] = {}
        if symbol:
            params["symbol"] = symbol
        self._log.debug("Fetching exchange info for %s", symbol or "ALL")
        resp = self._http.get("/fapi/v1/exchangeInfo", params=params)
        return self._handle_response(resp)

    def get_account(self) -> Dict[str, Any]:
        """Return signed account information."""
        params = self._sign({})
        self._log.debug("Fetching account info")
        resp = self._http.get("/fapi/v2/account", params=params)
        return self._handle_response(resp)

    def place_order(self, **kwargs: Any) -> Dict[str, Any]:
        """
        Place a new order.  kwargs are passed directly as POST params after signing.

        Required keys (at minimum): symbol, side, type, quantity.
        """
        params = self._sign(dict(kwargs))
        self._log.info("Placing order — request params: %s", {k: v for k, v in params.items() if k not in ("signature",)})
        resp = self._http.post("/fapi/v1/order", data=params)
        result = self._handle_response(resp)
        self._log.info("Order response: %s", result)
        return result

    def cancel_order(self, symbol: str, order_id: int) -> Dict[str, Any]:
        """Cancel an open order by orderId."""
        params = self._sign({"symbol": symbol, "orderId": order_id})
        self._log.info("Cancelling order %d for %s", order_id, symbol)
        resp = self._http.delete("/fapi/v1/order", params=params)
        result = self._handle_response(resp)
        self._log.info("Cancel response: %s", result)
        return result

    def get_order(self, symbol: str, order_id: int) -> Dict[str, Any]:
        """Query a single order by orderId."""
        params = self._sign({"symbol": symbol, "orderId": order_id})
        self._log.debug("Querying order %d for %s", order_id, symbol)
        resp = self._http.get("/fapi/v1/order", params=params)
        return self._handle_response(resp)

    def close(self) -> None:
        """Close the underlying HTTP session."""
        self._http.close()

    # Context-manager support
    def __enter__(self) -> "BinanceFuturesClient":
        return self

    def __exit__(self, *_: Any) -> None:
        self.close()
