"""Agent 工具：联网搜索 + 收藏管理。user_id 从 Context 读取。"""

from __future__ import annotations

import json
import logging
from typing import Annotated, Optional

from langchain_core.runnables import RunnableConfig
from langchain_core.tools import InjectedToolArg, tool

from app import db
from app.config import settings

logger = logging.getLogger("photo_solver.tools")


def _user_from_config(config: RunnableConfig) -> tuple[int, str]:
    conf = (config or {}).get("configurable") or {}
    user_id = conf.get("user_id")
    username = conf.get("username") or "用户"
    if user_id is None:
        raise ValueError("缺少登录上下文：无法识别当前用户")
    return int(user_id), str(username)


def _thread_from_config(config: RunnableConfig) -> Optional[str]:
    conf = (config or {}).get("configurable") or {}
    return conf.get("thread_id")


def _search_tavily(query: str) -> list[dict]:
    from langchain_community.tools.tavily_search import TavilySearchResults

    tavily = TavilySearchResults(
        max_results=5,
        tavily_api_key=settings.tavily_api_key,
    )
    raw = tavily.invoke(query)
    if isinstance(raw, list):
        return raw
    return [{"content": str(raw)}]


def _search_ddgs(query: str) -> list[dict]:
    """优先用新包 ddgs，并轮询多个后端提高成功率。"""
    try:
        from ddgs import DDGS
    except ImportError:  # 兼容旧包
        from duckduckgo_search import DDGS  # type: ignore

    results: list[dict] = []
    backends = ["auto", "duckduckgo", "bing", "brave", "google", "yahoo"]
    last_error: Exception | None = None
    for backend in backends:
        try:
            with DDGS() as client:
                items = list(client.text(query, max_results=5, backend=backend))
            if not items:
                continue
            for item in items:
                results.append(
                    {
                        "title": item.get("title"),
                        "url": item.get("href") or item.get("link"),
                        "content": item.get("body") or item.get("snippet"),
                        "backend": backend,
                    }
                )
            if results:
                return results
        except Exception as exc:  # noqa: BLE001
            last_error = exc
            continue
    if last_error and not results:
        raise last_error
    return results


def _search_wikipedia(query: str) -> list[dict]:
    """兜底：维基百科 OpenSearch，保证工具至少能返回可引用结果。"""
    import httpx

    resp = httpx.get(
        "https://zh.wikipedia.org/w/api.php",
        params={
            "action": "opensearch",
            "search": query,
            "limit": 5,
            "namespace": 0,
            "format": "json",
        },
        timeout=15,
        headers={"User-Agent": "photo-solver-agent/1.0"},
    )
    resp.raise_for_status()
    data = resp.json()
    titles = data[1] if len(data) > 1 else []
    descs = data[2] if len(data) > 2 else []
    urls = data[3] if len(data) > 3 else []
    results = []
    for i, title in enumerate(titles):
        results.append(
            {
                "title": title,
                "url": urls[i] if i < len(urls) else "",
                "content": descs[i] if i < len(descs) else "",
                "backend": "wikipedia",
            }
        )
    return results


@tool
def web_search(query: str) -> str:
    """联网搜索解题方法或相关知识点。输入应为题干关键词或知识点名称。"""
    query = (query or "").strip()
    if not query:
        return "搜索关键词为空"

    results: list[dict] = []
    errors: list[str] = []
    try:
        if settings.tavily_api_key:
            try:
                results = _search_tavily(query)
            except Exception as exc:  # noqa: BLE001
                errors.append(f"tavily:{exc}")
        if not results:
            try:
                results = _search_ddgs(query)
            except Exception as exc:  # noqa: BLE001
                errors.append(f"ddgs:{exc}")
        if not results:
            try:
                results = _search_wikipedia(query)
            except Exception as exc:  # noqa: BLE001
                errors.append(f"wikipedia:{exc}")
    except Exception as exc:  # noqa: BLE001
        logger.exception("web_search failed")
        print(f"[web_search] query={query!r}, error={exc}")
        return f"搜索失败：{exc}。请基于自身知识继续解题。"

    print(f"[web_search] query={query!r}, hits={len(results)}")
    if errors:
        print(f"[web_search] fallbacks={errors}")
    logger.info("web_search query=%r hits=%s errors=%s", query, len(results), errors)
    if not results:
        return "未检索到相关结果，请结合自身知识作答。"
    return json.dumps(results, ensure_ascii=False, indent=2)


@tool
def add_favorite(
    question: str,
    answer: str,
    config: Annotated[RunnableConfig, InjectedToolArg],
) -> str:
    """把一道题加入当前登录用户的收藏。question=题干，answer=解析内容。"""
    user_id, username = _user_from_config(config)
    thread_id = _thread_from_config(config)
    fav_id = db.add_favorite(
        user_id=user_id,
        question=question.strip() or "未命名题目",
        answer=answer.strip() or "",
        thread_id=thread_id,
    )
    print(f"[add_favorite] user={username}({user_id}) id={fav_id}")
    return f"已为 {username} 收藏本题（ID: {fav_id}）"


@tool
def list_favorites(config: Annotated[RunnableConfig, InjectedToolArg]) -> str:
    """查看当前登录用户的收藏列表。"""
    user_id, username = _user_from_config(config)
    rows = db.list_favorites(user_id)
    print(f"[list_favorites] user={username}({user_id}) count={len(rows)}")
    if not rows:
        return f"{username} 还没有收藏任何题目"
    lines = [f"{username} 的收藏列表（共 {len(rows)} 条）："]
    for row in rows:
        q = (row.get("question") or "").replace("\n", " ")
        if len(q) > 80:
            q = q[:80] + "…"
        lines.append(f"- #{row['id']} {q}")
    return "\n".join(lines)


@tool
def delete_favorite(
    favorite_id: int,
    config: Annotated[RunnableConfig, InjectedToolArg],
) -> str:
    """按收藏 ID 删除当前用户的一条收藏。"""
    user_id, username = _user_from_config(config)
    ok = db.delete_favorite(user_id, int(favorite_id))
    print(f"[delete_favorite] user={username}({user_id}) id={favorite_id} ok={ok}")
    if not ok:
        return f"未找到收藏 #{favorite_id}，或该收藏不属于你"
    return f"已删除收藏 #{favorite_id}"


@tool
def clear_favorites(config: Annotated[RunnableConfig, InjectedToolArg]) -> str:
    """清空当前登录用户的全部收藏。"""
    user_id, username = _user_from_config(config)
    count = db.clear_favorites(user_id)
    print(f"[clear_favorites] user={username}({user_id}) cleared={count}")
    return f"已清空 {username} 的收藏，共删除 {count} 条"


ALL_TOOLS = [web_search, add_favorite, list_favorites, delete_favorite, clear_favorites]
