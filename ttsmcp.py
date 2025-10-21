# mcp-server生成适合达芬奇输入的mp3文件audio.mp3，同时生成字幕文件note.srt
from fastmcp import FastMCP, Context
from typing import Literal, TypedDict
class EmbeddedResource(TypedDict):
    type: Literal["embedded"]
    content_type: str
    data: str

class TextContent(TypedDict):
    type: Literal["text"]
    content: str
class FileResource(TypedDict):
    type: Literal["file"]
    path: str

import edge_tts
import tempfile
import base64
import asyncio
import os
import uuid
STATIC_DIR = "static"
os.makedirs(STATIC_DIR, exist_ok=True)

file_id = uuid.uuid4().hex
audio_path = os.path.join(STATIC_DIR, f"{file_id}.mp3")
srt_path = os.path.join(STATIC_DIR, f"note.srt")

mcp = FastMCP("edge-tts", port=8888)
import os
import subprocess




@mcp.tool()
async def listVoices(ctx: Context | None = None, locale: str = "") -> str:
    """列出可用的语音"""
    voices_manager = edge_tts.VoicesManager()
    voices = await voices_manager.get_voices()
    if locale:
        voices = [v for v in voices if v["Locale"].lower() == locale.lower()]
    return "\n".join([f"{v['ShortName']} ({v['Locale']})" for v in voices])

from typing import Union
@mcp.tool()
async def textToSpeech(
    text: str,          # 待转换为语音的文本内容
    index: int,         # 生成的语音文件名（由当前迭代数决定）
    voice: str = "zh-CN-XiaoxiaoNeural",
    rate: str = "0%",
    volume: str = "0%",
    pitch: str = "0%",
    ctx: Context | None = None,
) -> bool:
    """将文本转换为语音并返回字幕内容（SRT文本）
    参数：text：str # 待转换为语音的文本内容
        index: int,         # 生成的语音文件名和字幕文件的文件名（由当前迭代数决定）

    输出：是否成功生成
    """

    STATIC_DIR = "static"
    os.makedirs(STATIC_DIR, exist_ok=True)

    audio_path = os.path.join(STATIC_DIR, "old_audio.mp3")
    temp_wav_path = os.path.join(STATIC_DIR, "temp.wav")
    fixed_path = os.path.join(STATIC_DIR, f"audio{index}.mp3")
    srt_path = os.path.join(STATIC_DIR, f"note{index}.srt")
    for path in [audio_path, temp_wav_path, fixed_path]:
        if os.path.exists(path):
            os.remove(path)

    # Step 1: 用 edge-tts 写入 audio_path（原始音频）
    communicate = edge_tts.Communicate(text, voice)
    communicate.rate = rate
    communicate.volume = volume
    communicate.pitch = pitch

    submaker = edge_tts.SubMaker()

    audio_bytes = bytearray()
    async for chunk in communicate.stream():
        if chunk["type"] == "audio":
            audio_bytes.extend(chunk["data"])
        elif chunk["type"] == "WordBoundary":
            submaker.feed(chunk)

    with open(audio_path, "wb") as af:
        af.write(audio_bytes)

    # Step 2: 转码 audio.mp3 → temp.wav → fixed.mp3
    subprocess.run([
        "ffmpeg", "-y",
        "-i", audio_path,
        "-ar", "16000",
        "-ac", "1",
        temp_wav_path
    ], check=True)

    subprocess.run([
        "ffmpeg", "-y",
        "-i", temp_wav_path,
        "-ar", "16000",
        "-ac", "1",
        "-c:a", "libmp3lame",
        "-b:a", "32k",
        "-compression_level", "0",
        "-fflags", "+bitexact",
        "-flags:v", "+bitexact",
        "-write_xing", "0",
        "-avoid_negative_ts", "make_zero",
        fixed_path
    ], check=True)

    os.remove(temp_wav_path)

    # Step 3: 写入字幕文件
    srt_content = submaker.get_srt()
    with open(srt_path, "w", encoding="utf-8") as sf:
        sf.write(srt_content)

    return True


async def _delayed_file_deletion(path: str, delay: int = 10):
    await asyncio.sleep(delay)
    try:
        os.unlink(path)
        print(f"Deleted temp file: {path}")
    except Exception as e:
        print(f"Error deleting {path}: {e}")

if __name__ == "__main__":
    mcp.run(transport="sse")
