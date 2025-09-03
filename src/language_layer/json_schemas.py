from typing import Optional

from typing_extensions import Annotated, TypedDict


# TypedDict
class LLMResponseSchema(TypedDict):
    """Response to the user"""
    response: Annotated[str, ..., "Response to the user"]


# TypedDict
class SentimentSchema(TypedDict):
    """Give sentiment score"""
    sentiment: Annotated[float,..., "value between 0 (negative) and 1 (positive)"]
