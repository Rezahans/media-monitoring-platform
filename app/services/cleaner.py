import re
import html
import hashlib
from datetime import datetime, timezone
from urllib.parse import urlparse, urlunparse
from bs4 import BeautifulSoup
from dateutil import parser as dateutil_parser

KNOWN_SOURCES_MAP = {
    "the star": "The Star",
    "thestar": "The Star",
    "new straits times": "New Straits Times",
    "nst": "New Straits Times",
    "malaysiakini": "Malaysiakini",
    "twitter": "Twitter",
    "facebook": "Facebook",
    "instagram": "Instagram",
}

def clean_html_content(raw_content: str | None) -> str:
    """
    Strips dangerous tags (<script>, <style>), unescapes HTML entities,
    and strips remaining HTML tags to produce clean, safe plain text.
    """
    if not raw_content:
        return ""
    
    soup = BeautifulSoup(raw_content, "html.parser")
    for tag in soup(["script", "style", "noscript"]):
        tag.decompose()
    
    text = soup.get_text(separator=" ")
    text = html.unescape(text)
    text = re.sub(r"\s+", " ", text).strip()
    return text

def normalize_source(raw_source: str | None) -> tuple[str, str]:
    """
    Returns (normalized_source_display, raw_source).
    Handles inconsistent casing, leading/trailing whitespace, and canonical source naming.
    """
    if not raw_source:
        return "Unknown", ""
    
    raw = raw_source.strip()
    key = raw.lower()
    
    if key in KNOWN_SOURCES_MAP:
        return KNOWN_SOURCES_MAP[key], raw
    
    return raw.title(), raw

def parse_datetime(raw_date) -> datetime | None:
    """
    Parses messy dates into a UTC timezone-aware datetime object.
    """
    if raw_date is None:
        return None
    
    if isinstance(raw_date, (int, float)):
        try:
            return datetime.fromtimestamp(raw_date, tz=timezone.utc)
        except Exception:
            return None

    if isinstance(raw_date, str):
        date_str = raw_date.strip()
        if not date_str or date_str.lower() in ("null", "none"):
            return None
        
        if date_str.isdigit():
            try:
                return datetime.fromtimestamp(int(date_str), tz=timezone.utc)
            except Exception:
                return None
        
        # 1. Try standard ISO-8601 first (handles 2026-08-10T08:15:00Z, 2026-08-11T14:02:33+08:00, 2026-08-10 08:20:00)
        try:
            dt = datetime.fromisoformat(date_str)
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            else:
                dt = dt.astimezone(timezone.utc)
            return dt
        except Exception:
            pass

        # 2. Fallback to dateutil for slash formats (e.g. 11/08/2026)
        try:
            dt = dateutil_parser.parse(date_str, dayfirst=True)
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            else:
                dt = dt.astimezone(timezone.utc)
            return dt
        except Exception:
            return None

    return None

def parse_engagement(raw_engagement) -> int:
    """
    Parses engagement counts from int, float, or string with commas (e.g. '1,204' -> 1204).
    """
    if raw_engagement is None:
        return 0
    if isinstance(raw_engagement, (int, float)):
        return int(raw_engagement)
    if isinstance(raw_engagement, str):
        cleaned = re.sub(r"[^\d]", "", raw_engagement.strip())
        return int(cleaned) if cleaned else 0
    return 0

def normalize_url(raw_url: str | None) -> str | None:
    """
    Normalizes URLs by removing trailing slashes, fragments, and standardizing scheme/host.
    """
    if not raw_url:
        return None
    parsed = urlparse(raw_url.strip())
    if not parsed.netloc:
        return raw_url.strip().rstrip("/")
    
    clean_path = parsed.path.rstrip("/")
    clean_url = urlunparse((
        parsed.scheme.lower(),
        parsed.netloc.lower(),
        clean_path,
        parsed.params,
        parsed.query,
        ""
    ))
    return clean_url

def generate_fingerprint(
    url: str | None,
    source: str,
    title: str | None,
    content: str,
    published_at: datetime | None
) -> str:
    """
    Generates a deterministic SHA-256 fingerprint hash for duplicate detection.
    """
    clean_u = normalize_url(url)
    if clean_u:
        canonical_key = f"URL:{clean_u}"
    else:
        norm_source, _ = normalize_source(source)
        date_part = published_at.strftime("%Y-%m-%d") if published_at else "NODATE"
        text_part = (title or content[:100]).lower().strip()
        canonical_key = f"CONTENT:{norm_source.lower()}:{text_part}:{date_part}"
    
    return hashlib.sha256(canonical_key.encode("utf-8")).hexdigest()

def clean_mention_record(raw: dict) -> dict:
    """
    Full normalization pipeline for a single raw mention object.
    """
    source_display, source_raw = normalize_source(raw.get("source"))
    clean_content = clean_html_content(raw.get("content"))
    
    raw_title = raw.get("title")
    title_clean = html.unescape(raw_title).strip() if raw_title else None
    if title_clean == "":
        title_clean = None
        
    url_clean = normalize_url(raw.get("url"))
    pub_dt = parse_datetime(raw.get("published_at"))
    engagement = parse_engagement(raw.get("engagement"))
    author = raw.get("author")
    if author and isinstance(author, str):
        author = author.strip()
    else:
        author = None

    fingerprint = generate_fingerprint(
        url=url_clean,
        source=source_display,
        title=title_clean,
        content=clean_content,
        published_at=pub_dt
    )

    return {
        "external_id": raw.get("external_id"),
        "source": source_display,
        "source_raw": source_raw,
        "title": title_clean,
        "content": clean_content,
        "url": url_clean,
        "author": author,
        "published_at": pub_dt.isoformat() if pub_dt else None,
        "engagement": engagement,
        "fingerprint_hash": fingerprint
    }
