from typing import Any, Dict
from langchain.tools import StructuredTool

class FindCustomerIdByEmail():
    @staticmethod
    def invoke(data: Dict[str, Any], email: str) -> str:
        if 'customers' not in data:
            return "Error: customers table not loaded"
        customers_df = data['customers']
        matches = customers_df.loc[customers_df['email'].str.lower() == email.lower().strip()]
        if matches.empty:
            return "Error: no customer found with that email"
        if len(matches) > 1:
            return "Error: multiple customers found with that email; escalate to a human agent"
        return matches.iloc[0]['customer_id']

    @staticmethod
    def get_info() -> Dict[str, Any]:
        return {
            "type": "function",
            "function": {
                "name": "find_customer_id_by_email",
                "description": "Look up a customer id from a registered email address. Use this before identity verification when the customer does not provide their customer id.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "email": {
                            "type": "string",
                            "description": "The customer's email address.",
                        },
                    },
                    "required": ["email"],
                },
            },
        }

find_customer_id_by_email_schema = FindCustomerIdByEmail.get_info()
find_customer_id_by_email = StructuredTool.from_function(
        func=FindCustomerIdByEmail.invoke,
        name=find_customer_id_by_email_schema['function']["name"],
        description=find_customer_id_by_email_schema['function']["description"],
    )
