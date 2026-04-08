"""
Qwen-Omni 推理适配层
直接接收 base64 视频帧和音频数据，调用 Omni 模型推理
"""

import base64
import io
import re
from typing import Any

import numpy as np
from PIL import Image

from app.config import get_omni_model
from app.models import EmotionLabel


def _decode_image_from_base64(frame_base64: str) -> Image.Image:
    """从 base64 解码图像"""
    img_data = base64.b64decode(frame_base64)
    return Image.open(io.BytesIO(img_data)).convert("RGB")


def _decode_audio_from_base64(audio_base64: str, sample_rate: int = 16000) -> np.ndarray:
    """
    从 base64 解码 PCM 音频数据
    假设前端发送的是 16-bit PCM wav 编码的 base64
    """
    try:
        import soundfile as sf

        audio_bytes = base64.b64decode(audio_base64)
        # 从 BytesIO 读取 wav 格式
        audio_data, sr = sf.read(io.BytesIO(audio_bytes))
        # 如果采样率不匹配，简单的重采样
        if sr != sample_rate:
            ratio = sample_rate / sr
            audio_data = np.interp(
                np.arange(0, len(audio_data), 1 / ratio), np.arange(len(audio_data)), audio_data
            )
        return audio_data
    except Exception:
        # 降级处理：假设是原始 PCM 数据
        audio_bytes = base64.b64decode(audio_base64)
        audio_data = np.frombuffer(audio_bytes, dtype=np.float32)
        return audio_data


def _parse_emotion_label(output_text: str) -> EmotionLabel:
    """
    从模型输出文本中提取情绪标签
    尝试匹配已知的情绪关键词
    """
    output_lower = output_text.lower()

    # 按优先级匹配
    if any(word in output_lower for word in ["happy", "高兴", "快乐", "开心"]):
        return EmotionLabel.happy
    if any(word in output_lower for word in ["sad", "伤心", "难过", "悲伤"]):
        return EmotionLabel.sad
    if any(word in output_lower for word in ["angry", "生气", "愤怒", "恼怒"]):
        return EmotionLabel.angry
    if any(word in output_lower for word in ["fear", "害怕", "恐惧", "惧怕"]):
        return EmotionLabel.fear
    if any(word in output_lower for word in ["surprise", "惊讶", "惊奇", "惊喜"]):
        return EmotionLabel.surprise
    if any(word in output_lower for word in ["disgust", "厌恶", "讨厌", "反感"]):
        return EmotionLabel.disgust
    if any(word in output_lower for word in ["neutral", "中立", "平静", "无"]):
        return EmotionLabel.neutral

    return EmotionLabel.uncertain


def _emotion_to_vad(emotion: EmotionLabel) -> dict[str, float]:
    """将情绪标签映射到 VAD 分数（Valence-Arousal-Dominance）"""
    mapping: dict[EmotionLabel, dict[str, float]] = {
        EmotionLabel.happy: {"valence": 0.8, "arousal": 0.6, "dominance": 0.7},
        EmotionLabel.sad: {"valence": -0.7, "arousal": -0.5, "dominance": -0.6},
        EmotionLabel.angry: {"valence": -0.6, "arousal": 0.8, "dominance": 0.7},
        EmotionLabel.fear: {"valence": -0.5, "arousal": 0.7, "dominance": -0.8},
        EmotionLabel.surprise: {"valence": 0.4, "arousal": 0.8, "dominance": 0.0},
        EmotionLabel.disgust: {"valence": -0.6, "arousal": 0.3, "dominance": 0.5},
        EmotionLabel.neutral: {"valence": 0.0, "arousal": 0.0, "dominance": 0.0},
        EmotionLabel.uncertain: {"valence": 0.0, "arousal": 0.0, "dominance": 0.0},
    }
    return mapping.get(emotion, {"valence": 0.0, "arousal": 0.0, "dominance": 0.0})


async def infer_emotion(
    video_frame_base64: str, audio_data_base64: str, sample_rate_hz: int = 16000
) -> dict[str, Any]:
    """
    调用 Qwen-Omni 进行情绪推理

    输入：
        - video_frame_base64: JPEG/PNG 图像的 base64 编码
        - audio_data_base64: WAV 或原始 PCM 音频的 base64 编码
        - sample_rate_hz: 音频采样率（默认 16kHz）

    输出：
        {
            "emotion": "happy|sad|angry|fear|surprise|disgust|neutral|uncertain",
            "valence": float [-1, 1],
            "arousal": float [-1, 1],
            "dominance": float [-1, 1],
            "confidence": float [0, 1]
        }
    """
    model, processor = get_omni_model()

    # 解码输入数据
    image = _decode_image_from_base64(video_frame_base64)
    audio = _decode_audio_from_base64(audio_data_base64, sample_rate_hz)

    # 构造对话
    conversation = [
        {
            "role": "system",
            "content": [
                {
                    "type": "text",
                    "text": "你是一个情绪识别专家。请识别用户的情绪。只能回答以下之一: happy/sad/angry/fear/surprise/disgust/neutral",
                }
            ],
        },
        {
            "role": "user",
            "content": [
                {"type": "image", "image": image},
                {"type": "audio", "audio": audio},
                {"type": "text", "text": "这个人现在的情绪是什么？请只回答一个单词。"},
            ],
        },
    ]

    # 预处理并推理
    text = processor.apply_chat_template(
        conversation, add_generation_prompt=True, tokenize=False
    )
    inputs = processor(
        text=text, audio=[audio], images=[image], return_tensors="pt", padding=True
    )
    inputs = inputs.to(model.device).to(model.dtype)

    # 生成输出（仅文本，不生成音频）
    text_ids = model.generate(**inputs, max_new_tokens=10, use_audio_in_video=False)
    output_text = processor.batch_decode(text_ids, skip_special_tokens=True)[0]

    # 解析情绪标签
    emotion = _parse_emotion_label(output_text)
    vad = _emotion_to_vad(emotion)

    return {
        "emotion": emotion.value,
        "valence": round(vad["valence"], 4),
        "arousal": round(vad["arousal"], 4),
        "dominance": round(vad["dominance"], 4),
        "confidence": 0.85,  # Omni 模型置信度设为固定值（可根据需要调整）
        "raw_output": output_text,  # 调试用
    }
