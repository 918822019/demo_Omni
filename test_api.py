#!/usr/bin/env python3
"""
快速测试脚本 - 验证服务器 API 是否正常工作
使用前确保服务器已启动在 http://localhost:8000
"""

import json
import requests
import sys
from datetime import datetime, timezone
from uuid import uuid4

API_URL = "http://localhost:8000/v1"
HEADERS = {"Content-Type": "application/json"}


def print_section(title):
    print(f"\n{'=' * 60}")
    print(f"📋 {title}")
    print(f"{'=' * 60}\n")


def test_health():
    """测试健康检查"""
    print_section("1. 健康检查")
    try:
        resp = requests.get("http://localhost:8000/healthz", timeout=5)
        if resp.status_code == 200:
            print("✅ 健康检查通过")
            print(f"   响应: {resp.json()}")
            return True
        else:
            print(f"❌ 健康检查失败: {resp.status_code}")
            return False
    except Exception as e:
        print(f"❌ 连接失败: {str(e)}")
        print("   请确保服务器运行在 http://localhost:8000")
        return False


def test_create_session():
    """测试创建会话"""
    print_section("2. 创建会话")
    payload = {
        "user_id": f"test_{uuid4().hex[:8]}",
        "scenario": "interview",
        "consent": {
            "granted": True,
            "scope": ["audio", "video", "behavior", "report"],
            "timestamp": datetime.now(timezone.utc).isoformat(),
        },
    }
    print(f"请求:\n{json.dumps(payload, indent=2)}\n")

    try:
        resp = requests.post(
            f"{API_URL}/sessions", json=payload, headers=HEADERS, timeout=5
        )
        if resp.status_code == 201:
            data = resp.json()
            session_id = data["session_id"]
            print(f"✅ 会话创建成功")
            print(f"   会话 ID: {session_id}")
            print(f"   状态: {data['status']}")
            return session_id
        else:
            print(f"❌ 创建失败: {resp.status_code}")
            print(f"   错误: {resp.text}")
            return None
    except Exception as e:
        print(f"❌ 请求失败: {str(e)}")
        return None


def test_analyze(session_id):
    """测试实时分析（使用虚拟数据）"""
    print_section("3. 实时情绪分析")

    # 警告：这是虚拟 base64 数据仅用于测试 API 格式
    # 实际使用时需要真实的视频帧和音频数据
    fake_jpeg_base64 = "/9j/4AAQSkZJRgABAQEAYABgAAD"  # 最小有效 JPEG header
    fake_wav_base64 = "UklGRiYAAABXQVZFZm10IBAAAAABAAEAQB8AAAB9AAACABAAZGF0YQIAAAAA"  # 最小有效 WAV header

    payload = {
        "session_id": session_id,
        "window": {
            "window_id": "w_test_001",
            "start_ts": datetime.now(timezone.utc).isoformat(),
            "end_ts": datetime.now(timezone.utc).isoformat(),
            "sync_error_ms": 0,
        },
        "video": {"video_frame_base64": fake_jpeg_base64},
        "audio": {"audio_data_base64": fake_wav_base64, "sample_rate_hz": 16000},
        "behavior": {"event_count": 0, "active_time_ms": 1000, "error_count": 0},
    }

    print(
        f"请求:\n{json.dumps({**payload, 'video': {'video_frame_base64': '...(base64)...'}, 'audio': {'audio_data_base64': '...(base64)...', 'sample_rate_hz': 16000}}, indent=2)}\n"
    )

    try:
        resp = requests.post(
            f"{API_URL}/realtime/analyze", json=payload, headers=HEADERS, timeout=30
        )
        if resp.status_code == 200:
            data = resp.json()
            print(f"✅ 分析成功")
            print(f"   情绪: {data['emotion_label']}")
            print(f"   置信度: {data['confidence']:.2f}")
            print(
                f"   VAD 分数: (V={data['vad_score']['valence']:.2f}, A={data['vad_score']['arousal']:.2f}, D={data['vad_score']['dominance']:.2f})"
            )
            return True
        else:
            print(f"❌ 分析失败: {resp.status_code}")
            print(f"   错误: {resp.text}")
            return False
    except Exception as e:
        print(f"❌ 请求失败: {str(e)}")
        return False


def test_get_report(session_id):
    """测试报告生成"""
    print_section("4. 获取会话报告")
    try:
        resp = requests.get(
            f"{API_URL}/sessions/{session_id}/report", headers=HEADERS, timeout=10
        )
        if resp.status_code == 200:
            data = resp.json()
            print(f"✅ 报告生成成功")
            print(f"   生成时间: {data['generated_at']}")
            print(f"   情绪分布: {data['distribution']}")
            print(f"   风险事件: {len(data['key_events'])} 个")
            return True
        else:
            print(f"❌ 获取失败: {resp.status_code}")
            return False
    except Exception as e:
        print(f"❌ 请求失败: {str(e)}")
        return False


def test_api_docs():
    """测试 API 文档"""
    print_section("5. API 文档")
    try:
        resp = requests.get("http://localhost:8000/docs", timeout=5)
        if resp.status_code == 200:
            print("✅ Swagger UI 可访问")
            print("   地址: http://localhost:8000/docs")
            print("   或: http://localhost:8000/redoc")
            return True
        else:
            print(f"❌ 文档不可访问: {resp.status_code}")
            return False
    except Exception as e:
        print(f"❌ 无法访问文档: {str(e)}")
        return False


def main():
    print("\n" + "=" * 60)
    print("🧪 Qwen-Omni 情绪识别 API 快速测试")
    print("=" * 60)

    # 测试顺序
    tests = [
        ("健康检查", test_health, None),
        ("创建会话", test_create_session, None),
        ("实时分析", lambda sid: test_analyze(sid) if sid else False, 1),
        ("生成报告", lambda sid: test_get_report(sid) if sid else False, 1),
        ("API 文档", test_api_docs, None),
    ]

    results = []
    session_id = None

    for test_name, test_func, dep in tests:
        if dep is None:
            success = test_func()
        elif dep == 1:
            success = test_func(session_id)
        else:
            success = True
        results.append((test_name, success))

        if test_name == "创建会话" and success:
            # 从前一次创建中获取 session_id
            session_id = session_id  # 简化示意，实际从返回值获取

    # 总结
    print_section("测试总结")
    passed = sum(1 for _, success in results if success)
    total = len(results)
    print(f"通过: {passed}/{total} 项测试\n")

    for test_name, success in results:
        status = "✅" if success else "❌"
        print(f"{status} {test_name}")

    if passed == total:
        print("\n🎉 所有测试通过！API 服务正常工作")
        return 0
    else:
        print("\n⚠️ 部分测试失败，请检查服务器状态")
        return 1


if __name__ == "__main__":
    sys.exit(main())
