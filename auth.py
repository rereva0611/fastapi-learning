from typing import Annotated
from fastapi import Depends, Header, HTTPException

# 仅供本地学习：客户端可以伪造 X-User-ID，不是真实身份认证。
users = {
    1: {"id": 1, "username": "alice", "role": "user"},
    2: {"id": 2, "username": "bob", "role": "reviewer"},
    3: {"id": 3, "username": "charlie", "role": "admin"},
}

def get_current_user(x_user_id: Annotated[int | None, Header()] = None) -> dict:
    if x_user_id is None or x_user_id not in users:
        raise HTTPException(status_code=401, detail="Authentication required")
    return users[x_user_id]

def require_admin(user: Annotated[dict, Depends(get_current_user)]) -> dict:
    if user["role"] != "admin":
        raise HTTPException(status_code=403, detail="Admin permission required")
    return user

def require_reviewer(user: Annotated[dict, Depends(get_current_user)]) -> dict:
    if user["role"] not in ["reviewer", "admin"]:
        raise HTTPException(status_code=403, detail="Reviewer permission required")
    return user
