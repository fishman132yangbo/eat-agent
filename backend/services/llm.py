from openai import OpenAI
from config import settings
import json
import httpx
from typing import Optional
from models.user import User
from models.conversation import IntentAnalysis, ConflictDetection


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

    async def analyze_intent(
        self,
        user_message: str,
        user: User,
        last_recommendation: Optional[str] = None
    ) -> IntentAnalysis:
        """
        意图识别（完整版）
        根据 PRD v2.0 第五.1节实现
        """
        # 构造用户画像上下文
        user_context = self._build_user_context(user, last_recommendation)

        prompt = f"""你是一个美食推荐助手。分析用户消息的意图。

{user_context}

用户消息："{user_message}"

返回 JSON：
{{
  "intent": "recommendation|change|chat|status_update|preference_update|clarification",
  "keyword": "火锅|null",
  "is_explicit_request": true|false,
  "conflict_detected": {{
    "has_conflict": true|false,
    "conflict_type": "explicit|implicit",
    "conflicting_field": "spicy_level|avoid_categories",
    "original_value": "...",
    "requested_value": "..."
  }},
  "emotion": "happy|tired|neutral",
  "response_tone": "encouraging|casual|empathetic"
}}

意图说明：
- recommendation: 推荐请求（"想吃火锅"、"今天吃什么"）
- change: 换一个推荐（"换一个"、"再推荐一个"）
- chat: 问候寒暄（"你好"、"今天加班好累"）
- status_update: 状态更新（"我最近在减肥"）
- preference_update: 偏好设置（"我不吃辣"）
- clarification: 需要澄清

冲突检测规则：
1. 显式冲突（explicit）：用户说的菜品与偏好直接矛盾
   - 例：用户不吃辣，但说"想吃麻婆豆腐"（必然辣的菜）

2. 隐式冲突（implicit）：用户请求的品类可能与偏好冲突
   - 例：用户不吃辣，但说"想吃川菜"（可以有不辣的选择）

3. 用户自己承认的临时需求（不算冲突）：
   - 例："虽然我不吃辣，但今天想试试川菜"
   - 检测转折词："虽然"、"但是"、"不过"、"今天"、"这次"
"""

        try:
            response = self.client.chat.completions.create(
                model="deepseek-chat",
                messages=[{"role": "user", "content": prompt}],
                temperature=0.3,
                max_tokens=300
            )

            result = response.choices[0].message.content.strip()
            # 移除可能的 markdown 代码块标记
            result = result.replace("```json", "").replace("```", "").strip()

            data = json.loads(result)

            # 解析冲突检测
            conflict_data = data.get("conflict_detected", {})
            conflict = ConflictDetection(
                has_conflict=conflict_data.get("has_conflict", False),
                conflict_type=conflict_data.get("conflict_type"),
                conflicting_field=conflict_data.get("conflicting_field"),
                original_value=conflict_data.get("original_value"),
                requested_value=conflict_data.get("requested_value")
            )

            return IntentAnalysis(
                intent=data.get("intent", "recommendation"),
                keyword=data.get("keyword"),
                is_explicit_request=data.get("is_explicit_request", False),
                conflict_detected=conflict,
                emotion=data.get("emotion", "neutral"),
                response_tone=data.get("response_tone", "casual")
            )
        except Exception as e:
            print(f"LLM analyze_intent error: {e}")
            # 返回默认值
            return IntentAnalysis(
                intent="recommendation",
                keyword=None,
                is_explicit_request=False,
                conflict_detected=ConflictDetection(),
                emotion="neutral",
                response_tone="casual"
            )

    def _build_user_context(self, user: User, last_recommendation: Optional[str]) -> str:
        """构造用户画像上下文"""
        context_parts = [f"用户画像："]
        context_parts.append(f"- 名字：{user.nickname or '用户'}")

        # 口味偏好
        if user.taste_preferences.favorite_categories:
            context_parts.append(f"- 喜欢：{', '.join(user.taste_preferences.favorite_categories)}")

        if user.taste_preferences.avoid_categories:
            context_parts.append(f"- 避免：{', '.join(user.taste_preferences.avoid_categories)}")

        # 辣度偏好
        spicy_map = {
            "none": "不吃辣",
            "mild": "微辣",
            "medium": "中辣",
            "hot": "特辣",
            "extra_hot": "超辣"
        }
        spicy_text = spicy_map.get(user.taste_preferences.spicy_level, "中辣")
        context_parts.append(f"- 辣度：{spicy_text}")

        # 当前状态
        if user.current_status.health_goal:
            context_parts.append(f"- 当前状态：{user.current_status.health_goal}")

        # 最近推荐
        if last_recommendation:
            context_parts.append(f"- 最近推荐：{last_recommendation}")

        return "\n".join(context_parts)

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

    def generate_reason(
        self,
        restaurant_name: str,
        rating: float,
        distance: str,
        user_profile: dict = None,
        reviews_summary: str = ""
    ) -> str:
        """
        生成推荐理由（50-100字，结合用户状态）

        Args:
            restaurant_name: 餐厅名称
            rating: 评分
            distance: 距离
            user_profile: 用户画像（可选，用于个性化）
            reviews_summary: 评论摘要（可选）

        Returns:
            推荐理由（带 emoji，口语化）
        """

        # 提取用户状态信息
        user_context = ""
        if user_profile:
            current_status = user_profile.get("current_status", {})
            taste_prefs = user_profile.get("taste_preferences", {})

            health_goal = current_status.get("health_goal")
            favorite_categories = taste_prefs.get("favorite_categories", [])

            if health_goal:
                user_context += f"\n- 用户当前状态：{health_goal}"
            if favorite_categories:
                user_context += f"\n- 用户喜欢：{', '.join(favorite_categories[:3])}"

        prompt = f"""你是一个美食推荐助手，为用户生成推荐理由。

餐厅信息：
- 名称：{restaurant_name}
- 评分：{rating}分
- 距离：{distance}
{user_context}

要求：
1. 50-100字
2. 说明为什么推荐（从距离、评分、口味、环境、健康等角度）
3. 如果用户有健康目标（如减肥），要结合这个目标说明
4. 口语化、真诚，像朋友推荐
5. 带 emoji（1-2个即可，不要太多）

好的示例：
- "你喜欢的火锅！椰子鸡清淡不油腻，减肥期间也可以吃哦 🥥 评分4.5，离你只有800米"
- "这家日料店评分4.8，用料新鲜，三文鱼特别肥美 🍣 虽然稍远但绝对物超所值"
- "距离你只有500米，人气很旺，招牌烤串很地道 🍢 性价比高，值得一试"

请为以上餐厅生成推荐理由："""

        try:
            response = self.client.chat.completions.create(
                model="deepseek-chat",
                messages=[{"role": "user", "content": prompt}],
                temperature=0.7,
                max_tokens=150
            )

            reason = response.choices[0].message.content.strip()
            # 移除可能的引号
            reason = reason.strip('"').strip("'")
            return reason[:150]  # 确保不超过150字
        except Exception as e:
            print(f"LLM generate_reason error: {e}")
            return f"这家{restaurant_name}距离你{distance}，评分{rating}分，值得一试 👍"


llm_service = LLMService()
