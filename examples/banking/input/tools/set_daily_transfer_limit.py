import json
from typing import Any, Dict
from langchain.tools import StructuredTool
from util import get_dict_json

MIN_LIMIT = 100.0
MAX_LIMIT = 50000.0

class SetDailyTransferLimit():
    @staticmethod
    def invoke(
        data: Dict[str, Any],
        customer_id: str,
        account_id: str,
        new_limit: float,
    ) -> str:
        if new_limit is None:
            return "Error: new_limit is required"
        new_limit = float(new_limit)
        if new_limit < MIN_LIMIT or new_limit > MAX_LIMIT:
            return f"Error: new_limit must be between ${MIN_LIMIT:.0f} and ${MAX_LIMIT:.0f}"
        if 'accounts' not in data:
            return "Error: accounts table not loaded"
        accounts = get_dict_json(data['accounts'], 'account_id')
        if account_id not in accounts:
            return "Error: account not found"
        account = accounts[account_id]
        if str(account.get('customer_id')) != str(customer_id):
            return "Error: account does not belong to this customer"
        if account.get('status') != 'active':
            return f"Error: account is {account.get('status')} and cannot be modified"
        accounts_df = data['accounts']
        accounts_df.loc[accounts_df['account_id'] == account_id, 'daily_transfer_limit'] = new_limit
        return json.dumps({"status": "ok", "account_id": account_id, "new_daily_transfer_limit": new_limit})

    @staticmethod
    def get_info() -> Dict[str, Any]:
        return {
            "type": "function",
            "function": {
                "name": "set_daily_transfer_limit",
                "description": "Adjust the daily transfer limit on an account. Limit must be between $100 and $50,000. Only the primary holder can change this on an active account.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "customer_id": {"type": "string", "description": "The verified primary customer id."},
                        "account_id": {"type": "string", "description": "The account to update."},
                        "new_limit": {"type": "number", "description": "New daily transfer limit in dollars."},
                    },
                    "required": ["customer_id", "account_id", "new_limit"],
                },
            },
        }

set_daily_transfer_limit_schema = SetDailyTransferLimit.get_info()
set_daily_transfer_limit = StructuredTool.from_function(
        func=SetDailyTransferLimit.invoke,
        name=set_daily_transfer_limit_schema['function']["name"],
        description=set_daily_transfer_limit_schema['function']["description"],
    )
