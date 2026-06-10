"""web_scraper 单元测试 – 所有网络请求均通过 mock 拦截，不会发起真实 HTTP。"""

import json
import sys
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent))

from fetchers.web_scraper import (
    KNOWN_SOURCES,
    StandardSource,
    check_for_updates,
    fetch_standard_detail,
    fetch_standard_list,
)


# =====================================================================
# StandardSource 数据类
# =====================================================================

class TestStandardSource:
    def test_create(self):
        src = StandardSource(
            name="测试源",
            url="https://example.com",
            standard_id="test",
            description="用于测试",
        )
        assert src.name == "测试源"
        assert src.url == "https://example.com"
        assert src.standard_id == "test"
        assert src.description == "用于测试"

    def test_fields(self):
        src = StandardSource(name="a", url="b", standard_id="c", description="d")
        assert hasattr(src, "name")
        assert hasattr(src, "url")
        assert hasattr(src, "standard_id")
        assert hasattr(src, "description")


# =====================================================================
# KNOWN_SOURCES
# =====================================================================

class TestKnownSources:
    def test_non_empty(self):
        assert len(KNOWN_SOURCES) > 0

    def test_all_are_standard_source(self):
        for src in KNOWN_SOURCES:
            assert isinstance(src, StandardSource)

    def test_has_mee(self):
        ids = [s.standard_id for s in KNOWN_SOURCES]
        assert "mee" in ids

    def test_has_openstd(self):
        ids = [s.standard_id for s in KNOWN_SOURCES]
        assert "openstd" in ids


# =====================================================================
# fetch_standard_list – 网络失败返回空列表
# =====================================================================

class TestFetchStandardList:
    @patch("fetchers.web_scraper._get", return_value=None)
    def test_network_failure_returns_empty(self, mock_get):
        result = fetch_standard_list("mee")
        assert result == []
        mock_get.assert_called_once()

    @patch("fetchers.web_scraper._get", return_value=None)
    def test_unknown_source_falls_back(self, mock_get):
        result = fetch_standard_list("nonexistent")
        assert result == []
        # Should have tried the fallback URL (mee)
        mock_get.assert_called_once()

    @patch("fetchers.web_scraper._get")
    def test_parses_links_with_standard_ids(self, mock_get):
        html = (
            "<html><body>"
            '<a href="/detail/GB18918-2002">GB 18918-2002 城镇污水处理厂污染物排放标准</a>'
            '<a href="/detail/GB8978-1996">GB 8978-1996 污水综合排放标准</a>'
            '<a href="/other">不相关的链接</a>'
            "</body></html>"
        )
        mock_resp = MagicMock()
        mock_resp.text = html
        mock_get.return_value = mock_resp

        result = fetch_standard_list("mee")
        assert len(result) == 2
        ids = [r["standard_id"] for r in result]
        assert "GB18918-2002" in ids
        assert "GB8978-1996" in ids


# =====================================================================
# fetch_standard_detail – 网络失败返回空字典
# =====================================================================

class TestFetchStandardDetail:
    @patch("fetchers.web_scraper._get", return_value=None)
    def test_network_failure_returns_empty(self, mock_get):
        result = fetch_standard_detail("https://example.com/standard")
        assert result["title"] == ""
        assert result["content_html"] == ""
        assert result["publish_date"] == ""
        assert result["implement_date"] == ""

    @patch("fetchers.web_scraper._get")
    def test_parses_title_and_dates(self, mock_get):
        html = (
            "<html><head><title>GB 18918-2002 城镇污水处理厂污染物排放标准</title></head>"
            "<body>"
            "发布日期：2002-12-24<br>"
            "实施日期：2003-07-01"
            "</body></html>"
        )
        mock_resp = MagicMock()
        mock_resp.text = html
        mock_get.return_value = mock_resp

        result = fetch_standard_detail("https://example.com/detail")
        assert "18918" in result["title"]
        assert result["publish_date"] == "2002-12-24"
        assert result["implement_date"] == "2003-07-01"


# =====================================================================
# check_for_updates – 本地目录为空时返回空列表
# =====================================================================

class TestCheckForUpdates:
    @patch("fetchers.web_scraper._get", return_value=None)
    def test_empty_local_dir_returns_empty(self, mock_get, tmp_path):
        """本地目录为空（无 JSON 文件）→ 返回空列表。"""
        result = check_for_updates(tmp_path)
        assert result == []

    @patch("fetchers.web_scraper._get", return_value=None)
    def test_nonexistent_dir_returns_empty(self, mock_get, tmp_path):
        """本地目录不存在 → 返回空列表。"""
        result = check_for_updates(tmp_path / "nonexistent")
        assert result == []

    @patch("fetchers.web_scraper.fetch_standard_list", return_value=[])
    def test_network_unavailable_returns_empty(self, mock_fetch, tmp_path):
        """网络不可用（fetch_standard_list 返回空）→ 返回空列表。"""
        # Create a local standard file so the function has something to compare
        std_file = tmp_path / "GB18918-2002.json"
        std_file.write_text(
            json.dumps({"standard_id": "GB18918-2002", "standard_name": "测试"}),
            encoding="utf-8",
        )
        result = check_for_updates(tmp_path)
        assert result == []

    @patch("fetchers.web_scraper.fetch_standard_list")
    def test_detects_new_remote_standard(self, mock_fetch, tmp_path):
        """远程有新标准、本地没有 → 返回该标准。"""
        # Local has nothing (empty dir except pollutant dict)
        mock_fetch.return_value = [
            {"name": "GB 99999-2099 新标准", "url": "https://example.com/99999",
             "standard_id": "GB99999-2099", "issue_date": "", "status": "现行"},
        ]
        result = check_for_updates(tmp_path)
        assert len(result) == 1
        assert result[0]["standard_id"] == "GB99999-2099"

    @patch("fetchers.web_scraper.fetch_standard_list")
    def test_no_updates_when_all_present(self, mock_fetch, tmp_path):
        """本地已有全部远程标准 → 返回空列表。"""
        std_file = tmp_path / "GB18918-2002.json"
        std_file.write_text(
            json.dumps({"standard_id": "GB18918-2002", "standard_name": "测试"}),
            encoding="utf-8",
        )
        mock_fetch.return_value = [
            {"name": "GB 18918-2002", "url": "https://example.com/18918",
             "standard_id": "GB18918-2002", "issue_date": "", "status": "现行"},
        ]
        result = check_for_updates(tmp_path)
        assert result == []
