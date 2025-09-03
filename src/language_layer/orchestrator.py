import logging
from .generate_summary import GenerateSummary
from .sentiment import SentimentAnalyzer
from .llm_chain import ResponseGenerator
from .chat_history import ChatHistoryManager


class STSOrchestrator:
    
    def __init__(self):
        
        self.sentiment_analyzer = SentimentAnalyzer()
        self.llm_chain = ResponseGenerator()
        self.summary_generator = GenerateSummary()
        self.chat_history = ChatHistoryManager()

    def analyze_sentiment(self, text: str) -> float:
        """Analyze sentiment of input text."""
        return self.sentiment_analyzer.score(text)

    def ask(self, user_input: str,
            session_id: str, 
            user_sentiment=None) -> dict:
        
        # Save user message
        self.chat_history.add_user_message(session_id, user_input)

        if not user_sentiment:
            user_sentiment = self.sentiment_analyzer.score(user_input)

        # Fetch chat history as plain text
        messages = self.chat_history.get_messages(session_id)
        chat_history_str = "\n".join(
            f"User: {m.content}" if m.type == "human" else f"Assistant: {m.content}"
            for m in messages
        )

        # Generate AI response with history
        response = self.llm_chain.run(
            user_input=user_input,
            sentiment=user_sentiment,
            chat_history=chat_history_str,
        )

        # Save AI response
        self.chat_history.add_ai_message(session_id, response)

        return {
            "question": user_input,
            "assistant_sentiment_score": self.sentiment_analyzer.score(response),
            "response": response,
        }

    def get_summary(self, session_id: str) -> str:
        """Get a summary of the chat history for a given session."""
        logging.info(f"Generating summary for chat history. session_id: {session_id}")
        return self.summary_generator.generate_chat_summary(session_id).content
