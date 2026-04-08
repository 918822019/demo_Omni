#!/usr/bin/env python3
"""
预下载 Qwen2.5-Omni 模型到本地
首次运行会比较慢（取决于网络和硬盘速度）
"""

import os
import sys

print("=" * 60)
print("🔄 开始下载 Qwen2.5-Omni 模型...")
print("=" * 60)

# 设置环境变量
os.environ["OMNI_MODEL_ID"] = "Qwen/Qwen2.5-Omni-7B"
os.environ["USE_FLASH_ATTN"] = "true"

try:
    from modelscope import Qwen2_5OmniForConditionalGeneration, Qwen2_5OmniProcessor

    model_id = "Qwen/Qwen2.5-Omni-7B"

    print(f"\n📦 正在从 ModelScope 下载模型: {model_id}")
    print("   （第一次运行会比较慢，请耐心等待...）\n")

    # 下载并加载模型
    model = Qwen2_5OmniForConditionalGeneration.from_pretrained(
        model_id,
        torch_dtype="auto",
        device_map="auto",
        attn_implementation="flash_attention_2",
    )

    # 下载处理器
    processor = Qwen2_5OmniProcessor.from_pretrained(model_id)

    print("\n✅ 模型下载完成！")
    print(f"   模型信息: {model_id}")
    print(f"   设备: {model.device}")
    print(f"   数据类型: {model.dtype}")

except Exception as e:
    print(f"\n❌ 模型下载失败:")
    print(f"   错误: {str(e)}")
    print("\n💡 可能的原因:")
    print("   1. 网络连接问题 - 检查国际网络或配置 ModelScope 镜像")
    print("   2. GPU 内存不足 - 需要至少 16GB VRAM")
    print("   3. 磁盘空间不足 - 需要至少 20GB 空闲空间")
    sys.exit(1)

print("\n" + "=" * 60)
print("✨ 准备工作完成！现在可以启动服务器了")
print("=" * 60)
