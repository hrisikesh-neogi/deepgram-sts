from langchain_community.chat_message_histories import SQLChatMessageHistory
from langchain_core.messages import HumanMessage, AIMessage

class ChatHistoryManager:
    def __init__(self, db_url: str = "sqlite:///sqlite.db"):
        self.db_url = db_url

    def _get_history(self, session_id: str) -> SQLChatMessageHistory:
        """Internal helper to always use the same history store."""
        return SQLChatMessageHistory(session_id=session_id, connection=self.db_url)

    def add_user_message(self, session_id: str, message: str):
        """Add a user (human) message to history."""
        history = self._get_history(session_id)
        history.add_message(HumanMessage(content=message))

    def add_ai_message(self, session_id: str, message: str):
        """Add an AI (assistant) message to history."""
        history = self._get_history(session_id)
        history.add_message(AIMessage(content=message))

    def get_messages(self, session_id: str):
        """Fetch all stored messages for a given session id."""
        history = self._get_history(session_id)
        return history.messages
