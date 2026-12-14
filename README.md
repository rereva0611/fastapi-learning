# fastapi-learning

公共百合资料库的 FastAPI 学习项目，包含作品管理和用户认证，使用 SQLite 存储数据。

## 配置环境

安装 Python 3.14 或更高版本，以及 `uv`。在项目根目录运行

```bash
uv sync --locked
uv run python -c 'import secrets; print(secrets.token_hex(32))'
```

在项目根目录的 `.env` 中将 `JWT_SECRET_KEY` 设为生成的密钥。

## 启动

```bash
uv run python database.py
uv run uvicorn main:app --reload --env-file .env
```

启动后打开 [接口文档](http://127.0.0.1:8000/docs)。
