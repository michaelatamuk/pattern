import pytest

from pattern.adapters.fetcher import Fetcher, _TextExtractor
from pattern.domain.errors import Validation


def test_validate_target_rejects_private(monkeypatch):
    fetcher = Fetcher()
    with pytest.raises(Validation):
        fetcher.validate_target("http://127.0.0.1:8080/x")
    with pytest.raises(Validation):
        fetcher.validate_target("http://169.254.169.254/latest")


def test_validate_target_rejects_dns_rebinding(monkeypatch):
    monkeypatch.setattr(
        "pattern.adapters.fetcher.socket.getaddrinfo",
        lambda *args, **kwargs: [(2, 1, 6, "", ("10.0.0.7", 80))],
    )
    with pytest.raises(Validation):
        Fetcher().validate_target("http://looks-public.example.com/")


def test_validate_target_accepts_public(monkeypatch):
    monkeypatch.setattr(
        "pattern.adapters.fetcher.socket.getaddrinfo",
        lambda *args, **kwargs: [(2, 1, 6, "", ("93.184.216.34", 443))],
    )
    clean, ip, port = Fetcher().validate_target("https://example.com/page")
    assert clean == "https://example.com/page"
    assert ip == "93.184.216.34"
    assert port == 443


def test_text_extraction_drops_scripts_and_keeps_title():
    parser = _TextExtractor()
    parser.feed("<html><head><title>Two Sum</title><style>x{}</style></head><body><h1>Two Sum</h1><script>steal()</script><p>Use <code>two pointers</code>.</p></body></html>")
    text = parser.text()
    assert "Two Sum" in text
    assert "two pointers" in text
    assert "steal" not in text
    assert "x{}" not in text
