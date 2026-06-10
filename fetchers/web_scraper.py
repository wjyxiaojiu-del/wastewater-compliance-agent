"""Web scraper for fetching wastewater discharge standards from official sources."""

from __future__ import annotations

import json
import logging
import re
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any
from urllib.parse import urljoin

import requests

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Data models
# ---------------------------------------------------------------------------

@dataclass
class StandardSource:
    """Represents a known official source for discharge standards."""
    name: str
    url: str
    standard_id: str
    description: str


# ---------------------------------------------------------------------------
# Known sources
# ---------------------------------------------------------------------------

KNOWN_SOURCES: list[StandardSource] = [
    StandardSource(
        name="生态环境部 - 国家污染物排放标准",
        url="https://www.mee.gov.cn/ywgz/fgbz/bz/bzwb/shjbh/",
        standard_id="mee",
        description="生态环境部官网发布的国家污染物排放标准列表",
    ),
    StandardSource(
        name="国家标准全文公开系统",
        url="https://openstd.samr.gov.cn/bzgk/gb/",
        standard_id="openstd",
        description="国家标准化管理委员会标准全文公开系统，可查询GB/HJ系列标准",
    ),
    StandardSource(
        name="地方标准信息服务平台",
        url="https://std.samr.gov.cn/",
        standard_id="local",
        description="各省市地方排放标准公开查询（辅助来源）",
    ),
]

# Map source short-id to URL
_SOURCE_URL_MAP: dict[str, str] = {s.standard_id: s.url for s in KNOWN_SOURCES}

# ---------------------------------------------------------------------------
# HTTP helpers
# ---------------------------------------------------------------------------

_DEFAULT_HEADERS: dict[str, str] = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/126.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
}

_TIMEOUT = 10  # seconds
_MAX_RETRIES = 2
_RETRY_DELAY = 1.5  # seconds


def _get(url: str, **kwargs: Any) -> requests.Response | None:
    """GET with retries and timeout. Returns None on failure."""
    headers = {**_DEFAULT_HEADERS, **kwargs.pop("headers", {})}
    for attempt in range(_MAX_RETRIES + 1):
        try:
            resp = requests.get(
                url, headers=headers, timeout=_TIMEOUT, **kwargs
            )
            resp.raise_for_status()
            return resp
        except requests.RequestException as exc:
            logger.warning("Request failed (attempt %d/%d): %s", attempt + 1, _MAX_RETRIES + 1, exc)
            if attempt < _MAX_RETRIES:
                time.sleep(_RETRY_DELAY)
    return None


def _parse_standard_id_from_name(name: str) -> str | None:
    """Try to extract a standard ID like 'GB 18918-2002' from a title string."""
    m = re.search(r"(GB|HJ|CJ)\s*[\d]+[-–]\d{4}", name)
    return m.group(0).replace(" ", "").replace("–", "-") if m else None


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def fetch_standard_list(source: str = "mee") -> list[dict[str, Any]]:
    """Fetch a list of standards from an official source.

    Parameters
    ----------
    source : str
        Source identifier. One of the ``standard_id`` values in
        :data:`KNOWN_SOURCES` (default ``"mee"``).

    Returns
    -------
    list[dict]
        Each dict has keys: ``name``, ``url``, ``standard_id``,
        ``issue_date``, ``status``.  Returns an empty list on network
        failure.
    """
    base_url = _SOURCE_URL_MAP.get(source)
    if base_url is None:
        logger.warning("Unknown source '%s', falling back to 'mee'", source)
        base_url = _SOURCE_URL_MAP["mee"]

    resp = _get(base_url)
    if resp is None:
        logger.warning("Could not reach %s – returning empty list", base_url)
        return []

    results: list[dict[str, Any]] = []
    try:
        # Lightweight HTML parsing without BeautifulSoup dependency.
        # Look for <a> tags whose text looks like a standard name.
        from html.parser import HTMLParser

        class _LinkParser(HTMLParser):
            def __init__(self) -> None:
                super().__init__()
                self._in_a = False
                self._href = ""
                self._text = ""
                self.links: list[tuple[str, str]] = []

            def handle_starttag(self, tag: str, attrs: list[tuple[str, str]]) -> None:
                if tag == "a":
                    self._in_a = True
                    self._href = dict(attrs).get("href", "")
                    self._text = ""

            def handle_data(self, data: str) -> None:
                if self._in_a:
                    self._text += data

            def handle_endtag(self, tag: str) -> None:
                if tag == "a" and self._in_a:
                    self._in_a = False
                    if self._text.strip():
                        self.links.append((self._text.strip(), self._href))

        parser = _LinkParser()
        parser.feed(resp.text)

        for text, href in parser.links:
            std_id = _parse_standard_id_from_name(text)
            if std_id:
                full_url = urljoin(base_url, href)
                results.append({
                    "name": text,
                    "url": full_url,
                    "standard_id": std_id,
                    "issue_date": "",
                    "status": "现行",
                })
    except Exception as exc:
        logger.warning("Failed to parse standard list from %s: %s", base_url, exc)

    return results


def fetch_standard_detail(url: str) -> dict[str, Any]:
    """Fetch detail page for a single standard.

    Returns
    -------
    dict
        Keys: ``title``, ``content_html``, ``publish_date``,
        ``implement_date``.  Values may be empty strings on failure.
    """
    empty = {"title": "", "content_html": "", "publish_date": "", "implement_date": ""}
    resp = _get(url)
    if resp is None:
        logger.warning("Could not fetch detail from %s", url)
        return empty

    html = resp.text
    title = ""
    publish_date = ""
    implement_date = ""

    # Extract <title>
    m = re.search(r"<title>(.*?)</title>", html, re.DOTALL | re.IGNORECASE)
    if m:
        title = m.group(1).strip()

    # Try common date patterns
    for pattern, key in [
        (r"发布日期[：:]\s*(\d{4}[-/]\d{1,2}[-/]\d{1,2})", "publish_date"),
        (r"实施日期[：:]\s*(\d{4}[-/]\d{1,2}[-/]\d{1,2})", "implement_date"),
    ]:
        m2 = re.search(pattern, html)
        if m2:
            if key == "publish_date":
                publish_date = m2.group(1)
            else:
                implement_date = m2.group(1)

    return {
        "title": title,
        "content_html": html,
        "publish_date": publish_date,
        "implement_date": implement_date,
    }


def download_standard_pdf(url: str, save_dir: Path) -> Path | None:
    """Download a standard PDF to *save_dir*.

    Returns the local path on success, or ``None`` on failure.
    """
    save_dir = Path(save_dir)
    save_dir.mkdir(parents=True, exist_ok=True)

    resp = _get(url, stream=True)
    if resp is None:
        logger.warning("Could not download PDF from %s", url)
        return None

    # Derive filename from URL
    filename = url.rsplit("/", 1)[-1].split("?")[0]
    if not filename.lower().endswith(".pdf"):
        filename += ".pdf"
    dest = save_dir / filename

    try:
        with open(dest, "wb") as f:
            for chunk in resp.iter_content(chunk_size=8192):
                f.write(chunk)
        logger.info("Saved PDF to %s", dest)
        return dest
    except OSError as exc:
        logger.warning("Failed to save PDF: %s", exc)
        return None


def check_for_updates(local_standards_dir: Path | None = None) -> list[dict[str, Any]]:
    """Compare local standards against what's available online.

    Parameters
    ----------
    local_standards_dir : Path, optional
        Directory containing local standard JSON files.  Defaults to
        ``data/standards/`` relative to the project root.

    Returns
    -------
    list[dict]
        Standards that may need updating.  Each dict has keys:
        ``standard_id``, ``local_file``, ``remote_name``, ``remote_url``.
        Returns an empty list when the local directory is empty or
        network is unavailable.
    """
    if local_standards_dir is None:
        local_standards_dir = Path(__file__).resolve().parent.parent / "data" / "standards"
    local_standards_dir = Path(local_standards_dir)

    if not local_standards_dir.is_dir():
        logger.warning("Local standards dir does not exist: %s", local_standards_dir)
        return []

    # Load local standard IDs
    local_ids: dict[str, Path] = {}
    for p in local_standards_dir.glob("*.json"):
        if p.name == "pollutant_dictionary.json":
            continue
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
            sid = data.get("standard_id", "")
            if sid:
                local_ids[sid] = p
        except (json.JSONDecodeError, OSError) as exc:
            logger.warning("Skipping %s: %s", p, exc)

    # Fetch remote list
    remote_list = fetch_standard_list("mee")
    if not remote_list:
        return []

    if not local_ids:
        # No local standards at all — everything remote is "new"
        return [
            {
                "standard_id": item.get("standard_id", ""),
                "local_file": "",
                "remote_name": item.get("name", ""),
                "remote_url": item.get("url", ""),
            }
            for item in remote_list
            if item.get("standard_id")
        ]

    # Find standards that exist remotely but not locally
    updates: list[dict[str, Any]] = []
    for item in remote_list:
        rid = item.get("standard_id", "")
        if rid and rid not in local_ids:
            updates.append({
                "standard_id": rid,
                "local_file": "",
                "remote_name": item.get("name", ""),
                "remote_url": item.get("url", ""),
            })

    return updates
