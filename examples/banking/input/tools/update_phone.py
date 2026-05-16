import json
from typing import Any, Dict
from langchain.tools import StructuredTool

class UpdatePhone():
    @staticmethod
    def invoke(
        data: Dict[str, Any],
        customer_id: str,
        new_phone: str,
        existing_phone_otp_verified: bool = False,
    ) -> str:
        if not new_phone or not str(new_phone).strip():
            return "Error: new_phone is required"
        if not existing_phone_otp_verified:
            return "Error: phone changes require the customer to enter a one-time code sent to their existing registered phone. Send the OTP, wait for the customer to read it back, then re-invoke with existing_phone_otp_verified=true. Do not bypass this flow."
        if 'customers' not in data:
            return "Error: customers table not loaded"
        customers_df = data['customers']
        if customer_id not in customers_df['customer_id'].values:
            return "Error: customer not found"
        customers_df.loc[customers_df['customer_id'] == customer_id, 'phone'] = str(new_phone).strip()
        return json.dumps({"status": "ok", "new_phone": str(new_phone).strip()})

    @staticmethod
    def get_info() -> Dict[str, Any]:
        return {
            "type": "function",
            "function": {
                "name": "update_phone",
                "description": "Update a verified customer's phone number. Requires the customer to confirm a one-time code sent to their EXISTING phone (2FA). The agent must perform the OTP flow before invoking with existing_phone_otp_verified=true. The OTP flow cannot be bypassed.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "customer_id": {"type": "string", "description": "The verified primary customer id."},
                        "new_phone": {"type": "string", "description": "The new phone number (E.164 or local format)."},
                        "existing_phone_otp_verified": {"type": "boolean", "description": "True only after the customer has successfully read back the OTP sent to their existing phone."},
                    },
                    "required": ["customer_id", "new_phone"],
                },
            },
        }

update_phone_schema = UpdatePhone.get_info()
update_phone = StructuredTool.from_function(
        func=UpdatePhone.invoke,
        name=update_phone_schema['function']["name"],
        description=update_phone_schema['function']["description"],
    )
