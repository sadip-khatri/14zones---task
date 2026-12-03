from datetime import timedelta

import pytest

from tests.conftest import booking_payload, slot

A = "/api/v1/admin"


def book(client, headers, service, when=None):
    r = client.post("/api/v1/bookings", json=booking_payload(service.id, when), headers=headers)
    assert r.status_code == 201, r.text
    return r.json()["id"]


def set_status(client, admin_h, bid, status, note=None):
    return client.patch(f"{A}/bookings/{bid}/status", json={"status": status, "note": note}, headers=admin_h)


def test_admin_endpoints_forbidden_for_customers_and_anonymous(client, alice_h):
    for method, url in (
        ("get", f"{A}/bookings"),
        ("get", f"{A}/stats"),
        ("patch", f"{A}/bookings/1/status"),
        ("get", "/api/v1/users"),
    ):
        assert getattr(client, method)(url).status_code == 401
        assert getattr(client, method)(url, headers=alice_h).status_code == 403


def test_full_happy_lifecycle_with_history(client, admin_h, alice_h, service):
    bid = book(client, alice_h, service)
    for status in ("CONFIRMED", "IN_PROGRESS", "COMPLETED"):
        r = set_status(client, admin_h, bid, status, note=f"-> {status}")
        assert r.status_code == 200 and r.json()["status"] == status
    body = client.get(f"{A}/bookings/{bid}", headers=admin_h).json()
    assert [h["to_status"] for h in body["history"]] == ["PENDING", "CONFIRMED", "IN_PROGRESS", "COMPLETED"]
    assert body["history"][1]["from_status"] == "PENDING" and body["history"][1]["note"] == "-> CONFIRMED"
    assert body["allowed_next_statuses"] == []


@pytest.mark.parametrize(
    ("path", "bad"),
    [
        ([], "COMPLETED"),  # PENDING -> COMPLETED
        ([], "IN_PROGRESS"),  # PENDING -> IN_PROGRESS
        (["CONFIRMED"], "PENDING"),  # no going back
        (["CONFIRMED"], "COMPLETED"),  # can't skip IN_PROGRESS
        (["CONFIRMED", "IN_PROGRESS"], "CANCELLED"),  # too late to cancel
        (["CONFIRMED", "IN_PROGRESS", "COMPLETED"], "PENDING"),  # completed is final
        (["CANCELLED"], "PENDING"),  # cancelled can't be reopened
        (["CANCELLED"], "CONFIRMED"),
        (["CONFIRMED"], "CONFIRMED"),  # same status
    ],
)
def test_invalid_transitions_rejected(client, admin_h, alice_h, service, path, bad):
    bid = book(client, alice_h, service)
    for step in path:
        assert set_status(client, admin_h, bid, step).status_code == 200
    r = set_status(client, admin_h, bid, bad)
    assert r.status_code == 409
    err = r.json()["error"]
    assert err["code"] == "invalid_status_transition" and "allowed" in err["details"]
    # and the booking is unchanged
    assert client.get(f"{A}/bookings/{bid}", headers=admin_h).json()["status"] == (path[-1] if path else "PENDING")


def test_admin_can_cancel_pending_and_unknown_booking_is_404(client, admin_h, alice_h, service):
    bid = book(client, alice_h, service)
    assert set_status(client, admin_h, bid, "CANCELLED").json()["status"] == "CANCELLED"
    assert set_status(client, admin_h, 9999, "CONFIRMED").status_code == 404
    assert client.patch(f"{A}/bookings/{bid}/status", json={"status": "BOGUS"}, headers=admin_h).status_code == 422


def test_admin_list_filters_search_and_sort(client, admin_h, alice_h, bob_h, service, make_service):
    other = make_service(name="Plumbing", max_bookings_per_slot=3)
    b1 = book(client, alice_h, service, slot(days=3))
    b2 = book(client, alice_h, other, slot(days=5))
    b3 = book(client, bob_h, other, slot(days=7))
    set_status(client, admin_h, b2, "CONFIRMED")
    get = lambda **p: client.get(f"{A}/bookings", params=p, headers=admin_h).json()  # noqa: E731

    assert get()["total"] == 3
    assert [i["id"] for i in get(status="CONFIRMED")["items"]] == [b2]
    assert {i["id"] for i in get(q="bob")["items"]} == {b3}
    assert {i["id"] for i in get(q="plumb")["items"]} == {b2, b3}
    assert {i["id"] for i in get(service_id=service.id)["items"]} == {b1}
    assert [i["id"] for i in get(sort_by="scheduled_at", order="asc")["items"]] == [b1, b2, b3]

    day = slot(days=5).date().isoformat()
    assert [i["id"] for i in get(date_from=day, date_to=day)["items"]] == [b2]  # bare date => whole day
    assert {i["id"] for i in get(date_from=slot(days=4).isoformat())["items"]} == {b2, b3}
    assert {i["id"] for i in get(date_to=(slot(days=5) + timedelta(hours=1)).isoformat())["items"]} == {b1, b2}

    page = get(page=2, page_size=2, sort_by="scheduled_at", order="asc")
    assert [i["id"] for i in page["items"]] == [b3] and page["total"] == 3


def test_admin_list_invalid_dates(client, admin_h):
    r = client.get(f"{A}/bookings", params={"date_from": "yesterday"}, headers=admin_h)
    assert r.status_code == 422 and r.json()["error"]["code"] == "invalid_date"
    r = client.get(f"{A}/bookings", params={"date_from": "2030-01-02", "date_to": "2030-01-01"}, headers=admin_h)
    assert r.json()["error"]["code"] == "invalid_date_range"


def test_stats(client, admin_h, alice_h, service, make_service):
    other = make_service(name="Cheap", price=10, max_bookings_per_slot=3)
    b1 = book(client, alice_h, service)
    b2 = book(client, alice_h, other)
    for s in ("CONFIRMED", "IN_PROGRESS", "COMPLETED"):
        set_status(client, admin_h, b1, s)
    set_status(client, admin_h, b2, "CONFIRMED")
    stats = client.get(f"{A}/stats", headers=admin_h).json()
    assert stats["total_bookings"] == 2
    assert stats["by_status"]["COMPLETED"] == 1 and stats["by_status"]["CONFIRMED"] == 1
    assert float(stats["revenue_completed"]) == 100.0 and float(stats["revenue_pipeline"]) == 10.0
    assert stats["active_services"] == 2 and stats["total_customers"] == 1


def test_list_users_admin_only_with_filters(client, admin_h, customer, customer2):
    r = client.get("/api/v1/users", headers=admin_h).json()
    assert r["total"] == 3
    assert all("hashed_password" not in u for u in r["items"])
    assert client.get("/api/v1/users", params={"role": "ADMIN"}, headers=admin_h).json()["total"] == 1
    assert [
        u["email"] for u in client.get("/api/v1/users", params={"q": "alice"}, headers=admin_h).json()["items"]
    ] == ["alice@test.com"]
    assert (
        client.get(
            "/api/v1/users", params={"sort_by": "email", "order": "asc", "page_size": 1}, headers=admin_h
        ).json()["items"][0]["email"]
        == "admin@test.com"
    )


def test_error_envelope_for_unknown_route_and_health(client):
    r = client.get("/api/v1/nope")
    assert r.status_code == 404 and r.json()["error"]["code"] == "not_found"
    assert client.get("/health").json() == {"status": "ok"}
    assert client.get("/health").headers["x-request-id"]
