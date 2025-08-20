# src/sts_layers/sentiment.py
from langchain.prompts import ChatPromptTemplate
from langchain_core.output_parsers import JsonOutputParser
from src.constants.llm import llm

class SentimentAnalyzer:
    def __init__(self):
        self.prompt = ChatPromptTemplate.from_template("""
        Analyze the sentiment of the following text.

        Text: "{input}"

        Return JSON strictly in this format:
        {{
            "sentiment": float   // value between 0 (negative) and 1 (positive)
        }}
        """)
        self.parser = JsonOutputParser()
        self.chain = self.prompt | llm | self.parser

    def score(self, text_input: str) -> float:
        """
        Runs the sentiment chain and extracts float score.
        """
        result = self.chain.invoke({"input": text_input})
        return float(result["sentiment"])
