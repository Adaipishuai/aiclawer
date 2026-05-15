"""
文档处理服务 - 文本清洗、分块
"""
import re
import logging
from typing import List, Dict, Optional

from django.conf import settings
from knowledge.models import Document, DocumentChunk

logger = logging.getLogger('knowledge')


class TextCleaner:
    """文本清洗器"""

    @staticmethod
    def clean_html(html_content: str) -> str:
        """清除HTML标签，保留文本"""
        from bs4 import BeautifulSoup
        soup = BeautifulSoup(html_content, 'lxml')

        # 移除script和style标签
        for tag in soup(['script', 'style', 'nav', 'footer', 'header', 'aside']):
            tag.decompose()

        # 获取文本
        text = soup.get_text(separator='\n', strip=True)
        return text

    @staticmethod
    def clean_markdown(md_content: str) -> str:
        """清除Markdown格式，保留文本"""
        text = md_content
        # 移除代码块
        text = re.sub(r'```[\s\S]*?```', '', text)
        # 移除行内代码
        text = re.sub(r'`[^`]+`', '', text)
        # 移除图片
        text = re.sub(r'!\[.*?\]\(.*?\)', '', text)
        # 移除链接，保留文本
        text = re.sub(r'\[([^\]]+)\]\([^\)]+\)', r'\1', text)
        # 移除标题标记
        text = re.sub(r'^#+\s+', '', text, flags=re.MULTILINE)
        # 移除加粗和斜体
        text = re.sub(r'\*\*([^*]+)\*\*', r'\1', text)
        text = re.sub(r'\*([^*]+)\*', r'\1', text)
        # 移除列表标记
        text = re.sub(r'^[\s]*[-*+]\s+', '', text, flags=re.MULTILINE)
        text = re.sub(r'^[\s]*\d+\.\s+', '', text, flags=re.MULTILINE)
        return text.strip()

    @staticmethod
    def clean_text(text: str) -> str:
        """通用文本清洗"""
        # 替换多个空白字符为单个空格
        text = re.sub(r'[ \t]+', ' ', text)
        # 替换多个换行为两个换行（段落分隔）
        text = re.sub(r'\n{3,}', '\n\n', text)
        # 移除行首行尾空白
        lines = [line.strip() for line in text.split('\n')]
        text = '\n'.join(lines)
        # 移除特殊字符
        text = re.sub(r'[\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f]', '', text)
        return text.strip()

    @staticmethod
    def remove_duplicates(text: str) -> str:
        """移除重复行"""
        lines = text.split('\n')
        seen = set()
        unique_lines = []
        for line in lines:
            stripped = line.strip()
            if stripped and stripped not in seen:
                seen.add(stripped)
                unique_lines.append(line)
        return '\n'.join(unique_lines)


class DocumentProcessor:
    """文档处理器 - 负责文本分块"""

    def __init__(self):
        rag_config = settings.RAG_CONFIG
        self.chunk_size = rag_config.get('chunk_size', 500)
        self.chunk_overlap = rag_config.get('chunk_overlap', 50)
        self.cleaner = TextCleaner()

    def process_document(self, document: Document) -> List[DocumentChunk]:
        """
        处理文档：清洗 -> 分块 -> 存储

        Args:
            document: 文档对象

        Returns:
            分块列表
        """
        logger.info(f"开始处理文档: {document.title}")

        try:
            # 更新状态
            document.status = 'processing'
            document.save(update_fields=['status'])

            # 清洗文本
            clean_content = self.clean_content(document.content, document.source_type)

            # 分块
            chunks_text = self.split_text(clean_content)

            # 创建分块对象
            chunks = []
            for i, chunk_text in enumerate(chunks_text):
                chunk = DocumentChunk.objects.create(
                    document=document,
                    chunk_index=i,
                    content=chunk_text,
                    token_count=self._estimate_tokens(chunk_text),
                    metadata={
                        'document_title': document.title,
                        'source_type': document.source_type,
                        'category': document.category,
                        'tags': document.tags,
                    }
                )
                chunks.append(chunk)

            # 更新文档状态
            document.status = 'completed'
            document.chunk_count = len(chunks)
            document.save(update_fields=['status', 'chunk_count'])

            logger.info(f"文档处理完成: {document.title}, 共{len(chunks)}个分块")
            return chunks

        except Exception as e:
            logger.exception(f"文档处理失败: {e}")
            document.status = 'failed'
            document.save(update_fields=['status'])
            raise

    def clean_content(self, content: str, content_type: str = 'text') -> str:
        """
        清洗内容

        Args:
            content: 原始内容
            content_type: 内容类型 (html, markdown, text)

        Returns:
            清洗后的文本
        """
        if content_type in ('html', 'csdn', 'juejin', 'cnblogs', 'zhihu', 'segmentfault', 'oschina', 'runoob', 'w3school'):
            content = self.cleaner.clean_html(content)
        elif content_type in ('markdown', 'github'):
            content = self.cleaner.clean_markdown(content)

        content = self.cleaner.clean_text(content)
        content = self.cleaner.remove_duplicates(content)
        return content

    def split_text(self, text: str) -> List[str]:
        """
        将文本分割为块

        优先按段落分割，如果单个段落过长则按句子分割，
        如果句子也过长则按字符数强制分割。

        Args:
            text: 待分割的文本

        Returns:
            分块列表
        """
        if not text:
            return []

        # 首先按段落分割
        paragraphs = text.split('\n\n')
        chunks = []
        current_chunk = ""

        for paragraph in paragraphs:
            paragraph = paragraph.strip()
            if not paragraph:
                continue

            # 如果当前块加上新段落不超过chunk_size，则合并
            if len(current_chunk) + len(paragraph) + 2 <= self.chunk_size:
                if current_chunk:
                    current_chunk += "\n\n" + paragraph
                else:
                    current_chunk = paragraph
            else:
                # 保存当前块
                if current_chunk:
                    chunks.append(current_chunk)

                # 如果单个段落超过chunk_size，按句子分割
                if len(paragraph) > self.chunk_size:
                    sub_chunks = self._split_by_sentences(paragraph)
                    chunks.extend(sub_chunks[:-1])
                    current_chunk = sub_chunks[-1] if sub_chunks else ""
                else:
                    current_chunk = paragraph

        # 添加最后一块
        if current_chunk:
            chunks.append(current_chunk)

        # 应用重叠
        if self.chunk_overlap > 0 and len(chunks) > 1:
            chunks = self._apply_overlap(chunks)

        return chunks

    def _split_by_sentences(self, text: str) -> List[str]:
        """按句子分割"""
        # 按中文句号、英文句号、问号、感叹号分割
        sentences = re.split(r'(?<=[。！？.!?])\s*', text)
        chunks = []
        current_chunk = ""

        for sentence in sentences:
            sentence = sentence.strip()
            if not sentence:
                continue

            if len(current_chunk) + len(sentence) + 1 <= self.chunk_size:
                if current_chunk:
                    current_chunk += " " + sentence
                else:
                    current_chunk = sentence
            else:
                if current_chunk:
                    chunks.append(current_chunk)
                # 如果单个句子仍然过长，强制按字符分割
                if len(sentence) > self.chunk_size:
                    force_chunks = self._force_split(sentence)
                    chunks.extend(force_chunks[:-1])
                    current_chunk = force_chunks[-1] if force_chunks else ""
                else:
                    current_chunk = sentence

        if current_chunk:
            chunks.append(current_chunk)

        return chunks

    def _force_split(self, text: str) -> List[str]:
        """强制按字符数分割"""
        chunks = []
        start = 0
        step = max(self.chunk_size - self.chunk_overlap, 1) if self.chunk_overlap else self.chunk_size
        max_chunks = 200  # 安全限制，防止无限循环
        while start < len(text) and len(chunks) < max_chunks:
            end = min(start + self.chunk_size, len(text))
            chunk = text[start:end]
            if chunk.strip():
                chunks.append(chunk)
            start += step
        return chunks

    def _apply_overlap(self, chunks: List[str]) -> List[str]:
        """应用重叠（不增大chunk尺寸，只在分块时已通过step实现重叠）"""
        # _force_split 已通过 step 实现重叠，此处不做额外拼接
        return chunks

    def _estimate_tokens(self, text: str) -> int:
        """估算token数量（粗略估计：中文约1.5字/token，英文约4字符/token）"""
        chinese_chars = len(re.findall(r'[\u4e00-\u9fff]', text))
        other_chars = len(text) - chinese_chars
        return int(chinese_chars * 1.5 + other_chars / 4)


# 单例
_processor = None


def get_processor() -> DocumentProcessor:
    """获取文档处理器单例"""
    global _processor
    if _processor is None:
        _processor = DocumentProcessor()
    return _processor