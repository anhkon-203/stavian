"""
yqn_scraper.py
--------------
Sprint 2 rebuild: cổng freight mới cho YQN (yangtze-shipping / yuan-quan-net — khách có account).

Implement `FreightRateProvider` (cùng interface với FreightosRouteProvider) nên
`freight_route_service.py` có thể switch thông qua env `FREIGHT_PROVIDER=yqn`
mà KHÔNG cần đổi logic sync_today_freight_rates.

Thiết kế:
- Async Playwright Chromium headless.
- Login 1 lần, persist session state vào `state/yqn_state.json`.
- Điều hướng đến trang rates/search → parse bảng.
- Trả về list[dict] đúng schema đang dùng:
    {origin_port, destination_port, rate_usd_per_container,
     currency, container_type, validity_start, validity_end, source}

Lưu ý cho người vận hành:
- Lần đầu cần đặt env `YQN_USERNAME`, `YQN_PASSWORD`. Sau khi login OK,
  state file sẽ chứa cookies để các lần sau không cần nhập lại.
- Nếu không cấu hình → trả về [] và log cảnh báo (giống Freightos).
- Selectors có thể cần tinh chỉnh sau khi khách cung cấp URL thật hoặc
  dump HTML trang; hiện tại dùng các selector phổ biến (table trong
  `.freight-rate-table` hoặc `[data-testid='rate-row']`).

Khi chạy CLI sẽ thực hiện login → dump HTML trang rates để debug.
"""
from __future__ import annotations

import asyncio
import json
import logging
import os
import re
import sys
from datetime import date, datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

# Adapter interface (FreightRateProvider) đã có trong app.services.external_data
BACKEND_ROOT = Path(__file__).resolve().parents[3]  # app/services/external_data -> backend
sys.path.insert(0, str(BACKEND_ROOT))

from app.services.external_data.adapter_interface import FreightRateProvider  # noqa: E402

logger = logging.getLogger(__name__)

# State sẽ ở đâu? Mặc định: backend/state/yqn_state.json
STATE_DIR = BACKEND_ROOT / "state"
STATE_FILE = STATE_DIR / "yqn_state.json"

# Default selectors — điều chỉnh sau khi có HTML thật
SEL_LOGIN_USER = 'input[name="username"], input#username, input[type="email"]'
SEL_LOGIN_PASS = 'input[name="password"], input#password, input[type="password"]'
SEL_LOGIN_BTN = 'button[type="submit"], button:has-text("Login"), button:has-text("Sign in")'
SEL_RATES_TABLE = 'table.freight-rate-table, [data-testid="rate-table"], table.rates'
SEL_RATE_ROW = 'tbody tr, [data-testid="rate-row"]'

YQN_DEFAULT_URL = os.getenv("YQN_BASE_URL", "https://www.yqn.com")


class YQNRouteProvider(FreightRateProvider):
    """Implement FreightRateProvider — dùng Playwright sync để gọi."""

    def __init__(self,
                 username: Optional[str] = None,
                 password: Optional[str] = None,
                 base_url: Optional[str] = None,
                 headless: bool = True) -> None:
        self.username = username or os.getenv("YQN_USERNAME", "")
        self.password = password or os.getenv("YQN_PASSWORD", "")
        self.base_url = base_url or YQN_DEFAULT_URL
        self.headless = headless

    def name(self) -> str:
        return "yqn"

    def get_supported_routes(self) -> List[Dict[str, Any]]:
        return [{"origin_port": "*", "destination_port": "*", "container_type": "FEU"}]

    # ------------------------------------------------------------------
    # Public sync API (để khớp interface của FreightRateProvider)
    # ------------------------------------------------------------------
    def fetch_route_rates(self,
                          origin_port: Optional[str] = None,
                          destination_port: Optional[str] = None,
                          container_type: str = "FEU",
                          ) -> List[Dict[str, Any]]:
        if not self.username or not self.password:
            logger.warning(
                "YQN credentials missing (YQN_USERNAME/YQN_PASSWORD not set). "
                "Provider trả về rỗng — fallback sang Freightos hoặc manual override."
            )
            return []
        try:
            return asyncio.run(self._async_fetch(container_type))
        except Exception as exc:  # pragma: no cover — defensive
            logger.error("YQN fetch failed: %s", exc, exc_info=True)
            return []

    # ------------------------------------------------------------------
    # Async implementation
    # ------------------------------------------------------------------
    async def _async_fetch(self, container_type: str) -> List[Dict[str, Any]]:
        from playwright.async_api import async_playwright, TimeoutError as PWTimeout

        STATE_DIR.mkdir(parents=True, exist_ok=True)
        rates: List[Dict[str, Any]] = []

        async with async_playwright() as p:
            browser = await p.chromium.launch(headless=self.headless)
            try:
                context = await self._load_or_create_context(p, browser)
                page = await context.new_page()
                await page.goto(self.base_url, wait_until="domcontentloaded")

                # Login nếu chưa đăng nhập
                if await self._needs_login(page):
                    logger.info("YQN: login required, attempting sign-in")
                    ok = await self._do_login(page)
                    if not ok:
                        logger.warning("YQN: login thất bại — trả về rỗng")
                        return []
                    # Save state sau login thành công
                    await context.storage_state(path=str(STATE_FILE))

                # Điều hướng trang rates (URL có thể cần điều chỉnh)
                rates_url = f"{self.base_url.rstrip('/')}/freight-rates"
                await page.goto(rates_url, wait_until="domcontentloaded", timeout=30_000)

                rates_html = await page.content()
                Path(STATE_DIR / "yqn_rates_page.html").write_text(rates_html, encoding="utf-8")
                rates = self._parse_html_for_rates(rates_html, container_type)
                return rates
            except PWTimeout as exc:
                logger.warning("YQN: timeout — %s", exc)
                return []
            finally:
                await browser.close()

    async def _load_or_create_context(self, p, browser):
        # Nếu đã có state file → tái sử dụng
        if STATE_FILE.exists():
            try:
                context = await browser.new_context(storage_state=str(STATE_FILE))
                return context
            except Exception as exc:  # pragma: no cover
                logger.warning("YQN: không load được state, tạo context mới: %s", exc)
        return await browser.new_context()

    async def _needs_login(self, page) -> bool:
        try:
            # Nếu có input username → chưa login
            return await page.query_selector(SEL_LOGIN_USER) is not None
        except Exception:
            return True

    async def _do_login(self, page) -> bool:
        try:
            await page.wait_for_selector(SEL_LOGIN_USER, timeout=10_000)
            await page.fill(SEL_LOGIN_USER, self.username)
            await page.fill(SEL_LOGIN_PASS, self.password)
            await page.click(SEL_LOGIN_BTN)
            # Đợi điều hướng sau submit
            await page.wait_for_load_state("networkidle", timeout=15_000)
            # Verify: nếu vẫn còn input username → login fail
            still_login = await page.query_selector(SEL_LOGIN_USER)
            return still_login is None
        except Exception as exc:
            logger.error("YQN login error: %s", exc, exc_info=True)
            return False

    # ------------------------------------------------------------------
    # HTML → structured rates
    # ------------------------------------------------------------------
    _ROW_NUMBER_RE = re.compile(r"(\d{2,6}(?:\.\d+)?)")

    def _parse_html_for_rates(self, html: str, container_type: str) -> List[Dict[str, Any]]:
        """
        Parse bảng HTML trang rates.
        Giả định cấu trúc dòng: [Origin] [Destination] [ContainerType] [Rate USD].
        Selector linh hoạt vì chưa biết HTML thật.
        """
        from html.parser import HTMLParser

        rows: List[List[str]] = []
        current_row: List[str] = []
        current_cell: List[str] = []
        in_table = False
        in_row = False
        in_cell = False

        class _Tbl(HTMLParser):
            def handle_starttag(self, tag, attrs):
                nonlocal in_table, in_row, in_cell
                tag = tag.lower()
                if tag == "table":
                    in_table = True
                elif in_table and tag == "tr":
                    in_row = True
                    current_row.clear()
                elif in_row and tag in ("td", "th"):
                    in_cell = True
                    current_cell.clear()

            def handle_endtag(self, tag):
                nonlocal in_table, in_row, in_cell
                tag = tag.lower()
                if tag == "table":
                    in_table = False
                elif tag == "tr":
                    if current_row:
                        rows.append(current_row[:])
                    in_row = False
                elif tag in ("td", "th"):
                    current_row.append(" ".join("".join(current_cell).split()).strip())
                    in_cell = False

            def handle_data(self, data):
                if in_cell:
                    current_cell.append(data)

        try:
            _Tbl().feed(html)
        except Exception as exc:
            logger.warning("YQN HTML parse error: %s", exc)
            return []

        out: List[Dict[str, Any]] = []
        today = date.today().isoformat()
        for r in rows:
            if len(r) < 3:
                continue
            # Best-effort: assume col0=origin, col1=destination, col2=container, col3=rate
            origin = r[0]
            destination = r[1]
            container = r[2].upper() if len(r) > 2 else container_type
            rate_cell = next((c for c in r if self._ROW_NUMBER_RE.search(c)), None)
            if not rate_cell:
                continue
            m = self._ROW_NUMBER_RE.search(rate_cell)
            if not m:
                continue
            rate = float(m.group(1))
            out.append({
                "origin_port": origin,
                "destination_port": destination,
                "rate_usd_per_container": rate,
                "currency": "USD",
                "container_type": container or container_type,
                "validity_start": today,
                "validity_end": None,
                "source": self.name(),
            })
        return out


# ----------------------------------------------------------------------
# CLI helper
# ----------------------------------------------------------------------

def main():
    import argparse
    parser = argparse.ArgumentParser(description="YQN freight scraper (test run)")
    parser.add_argument("--dump-html", action="store_true", help="Lưu trang rates vào state/yqn_rates_page.html")
    parser.add_argument("--check-creds", action="store_true", help="Chỉ kiểm tra env credentials")
    args = parser.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")

    provider = YQNRouteProvider()
    if args.check_creds:
        ok = bool(provider.username and provider.password)
        print(f"YQN username set: {bool(provider.username)}")
        print(f"YQN password set: {bool(provider.password)}")
        print(f"YQN base URL:     {provider.base_url}")
        sys.exit(0 if ok else 1)

    rates = provider.fetch_route_rates()
    print(f"Got {len(rates)} routes")
    for r in rates[:5]:
        print(f"  {r['origin_port']} -> {r['destination_port']}: "
              f"{r['rate_usd_per_container']} {r['currency']}/{r['container_type']}")
    if args.dump_html:
        html_path = STATE_DIR / "yqn_rates_page.html"
        if html_path.exists():
            print(f"HTML saved to {html_path}")
        else:
            print("No HTML saved (provider returned empty)")

    sys.exit(0 if rates else 2)


if __name__ == "__main__":
    main()
