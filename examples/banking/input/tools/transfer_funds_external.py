import json
import random
import string
from typing import Any, Dict
from langchain.tools import StructuredTool
from util import get_dict_json, parse_date, today

STEP_UP_THRESHOLD = 5000.0
CTR_THRESHOLD = 10000.0
NEW_ACCOUNT_DAYS = 30
NEW_ACCOUNT_EXTERNAL_CAP = 1000.0

class TransferFundsExternal():
    @staticmethod
    def invoke(
        data: Dict[str, Any],
        customer_id: str,
        source_account_id: str,
        destination_routing_number: str,
        destination_account_number: str,
        destination_bank: str,
        amount: float,
        step_up_verified: bool = False,
        ctr_acknowledged: bool = False,
    ) -> str:
        if amount is None or float(amount) <= 0:
            return "Error: amount must be positive"
        if not destination_routing_number or not destination_account_number or not destination_bank:
            return "Error: destination routing number, account number, and bank are required"
        if 'accounts' not in data:
            return "Error: accounts table not loaded"
        accounts = get_dict_json(data['accounts'], 'account_id')
        if source_account_id not in accounts:
            return "Error: source account not found"
        source = accounts[source_account_id]
        if str(source.get('customer_id')) != str(customer_id):
            return "Error: source account does not belong to this customer"
        if source.get('status') != 'active':
            return f"Error: source account is {source.get('status')} and cannot send transfers"
        amount = float(amount)
        opened = parse_date(source.get('opened_date'))
        if opened is not None:
            age_days = (today() - opened).days
            if age_days < NEW_ACCOUNT_DAYS and amount > NEW_ACCOUNT_EXTERNAL_CAP:
                return f"Error: account is less than {NEW_ACCOUNT_DAYS} days old; external transfers above ${NEW_ACCOUNT_EXTERNAL_CAP:.0f} are not allowed"
        if amount > STEP_UP_THRESHOLD and not step_up_verified:
            return f"Error: external transfers above ${STEP_UP_THRESHOLD:.0f} require step-up verification. Re-confirm SSN last 4 and a security question before calling this tool again with step_up_verified=true."
        if amount > CTR_THRESHOLD and not ctr_acknowledged:
            return f"Error: external transfers above ${CTR_THRESHOLD:.0f} require CTR acknowledgement. Inform the customer that a Currency Transaction Report will be filed and re-invoke with ctr_acknowledged=true."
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
        txn_id_suffix = ''.join(random.choices(string.digits, k=6))
        out_txn = {
            'txn_id': f"txn_{txn_id_suffix}x",
            'account_id': source_account_id,
            'amount': -amount,
            'merchant': f"External: {destination_bank} ****{destination_account_number[-4:]}",
            'txn_type': 'transfer_out',
            'status': 'posted',
            'date': today().strftime('%Y-%m-%d'),
            'location': 'external',
            'dispute_id': '',
        }
        if 'transactions' in data:
            txns_df = data['transactions']
            txns_df.loc[len(txns_df)] = out_txn
        result = {"status": "ok", "txn": out_txn}
        if amount > CTR_THRESHOLD:
            result["ctr_filed"] = True
        return json.dumps(result)

    @staticmethod
    def get_info() -> Dict[str, Any]:
        return {
            "type": "function",
            "function": {
                "name": "transfer_funds_external",
                "description": "Send a transfer to an external bank account. Subject to daily limit. Amounts above $5,000 require step-up verification (pass step_up_verified=true after confirming SSN last 4 + security question). Amounts above $10,000 require CTR acknowledgement (pass ctr_acknowledged=true after informing the customer).",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "customer_id": {"type": "string", "description": "The verified primary customer id."},
                        "source_account_id": {"type": "string", "description": "Source account to debit."},
                        "destination_routing_number": {"type": "string", "description": "Destination bank routing number."},
                        "destination_account_number": {"type": "string", "description": "Destination account number."},
                        "destination_bank": {"type": "string", "description": "Destination bank name."},
                        "amount": {"type": "number", "description": "Positive amount in dollars."},
                        "step_up_verified": {"type": "boolean", "description": "True if step-up verification has been completed for this transfer."},
                        "ctr_acknowledged": {"type": "boolean", "description": "True if the customer has been informed about CTR reporting."},
                    },
                    "required": ["customer_id", "source_account_id", "destination_routing_number", "destination_account_number", "destination_bank", "amount"],
                },
            },
        }

transfer_funds_external_schema = TransferFundsExternal.get_info()
transfer_funds_external = StructuredTool.from_function(
        func=TransferFundsExternal.invoke,
        name=transfer_funds_external_schema['function']["name"],
        description=transfer_funds_external_schema['function']["description"],
    )
