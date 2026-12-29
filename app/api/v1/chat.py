from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse

from app import db
from app.agent.runtime import clear_checkpoint, stream_solve
from app.models.schemas import ChatRequest
from app.security import get_current_user

router = APIRouter(tags=["对话"])


@router.post("/chat/stream")
async def chat_stream(request: ChatRequest, user=Depends(get_current_user)):
    try:
        db.ensure_thread(request.thread_id, int(user["id"]))
    except PermissionError as exc:
        raise HTTPException(status_code=404, detail="会话不存在") from exc

    db.add_message(
        thread_id=request.thread_id,
        user_id=int(user["id"]),
        role="user",
        content=request.message,
        image_url=request.image_url,
    )

    async def generator():
        answer_parts: list[str] = []
        try:
            async for chunk in stream_solve(
                message=request.message,
                image_url=request.image_url,
                thread_id=request.thread_id,
                user_id=int(user["id"]),
                username=user["username"],
            ):
                answer_parts.append(chunk)
                yield chunk
        except Exception as exc:  # noqa: BLE001
            yield f"信息检索失败，试试看手动输入题目内容？（{exc}）"
        finally:
            answer = "".join(answer_parts).strip()
            if answer:
                db.add_message(
                    thread_id=request.thread_id,
                    user_id=int(user["id"]),
                    role="assistant",
                    content=answer,
                )

    return StreamingResponse(
        generator(),
        media_type="text/event-stream; charset=utf-8",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
            "Connection": "keep-alive",
        },
    )


@router.get("/chat/messages")
async def get_chat_messages(thread_id: str, user=Depends(get_current_user)):
    owner = db.get_thread_owner(thread_id)
    if owner is not None and owner != int(user["id"]):
        raise HTTPException(status_code=404, detail="会话不存在")

    # 优先返回我们落库的 messages（含 image_url）
    messages = db.list_messages(thread_id, int(user["id"]))
    return {"messages": messages}


@router.delete("/chat/messages")
async def clear_chat_messages(thread_id: str, user=Depends(get_current_user)):
    owner = db.get_thread_owner(thread_id)
    if owner is not None and owner != int(user["id"]):
        raise HTTPException(status_code=404, detail="会话不存在")
    db.clear_messages(thread_id, int(user["id"]))
    await clear_checkpoint(thread_id)
    return {"ok": True}
