"""OSS 预签名；无 OSS 配置时走本地上传兜底。"""

from __future__ import annotations

import os
from datetime import timedelta
from pathlib import Path

from dotenv import load_dotenv
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import Response

from app.config import settings
from app.security import get_current_user

load_dotenv()
router = APIRouter(tags=["申请上传签名url"])

CONTENT_TYPE_MAP = {
    "jpg": "image/jpeg",
    "jpeg": "image/jpeg",
    "png": "image/png",
    "gif": "image/gif",
    "webp": "image/webp",
    "bmp": "image/bmp",
}


def _guess_content_type(filename: str) -> str:
    ext = filename.split(".")[-1].lower() if "." in filename else "jpg"
    return CONTENT_TYPE_MAP.get(ext, "application/octet-stream")


def _oss_presign(filename: str, content_type: str) -> dict:
    import alibabacloud_oss_v2 as oss

    # SDK 读取环境变量 OSS_ACCESS_KEY_ID / OSS_ACCESS_KEY_SECRET
    os.environ.setdefault("OSS_ACCESS_KEY_ID", settings.oss_access_key_id)
    os.environ.setdefault("OSS_ACCESS_KEY_SECRET", settings.oss_access_key_secret)

    credentials_provider = oss.credentials.EnvironmentVariableCredentialsProvider()
    cfg = oss.config.load_default()
    cfg.credentials_provider = credentials_provider
    cfg.region = settings.oss_region
    client = oss.Client(cfg)

    pre_result = client.presign(
        oss.PutObjectRequest(
            bucket=settings.oss_bucket,
            key=filename,
            content_type=content_type,
        ),
        expires=timedelta(seconds=3600),
    )
    return {
        "uploadUrl": pre_result.url.strip('"'),
        "contentType": content_type,
        "accessUrl": f"https://{settings.oss_bucket}.{settings.oss_endpoint}/{filename}",
    }


@router.get("/oss/presign")
def oss_presign(filename: str, user=Depends(get_current_user)):
    if not filename or ".." in filename:
        raise HTTPException(status_code=400, detail="非法文件名")
    content_type = _guess_content_type(filename)

    if settings.oss_enabled:
        return _oss_presign(filename, content_type)

    # 本地兜底：前端 PUT 到本接口，再通过 /uploads 访问
    base = settings.backend_public_base.rstrip("/")
    safe_name = filename.lstrip("/")
    return {
        "uploadUrl": f"{base}/api/v1/oss/local-upload/{safe_name}",
        "contentType": content_type,
        "accessUrl": f"{base}/uploads/{safe_name}",
    }


@router.put("/oss/local-upload/{filename:path}")
async def local_upload(filename: str, request: Request):
    """开发环境本地上传（无 OSS 时使用）。不校验 JWT，与真实 OSS PUT 行为一致。"""
    if not filename or ".." in filename:
        raise HTTPException(status_code=400, detail="非法文件名")
    body = await request.body()
    if not body:
        raise HTTPException(status_code=400, detail="空文件")
    if len(body) > 10 * 1024 * 1024:
        raise HTTPException(status_code=413, detail="图片请小于 10MB")

    target = Path(settings.uploads_dir) / filename
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(body)
    return Response(status_code=200)
