from sqlalchemy import UniqueConstraint

from extentions import db


class Driver(db.Model):
    __tablename__ = "drivers"
    __table_args__ = (
        UniqueConstraint("license_number", name="uq_driver_license_number"),
    )

    id = db.Column(db.Integer, primary_key=True)
    operator_id = db.Column(
        db.Integer,
        db.ForeignKey("operators.id"),
        nullable=False,
        index=True,
    )
    full_name = db.Column(db.String(120), nullable=False)
    phone = db.Column(db.String(30), nullable=False)
    license_number = db.Column(db.String(80), nullable=False)
    license_document_filename = db.Column(db.String(100), nullable=False)
    review_status = db.Column(db.String(20), nullable=False, default="pending")

    operator = db.relationship("Operator", back_populates="drivers")
    trips = db.relationship("Trip", back_populates="driver")
