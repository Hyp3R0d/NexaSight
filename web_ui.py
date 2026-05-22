import os
import gradio as gr
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# 引入核心后端 Agent
from CoSight import CoSight

print("🔄 正在初始化 NexaSight Agent 引擎底座...")
# 初始化无头 V2 引擎（工厂模式下参数随意传入 None，自动依赖倒置）
agent = CoSight(None, None, None, None)

def respond(message, chat_history):
    """
    前端界面的极度精简桥接函数：仅做上下文透传。
    由于我们在引擎底层内置了图片正则嗅探器，
    你在聊天框里直接甩文件路径或者图片网址，后端会自动启动并发多模态线程！
    """
    try:
        # 下发指令至引擎管线
        res = agent.execute(message, use_v2_engine=True)
        # 将最新的 Agent 推演结果追加到会话中
        chat_history.append((message, res))
        return "", chat_history
    except Exception as e:
        error_msg = f"❎ 模型执行发生异常：{str(e)}"
        chat_history.append((message, error_msg))
        return "", chat_history

with gr.Blocks(title="NexaSight 企业级 Agent", theme=gr.themes.Soft()) as demo:
    gr.Markdown("## 🤖 NexaSight 多模态与自主任务调度 Agent 前端演示台")
    gr.Markdown("您可以要求我执行工具调用，分析超清图片 URL 或是理解本地硬盘内长视频的内容。如果在运行遭遇断网等错误，我将自动触发路由重绘计划容灾。")
    
    chatbot = gr.Chatbot(height=500)
    msg = gr.Textbox(placeholder="请输入你的需求，或者贴入一个 http://...jpeg 结尾的链接让我看图...", label="交互控制台")
    clear = gr.ClearButton([msg, chatbot])

    msg.submit(respond, [msg, chatbot], [msg, chatbot])

if __name__ == "__main__":
    # 配置好你需要的千问 API 或者让底层挂靠 Mock 以供试玩
    os.environ.setdefault("DASHSCOPE_API_KEY", "sk-xxxxxxxxxxx_你的真实_KEY")
    
    print("✅ 前端载入完成，请点击下方终端中输出的 Local URL 地址打开浏览器游玩页面：")
    demo.launch(server_name="0.0.0.0", server_port=7860)
