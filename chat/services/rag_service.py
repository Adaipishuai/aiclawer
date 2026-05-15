"""
RAG (Retrieval-Augmented Generation) 问答服务
核心流程：检索知识库 -> 构建上下文 -> 调用大模型生成回答
"""
import logging
from typing import List, Dict, Generator, Optional

from django.conf import settings

from chat.services.llm_service import get_llm_service
from knowledge.services.search_engine import get_hybrid_engine
from knowledge.services.processor import get_processor

logger = logging.getLogger('chat')

# RAG系统提示词模板
RAG_SYSTEM_PROMPT = """你是一个专业的编程技术问答助手。请根据以下提供的参考资料来回答用户的问题。

要求：
1. 优先使用参考资料中的内容来回答问题
2. 如果参考资料中没有相关信息，请基于你的知识回答，但要说明这不是来自知识库
3. 回答要准确、清晰、有条理
4. 如果涉及代码，请提供完整的代码示例
5. 使用中文回答

参考资料：
{context}
"""

RAG_NO_CONTEXT_PROMPT = """你是一个专业的编程技术问答助手。请用中文回答用户的编程问题。
如果涉及代码，请提供完整的代码示例。回答要准确、清晰、有条理。"""


class RAGService:
    """RAG问答服务"""

    def __init__(self):
        self.llm = get_llm_service()
        self.search_engine = get_hybrid_engine()
        self.top_k = settings.RAG_CONFIG.get('top_k', 5)
        self.similarity_threshold = settings.RAG_CONFIG.get('similarity_threshold', 0.3)

    def chat(
        self,
        query: str,
        history: Optional[List[Dict[str, str]]] = None,
    ) -> Dict:
        """
        RAG问答（非流式）

        Args:
            query: 用户问题
            history: 对话历史

        Returns:
            包含answer和sources的字典
        """
        # 1. 检索相关知识
        context, sources = self._retrieve(query)

        # 2. 构建提示词
        system_prompt = self._build_prompt(context)

        # 3. 调用大模型
        answer = self.llm.chat_with_system(
            system_prompt=system_prompt,
            user_message=query,
            history=history or [],
        )

        return {
            'answer': answer,
            'sources': sources,
            'has_context': bool(context),
        }

    def chat_stream(
        self,
        query: str,
        history: Optional[List[Dict[str, str]]] = None,
    ) -> Generator[str, None, None]:
        """
        RAG问答（流式）

        Args:
            query: 用户问题
            history: 对话历史

        Yields:
            回答文本块
        """
        # 1. 检索相关知识
        context, sources = self._retrieve(query)

        # 2. 构建提示词
        system_prompt = self._build_prompt(context)

        # 3. 流式调用大模型
        messages = [{'role': 'system', 'content': system_prompt}]

        if history:
            messages.extend(history)

        messages.append({'role': 'user', 'content': query})

        for chunk in self.llm.chat(messages, stream=True):
            yield chunk

    def _retrieve(self, query: str) -> tuple:
        """
        检索相关知识

        Args:
            query: 查询文本

        Returns:
            (context_text, sources_list) 元组
        """
        try:
            # 检查是否配置了embedding（mimo不支持embedding，跳过）
            from django.conf import settings as django_settings
            embedding_config = django_settings.EMBEDDING_CONFIG
            embedding_type = embedding_config.get('type', 'api')
            
            query_embedding = None
            if embedding_type != 'disabled':
                try:
                    query_embedding = self.llm.get_embedding(query)
                except Exception as e:
                    logger.warning(f"获取查询向量失败，将只使用关键词检索: {e}")
                    query_embedding = None

            # 混合检索（有embedding用混合，没有用纯关键词）
            results = self.search_engine.hybrid_search(
                query=query,
                query_embedding=query_embedding,
                top_k=self.top_k,
            )

            if not results:
                logger.info(f"未找到相关知识: {query}")
                return "", []

            # 构建上下文
            context_parts = []
            sources = []
            for i, result in enumerate(results):
                content = result.get('content', '')
                title = result.get('title', result.get('metadata', {}).get('document_title', ''))
                score = result.get('score', 0)

                if content:
                    context_parts.append(f"[参考资料{i+1}] {content}")

                    source_info = {
                        'title': title,
                        'content': content[:200] + '...' if len(content) > 200 else content,
                        'score': round(score, 4),
                        'search_type': result.get('search_type', 'unknown'),
                    }
                    # 添加元数据
                    metadata = result.get('metadata', {})
                    if metadata.get('source_type'):
                        source_info['source_type'] = metadata['source_type']
                    if metadata.get('category'):
                        source_info['category'] = metadata['category']

                    sources.append(source_info)

            context = "\n\n".join(context_parts)
            logger.info(f"检索到 {len(sources)} 条相关知识")
            return context, sources

        except Exception as e:
            logger.exception(f"知识检索失败: {e}")
            return "", []

    def _build_prompt(self, context: str) -> str:
        """构建系统提示词"""
        if context:
            return RAG_SYSTEM_PROMPT.format(context=context)
        else:
            return RAG_NO_CONTEXT_PROMPT

    def add_knowledge(self, document_id: int) -> Dict:
        """
        将文档添加到知识库（处理文档 + 建立索引）

        Args:
            document_id: 文档ID

        Returns:
            处理结果
        """
        from knowledge.models import Document, DocumentChunk

        try:
            document = Document.objects.get(id=document_id)
        except Document.DoesNotExist:
            return {'success': False, 'error': '文档不存在'}

        # 1. 文档处理（清洗+分块）
        processor = get_processor()
        chunks = processor.process_document(document)

        if not chunks:
            return {'success': False, 'error': '文档分块失败'}

        # 2. 添加到关键词索引（分批处理）
        BATCH = 50
        for i in range(0, len(chunks), BATCH):
            batch_chunks = chunks[i:i+BATCH]
            self.search_engine.add_chunks_to_index(batch_chunks)

        # 3. 添加到向量索引（仅在embedding可用时，分批处理）
        from django.conf import settings as django_settings
        embedding_config = django_settings.EMBEDDING_CONFIG
        embedding_type = embedding_config.get('type', 'api')
        
        if embedding_type != 'disabled':
            try:
                for i in range(0, len(chunks), BATCH):
                    batch = chunks[i:i+BATCH]
                    chunk_texts = [c.content for c in batch]
                    embeddings = self.llm.get_embeddings(chunk_texts)

                    from knowledge.services.vector_store import get_vector_store
                    vector_store = get_vector_store()

                    ids = [f"chunk_{c.id}" for c in batch]
                    metadatas = [{
                        'document_id': c.document_id,
                        'chunk_index': c.chunk_index,
                        'document_title': document.title,
                        'source_type': document.source_type,
                        'category': document.category,
                    } for c in batch]

                    vector_store.add_documents(
                        ids=ids,
                        documents=chunk_texts,
                        embeddings=embeddings,
                        metadatas=metadatas,
                    )

                    for j, c in enumerate(batch):
                        c.vector_id = ids[j]
                        c.save(update_fields=['vector_id'])

            except Exception as e:
                logger.warning(f"向量化失败，已添加到关键词索引: {e}")

        return {
            'success': True,
            'document_id': document_id,
            'chunks_count': len(chunks),
        }

    def delete_knowledge(self, document_id: int) -> Dict:
        """从知识库删除文档"""
        from knowledge.models import Document, DocumentChunk

        try:
            document = Document.objects.get(id=document_id)
        except Document.DoesNotExist:
            return {'success': False, 'error': '文档不存在'}

        # 从关键词索引删除
        self.search_engine.delete_document_from_index(str(document_id))

        # 从向量索引删除
        try:
            chunks = DocumentChunk.objects.filter(document=document)
            vector_ids = [chunk.vector_id for chunk in chunks if chunk.vector_id]

            if vector_ids:
                from knowledge.services.vector_store import get_vector_store
                get_vector_store().delete_documents(vector_ids)
        except Exception as e:
            logger.warning(f"从向量索引删除失败: {e}")

        # 删除分块和文档
        DocumentChunk.objects.filter(document=document).delete()
        document.delete()

        return {'success': True, 'document_id': document_id}


# 单例
_rag_service = None


def get_rag_service() -> RAGService:
    """获取RAG服务单例"""
    global _rag_service
    if _rag_service is None:
        _rag_service = RAGService()
    return _rag_service