import time

from fastapi import FastAPI, Request, HTTPException, Header, Response
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
import os
import tempfile
import uuid
import asyncio
import edge_tts
from typing import List, Optional, AsyncGenerator
from datetime import datetime
app = FastAPI()

SUPPORTED_VOICES = {
    "zh-CN-YunxiNeural": "中文男声",
    "zh-CN-YunyangNeural": "中文男声",
    "zh-CN-XiaoyiNeural ":"中文女声音",
    "en-US-JennyNeural": "英文女声",
    "en-US-GuyNeural": "英文男声",
}

SUPPORTED_FORMATS = ["mp3", "wav", "ogg"]
SUPPORTED_MODELS = ["gpt-4o-audio-preview"]


async def generate_audio_stream(
    text: str,
    voice: str,
    speed: float,
    format_type: str,
) -> AsyncGenerator[bytes, None]:
    speed_percent = f"+{int(speed * 100)}%"
    print(f"{datetime.now().strftime('%Y-%m-%d %H:%M:%S')},[TTS] 开始合成音频：text={text[:50]}... voice={voice}, speed={speed}, format={format_type}")

    temp_filename = f"{uuid.uuid4()}.{format_type}"
    temp_path = os.path.join(tempfile.gettempdir(), temp_filename)

    try:
        communicate = edge_tts.Communicate(
            text=text,
            voice=voice,
            rate=speed_percent,
        )
        await communicate.save(temp_path)

        with open(temp_path, "rb") as f:
            chunk = f.read(4096)
            while chunk:
                yield chunk
                chunk = f.read(4096)

    finally:
        if os.path.exists(temp_path):
            os.remove(temp_path)


@app.post("/v1/audio/speech")
async def create_speech(
    request: Request,
    x_raw_response: Optional[str] = Header(None, alias="x-raw-response"),
):
    data = await request.json()
    print(f"{datetime.now().strftime('%Y-%m-%d %H:%M:%S')},来自dify")
    # # 1️⃣ 提取 model（必填）
    # model = data.get("model")
    # if not model or model not in SUPPORTED_MODELS:
    #     raise HTTPException(status_code=400, detail=f"模型不支持或缺少 model 字段: {model}")

    # 2️⃣ 提取文本：先看 messages 是否存在，否则看 input 是否存在
    user_content = None
    if "messages" in data and isinstance(data["messages"], list):
        for msg in data["messages"]:
            if isinstance(msg, dict) and msg.get("role") == "user":
                user_content = msg.get("content")
                break
    elif "input" in data:
        user_content = data["input"]

    if not user_content:
        raise HTTPException(status_code=400, detail="未提供文本（缺少 messages.user 或 input）")

    # 3️⃣ 提取音频配置
    audio_cfg = data.get("audio", {})
    voice = audio_cfg.get("voice", "zh-CN-YunxiNeural")
    format_type = audio_cfg.get("format", "mp3")
    speed = audio_cfg.get("speed", 1.0)

    # 校验
    if voice not in SUPPORTED_VOICES:
        raise HTTPException(status_code=400, detail=f"不支持的语音: {voice}")
    if format_type not in SUPPORTED_FORMATS:
        raise HTTPException(status_code=400, detail=f"不支持的格式: {format_type}")
    if not (0.25 <= speed <= 4.0):
        raise HTTPException(status_code=400, detail="语速必须在 0.25 到 4.0 之间")

    # 4️⃣ 生成音频流
    content_type = f"audio/{format_type}"
    if format_type == "mp3":
        content_type = "audio/mpeg"

    audio_stream = generate_audio_stream(
        text=user_content,
        voice=voice,
        speed=speed,
        format_type=format_type,
    )

    headers = {
        "Content-Disposition": f"attachment; filename=tts.{format_type}",
        "x-request-id": str(uuid.uuid4()),
        "X-Accel-Buffering": "no",
        "Cache-Control": "no-cache",
        "Transfer-Encoding": "chunked",
    }

    return StreamingResponse(audio_stream, media_type=content_type, headers=headers)

@app.get("/v1/models")
async def list_models():
    """OpenAI 格式返回可用模型列表"""
    models = [
        {
            "id": "gpt-4o-audio-preview",
            "object": "model",
            "created": 1697482528,
            "owned_by": "openai",
            "permission": [],
            "root": "gpt-4o-audio-preview",
            "parent": None
        }
    ]
    return {"object": "list", "data": models}


@app.get("/v1/audio/voices")
async def list_voices():
    """返回支持的语音列表（OpenAI 风格）"""
    voices = [
        {
            "id": voice_id,
            "name": voice_name,
            "language": voice_id.split("-")[0],
            "gender": "female" if "Female" in voice_name or "Neural" in voice_name else "male",
            "preview_url": None,
            "available_for_tiers": ["plus", "enterprise"]
        }
        for voice_id, voice_name in SUPPORTED_VOICES.items()
    ]
    return {"object": "list", "data": voices}




if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=5000)
