"""
大模型API调用封装
支持OpenAI兼容格式：DeepSeek / 智谱GLM / 通义千问 / Moonshot / OpenAI
"""
import logging
from typing import List, Dict, Generator, Optional

import requests
from django.conf import settings

logger = logging.getLogger('chat')

# 各厂商API端点映射
PROVIDER_ENDPOINTS = {
    'openai': 'https://api.openai.com/v1',
    'deepseek': 'https://api.deepseek.com/v1',
    'zhipu': 'https://open.bigmodel.cn/api/paas/v4',
    'qwen': 'https://dashscope.aliyuncs.com/compatible-mode/v1',
    'moonshot': 'https://api.moonshot.cn/v1',
    'baidu': 'https://aip.baidubce.com/rpc/2.0/ai_custom/v1/wenxinworkshop',
    'mimo': 'https://token-plan-sgp.xiaomimimo.com/v1',
}

# 各厂商默认模型
DEFAULT_MODELS = {
    'openai': 'gpt-3.5-turbo',
    'deepseek': 'deepseek-chat',
    'zhipu': 'glm-4-flash',
    'qwen': 'qwen-turbo',
    'moonshot': 'moonshot-v1-8k',
    'mimo': 'mimo-v2.5-pro',
}


class LLMService:
    """大模型API服务"""

    def __init__(self):
        self.config = settings.LLM_CONFIG
        self.provider = self.config['provider']
        self.api_key = self.config['api_key']
        self.base_url = self.config.get('base_url') or PROVIDER_ENDPOINTS.get(self.provider, '')
        self.model = self.config.get('model') or DEFAULT_MODELS.get(self.provider, '')
        self.temperature = self.config.get('temperature', 0.7)
        self.max_tokens = self.config.get('max_tokens', 2048)

        if not self.api_key:
            logger.warning("未配置LLM API Key，请在.env文件中设置LLM_API_KEY")

    def _get_headers(self) -> Dict[str, str]:
        """获取请求头"""
        return {
            'Content-Type': 'application/json',
            'Authorization': f'Bearer {self.api_key}',
        }

    def _get_url(self, endpoint: str = 'chat/completions') -> str:
        """获取API URL"""
        base = self.base_url.rstrip('/')
        return f'{base}/{endpoint}'

    def chat(
        self,
        messages: List[Dict[str, str]],
        model: Optional[str] = None,
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
        stream: bool = False,
    ) -> str | Generator[str, None, None]:
        """
        发送对话请求

        Args:
            messages: 对话消息列表，格式: [{"role": "user", "content": "..."}]
            model: 模型名称，不传则使用默认
            temperature: 温度参数
            max_tokens: 最大token数
            stream: 是否流式返回

        Returns:
            模型回复文本，或流式生成器
        """
        payload = {
            'model': model or self.model,
            'messages': messages,
            'temperature': temperature or self.temperature,
            'max_tokens': max_tokens or self.max_tokens,
            'stream': stream,
        }

        url = self._get_url('chat/completions')
        headers = self._get_headers()

        logger.info(f"调用LLM: provider={self.provider}, model={payload['model']}, stream={stream}")
        logger.debug(f"请求URL: {url}")
        logger.debug(f"消息数量: {len(messages)}")

        try:
            if stream:
                return self._stream_chat(url, headers, payload)
            else:
                return self._normal_chat(url, headers, payload)
        except requests.exceptions.RequestException as e:
            logger.error(f"LLM API请求失败: {e}")
            raise Exception(f"大模型API调用失败: {str(e)}")

    def _normal_chat(self, url: str, headers: Dict, payload: Dict) -> str:
        """非流式对话"""
        response = requests.post(url, json=payload, headers=headers, timeout=120)
        response.raise_for_status()

        result = response.json()
        if 'choices' in result and len(result['choices']) > 0:
            content = result['choices'][0]['message']['content']
            usage = result.get('usage', {})
            logger.info(f"LLM响应完成, tokens: {usage}")
            return content.strip()
        else:
            logger.error(f"LLM响应格式异常: {result}")
            raise Exception("大模型返回格式异常")

    def _stream_chat(self, url: str, headers: Dict, payload: Dict) -> Generator[str, None, None]:
        """流式对话"""
        response = requests.post(url, json=payload, headers=headers, stream=True, timeout=60)
        response.raise_for_status()

        for line in response.iter_lines():
            if not line:
                continue
            line = line.decode('utf-8')
            if line.startswith('data: '):
                data = line[6:]
                if data.strip() == '[DONE]':
                    break
                try:
                    import json
                    chunk = json.loads(data)
                    if 'choices' in chunk and len(chunk['choices']) > 0:
                        delta = chunk['choices'][0].get('delta', {})
                        content = delta.get('content', '')
                        if content:
                            yield content
                except json.JSONDecodeError:
                    continue

    def chat_with_system(
        self,
        system_prompt: str,
        user_message: str,
        history: Optional[List[Dict[str, str]]] = None,
        **kwargs
    ) -> str:
        """
        带系统提示的对话（便捷方法）

        Args:
            system_prompt: 系统提示词
            user_message: 用户消息
            history: 历史对话记录
            **kwargs: 其他参数传递给chat方法

        Returns:
            模型回复文本
        """
        messages = [{'role': 'system', 'content': system_prompt}]

        if history:
            messages.extend(history)

        messages.append({'role': 'user', 'content': user_message})

        return self.chat(messages, **kwargs)

    def get_embedding(self, text: str) -> List[float]:
        """
        获取文本的向量表示

        Args:
            text: 待向量化的文本

        Returns:
            向量列表
        """
        embedding_config = settings.EMBEDDING_CONFIG
        api_key = embedding_config.get('api_key', self.api_key)
        base_url = embedding_config.get('base_url', self.base_url)
        model = embedding_config.get('model', 'text-embedding-ada-002')

        url = f"{base_url.rstrip('/')}/embeddings"
        headers = {
            'Content-Type': 'application/json',
            'Authorization': f'Bearer {api_key}',
        }
        payload = {
            'model': model,
            'input': text,
        }

        try:
            response = requests.post(url, json=payload, headers=headers, timeout=30)
            response.raise_for_status()
            result = response.json()
            if 'data' in result and len(result['data']) > 0:
                return result['data'][0]['embedding']
            else:
                raise Exception(f"Embedding API返回格式异常: {result}")
        except requests.exceptions.RequestException as e:
            logger.error(f"Embedding API请求失败: {e}")
            raise Exception(f"向量化API调用失败: {str(e)}")

    def get_embeddings(self, texts: List[str]) -> List[List[float]]:
        """
        批量获取文本的向量表示

        Args:
            texts: 待向量化的文本列表

        Returns:
            向量列表的列表
        """
        embedding_config = settings.EMBEDDING_CONFIG
        api_key = embedding_config.get('api_key', self.api_key)
        base_url = embedding_config.get('base_url', self.base_url)
        model = embedding_config.get('model', 'text-embedding-ada-002')

        url = f"{base_url.rstrip('/')}/embeddings"
        headers = {
            'Content-Type': 'application/json',
            'Authorization': f'Bearer {api_key}',
        }
        payload = {
            'model': model,
            'input': texts,
        }

        try:
            response = requests.post(url, json=payload, headers=headers, timeout=60)
            response.raise_for_status()
            result = response.json()
            if 'data' in result:
                # 按index排序确保顺序正确
                sorted_data = sorted(result['data'], key=lambda x: x['index'])
                return [item['embedding'] for item in sorted_data]
            else:
                raise Exception(f"Embedding API返回格式异常: {result}")
        except requests.exceptions.RequestException as e:
            logger.error(f"批量Embedding API请求失败: {e}")
            raise Exception(f"批量向量化API调用失败: {str(e)}")


# 单例（带配置变化检测）
_llm_service = None
_llm_config_key = None


def get_llm_service() -> LLMService:
    """获取LLM服务单例，配置变化时自动重建"""
    global _llm_service, _llm_config_key
    config = settings.LLM_CONFIG
    current_key = f"{config.get('provider')}:{config.get('api_key')}:{config.get('base_url')}:{config.get('model')}"
    if _llm_service is None or _llm_config_key != current_key:
        _llm_service = LLMService()
        _llm_config_key = current_key
    return _llm_service
