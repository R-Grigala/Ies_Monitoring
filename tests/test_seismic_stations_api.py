from tests.helpers import VALID_PASSWORD, auth_headers, create_user, login

STATION = {
    "station_code": "tblg",
    "network_code": "go",
    "location": "Tbilisi",
    "latitude": 41.7151,
    "longitude": 44.8271,
    "elevation": 490,
    "open_date": "2010-01-15",
    "station_type": "Broadband",
}


def _headers_for(client, email, permission_codes):
    create_user(email=email, password=VALID_PASSWORD, permission_codes=permission_codes)
    response = login(client, email, VALID_PASSWORD)
    assert response.status_code == 200
    return auth_headers(response.get_json()["access_token"])


def _create(client, headers, **overrides):
    return client.post("/api/seismic_stations/", headers=headers, json={**STATION, **overrides})



def test_list_requires_permission(client, user_auth_headers):
    assert client.get("/api/seismic_stations/").status_code == 401
    assert client.get("/api/seismic_stations/", headers=user_auth_headers).status_code == 403


def test_view_permission_can_read_but_not_write(client, admin_auth_headers, permissions):
    station_id = _create(client, admin_auth_headers).get_json()["station"]["id"]
    headers = _headers_for(client, "stations.viewer@example.com", ["can_station_view"])

    assert client.get("/api/seismic_stations/", headers=headers).status_code == 200
    assert client.get(f"/api/seismic_stations/{station_id}", headers=headers).status_code == 200
    assert _create(client, headers, station_code="X1").status_code == 403
    assert client.patch(f"/api/seismic_stations/{station_id}", headers=headers, json={}).status_code == 403
    assert client.delete(f"/api/seismic_stations/{station_id}", headers=headers).status_code == 403


def test_station_create_get_patch_delete(client, admin_auth_headers):
    created = _create(client, admin_auth_headers)
    assert created.status_code == 201
    station = created.get_json()["station"]
    assert station["network_code"] == "GO"
    assert station["station_code"] == "TBLG"
    assert station["status"] == "active"
    assert station["is_visible"] is True
    assert station["open_date"] == "2010-01-15"
    assert station["close_date"] is None
    assert station["last_editor"]["kind"] == "user"
    assert station["last_edited_at"] == station["created_at"]

    patched = client.patch(
        f"/api/seismic_stations/{station['id']}",
        headers=admin_auth_headers,
        json={"status": "inactive", "close_date": "2025-12-31", "is_visible": False, "elevation": None},
    )
    assert patched.status_code == 200
    body = patched.get_json()["station"]
    assert body["status"] == "inactive"
    assert body["close_date"] == "2025-12-31"
    assert body["is_visible"] is False
    assert body["elevation"] is None
    assert body["location"] == "Tbilisi"  # untouched
    assert body["updated_at"] is not None
    assert body["last_edited_at"] == body["updated_at"]

    deleted = client.delete(f"/api/seismic_stations/{station['id']}", headers=admin_auth_headers)
    assert deleted.status_code == 200
    assert client.get(f"/api/seismic_stations/{station['id']}", headers=admin_auth_headers).status_code == 404


def test_duplicate_network_station_conflicts(client, admin_auth_headers):
    assert _create(client, admin_auth_headers).status_code == 201
    assert _create(client, admin_auth_headers, network_code="GO", station_code="TBLG").status_code == 409
    other = _create(client, admin_auth_headers, station_code="ONI")
    assert other.status_code == 201

    renamed = client.patch(
        f"/api/seismic_stations/{other.get_json()['station']['id']}",
        headers=admin_auth_headers,
        json={"station_code": "TBLG"},
    )
    assert renamed.status_code == 409


def test_station_validation_errors(client, admin_auth_headers):
    for overrides in (
        {"latitude": 95},
        {"station_code": "  "},
        {"station_code": "TOO LONG"},
        {"station_code": "ABCDEFGHI"},
        {"status": "broken"},
        {"open_date": "15/01/2010"},
        {"open_date": "2020-01-01", "close_date": "2019-01-01"},
    ):
        assert _create(client, admin_auth_headers, **overrides).status_code == 400, overrides

    station_id = _create(client, admin_auth_headers).get_json()["station"]["id"]
    for body in (
        {"latitude": None},
        {"network_code": None},
        {"status": None},
        {"is_visible": None},
        {"close_date": "2000-01-01"},  # before open_date 2010-01-15
    ):
        response = client.patch(f"/api/seismic_stations/{station_id}", headers=admin_auth_headers, json=body)
        assert response.status_code == 400, body
    assert client.patch(
        "/api/seismic_stations/9999", headers=admin_auth_headers, json={"location": "x"}
    ).status_code == 404


def test_list_filters_and_paging(client, admin_auth_headers):
    _create(client, admin_auth_headers, station_code="TBLG", location="Tbilisi")
    _create(client, admin_auth_headers, station_code="ONI", location="Oni", status="inactive",
            station_type="Strong motion")
    _create(client, admin_auth_headers, network_code="GE", station_code="BATG", location="Batumi",
            is_visible=False)

    listed = client.get("/api/seismic_stations/", headers=admin_auth_headers).get_json()
    assert listed["total"] == 3
    assert [s["station_code"] for s in listed["items"]] == ["BATG", "ONI", "TBLG"]

    def codes(query):
        data = client.get(f"/api/seismic_stations/?{query}", headers=admin_auth_headers).get_json()
        return [s["station_code"] for s in data["items"]]

    assert codes("network_code=go") == ["ONI", "TBLG"]
    assert codes("status=inactive") == ["ONI"]
    assert codes("station_type=Strong%20motion") == ["ONI"]
    assert codes("is_visible=false") == ["BATG"]
    assert codes("q=bat") == ["BATG"]
    assert codes("limit=1&offset=1") == ["ONI"]
    assert client.get("/api/seismic_stations/?limit=0", headers=admin_auth_headers).status_code == 400


def test_published_stations_public_list(client, admin_auth_headers):
    _create(client, admin_auth_headers, station_code="TBLG", latitude=41.7151, longitude=44.8271,
            open_date="2010-01-15", close_date="2025-12-31", location="Tbilisi")
    _create(client, admin_auth_headers, station_code="ONI", latitude=42.5799, longitude=43.4561,
            location="Oni", status="inactive")
    _create(client, admin_auth_headers, station_code="HIDE", is_visible=False)

    response = client.get("/api/published_stations/")  # no auth
    assert response.status_code == 200
    data = response.get_json()
    assert data["total"] == 2
    assert data["items"] == [
        {
            "station_code": "ONI",
            "open_date": "2010-01-15",
            "close_date": None,
            "location": "Oni",
            "latitude": 42.6,
            "longitude": 43.5,
        },
        {
            "station_code": "TBLG",
            "open_date": "2010-01-15",
            "close_date": "2025-12-31",
            "location": "Tbilisi",
            "latitude": 41.7,
            "longitude": 44.8,
        },
    ]


def test_published_stations_page(client):
    assert client.get("/published_stations").status_code == 302
    page = client.get("/ka/published_stations")
    assert page.status_code == 200
    assert b"publishedStations.js" in page.data
