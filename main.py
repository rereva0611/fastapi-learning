from fastapi import FastAPI
from routers.works import router as works_router
from routers.system import router as system_router
from routers.auth import router as auth_router

app = FastAPI(title="Yuri Archive API", description="公共百合资料库后端", version="0.1.0")
app.include_router(works_router)
app.include_router(system_router)
app.include_router(auth_router)