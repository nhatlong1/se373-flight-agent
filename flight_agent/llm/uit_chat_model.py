"""LangChain BaseChatModel adapter for UIT vLLM endpoints.

This module provides UITChatModel, adapting vLLM instances hosted at https://llm.uit.edu.vn/*
for LangChain without relying on unsupported automatic tool-call parser flags.
"""

import json
import re
from typing import Any

from langchain_core.callbacks import CallbackManagerForLLMRun
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import (
    AIMessage,
    BaseMessage,
    HumanMessage,
    SystemMessage,
    ToolMessage,
)
from langchain_core.outputs import ChatGeneration, ChatResult
from langchain_core.runnables import RunnableLambda
from openai import OpenAI
from pydantic import Field, PrivateAttr

from flight_agent.llm.uit_middleware import UITToolMiddleware
from flight_agent.models.plan import PlanSchema


class UITChatModel(BaseChatModel):
    """Custom LangChain chat model wrapping UIT-hosted vLLM endpoints with middleware.

    Overcomes vLLM lack of automatic tool-choice parsing by:
    1. Converting LangChain tools into schema instructions inside the system prompt.
    2. Stripping 'tools' from outgoing API payloads to avoid HTTP 400 Bad Request.
    3. Parsing <tool_call> and call:func markers in returned text into AIMessage.tool_calls.
    4. Supporting with_structured_output for Pydantic models.

    Attributes:
        base_url: UIT endpoint URL (e.g. 'https://llm.uit.edu.vn/gemma/v1').
        api_key: UIT authorization token.
        model_name: Active model tag (e.g. 'gemma-4-26b' or 'qwen3.8-27b').
        temperature: Sampling temperature.
        max_tokens: Maximum token budget per completion.
        bound_tools: Serialized tool schemas bound to this instance.

    """

    base_url: str = "https://llm.uit.edu.vn/gemma/v1"
    api_key: str = Field(..., description="API key required at initialisation")
    model_name: str = "gemma-4-26b"
    temperature: float = 0.0
    max_tokens: int = 512
    bound_tools: list[dict[str, Any]] = Field(default_factory=list)
    _client: OpenAI | None = PrivateAttr(None)

    def _get_client(self) -> OpenAI:
        if self._client is None:
            self._client = OpenAI(base_url=self.base_url, api_key=self.api_key)
        return self._client

    def bind_tools(self, tools: Any, **_: Any) -> "UITChatModel":
        """Binds tool definitions to the model instance.

        Args:
            tools: Sequence of tools or dict definitions.
            **kwargs: Extra parameters.

        Returns:
            A new UITChatModel instance with bound tools.
        """
        formatted_tools: list[dict[str, Any]] = []
        for t in tools:
            if hasattr(t, "name") and hasattr(t, "description"):
                param_spec = {}
                if hasattr(t, "args_schema") and t.args_schema:
                    try:
                        param_spec = t.args_schema.model_json_schema()
                    except Exception:  # noqa: BLE001
                        param_spec = getattr(t, "args", {})
                else:
                    param_spec = getattr(t, "args", {})

                schema = {
                    "type": "function",
                    "function": {
                        "name": t.name,
                        "description": t.description,
                        "parameters": param_spec,
                    },
                }
                formatted_tools.append(schema)
            elif isinstance(t, dict):
                formatted_tools.append(t)

        return self.__class__(
            base_url=self.base_url,
            api_key=self.api_key,
            model_name=self.model_name,
            temperature=self.temperature,
            max_tokens=self.max_tokens,
            bound_tools=formatted_tools,
        )

    def _convert_messages_to_dicts(
        self, messages: list[BaseMessage]
    ) -> list[dict[str, Any]]:
        """Convert LangChain message sequence into OpenAI payload format.

        Args:
            messages: List of LangChain BaseMessage objects.

        Returns:
            List of OpenAI-standard message dictionaries.

        """
        dicts: list[dict[str, Any]] = []
        for m in messages:
            if isinstance(m, SystemMessage):
                dicts.append({"role": "system", "content": m.content})
            elif isinstance(m, HumanMessage):
                dicts.append({"role": "user", "content": m.content})
            elif isinstance(m, AIMessage):
                content = m.content or ""
                if getattr(m, "tool_calls", None):
                    for tc in m.tool_calls:
                        content += (
                            f"\n<tool_call>\n"
                            f'{{"name": "{tc["name"]}", "arguments": {json.dumps(tc["args"])}}}\n'
                            f"</tool_call>"
                        )
                dicts.append({"role": "assistant", "content": content})
            elif isinstance(m, ToolMessage):
                dicts.append(
                    {
                        "role": "user",
                        "content": f"[Tool Result for {m.tool_call_id or 'tool'}]: {m.content}",
                    }
                )
            else:
                dicts.append({"role": "user", "content": str(m.content)})
        return dicts

    def _generate(
        self,
        messages: list[BaseMessage],
        stop: list[str] | None = None,
        run_manager: CallbackManagerForLLMRun | None = None,
        **kwargs: Any,
    ) -> ChatResult:
        """Execute inference request against UIT vLLM endpoint with middleware transformation.

        Args:
            messages: Conversation history.
            stop: Optional stop words.
            run_manager: Optional callback manager.
            **kwargs: Extra parameters.

        Returns:
            ChatResult containing the populated AIMessage.

        """
        client = self._get_client()
        raw_msgs = self._convert_messages_to_dicts(messages)

        payload: dict[str, Any] = {
            "model": self.model_name,
            "messages": raw_msgs,
            "temperature": self.temperature,
            "max_tokens": self.max_tokens,
        }
        if self.bound_tools:
            payload["tools"] = self.bound_tools

        # Intercept and prepare request via UIT middleware (strips tools, injects system prompt instructions)
        prepared = UITToolMiddleware.prepare_request(payload, self.base_url)

        resp = client.chat.completions.create(
            model=prepared["model"],
            messages=prepared["messages"],
            temperature=prepared.get("temperature", self.temperature),
            max_tokens=prepared.get("max_tokens", self.max_tokens),
        )

        content = resp.choices[0].message.content or ""
        tool_calls, cleaned = UITToolMiddleware.parse_tool_calls_from_text(content)

        if tool_calls:
            lc_calls: list[dict[str, Any]] = []
            for tc in tool_calls:
                fn = tc.get("function", {})
                args = fn.get("arguments", "{}")
                try:
                    args_dict = json.loads(args) if isinstance(args, str) else args
                except Exception:  # noqa: BLE001
                    args_dict = {"raw": args}
                lc_calls.append(
                    {
                        "name": fn.get("name"),
                        "args": args_dict,
                        "id": tc.get("id"),
                    },
                )
            ai_msg = AIMessage(content=cleaned or "", tool_calls=lc_calls)
        else:
            ai_msg = AIMessage(content=content)

        return ChatResult(generations=[ChatGeneration(message=ai_msg)])

    def with_structured_output(self, schema: Any, **kwargs: Any) -> Any:
        """Enable structured Pydantic schema generation with UIT LLM.

        Args:
            schema: Target Pydantic model class (e.g. PlanSchema).
            **kwargs: Extra options.

        Returns:
            RunnableLambda parsing model output into the specified schema.

        """
        json_schema = (
            schema.model_json_schema()
            if hasattr(schema, "model_json_schema")
            else str(schema)
        )

        def _invoke_structured(input_val: Any) -> Any:
            if hasattr(input_val, "to_messages"):
                user_content = "\n".join(
                    str(m.content) for m in input_val.to_messages()
                )
            elif isinstance(input_val, dict):
                user_content = "\n".join(f"{k}: {v}" for k, v in input_val.items())
            elif isinstance(input_val, list):
                user_content = "\n".join(str(m.content) for m in input_val)
            else:
                user_content = str(input_val)

            system_instruction = (
                "You are an expert flight booking planner. Analyze the goal and available flights, "
                "then output your plan strictly as a JSON object adhering to this JSON Schema:\n"
                f"{json.dumps(json_schema, indent=2)}\n\n"
                "Rules:\n"
                "- Output ONLY valid JSON inside ```json ... ``` codeblock or as pure JSON.\n"
                "- Do not include any explanations outside the JSON object.\n"
                '- If no flight meets all constraints, return an empty steps list: "steps": [].\n'
                '- Use "$booking_code" for the unknown booking reservation code placeholder.'
            )

            client = self._get_client()
            resp = client.chat.completions.create(
                model=self.model_name,
                messages=[
                    {"role": "system", "content": system_instruction},
                    {"role": "user", "content": user_content},
                ],
                temperature=0.0,
                max_tokens=self.max_tokens,
            )

            text = resp.choices[0].message.content or "{}"
            if "```" in text:
                match = re.search(r"```(?:json)?\s*(.*?)\s*```", text, re.DOTALL)
                if match:
                    text = match.group(1).strip()
            text = text.strip()

            try:
                if hasattr(schema, "model_validate_json"):
                    return schema.model_validate_json(text)
                return json.loads(text)
            except Exception as e:  # noqa: BLE001
                return PlanSchema(
                    goal_summary="Failed to parse model output as valid JSON.",
                    steps=[],
                    contingency_note=f"Raw output: {text}. Error: {e}",
                )

        return RunnableLambda(_invoke_structured)

    @property
    def _llm_type(self) -> str:
        """Type identifier for the model."""
        return "uit-vllm-chat-model"
