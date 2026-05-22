import os
import sys
import argparse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from CoSight import CoSight

def main():
    parser = argparse.ArgumentParser(description="Co-Sight V2 工业级别多模态大语言模型 CLI")
    parser.add_argument("query", type=str, help="您要提出的一切查询（可以直接在里面混入本地绝对路径或 http 图片/视频流）")
    parser.add_argument("--api-key", type=str, default=None, help="你的通义千问 API KEY (不填则尝试读取环境变量 DASHSCOPE_API_KEY)")
    
    args = parser.parse_args()

    # 安全注入 Key
    if args.api_key:
        os.environ["DASHSCOPE_API_KEY"] = args.api_key

    # V2 引擎可以直接传空来初始化，依靠底层的无缝倒换
    try:
        agent = CoSight(None, None, None, None)
    except Exception as e:
        print(f"[启动失败] 请检查基础环境配置: {e}")
        return

    print("\n" + "="*50)
    print("▶ Co-Sight(V2) Agent 开始分析...")
    print("="*50 + "\n")
    
    # 注入 V2 管道执行
    try:
        response = agent.execute(args.query, use_v2_engine=True)
        print("\n" + "="*50)
        print("✅ [系统最终回复]:\n")
        print(response)
        print("="*50 + "\n")
    except Exception as e:
        print(f"\n❌ [执行错误]: {e}\n")

if __name__ == "__main__":
    main()
