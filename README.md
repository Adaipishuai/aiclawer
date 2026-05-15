# 🤖 AI Clawer - 编程问答助手

基于大模型 + 本地知识库的智能编程问答系统。

## ✨ 功能

- **RAG问答**：检索本地知识库 + 大模型生成，精准回答编程问题
- **混合检索**：Whoosh全文检索 + ChromaDB向量语义检索，RRF融合排序
- **知识库管理**：支持手动添加文档，自动清洗/分块/索引
- **数据采集**：开放爬虫接口，支持自定义数据源接入
- **用户系统**：注册/登录/权限控制（管理员可管理知识库和爬虫）
- **多模型支持**：DeepSeek、智谱、通义、Moonshot、OpenAI等OpenAI兼容格式

## 🏗️ 技术栈

| 模块 | 技术 |
|------|------|
| 后端 | Python + Django + DRF |
| 大模型 | OpenAI兼容格式（DeepSeek/智谱/通义等） |
| 向量库 | ChromaDB |
| 全文检索 | Whoosh + jieba |
| 前端 | Django模板 + Bootstrap 5 |

## 🚀 快速开始

```bash
# 1. 安装依赖
pip install -r requirements.txt

# 2. 配置环境变量
cp .env.example .env
# 编辑 .env，填入你的 LLM_API_KEY

# 3. 数据库迁移
python manage.py migrate

# 4. 创建管理员
python manage.py initadmin

# 5. 启动
python manage.py runserver
```

访问 http://127.0.0.1:8000

默认账号：admin / admin123（管理员）、user / user123（普通用户）

## 📖 使用指南

### 智能问答
- 访问 `/chat/`，输入编程问题
- 开启"知识库增强"可基于本地知识库回答

### 知识库管理（管理员）
- 访问 `/knowledge/`，手动添加文档
- 文档自动清洗/分块/建立索引

### 数据采集（管理员）
- 访问 `/crawler/`，创建爬虫任务
- 爬取完成后一键导入知识库

## 🔌 添加自定义爬虫

```python
# 1. 创建 crawler/spiders/my_spider.py
from crawler.spiders.base import BaseSpider

class MySpider(BaseSpider):
    def crawl(self, url=None, keywords=None, max_pages=None):
        results = []
        # 你的爬取逻辑...
        results.append({
            'title': '文章标题',
            'content': '文章内容',
            'url': 'https://...',
            'source_type': 'my_source',
            'author': '作者',
            'category': '分类',
            'tags': '标签1,标签2',
        })
        return results

# 2. 在 crawler/spiders/__init__.py 中注册
def get_spider(source_type, task_id=None):
    if source_type == 'my_source':
        from crawler.spiders.my_spider import MySpider
        return MySpider(task_id=task_id)
    return None
```

## 📁 项目结构

```
aiclawer/
├── config/              # Django配置
├── config_files/        # 环境变量
├── chat/                # 问答模块
│   └── services/        # LLM/RAG服务
├── knowledge/           # 知识库模块
│   └── services/        # 文档处理/检索引擎
├── crawler/             # 数据采集模块
│   └── spiders/         # 爬虫接口（开放扩展）
├── accounts/            # 用户认证
├── templates/           # 前端模板
├── static/              # 静态文件
└── data/                # 数据目录
```

## ⚙️ 支持的大模型

| 厂商 | LLM_PROVIDER |
|------|-------------|
| DeepSeek | `deepseek` |
| 智谱GLM | `zhipu` |
| 通义千问 | `qwen` |
| Moonshot | `moonshot` |
| OpenAI | `openai` |

## 📄 License

MIT License