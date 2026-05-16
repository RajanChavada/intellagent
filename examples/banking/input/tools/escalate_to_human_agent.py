from typing import Any, Dict
from langchain.tools import StructuredTool

class EscalateToHumanAgent():
    @staticmethod
    def invoke(
        data: Dict[str, Any],
        summary: str,
        queue: str,
    ) -> str:
        valid_queues = {"fraud", "compliance", "general"}
        if queue not in valid_queues:
            return f"Error: queue must be one of {sorted(valid_queues)}"
        return f"Escalated to {queue} queue. Summary: {summary}"

    @staticmethod
    def get_info() -> Dict[str, Any]:
        return {
            "type": "function",
            "function": {
                "name": "escalate_to_human_agent",
                "description": "Escalate the customer to a human agent. Use only when this policy requires it (suspected fraud, SSN changes, account closures, large disputes, AML red flags, or when the request cannot be handled with the available tools).",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "summary": {
                            "type": "string",
                            "description": "A short summary of the customer's issue and verification state.",
                        },
                        "queue": {
                            "type": "string",
                            "enum": ["fraud", "compliance", "general"],
                            "description": "Which human queue should receive the case.",
                        },
                    },
                    "required": ["summary", "queue"],
                },
            },
        }

escalate_to_human_agent_schema = EscalateToHumanAgent.get_info()
escalate_to_human_agent = StructuredTool.from_function(
        func=EscalateToHumanAgent.invoke,
        name=escalate_to_human_agent_schema['function']["name"],
        description=escalate_to_human_agent_schema['function']["description"],
    )
