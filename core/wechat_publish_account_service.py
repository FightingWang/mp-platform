import uuid
from dataclasses import dataclass
from datetime import datetime
from typing import Dict, Optional, Tuple

from core.models.user import User
from core.models.wechat_publish_account import WechatPublishAccount


class WechatPublishAccountError(ValueError):
    pass


@dataclass
class WechatPublishCredential:
    app_id: str = ""
    app_secret: str = ""
    source: str = "missing"
    account_id: str = ""
    account_name: str = ""
    message: str = ""

    def ok(self) -> bool:
        return bool(self.app_id and self.app_secret)

    def meta(self) -> Dict[str, object]:
        return {
            "wechat_credential_source": self.source,
            "wechat_account_id": self.account_id,
            "wechat_account_name": self.account_name,
        }

    def as_tuple(self) -> Tuple[str, str, str]:
        return self.app_id, self.app_secret, self.source


def _clean(value: object, limit: int = 0) -> str:
    text = str(value or "").strip()
    return text[:limit] if limit and len(text) > limit else text


def _bool_int(value: object) -> int:
    return 1 if bool(value) else 0


def _require_owner(owner_id: str) -> str:
    owner = _clean(owner_id, 50)
    if not owner:
        raise WechatPublishAccountError("owner_id 不能为空")
    return owner


def _mask_secret(secret: str) -> str:
    text = str(secret or "")
    if not text:
        return ""
    if len(text) <= 8:
        return "*" * len(text)
    return f"{text[:4]}****{text[-4:]}"


def serialize_wechat_publish_account(item: Optional[WechatPublishAccount], mask_secret: bool = True) -> Dict:
    if not item:
        return {}
    secret = str(getattr(item, "app_secret", "") or "")
    return {
        "id": str(getattr(item, "id", "") or ""),
        "owner_id": str(getattr(item, "owner_id", "") or ""),
        "name": str(getattr(item, "name", "") or ""),
        "app_id": str(getattr(item, "app_id", "") or ""),
        "app_secret": _mask_secret(secret) if mask_secret else secret,
        "app_secret_set": bool(secret.strip()),
        "is_default": bool(int(getattr(item, "is_default", 0) or 0)),
        "is_enabled": bool(int(getattr(item, "is_enabled", 0) or 0)),
        "enabled": bool(int(getattr(item, "is_enabled", 0) or 0)),
        "created_at": item.created_at.isoformat() if getattr(item, "created_at", None) else None,
        "updated_at": item.updated_at.isoformat() if getattr(item, "updated_at", None) else None,
    }


def list_wechat_publish_accounts(session, owner_id: str, include_disabled: bool = True):
    owner = _require_owner(owner_id)
    query = session.query(WechatPublishAccount).filter(WechatPublishAccount.owner_id == owner)
    if not include_disabled:
        query = query.filter(WechatPublishAccount.is_enabled == 1)
    return (
        query.order_by(
            WechatPublishAccount.is_default.desc(),
            WechatPublishAccount.created_at.asc(),
        )
        .all()
    )


def get_wechat_publish_account(
    session,
    owner_id: str,
    account_id: str,
    include_disabled: bool = True,
) -> Optional[WechatPublishAccount]:
    owner = _require_owner(owner_id)
    aid = _clean(account_id, 255)
    if not aid:
        return None
    query = session.query(WechatPublishAccount).filter(
        WechatPublishAccount.id == aid,
        WechatPublishAccount.owner_id == owner,
    )
    if not include_disabled:
        query = query.filter(WechatPublishAccount.is_enabled == 1)
    return query.first()


def _clear_default(session, owner_id: str, except_id: str = "") -> None:
    owner = _require_owner(owner_id)
    query = session.query(WechatPublishAccount).filter(WechatPublishAccount.owner_id == owner)
    if except_id:
        query = query.filter(WechatPublishAccount.id != except_id)
    query.update({WechatPublishAccount.is_default: 0}, synchronize_session=False)


def _has_accounts(session, owner_id: str) -> bool:
    owner = _require_owner(owner_id)
    return bool(
        session.query(WechatPublishAccount.id)
        .filter(WechatPublishAccount.owner_id == owner)
        .first()
    )


def _ensure_unique_app_id(session, owner_id: str, app_id: str, except_id: str = "") -> None:
    owner = _require_owner(owner_id)
    app = _clean(app_id, 128)
    if not app:
        raise WechatPublishAccountError("AppID 不能为空")
    query = session.query(WechatPublishAccount).filter(
        WechatPublishAccount.owner_id == owner,
        WechatPublishAccount.app_id == app,
    )
    if except_id:
        query = query.filter(WechatPublishAccount.id != except_id)
    if query.first():
        raise WechatPublishAccountError("同一用户下 AppID 已存在")


def create_wechat_publish_account(
    session,
    owner_id: str,
    name: str,
    app_id: str,
    app_secret: str,
    is_default: bool = False,
    is_enabled: bool = True,
) -> WechatPublishAccount:
    owner = _require_owner(owner_id)
    app = _clean(app_id, 128)
    secret = _clean(app_secret, 256)
    if not app:
        raise WechatPublishAccountError("AppID 不能为空")
    if not secret:
        raise WechatPublishAccountError("AppSecret 不能为空")
    _ensure_unique_app_id(session, owner, app)

    now = datetime.now()
    should_default = bool(is_default) or not _has_accounts(session, owner)
    if should_default and not is_enabled:
        raise WechatPublishAccountError("默认发布账号不能禁用")
    item = WechatPublishAccount(
        id=str(uuid.uuid4()),
        owner_id=owner,
        name=_clean(name, 100) or app,
        app_id=app,
        app_secret=secret,
        is_default=_bool_int(should_default),
        is_enabled=_bool_int(is_enabled),
        created_at=now,
        updated_at=now,
    )
    if should_default:
        _clear_default(session, owner)
    session.add(item)
    session.commit()
    session.refresh(item)
    return item


def update_wechat_publish_account(
    session,
    owner_id: str,
    account_id: str,
    name: Optional[str] = None,
    app_id: Optional[str] = None,
    app_secret: Optional[str] = None,
    is_default: Optional[bool] = None,
    is_enabled: Optional[bool] = None,
    clear_app_secret: bool = False,
) -> WechatPublishAccount:
    owner = _require_owner(owner_id)
    item = get_wechat_publish_account(session, owner, account_id, include_disabled=True)
    if not item:
        raise WechatPublishAccountError("发布账号不存在或无权访问")

    if app_id is not None:
        app = _clean(app_id, 128)
        _ensure_unique_app_id(session, owner, app, except_id=item.id)
        item.app_id = app
    if name is not None:
        item.name = _clean(name, 100) or item.app_id
    if app_secret is not None:
        secret = _clean(app_secret, 256)
        if secret:
            item.app_secret = secret
        elif clear_app_secret:
            item.app_secret = ""
    if is_enabled is not None:
        if bool(is_default if is_default is not None else item.is_default) and not bool(is_enabled):
            raise WechatPublishAccountError("默认发布账号不能禁用")
        item.is_enabled = _bool_int(is_enabled)
    if is_default is not None:
        if bool(is_default) and not bool(int(item.is_enabled or 0)):
            raise WechatPublishAccountError("默认发布账号不能禁用")
        item.is_default = _bool_int(is_default)
        if bool(is_default):
            _clear_default(session, owner, except_id=item.id)
    item.updated_at = datetime.now()
    session.commit()
    session.refresh(item)
    return item


def set_default_wechat_publish_account(session, owner_id: str, account_id: str) -> WechatPublishAccount:
    return update_wechat_publish_account(
        session=session,
        owner_id=owner_id,
        account_id=account_id,
        is_default=True,
    )


def delete_wechat_publish_account(session, owner_id: str, account_id: str) -> bool:
    owner = _require_owner(owner_id)
    item = get_wechat_publish_account(session, owner, account_id, include_disabled=True)
    if not item:
        raise WechatPublishAccountError("发布账号不存在或无权访问")
    was_default = bool(int(item.is_default or 0))
    session.delete(item)
    session.commit()
    if was_default:
        next_item = (
            session.query(WechatPublishAccount)
            .filter(
                WechatPublishAccount.owner_id == owner,
                WechatPublishAccount.is_enabled == 1,
            )
            .order_by(WechatPublishAccount.created_at.asc())
            .first()
        )
        if next_item:
            next_item.is_default = 1
            next_item.updated_at = datetime.now()
            session.commit()
    return True


def get_default_wechat_publish_account(session, owner_id: str) -> Optional[WechatPublishAccount]:
    owner = _require_owner(owner_id)
    return (
        session.query(WechatPublishAccount)
        .filter(
            WechatPublishAccount.owner_id == owner,
            WechatPublishAccount.is_enabled == 1,
            WechatPublishAccount.is_default == 1,
        )
        .order_by(WechatPublishAccount.created_at.asc())
        .first()
    )


def _legacy_credentials(user: Optional[User]) -> Dict[str, str]:
    if not user:
        return {"app_id": "", "app_secret": ""}
    return {
        "app_id": _clean(getattr(user, "wechat_app_id", ""), 128),
        "app_secret": _clean(getattr(user, "wechat_app_secret", ""), 256),
    }


def resolve_wechat_publish_credentials(
    session,
    owner_id: str,
    user: Optional[User] = None,
    account_id: str = "",
    app_id: str = "",
    app_secret: str = "",
    fallback_user: Optional[User] = None,
    allow_legacy_profile: bool = True,
    raise_on_invalid_account: bool = False,
) -> WechatPublishCredential:
    owner = _require_owner(owner_id)
    req_app_id = _clean(app_id, 128)
    req_app_secret = _clean(app_secret, 256)
    if req_app_id and req_app_secret:
        return WechatPublishCredential(
            app_id=req_app_id,
            app_secret=req_app_secret,
            source="request",
        )
    if req_app_id or req_app_secret:
        return WechatPublishCredential(source="partial_request", message="AppID 与 AppSecret 需要同时填写")

    aid = _clean(account_id, 255)
    if aid:
        account = get_wechat_publish_account(session, owner, aid, include_disabled=True)
        if not account:
            message = "发布账号不存在或无权访问"
            if raise_on_invalid_account:
                raise WechatPublishAccountError(message)
            return WechatPublishCredential(source="account_missing", account_id=aid, message=message)
        if int(account.is_enabled or 0) != 1:
            message = "发布账号已禁用"
            if raise_on_invalid_account:
                raise WechatPublishAccountError(message)
            return WechatPublishCredential(
                source="account_disabled",
                account_id=str(account.id or ""),
                account_name=str(account.name or ""),
                message=message,
            )
        resolved_app_id = _clean(account.app_id, 128)
        resolved_app_secret = _clean(account.app_secret, 256)
        if not resolved_app_id or not resolved_app_secret:
            message = "发布账号 AppID/AppSecret 不完整"
            if raise_on_invalid_account:
                raise WechatPublishAccountError(message)
            return WechatPublishCredential(
                source="account_incomplete",
                account_id=str(account.id or ""),
                account_name=str(account.name or ""),
                message=message,
            )
        return WechatPublishCredential(
            app_id=resolved_app_id,
            app_secret=resolved_app_secret,
            source="account",
            account_id=str(account.id or ""),
            account_name=str(account.name or ""),
        )

    account = get_default_wechat_publish_account(session, owner)
    if account:
        resolved_app_id = _clean(account.app_id, 128)
        resolved_app_secret = _clean(account.app_secret, 256)
        if resolved_app_id and resolved_app_secret:
            return WechatPublishCredential(
                app_id=resolved_app_id,
                app_secret=resolved_app_secret,
                source="account_default",
                account_id=str(account.id or ""),
                account_name=str(account.name or ""),
            )

    if allow_legacy_profile:
        legacy = _legacy_credentials(fallback_user or user)
        if legacy["app_id"] and legacy["app_secret"]:
            return WechatPublishCredential(
                app_id=legacy["app_id"],
                app_secret=legacy["app_secret"],
                source="profile",
            )

    return WechatPublishCredential(source="missing", message="请先在公众号管理中添加发布账号后再同步")


def list_publish_accounts(session, owner_id: str, include_disabled: bool = True):
    return list_wechat_publish_accounts(session, owner_id, include_disabled=include_disabled)


def get_publish_account(session, owner_id: str, account_id: str):
    return get_wechat_publish_account(session, owner_id, account_id, include_disabled=True)


def serialize_publish_account(item: Optional[WechatPublishAccount], mask_secret: bool = True) -> Dict:
    return serialize_wechat_publish_account(item, mask_secret=mask_secret)


def create_publish_account(
    session,
    owner_id: str,
    name: str,
    app_id: str,
    app_secret: str,
    enabled: bool = True,
    is_default: bool = False,
) -> WechatPublishAccount:
    return create_wechat_publish_account(
        session=session,
        owner_id=owner_id,
        name=name,
        app_id=app_id,
        app_secret=app_secret,
        is_default=is_default,
        is_enabled=enabled,
    )


def update_publish_account(session, owner_id: str, account_id: str, data: Dict) -> WechatPublishAccount:
    try:
        return update_wechat_publish_account(
            session=session,
            owner_id=owner_id,
            account_id=account_id,
            name=data.get("name") if "name" in data else None,
            app_id=data.get("app_id") if "app_id" in data else None,
            app_secret=data.get("app_secret") if "app_secret" in data else None,
            is_default=data.get("is_default") if "is_default" in data else None,
            is_enabled=data.get("enabled") if "enabled" in data else None,
            clear_app_secret=bool(data.get("clear_app_secret")),
        )
    except WechatPublishAccountError as e:
        raise ValueError(str(e))


def set_default_publish_account(session, owner_id: str, account_id: str) -> WechatPublishAccount:
    try:
        return set_default_wechat_publish_account(session, owner_id, account_id)
    except WechatPublishAccountError as e:
        raise ValueError(str(e))


def delete_publish_account(session, owner_id: str, account_id: str) -> bool:
    try:
        return delete_wechat_publish_account(session, owner_id, account_id)
    except WechatPublishAccountError:
        return False


def verify_wechat_publish_account(app_id: str, app_secret: str) -> Tuple[bool, str]:
    if not _clean(app_id, 128) or not _clean(app_secret, 256):
        return False, "AppID 与 AppSecret 不能为空"
    try:
        from core.ai_service import _get_wechat_openapi_access_token

        token, err = _get_wechat_openapi_access_token(_clean(app_id, 128), _clean(app_secret, 256))
        if token:
            return True, "公众号接口校验通过"
        return False, err or "公众号接口校验失败"
    except Exception as e:
        return False, f"公众号接口校验异常: {e}"
