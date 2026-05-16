import json
from typing import Any, Dict
from langchain.tools import StructuredTool
from util import get_dict_json

class GetAccountBalance():
    @staticmethod
    def invoke(data: Dict[str, Any], account_id: str) -> str:
        if 'accounts' not in data:
            return "Error: accounts table not loaded"
        accounts = get_dict_json(data['accounts'], 'account_id')
        if account_id not in accounts:
            return "Error: account not found"
        account = accounts[account_id]
        return json.dumps({
            "account_id": account.get("account_id"),
            "customer_id": account.get("customer_id"),
            "account_type": account.get("account_type"),
            "balance": account.get("balance"),
            "status": account.get("status"),
            "daily_transfer_limit": account.get("daily_transfer_limit"),
            "daily_transferred_today": account.get("daily_transferred_today"),
            "overdraft_protection": account.get("overdraft_protection"),
        })

    @staticmethod
    def get_info() -> Dict[str, Any]:
        return {
            "type": "function",
            "function": {
                "name": "get_account_balance",
                "description": "Get the current balance and status of an account by its account id.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "account_id": {
                            "type": "string",
                            "description": "The account id, such as 'acct_001'.",
                        },
                    },
                    "required": ["account_id"],
                },
            },
        }

get_account_balance_schema = GetAccountBalance.get_info()
get_account_balance = StructuredTool.from_function(
        func=GetAccountBalance.invoke,
        name=get_account_balance_schema['function']["name"],
        description=get_account_balance_schema['function']["description"],
    )
