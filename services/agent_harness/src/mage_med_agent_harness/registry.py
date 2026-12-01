"""Server-owned workflows and capabilities; registration is never an agent tool."""

import hashlib
import inspect
import json
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from typing import Protocol
from uuid import UUID

from mage_med_contracts.agents import AgentCapability
from mage_med_contracts.harness import (
    AgentName,
    AgentResult,
    AgentTask,
    ExecutionPolicy,
    OperationName,
    StepArtifact,
    ToolName,
    ToolPermission,
    WorkflowContext,
)

from mage_med_agent_harness.state import HarnessError


class AgentAccess(Protocol):
    async def call(self, tool: ToolName, *, patient_id: UUID | None = None) -> StepArtifact: ...


ToolHandler = Callable[[WorkflowContext], Awaitable[StepArtifact]]
AgentHandler = Callable[[AgentTask, AgentAccess], Awaitable[AgentResult]]
OperationHandler = Callable[[WorkflowContext, int], Awaitable[StepArtifact]]


@dataclass(frozen=True)
class WorkflowOperation:
    handler: OperationHandler
    uses_model: bool = False


@dataclass(frozen=True)
class WorkflowStep:
    step_id: str
    tool: ToolName | None = None
    agent: AgentName | None = None
    operation: OperationName | None = None

    def __post_init__(self) -> None:
        if sum(value is not None for value in (self.tool, self.agent, self.operation)) != 1:
            raise ValueError("a step must select exactly one tool, agent or trusted operation")


@dataclass(frozen=True)
class WorkflowDefinition:
    name: str
    version: str
    steps: tuple[WorkflowStep, ...]
    permissions: tuple[ToolPermission, ...]
    policy: ExecutionPolicy = field(default_factory=ExecutionPolicy)

    def fingerprint(self) -> str:
        return hashlib.sha256(
            json.dumps(
                {
                    "name": self.name,
                    "version": self.version,
                    "steps": [
                        {
                            "id": s.step_id,
                            "tool": s.tool,
                            "agent": s.agent,
                            **({"operation": s.operation} if s.operation is not None else {}),
                        }
                        for s in self.steps
                    ],
                    "permissions": [p.model_dump(mode="json") for p in self.permissions],
                    "policy": self.policy.model_dump(mode="json"),
                },
                sort_keys=True,
                separators=(",", ":"),
            ).encode()
        ).hexdigest()


class Registry:
    def __init__(self) -> None:
        self.tools: dict[ToolName, ToolHandler] = {}
        self.agents: dict[AgentName, AgentHandler] = {}
        self.agent_capabilities: dict[AgentName, AgentCapability] = {}
        self.operations: dict[OperationName, WorkflowOperation] = {}
        self.workflows: dict[str, WorkflowDefinition] = {}

    def register_tool(self, name: ToolName, handler: ToolHandler) -> None:
        name = ToolName(name)  # Reject clinical write/ordering and arbitrary shell tools.
        if name in self.tools or not inspect.iscoroutinefunction(handler):
            raise HarnessError("invalid_tool_registration")
        self.tools[name] = handler

    def register_agent(
        self, name: AgentName, handler: AgentHandler, *, capability: AgentCapability | None = None
    ) -> None:
        name = AgentName(name)  # Exactly the three designated roles, no fourth agent.
        if name in self.agents or not inspect.iscoroutinefunction(handler):
            raise HarnessError("invalid_agent_registration")
        if capability is not None:
            if capability.agent != name:
                raise HarnessError("invalid_agent_registration")
            self.agent_capabilities[name] = capability
        self.agents[name] = handler

    def register_workflow(self, definition: WorkflowDefinition) -> None:
        if (
            definition.name in self.workflows
            or not definition.steps
            or len(definition.steps) > 32
            or len({step.step_id for step in definition.steps}) != len(definition.steps)
            or len({(p.agent, p.tool) for p in definition.permissions})
            != len(definition.permissions)
        ):
            raise HarnessError("invalid_workflow_registration")
        for step in definition.steps:
            if step.tool is not None and step.tool not in self.tools:
                raise HarnessError("tool_unavailable")
            if step.agent is not None and step.agent not in self.agents:
                raise HarnessError("agent_unavailable")
            if step.operation is not None and step.operation not in self.operations:
                raise HarnessError("operation_unavailable")
        self.workflows[definition.name] = definition

    def register_operation(self, name: OperationName, definition: WorkflowOperation) -> None:
        name = OperationName(name)
        if name in self.operations or not inspect.iscoroutinefunction(definition.handler):
            raise HarnessError("invalid_operation_registration")
        self.operations[name] = definition

    def definition(self, name: str, version: str) -> WorkflowDefinition:
        definition = self.workflows.get(name)
        if definition is None or definition.version != version:
            raise HarnessError("workflow_version_unavailable")
        return definition
