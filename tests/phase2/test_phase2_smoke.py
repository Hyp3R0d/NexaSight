"""
Phase 2 Smoke Tests — Step 1 Baseline
======================================
验收要求：
1. 核心模块可导入，无破坏
2. 现有入口未被破坏
3. Phase 2 测试骨架可运行
4. 无实际模型调用（全 Mock）
"""
import os
import sys
import pytest
from unittest.mock import MagicMock, patch

# 确保 PYTHONPATH 能找到 app
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))

# 设置 Mock 环境变量，避免真实 API 调用
os.environ.setdefault("DASHSCOPE_API_KEY", "sk-mock-phase2-test")
os.environ.setdefault("API_KEY", "sk-mock-phase2-test")
os.environ.setdefault("API_BASE_URL", "http://mock.local")
os.environ.setdefault("MODEL_NAME", "mock-model")


# ─────────────────────────────────────────────────────────────────────────────
# Group 1: 核心 Schema 模块导入 smoke test
# ─────────────────────────────────────────────────────────────────────────────

class TestCoreModuleImports:
    """验证 Phase 1 核心模块均可无副作用地导入。"""

    def test_core_schemas_importable(self):
        from app.core.schemas import (
            AgentRequest, AgentResponse, TaskState, TaskPlan,
            PlanStep, ErrorInfo, MultimodalFragment, UnifiedContext,
            ToolCall, ToolResult, ExecutionResult, Checkpoint, MemoryRecord
        )
        assert AgentRequest is not None
        assert TaskState is not None
        assert MultimodalFragment is not None

    def test_core_exceptions_importable(self):
        from app.core.exceptions import (
            ToolExecutionError, ComponentRegistrationError
        )
        assert ToolExecutionError is not None

    def test_core_engine_importable(self):
        from app.core.engine.workflow import run_workflow
        from app.core.engine.planner import DefaultPlanner
        from app.core.engine.router import HeuristicRouter
        from app.core.engine.executor import DefaultExecutor
        assert run_workflow is not None

    def test_core_tools_importable(self):
        from app.core.tools.tool_manager import ToolManager
        from app.core.tools.base_tool import BaseTool
        assert ToolManager is not None

    def test_core_memory_importable(self):
        from app.core.memory.local_memory import LocalMemory
        assert LocalMemory is not None



    def test_core_observability_importable(self):
        from app.core.observability.logger import logger, set_trace_id
        assert logger is not None

    def test_mock_provider_importable(self):
        from app.core.models.mock_provider import MockProvider
        provider = MockProvider()
        assert provider is not None


# ─────────────────────────────────────────────────────────────────────────────
# Group 2: 核心 Schema 实例化 smoke test
# ─────────────────────────────────────────────────────────────────────────────

class TestCoreSchemaInstantiation:
    """验证核心数据模型可以正常实例化，无 Pydantic 校验错误。"""

    def test_agent_request_creation(self):
        from app.core.schemas import AgentRequest
        req = AgentRequest(request_id="test-001", task_description="Test task")
        assert req.request_id == "test-001"
        assert req.task_description == "Test task"
        assert req.context is None

    def test_task_plan_creation(self):
        from app.core.schemas import TaskPlan, PlanStep
        plan = TaskPlan(
            plan_id="plan-001",
            objective="Test objective",
            steps=[PlanStep(step_id="s1", description="Step 1")]
        )
        assert len(plan.steps) == 1
        assert plan.steps[0].status == "pending"

    def test_task_state_creation(self):
        from app.core.schemas import TaskState, TaskPlan
        plan = TaskPlan(plan_id="plan-001", objective="Test")
        state = TaskState(plan_id="plan-001", plan=plan)
        assert state.plan_id == "plan-001"
        assert state.global_context == {}

    def test_error_info_creation(self):
        from app.core.schemas import ErrorInfo
        err = ErrorInfo(code="RECOVERABLE", message="Test error")
        assert err.code == "RECOVERABLE"

    def test_multimodal_fragment_creation(self):
        from app.core.schemas import MultimodalFragment
        frag = MultimodalFragment(modality="image", content="http://example.com/img.jpg")
        assert frag.modality == "image"
        assert frag.id is not None  # auto-generated UUID


# ─────────────────────────────────────────────────────────────────────────────
# Group 3: Mock Provider 功能 smoke test
# ─────────────────────────────────────────────────────────────────────────────

class TestMockProvider:
    """验证 MockProvider 返回正确类型，不调用真实网络。"""

    def setup_method(self):
        from app.core.models.mock_provider import MockProvider
        from app.core.models.schemas import ModelRequest
        self.provider = MockProvider()
        self.request = ModelRequest(
            messages=[{"role": "user", "content": "test"}]
        )

    def test_generate_text_returns_response(self):
        result = self.provider.generate_text(self.request)
        assert result is not None
        assert isinstance(result.content, str)
        assert len(result.content) > 0

    def test_understand_image_returns_response(self):
        result = self.provider.understand_image(self.request, ["http://mock.img"])
        assert result is not None
        assert isinstance(result.content, str)

    def test_understand_audio_returns_response(self):
        result = self.provider.understand_audio(self.request, ["mock.mp3"])
        assert result is not None
        assert isinstance(result.content, str)


# ─────────────────────────────────────────────────────────────────────────────
# Group 4: Workflow 最小 Mock 运行 smoke test
# ─────────────────────────────────────────────────────────────────────────────

class TestWorkflowSmoke:
    """验证 run_workflow 可在 mock 模式下完整运行一次，不真实调用模型。"""

    def test_workflow_completes_with_mock_provider(self):
        from app.core.schemas import AgentRequest
        from app.core.engine.planner import DefaultPlanner
        from app.core.engine.router import HeuristicRouter
        from app.core.engine.executor import DefaultExecutor
        from app.core.engine.workflow import run_workflow
        from app.core.models.mock_provider import MockProvider

        provider = MockProvider()
        req = AgentRequest(request_id="smoke-001", task_description="Describe this image")
        planner = DefaultPlanner(model_provider=provider)
        router = HeuristicRouter()
        executor = DefaultExecutor(model_provider=provider)

        response = run_workflow(req, planner, router, executor, max_loops=5)
        # 只验证响应类型，不验证具体内容（mock 可能有多种输出）
        assert response is not None
        assert response.request_id == "smoke-001"
        assert isinstance(response.success, bool)


# ─────────────────────────────────────────────────────────────────────────────
# Group 5: Phase 2 骨架预占位 smoke test（后续 Step 2-7 填充）
# ─────────────────────────────────────────────────────────────────────────────

class TestPhase2Placeholder:
    """
    Phase 2 骨架测试。
    Step 1 阶段这些测试仅验证"预期模块路径"，
    后续各 Step 实现完成后将替换为真实测试。
    """

    def test_multiagent_module_placeholder(self):
        """Step 2 将实现: app.multiagent.team.NexaCrew"""
        # 占位：直接 pass，等 Step 2 实现后替换
        pass

    def test_langgraph_adapter_placeholder(self):
        """Step 3 将实现: app.orchestration.langgraph_adapter"""
        pass

    def test_lcel_chain_placeholder(self):
        """Step 3 将实现: app.chains.multimodal_chain"""
        pass

    def test_react_policy_placeholder(self):
        """Step 4 将实现: app.reasoning.react_policy"""
        pass

    def test_rag_knowledge_placeholder(self):
        """Step 5 将实现: app.knowledge.rag_retriever"""
        pass

    def test_mcp_gateway_placeholder(self):
        """Step 5 将实现: app.tools.mcp_gateway"""
        pass

    def test_qwen_agent_adapter_placeholder(self):
        """Step 6 将实现: app.providers.qwen_agent_adapter"""
        pass

    def test_devllmops_metrics_placeholder(self):
        """Step 7 将实现: app.observability.metrics"""
        pass
