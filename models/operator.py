from extentions import db


class Operator(db.Model):
    __tablename__ = "operators"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, unique=True)
    company_name = db.Column(db.String(120), nullable=False)
    registration_number = db.Column(db.String(80), nullable=False, unique=True)
    phone = db.Column(db.String(30), nullable=True)
    approval_status = db.Column(db.String(20), nullable=False, default="approved")
    license_document_filename = db.Column(db.String(100), nullable=True)
    license_review_status = db.Column(db.String(20), nullable=False, default="not_submitted")
    payment_method = db.Column(db.String(20), nullable=True)
    payment_account_name = db.Column(db.String(120), nullable=True)
    payment_account_number = db.Column(db.String(100), nullable=True)
    payment_instructions = db.Column(db.String(500), nullable=True)

    user = db.relationship("User", back_populates="operator", uselist=False)
    buses = db.relationship("Bus", back_populates="operator", cascade="all, delete-orphan")
    drivers = db.relationship("Driver", back_populates="operator", cascade="all, delete-orphan")

    def __repr__(self):
        return f"<Operator id={self.id} company={self.company_name!r}>"
