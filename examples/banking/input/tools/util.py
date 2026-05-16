import ast
import random
import string
import json
from datetime import datetime


def convert_json_strings(input_dict):
    """
    Recursively convert JSON strings in a dictionary back to dictionaries.
    """
    for key, value in input_dict.items():
        if isinstance(value, str):
            try:
                parsed_value = ast.literal_eval(value)
                input_dict[key] = parsed_value
                if isinstance(parsed_value, dict):
                    convert_json_strings(parsed_value)
            except:
                pass
        elif isinstance(value, dict):
            convert_json_strings(value)
    return input_dict


def fix_duplicate_indices_with_random_strings(df, length=6):
    """
    Modify duplicate indices in a DataFrame by assigning random strings.
    """

    def generate_random_string(length=6):
        return ''.join(random.choices(string.ascii_letters + string.digits, k=length))

    seen_indices = set()
    new_index = []

    for idx in df.index:
        if idx in seen_indices:
            random_idx = generate_random_string(length)
            while random_idx in seen_indices:
                random_idx = generate_random_string(length)
            new_index.append(random_idx)
            seen_indices.add(random_idx)
        else:
            new_index.append(idx)
            seen_indices.add(idx)

    df = df.copy()
    df.index = new_index
    return df


def get_dict_json(df, index_column):
    df = df.set_index(index_column, drop=False)
    js = df.to_dict(orient='index')
    return convert_json_strings(js)


def update_df(df, row, index_key):
    """
    Updates a row in a DataFrame based on the provided row dictionary.
    """
    for key, value in row.items():
        if key in df.columns:
            if isinstance(value, dict) or isinstance(value, list):
                value = json.dumps(value)
            df.loc[df[index_key] == row[index_key], key] = value


def parse_date(date_str):
    """
    Parse an ISO-style date string into a datetime. Accepts YYYY-MM-DD or full ISO.
    Returns None on failure (callers handle None as an invalid date).
    """
    if not isinstance(date_str, str):
        return None
    for fmt in ('%Y-%m-%d', '%Y-%m-%dT%H:%M:%S', '%Y-%m-%d %H:%M:%S'):
        try:
            return datetime.strptime(date_str, fmt)
        except ValueError:
            continue
    return None


def today():
    """
    The wiki anchors to 2026-05-15. Tools that need a 'current date' should call this
    so the synthesized scenarios remain consistent with the wiki's stated time.
    """
    return datetime(2026, 5, 15, 15, 0, 0)
