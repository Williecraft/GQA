#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""FastMCP tool for NCHU paper upload Q&A with dense retrieval."""

from __future__ import annotations

import json
import math
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional

import requests
from dotenv import load_dotenv
from mcp.server.fastmcp import FastMCP


@dataclass
class Document:
    """Represents a Q&A document."""

    id: str
    category: str
    question: str
    answer: str
    note: str


@dataclass
class RetrievalResult:
    """Represents a retrieval result."""

    document: Document
    score: float
    rank: int


class EmbeddingProvider:
    """Provides embeddings for text using an external API."""

    def __init__(self, api_url: str, timeout: int = 30):
        """
        Args:
            api_url: URL of the embedding API.
            timeout: Request timeout in seconds.

        Raises:
            EnvironmentError: If api_url is empty.
        """
        if not api_url:
            raise EnvironmentError("請設定 EMBEDDING_API_URL")
        self.api_url = api_url
        self.timeout = timeout

    def get_embedding(self, text: str) -> List[float]:
        """Get embedding for a given text.

        Args:
            text: Input text.

        Returns:
            Embedding vector as a list of floats.

        Raises:
            ValueError: If response cannot be parsed.
        """
        headers = {"accept": "application/json",
                   "Content-Type": "application/json"}
        response = requests.post(
            self.api_url, headers=headers, json={"inputs": text}, timeout=self.timeout
        )
        response.raise_for_status()
        result = response.json()
        if isinstance(result, list) and result:
            return result[0] if isinstance(result[0], list) else result
        raise ValueError(f"無法解析 embedding 回應：{result}")


class DenseRetriever:
    """Dense vector-based document retriever."""

    def __init__(self, embedding_provider: EmbeddingProvider):
        """
        Args:
            embedding_provider: Instance of EmbeddingProvider.
        """
        self.embedding_provider = embedding_provider
        self.documents: List[Document] = []
        self.document_embeddings: List[List[float]] = []

    def add_documents(self, docs: List[Document]):
        """Add documents and compute embeddings.

        Args:
            docs: List of Document objects.
        """
        self.documents = docs
        self.document_embeddings = []

        for doc in docs:
            text = f"{doc.category} {doc.question}"
            try:
                embedding = self.embedding_provider.get_embedding(text)
                self.document_embeddings.append(embedding)
            except Exception:
                self.document_embeddings.append([0.0] * 768)

    @staticmethod
    def _cosine_similarity(a: List[float], b: List[float]) -> float:
        """Compute cosine similarity between two vectors."""
        if not a or not b or len(a) != len(b):
            return 0.0
        dot_product = sum(x * y for x, y in zip(a, b))
        norm_a = math.sqrt(sum(x * x for x in a))
        norm_b = math.sqrt(sum(y * y for y in b))
        if norm_a == 0 or norm_b == 0:
            return 0.0
        return dot_product / (norm_a * norm_b)

    def retrieve(
        self, query: str, top_k: int = 5, category: Optional[str] = None
    ) -> List[RetrievalResult]:
        """Retrieve top_k relevant documents for a query.

        Args:
            query: Query string.
            top_k: Number of results to return.
            category: Optional category filter.

        Returns:
            List of RetrievalResult objects.
        """
        if not self.documents:
            return []

        query_embedding = self.embedding_provider.get_embedding(query)

        scores = []
        for i, (doc, doc_emb) in enumerate(
            zip(self.documents, self.document_embeddings)
        ):
            if category and doc.category != category:
                continue
            score = self._cosine_similarity(query_embedding, doc_emb)
            scores.append((i, score))

        scores.sort(key=lambda x: x[1], reverse=True)

        return [
            RetrievalResult(
                document=self.documents[idx], score=score, rank=rank + 1)
            for rank, (idx, score) in enumerate(scores[:top_k])
        ]


class PaperUploadQAManager:
    """Manager for NCHU paper upload Q&A data."""

    def __init__(self, embedding_api_url: str):
        """
        Initialize the paper upload Q&A manager.

        Args:
            embedding_api_url: URL of the embedding API.
        """
        self.parent_dir = Path(__file__).parent.parent
        self.data_file_path = self.parent_dir / "data/library/nchu_paper_upload_qa.json"
        self.raw_data: Dict = {}
        self.categories: List[str] = []
        self.documents: List[Document] = []

        self.embedding_provider = EmbeddingProvider(api_url=embedding_api_url)
        self.retriever = DenseRetriever(self.embedding_provider)

        self.load_data()

    def load_data(self) -> bool:
        """Load Q&A data from JSON file.

        Returns:
            bool: True if data loaded successfully, False otherwise.
        """
        try:
            if self.data_file_path.exists():
                with open(self.data_file_path, "r", encoding="utf-8") as f:
                    self.raw_data = json.load(f)

                self.categories = list(self.raw_data.keys())
                self._build_documents()

                print(
                    f"✓ Loaded paper upload Q&A: {len(self.documents)} questions")
                return True
            else:
                print(f"✗ Data file not found: {self.data_file_path}")
                return False
        except Exception as e:
            print(f"✗ Failed to load data: {e}")
            return False

    def _build_documents(self):
        """Build document list from raw data."""
        self.documents = []
        doc_id = 0

        for category, questions in self.raw_data.items():
            for question, qa_data in questions.items():
                doc = Document(
                    id=str(doc_id),
                    category=category,
                    question=question.strip(),
                    answer=qa_data.get("解答", ""),
                    note=qa_data.get("備註", ""),
                )
                self.documents.append(doc)
                doc_id += 1

        self.retriever.add_documents(self.documents)

    def list_categories(self) -> Dict[str, Any]:
        """List all Q&A categories.

        Returns:
            Dict[str, Any]: Dictionary containing categories list.
        """
        category_stats = []
        for category in self.categories:
            question_count = len(self.raw_data.get(category, {}))
            category_stats.append({
                "category": category,
                "question_count": question_count
            })

        return {
            "total_categories": len(self.categories),
            "categories": category_stats
        }

    def search_qa(
        self, query: str, top_k: int = 5, category: Optional[str] = None
    ) -> Dict[str, Any]:
        """Search Q&A using dense retrieval.

        Args:
            query: Search query.
            top_k: Number of results to return (1-10).
            category: Optional category to filter by.

        Returns:
            Dict[str, Any]: Search results with Q&A content.
        """
        top_k = max(1, min(10, top_k))

        if category and category not in self.categories:
            return {
                "error": f"找不到類別：{category}",
                "available_categories": self.categories
            }

        results = self.retriever.retrieve(
            query, top_k=top_k, category=category)

        return {
            "query": query,
            "category_filter": category,
            "results": [
                {
                    "rank": r.rank,
                    "score": round(r.score, 4),
                    "category": r.document.category,
                    "question": r.document.question,
                    "answer": r.document.answer,
                    "note": r.document.note if r.document.note else None,
                }
                for r in results
            ],
            "total_documents": len(self.documents),
        }

    def get_category_questions(self, category: str) -> Dict[str, Any]:
        """Get all questions in a specific category.

        Args:
            category: Category name.

        Returns:
            Dict[str, Any]: All Q&A items in the category.
        """
        if category not in self.categories:
            return {
                "error": f"找不到類別：{category}",
                "available_categories": self.categories
            }

        questions = self.raw_data.get(category, {})
        qa_list = []

        for question, qa_data in questions.items():
            qa_list.append({
                "question": question.strip(),
                "answer": qa_data.get("解答", ""),
                "note": qa_data.get("備註", "") or None,
            })

        return {
            "category": category,
            "total_questions": len(qa_list),
            "questions": qa_list
        }

    def get_stats(self) -> Dict[str, Any]:
        """Get statistics of the Q&A dataset.

        Returns:
            Dict[str, Any]: Dictionary containing dataset statistics.
        """
        return {
            "total_categories": len(self.categories),
            "total_questions": len(self.documents),
            "categories": self.categories
        }


# Load environment variables
BASE_DIR = Path(__file__).resolve().parent
PARENT_DIR = BASE_DIR.parent
load_dotenv(PARENT_DIR / ".env")

EMBEDDING_API_URL = os.getenv("EMBEDDING_API_URL", "")

# Initialize manager
manager = PaperUploadQAManager(embedding_api_url=EMBEDDING_API_URL)
mcp = FastMCP("nchu_paper_upload_qa")


@mcp.tool()
def nchu_paper_upload_qa_search(
    query: str, top_k: int = 5, category: Optional[str] = None
) -> str:
    """
    Search NCHU paper upload Q&A using semantic search.

    Uses dense retrieval to find relevant Q&A items about paper upload,
    thesis submission, authorization, formatting, and related topics.

    Args:
        query: Search query (e.g., "論文上傳截止日期", "授權書怎麼下載")
        top_k: Number of results to return (1-10, default: 5)
        category: Optional category filter (e.g., "上傳期限", "授權書", "撰寫格式")

    Example:
        paper_upload_qa_search("論文格式規定", top_k=3)
        paper_upload_qa_search("授權書", category="授權書")
    """
    try:
        result = manager.search_qa(query, top_k=top_k, category=category)
        return json.dumps(result, ensure_ascii=False, indent=2)
    except Exception as e:
        return json.dumps({"error": str(e)}, ensure_ascii=False, indent=2)


@mcp.tool()
def nchu_paper_upload_qa_list_categories() -> str:
    """
    List all Q&A categories for paper upload.

    Returns all available categories such as: 上傳期限, 授權書, 撰寫格式,
    論文上傳, 論文裝訂, 離校手續, etc.
    """
    try:
        result = manager.list_categories()
        return json.dumps(result, ensure_ascii=False, indent=2)
    except Exception as e:
        return json.dumps({"error": str(e)}, ensure_ascii=False, indent=2)


@mcp.tool()
def nchu_paper_upload_qa_get_category(category: str) -> str:
    """
    Get all Q&A items in a specific category.

    Args:
        category: Category name (e.g., "上傳期限", "授權書", "撰寫格式")
    """
    try:
        result = manager.get_category_questions(category)
        return json.dumps(result, ensure_ascii=False, indent=2)
    except Exception as e:
        return json.dumps({"error": str(e)}, ensure_ascii=False, indent=2)


@mcp.tool()
def nchu_paper_upload_qa_stats() -> str:
    """Get statistics of the paper upload Q&A dataset."""
    try:
        result = manager.get_stats()
        return json.dumps(result, ensure_ascii=False, indent=2)
    except Exception as e:
        return json.dumps({"error": str(e)}, ensure_ascii=False, indent=2)


if __name__ == "__main__":
    mcp.run(transport="stdio")
