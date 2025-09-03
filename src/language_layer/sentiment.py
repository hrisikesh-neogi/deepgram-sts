# src/sts_layers/sentiment.py
from langchain.prompts import ChatPromptTemplate
from langchain_core.output_parsers import JsonOutputParser
from src.constants.llm import llm
from src.language_layer.json_schemas import SentimentSchema


class SentimentAnalyzer:
    def __init__(self):
        self.prompt = ChatPromptTemplate.from_template("""
        Analyze the sentiment of the following text.

        Text: "{input}"

        
        """)
        self.sentiment_chain = self.prompt | llm.with_structured_output(SentimentSchema)

    def score(self, text_input: str) -> float:
        """
        Runs the sentiment chain and extracts float score.
        """
        result = self.sentiment_chain.invoke({"input": text_input})
        
        return float(result["sentiment"])
