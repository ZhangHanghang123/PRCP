"""PRCP 后端入口 — 8006 /prcp/api"""
import logging
import sys

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import settings
from app.database import engine, Base, SessionLocal
from app.auth import init_admin
from app.routers import auth, dashboard
from app.routers import coa, reports, balance, basic, kpi, admin, data_maint, model, reverse, data_reverse, rate, dict, sim, engines
from app.routers import esg
from app.routers import esg_bridge
from app.routers import metric_coefficient, reverse_dashboard
from app.routers import lcr_param
from app.routers import nsfr_param
from app.routers import cet1_param, eve_param, nim_param, roe_param
from app.routers import operating_cost
from app.routers import nsfr_param

# 导入引擎子包，触发自动注册（必须在 include_router 之前）
import app.services.calculate_engine.new_business  # noqa: F401

logging.basicConfig(
    level=settings.LOG_LEVEL,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    stream=sys.stdout,
)
log = logging.getLogger("prcp")

app = FastAPI(
    title=settings.PROJECT_NAME,
    version="1.0.0",
    docs_url="/prcp/api/docs",
    redoc_url="/prcp/api/redoc",
    openapi_url="/prcp/api/openapi.json",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
def on_startup():
    log.info(f"🚀 {settings.PROJECT_NAME} 启动中 …")
    try:
        Base.metadata.create_all(bind=engine)
        log.info("✅ 数据库表已就绪")
        with SessionLocal() as db:
            init_admin(db)
        log.info("✅ 默认 admin 账号已就绪")
    except Exception as e:
        log.error(f"❌ 初始化失败: {e}")

    # 后台预热 ESG 情景包的 market.pt 解析缓存：
    # 让「结果分析」首屏不必等 10~20 秒的实时解析（不阻塞启动）
    try:
        from app.services.esg_bridge import warm_all_scenario_caches
        warm_all_scenario_caches()
    except Exception as e:
        log.warning(f"⚠ 情景缓存预热未启动: {e}")


@app.get("/prcp/api/health")
async def health():
    return {"status": "ok", "project": settings.PROJECT_CODE, "version": "1.0.0"}


app.include_router(auth.router, prefix="/prcp/api")
app.include_router(dashboard.router, prefix="/prcp/api")
app.include_router(coa.router, prefix="/prcp/api")
app.include_router(reports.router, prefix="/prcp/api")
app.include_router(balance.router, prefix="/prcp/api")
app.include_router(basic.router, prefix="/prcp/api")
app.include_router(kpi.router, prefix="/prcp/api")
app.include_router(admin.router, prefix="/prcp/api")
app.include_router(data_maint.router, prefix="/prcp/api")
app.include_router(model.router, prefix="/prcp/api")
app.include_router(reverse.router, prefix="/prcp/api")
app.include_router(data_reverse.router, prefix="/prcp/api")
app.include_router(rate.router, prefix="/prcp/api")
app.include_router(dict.router, prefix="/prcp/api")
app.include_router(sim.router, prefix="/prcp/api")
app.include_router(engines.router, prefix="/prcp/api")
app.include_router(esg.router, prefix="/prcp/api")
app.include_router(esg_bridge.router, prefix="/prcp/api")
app.include_router(metric_coefficient.router, prefix="/prcp/api")
app.include_router(reverse_dashboard.router, prefix="/prcp/api")
app.include_router(lcr_param.router, prefix="/prcp/api")
app.include_router(nsfr_param.router, prefix="/prcp/api")
app.include_router(cet1_param.router, prefix="/prcp/api")
app.include_router(eve_param.router, prefix="/prcp/api")
app.include_router(nim_param.router, prefix="/prcp/api")
app.include_router(roe_param.router, prefix="/prcp/api")
app.include_router(operating_cost.router, prefix="/prcp/api")


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app.main:app", host="0.0.0.0", port=settings.PORT, reload=False)