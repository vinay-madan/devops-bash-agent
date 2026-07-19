"""Central configuration for the DevOps AI agent."""

import os

from dotenv import load_dotenv

load_dotenv()

MODEL = os.getenv("AGENT_MODEL", "claude-sonnet-4-5")
MAX_ITERATIONS = int(os.getenv("AGENT_MAX_ITERATIONS", "15"))
COMMAND_TIMEOUT = int(os.getenv("AGENT_COMMAND_TIMEOUT", "30"))
MAX_TOOL_OUTPUT = int(os.getenv("AGENT_MAX_TOOL_OUTPUT", "3000"))
