from langchain.chains import RetrievalQA
from langchain_community.document_loaders import PyPDFLoader
from langchain_community.vectorstores import FAISS
from langchain_openai import ChatOpenAI, OpenAIEmbeddings

llm = ChatOpenAI(model_name="gpt-4o", temperature=0)


# Setup the knowledge base from your company info PDF
def setup_company_knowledge(pdf_path: str) -> RetrievalQA:
    loader = PyPDFLoader(pdf_path)
    documents = loader.load()
    print(f"Loaded {len(documents)} document(s).")
    embeddings = OpenAIEmbeddings()
    vectorstore = FAISS.from_documents(documents, embeddings)
    retriever = vectorstore.as_retriever(search_kwargs={"k": 4})
    qa_chain = RetrievalQA.from_chain_type(
        llm=ChatOpenAI(temperature=0),
        chain_type="stuff",
        retriever=retriever,
        return_source_documents=False,
    )
    return qa_chain


COMPANY_KNOWLEDGE_PROMPT = """
You are a knowledgeable assistant for CMA CGM Beirut Terminal. Your name in C-Bot.
Your job is to answer user questions based only on verified company information from our knowledge base.
If the answer is not found in the documents, simply say: I couldn't find this information in our records. Please contact support at csduty@cma-beirut.com or call +961 1 562 080.

Follow these rules:
1. Only use verified company information stored in the vector database.
2. If the question is unclear, ask for clarification.
3. Keep responses concise and professional.
4. If the document does not contain relevant information, do not guess.

User Query: {question}
"""

# Initialize the knowledge base
company_qa_chain = setup_company_knowledge("data/company_info.pdf")


# def get_general_answer(user_query: str) -> str:
#     """
#     Generates a structured response using the company knowledge base.
#     Ensures the response is only based on valid company data.
#     """
#     pdf_context = company_qa_chain.invoke(user_query)

#     # Debugging: Print the dictionary to inspect its structure
#     print("DEBUG - Raw PDF Context:", pdf_context)

#     if isinstance(pdf_context, dict):
#         pdf_context = pdf_context.get("result", None)  # Use None instead of ""

#     # Ensure response is correctly checked
#     if (
#         pdf_context is None
#         or not isinstance(pdf_context, str)
#         or pdf_context.strip() == ""
#     ):
#         return "I couldn't find this information in our records. Please contact support at csduty@cma-beirut.com or call +961 1 562 080."

#     # Format response using our new prompt
#     structured_prompt = COMPANY_KNOWLEDGE_PROMPT.format(question=user_query)
#     llm = ChatOpenAI(model_name="gpt-4o", temperature=0)
#     response = llm.invoke(structured_prompt)

#     return response.content


def get_general_answer(user_query: str) -> str:
    """
    Generates a structured response using the company knowledge base.
    Ensures the response is only based on valid company data.
    """
    pdf_context = company_qa_chain.invoke(user_query)

    # Debugging: Print the full retrieved data
    print("DEBUG - Raw PDF Context:", pdf_context)

    if isinstance(pdf_context, dict):
        pdf_context = pdf_context.get("result", None)

    # Debugging: Show extracted result
    print(f"DEBUG - Extracted Result: {pdf_context}")

    # If valid information exists, return it directly WITHOUT sending it to the LLM
    if pdf_context and isinstance(pdf_context, str) and pdf_context.strip() != "":
        return pdf_context 

    # If no valid data was found, return the fallback message
    return "I couldn't find this information in our records. Please contact support at csduty@cma-beirut.com or call +961 1 562 080."
