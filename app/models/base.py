from app.extensions import db


class BaseModel():

    def create(self, commit=True):
        db.session.add(self)
        if commit:
            self.save()
        else:
            db.session.flush()

    @staticmethod
    def save():
        db.session.commit()

    def delete(self):
        db.session.delete(self)
        self.save()

class ActorAuditMixin:
    """
    Who created / last changed a row: a logged-in user or a service API key.

    The model must define created_at, updated_at, created_by_user/_service and
    updated_by_user/_service (with their *_id columns).
    """

    def mark_created_by(self, actor):
        self.created_by_user_id = actor["user_id"]
        self.created_by_service_id = actor["service"].id if actor["service"] else None

    def mark_updated_by(self, actor):
        self.updated_at = db.func.now()
        self.updated_by_user_id = actor["user_id"]
        self.updated_by_service_id = actor["service"].id if actor["service"] else None

    @staticmethod
    def _actor_dict(user, service):
        if user is not None:
            full_name = f"{user.first_name or ''} {user.last_name or ''}".strip()
            return {"kind": "user", "name": full_name or user.email}
        if service is not None:
            return {"kind": "service", "name": service.name}
        return None

    def audit_dict(self):
        created_by = self._actor_dict(self.created_by_user, self.created_by_service)
        updated_by = self._actor_dict(self.updated_by_user, self.updated_by_service)
        created_at = self.created_at.isoformat() if self.created_at else None
        updated_at = self.updated_at.isoformat() if self.updated_at else None
        return {
            "created_at": created_at,
            "created_by": created_by,
            "updated_at": updated_at,
            "updated_by": updated_by,
            # "Last editor / last edited (UTC)" columns: the creator until the first edit.
            "last_editor": updated_by if self.updated_at else created_by,
            "last_edited_at": updated_at or created_at,
        }
