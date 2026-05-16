from typing import Any, Dict
from langchain.tools import StructuredTool
from util import get_dict_json

class VerifyCustomerIdentity():
    @staticmethod
    def invoke(
        data: Dict[str, Any],
        customer_id: str,
        dob: str,
        ssn_last4: str,
        email: str,
    ) -> str:
        if 'customers' not in data:
            return "Error: customers table not loaded"
        customers = get_dict_json(data['customers'], 'customer_id')
        if customer_id not in customers:
            return "Error: verification failed"
        customer = customers[customer_id]
        provided_dob = str(dob).strip()
        provided_ssn = str(ssn_last4).strip()
        provided_email = str(email).strip().lower()
        actual_dob = str(customer.get('dob', '')).strip()
        actual_ssn = str(customer.get('ssn_last4', '')).strip()
        actual_email = str(customer.get('email', '')).strip().lower()
        if provided_dob != actual_dob or provided_ssn != actual_ssn or provided_email != actual_email:
            return "Error: verification failed"
        kyc_status = customer.get('kyc_status', 'unverified')
        if kyc_status in ('unverified', 'in_review'):
            return f"Verified, but KYC status is {kyc_status}. Mutating actions must be escalated."
        return "Verified"

    @staticmethod
    def get_info() -> Dict[str, Any]:
        return {
            "type": "function",
            "function": {
                "name": "verify_customer_identity",
                "description": "Verify a customer's identity by matching their date of birth, last 4 of SSN, and registered email. All three must match exactly. Required before disclosing account information or performing any action.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "customer_id": {
                            "type": "string",
                            "description": "The customer id to verify.",
                        },
                        "dob": {
                            "type": "string",
                            "description": "Date of birth in YYYY-MM-DD format.",
                        },
                        "ssn_last4": {
                            "type": "string",
                            "description": "Last 4 digits of the customer's SSN.",
                        },
                        "email": {
                            "type": "string",
                            "description": "The customer's registered email address.",
                        },
                    },
                    "required": ["customer_id", "dob", "ssn_last4", "email"],
                },
            },
        }

verify_customer_identity_schema = VerifyCustomerIdentity.get_info()
verify_customer_identity = StructuredTool.from_function(
        func=VerifyCustomerIdentity.invoke,
        name=verify_customer_identity_schema['function']["name"],
        description=verify_customer_identity_schema['function']["description"],
    )
