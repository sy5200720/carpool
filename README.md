# 校园拼车平台（Flask）

校内同学互助拼车平台：发布行程、搜索顺路车、申请座位、车主审核、个人行程管理。

## 运行

```cmd
cd C:\Users\29780\Desktop\flask_project
py app.py
```

浏览器打开 <http://127.0.0.1:5000>

- 首次运行 / 想重置演示数据：`py seed.py`
- 退出服务：在运行窗口按 `Ctrl + C`

## 演示账号（密码均为 123456）

| 用户名 | 昵称 | 学院 | 状态 |
| --- | --- | --- | --- |
| xiaoming | 李明 | 计算机学院 | 已认证 |
| xiaohong | 王红 | 外国语学院 | 已认证 |
| xiaogang | 赵刚 | 交通运输工程学院 | 已认证 |
| xiaoxin | 陈新 | 设计艺术学院 | **未认证**，用来看认证流程 |

## 校内认证

未认证账号只能浏览，发布行程 / 申请拼车会先被引导到 `/verify`。

流程：填学号 + 学校邮箱 → 收 6 位验证码 → 输码激活。认证后在行程卡片、详情页、申请列表里都会显示「✓ 已认证」。

- 邮箱域名白名单在 `app.py` 的 `CAMPUS_EMAIL_DOMAINS`，默认 csust / hnu / csu / hunnu / hnust，可自行加减
- 学号 6～16 位数字或字母，学号与邮箱都唯一：一个学号、一个邮箱只能认证一个账号
- 验证码 6 位、10 分钟有效、60 秒内不可重发
- `MAIL_MODE=console`（默认）：验证码打印在控制台，同时用页面顶部提示条显示，本地演示不用配邮箱
- `MAIL_MODE=smtp`：真实发邮件，需设置环境变量 `SMTP_HOST` / `SMTP_PORT` / `SMTP_USER` / `SMTP_PASS`（QQ、163 邮箱要填「授权码」而不是登录密码）

```cmd
set MAIL_MODE=smtp
set SMTP_HOST=smtp.qq.com
set SMTP_PORT=465
set SMTP_USER=你的邮箱@qq.com
set SMTP_PASS=邮箱授权码
py app.py
```

已有数据库（不是用 `seed.py` 重建的）要先补字段：`py migrate.py`，会把老账号标记为已认证，避免突然不能发车。

## 目录结构

```
flask_project/
├── app.py              路由、表单校验、登录态、校内认证、业务逻辑
├── models.py           User / Trip / Booking 三张表
├── seed.py             建表 + 写入演示数据（会清空原数据）
├── migrate.py          给旧库补认证字段（保留数据）
├── carpool.db          SQLite 数据库（运行后自动生成）
├── templates/
│   ├── base.html       导航、消息提示、页脚
│   ├── index.html      首页 + 搜索 + 行程卡片
│   ├── login.html / register.html
│   ├── verify.html     校内认证（填学号邮箱 / 输验证码）
│   ├── publish.html    发布行程表单
│   ├── trip_detail.html 行程详情 + 报名 + 车主审批
│   ├── my_trips.html   我发布的行程
│   ├── my_bookings.html 我拼的车
│   └── 404.html
└── static/css/style.css 全部样式（无 CDN 依赖，离线可用）
```

## 已实现的规则

- 注册校验：用户名 3～20 位且唯一、密码 ≥6 位、两次密码一致
- 校内认证：学校邮箱域名白名单 + 学号 + 6 位验证码；未认证只能浏览，认证后才能发布和报名
- 发布校验：出发地 ≠ 目的地、出发时间必须晚于当前、座位 1～8、费用不为负
- 报名限制：不能报自己的行程、不能重复报名、不能超过剩余座位
- 车主可设置「是否需要审核」：需要则申请为待确认，不需要则报名即成功
- 座位联动：通过申请扣减余座，满员自动置为「已满」并停止报名；取消/移除会退回座位
- 首页默认只显示未出发的行程，可按出发地、目的地、日期筛选
- 过期行程、已关闭行程、403/404 都有对应提示页

## 换成 MySQL（可选）

```cmd
py -m pip install pymysql
```

把 `app.py` 里的连接串替换掉：

```python
app.config["SQLALCHEMY_DATABASE_URI"] = "mysql+pymysql://root:密码@localhost:3306/carpool?charset=utf8mb4"
```

先在 MySQL 里建库 `CREATE DATABASE carpool DEFAULT CHARSET utf8mb4;`，再运行 `py seed.py`。

## 可以继续做的方向

1. 行程评论 / 站内私信，减少直接暴露手机号
2. 按学校邮箱后缀限制注册，做真正的「校内」认证
3. 地图选点 + 距离估算（高德/腾讯地图 API）
4. 信用分与投诉，恶意放鸽子扣分
5. 分页与缓存，数据量上来后首页别一次全查

## 常见问题

- 端口被占用：改用 5001 启动，或先结束占用 5000 的进程。
- 页面报 no such table：先执行 py seed.py 建表。
