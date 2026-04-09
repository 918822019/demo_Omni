import os

from dotenv import load_dotenv

load_dotenv()

# Qwen-Omni 配置
OMNI_MODEL_ID = os.getenv("OMNI_MODEL_ID", "Qwen/Qwen2.5-Omni-7B")
OMNI_DEVICE = os.getenv("OMNI_DEVICE", "cuda")
USE_FLASH_ATTN = os.getenv("USE_FLASH_ATTN", "false").lower() == "true"

# 全局推理实例（进程启动时加载一次）
_model = None
_processor = None


def get_omni_model():
    """获取全局 Qwen-Omni 模型和处理器实例（单例模式）"""
    global _model, _processor
    if _model is None:
        try:
            from transformers import (
                Qwen2_5OmniForConditionalGeneration,
                Qwen2_5OmniProcessor,
            )

            attn = "flash_attention_2" if USE_FLASH_ATTN else "eager"
            _model = Qwen2_5OmniForConditionalGeneration.from_pretrained(
                OMNI_MODEL_ID,
                torch_dtype="auto",
                device_map="auto",
                attn_implementation=attn,
            )
            _processor = Qwen2_5OmniProcessor.from_pretrained(OMNI_MODEL_ID)
        except ImportError as e:
            raise ImportError(
                "transformers not installed or version too low. Please run: pip install 'transformers>=4.51'"
            ) from e
    return _model, _processor
