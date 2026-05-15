"""
向量数据库服务 - ChromaDB
"""
import logging
from typing import List, Dict, Optional, Tuple

import chromadb
from chromadb.config import Settings as ChromaSettings
from django.conf import settings

logger = logging.getLogger('knowledge')


class VectorStore:
    """ChromaDB向量存储服务"""

    def __init__(self):
        chroma_config = settings.CHROMA_CONFIG
        self.persist_dir = chroma_config['persist_dir']
        self.collection_name = chroma_config['collection_name']

        # 初始化ChromaDB客户端
        self.client = chromadb.PersistentClient(
            path=self.persist_dir,
            settings=ChromaSettings(
                anonymized_telemetry=False,
                allow_reset=True,
            )
        )

        # 获取或创建集合
        self.collection = self.client.get_or_create_collection(
            name=self.collection_name,
            metadata={"hnsw:space": "cosine"}
        )

        logger.info(f"ChromaDB初始化完成, 集合: {self.collection_name}, "
                    f"当前文档数: {self.collection.count()}")

    def add_documents(
        self,
        ids: List[str],
        documents: List[str],
        embeddings: List[List[float]],
        metadatas: Optional[List[Dict]] = None,
    ) -> bool:
        """
        添加文档到向量库

        Args:
            ids: 文档ID列表
            documents: 文档文本列表
            embeddings: 向量列表
            metadatas: 元数据列表

        Returns:
            是否成功
        """
        try:
            self.collection.add(
                ids=ids,
                documents=documents,
                embeddings=embeddings,
                metadatas=metadatas or [{}] * len(ids),
            )
            logger.info(f"成功添加 {len(ids)} 个文档到向量库")
            return True
        except Exception as e:
            logger.exception(f"添加文档到向量库失败: {e}")
            return False

    def delete_documents(self, ids: List[str]) -> bool:
        """
        从向量库删除文档

        Args:
            ids: 文档ID列表

        Returns:
            是否成功
        """
        try:
            self.collection.delete(ids=ids)
            logger.info(f"成功从向量库删除 {len(ids)} 个文档")
            return True
        except Exception as e:
            logger.exception(f"从向量库删除文档失败: {e}")
            return False

    def delete_by_metadata(self, where: Dict) -> bool:
        """根据元数据删除"""
        try:
            self.collection.delete(where=where)
            return True
        except Exception as e:
            logger.exception(f"按元数据删除失败: {e}")
            return False

    def search(
        self,
        query_embedding: List[float],
        top_k: int = 5,
        where: Optional[Dict] = None,
    ) -> List[Dict]:
        """
        向量相似度搜索

        Args:
            query_embedding: 查询向量
            top_k: 返回结果数量
            where: 元数据过滤条件

        Returns:
            搜索结果列表
        """
        try:
            kwargs = {
                'query_embeddings': [query_embedding],
                'n_results': top_k,
            }
            if where:
                kwargs['where'] = where

            results = self.collection.query(**kwargs)

            # 整理结果
            search_results = []
            if results and results['ids'] and len(results['ids']) > 0:
                for i in range(len(results['ids'][0])):
                    result = {
                        'id': results['ids'][0][i],
                        'document': results['documents'][0][i] if results['documents'] else '',
                        'distance': results['distances'][0][i] if results['distances'] else 0,
                        'metadata': results['metadatas'][0][i] if results['metadatas'] else {},
                    }
                    # 将距离转换为相似度 (cosine distance -> similarity)
                    result['score'] = 1 - result['distance']
                    search_results.append(result)

            return search_results

        except Exception as e:
            logger.exception(f"向量搜索失败: {e}")
            return []

    def get_count(self) -> int:
        """获取向量库中的文档数量"""
        return self.collection.count()

    def reset(self) -> bool:
        """重置向量库"""
        try:
            self.client.delete_collection(self.collection_name)
            self.collection = self.client.get_or_create_collection(
                name=self.collection_name,
                metadata={"hnsw:space": "cosine"}
            )
            logger.info("向量库已重置")
            return True
        except Exception as e:
            logger.exception(f"重置向量库失败: {e}")
            return False


# 单例
_vector_store = None


def get_vector_store() -> VectorStore:
    """获取向量存储单例"""
    global _vector_store
    if _vector_store is None:
        _vector_store = VectorStore()
    return _vector_store