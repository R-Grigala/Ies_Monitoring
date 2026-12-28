from datetime import date

from flask_restx import fields, inputs, reqparse

from app.extensions import api
from app.api.nsmodels.seismic_events import _number_parser
from app.models.seismic_stations import STATION_STATUSES

seismic_stations_ns = api.namespace(
    "Seismic Stations",
    description="Seismic station list endpoints",
    path="/api",
)

JWT_OR_API_KEY = ["JsonWebToken", "ApiKeyAuth"]

parse_latitude = _number_parser("latitude", -90, 90)
parse_longitude = _number_parser("longitude", -180, 180)
# Meters above sea level, with margin for borehole and ocean-bottom sensors.
parse_elevation = _number_parser("elevation", -12000, 9000)


def parse_date(value):
    """Parse YYYY-MM-DD (a full ISO datetime is accepted and cut to its date)."""
    if value is None or value == "":
        return None
    if isinstance(value, date):
        return value
    text = str(value).strip()
    try:
        return date.fromisoformat(text[:10])
    except ValueError as err:
        raise ValueError("must be a date in YYYY-MM-DD format, e.g. 2026-08-05") from err


def parse_status(value):
    if value is None or value == "":
        return None
    text = str(value).strip().lower()
    if text not in STATION_STATUSES:
        raise ValueError(f"must be one of: {', '.join(STATION_STATUSES)}")
    return text


actor_model = seismic_stations_ns.model(
    "SeismicStationActor",
    {
        "kind": fields.String(required=True, enum=["user", "service"], example="user"),
        "name": fields.String(required=True, example="Roma Grigalashvili"),
    },
)

AUDIT_FIELDS = {
    "created_at": fields.String(required=False, example="2026-08-05T12:31:00"),
    "created_by": fields.Nested(actor_model, required=False, allow_null=True),
    "updated_at": fields.String(required=False, example="2026-08-05T13:02:00", allow_null=True),
    "updated_by": fields.Nested(actor_model, required=False, allow_null=True),
    "last_editor": fields.Nested(actor_model, required=False, allow_null=True),
    "last_edited_at": fields.String(required=False, example="2026-08-05T13:02:00"),
}

STATION_FIELDS = {
    "id": fields.Integer(required=True, example=1),
    "status": fields.String(required=True, enum=list(STATION_STATUSES), example="active"),
    "station_code": fields.String(required=True, example="TBLG"),
    "network_code": fields.String(required=True, example="GO"),
    "location": fields.String(required=False, example="Tbilisi"),
    "latitude": fields.Float(required=True, example=41.7151),
    "longitude": fields.Float(required=True, example=44.8271),
    "elevation": fields.Float(required=False, example=490.0),
    "open_date": fields.String(required=False, example="2010-01-15"),
    "close_date": fields.String(required=False, example=None, allow_null=True),
    "station_type": fields.String(required=False, example="Broadband"),
    "is_visible": fields.Boolean(required=True, example=True),
    **AUDIT_FIELDS,
}

seismic_station_model = seismic_stations_ns.model("SeismicStation", STATION_FIELDS)

seismic_station_list_response_model = seismic_stations_ns.model(
    "SeismicStationListResponse",
    {
        "items": fields.List(fields.Nested(seismic_station_model), required=True),
        "total": fields.Integer(required=True, example=1),
        "limit": fields.Integer(required=False, example=100),
        "offset": fields.Integer(required=False, example=0),
    },
)

seismic_station_response_model = seismic_stations_ns.model(
    "SeismicStationResponse",
    {
        "message": fields.String(required=True, example="Seismic station created successfully."),
        "station": fields.Nested(seismic_station_model, required=True),
    },
)

# Public list: only what the published stations page shows; coordinates rounded to 0.1°.
published_station_model = seismic_stations_ns.model(
    "PublishedStation",
    {
        "station_code": fields.String(required=True, example="TBLG"),
        "open_date": fields.String(required=False, example="2010-01-15", allow_null=True),
        "close_date": fields.String(required=False, example=None, allow_null=True),
        "location": fields.String(required=False, example="Tbilisi", allow_null=True),
        "latitude": fields.Float(required=True, example=41.7),
        "longitude": fields.Float(required=True, example=44.8),
    },
)

published_station_list_response_model = seismic_stations_ns.model(
    "PublishedStationListResponse",
    {
        "items": fields.List(fields.Nested(published_station_model), required=True),
        "total": fields.Integer(required=True, example=1),
    },
)

message_response_model = seismic_stations_ns.model(
    "SeismicStationMessageResponse",
    {
        "message": fields.String(required=True, example="Seismic station deleted successfully."),
    },
)

error_model = seismic_stations_ns.model(
    "SeismicStationErrorResponse",
    {
        "error": fields.String(required=True, example="forbidden"),
        "message": fields.String(required=True, example="Missing required permission: can_station_edit"),
    },
)


def _partial(parser):
    # PATCH is a partial update: omitted keys stay unchanged, explicit null clears optional fields.
    for argument in parser.args:
        argument.store_missing = False
    return parser


def _station_parser(*, creating):
    parser = reqparse.RequestParser()
    parser.add_argument("station_code", type=str, required=creating, help="Station code, e.g. TBLG")
    parser.add_argument("network_code", type=str, required=creating, help="Network code, e.g. GO")
    parser.add_argument("latitude", type=parse_latitude, required=creating, help="Latitude")
    parser.add_argument("longitude", type=parse_longitude, required=creating, help="Longitude")
    parser.add_argument("elevation", type=parse_elevation, required=False, help="Elevation in meters")
    parser.add_argument("location", type=str, required=False, help="Location / site name")
    parser.add_argument("open_date", type=parse_date, required=False, help="Opening date YYYY-MM-DD")
    parser.add_argument("close_date", type=parse_date, required=False, help="Closing date YYYY-MM-DD")
    parser.add_argument("station_type", type=str, required=False, help="Station type, e.g. Broadband")
    parser.add_argument(
        "status", type=parse_status, required=False,
        help=f"One of: {', '.join(STATION_STATUSES)} (default: active)",
    )
    parser.add_argument(
        "is_visible", type=inputs.boolean, required=False, help="Shown publicly (default: true)",
    )
    return parser if creating else _partial(parser)


seismic_station_create_parser = _station_parser(creating=True)
seismic_station_update_parser = _station_parser(creating=False)

seismic_station_list_parser = reqparse.RequestParser()
seismic_station_list_parser.add_argument(
    "limit", type=int, required=False, location="args", help="Page size (default 100, max 500)",
)
seismic_station_list_parser.add_argument(
    "offset", type=int, required=False, location="args", help="Number of stations to skip (default 0)",
)
seismic_station_list_parser.add_argument(
    "network_code", type=str, required=False, location="args", help="Exact network code, e.g. GO",
)
seismic_station_list_parser.add_argument(
    "status", type=parse_status, required=False, location="args",
    help=f"One of: {', '.join(STATION_STATUSES)}",
)
seismic_station_list_parser.add_argument(
    "station_type", type=str, required=False, location="args", help="Exact station type",
)
seismic_station_list_parser.add_argument(
    "is_visible", type=inputs.boolean, required=False, location="args", help="Only visible / hidden stations",
)
seismic_station_list_parser.add_argument(
    "q", type=str, required=False, location="args",
    help="Substring match against station_code or location",
)
