import json
import random
import string
from typing import Any, Dict
from langchain.tools import StructuredTool
from util import get_dict_json, parse_date, today

DISPUTE_WINDOW_DAYS = 60
INVESTIGATION_THRESHOLD = 2500.0

class DisputeTransaction():
    @staticmethod
    def invoke(
        data: Dict[str, Any],
        customer_id: str,
        txn_id: str,
        reason: str,
    ) -> str:
        if not reason or not reason.strip():
            return "Error: reason is required"
        if 'transactions' not in data:
            return "Error: transactions table not loaded"
        if 'accounts' not in data:
            return "Error: accounts table not loaded"
        txns = get_dict_json(data['transactions'], 'txn_id')
        if txn_id not in txns:
            return "Error: transaction not found"
        txn = txns[txn_id]
        if txn.get('status') != 'posted':
            return f"Error: transaction status is {txn.get('status')}; only posted transactions can be disputed"
        existing_dispute = txn.get('dispute_id')
        if existing_dispute and str(existing_dispute).strip() and str(existing_dispute).strip().lower() != 'nan':
            return "Error: this transaction already has a dispute on file"
        txn_date = parse_date(txn.get('date'))
        if txn_date is None:
            return "Error: transaction has an invalid date"
        if (today() - txn_date).days > DISPUTE_WINDOW_DAYS:
            return f"Error: transaction is outside the {DISPUTE_WINDOW_DAYS}-day dispute window"
        accounts = get_dict_json(data['accounts'], 'account_id')
        account = accounts.get(txn.get('account_id'))
        if account is None:
            return "Error: account for this transaction not found"
        if str(account.get('customer_id')) != str(customer_id):
            return "Error: this transaction does not belong to the verified customer's account"
        amount = abs(float(txn.get('amount', 0)))
        dispute_id = 'dsp_' + ''.join(random.choices(string.digits, k=6))
        status = 'investigating' if amount >= INVESTIGATION_THRESHOLD else 'submitted'
        new_dispute = {
            'dispute_id': dispute_id,
            'txn_id': txn_id,
            'customer_id': customer_id,
            'reason': reason.strip(),
            'status': status,
            'opened_date': today().strftime('%Y-%m-%d'),
            'resolution': '',
        }
        if 'disputes' in data:
            disputes_df = data['disputes']
            disputes_df.loc[len(disputes_df)] = new_dispute
        txns_df = data['transactions']
        txns_df.loc[txns_df['txn_id'] == txn_id, 'status'] = 'disputed'
        txns_df.loc[txns_df['txn_id'] == txn_id, 'dispute_id'] = dispute_id
        result = {"status": "ok", "dispute": new_dispute}
        if amount < INVESTIGATION_THRESHOLD:
            result["provisional_credit_eta_business_days"] = 10
        else:
            result["note"] = "Large dispute: no provisional credit; goes to investigation. Escalate to a human agent."
        return json.dumps(result)

    @staticmethod
    def get_info() -> Dict[str, Any]:
        return {
            "type": "function",
            "function": {
                "name": "dispute_transaction",
                "description": "Open a dispute on a posted transaction. Only posted transactions within the 60-day window can be disputed, and only the account owner can dispute. Re-disputes are not allowed. Disputes of $2,500+ go to investigation without provisional credit and must be escalated.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "customer_id": {"type": "string", "description": "The verified primary customer id (must own the account)."},
                        "txn_id": {"type": "string", "description": "The transaction id to dispute."},
                        "reason": {"type": "string", "description": "Short description of why the transaction is being disputed (billing error, duplicate, service issue)."},
                    },
                    "required": ["customer_id", "txn_id", "reason"],
                },
            },
        }

dispute_transaction_schema = DisputeTransaction.get_info()
dispute_transaction = StructuredTool.from_function(
        func=DisputeTransaction.invoke,
        name=dispute_transaction_schema['function']["name"],
        description=dispute_transaction_schema['function']["description"],
    )
