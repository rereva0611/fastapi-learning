# Yuri Archive API — 学习项目

本地学习版：FastAPI + SQLAlchemy + SQLite。不要对公网开放；X-User-ID 只是模拟认证。

在项目根目录执行 `uv run fastapi dev main.py`，访问 http://127.0.0.1:8000/docs。
已有 yuri.db 无需初始化；仅在创建全新数据库时使用 `uv run python database.py`。

- main.py：应用入口
- database.py：Engine、Session、数据库依赖
- db_models.py：四张表及关联
- work_models.py：请求和响应校验
- auth.py：模拟用户及角色检查
- routers/works.py：作品查询、写入、事务
- routers/system.py：系统与统计接口

GET /works、/works/top、/works/brief、/works/{work_id} 无需认证。
POST /works 需要 X-User-ID（1、2、3）；PUT/PATCH 需要 2 或 3；POST /works/batch、DELETE 需要 3。
旧 /works/db-preview 及 /practice 路径已归档，不再使用。
