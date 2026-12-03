from datetime import datetime, timezone

from extentions import db


class TripLocation(db.Model):
    __tablename__ = "trip_locations"

    trip_id = db.Column(db.Integer, db.ForeignKey("trips.id"), primary_key=True)
    latitude = db.Column(db.Float, nullable=False)
    longitude = db.Column(db.Float, nullable=False)
    accuracy_m = db.Column(db.Float, nullable=True)
    updated_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )
    is_sharing = db.Column(db.Boolean, nullable=False, default=True)

    trip = db.relationship("Trip", back_populates="live_location")
