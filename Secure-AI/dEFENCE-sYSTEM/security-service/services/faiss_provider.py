import numpy as np
import faiss
from typing import List, Optional, Tuple

class FAISSEmbeddingSearchProvider:
    """
    Custom Embedding Search Provider for NeMo Guardrails using FAISS.
    Replaces Annoy to avoid Windows compilation issues.
    """
    def __init__(self, embedding_size: int = 384): # Default size for many sentence-transformers
        self.embedding_size = embedding_size
        self.index = faiss.IndexFlatL2(embedding_size)
        self.items = []

    async def add_item(self, item: dict):
        embedding = np.array(item["embedding"]).astype('float32')
        if embedding.shape[0] != self.embedding_size:
            # Re-initialize index if size mismatch
            self.embedding_size = embedding.shape[0]
            self.index = faiss.IndexFlatL2(self.embedding_size)
        
        self.index.add(np.expand_dims(embedding, axis=0))
        self.items.append(item)

    async def search(self, query_embedding: List[float], limit: int = 5) -> List[dict]:
        query_np = np.array(query_embedding).astype('float32')
        distances, indices = self.index.search(np.expand_dims(query_np, axis=0), limit)
        
        results = []
        for i, idx in enumerate(indices[0]):
            if idx != -1 and idx < len(self.items):
                item = self.items[idx].copy()
                item["distance"] = float(distances[0][i])
                results.append(item)
        return results
