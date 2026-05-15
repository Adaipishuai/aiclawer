"""
混合检索引擎 - Whoosh全文检索 + ChromaDB向量检索
支持关键词检索、语义检索、混合检索
"""
import os
import time
import logging
from typing import List, Dict, Optional

from django.conf import settings

from whoosh.index import create_in, open_dir, exists_in
from whoosh.fields import Schema, TEXT, ID, STORED, KEYWORD
from whoosh.qparser import MultifieldParser, OrGroup
from whoosh.analysis import StemmingAnalyzer, StandardAnalyzer

from knowledge.models import DocumentChunk, SearchLog

logger = logging.getLogger('knowledge')

# Whoosh中文分词支持
try:
    import jieba
    from whoosh.analysis import Tokenizer, Token

    class JiebaTokenizer(Tokenizer):
        """基于jieba的中文分词器"""

        def __call__(self, value, positions=False, chars=False, keeporiginal=False,
                     removestops=True, start_pos=0, start_char=0, tokenize=True,
                     mode='', **kwargs):
            t = Token(positions, chars, removestops=removestops)
            seg_list = jieba.cut(value)
            pos = start_pos
            for w in seg_list:
                w = w.strip()
                if w:
                    t.text = w
                    t.pos = pos
                    t.startchar = start_char
                    t.endchar = start_char + len(w)
                    yield t
                    pos += 1
                    start_char += len(w)

    HAS_JIEBA = True
except ImportError:
    HAS_JIEBA = False
    logger.warning("jieba未安装，将使用标准分词器，中文检索效果可能不佳。请运行: pip install jieba")


class WhooshSearchEngine:
    """Whoosh全文检索引擎"""

    SCHEMA = Schema(
        chunk_id=ID(stored=True, unique=True),
        doc_id=ID(stored=True),
        content=TEXT(stored=True),
        title=TEXT(stored=True),
        source_type=KEYWORD(stored=True, commas=True),
        category=KEYWORD(stored=True, commas=True),
    )

    def __init__(self):
        self.index_dir = settings.SEARCH_CONFIG['whoosh_index_dir']
        os.makedirs(self.index_dir, exist_ok=True)
        self._index = None

    @property
    def index(self):
        """延迟初始化索引"""
        if self._index is None:
            if exists_in(self.index_dir):
                self._index = open_dir(self.index_dir)
            else:
                self._index = create_in(self.index_dir, self.SCHEMA)
        return self._index

    def add_chunks(self, chunks_data: List[Dict]) -> bool:
        """
        添加分块到索引

        Args:
            chunks_data: 分块数据列表，每项包含:
                - chunk_id: 分块ID
                - doc_id: 文档ID
                - content: 分块内容
                - title: 文档标题
                - source_type: 来源类型
                - category: 分类

        Returns:
            是否成功
        """
        try:
            writer = self.index.writer()
            for data in chunks_data:
                writer.update_document(
                    chunk_id=str(data['chunk_id']),
                    doc_id=str(data.get('doc_id', '')),
                    content=data['content'],
                    title=data.get('title', ''),
                    source_type=data.get('source_type', ''),
                    category=data.get('category', ''),
                )
            writer.commit()
            logger.info(f"成功添加 {len(chunks_data)} 个分块到Whoosh索引")
            return True
        except Exception as e:
            logger.exception(f"添加到Whoosh索引失败: {e}")
            return False

    def search(self, query: str, top_k: int = 5) -> List[Dict]:
        """
        关键词检索

        Args:
            query: 搜索查询
            top_k: 返回结果数量

        Returns:
            搜索结果列表
        """
        try:
            with self.index.searcher() as searcher:
                # 多字段搜索
                parser = MultifieldParser(
                    ['content', 'title'],
                    self.index.schema,
                    group=OrGroup
                )
                parsed_query = parser.parse(query)
                results = searcher.search(parsed_query, limit=top_k)

                search_results = []
                for hit in results:
                    search_results.append({
                        'chunk_id': hit['chunk_id'],
                        'doc_id': hit['doc_id'],
                        'content': hit['content'],
                        'title': hit.get('title', ''),
                        'source_type': hit.get('source_type', ''),
                        'score': hit.score,
                        'search_type': 'keyword',
                    })

                return search_results

        except Exception as e:
            logger.exception(f"Whoosh搜索失败: {e}")
            return []

    def delete_by_doc_id(self, doc_id: str) -> bool:
        """按文档ID删除"""
        try:
            writer = self.index.writer()
            writer.delete_by_term('doc_id', str(doc_id))
            writer.commit()
            return True
        except Exception as e:
            logger.exception(f"Whoosh删除失败: {e}")
            return False

    def get_count(self) -> int:
        """获取索引中的文档数量"""
        return self.index.doc_count()

    def optimize(self):
        """优化索引"""
        try:
            writer = self.index.writer()
            writer.commit(optimize=True)
            logger.info("Whoosh索引优化完成")
        except Exception as e:
            logger.exception(f"Whoosh索引优化失败: {e}")


class HybridSearchEngine:
    """混合检索引擎 - 融合关键词检索和向量检索"""

    def __init__(self):
        self.search_engine_type = settings.SEARCH_CONFIG.get('engine', 'whoosh')
        self.top_k = settings.RAG_CONFIG.get('top_k', 5)
        self.similarity_threshold = settings.RAG_CONFIG.get('similarity_threshold', 0.3)

        # 初始化检索引擎
        if self.search_engine_type == 'whoosh':
            self.keyword_engine = WhooshSearchEngine()
        else:
            self.keyword_engine = None
            logger.warning("未配置有效的搜索引擎，关键词检索不可用")

    def add_chunks_to_index(self, chunks: List[DocumentChunk]) -> bool:
        """
        将分块添加到检索索引

        Args:
            chunks: 分块列表

        Returns:
            是否成功
        """
        # 添加到关键词索引
        if self.keyword_engine:
            chunks_data = []
            for chunk in chunks:
                chunks_data.append({
                    'chunk_id': chunk.id,
                    'doc_id': chunk.document_id,
                    'content': chunk.content,
                    'title': chunk.document.title,
                    'source_type': chunk.document.source_type,
                    'category': chunk.document.category,
                })
            self.keyword_engine.add_chunks(chunks_data)

        # 向量索引通过 embeddings 服务添加
        return True

    def delete_document_from_index(self, doc_id: str) -> bool:
        """从索引中删除文档"""
        if self.keyword_engine:
            self.keyword_engine.delete_by_doc_id(doc_id)
        return True

    def hybrid_search(
        self,
        query: str,
        query_embedding: Optional[List[float]] = None,
        top_k: Optional[int] = None,
    ) -> List[Dict]:
        """
        混合检索：关键词 + 语义

        Args:
            query: 查询文本
            query_embedding: 查询向量（如果为None则只做关键词检索）
            top_k: 返回结果数量

        Returns:
            融合后的搜索结果
        """
        top_k = top_k or self.top_k
        start_time = time.time()

        # 关键词检索
        keyword_results = []
        if self.keyword_engine:
            keyword_results = self.keyword_engine.search(query, top_k=top_k * 2)
            logger.debug(f"关键词检索返回 {len(keyword_results)} 条结果")

        # 语义检索
        vector_results = []
        if query_embedding:
            try:
                from knowledge.services.vector_store import get_vector_store
                vector_store = get_vector_store()
                vector_results = vector_store.search(
                    query_embedding=query_embedding,
                    top_k=top_k * 2
                )
                # 转换格式
                for r in vector_results:
                    r['chunk_id'] = r['id']
                    r['search_type'] = 'vector'
                logger.debug(f"语义检索返回 {len(vector_results)} 条结果")
            except Exception as e:
                logger.warning(f"向量检索失败: {e}")

        # 融合结果（RRF - Reciprocal Rank Fusion）
        merged_results = self._rrf_merge(keyword_results, vector_results)

        # RRF分数通常很小（0.01-0.1），不应使用similarity_threshold过滤
        # 只过滤完全无意义的结果（score <= 0）
        merged_results = [
            r for r in merged_results
            if r.get('score', 0) > 0
        ]

        # 截取top_k
        merged_results = merged_results[:top_k]

        elapsed = (time.time() - start_time) * 1000
        logger.info(f"混合检索完成: 查询='{query}', 结果数={len(merged_results)}, "
                   f"耗时={elapsed:.1f}ms")

        # 记录搜索日志
        try:
            SearchLog.objects.create(
                query=query,
                results_count=len(merged_results),
                source='hybrid',
                response_time=elapsed,
            )
        except Exception:
            pass

        return merged_results

    def keyword_search(self, query: str, top_k: int = 5) -> List[Dict]:
        """纯关键词检索"""
        if self.keyword_engine:
            return self.keyword_engine.search(query, top_k=top_k)
        return []

    def vector_search(self, query_embedding: List[float], top_k: int = 5) -> List[Dict]:
        """纯语义检索"""
        try:
            from knowledge.services.vector_store import get_vector_store
            vector_store = get_vector_store()
            results = vector_store.search(query_embedding, top_k=top_k)
            for r in results:
                r['chunk_id'] = r['id']
                r['search_type'] = 'vector'
            return results
        except Exception as e:
            logger.error(f"向量检索失败: {e}")
            return []

    def _rrf_merge(
        self,
        keyword_results: List[Dict],
        vector_results: List[Dict],
        k: int = 60,
    ) -> List[Dict]:
        """
        Reciprocal Rank Fusion (RRF) 结果融合

        Args:
            keyword_results: 关键词检索结果
            vector_results: 向量检索结果
            k: RRF常数，默认60

        Returns:
            融合后的排序结果
        """
        scores = {}
        results_map = {}

        # 关键词结果评分
        for rank, result in enumerate(keyword_results):
            chunk_id = result.get('chunk_id', '')
            rrf_score = 1.0 / (k + rank + 1)
            scores[chunk_id] = scores.get(chunk_id, 0) + rrf_score * 1.0  # 关键词权重
            results_map[chunk_id] = result

        # 向量结果评分
        for rank, result in enumerate(vector_results):
            chunk_id = result.get('chunk_id', '') or result.get('id', '')
            rrf_score = 1.0 / (k + rank + 1)
            # 向量结果权重更高
            scores[chunk_id] = scores.get(chunk_id, 0) + rrf_score * 1.5
            if chunk_id not in results_map:
                results_map[chunk_id] = result

        # 按分数排序
        sorted_ids = sorted(scores.keys(), key=lambda x: scores[x], reverse=True)

        merged = []
        for chunk_id in sorted_ids:
            result = results_map[chunk_id].copy()
            result['score'] = scores[chunk_id]
            result['search_type'] = 'hybrid'
            merged.append(result)

        return merged

    def get_stats(self) -> Dict:
        """获取索引统计信息"""
        stats = {
            'keyword_engine': self.search_engine_type,
            'keyword_count': 0,
            'vector_count': 0,
        }

        if self.keyword_engine:
            stats['keyword_count'] = self.keyword_engine.get_count()

        try:
            from knowledge.services.vector_store import get_vector_store
            stats['vector_count'] = get_vector_store().get_count()
        except Exception:
            pass

        return stats


# 单例
_hybrid_engine = None


def get_hybrid_engine() -> HybridSearchEngine:
    """获取混合检索引擎单例"""
    global _hybrid_engine
    if _hybrid_engine is None:
        _hybrid_engine = HybridSearchEngine()
    return _hybrid_engine