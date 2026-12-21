"""校园拼车平台 —— Flask 主程序"""
import os
import random
import re
import smtplib
from datetime import datetime, timedelta
from email.message import EmailMessage
from functools import wraps

from flask import (
    Flask, abort, flash, redirect, render_template, request, session, url_for,
)
from werkzeug.security import check_password_hash, generate_password_hash

from models import Booking, Trip, User, db

BASE_DIR = os.path.abspath(os.path.dirname(__file__))
WEEKDAYS = ["周一", "周二", "周三", "周四", "周五", "周六", "周日"]

app = Flask(__name__)
app.config.update(
    SECRET_KEY="campus-carpool-dev-key-change-me",
    SQLALCHEMY_DATABASE_URI="sqlite:///" + os.path.join(BASE_DIR, "carpool.db"),
    SQLALCHEMY_TRACK_MODIFICATIONS=False,

    # ---- 校内认证 ----
    # 允许注册/认证的学校邮箱域名（可继续往后加）
    CAMPUS_EMAIL_DOMAINS=(
        "csust.edu.cn",     # 长沙理工大学
        "hnu.edu.cn",       # 湖南大学
        "csu.edu.cn",       # 中南大学
        "hunnu.edu.cn",     # 湖南师范大学
        "hnust.edu.cn",     # 湖南科技大学
    ),
    VERIFY_CODE_TTL=10,                    # 验证码有效期（分钟）
    VERIFY_RESEND_SECONDS=60,              # 重发冷却（秒）
    # console：验证码打印在控制台并用页面提示（本地学习默认）
    # smtp：真实发邮件，需配置下面的 SMTP_* 变量
    MAIL_MODE=os.environ.get("MAIL_MODE", "console"),
    SMTP_HOST=os.environ.get("SMTP_HOST", ""),
    SMTP_PORT=int(os.environ.get("SMTP_PORT", "465")),
    SMTP_USER=os.environ.get("SMTP_USER", ""),
    SMTP_PASS=os.environ.get("SMTP_PASS", ""),
)
db.init_app(app)


# ---------------------------------------------------------------- 工具函数
def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not session.get("uid"):
            flash("请先登录再操作", "warn")
            return redirect(url_for("login", next=request.path))
        return view(*args, **kwargs)

    return wrapped


def current_user():
    uid = session.get("uid")
    return db.session.get(User, uid) if uid else None


def verified_required(view):
    """登录 + 已通过校内认证，才能发布行程 / 报名拼车"""

    @wraps(view)
    def wrapped(*args, **kwargs):
        if not session.get("uid"):
            flash("请先登录再操作", "warn")
            return redirect(url_for("login", next=request.path))
        user = current_user()
        if not user or not user.is_verified:
            flash("发布和拼车前需要先完成校内认证（学号 + 校园邮箱）", "warn")
            return redirect(url_for("verify", next=request.path))
        return view(*args, **kwargs)

    return wrapped


def email_domain_ok(email):
    """邮箱必须是白名单内学校域名：xxx@csust.edu.cn"""
    if "@" not in email:
        return False
    domain = email.rsplit("@", 1)[1].strip().lower()
    return any(
        domain == d or domain.endswith("." + d)
        for d in app.config["CAMPUS_EMAIL_DOMAINS"]
    )


def send_verify_mail(email, code):
    """返回 'console' / 'smtp'；失败返回 None"""
    ttl = app.config["VERIFY_CODE_TTL"]
    if app.config["MAIL_MODE"] != "smtp" or not app.config["SMTP_HOST"]:
        print(f"[校园认证] 开发模式验证码 -> {email}: {code}")
        return "console"

    msg = EmailMessage()
    msg["Subject"] = "【校园拼车】校内认证验证码"
    msg["From"] = app.config["SMTP_USER"]
    msg["To"] = email
    msg.set_content(
        f"你的校园拼车认证验证码是：{code}\n"
        f"{ttl} 分钟内有效。如非本人操作请忽略本邮件。"
    )
    host, port = app.config["SMTP_HOST"], app.config["SMTP_PORT"]
    try:
        if port == 465:
            with smtplib.SMTP_SSL(host, port, timeout=10) as s:
                s.login(app.config["SMTP_USER"], app.config["SMTP_PASS"])
                s.send_message(msg)
        else:
            with smtplib.SMTP(host, port, timeout=10) as s:
                s.starttls()
                s.login(app.config["SMTP_USER"], app.config["SMTP_PASS"])
                s.send_message(msg)
    except Exception as exc:  # 网络/授权异常不应该让页面 500
        print("[校园认证] 邮件发送失败:", exc)
        return None
    return "smtp"



def parse_int(value, default=0):
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def parse_float(value, default=0.0):
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


@app.context_processor
def inject_globals():
    return {"me": current_user(), "now": datetime.now()}


@app.template_filter("dt")
def fmt_dt(value):
    """12月24日 08:30"""
    return value.strftime("%m月%d日 %H:%M") if value else ""


@app.template_filter("weekday")
def fmt_weekday(value):
    return WEEKDAYS[value.weekday()] if value else ""


# ---------------------------------------------------------------- 首页与搜索
@app.route("/")
def index():
    q_from = request.args.get("from", "").strip()
    q_to = request.args.get("to", "").strip()
    q_date = request.args.get("date", "").strip()

    query = Trip.query
    if q_from:
        query = query.filter(Trip.from_place.contains(q_from))
    if q_to:
        query = query.filter(Trip.to_place.contains(q_to))
    if q_date:
        query = query.filter(db.func.date(Trip.depart_time) == q_date)
    else:
        query = query.filter(Trip.depart_time >= datetime.now())

    trips = query.order_by(Trip.depart_time.asc()).all()
    hot_routes = [
        ("长沙理工大学云塘校区", "长沙南站"),
        ("长沙理工大学金盆岭校区", "五一广场"),
        ("湖南大学南校区", "长沙黄花机场"),
    ]
    return render_template(
        "index.html", trips=trips, q_from=q_from, q_to=q_to, q_date=q_date,
        hot_routes=hot_routes,
    )


# ---------------------------------------------------------------- 注册 / 登录
@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        nickname = request.form.get("nickname", "").strip()
        password = request.form.get("password", "")
        password2 = request.form.get("password2", "")
        phone = request.form.get("phone", "").strip()
        college = request.form.get("college", "").strip()

        error = None
        if not (3 <= len(username) <= 20):
            error = "用户名需为 3～20 个字符"
        elif User.query.filter_by(username=username).first():
            error = "该用户名已被注册"
        elif not nickname:
            error = "请填写昵称"
        elif len(password) < 6:
            error = "密码至少 6 位"
        elif password != password2:
            error = "两次输入的密码不一致"

        if error:
            flash(error, "error")
            return render_template("register.html", form=request.form), 400

        user = User(
            username=username,
            nickname=nickname,
            phone=phone,
            college=college,
            password_hash=generate_password_hash(password),
        )
        db.session.add(user)
        db.session.commit()
        session["uid"] = user.id
        flash(f"欢迎加入，{nickname}！", "ok")
        return redirect(url_for("index"))

    return render_template("register.html", form={})


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        user = User.query.filter_by(username=username).first()
        if user and check_password_hash(user.password_hash, password):
            session["uid"] = user.id
            flash(f"欢迎回来，{user.nickname}", "ok")
            nxt = request.form.get("next") or url_for("index")
            return redirect(nxt if nxt.startswith("/") else url_for("index"))
        flash("用户名或密码不正确", "error")
        return render_template("login.html", form=request.form), 400

    return render_template("login.html", form={}, next=request.args.get("next", ""))


@app.route("/logout")
def logout():
    session.clear()
    flash("已退出登录", "ok")
    return redirect(url_for("index"))


# ---------------------------------------------------------------- 校内认证
@app.route("/verify", methods=["GET", "POST"])
@login_required
def verify():
    user = current_user()
    if user.is_verified:
        flash("你已经完成校内认证了", "ok")
        return redirect(url_for("index"))

    step = "form"
    form = {"student_no": user.student_no or "", "campus_email": user.campus_email or ""}

    if request.method == "POST":
        action = request.form.get("action", "send")
        nxt = request.form.get("next", "")

        if action == "confirm":
            code = request.form.get("code", "").strip()
            if not user.verify_code:
                flash("请先获取验证码", "warn")
            elif not user.verify_expire or user.verify_expire < datetime.now():
                flash("验证码已过期，请点击「重新获取」", "error")
            elif not re.fullmatch(r"\d{6}", code) or code != user.verify_code:
                flash("验证码不正确，请对照邮件重新输入", "error")
            else:
                user.is_verified = True
                user.verified_at = datetime.now()
                user.verify_code = None
                user.verify_expire = None
                db.session.commit()
                flash("校内认证通过，现在可以发布行程和拼车了", "ok")
                return redirect(nxt if nxt.startswith("/") else url_for("index"))

        else:  # 发送验证码
            student_no = request.form.get("student_no", "").strip()
            email = request.form.get("campus_email", "").strip().lower()
            form = {"student_no": student_no, "campus_email": email}

            error = None
            if not re.fullmatch(r"[A-Za-z0-9]{6,16}", student_no):
                error = "学号需为 6～16 位数字或字母"
            elif not email_domain_ok(email):
                error = "请使用学校邮箱（" + "、".join("@" + d for d in app.config["CAMPUS_EMAIL_DOMAINS"]) + "）"
            elif User.query.filter(User.student_no == student_no, User.id != user.id).first():
                error = "该学号已被其他账号认证"
            elif User.query.filter(User.campus_email == email, User.id != user.id).first():
                error = "该校园邮箱已被其他账号使用"
            else:
                sent_at = user.verify_expire - timedelta(minutes=app.config["VERIFY_CODE_TTL"]) if user.verify_expire else None
                if sent_at and (datetime.now() - sent_at).total_seconds() < app.config["VERIFY_RESEND_SECONDS"]:
                    error = f"发送太频繁，请 {app.config['VERIFY_RESEND_SECONDS']} 秒后再试"

            if error:
                flash(error, "error")
            else:
                code = f"{random.randint(0, 999999):06d}"
                user.student_no = student_no
                user.campus_email = email
                user.verify_code = code
                user.verify_expire = datetime.now() + timedelta(minutes=app.config["VERIFY_CODE_TTL"])
                db.session.commit()

                result = send_verify_mail(email, code)
                if result == "console":
                    flash(f"【开发模式】验证码：{code}（正式环境会发到 {email}）", "warn")
                elif result == "smtp":
                    flash(f"验证码已发送到 {email}，{app.config['VERIFY_CODE_TTL']} 分钟内有效", "ok")
                else:
                    flash("验证码邮件发送失败，请检查 SMTP 配置或改用开发模式", "error")

    # 有未过期的验证码就停在输码这一步
    if user.verify_code and user.verify_expire and user.verify_expire > datetime.now():
        step = "code"

    return render_template(
        "verify.html", step=step, form=form, next=request.form.get("next", "") or request.args.get("next", ""),
        ttl=app.config["VERIFY_CODE_TTL"], domains=app.config["CAMPUS_EMAIL_DOMAINS"],
    )


# ---------------------------------------------------------------- 行程
@app.route("/trip/new", methods=["GET", "POST"])
@verified_required
def create_trip():
    if request.method == "POST":
        from_place = request.form.get("from_place", "").strip()
        to_place = request.form.get("to_place", "").strip()
        depart_raw = request.form.get("depart_time", "")
        seats = parse_int(request.form.get("seats_total"), 0)
        price = parse_float(request.form.get("price"), 0)
        car_info = request.form.get("car_info", "").strip()
        note = request.form.get("note", "").strip()
        need_approve = bool(request.form.get("need_approve"))

        error = None
        try:
            depart_time = datetime.fromisoformat(depart_raw)
        except ValueError:
            depart_time = None
            error = "请选择有效的出发时间"
        if not error:
            if not from_place or not to_place:
                error = "出发地和目的地都要填写"
            elif from_place == to_place:
                error = "出发地和目的地不能相同"
            elif depart_time <= datetime.now():
                error = "出发时间需要晚于当前时间"
            elif not (1 <= seats <= 8):
                error = "可拼座位数需在 1～8 之间"
            elif price < 0:
                error = "费用不能为负数"

        if error:
            flash(error, "error")
            return render_template("publish.html", form=request.form), 400

        trip = Trip(
            driver_id=session["uid"], from_place=from_place, to_place=to_place,
            depart_time=depart_time, seats_total=seats, seats_left=seats,
            price=price, car_info=car_info, note=note, need_approve=need_approve,
        )
        db.session.add(trip)
        db.session.commit()
        flash("行程发布成功，等同学来拼车吧", "ok")
        return redirect(url_for("trip_detail", trip_id=trip.id))

    return render_template("publish.html", form={})


@app.route("/trip/<int:trip_id>")
def trip_detail(trip_id):
    trip = db.session.get(Trip, trip_id) or abort(404)
    my_booking = None
    if session.get("uid"):
        my_booking = Booking.query.filter_by(
            trip_id=trip.id, passenger_id=session["uid"]
        ).first()
    applications = (
        Booking.query.filter(Booking.trip_id == trip.id, Booking.status != "cancelled")
        .order_by(Booking.created_at.desc()).all()
    )
    return render_template(
        "trip_detail.html", trip=trip, my_booking=my_booking, applications=applications,
    )


@app.route("/trip/<int:trip_id>/close", methods=["POST"])
@login_required
def close_trip(trip_id):
    trip = db.session.get(Trip, trip_id) or abort(404)
    if trip.driver_id != session["uid"]:
        abort(403)
    trip.status = "open" if trip.status == "closed" else "closed"
    db.session.commit()
    flash("行程状态已更新", "ok")
    return redirect(url_for("trip_detail", trip_id=trip.id))


# ---------------------------------------------------------------- 报名
@app.route("/trip/<int:trip_id>/book", methods=["POST"])
@verified_required
def book_trip(trip_id):
    trip = db.session.get(Trip, trip_id) or abort(404)
    uid = session["uid"]
    seats = parse_int(request.form.get("seats"), 1)
    message = request.form.get("message", "").strip()

    if trip.driver_id == uid:
        flash("不能报名自己发布的行程", "error")
    elif trip.status != "open":
        flash("该行程当前不可报名", "error")
    elif trip.depart_time <= datetime.now():
        flash("该行程已出发", "error")
    elif not (1 <= seats <= trip.seats_left):
        flash(f"最多还能拼 {trip.seats_left} 个座位", "error")
    elif Booking.query.filter_by(trip_id=trip.id, passenger_id=uid).first():
        flash("你已经申请过这个行程了", "warn")
    else:
        booking = Booking(
            trip_id=trip.id, passenger_id=uid, seats=seats, message=message,
            status="pending" if trip.need_approve else "approved",
        )
        db.session.add(booking)
        if not trip.need_approve:
            trip.seats_left -= seats
            if trip.seats_left <= 0:
                trip.status = "full"
        db.session.commit()
        flash("申请已提交，等待车主确认" if trip.need_approve else "报名成功，记得联系车主", "ok")

    return redirect(url_for("trip_detail", trip_id=trip.id))


@app.route("/booking/<int:booking_id>/<action>", methods=["POST"])
@login_required
def handle_booking(booking_id, action):
    booking = db.session.get(Booking, booking_id) or abort(404)
    trip = booking.trip
    uid = session["uid"]

    if action in ("approve", "reject"):
        if trip.driver_id != uid:
            abort(403)
        if booking.status != "pending":
            flash("该申请已处理过了", "warn")
        elif action == "approve":
            if booking.seats > trip.seats_left:
                flash("剩余座位不足，无法通过", "error")
            else:
                booking.status = "approved"
                trip.seats_left -= booking.seats
                if trip.seats_left <= 0:
                    trip.seats_left = 0
                    trip.status = "full"
                flash("已通过该申请", "ok")
        else:
            booking.status = "rejected"
            flash("已拒绝该申请", "ok")

    elif action == "cancel":
        if booking.passenger_id != uid:
            abort(403)
        if booking.status == "approved":
            trip.seats_left = min(trip.seats_total, trip.seats_left + booking.seats)
            if trip.status == "full":
                trip.status = "open"
        booking.status = "cancelled"
        flash("已取消报名", "ok")

    elif action == "remove":
        if trip.driver_id != uid:
            abort(403)
        if booking.status == "approved":
            trip.seats_left = min(trip.seats_total, trip.seats_left + booking.seats)
            if trip.status == "full":
                trip.status = "open"
        booking.status = "cancelled"
        flash("已移除该乘客", "ok")
    else:
        abort(404)

    db.session.commit()
    return redirect(request.referrer or url_for("trip_detail", trip_id=trip.id))


# ---------------------------------------------------------------- 个人中心
@app.route("/my/trips")
@login_required
def my_trips():
    trips = (
        Trip.query.filter_by(driver_id=session["uid"])
        .order_by(Trip.depart_time.desc()).all()
    )
    return render_template("my_trips.html", trips=trips)


@app.route("/my/bookings")
@login_required
def my_bookings():
    bookings = (
        Booking.query.filter_by(passenger_id=session["uid"])
        .order_by(Booking.created_at.desc()).all()
    )
    return render_template("my_bookings.html", bookings=bookings)


# ---------------------------------------------------------------- 错误页
@app.errorhandler(404)
def not_found(e):
    return render_template("404.html"), 404


@app.errorhandler(403)
def forbidden(e):
    return render_template("404.html", code=403, msg="你没有权限进行这个操作"), 403


with app.app_context():
    db.create_all()


if __name__ == "__main__":
    app.run(debug=True)
