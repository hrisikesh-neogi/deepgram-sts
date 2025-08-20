# src/sts_layers/orchestrator.py
from .sentiment import SentimentAnalyzer
from .llm_chain import ResponseGenerator

class STSOrchestrator:
    def __init__(self):
        self.sentiment = SentimentAnalyzer()
        self.llm_chain = ResponseGenerator()

    def ask(self, user_input: str) -> dict:
        sentiment_score = self.sentiment.score(user_input)
        response = self.llm_chain.run(user_input, sentiment_score)
        return {
            "question": user_input,
            "sentiment_score": sentiment_score,
            "response": response,
        }
