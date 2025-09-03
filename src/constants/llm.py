from langchain_groq.chat_models import ChatGroq


MODEL_NAME = "openai/gpt-oss-20b"
llm = ChatGroq(
    model=MODEL_NAME,
    temperature=0
    )