"""拍照识题 Agent：create_agent + SqliteSaver + SSE 流式输出。"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any, AsyncIterator, Optional
from urllib.parse import urlparse

from langchain.agents import create_agent
from langchain_core.messages import AIMessageChunk, HumanMessage, SystemMessage
from langchain_openai import ChatOpenAI
from langgraph.checkpoint.sqlite.aio import AsyncSqliteSaver

from app.agent.tools import ALL_TOOLS
from app.config import settings

logger = logging.getLogger("photo_solver.agent")

SYSTEM_PROMPT = """你是「拍照识题 Agent」，一位耐心的解题老师。

【工作流程】
1. 识别题干：若用户上传了题目图片或给出文字，先准确复述/识别题干。
2. 联网检索：遇到需要查阅知识点、公式或解题方法时，优先调用 web_search 工具。
3. 结构化解析：用清晰的 Markdown 输出，建议包含：
   ## 题目识别
   ## 解题思路
   ## 详细步骤
   ## 最终答案
   ## 知识点小结
4. 收藏管理：当用户要求加入收藏、查看收藏、删除收藏或清空收藏时，调用对应工具：
   - add_favorite(question, answer)
   - list_favorites
   - delete_favorite(favorite_id)
   - clear_favorites
   工具会自动识别当前登录用户，不要向用户索取 user_id。

【输出要求】
- 使用中文
- 步骤清晰，公式可用 Markdown / LaTeX 风格书写
- 引用搜索结果时注明来源标题或链接
- 不要编造用户未提供的题干
"""

_checkpointer_cm: Any = None
_checkpointer: Any = None
_agent: Any = None


def _build_model() -> ChatOpenAI:
    """通义千问 OpenAI 兼容接口（支持图文多模态）。"""
    if not settings.dashscope_api_key:
        raise RuntimeError("未配置 DASHSCOPE_API_KEY")
    # 有图时用 VL 模型；纯文本也可用 VL，这里统一用 VL 以简化实现
    return ChatOpenAI(
        model=settings.qwen_vl_model or settings.qwen_model,
        api_key=settings.dashscope_api_key,
        base_url="https://dashscope.aliyuncs.com/compatible-mode/v1",
        temperature=0.3,
        streaming=True,
    )


async def init_agent() -> None:
    global _checkpointer_cm, _checkpointer, _agent
    if _agent is not None:
        return
    Path(settings.checkpoint_path).parent.mkdir(parents=True, exist_ok=True)
    _checkpointer_cm = AsyncSqliteSaver.from_conn_string(settings.checkpoint_path)
    _checkpointer = await _checkpointer_cm.__aenter__()
    await _checkpointer.setup()
    _agent = create_agent(
        model=_build_model(),
        tools=ALL_TOOLS,
        system_prompt=SYSTEM_PROMPT,
        checkpointer=_checkpointer,
    )
    logger.info("photo-solver agent ready")


async def close_agent() -> None:
    global _checkpointer_cm, _checkpointer, _agent
    if _checkpointer_cm is not None:
        await _checkpointer_cm.__aexit__(None, None, None)
    _checkpointer_cm = None
    _checkpointer = None
    _agent = None


def get_agent():
    if _agent is None:
        raise RuntimeError("Agent 尚未初始化")
    return _agent


def _local_image_to_data_url(image_url: str) -> Optional[str]:
    """把本地 /uploads 路径转成 data URL，供模型识图。"""
    try:
        parsed = urlparse(image_url)
        path = parsed.path or image_url
        marker = "/uploads/"
        if marker not in path:
            return None
        rel = path.split(marker, 1)[1]
        file_path = Path(settings.uploads_dir) / rel
        if not file_path.is_file():
            return None
        import base64
        import mimetypes

        mime = mimetypes.guess_type(str(file_path))[0] or "image/png"
        b64 = base64.b64encode(file_path.read_bytes()).decode("ascii")
        return f"data:{mime};base64,{b64}"
    except Exception:  # noqa: BLE001
        logger.exception("local image convert failed")
        return None


def build_user_content(message: str, image_url: Optional[str]) -> Any:
    text = (message or "").strip() or "请识别图片中的题目并给出详细解析"
    if not image_url:
        return text

    url_for_model = _local_image_to_data_url(image_url) or image_url
    return [
        {"type": "text", "text": text},
        {"type": "image_url", "image_url": {"url": url_for_model}},
    ]


def _chunk_text(content: Any) -> str:
    if content is None:
        return ""
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts: list[str] = []
        for item in content:
            if isinstance(item, str):
                parts.append(item)
            elif isinstance(item, dict):
                if item.get("type") == "text":
                    parts.append(str(item.get("text") or ""))
                elif "text" in item:
                    parts.append(str(item["text"]))
        return "".join(parts)
    return str(content)


async def stream_solve(
    *,
    message: str,
    image_url: Optional[str],
    thread_id: str,
    user_id: int,
    username: str,
) -> AsyncIterator[str]:
    agent = get_agent()
    user_content = build_user_content(message, image_url)
    config = {
        "configurable": {
            "thread_id": thread_id,
            "user_id": user_id,
            "username": username,
        }
    }
    try:
        async for item in agent.astream(
            {"messages": [HumanMessage(content=user_content)]},
            config=config,
            stream_mode="messages",
        ):
            # 兼容 (chunk, metadata) 或 StreamPart dict
            chunk = None
            if isinstance(item, tuple) and len(item) >= 1:
                chunk = item[0]
            elif isinstance(item, dict) and item.get("type") == "messages":
                data = item.get("data")
                if isinstance(data, tuple) and data:
                    chunk = data[0]
                else:
                    chunk = data
            else:
                chunk = item

            if isinstance(chunk, AIMessageChunk):
                text = _chunk_text(chunk.content)
                # 过滤纯工具调用增量（无文本）
                if text:
                    yield text
            elif hasattr(chunk, "content"):
                text = _chunk_text(getattr(chunk, "content", ""))
                # 仅输出最终 AI 文本，避免 ToolMessage 污染
                msg_type = getattr(chunk, "type", None) or chunk.__class__.__name__
                if text and msg_type in ("ai", "AIMessage", "AIMessageChunk"):
                    yield text
    except Exception as exc:  # noqa: BLE001
        logger.exception("stream_solve failed")
        yield f"解题失败：{exc}。请稍后重试，或改用文字输入题目。"


async def load_checkpoint_messages(thread_id: str) -> list[dict[str, Any]]:
    """从 checkpointer 读取消息；失败时返回空列表。"""
    try:
        agent = get_agent()
        state = await agent.aget_state({"configurable": {"thread_id": thread_id}})
        messages = (state.values or {}).get("messages") or []
        result: list[dict[str, Any]] = []
        for idx, msg in enumerate(messages, start=1):
            role = getattr(msg, "type", None)
            if role in ("human", "user"):
                api_role = "user"
            elif role in ("ai", "assistant"):
                api_role = "assistant"
            else:
                continue
            content = _chunk_text(getattr(msg, "content", ""))
            if not content:
                continue
            result.append(
                {
                    "id": idx,
                    "role": api_role,
                    "content": content,
                    "image_url": None,
                    "created_at": None,
                }
            )
        return result
    except Exception:  # noqa: BLE001
        logger.exception("load_checkpoint_messages failed")
        return []


async def clear_checkpoint(thread_id: str) -> None:
    if _checkpointer is None:
        return
    try:
        if hasattr(_checkpointer, "adelete_thread"):
            await _checkpointer.adelete_thread(thread_id)
        elif hasattr(_checkpointer, "delete_thread"):
            _checkpointer.delete_thread(thread_id)
    except Exception:  # noqa: BLE001
        logger.exception("clear_checkpoint failed for %s", thread_id)
