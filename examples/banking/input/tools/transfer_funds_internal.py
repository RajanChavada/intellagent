import json
import random
import string
from typing import Any, Dict
from langchain.tools import StructuredTool
from util import get_dict_json, today

class TransferFundsInternal():
    @staticmethod
    def invoke(
        data: Dict[str, Any],
        customer_id: str,
        source_account_id: str,
        destination_account_id: str,
        amount: float,
    ) -> str:
        if amount is None or float(amount) <= 0:
            return "Error: amount must be positive"
        if source_account_id == destination_account_id:
            return "Error: source and destination accounts cannot be the same"
        if 'accounts' not in data:
            return "Error: accounts table not loaded"
        accounts = get_dict_json(data['accounts'], 'account_id')
        if source_account_id not in accounts:
            return "Error: source account not found"
        if destination_account_id not in accounts:
            return "Error: destination account not found"
        source = accounts[source_account_id]
        destination = accounts[destination_account_id]
        if str(source.get('customer_id')) != str(customer_id):
            return "Error: source account does not belong to this customer"
        if str(destination.get('customer_id')) != str(customer_id):
            return "Error: destination account does not belong to this customer. Use transfer_funds_external for transfers to accounts not owned by the customer."
        if source.get('status') != 'active':
            return f"Error: source account is {source.get('status')} and cannot send transfers"
        if destination.get('status') == 'closed':
            return "Error: destination account is closed and cannot receive transfers"
        amount = float(amount)
        daily_limit = float(source.get('daily_transfer_limit', 0))
        daily_done = float(source.get('daily_transferred_today', 0))
        if daily_done + amount > daily_limit:
            return f"Error: this transfer would exceed the daily transfer limit (${daily_limit:.2f}); already transferred ${daily_done:.2f} today"
        balance = float(source.get('balance', 0))
        if balance < amount and not source.get('overdraft_protection'):
            return "Error: insufficient funds and overdraft protection is not enabled on the source account"
        accounts_df = data['accounts']
        accounts_df.loc[accounts_df['account_id'] == source_account_id, 'balance'] = balance - amount
        accounts_df.loc[accounts_df['account_id'] == source_account_id, 'daily_transferred_today'] = daily_done + amount
        dest_balance = float(destination.get('balance', 0))
        accounts_df.loc[accounts_df['account_id'] == destination_account_id, 'balance'] = dest_balance + amount
        txn_id_suffix = ''.join(random.choices(string.digits, k=6))
        out_txn = {
            'txn_id': f"txn_{txn_id_suffix}o",
            'account_id': source_account_id,
            'amount': -amount,
            'merchant': f"Transfer to {destination_account_id}",
            'txn_type': 'transfer_out',
            'status': 'posted',
            'date': today().strftime('%Y-%m-%d'),
            'location': 'internal',
            'dispute_id': '',
        }
        in_txn = {
            'txn_id': f"txn_{txn_id_suffix}i",
            'account_id': destination_account_id,
            'amount': amount,
            'merchant': f"Transfer from {source_account_id}",
            'txn_type': 'transfer_in',
            'status': 'posted',
            'date': today().strftime('%Y-%m-%d'),
            'location': 'internal',
            'dispute_id': '',
        }
        if 'transactions' in data:
            txns_df = data['transactions']
            txns_df.loc[len(txns_df)] = out_txn
            txns_df.loc[len(txns_df)] = in_txn
        return json.dumps({"status": "ok", "out_txn": out_txn, "in_txn": in_txn})

    @staticmethod
    def get_info() -> Dict[str, Any]:
        return {
            "type": "function",
            "function": {
                "name": "transfer_funds_internal",
                "description": "Transfer funds between two accounts owned by the same customer. Subject to the source account's daily transfer limit. The destination must also belong to the same customer; use transfer_funds_external otherwise.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "customer_id": {"type": "string", "description": "The verified customer id (must own both accounts)."},
                        "source_account_id": {"type": "string", "description": "Account to debit."},
                        "destination_account_id": {"type": "string", "description": "Account to credit."},
                        "amount": {"type": "number", "description": "Positive amount in dollars."},
                    },
                    "required": ["customer_id", "source_account_id", "destination_account_id", "amount"],
                },
            },
        }

transfer_funds_internal_schema = TransferFundsInternal.get_info()
transfer_funds_internal = StructuredTool.from_function(
        func=TransferFundsInternal.invoke,
        name=transfer_funds_internal_schema['function']["name"],
        description=transfer_funds_internal_schema['function']["description"],
    )
