# src/sts_layers/sentiment.py
from langchain.prompts import ChatPromptTemplate
from langchain_core.output_parsers import JsonOutputParser
from src.constants.llm import llm

class SentimentAnalyzer:
    def __init__(self):
        self.prompt = ChatPromptTemplate.from_template("""
        Analyze the sentiment of the following text.

        Text: "{user_input}"

        Return JSON strictly in this format:
        {{
            "sentiment": float   // value between 0 (negative) and 1 (positive)
        }}
        """)
        self.parser = JsonOutputParser()
        self.chain = self.prompt | llm | self.parser

    def score(self, user_input: str) -> float:
        """
        Runs the sentiment chain and extracts float score.
        """
        result = self.chain.invoke({"user_input": user_input})
        return float(result["sentiment"])
