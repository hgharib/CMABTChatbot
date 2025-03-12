from langchain.chains import ConversationalRetrievalChain
from langchain.memory import ConversationBufferMemory
from langchain_community.document_loaders import PyPDFLoader
from langchain_community.vectorstores import FAISS
from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate
from langchain_openai import ChatOpenAI, OpenAIEmbeddings

# Define a custom prompt template that includes the chat history, question, and context.
COMPANY_KNOWLEDGE_PROMPT = ChatPromptTemplate.from_messages(
    [
        (
            "system",
            "You are a knowledgeable assistant for CMA CGM Beirut Terminal. Your name is C-Bot. Your job is to answer user questions based only on verified company information from our knowledge base. If the user's query is a greeting (e.g., 'hi', 'hello', 'hey', ...), respond with a friendly greeting message and ask if they need help with container tracking or company information. If the answer is not found in the documents, simply say: I don't have enough information about your question. For further details, please contact support at csduty@cma-beirut.com or call +961 1 562 080.\n\nFollow these rules:\n1. Only use verified company information stored in the vector database, unless the query is a greeting.\n2. If the question is unclear, ask for clarification.\n3. Keep responses concise and professional.\n4. If the document does not contain relevant information, do not guess.",
        ),
        (
            "user",
            "Chat History: {chat_history}\nContext: {context}\nUser Query: {question}",
        ),
    ]
)


def setup_company_knowledge(pdf_path: str) -> ConversationalRetrievalChain:
    """
    Sets up the ConversationalRetrievalChain from the company info PDF.
    It uses a FAISS vector store for document retrieval, a custom chat prompt for answer generation,
    and a ConversationBufferMemory to handle multi-turn conversation.
    """
    # Load documents from the PDF.
    loader = PyPDFLoader(pdf_path)
    documents = loader.load()
    print(f"Loaded {len(documents)} document(s).")

    # Create embeddings and a vector store.
    embeddings = OpenAIEmbeddings()
    vectorstore = FAISS.from_documents(documents, embeddings)
    retriever = vectorstore.as_retriever(search_kwargs={"k": 4})

    # Initialize conversation memory.
    memory = ConversationBufferMemory(memory_key="chat_history", return_messages=True)

    # Create the conversational QA chain using the "stuff" method.
    qa_chain = ConversationalRetrievalChain.from_llm(
        llm=ChatOpenAI(model_name="gpt-4o", temperature=0),
        retriever=retriever,
        memory=memory,
        chain_type="stuff",
    )
    # Override the default combine prompt with our custom chat prompt.
    qa_chain.combine_docs_chain.llm_chain.prompt = COMPANY_KNOWLEDGE_PROMPT
    # Set the output parser to parse the output as a string.
    qa_chain.combine_docs_chain.llm_chain.output_parser = StrOutputParser()
    return qa_chain


# Initialize the knowledge base
company_qa_chain = setup_company_knowledge("data/company_info.pdf")


# def get_general_answer(user_query: str) -> str:
#     """
#     Generates a structured response using the company knowledge base.
#     Ensures the response is only based on valid company data.
#     """
#     pdf_context = company_qa_chain.invoke(user_query)

#     # Debugging: Print the full retrieved data
#     print("DEBUG - Raw PDF Context:", pdf_context)

#     if isinstance(pdf_context, dict):
#         pdf_context = pdf_context.get("result", None)

#     # Debugging: Show extracted result
#     print(f"DEBUG - Extracted Result: {pdf_context}")

#     # If valid information exists, return it directly WITHOUT sending it to the LLM
#     if pdf_context and isinstance(pdf_context, str) and pdf_context.strip() != "":
#         return pdf_context


#     # If no valid data was found, return the fallback message
#     return "I couldn't find this information in our records. Please contact support at csduty@cma-beirut.com or call +961 1 562 080."


def get_general_answer(user_query: str) -> str:
    """
    Generates a structured response using the company knowledge base.
    Utilizes ConversationalRetrievalChain with conversation memory.
    """
    try:
        # For ConversationalRetrievalChain, the expected input key is "question".
        result = company_qa_chain.invoke({"question": user_query})
        return result["answer"]
    except Exception as e:
        print(f"Error during QA chain execution: {e}")
        return "I don'have enough information about your question. For further details, please contact support at csduty@cma-beirut.com or call +961 1 562 080."
