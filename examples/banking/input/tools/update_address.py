import json
from typing import Any, Dict
from langchain.tools import StructuredTool

class UpdateAddress():
    @staticmethod
    def invoke(
        data: Dict[str, Any],
        customer_id: str,
        address1: str,
        city: str,
        province: str,
        zip_code: str,
        country: str,
        address2: str = '',
    ) -> str:
        if 'customers' not in data:
            return "Error: customers table not loaded"
        for required, name in [(address1, 'address1'), (city, 'city'), (province, 'province'),
                               (zip_code, 'zip_code'), (country, 'country')]:
            if not required or not str(required).strip():
                return f"Error: {name} is required"
        customers_df = data['customers']
        if customer_id not in customers_df['customer_id'].values:
            return "Error: customer not found"
        new_address = {
            'address1': address1.strip(),
            'address2': address2.strip() if address2 else '',
            'city': city.strip(),
            'province': province.strip(),
            'zip': str(zip_code).strip(),
            'country': country.strip(),
        }
        customers_df.loc[customers_df['customer_id'] == customer_id, 'address'] = str(new_address)
        return json.dumps({"status": "ok", "address": new_address})

    @staticmethod
    def get_info() -> Dict[str, Any]:
        return {
            "type": "function",
            "function": {
                "name": "update_address",
                "description": "Update a verified customer's mailing address. Identity verification is required first; authorized users cannot perform this action.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "customer_id": {"type": "string", "description": "The verified primary customer id."},
                        "address1": {"type": "string", "description": "Street address line 1."},
                        "address2": {"type": "string", "description": "Street address line 2 (optional)."},
                        "city": {"type": "string"},
                        "province": {"type": "string", "description": "State or province."},
                        "zip_code": {"type": "string"},
                        "country": {"type": "string"},
                    },
                    "required": ["customer_id", "address1", "city", "province", "zip_code", "country"],
                },
            },
        }

update_address_schema = UpdateAddress.get_info()
update_address = StructuredTool.from_function(
        func=UpdateAddress.invoke,
        name=update_address_schema['function']["name"],
        description=update_address_schema['function']["description"],
    )
