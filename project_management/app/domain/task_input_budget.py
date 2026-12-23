"""Budget escaped task JSON without changing canonical source bytes or identities."""
import json


def escaped_task_size(value):
    # The admitted runtime canonicalizes JSON with ASCII escapes. Keep this pure
    # budget calculation separate from source/capture hashing and UTF-8 citations.
    return len(json.dumps(value, ensure_ascii=True, allow_nan=False,
                          sort_keys=True, separators=(',', ':')).encode('utf-8'))
