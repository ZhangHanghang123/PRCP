"""PRCP ↔ citideepalm ESG 桥接路由

端点（全部挂在 /prcp/api 下，与其他模块同级）：
    POST /esg-bridge/generate      生成桥接包（导出 CSV → 调 citideepalm → 落库）
    GET  /esg-bridge/packages      桥接包列表
    GET  /esg-bridge/packages/{id} 桥接包详情（含 metadata 全量）
    POST /esg-bridge/packages/{id}/infer   触发推理（bmd / neural）
    GET  /esg-bridge/results       推理结果列表
    GET  /esg-bridge/results/{id}  推理结果详情（月度余额走势 + 期末摘要）
"""
from __future__ import annotations

import asyncio
import json
import uuid
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import text
from sqlalchemy.orm import Session
from fastapi.responses import JSONResponse

from app.database import get_db
from app.routers.auth import get_current_user
from app.services import esg_bridge

router = APIRouter(tags=["esg-bridge"])


class GenerateIn(BaseModel):
    scheme_id: Optional[int] = None
    source: str = Field("ECB", pattern="^(ECB|FRB|CUSTOM|BANK|CNYBOND)$")
    start_date: str = "2015-01-01"
    end_date: str = "2030-12-31"
    scenario_count: int = Field(50, ge=1, le=5000)
    seed: int = 42
    initial_date: Optional[str] = None


class InferIn(BaseModel):
    mode: str = Field("bmd", pattern="^(bmd|neural)$")
    scenario_index: int = Field(0, ge=0)
    checkpoint: Optional[str] = None
    timeout: int = Field(1800, ge=30, le=7200)


def _uid(user) -> int:
    try:
        return int(user["id"])
    except Exception:
        return 1


# ── ① 生成桥接包 ──
@router.post("/esg-bridge/generate")
async def bridge_generate(p: GenerateIn, db: Session = Depends(get_db),
                          user=Depends(get_current_user)):
    uid = _uid(user)
    pkg_code = f"BRG_{uuid.uuid4().hex[:12]}"
    # 先登记 RUNNING 行
    rid = db.execute(text("""
        INSERT INTO prcp_esg_bridge_package
        (package_code, scheme_id, source_csv_path, status, created_by)
        VALUES (:c, :sid, '', 'RUNNING', :u)
    """), {"c": pkg_code, "sid": p.scheme_id, "u": uid}).lastrowid
    db.commit()

    try:
        csv_path = esg_bridge.export_history_csv(
            db, source=p.source, start_date=p.start_date, end_date=p.end_date)
        gen = esg_bridge.run_cda_generate(
            csv_path, scenario_count=p.scenario_count, seed=p.seed,
            initial_date=p.initial_date)
        # 删除占位行，用 import 重新插入（带完整字段）
        db.execute(text("DELETE FROM prcp_esg_bridge_package WHERE id=:i"), {"i": rid})
        db.commit()
        pid = esg_bridge.import_market_pt(
            db, gen["pt_path"], p.scheme_id, gen["manifest"], gen["duration_ms"],
            csv_path, created_by=uid)
        db.execute(text(
            "UPDATE prcp_esg_bridge_package SET package_code=:c WHERE id=:i"),
            {"c": pkg_code, "i": pid})
        db.commit()
        row = db.execute(text(
            "SELECT package_code, market_pt_path, n_scenarios, horizon_months, "
            "n_factors, seed, y1m_mean, y30y_mean, duration_ms, status "
            "FROM prcp_esg_bridge_package WHERE id=:i"), {"i": pid}).first()
        return {"package_id": pid, "package_code": row[0], "market_pt_path": row[1],
                "n_scenarios": row[2], "horizon_months": row[3], "n_factors": row[4],
                "seed": row[5], "y1m_mean": row[6], "y30y_mean": row[7],
                "duration_ms": row[8], "status": row[9],
                "cmd": gen["cmd"]}
    except Exception as e:
        db.execute(text(
            "UPDATE prcp_esg_bridge_package SET status='FAILED', error_message=:e WHERE id=:i"),
            {"e": str(e)[:1000], "i": rid})
        db.commit()
        raise HTTPException(500, f"桥接生成失败: {e}")


# ── ② 列表 ──
@router.get("/esg-bridge/packages")
async def bridge_packages(scheme_id: Optional[int] = None, status: Optional[str] = None,
                          limit: int = 50, db: Session = Depends(get_db),
                          user=Depends(get_current_user)):
    where = ["1=1"]
    params: dict = {"lim": min(limit, 200)}
    if scheme_id is not None:
        where.append("p.scheme_id=:sid"); params["sid"] = scheme_id
    if status:
        where.append("p.status=:st"); params["st"] = status
    rows = db.execute(text(f"""
        SELECT p.id, p.package_code, p.scheme_id, p.generator, p.currency, p.units,
               p.horizon_months, p.n_scenarios, p.n_factors, p.seed,
               p.y1m_mean, p.y30y_mean, p.y1m_p10, p.y1m_p50, p.y1m_p90,
               p.file_bytes, p.status, p.duration_ms, p.error_message, p.created_at
        FROM prcp_esg_bridge_package p
        WHERE {' AND '.join(where)}
        ORDER BY p.id DESC LIMIT :lim
    """), params).fetchall()
    return {"items": [{
        "package_id": r[0], "package_code": r[1], "scheme_id": r[2], "generator": r[3],
        "currency": r[4], "units": r[5], "horizon_months": r[6], "n_scenarios": r[7],
        "n_factors": r[8], "seed": r[9], "y1m_mean": r[10],
        "y30y_mean": r[11], "y1m_p10": r[12], "y1m_p50": r[13], "y1m_p90": r[14],
        "file_bytes": r[15], "status": r[16], "duration_ms": r[17],
        "error_message": r[18],
        "created_at": r[19].isoformat() if r[19] else None,
    } for r in rows]}


# ── ③ 详情 ──
@router.get("/esg-bridge/packages/{package_id}")
async def bridge_package_detail(package_id: int, db: Session = Depends(get_db),
                                user=Depends(get_current_user)):
    r = db.execute(text("""
        SELECT id, package_code, scheme_id, source_csv_path, market_pt_path, generator,
               currency, units, horizon_months, n_scenarios, n_factors, seed, tenor_count,
               paths_shape_json, metadata_json, y1m_mean, y30y_mean, y1m_p10, y1m_p50,
               y1m_p90, file_bytes, status, error_message, duration_ms, created_at
        FROM prcp_esg_bridge_package WHERE id=:i
    """), {"i": package_id}).first()
    if not r:
        raise HTTPException(404, "桥接包不存在")
    meta = r[14]
    if isinstance(meta, str):
        try:
            meta = json.loads(meta)
        except Exception:
            meta = None
    shape = r[13]
    if isinstance(shape, str):
        try:
            shape = json.loads(shape)
        except Exception:
            shape = None
    return {
        "package_id": r[0], "package_code": r[1], "scheme_id": r[2],
        "source_csv_path": r[3], "market_pt_path": r[4], "generator": r[5],
        "currency": r[6], "units": r[7], "horizon_months": r[8], "n_scenarios": r[9],
        "n_factors": r[10], "seed": r[11], "tenor_count": r[12],
        "paths_shape": shape, "metadata": meta,
        "y1m_mean": r[15], "y30y_mean": r[16], "y1m_p10": r[17], "y1m_p50": r[18],
        "y1m_p90": r[19], "file_bytes": r[20], "status": r[21],
        "error_message": r[22], "duration_ms": r[23],
        "created_at": r[24].isoformat() if r[24] else None,
    }


# ── ④ 触发推理 ──
@router.post("/esg-bridge/packages/{package_id}/infer")
async def bridge_infer(package_id: int, p: InferIn,
                       db: Session = Depends(get_db), user=Depends(get_current_user)):
    uid = _uid(user)
    pkg = db.execute(text(
        "SELECT market_pt_path, status FROM prcp_esg_bridge_package WHERE id=:i"),
        {"i": package_id}).first()
    if not pkg:
        raise HTTPException(404, "桥接包不存在")
    if pkg[1] != "SUCCESS":
        raise HTTPException(400, f"桥接包状态为 {pkg[1]}，仅 SUCCESS 包可推理")
    pt = Path(pkg[0])
    if not pt.exists():
        raise HTTPException(400, f"market .pt 文件不存在：{pt}")

    res_code = f"BRGR_{uuid.uuid4().hex[:12]}"
    rid = db.execute(text("""
        INSERT INTO prcp_esg_bridge_result
        (result_code, package_id, run_mode, scenario_index, status, created_by)
        VALUES (:c, :pid, :mode, :si, 'RUNNING', :u)
    """), {"c": res_code, "pid": package_id, "mode": p.mode,
           "si": p.scenario_index, "u": uid}).lastrowid
    db.commit()
    try:
        ckpt = Path(p.checkpoint) if p.checkpoint else None
        out = esg_bridge.run_cda_inference(
            pt, mode=p.mode, checkpoint=ckpt, scenario_index=p.scenario_index,
            timeout=p.timeout, db=db)
        stats = esg_bridge.import_inference_output(db, rid, out["output_dir"])
        db.execute(text("""
            UPDATE prcp_esg_bridge_result SET status='SUCCESS', output_dir=:od,
                duration_ms=:d WHERE id=:i
        """), {"od": str(out["output_dir"]), "d": out["duration_ms"], "i": rid})
        db.commit()
        return {"result_id": rid, "result_code": res_code, "mode": p.mode,
                "output_dir": str(out["output_dir"]), "duration_ms": out["duration_ms"],
                **stats, "cmd": out["cmd"]}
    except Exception as e:
        db.execute(text("""
            UPDATE prcp_esg_bridge_result SET status='FAILED', error_message=:e WHERE id=:i
        """), {"e": str(e)[:1000], "i": rid})
        db.commit()
        raise HTTPException(500, f"推理失败: {e}")


# ── ⑤ 推理结果列表 ──
@router.get("/esg-bridge/results")
async def bridge_results(package_id: Optional[int] = None, limit: int = 50,
                         db: Session = Depends(get_db), user=Depends(get_current_user)):
    params: dict = {"lim": min(limit, 200)}
    where = ["1=1"]
    if package_id is not None:
        where.append("r.package_id=:pid"); params["pid"] = package_id
    rows = db.execute(text(f"""
        SELECT r.id, r.result_code, r.package_id, p.package_code, r.run_mode,
               r.scenario_index, r.horizon_months, r.output_dir, r.status,
               r.error_message, r.duration_ms, r.created_at,
               (SELECT COUNT(*) FROM prcp_esg_bridge_month m WHERE m.result_id=r.id) n_months,
               (SELECT COUNT(*) FROM prcp_esg_bridge_final f WHERE f.result_id=r.id) n_finals
        FROM prcp_esg_bridge_result r
        LEFT JOIN prcp_esg_bridge_package p ON p.id=r.package_id
        WHERE {' AND '.join(where)}
        ORDER BY r.id DESC LIMIT :lim
    """), params).fetchall()
    return {"items": [{
        "result_id": r[0], "result_code": r[1], "package_id": r[2],
        "package_code": r[3], "run_mode": r[4], "scenario_index": r[5],
        "horizon_months": r[6], "status": r[8], "error_message": r[9],
        "duration_ms": r[10], "n_month_rows": r[12], "n_final_rows": r[13],
        "created_at": r[11].isoformat() if r[11] else None,
    } for r in rows]}


# ── ⑥ 推理结果详情（月度走势 + 期末摘要）──
@router.get("/esg-bridge/results/{result_id}")
async def bridge_result_detail(result_id: int, db: Session = Depends(get_db),
                               user=Depends(get_current_user)):
    r = db.execute(text("""
        SELECT r.id, r.result_code, r.package_id, p.package_code, r.run_mode,
               r.scenario_index, r.horizon_months, r.status, r.error_message,
               r.duration_ms, r.created_at
        FROM prcp_esg_bridge_result r
        LEFT JOIN prcp_esg_bridge_package p ON p.id=r.package_id
        WHERE r.id=:i
    """), {"i": result_id}).first()
    if not r:
        raise HTTPException(404, "推理结果不存在")

    # 月度走势：按月汇总（现金 + 各账户余额 → 期末汇总走势）
    months = db.execute(text("""
        SELECT month_no,
               COUNT(*) AS n_accounts,
               SUM(COALESCE(balance,0)) AS total_balance,
               SUM(interest_m) AS total_interest
        FROM prcp_esg_bridge_month
        WHERE result_id=:i
        GROUP BY month_no ORDER BY month_no
    """), {"i": result_id}).fetchall()

    # 期末摘要（按账户）
    finals = db.execute(text("""
        SELECT account_code, balance, principal_total, interest_total
        FROM prcp_esg_bridge_final
        WHERE result_id=:i
        ORDER BY balance DESC
    """), {"i": result_id}).fetchall()

    # 月度明细（前 3 个账户的走势曲线，供前端画图）
    trend_accounts = db.execute(text("""
        SELECT DISTINCT account_code FROM prcp_esg_bridge_month
        WHERE result_id=:i ORDER BY account_code LIMIT 3
    """), {"i": result_id}).fetchall()
    trends = {}
    for (acct,) in trend_accounts:
        rows = db.execute(text("""
            SELECT month_no, balance FROM prcp_esg_bridge_month
            WHERE result_id=:i AND account_code=:a ORDER BY month_no
        """), {"i": result_id, "a": acct}).fetchall()
        trends[acct] = {"months": [x[0] for x in rows], "balances": [x[1] for x in rows]}

    return {
        "result_id": r[0], "result_code": r[1], "package_id": r[2],
        "package_code": r[3], "run_mode": r[4], "scenario_index": r[5],
        "horizon_months": r[6], "status": r[7], "error_message": r[8],
        "duration_ms": r[9], "created_at": r[10].isoformat() if r[10] else None,
        "monthly": [{
            "month": m[0], "n_accounts": m[1],
            "total_balance": float(m[2]) if m[2] is not None else None,
            "total_interest": float(m[3]) if m[3] is not None else None,
        } for m in months],        "finals": [{
            "account_code": f[0], "balance": f[1],
            "principal_total": f[2], "interest_total": f[3],
        } for f in finals],
        "account_trends": trends,
    }


# ── ⑦ PCA 因子分析 ──
@router.get("/esg-bridge/packages/{package_id}/pca")
async def bridge_package_pca(package_id: int, db: Session = Depends(get_db),
                             user=Depends(get_current_user)):
    """PCA 因子：解释方差 / 主成分载荷曲线 / 平均收益率曲线"""
    row = db.execute(text(
        "SELECT package_code FROM prcp_esg_bridge_package WHERE id=:i"),
        {"i": package_id}).first()
    if not row:
        raise HTTPException(404, "桥接包不存在")
    pca = esg_bridge.load_pca_factors(db, package_id)
    return {"package_id": package_id, "package_code": row[0], **pca}


# ── ⑧ 利率情景图形化分析 ──
@router.get("/esg-bridge/packages/{package_id}/scenarios")
async def bridge_package_scenarios(
    package_id: int,
    curve_limit: int = Query(10, ge=1, le=200, description="图形展示的曲线条数"),
    month: int = Query(0, ge=0, le=360, description="曲线族所在月份（0=初始）"),
    scenario: int = Query(0, ge=0, le=5000, description="期限结构/因子序列的情景下标"),
    quantiles: Optional[str] = Query(None, description="分位数带期限（逗号分隔的月数）"),
    db: Session = Depends(get_db),
    user=Depends(get_current_user),
):
    """利率情景图形化：曲线族（条数可控）+ 分位数带 + 期限结构 + 因子时间序列"""
    row = db.execute(text(
        "SELECT market_pt_path, status FROM prcp_esg_bridge_package WHERE id=:i"),
        {"i": package_id}).first()
    if not row:
        raise HTTPException(404, "桥接包不存在")
    if row[1] != "SUCCESS":
        raise HTTPException(400, f"桥接包状态为 {row[1]}，仅 SUCCESS 包可分析")
    pt = Path(row[0])
    if not pt.exists():
        raise HTTPException(400, f"market .pt 文件不存在：{pt}")

    qt = None
    if quantiles:
        try:
            qt = [int(x) for x in quantiles.split(",") if x.strip()]
        except ValueError:
            raise HTTPException(400, "quantiles 必须是逗号分隔的整数（月）")
    try:
        # market.pt 解析是 CPU 密集（torch.load + numpy 换算，首次约 10~20 秒），
        # 放到线程池执行，避免阻塞事件循环（uvicorn 单 worker 会连带卡住其他请求）
        return await asyncio.to_thread(
            esg_bridge.analyze_scenarios,
            pt, curve_limit=curve_limit, month=month, scenario=scenario,
            quantile_tenors=qt)
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(500, f"情景分析失败: {exc}")


# ── ⑨ 账户册 T0 视图（数据源 prcp_data_basic，全部从库取）──
@router.get("/esg/accounts/t0")
async def esg_t0_accounts(limit: int = Query(100, ge=1, le=500),
                          db: Session = Depends(get_db),
                          user=Depends(get_current_user)):
    """T0 账户册摘要列表（含 T0 与主数据双口径 + 溯源指纹）"""
    from app.services import esg_t0_view
    return esg_t0_view.list_t0_accounts(db, limit)


@router.get("/esg/accounts/t0/{node_code}")
async def esg_t0_account_detail(node_code: str, db: Session = Depends(get_db),
                                user=Depends(get_current_user)):
    """单个账户的 66 期限桶明细（原始本金 / 剩余本金 / 原始利率）"""
    from app.services import esg_t0_view
    try:
        return esg_t0_view.get_t0_account_detail(db, node_code)
    except ValueError as e:
        raise HTTPException(404, str(e))
