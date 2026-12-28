import logging

from flask_restx import Resource, marshal
from sqlalchemy import or_
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import selectinload

from app.extensions import db
from app.api.nsmodels.seismic_stations import (
    seismic_stations_ns,
    JWT_OR_API_KEY,
    seismic_station_model,
    seismic_station_list_response_model,
    seismic_station_response_model,
    published_station_list_response_model,
    message_response_model,
    error_model,
    seismic_station_create_parser,
    seismic_station_update_parser,
    seismic_station_list_parser,
)
from app.models import SeismicStation
from app.utils.auth_utils import require_permissions, resolve_actor

logger = logging.getLogger("app.seismic_stations")

LIST_DEFAULT_LIMIT = 100
LIST_MAX_LIMIT = 500

STATION_CONFLICT = (
    {"error": "conflict", "message": "A station with this network_code and station_code already exists."},
    409,
)


# --- Permissions -------------------------------------------------------------

def _require_can_station_view():
    return require_permissions("can_station_edit", "can_station_view")


def _require_can_station_edit():
    return require_permissions("can_station_edit")


# --- Field helpers -----------------------------------------------------------

def _error(message, status=400, code="validation_error"):
    return {"error": code, "message": message}, status


def _optional_str(value):
    if value is None:
        return None
    text = str(value).strip()
    return text or None


def _checked_text(model, field, value):
    """Returns (value, error) after the column length check."""
    max_length = model.__table__.c[field].type.length
    if value is not None and max_length and len(value) > max_length:
        return None, _error(f"{field} must be at most {max_length} characters.")
    return value, None


def _set_code(obj, payload, field, *, creating, required):
    """Upper-case, space-free code. Returns an error tuple or None."""
    if not (creating or field in payload):
        return None
    value = _optional_str(payload.get(field))
    if value is None:
        if required:
            return _error(f"{field} is required.")
    else:
        if any(ch.isspace() for ch in value):
            return _error(f"{field} cannot contain spaces.")
        value = value.upper()
    value, error = _checked_text(type(obj), field, value)
    if error:
        return error
    setattr(obj, field, value)
    return None


def _set_text(obj, payload, field, *, creating):
    if not (creating or field in payload):
        return None
    value, error = _checked_text(type(obj), field, _optional_str(payload.get(field)))
    if error:
        return error
    setattr(obj, field, value)
    return None


def _set_required(obj, payload, field, *, creating):
    if not (creating or field in payload):
        return None
    if payload.get(field) is None:
        return _error(f"{field} is required.")
    setattr(obj, field, payload[field])
    return None


def _set_optional(obj, payload, field, *, creating):
    if creating or field in payload:
        setattr(obj, field, payload.get(field))


def _set_with_default(obj, payload, field, default, *, creating):
    """Status / visibility: default on create; null is rejected on PATCH."""
    if creating:
        value = payload.get(field)
        setattr(obj, field, default if value is None else value)
    elif field in payload:
        if payload[field] is None:
            return _error(f"{field} cannot be null.")
        setattr(obj, field, payload[field])
    return None


def _date_order_error(start, end, start_name, end_name):
    if start is not None and end is not None and end < start:
        return _error(f"{end_name} cannot be before {start_name}.")
    return None


def _first_error(*errors):
    return next((error for error in errors if error), None)


def _apply_station_fields(station, payload, *, creating=False):
    """
    Copy parsed fields onto the station.

    Create sets every field. PATCH (payload holds only the keys the client sent)
    changes the sent keys; null clears an optional field and is rejected for required ones.
    """
    error = _first_error(
        _set_code(station, payload, "station_code", creating=creating, required=True),
        _set_code(station, payload, "network_code", creating=creating, required=True),
        _set_required(station, payload, "latitude", creating=creating),
        _set_required(station, payload, "longitude", creating=creating),
        _set_text(station, payload, "location", creating=creating),
        _set_text(station, payload, "station_type", creating=creating),
        _set_with_default(station, payload, "status", "active", creating=creating),
        _set_with_default(station, payload, "is_visible", True, creating=creating),
    )
    if error:
        return error
    for field in ("elevation", "open_date", "close_date"):
        _set_optional(station, payload, field, creating=creating)
    return _date_order_error(station.open_date, station.close_date, "open_date", "close_date")


# --- Lookups -----------------------------------------------------------------

def _audit_load_options(model):
    return (
        selectinload(model.created_by_user),
        selectinload(model.updated_by_user),
        selectinload(model.created_by_service),
        selectinload(model.updated_by_service),
    )


def _get_station_or_404(station_id):
    station = (
        SeismicStation.query.options(*_audit_load_options(SeismicStation))
        .filter_by(id=station_id)
        .first()
    )
    if not station:
        return None, _error("Seismic station not found.", 404, "not_found")
    return station, None


def _validated_page(args):
    """Returns (limit, offset, error_tuple)."""
    limit = args.get("limit")
    if limit is None:
        limit = LIST_DEFAULT_LIMIT
    elif limit < 1 or limit > LIST_MAX_LIMIT:
        return None, None, _error(f"limit must be between 1 and {LIST_MAX_LIMIT}.")
    offset = args.get("offset") or 0
    if offset < 0:
        return None, None, _error("offset cannot be negative.")
    return limit, offset, None


def _station_response(message, station, status):
    db.session.refresh(station)
    return marshal(
        {"message": message, "station": station.to_dict()},
        seismic_station_response_model,
    ), status


# --- Stations ----------------------------------------------------------------

@seismic_stations_ns.route("/seismic_stations/")
class SeismicStationsApi(Resource):
    @seismic_stations_ns.doc(security=JWT_OR_API_KEY, parser=seismic_station_list_parser)
    @seismic_stations_ns.response(200, "Success", seismic_station_list_response_model)
    @seismic_stations_ns.response(400, "Validation Error", error_model)
    @seismic_stations_ns.response(401, "Unauthorized", error_model)
    @seismic_stations_ns.response(403, "Forbidden", error_model)
    def get(self):
        """List seismic stations by network, then station code (requires can_station_view or can_station_edit)."""
        denied = _require_can_station_view()
        if denied:
            return denied

        args = seismic_station_list_parser.parse_args()
        limit, offset, error = _validated_page(args)
        if error:
            return error

        query = SeismicStation.query
        network_code = _optional_str(args.get("network_code"))
        if network_code is not None:
            query = query.filter(SeismicStation.network_code == network_code.upper())
        if args.get("status") is not None:
            query = query.filter(SeismicStation.status == args["status"])
        station_type = _optional_str(args.get("station_type"))
        if station_type is not None:
            query = query.filter(SeismicStation.station_type == station_type)
        if args.get("is_visible") is not None:
            query = query.filter(SeismicStation.is_visible.is_(bool(args["is_visible"])))
        search = _optional_str(args.get("q"))
        if search is not None:
            pattern = f"%{search}%"
            query = query.filter(
                or_(SeismicStation.station_code.ilike(pattern), SeismicStation.location.ilike(pattern))
            )

        total = query.count()
        items = (
            query.options(*_audit_load_options(SeismicStation))
            .order_by(SeismicStation.network_code.asc(), SeismicStation.station_code.asc())
            .offset(offset)
            .limit(limit)
            .all()
        )
        payload = {
            "items": [item.to_dict() for item in items],
            "total": total,
            "limit": limit,
            "offset": offset,
        }
        return marshal(payload, seismic_station_list_response_model), 200

    @seismic_stations_ns.doc(security=JWT_OR_API_KEY)
    @seismic_stations_ns.expect(seismic_station_create_parser)
    @seismic_stations_ns.response(201, "Created", seismic_station_response_model)
    @seismic_stations_ns.response(400, "Validation Error", error_model)
    @seismic_stations_ns.response(401, "Unauthorized", error_model)
    @seismic_stations_ns.response(403, "Forbidden", error_model)
    @seismic_stations_ns.response(409, "Conflict", error_model)
    def post(self):
        """Create a seismic station (requires can_station_edit)."""
        denied = _require_can_station_edit()
        if denied:
            return denied

        payload = seismic_station_create_parser.parse_args()
        station = SeismicStation()
        error = _apply_station_fields(station, payload, creating=True)
        if error:
            return error
        station.mark_created_by(resolve_actor())

        try:
            station.create()
        except IntegrityError:
            db.session.rollback()
            return STATION_CONFLICT

        logger.info(
            "Seismic station created: station_id=%s code=%s.%s",
            station.id, station.network_code, station.station_code,
        )
        return _station_response("Seismic station created successfully.", station, 201)


@seismic_stations_ns.route("/seismic_stations/<int:station_id>")
class SeismicStationDetailApi(Resource):
    @seismic_stations_ns.doc(security=JWT_OR_API_KEY)
    @seismic_stations_ns.response(200, "Success", seismic_station_model)
    @seismic_stations_ns.response(401, "Unauthorized", error_model)
    @seismic_stations_ns.response(403, "Forbidden", error_model)
    @seismic_stations_ns.response(404, "Not Found", error_model)
    def get(self, station_id):
        """Get one station (requires can_station_view or can_station_edit)."""
        denied = _require_can_station_view()
        if denied:
            return denied

        station, error = _get_station_or_404(station_id)
        if error:
            return error
        return marshal(station.to_dict(), seismic_station_model), 200

    @seismic_stations_ns.doc(security=JWT_OR_API_KEY)
    @seismic_stations_ns.expect(seismic_station_update_parser)
    @seismic_stations_ns.response(200, "Success", seismic_station_response_model)
    @seismic_stations_ns.response(400, "Validation Error", error_model)
    @seismic_stations_ns.response(401, "Unauthorized", error_model)
    @seismic_stations_ns.response(403, "Forbidden", error_model)
    @seismic_stations_ns.response(404, "Not Found", error_model)
    @seismic_stations_ns.response(409, "Conflict", error_model)
    def patch(self, station_id):
        """Partially update a station (requires can_station_edit).

        Only the keys sent are changed; null clears optional fields.
        """
        denied = _require_can_station_edit()
        if denied:
            return denied

        station, error = _get_station_or_404(station_id)
        if error:
            return error

        payload = seismic_station_update_parser.parse_args()
        # Resolve before changing fields: its queries would autoflush a duplicate code
        # and raise IntegrityError outside the try below.
        actor = resolve_actor()
        apply_error = _apply_station_fields(station, payload, creating=False)
        if apply_error:
            db.session.rollback()
            return apply_error
        station.mark_updated_by(actor)

        try:
            station.save()
        except IntegrityError:
            db.session.rollback()
            return STATION_CONFLICT

        logger.info("Seismic station updated: station_id=%s", station.id)
        return _station_response("Seismic station updated successfully.", station, 200)

    @seismic_stations_ns.doc(security=JWT_OR_API_KEY)
    @seismic_stations_ns.response(200, "Success", message_response_model)
    @seismic_stations_ns.response(401, "Unauthorized", error_model)
    @seismic_stations_ns.response(403, "Forbidden", error_model)
    @seismic_stations_ns.response(404, "Not Found", error_model)
    def delete(self, station_id):
        """Delete a station (requires can_station_edit)."""
        denied = _require_can_station_edit()
        if denied:
            return denied

        station, error = _get_station_or_404(station_id)
        if error:
            return error

        station.delete()
        logger.info("Seismic station deleted: station_id=%s", station_id)
        return marshal({"message": "Seismic station deleted successfully."}, message_response_model), 200


@seismic_stations_ns.route("/published_stations/")
class PublishedStationsApi(Resource):
    @seismic_stations_ns.doc(security=[])
    @seismic_stations_ns.response(200, "Success", published_station_list_response_model)
    def get(self):
        """List visible stations by station code (public, no auth required).

        Only stations with is_visible=true. Returns station_code, open/close dates,
        location and coordinates rounded to 0.1°.
        """
        stations = (
            SeismicStation.query.filter(SeismicStation.is_visible.is_(True))
            .order_by(SeismicStation.station_code.asc(), SeismicStation.network_code.asc())
            .all()
        )
        items = [station.to_public_dict() for station in stations]
        return marshal({"items": items, "total": len(items)}, published_station_list_response_model), 200
