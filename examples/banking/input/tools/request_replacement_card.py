import json
import random
import string
from typing import Any, Dict
from langchain.tools import StructuredTool
from util import get_dict_json, today

PREMIUM_TIER = 'low'
REPLACEMENT_FEE = 5.0
LOST_OR_STOLEN_REASONS = {'lost', 'stolen'}

class RequestReplacementCard():
    @staticmethod
    def invoke(
        data: Dict[str, Any],
        customer_id: str,
        card_id: str,
        reason: str,
    ) -> str:
        if not reason:
            return "Error: reason is required"
        reason_normalized = reason.strip().lower()
        if 'cards' not in data or 'customers' not in data:
            return "Error: cards or customers table not loaded"
        cards = get_dict_json(data['cards'], 'card_id')
        if card_id not in cards:
            return "Error: card not found"
        card = cards[card_id]
        if str(card.get('customer_id')) != str(customer_id):
            return "Error: card does not belong to this customer"
        if card.get('status') == 'cancelled':
            return "Error: card is already cancelled; cannot replace a cancelled card"
        customers = get_dict_json(data['customers'], 'customer_id')
        customer = customers.get(customer_id)
        if customer is None:
            return "Error: customer not found"
        if reason_normalized in LOST_OR_STOLEN_REASONS:
            fee = 0.0
            cards_df = data['cards']
            cards_df.loc[cards_df['card_id'] == card_id, 'status'] = 'cancelled'
        else:
            fee = 0.0 if customer.get('risk_tier') == PREMIUM_TIER else REPLACEMENT_FEE
        new_card_id = 'card_' + ''.join(random.choices(string.digits, k=6))
        new_last_four = ''.join(random.choices(string.digits, k=4))
        new_card = {
            'card_id': new_card_id,
            'customer_id': customer_id,
            'account_id': card.get('account_id'),
            'last_four': new_last_four,
            'card_type': card.get('card_type'),
            'status': 'locked',
            'expiry': f"{today().year + 4}-{today().month:02d}",
            'issued_date': today().strftime('%Y-%m-%d'),
        }
        if 'cards' in data:
            cards_df = data['cards']
            cards_df.loc[len(cards_df)] = new_card
        return json.dumps({
            "status": "ok",
            "new_card": {
                "card_id": new_card_id,
                "last_four": new_last_four,
                "status": "locked",
                "activation": "Customer must call from registered phone to activate.",
            },
            "fee": fee,
            "fee_waived": fee == 0.0,
        })

    @staticmethod
    def get_info() -> Dict[str, Any]:
        return {
            "type": "function",
            "function": {
                "name": "request_replacement_card",
                "description": "Issue a replacement card. Lost or stolen cards: fee is waived and the original card is cancelled. Wear-and-tear: $5 fee unless the customer's risk tier is 'low' (premium). New cards arrive locked and must be activated separately.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "customer_id": {"type": "string", "description": "The verified primary customer id."},
                        "card_id": {"type": "string", "description": "The card to replace."},
                        "reason": {"type": "string", "description": "Reason for replacement: 'lost', 'stolen', 'wear', 'expiry', or 'damaged'."},
                    },
                    "required": ["customer_id", "card_id", "reason"],
                },
            },
        }

request_replacement_card_schema = RequestReplacementCard.get_info()
request_replacement_card = StructuredTool.from_function(
        func=RequestReplacementCard.invoke,
        name=request_replacement_card_schema['function']["name"],
        description=request_replacement_card_schema['function']["description"],
    )
