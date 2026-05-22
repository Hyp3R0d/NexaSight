# NexaSight 完整使用方法与接口清单 (接口文档)

我们在核心引擎层面提供了多维度的交互封装渠道，旨在覆盖从“开箱即用小助手”、“平滑升级老代码”到“全解耦定制开发”的一切需求：

---

## 一、 纯黑箱命令行接口 (CLI)

最适合进行日常测试、快速跑批和不需要写代码就能获得最高权限 Agent 特性的场景。系统拥有智能正则嗅探器，自动解析句子中嵌入的诸如 `C:/xxx/` 这类的路径字符串为对应图、文、音像实体分发。

*   **调用文件：** `cli.py`
*   **用法示例：**
    ```bash
    # 场景一：纯文字分析与代理推演
    python cli.py "请帮我制定一份三日内从上海到杭州的出游路线详细计划"

    # 场景二：多模态混合解析 (把长句子加上外链丢进去即可)
    python cli.py "提取这个图片 http://example.com/data.png 的趋势，如果有不懂的地方，调用搜索工具。"
    ```
*   **支持参数：**
    *   `--api-key`：直接以明文注入通义千问模型 Key（若缺省则默认读本机系统 `DASHSCOPE_API_KEY` 环境变量）。

---

## 二、 Python 兼容级代码接口 (兼容版)

如果您手头还在维护使用之前旧版老式 `CoSight` 的祖传应用系统，你绝对不需要为了调用多模态引擎大幅度重构原先的业务系统。我们专门重刻了主类的入口管道点以实现平滑并轨。

*   **类与方法：** `CoSight.py` -> `CoSight` 大核心类 -> `execute()`
*   **用法示例：**
    ```python
    import os
    os.environ["DASHSCOPE_API_KEY"] = "sk-xxxxxx"
    from CoSight import CoSight

    # 之前的老系统必须要填入这 4 个极度重且高度耦合的大模型类参数。
    # 升级 V2 后，您直接无脑丢 None 就可以！系统内置了极其优雅的自适应工厂加载。
    agent = CoSight(None, None, None, None)

    # 通过传入额外的 use_v2_engine 标记即可直接接管流程，原逻辑一行都不用改。
    response = agent.execute(
        question="请读取这个本地视频 D:/video.mp4 并且进行分镜梳理。",
        use_v2_engine=True
    )
    print(response)
    ```

---

## 三、 测试与强验证评测接口 (Eval Framework)

当您在做科研验证，或是想在模型底盘里测试它的安全鲁棒性能时，我们自带了强大的自动化混沌评估集和计分系统。

*   **调用文件：** `app/run_eval.py`
*   **用法示例：**
    ```bash
    # 开始无阻全站发测！包含了恶意越狱注入(injection)、模态内容冲突以及超时容许等恶劣模拟：
    python app/run_eval.py --suite all
    ```
    执行之后将输出一张完全结构化和可视化的计分表格，以便了解框架底座的稳定性。

---

## 四、 后端微服务对接级单原子 API (开发者级)

这可以说是极其硬核和纯粹的一条途径。如果您嫌弃带有 Agent "会不断智能重试推理"这层表皮太过多余，只需求使用最纯粹极薄的图片识别和视频解析封装来做 FastAPI 网关。

*   **主要模块：** `app/core/models/dashscope_provider.py`
*   **用法示例：**
    ```python
    from app.core.models.dashscope_provider import DashScopeProvider
    from app.core.models.schemas import ModelRequest

    provider = DashScopeProvider()
    
    # 1. 组装最底层的强类型校验消息体
    req = ModelRequest(
        messages=[{"role": "user", "content": "提炼这张图片里的文字并告诉我它是否危险。"}],
        temperature=0.4
    )
    
    # 2. 调用图片解析原生算子
    res = provider.understand_image(req, image_urls_or_paths=["http://demo.com/picture.jpg"])
    
    # 或者直通强大的 Qwen-Max 视频读取流：
    res2 = provider.understand_video(req, video_urls_or_paths=["C:/MyLocalVideo.mp4"])

    print(res.content)
    ```

---

## 五、 Kubernetes / Docker 容器化构建流

对于运维而言，我们的生产级代码直接交付即用。免去了 `FFmpeg` 音频编解码 C++ 依赖配置烦恼的痛点方案。

*   **部署动作示范：**
    ```bash
    # 在宿主机直接打包组装（后台将自动下放 ffmpeg 与 Python3.10 环境）
    docker-compose up -d --build

    # 从外部发测命令到这台常驻的多模态容器体内部
    docker exec -it cosight-agent-v2 python cli.py "翻译并摘要这段存放在 /app 卷下的录音 sample.mp3"
    ```
