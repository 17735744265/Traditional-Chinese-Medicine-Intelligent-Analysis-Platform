"""
短期记忆模块
============
使用Redis存储当前会话的上下文信息。

设计要点：
- Redis可用时使用Redis存储（支持TTL自动过期）
- Redis不可用时降级为内存dict（开发/测试环境）
- 每个会话独立存储，通过session_id隔离
"""

# 导入日志记录器
import logging
# 导入时间模块
import time
# 导入JSON序列化
import json
# 导入类型提示
from typing import List, Dict, Optional, Any

# 导入配置
from config.settings import settings

# 获取本模块的日志记录器
logger = logging.getLogger(__name__)


class ShortTermMemory:
    """
    短期记忆管理类
    ================
    管理会话级别的短期记忆，支持Redis和内存两种后端。

    功能：
    1. 保存对话交互（query + response）
    2. 获取会话历史
    3. TTL自动过期
    4. Redis不可用时降级为内存存储
    """

    def __init__(
        self,
        # Redis连接URL
        redis_url: Optional[str] = None,
        # TTL过期时间（秒）
        ttl: Optional[int] = None,
    ):
        # 保存TTL配置
        self.ttl = ttl or settings.SHORT_TERM_TTL
        # Redis客户端实例
        self._redis_client = None
        # 内存降级存储（当Redis不可用时使用）
        self._memory_store: Dict[str, List[Dict]] = {}
        # 标记是否使用内存模式
        self._use_memory = False

        # 尝试连接Redis
        try:
            # 导入Redis库
            import redis

            # 构建Redis URL
            url = redis_url or settings.get_redis_url()

            # 创建Redis客户端
            # decode_responses=True: 自动将字节解码为字符串
            self._redis_client = redis.from_url(
                url,
                decode_responses=True,
                socket_connect_timeout=3,  # 连接超时3秒
                socket_timeout=3,  # 读写超时3秒
            )

            # 测试Redis连接
            self._redis_client.ping()
            # 连接成功
            logger.info(f"✅ 短期记忆使用Redis后端: {url}")

        except Exception as e:
            # Redis连接失败，降级为内存模式
            logger.warning(f"⚠️ Redis连接失败({e})，短期记忆降级为内存模式")
            self._use_memory = True
            self._redis_client = None

    def save_interaction(
        self,
        # 会话ID
        session_id: str,
        # 用户查询
        query: str,
        # 系统响应
        response: str,
        # 额外元数据
        metadata: Optional[Dict] = None,
    ) -> None:
        """
        保存一次对话交互
        =====================
        将用户的查询和系统的响应保存到短期记忆中。

        参数:
            session_id: 会话标识符
            query: 用户输入
            response: 系统输出
            metadata: 额外信息（如token消耗、耗时等）
        """
        # 构建交互记录
        interaction = {
            "query": query,  # 用户查询
            "response": response,  # 系统响应
            "timestamp": time.time(),  # 时间戳
            "metadata": metadata or {},  # 元数据
        }

        # 检查Redis是否可用
        if self._use_memory or self._redis_client is None:
            # 内存模式：使用dict存储
            self._save_to_memory(session_id, interaction)
        else:
            # Redis模式
            self._save_to_redis(session_id, interaction)

        # 记录保存
        logger.info(f"💾 保存交互到短期记忆: session={session_id}")

    def _save_to_memory(self, session_id: str, interaction: Dict) -> None:
        """
        保存到内存存储
        =================
        """
        # 如果该会话的列表不存在，创建空列表
        if session_id not in self._memory_store:
            self._memory_store[session_id] = []

        # 将交互记录追加到列表
        self._memory_store[session_id].append(interaction)

        # 限制每个会话最多保存50条交互记录（防止内存溢出）
        if len(self._memory_store[session_id]) > 50:
            # 移除最早的记录
            self._memory_store[session_id] = self._memory_store[session_id][-50:]

    def _save_to_redis(self, session_id: str, interaction: Dict) -> None:
        """
        保存到Redis
        ==============
        使用Redis List存储会话历史，key格式为 "stm:{session_id}"
        """
        try:
            # 构建Redis key
            key = f"stm:{session_id}"

            # 将交互记录序列化为JSON字符串
            value = json.dumps(interaction, ensure_ascii=False)

            # 使用RPUSH追加到列表末尾
            self._redis_client.rpush(key, value)

            # 设置TTL过期时间
            self._redis_client.expire(key, self.ttl)

            # 限制列表长度（保留最近的50条）
            self._redis_client.ltrim(key, -50, -1)

        except Exception as e:
            # Redis操作失败，降级为内存模式
            logger.warning(f"⚠️ Redis写入失败({e})，降级为内存模式")
            self._use_memory = True
            self._save_to_memory(session_id, interaction)

    def get_history(
        self,
        # 会话ID
        session_id: str,
        # 返回最近N条记录
        last_n: int = 10,
    ) -> List[Dict]:
        """
        获取会话历史
        ===============
        从短期记忆中获取最近的对话记录。

        参数:
            session_id: 会话标识符
            last_n: 返回最近N条记录

        返回:
            List[Dict]: 对话记录列表
        """
        # 检查Redis是否可用
        if self._use_memory or self._redis_client is None:
            # 内存模式
            return self._get_from_memory(session_id, last_n)
        else:
            # Redis模式
            return self._get_from_redis(session_id, last_n)

    def _get_from_memory(self, session_id: str, last_n: int) -> List[Dict]:
        """
        从内存获取历史记录
        """
        # 获取该会话的所有记录
        records = self._memory_store.get(session_id, [])
        # 返回最近N条
        return records[-last_n:] if records else []

    def _get_from_redis(self, session_id: str, last_n: int) -> List[Dict]:
        """
        从Redis获取历史记录
        """
        try:
            # 构建Redis key
            key = f"stm:{session_id}"

            # 获取列表最后N条记录
            # LRANGE: 获取列表指定范围的元素
            raw_records = self._redis_client.lrange(key, -last_n, -1)

            # 反序列化JSON
            records = []
            for raw in raw_records:
                try:
                    record = json.loads(raw)
                    records.append(record)
                except json.JSONDecodeError:
                    # 反序列化失败，跳过该条记录
                    logger.warning("⚠️ Redis记录反序列化失败，跳过")

            # 返回记录列表
            return records

        except Exception as e:
            # Redis读取失败
            logger.warning(f"⚠️ Redis读取失败({e})，返回空列表")
            return []

    def get_context_for_llm(
        self,
        session_id: str,
        last_n: int = 5,
    ) -> str:
        """
        获取适合传给LLM的上下文文本
        ===================================
        将历史记录格式化为LLM可理解的对话文本。

        参数:
            session_id: 会话ID
            last_n: 最近N轮对话

        返回:
            str: 格式化的对话上下文
        """
        # 获取历史记录
        history = self.get_history(session_id, last_n)

        # 如果没有历史记录，返回空字符串
        if not history:
            return ""

        # 构建对话上下文文本
        context_parts = []
        for record in history:
            # 添加用户问题
            context_parts.append(f"用户: {record.get('query', '')}")
            # 添加系统回答
            context_parts.append(f"助手: {record.get('response', '')}")

        # 用换行符连接
        return "\n".join(context_parts)

    def clear_session(self, session_id: str) -> None:
        """
        清除指定会话的所有短期记忆
        ===================================

        参数:
            session_id: 会话ID
        """
        if self._use_memory or self._redis_client is None:
            # 内存模式：删除对应key
            if session_id in self._memory_store:
                del self._memory_store[session_id]
                logger.info(f"🗑️ 清除内存中会话 {session_id} 的历史记录")
        else:
            try:
                # Redis模式：删除对应key
                key = f"stm:{session_id}"
                self._redis_client.delete(key)
                logger.info(f"🗑️ 清除Redis中会话 {session_id} 的历史记录")
            except Exception as e:
                logger.error(f"❌ 清除Redis会话失败: {e}")
