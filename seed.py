"""初始化数据库并写入演示数据：python seed.py"""
from datetime import datetime, timedelta

from werkzeug.security import generate_password_hash

from app import app
from models import Booking, Trip, User, db

DEMO_PASSWORD = "123456"

with app.app_context():
    db.drop_all()
    db.create_all()

    users = [
        User(username="xiaoming", nickname="李明", phone="13800001111",
             college="计算机学院", password_hash=generate_password_hash(DEMO_PASSWORD),
             student_no="202401170446", campus_email="202401170446@csust.edu.cn",
             is_verified=True, verified_at=datetime.now()),
        User(username="xiaohong", nickname="王红", phone="13800002222",
             college="外国语学院", password_hash=generate_password_hash(DEMO_PASSWORD),
             student_no="202402180312", campus_email="202402180312@csust.edu.cn",
             is_verified=True, verified_at=datetime.now()),
        User(username="xiaogang", nickname="赵刚", phone="13800003333",
             college="交通运输工程学院", password_hash=generate_password_hash(DEMO_PASSWORD),
             student_no="202303090127", campus_email="202303090127@csust.edu.cn",
             is_verified=True, verified_at=datetime.now()),
        # 未认证账号，用来体验认证流程
        User(username="xiaoxin", nickname="陈新", phone="13800004444",
             college="设计艺术学院", password_hash=generate_password_hash(DEMO_PASSWORD)),
    ]
    db.session.add_all(users)
    db.session.commit()

    now = datetime.now().replace(minute=0, second=0, microsecond=0)

    def at(days, hour, minute=0):
        """相对今天第 days 天、指定时刻，避免演示时间落在凌晨"""
        return (now + timedelta(days=days)).replace(hour=hour, minute=minute, second=0, microsecond=0)

    trips = [
        Trip(driver_id=users[0].id, from_place="长沙理工大学云塘校区", to_place="长沙南站",
             depart_time=at(1, 8, 30), seats_total=4, seats_left=4,
             price=15, car_info="白色大众朗逸 · 湘A·8K2Z1",
             note="早上出发，行李多也没关系，后备箱能放两个箱子。走万家丽路，可顺路接人。",
             need_approve=True),
        Trip(driver_id=users[0].id, from_place="长沙南站", to_place="长沙理工大学云塘校区",
             depart_time=at(3, 17, 30), seats_total=3, seats_left=3,
             price=15, car_info="白色大众朗逸 · 湘A·8K2Z1",
             note="下午五点后随时走，高铁晚点也没关系，等 20 分钟以内。",
             need_approve=True),
        Trip(driver_id=users[1].id, from_place="湖南大学南校区", to_place="长沙黄花机场",
             depart_time=at(1, 7, 0), seats_total=3, seats_left=2,
             price=25, car_info="蓝色特斯拉 Model 3",
             note="赶早班机，7 点准时出发，请提前 10 分钟到南校门。",
             need_approve=False),
        Trip(driver_id=users[1].id, from_place="中南大学铁道校区", to_place="长沙火车站",
             depart_time=at(2, 16, 30), seats_total=2, seats_left=2,
             price=12, car_info="蓝色特斯拉 Model 3",
             note="只带随身小包，后备箱空间有限。",
             need_approve=True),
        Trip(driver_id=users[2].id, from_place="长沙理工大学金盆岭校区", to_place="五一广场",
             depart_time=at(4, 19, 0), seats_total=4, seats_left=3,
             price=10, car_info="黑色哈弗 H6",
             note="周末去市区逛街的同学可以一起，晚上 10 点返程也能拼。",
             need_approve=True),
        Trip(driver_id=users[2].id, from_place="长沙理工大学云塘校区", to_place="湘潭大学",
             depart_time=at(5, 9, 0), seats_total=3, seats_left=3,
             price=20, car_info="黑色哈弗 H6",
             note="走长潭西高速，过路费大家平摊。",
             need_approve=True),
    ]
    db.session.add_all(trips)
    db.session.commit()

    # 一条已通过的拼车记录，方便直接看到效果
    b = Booking(trip_id=trips[2].id, passenger_id=users[2].id, seats=1,
                message="我也赶这班飞机，7 点南校门见！", status="approved")
    db.session.add(b)
    db.session.commit()

    print("演示数据已写入：4 位用户（3 个已认证）/ 6 条行程 / 1 条拼车记录")
    print("账号：" + "  ".join(f"{u.username}/{DEMO_PASSWORD}" for u in users))
