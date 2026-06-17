"""
意图分析服务
根据 PRD v2.0 第五.1节、第三.3节实现智能对话意图识别
"""

from typing import Optional, Dict, Any, List
import json
import re
from services.llm import llm_service


class IntentAnalyzer:
    """意图分析器"""

    # 转折词列表（用于检测用户自己承认的临时需求）
    TRANSITION_WORDS = [
        "虽然", "但是", "不过", "只是", "就是", "今天",
        "这次", "偶尔", "试试", "尝试", "想试"
    ]

    def analyze_intent(
        self,
        message: str,
        user_profile: Dict[str, Any],
        conversation_context: Optional[List[Dict]] = None
    ) -> Dict[str, Any]:
        """
        分析用户消息的意图

        Args:
            message: 用户消息
            user_profile: 用户画像（包含 taste_preferences, current_status）
            conversation_context: 对话上下文（最近的几条消息）

        Returns:
            {
                "intent": str,  # 7种意图之一
                "keyword": Optional[str],  # 提取的关键词
                "is_explicit_request": bool,  # 是否明确请求
                "conflict_detected": Dict,  # 冲突检测结果
                "has_transition_word": bool,  # 是否包含转折词
                "emotion": str,  # 情绪识别
                "response_tone": str  # 建议的回复语气
            }
        """

        # 构建 LLM prompt
        prompt = self._build_intent_prompt(message, user_profile, conversation_context)

        try:
            # 调用 LLM 进行意图识别
            response = llm_service.client.chat.completions.create(
                model="deepseek-chat",
                messages=[{"role": "user", "content": prompt}],
                temperature=0.3,
                max_tokens=500
            )

            result_text = response.choices[0].message.content.strip()

            # 提取 JSON（处理可能的 markdown 代码块）
            result = self._extract_json(result_text)

            # 检测转折词（本地检测，更准确）
            result["has_transition_word"] = self._detect_transition_words(message)

            return result

        except Exception as e:
            print(f"❌ Intent analysis error: {e}")
            # 返回默认值
            return {
                "intent": "chat",
                "keyword": None,
                "is_explicit_request": False,
                "conflict_detected": {
                    "has_conflict": False
                },
                "has_transition_word": False,
                "emotion": "neutral",
                "response_tone": "casual"
            }

    def _build_intent_prompt(
        self,
        message: str,
        user_profile: Dict[str, Any],
        conversation_context: Optional[List[Dict]]
    ) -> str:
        """构建意图识别的 prompt"""

        # 提取用户画像关键信息
        taste_prefs = user_profile.get("taste_preferences", {})
        current_status = user_profile.get("current_status", {})
        nickname = user_profile.get("nickname", "用户")

        favorite_categories = taste_prefs.get("favorite_categories", [])
        avoid_categories = taste_prefs.get("avoid_categories", [])
        spicy_level = taste_prefs.get("spicy_level", "medium")

        health_goal = current_status.get("health_goal")
        diet_restriction = current_status.get("diet_restriction", [])

        # 构建对话上下文摘要
        context_summary = ""
        if conversation_context and len(conversation_context) > 0:
            last_msg = conversation_context[-1]
            if last_msg.get("role") == "assistant":
                context_summary = f"\n最近推荐：{last_msg.get('content', '')[:100]}"

        prompt = f"""你是一个美食推荐助手的意图分析模块。请分析用户消息的意图。

用户画像：
- 名字：{nickname}
- 喜欢的类型：{', '.join(favorite_categories) if favorite_categories else '未设置'}
- 避免的类型：{', '.join(avoid_categories) if avoid_categories else '未设置'}
- 辣度偏好：{self._translate_spicy_level(spicy_level)}
- 当前状态：{health_goal if health_goal else '无特殊状态'}
- 饮食限制：{', '.join(diet_restriction) if diet_restriction else '无'}
{context_summary}

用户消息："{message}"

请分析以下内容并返回 JSON：

1. **意图分类**（7种之一）：
   - "greeting": 问候寒暄（如"你好"、"早上好"）
   - "status_update": 状态更新（如"我最近在减肥"、"我要健身"）
   - "preference_update": 偏好设置（如"我不吃辣"、"我喜欢吃火锅"）
   - "recommendation": 明确推荐请求（如"推荐一个火锅"、"今天吃什么"）
   - "change": 换一个推荐（如"换一个"、"再推荐一个"）
   - "vague": 模糊请求（如"随便"、"都行"，需要澄清）
   - "chat": 情绪陪伴或闲聊（如"今天加班好累"）

2. **关键词提取**：
   - 提取餐厅类型关键词（如"火锅"、"日料"、"川菜"）
   - 如果没有则为 null

3. **是否明确请求**：
   - true: 用户明确想要推荐（如"推荐火锅"、"我要吃日料"）
   - false: 用户只是在聊天或设置偏好

4. **冲突检测**（重要！）：
   检测用户请求是否与其偏好冲突：

   a) **显式冲突**（立即确认）：
      - 用户明确提到辣味相关词（"辣"、"麻辣"、"香辣"）但偏好是不吃辣
      - 用户提到特定菜品（如"麻婆豆腐"、"水煮鱼"）且该菜品必然是辣的

   b) **隐式冲突**（延迟确认）：
      - 用户提到的品类（如"川菜"、"火锅"）可能有辣味选项，但也有不辣选项
      - 用户提到了 avoid_categories 中的品类

   c) **无冲突**：
      - 请求与偏好一致
      - 没有可检测的冲突

5. **判断必然辣的菜品**：
   如果用户提到具体菜品，判断该菜品是否必然是辣的（无法做成不辣版本）。
   例如：
   - 必然辣：麻婆豆腐、水煮鱼、辣子鸡、毛血旺、口水鸡、剁椒鱼头
   - 可以不辣：火锅（有清汤）、川菜（有不辣选项）、烧烤

返回 JSON 格式：
{{
  "intent": "recommendation|change|chat|status_update|preference_update|vague|greeting",
  "keyword": "火锅|null",
  "is_explicit_request": true|false,
  "conflict_detected": {{
    "has_conflict": true|false,
    "conflict_type": "explicit|implicit|none",
    "conflicting_field": "spicy_level|avoid_categories|null",
    "original_value": "用户原本的设置",
    "requested_value": "用户本次请求的内容",
    "is_inevitably_spicy": true|false,  // 如果是菜品，是否必然辣
    "reason": "冲突原因说明"
  }},
  "emotion": "happy|tired|neutral|excited|stressed",
  "response_tone": "encouraging|casual|empathetic|friendly"
}}

注意：
- 只返回 JSON，不要有其他内容
- 冲突检测要准确，区分显式和隐式
- 如果用户说了转折词（如"虽然我不吃辣，但今天想试试川菜"），仍然标记为冲突，但在 reason 中注明"""

        return prompt

    def _extract_json(self, text: str) -> Dict[str, Any]:
        """从 LLM 响应中提取 JSON"""

        # 移除可能的 markdown 代码块标记
        text = text.strip()
        if text.startswith("```json"):
            text = text[7:]
        elif text.startswith("```"):
            text = text[3:]
        if text.endswith("```"):
            text = text[:-3]

        text = text.strip()

        try:
            return json.loads(text)
        except json.JSONDecodeError as e:
            print(f"❌ JSON parse error: {e}")
            print(f"Raw text: {text}")

            # 尝试用正则提取 JSON
            match = re.search(r'\{.*\}', text, re.DOTALL)
            if match:
                try:
                    return json.loads(match.group())
                except:
                    pass

            # 返回默认值
            return {
                "intent": "chat",
                "keyword": None,
                "is_explicit_request": False,
                "conflict_detected": {"has_conflict": False},
                "emotion": "neutral",
                "response_tone": "casual"
            }

    def _detect_transition_words(self, message: str) -> bool:
        """检测消息中是否包含转折词"""
        for word in self.TRANSITION_WORDS:
            if word in message:
                return True
        return False

    def _translate_spicy_level(self, level: str) -> str:
        """翻译辣度等级"""
        mapping = {
            "none": "不吃辣",
            "mild": "微辣",
            "medium": "中辣",
            "hot": "特辣"
        }
        return mapping.get(level, level)

    def check_spicy_dish(self, dish_name: str) -> Dict[str, Any]:
        """
        判断特定菜品是否必然是辣的

        Args:
            dish_name: 菜品名称

        Returns:
            {
                "is_inevitably_spicy": bool,
                "reason": str
            }
        """

        prompt = f"""用户提到想吃"{dish_name}"。

请判断这道菜是否**必然是辣的**（无法做成不辣版本）？

判断标准：
- 必然辣：菜品的灵魂就是麻辣味，不辣就不是这道菜了
  例如：麻婆豆腐、水煮鱼、辣子鸡、毛血旺、口水鸡、剁椒鱼头

- 可以不辣：菜品有不辣的做法或版本
  例如：火锅（清汤）、川菜（有不辣选项）、烧烤（不放辣椒）

返回 JSON 格式：
{{
  "is_inevitably_spicy": true|false,
  "reason": "简短说明（20字内）"
}}

只返回 JSON，不要有其他内容。"""

        try:
            response = llm_service.client.chat.completions.create(
                model="deepseek-chat",
                messages=[{"role": "user", "content": prompt}],
                temperature=0.1,  # 低温度，更确定性
                max_tokens=150
            )

            result_text = response.choices[0].message.content.strip()
            return self._extract_json(result_text)

        except Exception as e:
            print(f"❌ Check spicy dish error: {e}")
            return {
                "is_inevitably_spicy": False,
                "reason": "无法判断"
            }


# 单例
intent_analyzer = IntentAnalyzer()
