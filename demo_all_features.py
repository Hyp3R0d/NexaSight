import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# 1. 设置通义千问 API 密钥 (如果没有设置，系统会使用内建的 MockProvider 无损运行演示)
os.environ.setdefault("DASHSCOPE_API_KEY", "sk-xxxxxxxxxxxxxxxxxxxxxxxx")

# 2. 从重塑后的统一入口导入
from CoSight import CoSight

def main():
    print("="*60)
    print("🚀 欢迎进入 Co-Sight 多模态企业级 Agent 引擎演示台")
    print("="*60)

    # 3. 初始化 Co-Sight
    # 这里传 4 个 None 的原因是我们改造了底层，V2 Engine 拥有基于工场的自主装配能力。
    agent = CoSight(None, None, None, None)

    print("\n[🎯 场景一：纯文本规划与分析]")
    text_query = "请帮我制定一个为期两天的杭州旅游计划"
    print(f"👉 向系统输入: {text_query}")
    # 只要加上 use_v2_engine=True 即可启动全新管线
    res1 = agent.execute(text_query, use_v2_engine=True)
    print(f"💡 系统输出:\n{res1}\n")

    print("\n[🎯 场景二：多模态图像理解 (VQA)]")
    # 正则嗅探器会自动抽离出 url 或本地绝对路径，加载图像解析器送往视觉支路
    img_path = r"C:\Projects\ZTECompetition\test\picture\20260421-012257-0-49010ac5-f3b0-44cd-9524-eb98e5b94be61062387626.png"
    img_query = f"仔细看这个图片 {img_path} ，总结画面的氛围和可见信息。"
    print(f"👉 向系统输入: {img_query}")
    res2 = agent.execute(img_query, use_v2_engine=True)
    print(f"💡 系统输出:\n{res2}\n")

    print("\n[🎯 场景三：异常音视频容灾演示]")
    # 丢入不存在的文件或触发视频长解析异常时，观察框架的防崩溃 Guardrails（自保护重试机制）
    audio_query = "将这个语音记录听写出来 http://example.com/not_exist_voice.mp3"
    print(f"👉 向系统输入: {audio_query}")
    res3 = agent.execute(audio_query, use_v2_engine=True)
    print(f"💡 系统输出:\n{res3}\n")
    
    print("\n🎉 演示结束！")

if __name__ == '__main__':
    main()
