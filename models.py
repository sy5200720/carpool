"""数据库模型：用户 / 行程 / 报名"""
from datetime import datetime

from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()


class User(db.Model):
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(32), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    nickname = db.Column(db.String(32), nullable=False)
    phone = db.Column(db.String(20))
    college = db.Column(db.String(64))
    created_at = db.Column(db.DateTime, default=datetime.now)

    # ---- 校内认证 ----
    student_no = db.Column(db.String(20), unique=True)
    campus_email = db.Column(db.String(120), unique=True)
    is_verified = db.Column(db.Boolean, nullable=False, default=False)
    verify_code = db.Column(db.String(6))
    verify_expire = db.Column(db.DateTime)
    verified_at = db.Column(db.DateTime)

    trips = db.relationship("Trip", backref="driver", lazy=True)
    bookings = db.relationship("Booking", backref="passenger", lazy=True)

    def __repr__(self):
        return f"<User {self.username}>"


class Trip(db.Model):
    """一条拼车行程，由 driver 发布"""

    __tablename__ = "trips"

    id = db.Column(db.Integer, primary_key=True)
    driver_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)

    from_place = db.Column(db.String(64), nullable=False)
    to_place = db.Column(db.String(64), nullable=False)
    depart_time = db.Column(db.DateTime, nullable=False)

    seats_total = db.Column(db.Integer, nullable=False, default=3)
    seats_left = db.Column(db.Integer, nullable=False, default=3)
    price = db.Column(db.Float, default=0)          # 每人费用，0 表示免费
    car_info = db.Column(db.String(64))
    note = db.Column(db.String(200))
    need_approve = db.Column(db.Boolean, default=True)  # 是否需要车主审核

    status = db.Column(db.String(16), default="open")   # open / full / closed
    created_at = db.Column(db.DateTime, default=datetime.now)

    bookings = db.relationship(
        "Booking", backref="trip", lazy=True, cascade="all, delete-orphan"
    )

    @property
    def approved_seats(self):
        return sum(b.seats for b in self.bookings if b.status == "approved")

    @property
    def pending_count(self):
        return sum(1 for b in self.bookings if b.status == "pending")

    @property
    def is_past(self):
        return self.depart_time < datetime.now()

    @property
    def status_text(self):
        return {"open": "可拼", "full": "已满", "closed": "已关闭"}.get(self.status, self.status)


class Booking(db.Model):
    """乘客对某个行程的报名申请"""

    __tablename__ = "bookings"
    __table_args__ = (db.UniqueConstraint("trip_id", "passenger_id", name="uq_trip_passenger"),)

    id = db.Column(db.Integer, primary_key=True)
    trip_id = db.Column(db.Integer, db.ForeignKey("trips.id"), nullable=False)
    passenger_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    seats = db.Column(db.Integer, default=1)
    message = db.Column(db.String(200))
    status = db.Column(db.String(16), default="pending")  # pending/approved/rejected/cancelled
    created_at = db.Column(db.DateTime, default=datetime.now)

    @property
    def status_text(self):
        return {
            "pending": "待车主确认",
            "approved": "已通过",
            "rejected": "已拒绝",
            "cancelled": "已取消",
        }.get(self.status, self.status)
