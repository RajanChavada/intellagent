import json
from typing import Any, Dict
from langchain.tools import StructuredTool
from util import get_dict_json

class FreezeCard():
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
            return "Error: card is already cancelled"
        if card.get('status') == 'locked':
            return "Error: card is already locked"
        cards_df = data['cards']
        cards_df.loc[cards_df['card_id'] == card_id, 'status'] = 'locked'
        return json.dumps({"status": "ok", "card_id": card_id, "new_status": "locked"})

    @staticmethod
    def get_info() -> Dict[str, Any]:
        return {
            "type": "function",
            "function": {
                "name": "freeze_card",
                "description": "Lock (freeze) a card so it cannot be used. Only the primary cardholder can freeze their own cards.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "customer_id": {"type": "string", "description": "The verified primary customer id."},
                        "card_id": {"type": "string", "description": "The card to freeze."},
                    },
                    "required": ["customer_id", "card_id"],
                },
            },
        }

freeze_card_schema = FreezeCard.get_info()
freeze_card = StructuredTool.from_function(
        func=FreezeCard.invoke,
        name=freeze_card_schema['function']["name"],
        description=freeze_card_schema['function']["description"],
    )
