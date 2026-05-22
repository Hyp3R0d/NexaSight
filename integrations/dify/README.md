# Dify Integration

NexaSight integrates with Dify in three ways:

## 1. NexaSight as Dify's LLM Provider
Register NexaSight's OpenAI-compatible bridge as an external model provider in Dify.

## 2. NexaSight as Dify Tool Plugin
Package NexaSight's advanced operators as draggable tool nodes in Dify's Workflow Studio.

## 3. Dify as NexaSight's External Workflow Orchestrator
NexaSight's Planner can call published Dify Workflows via `DifyWorkflowTool`.

## Compatibility
- Dify 0.8+ recommended
- DSL schema may change between major versions
