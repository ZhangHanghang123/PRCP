"""PRCP 运营成本补录 API

用途：按月补录运营成本值与运营成本比例。

字段：方案 + 月份 + 运营成本值 + 运营成本比例 + 备注
ID 规则：{scheme_code}_{YYYYMM}（月份紧凑格式）

与引擎的关系：
    citideepalm 的 `prcp_alm.transitions.operating_cost()` 当前仅接受
    `{"monthly_total": <固定值>}`（严格校验键集合，month 参数只做非负校验），
    即引擎目前是「固定月额」口径。本表按月存储，属于更细的口径；
    若要引擎直接消费，需扩展引擎接口支持按月序列（见页面说明）。

端点：
- GET    /operating-cost/          列表（带筛选 + 汇总统计）
- GET    /operating-cost/options   下拉选项（账户册方案 + 已录入月份）
- POST   /operating-cost/          新增
- PUT    /operating-cost/{pid}     更新
- DELETE /operating-cost/{pid}     软删
"""
from datetime import date, datetime
from typing import Optional, Dict, Any

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.database import get_db
from app.auth import get_current_user

router = APIRouter(prefix="/operating-cost", tags=["运营成本补录"])

GLOBAL_SCHEME = "GLOBAL"


# ---------- Schemas ----------
class OperatingCostIn(BaseModel):
    scheme_id: Optional[int] = None
    scheme_code: str = GLOBAL_SCHEME
    period_month: str                       # YYYY-MM（月份）
    operating_cost: float = 0               # 运营成本值（元/月）
    operating_cost_ratio: Optional[float] = None   # 运营成本比例（小数）
    remark: Optional[str] = None
    status: str = "ACTIVE"


class OperatingCostUpdate(BaseModel):
    operating_cost: Optional[float] = None
    operating_cost_ratio: Optional[float] = None
    remark: Optional[str] = None
    status: Optional[str] = None


def _norm_month(v) -> str:
    """归一化月份为该月 1 号的完整日期 YYYY-MM-01

    接受 YYYY-MM / YYYY-MM-DD / YYYYMM。
    注意：MySQL 的 STR_TO_DATE 不能用 '%Y-%m-01' 这种把日写进格式串的写法
    （会把 01 当成日号解析成非法日期 2026-01-00），必须显式拼 '-01' 后
    按 '%Y-%m-%d' 解析。
    """
    s = str(v).strip()
    if not s:
        raise HTTPException(status_code=400, detail="月份不能为空")
    if len(s) == 6 and s.isdigit():          # YYYYMM
        s = f"{s[:4]}-{s[4:]}"
    if len(s) >= 7 and s[4] == "-":           # YYYY-MM-DD → YYYY-MM
        s = s[:7]
    try:
        datetime.strptime(s, "%Y-%m")
    except ValueError:
        raise HTTPException(status_code=400, detail=f"月份格式非法：{v}（应为 YYYY-MM）")
    return f"{s}-01"


def _as_iso(v) -> Optional[str]:
    """日期列可能返回 date / datetime / str，统一转 ISO 字符串"""
    if v is None:
        return None
    if hasattr(v, "isoformat"):
        return v.isoformat()
    return str(v)


def _build_id(scheme_code: str, period_month: str) -> str:
    """ID 生成：{scheme_code}_{YYYYMM}

    period_month 为归一化后的完整日期 YYYY-MM-01，
    取前 6 位数字（YYYYMM）作月份段，与存量数据 ID 规则保持一致。
    """
    return f"{scheme_code}_{period_month.replace('-', '')[:6]}"


# ---------- 列表 ----------
@router.get("")
async def list_operating_costs(
    scheme_code: Optional[str] = None,
    start_month: Optional[str] = None,
    end_month: Optional[str] = None,
    keyword: Optional[str] = None,
    db: Session = Depends(get_db),
    user=Depends(get_current_user),
):
    """列表查询（默认排除已软删）+ 汇总统计"""
    where = ["oc.is_deleted=0"]
    params: Dict[str, Any] = {}
    if scheme_code:
        where.append("oc.scheme_code=:scheme_code")
        params["scheme_code"] = scheme_code
    if start_month:
        where.append("oc.period_month >= STR_TO_DATE(:sm, '%Y-%m-%d')")
        params["sm"] = _norm_month(start_month)
    if end_month:
        where.append("oc.period_month <= STR_TO_DATE(:em, '%Y-%m-%d')")
        params["em"] = _norm_month(end_month)
    if keyword:
        where.append("(oc.scheme_code LIKE :kw OR oc.remark LIKE :kw)")
        params["kw"] = f"%{keyword}%"

    rows = db.execute(
        text(f"""
            SELECT oc.id, oc.scheme_id, oc.scheme_code, oc.period_month,
                   oc.operating_cost, oc.operating_cost_ratio, oc.remark, oc.status,
                   oc.created_at, oc.updated_at,
                   s.scheme_name
            FROM prcp_operating_cost oc
            LEFT JOIN prcp_coa_scheme s ON s.id = oc.scheme_id
            WHERE {' AND '.join(where)}
            ORDER BY oc.period_month DESC, oc.scheme_code
            LIMIT 5000
        """),
        params,
    ).fetchall()

    items = [
        {
            "id": r[0],
            "scheme_id": r[1], "scheme_code": r[2],
            "period_month": _as_iso(r[3]),
            "operating_cost": float(r[4] or 0),
            "operating_cost_ratio": (float(r[5]) if r[5] is not None else None),
            "remark": r[6], "status": r[7],
            "created_at": r[8].isoformat() if r[8] else None,
            "updated_at": r[9].isoformat() if r[9] else None,
            "scheme_name": r[10],
        }
        for r in rows
    ]

    # 汇总统计（按当前筛选结果）
    n = len(items)
    total = sum(i["operating_cost"] for i in items)
    ratios = [i["operating_cost_ratio"] for i in items if i["operating_cost_ratio"] is not None]
    months = {i["period_month"] for i in items if i["period_month"]}

    return {
        "items": items,
        "summary": {
            "count": n,
            "total_operating_cost": total,
            "avg_operating_cost": (total / n) if n else 0.0,
            "avg_ratio": (sum(ratios) / len(ratios)) if ratios else None,
            "month_count": len(months),
            "min_month": min(months) if months else None,
            "max_month": max(months) if months else None,
        },
    }


@router.get("/options")
async def list_options(db: Session = Depends(get_db), user=Depends(get_current_user)):
    """下拉选项：账户册方案（+ GLOBAL）+ 已录入月份"""
    schemes = db.execute(text("""
        SELECT id, scheme_code, scheme_name, status
        FROM prcp_coa_scheme
        WHERE is_deleted=0 AND status='ACTIVE'
        ORDER BY scheme_code
    """)).fetchall()
    months = db.execute(text("""
        SELECT DISTINCT period_month
        FROM prcp_operating_cost
        WHERE is_deleted=0
        ORDER BY period_month DESC
        LIMIT 120
    """)).fetchall()
    return {
        "schemes": [
            {"id": None, "scheme_code": GLOBAL_SCHEME,
             "scheme_name": "全行通用（GLOBAL）", "status": "ACTIVE"}
        ] + [
            {"id": r[0], "scheme_code": r[1], "scheme_name": r[2], "status": r[3]}
            for r in schemes
        ],
        "months": [_as_iso(r[0]) for r in months if r[0]],
    }


# ---------- 新增 / 更新 / 软删 ----------
@router.post("")
async def create_operating_cost(payload: OperatingCostIn,
                                db: Session = Depends(get_db),
                                user=Depends(get_current_user)):
    """新增：主键冲突返回 400"""
    pm = _norm_month(payload.period_month)
    scheme_code = (payload.scheme_code or GLOBAL_SCHEME).strip() or GLOBAL_SCHEME
    new_id = _build_id(scheme_code, pm)
    uid = user["id"]

    if payload.operating_cost < 0:
        raise HTTPException(status_code=400, detail="运营成本值不能为负")
    if payload.operating_cost_ratio is not None and payload.operating_cost_ratio < 0:
        raise HTTPException(status_code=400, detail="运营成本比例不能为负")

    try:
        db.execute(text("""
            INSERT INTO prcp_operating_cost
              (id, scheme_id, scheme_code, period_month,
               operating_cost, operating_cost_ratio, remark, status,
               created_by, updated_by)
            VALUES
              (:id, :sid, :sc, STR_TO_DATE(:pm, '%Y-%m-%d'),
               :cost, :ratio, :remark, :status, :uid, :uid)
        """), {
            "id": new_id, "sid": payload.scheme_id, "sc": scheme_code,
            "pm": pm,
            "cost": payload.operating_cost, "ratio": payload.operating_cost_ratio,
            "remark": payload.remark, "status": payload.status, "uid": uid,
        })
        db.commit()
    except Exception as e:
        db.rollback()
        msg = str(e)
        if "1062" in msg or "Duplicate" in msg:
            if "uk_scheme_month_id" in msg:
                raise HTTPException(status_code=400,
                                    detail=f"该方案该月份已存在：{scheme_code} / {pm[:7]}")
            raise HTTPException(status_code=400,
                                detail=f"该方案该月份已录入并被删除，请改用编辑或换月份："
                                       f"{scheme_code} / {pm[:7]}")
        raise HTTPException(status_code=400, detail=f"新增失败：{msg}")

    return {"ok": True, "id": new_id}


@router.put("/{pid}")
async def update_operating_cost(pid: str, payload: OperatingCostUpdate,
                                db: Session = Depends(get_db),
                                user=Depends(get_current_user)):
    """更新（成本值/比例/备注/状态）"""
    set_clauses = []
    params: Dict[str, Any] = {"id": pid}

    field_map = {
        "operating_cost": ("operating_cost", float),
        "operating_cost_ratio": ("operating_cost_ratio",
                                 lambda v: float(v) if v is not None else None),
        "remark": ("remark", lambda v: v),
        "status": ("status", lambda v: v),
    }
    for k, (col, conv) in field_map.items():
        v = getattr(payload, k)
        if v is not None:
            if k == "operating_cost" and float(v) < 0:
                raise HTTPException(status_code=400, detail="运营成本值不能为负")
            if k == "operating_cost_ratio" and float(v) < 0:
                raise HTTPException(status_code=400, detail="运营成本比例不能为负")
            set_clauses.append(f"{col}=:{k}")
            params[k] = conv(v)

    if not set_clauses:
        return {"ok": True, "id": pid, "updated": 0}

    set_clauses.append("updated_by=:uid")
    params["uid"] = user["id"]

    sql = (f"UPDATE prcp_operating_cost SET {', '.join(set_clauses)} "
           f"WHERE id=:id AND is_deleted=0")
    res = db.execute(text(sql), params)
    db.commit()
    if res.rowcount == 0:
        raise HTTPException(status_code=404, detail="记录不存在")
    return {"ok": True, "id": pid, "updated": res.rowcount}


@router.delete("/{pid}")
async def delete_operating_cost(pid: str, db: Session = Depends(get_db),
                                user=Depends(get_current_user)):
    """软删

    软删时把 id 改写为 {原id}#DEL{微秒时间戳}{3位随机}：
      · 主键 id = {scheme_code}_{YYYYMM} 保持可重录（删后能再录同月）
      · 原记录以新 id 留存，可追溯「何时被谁删掉」
      · 时间戳取微秒并附 3 位随机数，避免同一秒内重复删除产生同 id
      · 时间戳取微秒并附 3 位随机数，避免同一秒内重复删除产生同 id
    配合唯一键 uk_scheme_month_id(scheme_code, period_month, is_deleted, id)，
    同一月份可存在多条历史软删记录。
    """
    try:
        res = db.execute(text("""
            UPDATE prcp_operating_cost
            SET id = CONCAT(id, '#DEL',
                            DATE_FORMAT(NOW(6), '%Y%m%d%H%i%s%f'),
                            LPAD(FLOOR(RAND() * 1000), 3, '0')),
                is_deleted=1, updated_by=:uid
            WHERE id=:id AND is_deleted=0
        """), {"id": pid, "uid": user["id"]})
        db.commit()
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=400, detail=f"删除失败：{str(e)[:200]}")
    if res.rowcount == 0:
        raise HTTPException(status_code=404, detail="记录不存在")
    return {"ok": True, "id": pid}
