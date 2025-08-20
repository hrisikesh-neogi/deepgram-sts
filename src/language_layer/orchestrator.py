# src/sts_layers/orchestrator.py
from .sentiment import SentimentAnalyzer
from .llm_chain import ResponseGenerator

class STSOrchestrator:
    def __init__(self):
        self.sentiment_analyzer = SentimentAnalyzer()
        self.llm_chain = ResponseGenerator()


    def analyze_sentiment(self, text: str) -> float:
        """Analyze sentiment of input text."""
        return self.sentiment_analyzer.score(text)

    def ask(self, user_input: str,
            user_sentiment = None) -> dict:

        if not user_sentiment:
            print("\n<---> went to loop.. <--->\n")
            user_sentiment = self.sentiment_analyzer.score(user_input)

        response = self.llm_chain.run(user_input, user_sentiment)

        return {
            "question": user_input,
            "assistant_sentiment_score": self.sentiment_analyzer.score(response),
            "response": response,
        }


