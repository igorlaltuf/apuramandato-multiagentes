"""Adaptador AgentTool da Aula 8: delegação real e erro estruturado na fronteira."""

import sqlite3

import httpx
from langchain_core.tools import StructuredTool
from langgraph.errors import GraphInterrupt, GraphRecursionError
from openai import APIError


class AgentTool:
    def __init__(self, name, description, graph):
        self.name, self.description, self.graph = name, description, graph

    def invoke(self, payload: dict, config=None):
        try:
            return {"status": "done", "agent": self.name, "result": self.graph.invoke(payload, config=config)}
        except GraphInterrupt:
            raise
        except (
            ValueError,
            TimeoutError,
            ConnectionError,
            httpx.HTTPError,
            APIError,
            sqlite3.DatabaseError,
            GraphRecursionError,
        ) as exc:
            return {
                "status": "error",
                "agent": self.name,
                "error_type": type(exc).__name__,
                "reason": str(exc),
                "recommended_action": "human_review",
            }

    def as_tool(self):
        def delegate(payload: dict) -> dict:
            return self.invoke(payload)

        return StructuredTool.from_function(delegate, name=self.name, description=self.description)
