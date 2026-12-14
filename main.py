from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from routers.auth import router as auth_router
from routers.system import router as system_router
from routers.works import router as works_router

app = FastAPI(title="Yuri Archive API", description="公共百合资料库后端", version="0.1.0")


@app.exception_handler(RequestValidationError)
async def request_validation_error(_request: Request, exc: RequestValidationError):
    detail = [
        {"loc": error["loc"], "type": error["type"], "msg": "Invalid input"}
        for error in exc.errors()
    ]
    return JSONResponse(status_code=422, content={"detail": detail})


app.include_router(works_router)
app.include_router(system_router)
app.include_router(auth_router)
