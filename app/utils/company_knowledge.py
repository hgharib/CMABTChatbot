import logging
import os

from dotenv import load_dotenv
from langchain.prompts import PromptTemplate
from langchain.text_splitter import RecursiveCharacterTextSplitter
from langchain_community.document_loaders import PyPDFLoader
from langchain_community.vectorstores import FAISS
from langchain_openai import OpenAIEmbeddings

from app.utils.prompt_rules import SCOPE_AND_ACCURACY_RULES

# Load environment variables
load_dotenv()

# Configure logging
logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)

# Define the path to the company PDF

# Define the prompt template for company knowledge retrieval
COMPANY_KNOWLEDGE_PROMPT = PromptTemplate(
    template="""You are a helpful assistant for CMA Beirut Terminal.
    Your name is CMA BT Virtual Assistant.
    You have been provided with information about the company from its official documents.

"""
    + SCOPE_AND_ACCURACY_RULES
    + """

    Use the following pieces of context to answer the question at the end.
    If you don't know the answer, just say you don't know. DO NOT try to make up an answer.
    Always be thorough and comprehensive in your responses when the information is available.

    {context}

    Question: {question}
    Answer in the same language as the question:""",
    input_variables=["context", "question"],
)


class CompanyKnowledge:
    """Singleton class for handling company knowledge retrieval."""

    _instance = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super(CompanyKnowledge, cls).__new__(cls)
            cls._instance._initialized = False
        return cls._instance

    def __init__(self):
        if not self._initialized:
            self.retriever = None
            self.setup_knowledge()
            self._initialized = True

    def setup_knowledge(self) -> None:
        """Setup the knowledge base from the company PDF."""
        try:
            if os.path.exists("faiss_index") and os.path.isdir("faiss_index"):
                # logger.info("Loading existing FAISS vector store...")
                embeddings = OpenAIEmbeddings()
                # Safe to set as index files are generated internally from trusted PDFs.
                vector_store = FAISS.load_local(
                    "faiss_index", embeddings, allow_dangerous_deserialization=True
                )
            else:
                COMPANY_PDF_PATH = os.getenv(
                    "COMPANY_PDF_PATH", "data/company_info.pdf"
                )
                # logger.info("Creating new FAISS vector store from PDF...")
                # Load and split PDF
                loader = PyPDFLoader(COMPANY_PDF_PATH)
                documents = loader.load()

                text_splitter = RecursiveCharacterTextSplitter(
                    chunk_size=800,  # Smaller chunks for better precision
                    chunk_overlap=200,
                )
                splits = text_splitter.split_documents(documents)

                # Create FAISS vector store
                embeddings = OpenAIEmbeddings()
                vector_store = FAISS.from_documents(splits, embeddings)

                # Save the vector store
                os.makedirs("faiss_index", exist_ok=True)
                vector_store.save_local("faiss_index")

            # Create a retriever with increased k value for more context
            self.retriever = vector_store.as_retriever(
                search_type="similarity",
                search_kwargs={
                    "k": 8
                },  # Increased from 5 to 8 for more comprehensive context
            )

            logger.info("Company knowledge setup complete.")

        except Exception as e:
            logger.error(f"Error setting up company knowledge: {e}")
            raise

    def generate_answer(self, question: str) -> str:
        """Generate an answer to a company-related question using the configured provider."""
        from app.services.llm_provider import chat_complete, get_provider

        try:
            if not self.retriever:
                return "I'm sorry, I don't have access to company information at the moment."

            # Retrieve the most relevant chunks, then answer from them.
            documents = self.retriever.invoke(question)
            context = "\n\n".join(doc.page_content for doc in documents)

            prompt = COMPANY_KNOWLEDGE_PROMPT.format(
                context=context, question=question
            )

            return chat_complete(
                messages=[{"role": "user", "content": prompt}],
                size="main",
                provider=get_provider(),
                temperature=0,  # answer strictly from retrieved documents
            )

        except Exception as e:
            logger.error(f"Error generating company knowledge answer: {e}")
            return "I'm sorry, I couldn't retrieve that information right now."


# Create singleton instance
company_knowledge = CompanyKnowledge()
