"""LLM + retrieval utilities for answering questions over the vectorstore."""

from __future__ import annotations

from typing import Any, Dict

from dotenv import load_dotenv
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_core.vectorstores import VectorStore

# Ensure env vars (GOOGLE_API_KEY, etc.) are loaded
load_dotenv()


def answer_question(vectorstore: VectorStore, query: str) -> Dict[str, Any]:
    """Run a single QA query against the vectorstore and return answer + sources.

    This manually performs retrieval + LLM call instead of using `RetrievalQA`
    to keep compatibility with different LangChain versions.
    """
    # 1. Retrieve relevant documents
    retriever = vectorstore.as_retriever(search_kwargs={"k": 4})
    # Newer retrievers use `.invoke`, older ones use `.get_relevant_documents`
    if hasattr(retriever, "invoke"):
        docs = retriever.invoke(query)
    else:
        docs = retriever.get_relevant_documents(query)

    # 2. Build a simple context prompt from the documents
    context_parts = [d.page_content for d in docs]
    context = "\n\n".join(context_parts)

    prompt = (
        "You are an assistant answering questions based only on the provided context.\n\n"
        f"Context:\n{context}\n\n"
        f"Question: {query}\n\n"
        "Answer concisely and do not add information that is not supported by the context."
    )

    # 3. Call the Gemini chat model (use a cheaper, faster variant)
    llm = ChatGoogleGenerativeAI(
        model="gemini-2.5-flash-lite",
        temperature=0.2,
    )

    response = llm.invoke(prompt)
    answer = response.content if hasattr(response, "content") else str(response)

    return {
        "result": answer,
        "source_documents": docs,
    }
