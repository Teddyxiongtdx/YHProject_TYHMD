# v1/migrate.py
import time
import datetime
from .db import SessionLocal, Blacklist, Token

MIGRATION_FLAG = "__v1_migration_done__"
TOKEN_KEY = "token"


def _ts(v):
    """旧库 created_at 可能是 datetime / str / None，统一转 float 时间戳"""
    if v is None:
        return time.time()
    if isinstance(v, (int, float)):
        return float(v)
    if isinstance(v, datetime.datetime):
        return v.timestamp()
    try:
        return datetime.datetime.fromisoformat(str(v)).timestamp()
    except Exception:
        return time.time()


def migrate_from_v1(sdk, logger):
    """把旧 SQLite 数据搬到 sdk.storage。只跑一次。"""
    if sdk.storage.get(MIGRATION_FLAG):
        logger.info("旧数据已迁移，跳过")
        return

    db = SessionLocal()
    try:
        # ---- 1. 黑名单：旧表无 category，统一 default ----
        rows = db.query(Blacklist).all()
        ok, skip = 0, 0
        for row in rows:
            uid = str(row.userid)
            cate = "default"
            key = f"{uid}.{cate}"
            if sdk.storage.get(key):     # 已存在新数据，不覆盖
                skip += 1
                continue
            sdk.storage.set(key, {
                "user_id": uid,
                "user_name": row.username or "",
                "category": cate,
                "reason": row.reason or "",
                "operator": str(row.operator or ""),
                "created_at": _ts(row.created_at),
            })
            ok += 1

        # ---- 2. Token：整表塞到一个字典里 ----
        tokens = {
            t.token: str(t.botid)
            for t in db.query(Token).all()
            if t.token
        }
        sdk.storage.set(TOKEN_KEY, tokens)

        logger.info(f"迁移完成：黑名单 {ok} 条（跳过 {skip}），Token {len(tokens)} 个")
    finally:
        db.close()

    sdk.storage.set(MIGRATION_FLAG, True)