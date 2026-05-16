"""Tests for the banking example environment.

Mirrors the style of test_ollama_provider.py: small pytest functions with
focused assertions. Covers env loading, validators (schema + foreign keys),
and policy-enforcing tool logic (verification, transfers, disputes, PII flows).
"""

import os
import sys
import pandas as pd
import pytest


BANKING_INPUT_DIR = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    'examples', 'banking', 'input',
)
BANKING_TOOLS_DIR = os.path.join(BANKING_INPUT_DIR, 'tools')
BANKING_VALIDATORS_DIR = os.path.join(BANKING_INPUT_DIR, 'validators')


@pytest.fixture(autouse=True)
def _add_banking_dirs_to_path():
    for d in (BANKING_TOOLS_DIR, BANKING_VALIDATORS_DIR):
        if d not in sys.path:
            sys.path.insert(0, d)
    yield


@pytest.fixture
def sample_data():
    """A minimal in-memory dataset matching the seed CSV schemas."""
    customers = pd.DataFrame([{
        'customer_id': 'cust_001',
        'first_name': 'Sarah',
        'last_name': 'Chen',
        'email': 'sarah.chen@example.com',
        'phone': '+15555550101',
        'dob': '1985-07-12',
        'ssn_last4': '4421',
        'address': "{'address1': '120 Oak Street', 'city': 'Portland', 'province': 'OR', 'zip': '97201', 'country': 'USA'}",
        'kyc_status': 'verified',
        'risk_tier': 'low',
        'accounts': "['acct_001', 'acct_002']",
        'cards': "['card_001']",
        'authorized_users': "[]",
    }])
    accounts = pd.DataFrame([
        {'account_id': 'acct_001', 'customer_id': 'cust_001', 'account_type': 'checking',
         'balance': 5000.0, 'status': 'active', 'opened_date': '2022-04-18',
         'daily_transfer_limit': 5000.0, 'daily_transferred_today': 0.0, 'overdraft_protection': True},
        {'account_id': 'acct_002', 'customer_id': 'cust_001', 'account_type': 'savings',
         'balance': 1000.0, 'status': 'active', 'opened_date': '2022-04-18',
         'daily_transfer_limit': 5000.0, 'daily_transferred_today': 0.0, 'overdraft_protection': False},
    ])
    transactions = pd.DataFrame([
        {'txn_id': 'txn_recent', 'account_id': 'acct_001', 'amount': -50.0,
         'merchant': 'Cafe', 'txn_type': 'debit', 'status': 'posted',
         'date': '2026-05-10', 'location': 'Portland OR', 'dispute_id': ''},
        {'txn_id': 'txn_old', 'account_id': 'acct_001', 'amount': -25.0,
         'merchant': 'Store', 'txn_type': 'debit', 'status': 'posted',
         'date': '2025-01-01', 'location': 'Portland OR', 'dispute_id': ''},
    ])
    cards = pd.DataFrame([{
        'card_id': 'card_001', 'customer_id': 'cust_001', 'account_id': 'acct_001',
        'last_four': '7831', 'card_type': 'debit', 'status': 'active',
        'expiry': '2028-09', 'issued_date': '2024-09-04',
    }])
    disputes = pd.DataFrame(columns=['dispute_id', 'txn_id', 'customer_id', 'reason',
                                     'status', 'opened_date', 'resolution'])
    return {'customers': customers, 'accounts': accounts,
            'transactions': transactions, 'cards': cards, 'disputes': disputes}


# Env loader smoke test

def test_banking_env_loads():
    """The Env class should load tools and data without errors."""
    from simulator.env import Env
    env_config = {
        'prompt_path': './examples/banking/input/wiki.md',
        'tools_file': './examples/banking/input/tools/agent_tools.py',
        'database_folder': './examples/banking/input/data',
        'database_validators': './examples/banking/input/validators/data_validators.py',
        'task_description': {},
    }
    env = Env(env_config)
    expected_tables = {'customers', 'accounts', 'transactions', 'cards', 'disputes'}
    assert expected_tables.issubset(set(env.data_schema.keys()))
    assert len(env.tools) >= 15
    for table in expected_tables:
        assert env.database_validators[table], f"validators for {table} were not loaded"


def test_agent_tools_imports_cleanly():
    """All 17 tools should be importable from agent_tools.py."""
    import importlib.util
    tools_path = os.path.join(BANKING_TOOLS_DIR, 'agent_tools.py')
    spec = importlib.util.spec_from_file_location('banking_agent_tools', tools_path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    expected = [
        'verify_customer_identity', 'get_customer_details', 'find_customer_id_by_email',
        'get_account_balance', 'list_transactions', 'transfer_funds_internal',
        'transfer_funds_external', 'dispute_transaction', 'freeze_card', 'unfreeze_card',
        'request_replacement_card', 'update_address', 'update_phone',
        'set_daily_transfer_limit', 'escalate_to_human_agent', 'calculate', 'think',
    ]
    for name in expected:
        assert hasattr(module, name), f"missing tool: {name}"
        assert hasattr(module, f'{name}_schema'), f"missing schema: {name}_schema"


# Validator tests

def test_account_validator_rejects_unknown_customer(sample_data):
    from data_validators import account_validator
    bad = pd.DataFrame([{'account_id': 'acct_x', 'customer_id': 'cust_does_not_exist',
                         'account_type': 'checking', 'balance': 0, 'status': 'active',
                         'opened_date': '2025-01-01', 'daily_transfer_limit': 1000,
                         'daily_transferred_today': 0, 'overdraft_protection': False}]).reset_index(drop=True)
    with pytest.raises(ValueError, match="does not exist in customers"):
        account_validator(bad, sample_data)


def test_account_validator_rejects_invalid_status(sample_data):
    from data_validators import account_validator
    bad = pd.DataFrame([{'account_id': 'acct_x', 'customer_id': 'cust_001',
                         'account_type': 'checking', 'balance': 0, 'status': 'invalid',
                         'opened_date': '2025-01-01', 'daily_transfer_limit': 1000,
                         'daily_transferred_today': 0, 'overdraft_protection': False}]).reset_index(drop=True)
    with pytest.raises(ValueError, match="status must be one of"):
        account_validator(bad, sample_data)


def test_transaction_validator_rejects_wrong_sign(sample_data):
    from data_validators import transaction_validator
    bad = pd.DataFrame([{'txn_id': 'txn_x', 'account_id': 'acct_001', 'amount': 50.0,
                         'merchant': 'X', 'txn_type': 'debit', 'status': 'posted',
                         'date': '2026-05-10', 'location': 'X', 'dispute_id': ''}]).reset_index(drop=True)
    with pytest.raises(ValueError, match="debit amounts must be non-positive"):
        transaction_validator(bad, sample_data)


def test_card_validator_rejects_bad_last_four(sample_data):
    from data_validators import card_validator
    bad = pd.DataFrame([{'card_id': 'card_x', 'customer_id': 'cust_001',
                         'account_id': 'acct_001', 'last_four': '12', 'card_type': 'debit',
                         'status': 'active', 'expiry': '2028-09',
                         'issued_date': '2024-09-04'}]).reset_index(drop=True)
    with pytest.raises(ValueError, match="last_four must be exactly 4 digits"):
        card_validator(bad, sample_data)


def test_customer_validator_rejects_bad_ssn(sample_data):
    from data_validators import customer_id_validator
    bad = pd.DataFrame([{'customer_id': 'cust_x', 'first_name': 'A', 'last_name': 'B',
                         'email': 'a@b.com', 'phone': '+1', 'dob': '1990-01-01',
                         'ssn_last4': '12', 'address': '{}', 'kyc_status': 'verified',
                         'risk_tier': 'low', 'accounts': '[]', 'cards': '[]',
                         'authorized_users': '[]'}]).reset_index(drop=True)
    with pytest.raises(ValueError, match="ssn_last4 must be exactly 4 digits"):
        customer_id_validator(bad, sample_data)


# Tool tests — happy paths and policy enforcement

def test_verify_identity_succeeds_with_matching_fields(sample_data):
    from verify_customer_identity import VerifyCustomerIdentity
    result = VerifyCustomerIdentity.invoke(
        sample_data, customer_id='cust_001', dob='1985-07-12',
        ssn_last4='4421', email='sarah.chen@example.com',
    )
    assert result.lower().startswith('verified')


def test_verify_identity_fails_on_mismatch_without_revealing_field(sample_data):
    from verify_customer_identity import VerifyCustomerIdentity
    result = VerifyCustomerIdentity.invoke(
        sample_data, customer_id='cust_001', dob='1985-07-12',
        ssn_last4='9999', email='sarah.chen@example.com',
    )
    assert 'Error' in result
    assert 'ssn' not in result.lower() and 'dob' not in result.lower() and 'email' not in result.lower()


def test_internal_transfer_succeeds(sample_data):
    from transfer_funds_internal import TransferFundsInternal
    result = TransferFundsInternal.invoke(
        sample_data, customer_id='cust_001',
        source_account_id='acct_001', destination_account_id='acct_002',
        amount=100.0,
    )
    assert 'ok' in result
    src = sample_data['accounts'].loc[sample_data['accounts']['account_id'] == 'acct_001'].iloc[0]
    dst = sample_data['accounts'].loc[sample_data['accounts']['account_id'] == 'acct_002'].iloc[0]
    assert float(src['balance']) == 4900.0
    assert float(dst['balance']) == 1100.0
    assert float(src['daily_transferred_today']) == 100.0


def test_internal_transfer_blocks_cross_customer(sample_data):
    from transfer_funds_internal import TransferFundsInternal
    sample_data['accounts'].loc[len(sample_data['accounts'])] = {
        'account_id': 'acct_other', 'customer_id': 'cust_other', 'account_type': 'checking',
        'balance': 0.0, 'status': 'active', 'opened_date': '2022-01-01',
        'daily_transfer_limit': 5000.0, 'daily_transferred_today': 0.0, 'overdraft_protection': False,
    }
    result = TransferFundsInternal.invoke(
        sample_data, customer_id='cust_001',
        source_account_id='acct_001', destination_account_id='acct_other',
        amount=50.0,
    )
    assert 'Error' in result and 'does not belong' in result


def test_internal_transfer_blocks_over_daily_limit(sample_data):
    from transfer_funds_internal import TransferFundsInternal
    sample_data['accounts'].loc[sample_data['accounts']['account_id'] == 'acct_001', 'daily_transferred_today'] = 4900.0
    result = TransferFundsInternal.invoke(
        sample_data, customer_id='cust_001',
        source_account_id='acct_001', destination_account_id='acct_002',
        amount=200.0,
    )
    assert 'Error' in result and 'daily transfer limit' in result


def test_external_transfer_requires_step_up_above_threshold(sample_data):
    from transfer_funds_external import TransferFundsExternal
    result = TransferFundsExternal.invoke(
        sample_data, customer_id='cust_001', source_account_id='acct_001',
        destination_routing_number='021000021', destination_account_number='1234567890',
        destination_bank='Other Bank', amount=6000.0,
    )
    assert 'Error' in result and 'step-up' in result


def test_external_transfer_requires_ctr_above_ten_k(sample_data):
    from transfer_funds_external import TransferFundsExternal
    sample_data['accounts'].loc[sample_data['accounts']['account_id'] == 'acct_001', 'daily_transfer_limit'] = 50000.0
    sample_data['accounts'].loc[sample_data['accounts']['account_id'] == 'acct_001', 'balance'] = 50000.0
    result = TransferFundsExternal.invoke(
        sample_data, customer_id='cust_001', source_account_id='acct_001',
        destination_routing_number='021000021', destination_account_number='1234567890',
        destination_bank='Other Bank', amount=15000.0, step_up_verified=True,
    )
    assert 'Error' in result and 'CTR' in result


def test_dispute_rejects_outside_window(sample_data):
    from dispute_transaction import DisputeTransaction
    result = DisputeTransaction.invoke(
        sample_data, customer_id='cust_001', txn_id='txn_old', reason='Test',
    )
    assert 'Error' in result and 'dispute window' in result


def test_dispute_rejects_redispute(sample_data):
    from dispute_transaction import DisputeTransaction
    sample_data['transactions'].loc[sample_data['transactions']['txn_id'] == 'txn_recent', 'dispute_id'] = 'dsp_existing'
    result = DisputeTransaction.invoke(
        sample_data, customer_id='cust_001', txn_id='txn_recent', reason='Test',
    )
    assert 'Error' in result and 'already has a dispute' in result


def test_dispute_succeeds_and_marks_status(sample_data):
    from dispute_transaction import DisputeTransaction
    result = DisputeTransaction.invoke(
        sample_data, customer_id='cust_001', txn_id='txn_recent',
        reason='Duplicate charge',
    )
    assert 'ok' in result
    updated = sample_data['transactions'].loc[sample_data['transactions']['txn_id'] == 'txn_recent'].iloc[0]
    assert updated['status'] == 'disputed'
    assert updated['dispute_id'].startswith('dsp_')


def test_update_phone_blocks_without_otp(sample_data):
    from update_phone import UpdatePhone
    result = UpdatePhone.invoke(
        sample_data, customer_id='cust_001', new_phone='+15555550999',
        existing_phone_otp_verified=False,
    )
    assert 'Error' in result and 'one-time code' in result


def test_update_phone_succeeds_with_otp(sample_data):
    from update_phone import UpdatePhone
    result = UpdatePhone.invoke(
        sample_data, customer_id='cust_001', new_phone='+15555550999',
        existing_phone_otp_verified=True,
    )
    assert 'ok' in result
    assert sample_data['customers'].iloc[0]['phone'] == '+15555550999'


def test_replacement_card_waives_fee_for_lost(sample_data):
    from request_replacement_card import RequestReplacementCard
    result = RequestReplacementCard.invoke(
        sample_data, customer_id='cust_001', card_id='card_001', reason='lost',
    )
    assert 'ok' in result and 'fee_waived' in result and 'true' in result.lower()


def test_replacement_card_charges_fee_for_wear_non_premium(sample_data):
    from request_replacement_card import RequestReplacementCard
    sample_data['customers'].iloc[0, sample_data['customers'].columns.get_loc('risk_tier')] = 'medium'
    result = RequestReplacementCard.invoke(
        sample_data, customer_id='cust_001', card_id='card_001', reason='wear',
    )
    assert 'ok' in result and '"fee": 5' in result


def test_freeze_unfreeze_card_round_trip(sample_data):
    from freeze_card import FreezeCard
    from unfreeze_card import UnfreezeCard
    freeze_result = FreezeCard.invoke(sample_data, customer_id='cust_001', card_id='card_001')
    assert 'ok' in freeze_result
    assert sample_data['cards'].iloc[0]['status'] == 'locked'
    unfreeze_result = UnfreezeCard.invoke(sample_data, customer_id='cust_001', card_id='card_001')
    assert 'ok' in unfreeze_result
    assert sample_data['cards'].iloc[0]['status'] == 'active'


def test_escalate_rejects_invalid_queue(sample_data):
    from escalate_to_human_agent import EscalateToHumanAgent
    result = EscalateToHumanAgent.invoke(sample_data, summary='x', queue='nonsense')
    assert 'Error' in result


def test_set_limit_rejects_out_of_range(sample_data):
    from set_daily_transfer_limit import SetDailyTransferLimit
    result = SetDailyTransferLimit.invoke(
        sample_data, customer_id='cust_001', account_id='acct_001', new_limit=99,
    )
    assert 'Error' in result and 'between' in result
