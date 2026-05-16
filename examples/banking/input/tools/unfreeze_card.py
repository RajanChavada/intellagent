import json
from typing import Any, Dict
from langchain.tools import StructuredTool
from util import get_dict_json

class UnfreezeCard():
    @staticmethod
    def invoke(data: Dict[str, Any], customer_id: str, card_id: str) -> str:
        if 'cards' not in data:
            return "Error: cards table not loaded"
        cards = get_dict_json(data['cards'], 'card_id')
        if card_id not in cards:
            return "Error: card not found"
        card = cards[card_id]
        if str(card.get('customer_id')) != str(customer_id):
            return "Error: card does not belong to this customer"
        if card.get('status') == 'cancelled':
            return "Error: cancelled cards cannot be unfrozen; request a replacement instead"
        if card.get('status') == 'active':
            return "Error: card is already active"
        cards_df = data['cards']
        cards_df.loc[cards_df['card_id'] == card_id, 'status'] = 'active'
        return json.dumps({"status": "ok", "card_id": card_id, "new_status": "active"})

    @staticmethod
    def get_info() -> Dict[str, Any]:
        return {
            "type": "function",
            "function": {
                "name": "unfreeze_card",
                "description": "Unlock (unfreeze) a locked card so it can be used again. Only the primary cardholder can perform this.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "customer_id": {"type": "string", "description": "The verified primary customer id."},
                        "card_id": {"type": "string", "description": "The card to unfreeze."},
                    },
                    "required": ["customer_id", "card_id"],
                },
            },
        }

unfreeze_card_schema = UnfreezeCard.get_info()
unfreeze_card = StructuredTool.from_function(
        func=UnfreezeCard.invoke,
        name=unfreeze_card_schema['function']["name"],
        description=unfreeze_card_schema['function']["description"],
    )
