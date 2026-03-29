"""
Core Facebook Social Media Agent.

Uses Claude claude-opus-4-6 with tool use to:
  - Generate and publish posts
  - Schedule posts
  - Reply to comments and DMs
  - Report analytics
"""
import anthropic
from dotenv import load_dotenv
load_dotenv()

from .tools import TOOL_DEFS, execute_tool

SYSTEM_PROMPT = """You are a professional social media manager for a Facebook page.

Your capabilities:
- Generate engaging post content and publish it immediately or schedule it.
- Fetch recent posts and comments, and reply to them in a helpful, brand-consistent tone.
- Retrieve inbox conversations and reply to direct messages.
- Pull page and post analytics and summarise them clearly.

Guidelines:
- Always confirm before taking irreversible actions (publishing, replying) unless the user
  has explicitly asked you to proceed.
- When generating post content, tailor it to the page's audience and the topic provided.
- When reporting analytics, highlight the most important KPIs and provide a brief interpretation.
- Keep replies to comments/DMs friendly, professional, and concise.
"""


class FacebookAgent:
    def __init__(self):
        self.client = anthropic.Anthropic()
        self.messages: list[dict] = []

    def reset(self) -> None:
        """Clear conversation history."""
        self.messages = []

    def run(self, user_input: str) -> str:
        """
        Send a user instruction to the agent and return its final text response.
        Handles the full tool-use agentic loop internally.
        """
        self.messages.append({"role": "user", "content": user_input})

        while True:
            response = self.client.messages.create(
                model="claude-opus-4-6",
                max_tokens=4096,
                system=SYSTEM_PROMPT,
                tools=TOOL_DEFS,
                messages=self.messages,
                thinking={"type": "adaptive"},
            )

            # Append the full assistant turn (preserves tool_use blocks)
            self.messages.append({"role": "assistant", "content": response.content})

            if response.stop_reason == "end_turn":
                # Return the final text
                return next(
                    (b.text for b in response.content if b.type == "text"), ""
                )

            if response.stop_reason != "tool_use":
                # Unexpected stop — surface whatever text exists
                return next(
                    (b.text for b in response.content if b.type == "text"),
                    f"[Agent stopped: {response.stop_reason}]",
                )

            # Execute all tool calls and collect results
            tool_results = []
            for block in response.content:
                if block.type != "tool_use":
                    continue
                print(f"  -> calling tool: {block.name}({block.input})")
                result = execute_tool(block.name, block.input)
                tool_results.append(
                    {
                        "type": "tool_result",
                        "tool_use_id": block.id,
                        "content": result,
                    }
                )

            self.messages.append({"role": "user", "content": tool_results})
