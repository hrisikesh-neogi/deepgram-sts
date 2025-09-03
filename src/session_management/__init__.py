import uuid
from fastapi import Request, Response

SESSION_COOKIE_NAME = "session_id"

def get_or_create_session_id(request: Request, response: Response) -> str:
    session_id = request.cookies.get(SESSION_COOKIE_NAME)
    if not session_id:
        session_id = str(uuid.uuid4())
        response.set_cookie(
            key=SESSION_COOKIE_NAME,
            value=session_id,
            httponly=True,
            max_age=60 * 60 * 24 * 7,  # 1 week
        )
    return session_id
