from tests.conftest import booking_payload, slot, soon

B = "/api/v1/bookings"


def create(client, headers, service, when=None, **kw):
    return client.post(B, json=booking_payload(service.id, when, **kw), headers=headers)


def test_create_booking_happy_path(client, alice_h, service):
    r = create(client, alice_h, service)
    assert r.status_code == 201
    b = r.json()
    assert b["status"] == "PENDING"
    assert float(b["total_price"]) == 100.0
    assert b["service"]["name"] == "Deep Cleaning" and b["customer"]["email"] == "alice@test.com"
    assert b["can_cancel"] is True and b["allowed_next_statuses"] == ["CONFIRMED", "CANCELLED"]
    assert [h["to_status"] for h in b["history"]] == ["PENDING"]


def test_price_is_snapshotted(client, alice_h, admin_h, service):
    bid = create(client, alice_h, service).json()["id"]
    client.patch(f"/api/v1/services/{service.id}", json={"price": "999"}, headers=admin_h)
    assert float(client.get(f"{B}/{bid}", headers=alice_h).json()["total_price"]) == 100.0


def test_requires_auth_and_customer_role(client, admin_h, service):
    assert client.post(B, json=booking_payload(service.id)).status_code == 401
    assert client.post(B, json=booking_payload(service.id), headers=admin_h).status_code == 403


def test_rejects_naive_datetime_and_bad_phone(client, alice_h, service):
    r = create(client, alice_h, service, scheduled_at="2030-01-01T10:00:00")
    assert r.status_code == 422
    r = create(client, alice_h, service, contact_phone="abc")
    assert r.status_code == 422 and r.json()["error"]["details"][0]["field"] == "contact_phone"


def test_cannot_book_in_the_past_or_too_soon_or_too_far(client, alice_h, service):
    past = create(client, alice_h, service, when=slot(days=-1))
    assert past.status_code == 422 and past.json()["error"]["code"] == "booking_in_past"
    too_soon = create(client, alice_h, service, when=soon(5))
    assert too_soon.json()["error"]["code"] == "booking_in_past"
    far = create(client, alice_h, service, when=slot(days=400))
    assert far.json()["error"]["code"] == "booking_too_far"


def test_must_start_on_slot_boundary(client, alice_h, service):
    r = create(client, alice_h, service, when=slot(minute=7))
    assert r.status_code == 422 and r.json()["error"]["code"] == "invalid_slot"


def test_unknown_inactive_and_unavailable_services(client, alice_h, make_service):
    assert client.post(B, json=booking_payload(9999), headers=alice_h).status_code == 404
    inactive = make_service(is_active=False)
    assert create(client, alice_h, inactive).status_code == 404
    paused = make_service(is_available=False)
    r = create(client, alice_h, paused)
    assert r.status_code == 409 and r.json()["error"]["code"] == "service_unavailable"


def test_duplicate_booking_by_same_customer(client, alice_h, make_service):
    svc = make_service(max_bookings_per_slot=5)
    assert create(client, alice_h, svc).status_code == 201
    r = create(client, alice_h, svc)
    assert r.status_code == 409 and r.json()["error"]["code"] == "duplicate_booking"


def test_slot_capacity_is_enforced_and_freed_on_cancel(client, alice_h, bob_h, service):
    first = create(client, alice_h, service)
    assert first.status_code == 201
    full = create(client, bob_h, service)
    assert full.status_code == 409 and full.json()["error"]["code"] == "slot_full"
    # a different time is fine
    assert create(client, bob_h, service, when=slot(hour=14)).status_code == 201
    # cancelling frees the place
    client.post(f"{B}/{first.json()['id']}/cancel", headers=alice_h)
    assert create(client, bob_h, service).status_code == 201


def test_capacity_greater_than_one(client, alice_h, bob_h, make_service):
    svc = make_service(max_bookings_per_slot=2)
    assert create(client, alice_h, svc).status_code == 201
    assert create(client, bob_h, svc).status_code == 201


def test_list_is_scoped_filtered_sorted_and_paginated(client, alice_h, bob_h, service):
    for d in (3, 4, 5):
        create(client, alice_h, service, when=slot(days=d))
    create(client, bob_h, service, when=slot(days=6))
    page = client.get(B, params={"page_size": 2, "sort_by": "scheduled_at", "order": "asc"}, headers=alice_h).json()
    assert page["total"] == 3 and page["pages"] == 2 and len(page["items"]) == 2
    assert page["items"][0]["scheduled_at"] < page["items"][1]["scheduled_at"]
    assert all(i["customer"]["email"] == "alice@test.com" for i in page["items"])
    assert client.get(B, params={"status": "CONFIRMED"}, headers=alice_h).json()["total"] == 0
    assert client.get(B, params={"status": "NOPE"}, headers=alice_h).status_code == 422
    assert client.get(B).status_code == 401


def test_get_booking_ownership(client, alice_h, bob_h, admin_h, service):
    bid = create(client, alice_h, service).json()["id"]
    assert client.get(f"{B}/{bid}", headers=alice_h).status_code == 200
    assert client.get(f"{B}/{bid}", headers=admin_h).status_code == 200
    other = client.get(f"{B}/{bid}", headers=bob_h)
    assert other.status_code == 404 and other.json()["error"]["code"] == "booking_not_found"


def test_summary_endpoint(client, alice_h, service):
    create(client, alice_h, service)
    s = client.get(f"{B}/summary", headers=alice_h).json()
    assert s["total"] == 1 and s["by_status"]["PENDING"] == 1 and len(s["upcoming"]) == 1


def test_cancel_flow(client, alice_h, service):
    bid = create(client, alice_h, service).json()["id"]
    r = client.post(f"{B}/{bid}/cancel", json={"reason": "Change of plans"}, headers=alice_h)
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "CANCELLED" and body["can_cancel"] is False
    assert body["history"][-1]["note"] == "Change of plans"
    again = client.post(f"{B}/{bid}/cancel", headers=alice_h)
    assert again.status_code == 409 and again.json()["error"]["code"] == "cancellation_not_allowed"


def test_cannot_cancel_someone_elses_booking(client, alice_h, bob_h, service):
    bid = create(client, alice_h, service).json()["id"]
    assert client.post(f"{B}/{bid}/cancel", headers=bob_h).status_code == 404


def test_cannot_cancel_inside_cutoff_window(client, alice_h, service):
    bid = create(client, alice_h, service, when=soon(60)).json()["id"]  # ~1h away, cut-off is 2h
    r = client.post(f"{B}/{bid}/cancel", headers=alice_h)
    assert r.status_code == 409 and "at least" in r.json()["error"]["message"]


def test_customer_cannot_cancel_after_admin_started_it(client, alice_h, admin_h, service):
    bid = create(client, alice_h, service).json()["id"]
    for status in ("CONFIRMED", "IN_PROGRESS"):
        client.patch(f"/api/v1/admin/bookings/{bid}/status", json={"status": status}, headers=admin_h)
    assert client.post(f"{B}/{bid}/cancel", headers=alice_h).status_code == 409


def test_customer_can_cancel_confirmed(client, alice_h, admin_h, service):
    bid = create(client, alice_h, service).json()["id"]
    client.patch(f"/api/v1/admin/bookings/{bid}/status", json={"status": "CONFIRMED"}, headers=admin_h)
    assert client.post(f"{B}/{bid}/cancel", headers=alice_h).json()["status"] == "CANCELLED"
