import time
import secrets

def generate_session_id():
    timestamp = int(time.time())
    random_part = secrets.token_hex(4)
    return f"test_{timestamp}_{random_part}"


SESSION_ID = generate_session_id()