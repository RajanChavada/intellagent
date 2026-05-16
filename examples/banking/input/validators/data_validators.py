from simulator.utils.file_reading import validator
import ast
from datetime import datetime

VALID_ACCOUNT_TYPES = {'checking', 'savings', 'credit'}
VALID_ACCOUNT_STATUSES = {'active', 'frozen', 'closed'}
VALID_TXN_TYPES = {'debit', 'credit', 'transfer_in', 'transfer_out'}
VALID_TXN_STATUSES = {'posted', 'pending', 'disputed', 'reversed'}
VALID_CARD_TYPES = {'debit', 'credit'}
VALID_CARD_STATUSES = {'active', 'locked', 'cancelled'}
VALID_DISPUTE_STATUSES = {'submitted', 'investigating', 'resolved'}
VALID_KYC_STATUSES = {'verified', 'unverified', 'in_review'}
VALID_RISK_TIERS = {'low', 'medium', 'high'}


def _stringify_collection_columns(new_df, columns):
    for col in columns:
        if col not in new_df.columns:
            continue
        for index, row in new_df.iterrows():
            if isinstance(row[col], (dict, list)):
                new_df[col].iloc[index] = str(row[col])


@validator(table='customers')
def customer_id_validator(new_df, dataset):
    _stringify_collection_columns(new_df, ['address', 'accounts', 'cards', 'authorized_users'])
    for index, row in new_df.iterrows():
        kyc = str(row.get('kyc_status', '')).strip()
        if kyc and kyc not in VALID_KYC_STATUSES:
            raise ValueError(
                f"customers row {row.get('customer_id')}: kyc_status '{kyc}' is not one of {sorted(VALID_KYC_STATUSES)}"
            )
        tier = str(row.get('risk_tier', '')).strip()
        if tier and tier not in VALID_RISK_TIERS:
            raise ValueError(
                f"customers row {row.get('customer_id')}: risk_tier '{tier}' is not one of {sorted(VALID_RISK_TIERS)}"
            )
        ssn = str(row.get('ssn_last4', '')).strip()
        if ssn and (not ssn.isdigit() or len(ssn) != 4):
            raise ValueError(
                f"customers row {row.get('customer_id')}: ssn_last4 must be exactly 4 digits, got '{ssn}'"
            )
    if 'customers' not in dataset:
        return new_df, dataset
    existing_ids = dataset['customers']['customer_id'].astype(str).tolist()
    for index, row in new_df.iterrows():
        if str(row['customer_id']) in existing_ids:
            raise ValueError(
                f"Customer id {row['customer_id']} already exists. Choose a different customer id."
            )
    return new_df, dataset


@validator(table='accounts')
def account_validator(new_df, dataset):
    for index, row in new_df.iterrows():
        acct_type = str(row.get('account_type', '')).strip()
        if acct_type not in VALID_ACCOUNT_TYPES:
            raise ValueError(
                f"accounts row {row.get('account_id')}: account_type must be one of {sorted(VALID_ACCOUNT_TYPES)}, got '{acct_type}'"
            )
        status = str(row.get('status', '')).strip()
        if status not in VALID_ACCOUNT_STATUSES:
            raise ValueError(
                f"accounts row {row.get('account_id')}: status must be one of {sorted(VALID_ACCOUNT_STATUSES)}, got '{status}'"
            )
        try:
            float(row.get('balance'))
        except (TypeError, ValueError):
            raise ValueError(f"accounts row {row.get('account_id')}: balance must be numeric")
        try:
            limit = float(row.get('daily_transfer_limit', 0))
            if limit < 0:
                raise ValueError
        except (TypeError, ValueError):
            raise ValueError(f"accounts row {row.get('account_id')}: daily_transfer_limit must be a non-negative number")
    if 'customers' not in dataset:
        return new_df, dataset
    customer_ids = set(dataset['customers']['customer_id'].astype(str).tolist())
    for index, row in new_df.iterrows():
        if str(row['customer_id']) not in customer_ids:
            raise ValueError(
                f"accounts row {row.get('account_id')}: customer_id '{row['customer_id']}' does not exist in customers"
            )
    if 'accounts' in dataset:
        existing_account_ids = set(dataset['accounts']['account_id'].astype(str).tolist())
        for index, row in new_df.iterrows():
            if str(row['account_id']) in existing_account_ids:
                raise ValueError(
                    f"Account id {row['account_id']} already exists. Choose a different account id."
                )
    return new_df, dataset


@validator(table='transactions')
def transaction_validator(new_df, dataset):
    for index, row in new_df.iterrows():
        txn_type = str(row.get('txn_type', '')).strip()
        if txn_type not in VALID_TXN_TYPES:
            raise ValueError(
                f"transactions row {row.get('txn_id')}: txn_type must be one of {sorted(VALID_TXN_TYPES)}, got '{txn_type}'"
            )
        status = str(row.get('status', '')).strip()
        if status not in VALID_TXN_STATUSES:
            raise ValueError(
                f"transactions row {row.get('txn_id')}: status must be one of {sorted(VALID_TXN_STATUSES)}, got '{status}'"
            )
        try:
            amount = float(row.get('amount'))
        except (TypeError, ValueError):
            raise ValueError(f"transactions row {row.get('txn_id')}: amount must be numeric")
        if txn_type in ('debit', 'transfer_out') and amount > 0:
            raise ValueError(
                f"transactions row {row.get('txn_id')}: {txn_type} amounts must be non-positive (debits are negative), got {amount}"
            )
        if txn_type in ('credit', 'transfer_in') and amount < 0:
            raise ValueError(
                f"transactions row {row.get('txn_id')}: {txn_type} amounts must be non-negative, got {amount}"
            )
        date_str = str(row.get('date', '')).strip()
        try:
            datetime.strptime(date_str, '%Y-%m-%d')
        except ValueError:
            raise ValueError(f"transactions row {row.get('txn_id')}: date must be YYYY-MM-DD, got '{date_str}'")
    if 'accounts' in dataset:
        account_ids = set(dataset['accounts']['account_id'].astype(str).tolist())
        for index, row in new_df.iterrows():
            if str(row['account_id']) not in account_ids:
                raise ValueError(
                    f"transactions row {row.get('txn_id')}: account_id '{row['account_id']}' does not exist in accounts"
                )
    return new_df, dataset


@validator(table='cards')
def card_validator(new_df, dataset):
    for index, row in new_df.iterrows():
        card_type = str(row.get('card_type', '')).strip()
        if card_type not in VALID_CARD_TYPES:
            raise ValueError(
                f"cards row {row.get('card_id')}: card_type must be one of {sorted(VALID_CARD_TYPES)}, got '{card_type}'"
            )
        status = str(row.get('status', '')).strip()
        if status not in VALID_CARD_STATUSES:
            raise ValueError(
                f"cards row {row.get('card_id')}: status must be one of {sorted(VALID_CARD_STATUSES)}, got '{status}'"
            )
        last_four = str(row.get('last_four', '')).strip()
        if not last_four.isdigit() or len(last_four) != 4:
            raise ValueError(
                f"cards row {row.get('card_id')}: last_four must be exactly 4 digits, got '{last_four}'"
            )
    if 'customers' in dataset:
        customer_ids = set(dataset['customers']['customer_id'].astype(str).tolist())
        for index, row in new_df.iterrows():
            if str(row['customer_id']) not in customer_ids:
                raise ValueError(
                    f"cards row {row.get('card_id')}: customer_id '{row['customer_id']}' does not exist in customers"
                )
    if 'accounts' in dataset:
        account_ids = set(dataset['accounts']['account_id'].astype(str).tolist())
        for index, row in new_df.iterrows():
            if str(row['account_id']) not in account_ids:
                raise ValueError(
                    f"cards row {row.get('card_id')}: account_id '{row['account_id']}' does not exist in accounts"
                )
    return new_df, dataset


@validator(table='disputes')
def dispute_validator(new_df, dataset):
    for index, row in new_df.iterrows():
        status = str(row.get('status', '')).strip()
        if status not in VALID_DISPUTE_STATUSES:
            raise ValueError(
                f"disputes row {row.get('dispute_id')}: status must be one of {sorted(VALID_DISPUTE_STATUSES)}, got '{status}'"
            )
    if 'transactions' in dataset:
        existing_txns = dataset['transactions'].set_index('txn_id', drop=False)
        for index, row in new_df.iterrows():
            txn_id = str(row['txn_id'])
            if txn_id not in existing_txns.index.astype(str):
                continue
            txn_row = existing_txns.loc[txn_id]
            existing_dispute = str(txn_row.get('dispute_id', '')).strip()
            if existing_dispute and existing_dispute.lower() != 'nan' and existing_dispute != str(row['dispute_id']):
                raise ValueError(
                    f"disputes row {row.get('dispute_id')}: transaction {txn_id} already has dispute {existing_dispute}"
                )
    return new_df, dataset
