from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field

from core.auth import get_current_user
from core.db import DB
from core.wechat_publish_account_service import (
    create_publish_account,
    delete_publish_account,
    get_publish_account,
    list_publish_accounts,
    serialize_publish_account,
    set_default_publish_account,
    update_publish_account,
    verify_wechat_publish_account,
)
from .base import success_response


router = APIRouter(prefix="/wechat/accounts", tags=["公众号发布账号"])


class WechatPublishAccountRequest(BaseModel):
    name: str = Field(default="", max_length=255)
    account_name: str = Field(default="", max_length=255)
    app_id: str = Field(default="", max_length=128)
    app_secret: str = Field(default="", max_length=256)
    enabled: bool = True
    is_enabled: bool = True
    status: int = 1
    is_default: bool = False
    clear_app_secret: bool = False
    remark: str = Field(default="", max_length=500)


def _owner(current_user: dict) -> str:
    return str(current_user.get("username") or "").strip()


def _raise_bad_request(message: str):
    raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=message)


def _payload_name(payload: WechatPublishAccountRequest) -> str:
    return str(payload.name or payload.account_name or "").strip()


def _payload_enabled(payload: WechatPublishAccountRequest) -> bool:
    if payload.status in (0, 1):
        return bool(payload.status)
    return bool(payload.enabled and payload.is_enabled)


@router.get("", summary="获取当前用户公众号发布账号列表")
async def get_accounts(current_user=Depends(get_current_user)):
    session = DB.get_session()
    try:
        rows = list_publish_accounts(session, _owner(current_user))
        return success_response([serialize_publish_account(item) for item in rows])
    finally:
        session.close()


@router.post("", summary="新增公众号发布账号")
async def add_account(payload: WechatPublishAccountRequest, current_user=Depends(get_current_user)):
    session = DB.get_session()
    try:
        item = create_publish_account(
            session=session,
            owner_id=_owner(current_user),
            name=_payload_name(payload),
            app_id=payload.app_id,
            app_secret=payload.app_secret,
            enabled=_payload_enabled(payload),
            is_default=payload.is_default,
        )
        return success_response(serialize_publish_account(item), message="新增成功")
    except ValueError as e:
        session.rollback()
        _raise_bad_request(str(e))
    finally:
        session.close()


@router.put("/{account_id}", summary="更新公众号发布账号")
async def edit_account(account_id: str, payload: WechatPublishAccountRequest, current_user=Depends(get_current_user)):
    session = DB.get_session()
    try:
        data = (
            payload.model_dump(exclude_unset=True)
            if hasattr(payload, "model_dump")
            else payload.dict(exclude_unset=True)
        )
        if "account_name" in data and "name" not in data:
            data["name"] = data.get("account_name")
        if "status" in data and "enabled" not in data:
            data["enabled"] = bool(data.get("status"))
        if "is_enabled" in data and "enabled" not in data:
            data["enabled"] = bool(data.get("is_enabled"))
        item = update_publish_account(
            session=session,
            owner_id=_owner(current_user),
            account_id=account_id,
            data=data,
        )
        return success_response(serialize_publish_account(item), message="更新成功")
    except LookupError as e:
        session.rollback()
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))
    except ValueError as e:
        session.rollback()
        _raise_bad_request(str(e))
    finally:
        session.close()


@router.delete("/{account_id}", summary="删除公众号发布账号")
async def remove_account(account_id: str, current_user=Depends(get_current_user)):
    session = DB.get_session()
    try:
        deleted = delete_publish_account(session, _owner(current_user), account_id)
        if not deleted:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="公众号发布账号不存在")
        return success_response({"id": account_id, "deleted": True}, message="删除成功")
    finally:
        session.close()


@router.post("/{account_id}/default", summary="设为默认公众号发布账号")
async def make_default(account_id: str, current_user=Depends(get_current_user)):
    session = DB.get_session()
    try:
        item = set_default_publish_account(session, _owner(current_user), account_id)
        return success_response(serialize_publish_account(item), message="已设为默认")
    except LookupError as e:
        session.rollback()
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))
    except ValueError as e:
        session.rollback()
        _raise_bad_request(str(e))
    finally:
        session.close()


@router.post("/{account_id}/verify", summary="校验公众号发布账号")
async def verify_account(account_id: str, current_user=Depends(get_current_user)):
    session = DB.get_session()
    try:
        item = get_publish_account(session, _owner(current_user), account_id)
        if not item:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="公众号发布账号不存在")
        ok, message = verify_wechat_publish_account(item.app_id, item.app_secret)
        return success_response({"ok": ok, "message": message}, message=message)
    finally:
        session.close()
