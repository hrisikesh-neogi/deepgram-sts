from src.constants.llm import llm
from langchain.prompts import PromptTemplate

from src.language_layer.chat_history import ChatHistoryManager


class GenerateSummary:

    def __init__(self):

        self.chat_history_manager = ChatHistoryManager()


        self.conversation_summary_prompt = PromptTemplate(
            input_variables=["chat_history"],
            template="""
        You are an assistant that summarizes conversation histories.
        
        Conversation history:
        {chat_history}
        
        Task:
        Summarize the conversation in a clear and concise way, keeping the meaning intact.
        - Focus on the main points.
        - Exclude filler or greetings unless they are relevant to context.
        - Use a neutral and professional tone.
        
        Return only the summary.
        """,
        )

    def generate_chat_summary(self,
                              session_id: str) -> str:

        messages = self.chat_history_manager.get_messages(session_id)

        if not messages:
            return "No conversation history found for this session."

        # Convert messages to a readable text block
        history_text = "\n".join([f"{m.type.upper()}: {m.content}" for m in messages])

        # Ask LLM to summarize

        summary_chain = self.conversation_summary_prompt | llm
        summary = summary_chain.invoke(
            {"chat_history": history_text}
        )

        return summary