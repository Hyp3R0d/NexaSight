"""Direct Video processing bypass."""
import os
import sys

VIDEO_PATH = r"C:\Projects\ZTECompetition\test\picture\video_20260421_014757.mp4"
QUESTION = "请详细描述这个视频展示的场景和内容"

import dashscope
from dashscope import MultiModalConversation

dashscope.api_key = os.environ.get("DASHSCOPE_API_KEY", "")

import httpx
import ssl
ssl_ctx = ssl.create_default_context()
ssl_ctx.check_hostname = False
ssl_ctx.verify_mode = ssl.CERT_NONE

# Format file URI
file_uri = "file://" + VIDEO_PATH.replace("\\", "/")
messages = [
    {
        "role": "user",
        "content": [
            {"video": file_uri},
            {"text": QUESTION}
        ]
    }
]

print("🔄 正在调用通义千问-VL-MAX 视频流...")
try:
    response = MultiModalConversation.call(
        model="qwen-vl-max",
        messages=messages
    )

    if response.status_code == 200:
        answer = response.output.choices[0].message.content
        if isinstance(answer, list):
            for part in answer:
                if isinstance(part, dict) and "text" in part:
                    print(part["text"])
        else:
            print(answer)
    else:
        print(f"❌ 调用失败: {response.code} - {response.message}")
except Exception as e:
    import traceback
    traceback.print_exc()
