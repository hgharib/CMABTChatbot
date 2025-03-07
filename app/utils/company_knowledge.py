from langchain.chains import RetrievalQA
from langchain.document_loaders import PyPDFLoader
from langchain.embeddings.openai import OpenAIEmbeddings
from langchain.vectorstores import FAISS
from langchain_openai import ChatOpenAI, OpenAI

from app.utils.bot_prompt import BOT_PROMPT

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
        llm=OpenAI(temperature=0),
        chain_type="stuff",
        retriever=retriever,
        return_source_documents=False,
    )
    return qa_chain


# Initialize the knowledge base
company_qa_chain = setup_company_knowledge("data/company_info.pdf")


def get_general_answer(user_query: str) -> str:
    """
    Generates a general response using the company knowledge base.
    """
    pdf_context = company_qa_chain.invoke(user_query)

    # Extract only the answer text if the response is a dictionary
    if isinstance(pdf_context, dict):
        pdf_context = pdf_context.get(
            "result", ""
        )  # Change "result" based on actual key used

    if not pdf_context or pdf_context.strip() == "":
        pdf_context = "No relevant info found in the company documents."

    print(pdf_context)  # Debugging: Check the actual structure of the response

    prompt = BOT_PROMPT.format(context=pdf_context, question=user_query)
    response = llm.invoke(prompt)
    return response.content
