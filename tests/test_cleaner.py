import json
from datetime import datetime, timezone
from app.services.cleaner import (
    clean_html_content,
    normalize_source,
    parse_datetime,
    parse_engagement,
    normalize_url,
    generate_fingerprint,
    clean_mention_record
)

def test_clean_html_content_strips_tags_and_scripts():
    raw_html = "<p>The ringgit opened higher &nbsp; buoys.</p><script>alert(1)</script>"
    clean = clean_html_content(raw_html)
    assert "<script>" not in clean
    assert "alert(1)" not in clean
    assert "<p>" not in clean
    assert "&nbsp;" not in clean
    assert clean == "The ringgit opened higher buoys."

def test_normalize_source_variants():
    assert normalize_source("the star")[0] == "The Star"
    assert normalize_source("The Star")[0] == "The Star"
    assert normalize_source("thestar")[0] == "The Star"
    assert normalize_source("malaysiakini ")[0] == "Malaysiakini"
    assert normalize_source("TWITTER")[0] == "Twitter"
    assert normalize_source("twitter")[0] == "Twitter"
    assert normalize_source("New Straits Times")[0] == "New Straits Times"

def test_parse_datetime_formats():
    # ISO 8601 UTC
    dt1 = parse_datetime("2026-08-10T08:15:00Z")
    assert dt1 == datetime(2026, 8, 10, 8, 15, 0, tzinfo=timezone.utc)

    # Offset +08:00 converted to UTC
    dt2 = parse_datetime("2026-08-11T14:02:33+08:00")
    assert dt2 == datetime(2026, 8, 11, 6, 2, 33, tzinfo=timezone.utc)

    # Space separated
    dt3 = parse_datetime("2026-08-10 08:20:00")
    assert dt3 == datetime(2026, 8, 10, 8, 20, 0, tzinfo=timezone.utc)

    # Unix timestamp
    dt4 = parse_datetime(1786435200)
    assert dt4.year == 2026

    # Slash format DD/MM/YYYY
    dt5 = parse_datetime("11/08/2026")
    assert dt5.day == 11
    assert dt5.month == 8
    assert dt5.year == 2026

    # Null / None
    assert parse_datetime(None) is None
    assert parse_datetime("null") is None

def test_parse_engagement_formats():
    assert parse_engagement(412) == 412
    assert parse_engagement("1,204") == 1204
    assert parse_engagement("3,402") == 3402
    assert parse_engagement(None) == 0

def test_fingerprint_deterministic_and_unique():
    fp1 = generate_fingerprint(
        url="https://www.thestar.com.my/business/2026/08/10/ringgit-strengthens",
        source="The Star",
        title="Ringgit strengthens against US dollar in early trade",
        content="The ringgit opened higher...",
        published_at=datetime(2026, 8, 10, 8, 15, 0, tzinfo=timezone.utc)
    )
    fp2 = generate_fingerprint(
        url="https://www.thestar.com.my/business/2026/08/10/ringgit-strengthens/", # trailing slash
        source="thestar",
        title="Ringgit strengthens against US dollar in early trade",
        content="The ringgit opened higher...",
        published_at=datetime(2026, 8, 10, 8, 15, 0, tzinfo=timezone.utc)
    )
    assert fp1 == fp2

def test_clean_mention_record_full_pipeline():
    with open("seed_mentions.json", "r", encoding="utf-8") as f:
        data = json.load(f)
    
    cleaned = [clean_mention_record(item) for item in data]
    assert len(cleaned) == len(data)
    for c in cleaned:
        assert "<script>" not in c["content"]
        assert "<p>" not in c["content"]
        assert isinstance(c["engagement"], int)
        assert c["fingerprint_hash"] is not None
