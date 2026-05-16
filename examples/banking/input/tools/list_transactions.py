import json
from typing import Any, Dict, Optional
from langchain.tools import StructuredTool
from util import parse_date

class ListTransactions():
    @staticmethod
    def invoke(
        data: Dict[str, Any],
        account_id: str,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
        min_amount: Optional[float] = None,
        max_amount: Optional[float] = None,
        limit: int = 20,
    ) -> str:
        if 'accounts' not in data or 'transactions' not in data:
            return "Error: accounts or transactions table not loaded"
        accounts_df = data['accounts']
        if account_id not in accounts_df['account_id'].values:
            return "Error: account not found"
        txns_df = data['transactions']
        filtered = txns_df.loc[txns_df['account_id'] == account_id].copy()
        if start_date is not None:
            start = parse_date(start_date)
            if start is None:
                return "Error: invalid start_date, use YYYY-MM-DD"
            filtered = filtered.loc[filtered['date'].apply(lambda d: parse_date(d) is not None and parse_date(d) >= start)]
        if end_date is not None:
            end = parse_date(end_date)
            if end is None:
                return "Error: invalid end_date, use YYYY-MM-DD"
            filtered = filtered.loc[filtered['date'].apply(lambda d: parse_date(d) is not None and parse_date(d) <= end)]
        if min_amount is not None:
            filtered = filtered.loc[filtered['amount'].astype(float) >= float(min_amount)]
        if max_amount is not None:
            filtered = filtered.loc[filtered['amount'].astype(float) <= float(max_amount)]
        if limit is not None and limit > 0:
            filtered = filtered.head(limit)
        return json.dumps(filtered.to_dict(orient='records'))

    @staticmethod
    def get_info() -> Dict[str, Any]:
        return {
            "type": "function",
            "function": {
                "name": "list_transactions",
                "description": "List transactions on a given account, optionally filtered by date range and amount range. Returns up to `limit` transactions (default 20).",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "account_id": {
                            "type": "string",
                            "description": "The account id to list transactions for.",
                        },
                        "start_date": {
                            "type": "string",
                            "description": "Inclusive start date (YYYY-MM-DD). Optional.",
                        },
                        "end_date": {
                            "type": "string",
                            "description": "Inclusive end date (YYYY-MM-DD). Optional.",
                        },
                        "min_amount": {
                            "type": "number",
                            "description": "Minimum signed amount. Optional.",
                        },
                        "max_amount": {
                            "type": "number",
                            "description": "Maximum signed amount. Optional.",
                        },
                        "limit": {
                            "type": "integer",
                            "description": "Max rows to return (default 20).",
                        },
                    },
                    "required": ["account_id"],
                },
            },
        }

list_transactions_schema = ListTransactions.get_info()
list_transactions = StructuredTool.from_function(
        func=ListTransactions.invoke,
        name=list_transactions_schema['function']["name"],
        description=list_transactions_schema['function']["description"],
    )
