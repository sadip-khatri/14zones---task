NEW = {
    "name": "Window Cleaning",
    "description": "Sparkling",
    "category": "Cleaning",
    "price": "40.50",
    "duration_minutes": 60,
    "max_bookings_per_slot": 2,
}


def test_public_can_browse_and_view(client, service):
    r = client.get("/api/v1/services")
    assert r.status_code == 200
    body = r.json()
    assert body["total"] == 1 and body["items"][0]["name"] == "Deep Cleaning"
    assert client.get(f"/api/v1/services/{service.id}").json()["id"] == service.id


def test_unknown_service_is_404(client):
    r = client.get("/api/v1/services/9999")
    assert r.status_code == 404 and r.json()["error"]["code"] == "service_not_found"


def test_categories_endpoint_not_shadowed_by_id_route(client, make_service):
    make_service(category="Cleaning")
    make_service(name="Plumbing", category="Repairs")
    assert client.get("/api/v1/services/categories").json() == ["Cleaning", "Repairs"]


def test_search_filter_sort_and_pagination(client, make_service):
    make_service(name="Alpha Clean", category="Cleaning", price=30, duration_minutes=30)
    make_service(name="Beta Repair", category="Repairs", price=80, duration_minutes=90, description="fixes leaks")
    make_service(name="Gamma Clean", category="Cleaning", price=55, duration_minutes=60)
    make_service(name="Hidden", category="Cleaning", price=1, is_active=False)
    get = lambda **p: client.get("/api/v1/services", params=p).json()  # noqa: E731

    assert get()["total"] == 3  # inactive hidden
    assert {s["name"] for s in get(q="clean")["items"]} == {"Alpha Clean", "Gamma Clean"}
    assert [s["name"] for s in get(q="LEAKS")["items"]] == ["Beta Repair"]  # description + case-insensitive
    assert get(category="repairs")["total"] == 1
    assert {s["name"] for s in get(min_price=50, max_price=80)["items"]} == {"Beta Repair", "Gamma Clean"}
    assert [s["name"] for s in get(sort_by="price", order="asc")["items"]] == [
        "Alpha Clean",
        "Gamma Clean",
        "Beta Repair",
    ]
    page2 = get(sort_by="name", order="asc", page=2, page_size=2)
    assert [s["name"] for s in page2["items"]] == ["Gamma Clean"]
    assert (page2["total"], page2["pages"], page2["page"]) == (3, 2, 2)


def test_search_treats_wildcards_literally(client, make_service):
    make_service(name="100% Clean")
    make_service(name="Other")
    assert client.get("/api/v1/services", params={"q": "%"}).json()["total"] == 1


def test_invalid_query_params_rejected(client):
    assert client.get("/api/v1/services", params={"page": 0}).status_code == 422
    assert client.get("/api/v1/services", params={"page_size": 101}).status_code == 422
    assert client.get("/api/v1/services", params={"sort_by": "password"}).status_code == 422
    r = client.get("/api/v1/services", params={"min_price": 10, "max_price": 5})
    assert r.status_code == 422 and r.json()["error"]["code"] == "invalid_price_range"


def test_available_only_filter(client, make_service):
    make_service(name="Open")
    make_service(name="Paused", is_available=False)
    assert client.get("/api/v1/services").json()["total"] == 2
    assert client.get("/api/v1/services", params={"available_only": True}).json()["total"] == 1


def test_admin_crud_flow(client, admin_h):
    created = client.post("/api/v1/services", json=NEW, headers=admin_h)
    assert created.status_code == 201
    sid = created.json()["id"]
    assert created.json()["price"] in ("40.50", 40.5) and created.json()["is_active"] is True

    patched = client.patch(f"/api/v1/services/{sid}", json={"price": "55.00", "is_available": False}, headers=admin_h)
    assert patched.status_code == 200
    assert float(patched.json()["price"]) == 55.0 and patched.json()["is_available"] is False
    assert patched.json()["name"] == "Window Cleaning"  # untouched

    replaced = client.put(f"/api/v1/services/{sid}", json={**NEW, "name": "Windows"}, headers=admin_h)
    assert replaced.status_code == 200 and replaced.json()["name"] == "Windows"

    assert client.delete(f"/api/v1/services/{sid}", headers=admin_h).status_code == 204
    assert client.delete(f"/api/v1/services/{sid}", headers=admin_h).status_code == 204  # idempotent
    assert client.get(f"/api/v1/services/{sid}").status_code == 404  # hidden from public
    assert client.get(f"/api/v1/services/{sid}", headers=admin_h).json()["is_active"] is False  # admin still sees it

    listed = client.get("/api/v1/services", params={"include_inactive": True}, headers=admin_h).json()
    assert listed["total"] == 1

    reactivated = client.patch(f"/api/v1/services/{sid}", json={"is_active": True}, headers=admin_h)
    assert reactivated.json()["is_active"] is True


def test_write_endpoints_require_admin(client, alice_h, service):
    sid = service.id
    assert client.post("/api/v1/services", json=NEW).status_code == 401
    for call in (
        lambda: client.post("/api/v1/services", json=NEW, headers=alice_h),
        lambda: client.patch(f"/api/v1/services/{sid}", json={"price": 1}, headers=alice_h),
        lambda: client.put(f"/api/v1/services/{sid}", json=NEW, headers=alice_h),
        lambda: client.delete(f"/api/v1/services/{sid}", headers=alice_h),
    ):
        r = call()
        assert r.status_code == 403 and r.json()["error"]["code"] == "insufficient_role"


def test_include_inactive_is_admin_only(client, alice_h):
    assert client.get("/api/v1/services", params={"include_inactive": True}).status_code == 401
    assert client.get("/api/v1/services", params={"include_inactive": True}, headers=alice_h).status_code == 403


def test_service_validation(client, admin_h):
    bad = {**NEW, "price": "-1", "duration_minutes": 0, "name": " "}
    r = client.post("/api/v1/services", json=bad, headers=admin_h)
    assert r.status_code == 422
    assert {d["field"] for d in r.json()["error"]["details"]} == {"price", "duration_minutes", "name"}
    assert client.post("/api/v1/services", json={**NEW, "price": "1.234"}, headers=admin_h).status_code == 422
    assert client.patch("/api/v1/services/1", json={"name": None}, headers=admin_h).status_code == 422
