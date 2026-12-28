from app.extensions import db
from app.models.base import ActorAuditMixin, BaseModel

STATION_STATUSES = ("active", "inactive", "maintenance")


class SeismicStation(db.Model, BaseModel, ActorAuditMixin):
    __tablename__ = "seismic_stations"
    __table_args__ = (
        db.UniqueConstraint("network_code", "station_code", name="uq_seismic_stations_network_station"),
    )

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    status = db.Column(db.String(20), nullable=False, default="active", index=True)
    # FDSN codes: network up to 2 chars, station up to 5; a little headroom for local networks.
    station_code = db.Column(db.String(8), nullable=False, index=True)
    network_code = db.Column(db.String(8), nullable=False, index=True)
    location = db.Column(db.String(255), nullable=True)

    latitude = db.Column(db.Float, nullable=False)
    longitude = db.Column(db.Float, nullable=False)
    elevation = db.Column(db.Float, nullable=True)  # meters above sea level

    open_date = db.Column(db.Date, nullable=True)
    close_date = db.Column(db.Date, nullable=True)
    station_type = db.Column(db.String(50), nullable=True)
    is_visible = db.Column(db.Boolean, nullable=False, default=True)

    created_at = db.Column(db.DateTime, nullable=False, default=db.func.now())
    updated_at = db.Column(db.DateTime, nullable=True)
    created_by_user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True)
    updated_by_user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True)
    created_by_service_id = db.Column(db.Integer, db.ForeignKey("services.id"), nullable=True)
    updated_by_service_id = db.Column(db.Integer, db.ForeignKey("services.id"), nullable=True)

    created_by_user = db.relationship("User", foreign_keys=[created_by_user_id])
    updated_by_user = db.relationship("User", foreign_keys=[updated_by_user_id])
    created_by_service = db.relationship("Service", foreign_keys=[created_by_service_id])
    updated_by_service = db.relationship("Service", foreign_keys=[updated_by_service_id])


    def to_dict(self):
        return {
            "id": self.id,
            "status": self.status,
            "station_code": self.station_code,
            "network_code": self.network_code,
            "location": self.location,
            "latitude": self.latitude,
            "longitude": self.longitude,
            "elevation": self.elevation,
            "open_date": self.open_date.isoformat() if self.open_date else None,
            "close_date": self.close_date.isoformat() if self.close_date else None,
            "station_type": self.station_type,
            "is_visible": bool(self.is_visible),
            **self.audit_dict(),
        }

    def to_public_dict(self):
        """Fields shown on the public published stations page; coordinates to 0.1° only."""
        return {
            "station_code": self.station_code,
            "open_date": self.open_date.isoformat() if self.open_date else None,
            "close_date": self.close_date.isoformat() if self.close_date else None,
            "location": self.location,
            "latitude": round(self.latitude, 1),
            "longitude": round(self.longitude, 1),
        }

    def __repr__(self):
        return f"<SeismicStation id={self.id} {self.network_code}.{self.station_code}>"
