from langchain_groq.chat_models import ChatGroq

llm = ChatGroq(
    model="openai/gpt-oss-20b",
    temperature=0
    )