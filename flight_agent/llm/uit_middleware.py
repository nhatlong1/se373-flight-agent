"""Middleware for adapting OpenAI-compatible requests and responses for UIT vLLM endpoints.

This module provides request payload transformation and response tool-call parsing
tailored for vLLM instances deployed at https://llm.uit.edu.vn/*, which do not
support standard automatic tool parsing flags.
"""

import json
import re
import uuid
from typing import Any


class UITToolMiddleware:
    """Middleware adapting OpenAI tool-calling payloads for UIT vLLM instances."""

    @staticmethod
    def is_uit_endpoint(base_url: str) -> bool:
        """Check if the given endpoint base URL points to a UIT LLM service.

        Args:
            base_url: The target API base URL string.

        Returns:
            True if 'llm.uit.edu.vn' is present in base_url; False otherwise.

        """
        return "llm.uit.edu.vn" in (base_url or "").lower()

    @staticmethod
    def format_system_prompt_with_tools(
        system_content: str | None,
        tools: list[dict[str, Any]],
    ) -> str:
        """Injects tool schemas and formatting instructions into the system prompt.

        Args:
            system_content: Existing system prompt content, if any.
            tools: List of OpenAI-standard tool definitions.

        Returns:
            Augmented system prompt text with strict XML/JSON tool call instructions.

        """
        tool_defs: list[dict[str, Any]] = []
        for t in tools:
            if t.get("type") == "function" and "function" in t:
                tool_defs.append(t["function"])
            else:
                tool_defs.append(t)

        tools_json = json.dumps(tool_defs, indent=2)

        instruction = (
            "You have access to the following tools:\n\n"
            f"{tools_json}\n\n"
            "When you need to call a tool, format each tool call strictly inside "
            "<tool_call> and </tool_call> tags in valid JSON:\n"
            "<tool_call>\n"
            '{"name": "function_name", "arguments": {"param_name": "value"}}\n'
            "</tool_call>\n\n"
            "Rules:\n"
            "- You may invoke multiple tools by outputting multiple consecutive <tool_call>...</tool_call> blocks.\n"
            "- Only call tools if necessary. If no tool is needed, respond directly with your answer."
        )

        if system_content and system_content.strip():
            return f"{system_content.strip()}\n\n{instruction}"
        return instruction

    @classmethod
    def prepare_request(
        cls,
        payload: dict[str, Any],
        base_url: str = "",
    ) -> dict[str, Any]:
        """Intercept an OpenAI chat completion payload to strip 'tools' and inject prompt guidance.

        Args:
            payload: Outgoing OpenAI chat completion request dictionary.
            base_url: Target endpoint URL.

        Returns:
            Modified payload dictionary compatible with UIT vLLM.

        """
        modified = dict(payload)
        tools = modified.get("tools")

        if tools and (not base_url or cls.is_uit_endpoint(base_url)):
            messages = list(modified.get("messages", []))

            system_idx = next(
                (i for i, m in enumerate(messages) if m.get("role") == "system"), None
            )
            if system_idx is not None:
                orig_system = messages[system_idx].get("content", "")
                new_system = cls.format_system_prompt_with_tools(orig_system, tools)
                messages[system_idx] = dict(messages[system_idx], content=new_system)
            else:
                new_system = cls.format_system_prompt_with_tools(None, tools)
                messages.insert(0, {"role": "system", "content": new_system})

            modified["messages"] = messages
            modified.pop("tools", None)
            modified.pop("tool_choice", None)

        return modified

    @classmethod
    def parse_tool_calls_from_text(
        cls,
        text: str,
    ) -> tuple[list[dict[str, Any]], str | None]:
        """Parse tool calls from raw assistant text content.

        Args:
            text: Raw LLM response string.

        Returns:
            Tuple of (parsed_tool_calls_list, cleaned_content_string).

        """
        if not text:
            return [], None

        tool_calls: list[dict[str, Any]] = []

        tag_pattern = re.compile(r"<tool_call>(.*?)</tool_call>", re.DOTALL)
        matches = list(tag_pattern.finditer(text))

        if matches:
            for m in matches:
                body = m.group(1).strip()
                if body.startswith("```"):
                    body = re.sub(r"^```(?:json)?\s*", "", body)
                    body = re.sub(r"\s*```$", "", body)
                    body = body.strip()

                try:
                    data = json.loads(body)
                    if isinstance(data, dict) and "name" in data:
                        args = data.get("arguments", {})
                        args_str = args if isinstance(args, str) else json.dumps(args)
                        tool_calls.append(
                            {
                                "id": f"call_{uuid.uuid4().hex[:8]}",
                                "type": "function",
                                "function": {
                                    "name": data["name"],
                                    "arguments": args_str,
                                },
                            }
                        )
                        continue
                except Exception:  # noqa: BLE001, S110
                    pass

                fn_match = re.search(
                    r"<function=([^>]+)>(.*?)</function>", body, re.DOTALL
                )
                if fn_match:
                    func_name = fn_match.group(1).strip()
                    param_body = fn_match.group(2)
                    params: dict[str, Any] = {}
                    for p in re.finditer(
                        r"<parameter=([^>]+)>(.*?)</parameter>", param_body, re.DOTALL
                    ):
                        k = p.group(1).strip()
                        v = p.group(2).strip()
                        try:
                            params[k] = json.loads(v)
                        except Exception:  # noqa: BLE001
                            params[k] = v
                    tool_calls.append(
                        {
                            "id": f"call_{uuid.uuid4().hex[:8]}",
                            "type": "function",
                            "function": {
                                "name": func_name,
                                "arguments": json.dumps(params),
                            },
                        }
                    )

            cleaned_text = tag_pattern.sub("", text).strip()
            return tool_calls, (cleaned_text or None)

        gemma_call_match = list(
            re.finditer(r"call:([a-zA-Z0-9_-]+)\{(.*?)\}", text, re.DOTALL)
        )
        if gemma_call_match:
            for gm in gemma_call_match:
                func_name = gm.group(1).strip()
                raw_args = gm.group(2).strip()
                args_dict: dict[str, Any] = {}
                try:
                    args_dict = json.loads("{" + raw_args + "}")
                except Exception:  # noqa: BLE001
                    for pair in re.split(r",\s*(?=[a-zA-Z0-9_-]+[:=])", raw_args):
                        if ":" in pair:
                            k, v = pair.split(":", 1)
                        elif "=" in pair:
                            k, v = pair.split("=", 1)
                        else:
                            continue
                        k = k.strip()
                        cleaned_val: str = v.strip().strip("'\"").lower()
                        if cleaned_val.isdigit():
                            args_dict[k] = int(cleaned_val)
                        elif cleaned_val == "true":
                            args_dict[k] = True
                        elif cleaned_val == "false":
                            args_dict[k] = False
                        else:
                            args_dict[k] = cleaned_val

                tool_calls.append(
                    {
                        "id": f"call_{uuid.uuid4().hex[:8]}",
                        "type": "function",
                        "function": {
                            "name": func_name,
                            "arguments": json.dumps(args_dict),
                        },
                    }
                )
            cleaned_text = re.sub(
                r"call:[a-zA-Z0-9_-]+\{.*?\}", "", text, flags=re.DOTALL
            ).strip()
            return tool_calls, (cleaned_text or None)

        return [], text

    @classmethod
    def process_response(cls, response: dict[str, Any]) -> dict[str, Any]:
        """Process an OpenAI chat completion response dictionary to extract parsed tool calls.

        Args:
            response: Raw OpenAI chat response dictionary.

        Returns:
            Dictionary with populated choices[0].message.tool_calls if detected in text.

        """
        resp_copy = dict(response)
        choices = resp_copy.get("choices", [])
        if not choices:
            return resp_copy

        new_choices: list[dict[str, Any]] = []
        for choice in choices:
            c = dict(choice)
            msg = dict(c.get("message", {}))

            if not msg.get("tool_calls"):
                content = msg.get("content") or ""
                tool_calls, cleaned_content = cls.parse_tool_calls_from_text(content)
                if tool_calls:
                    msg["tool_calls"] = tool_calls
                    msg["content"] = cleaned_content
                    if c.get("finish_reason") == "stop":
                        c["finish_reason"] = "tool_calls"

            c["message"] = msg
            new_choices.append(c)

        resp_copy["choices"] = new_choices
        return resp_copy
