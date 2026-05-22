"""Direct VQA demo bypassing the engine loop - calls DashScope multimodal API directly."""
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

IMAGE_PATH = r"C:\Projects\ZTECompetition\test\picture\20260421-012257-0-49010ac5-f3b0-44cd-9524-eb98e5b94be61062387626.png"
QUESTION = "请详细描述这张图片的内容，包括：主体、场景、色彩、文字等所有可见信息。"

import dashscope
from dashscope import MultiModalConversation

api_key = os.environ.get("DASHSCOPE_API_KEY", "")
if not api_key:
    print("❌ 未检测到 DASHSCOPE_API_KEY 环境变量，请先设置再运行。")
    sys.exit(1)

dashscope.api_key = api_key

# Bypass proxy / SSL issues common in corporate networks
import httpx
import ssl
ssl_ctx = ssl.create_default_context()
ssl_ctx.check_hostname = False
ssl_ctx.verify_mode = ssl.CERT_NONE

print(f"📷 正在分析图片: {IMAGE_PATH}\n")

# Convert local path to file URI for DashScope
file_uri = "file://" + IMAGE_PATH.replace("\\", "/")

messages = [
    {
        "role": "user",
        "content": [
            {"image": file_uri},
            {"text": QUESTION}
        ]
    }
]

print("🔄 正在调用通义千问-VL...")
response = MultiModalConversation.call(
    model="qwen-vl-max",
    messages=messages
)

print("\n" + "="*60)
print("🤖 通义千问-VL 理解结果：")
print("="*60)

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
