from fastapi import FastAPI, HTTPException
from fastapi.responses import PlainTextResponse
import os

app = FastAPI()

@app.get("/srt/{num}", response_class=PlainTextResponse)
async def get_srt(num: int):
    srt_path = f"note{num}.srt"
    if not os.path.exists(srt_path):
        raise HTTPException(status_code=404, detail=f"SRT file 'note{num}.srt' not found")

    with open(srt_path, "r", encoding="utf-8") as f:
        content = f.read()
    return content

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=9000)
