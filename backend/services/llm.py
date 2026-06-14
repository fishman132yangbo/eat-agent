from openai import OpenAI
from config import settings
import json
import httpx


class LLMService:
    def __init__(self):
        self.client = None

        try:
            self.client = OpenAI(
                api_key=settings.deepseek_api_key,
                base_url=settings.deepseek_base_url,
                http_client=httpx.Client(
                    proxies=None,  # 禁用代理
                    timeout=30.0
                )
            )
            print("✅ DeepSeek 客户端初始化成功")
        except Exception as e:
            print(f"❌ DeepSeek 客户端初始化失败: {e}")
            raise

    def extract_keyword(self, user_message: str) -> dict:
        """从用户消息中提取关键词和意图"""

        prompt = f"""你是一个餐厅推荐助手。分析用户的消息，提取关键信息。

用户消息："{user_message}"

请以 JSON 格式返回：
{{
    "intent": "recommend" 或 "change" 或 "unknown",
    "keyword": "提取的餐厅类型关键词，如'火锅'、'烧烤'等，如果没有则为null"
}}

示例：
- "我想吃火锅" -> {{"intent": "recommend", "keyword": "火锅"}}
- "换一个" -> {{"intent": "change", "keyword": null}}
- "今天吃什么" -> {{"intent": "recommend", "keyword": null}}
"""

        try:
            response = self.client.chat.completions.create(
                model="deepseek-chat",
                messages=[{"role": "user", "content": prompt}],
                temperature=0.3,
                max_tokens=100
            )

            result = response.choices[0].message.content.strip()
            # 尝试解析 JSON
            return json.loads(result)
        except Exception as e:
            print(f"LLM extract_keyword error: {e}")
            return {"intent": "unknown", "keyword": None}

    def generate_reason(self, restaurant_name: str, rating: float, distance: str, reviews_summary: str = "") -> str:
        """生成推荐理由（50字内，包含为什么推荐）"""

        prompt = f"""你是一个美食推荐助手，为用户生成推荐理由。

餐厅信息：
- 名称：{restaurant_name}
- 评分：{rating}分
- 距离：{distance}

要求：
1. 50字以内
2. 说明为什么推荐这家餐厅（从距离、评分、口味、环境等角度）
3. 口语化、真诚，像朋友推荐一样
4. 突出亮点，给出具体理由

好的示例：
- "这家店离你很近，评分4.5分，是附近口碑最好的火锅店，麻辣鲜香，适合聚餐"
- "距离你只有500米，人气很旺，招牌烤串很地道，性价比高，值得一试"
- "这家日料店评分4.8，用料新鲜，环境优雅，虽然稍远但绝对物超所值"

请为以上餐厅生成推荐理由："""

        try:
            response = self.client.chat.completions.create(
                model="deepseek-chat",
                messages=[{"role": "user", "content": prompt}],
                temperature=0.7,
                max_tokens=100
            )

            reason = response.choices[0].message.content.strip()
            # 移除可能的引号
            reason = reason.strip('"').strip("'")
            return reason[:100]  # 确保不超过100字
        except Exception as e:
            print(f"LLM generate_reason error: {e}")
            return f"这家{restaurant_name}距离你{distance}，评分{rating}分，值得一试"


llm_service = LLMService()
