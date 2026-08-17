import json
import pytest

@pytest.mark.asyncio
async def test_bulk_ingest_and_idempotency(client):
    with open("seed_mentions.json", "r", encoding="utf-8") as f:
        payload = json.load(f)

    # First Ingest
    res1 = await client.post("/internal/mentions/bulk", json=payload)
    assert res1.status_code == 201
    data1 = res1.json()
    assert data1["status"] == "success"
    assert data1["total_received"] == len(payload)
    assert data1["inserted"] > 0
    first_inserted = data1["inserted"]

    # Second Ingest with identical payload (Idempotency test)
    res2 = await client.post("/internal/mentions/bulk", json=payload)
    assert res2.status_code == 201
    data2 = res2.json()
    assert data2["inserted"] == 0 # Must be 0 because all items are duplicates
    assert data2["duplicates_skipped"] == len(payload)

@pytest.mark.asyncio
async def test_search_and_pagination(client):
    with open("seed_mentions.json", "r", encoding="utf-8") as f:
        payload = json.load(f)
    await client.post("/internal/mentions/bulk", json=payload)

    # Search with keyword
    res = await client.get("/mentions?q=Ringgit")
    assert res.status_code == 200
    data = res.json()
    assert data["total"] > 0
    for item in data["items"]:
        assert "ringgit" in (item["title"] or "").lower() or "ringgit" in item["content"].lower()

    # Search with source
    res_src = await client.get("/mentions?source=The Star")
    assert res_src.status_code == 200
    data_src = res_src.json()
    assert len(data_src["items"]) > 0
    for item in data_src["items"]:
        assert item["source"] == "The Star"

    # Pagination
    res_page = await client.get("/mentions?page=1&page_size=2")
    assert res_page.status_code == 200
    data_page = res_page.json()
    assert len(data_page["items"]) <= 2
    assert data_page["page"] == 1
    assert data_page["page_size"] == 2

@pytest.mark.asyncio
async def test_stats_endpoints(client):
    with open("seed_mentions.json", "r", encoding="utf-8") as f:
        payload = json.load(f)
    await client.post("/internal/mentions/bulk", json=payload)

    # Group by source
    res_src = await client.get("/mentions/stats?group_by=source")
    assert res_src.status_code == 200
    data_src = res_src.json()
    assert data_src["group_by"] == "source"
    assert len(data_src["data"]) > 0
    # verify descending count order
    counts = [item["count"] for item in data_src["data"]]
    assert counts == sorted(counts, reverse=True)

    # Group by day
    res_day = await client.get("/mentions/stats?group_by=day")
    assert res_day.status_code == 200
    data_day = res_day.json()
    assert data_day["group_by"] == "day"

    # Invalid group_by parameter
    res_invalid = await client.get("/mentions/stats?group_by=invalid_field")
    assert res_invalid.status_code == 400
