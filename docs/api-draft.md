# API 草案设计说明

本文档对应 [openapi.emotion.yaml](../openapi.emotion.yaml)，用于落地“摄像头 + 麦克风 + 行为反馈”的实时情绪评估接口。

## 1. 设计目标

- 支持实时窗口级推理（建议 1-3 秒窗口）。
- 支持会话化管理，便于灰度、审计、回放和报告生成。
- 支持隐私治理（授权更新、删除请求、审计追踪）。

## 2. 接口分层

- Session 层：创建会话、查询会话状态。
- Realtime 层：上传窗口特征并返回实时情绪结果。
- Report 层：查询会话报告、提交人工反馈。
- Governance 层：授权状态变更、数据删除。

## 3. 推荐调用时序

1. 调用 `POST /v1/sessions` 创建会话。
2. 终端侧每 1-3 秒调用 `POST /v1/realtime/analyze` 上传一个对齐窗口。
3. 面板可按需调用 `GET /v1/sessions/{session_id}/state` 拉取最新状态。
4. 会话结束后调用 `GET /v1/sessions/{session_id}/report` 获取汇总。
5. 若有人工纠偏，调用 `POST /v1/sessions/{session_id}/feedback`。
6. 若用户撤回授权或请求删除，调用 `PATCH /v1/sessions/{session_id}/consent` 和 `DELETE /v1/sessions/{session_id}`。

## 4. 关键字段约束

- `window.sync_error_ms`：建议小于 100ms，用于监控音视频与行为日志对齐质量。
- `quality_flag`：用于判定结果是否可直接用于业务决策。
- `modality_weight`：建议满足音频、视频、行为三者权重和约等于 1。
- `emotion_label` + `vad_score`：离散 + 连续双输出，便于规则引擎与分析模型共同使用。

## 5. 错误码建议

- `400 INVALID_INPUT`：输入结构错误、字段范围非法。
- `404 SESSION_NOT_FOUND`：会话不存在或已过期。
- `409 SESSION_CONFLICT`：会话状态冲突（例如已结束仍推理）。
- `423 CONSENT_REQUIRED`：授权不足，不允许继续处理。
- `429 RATE_LIMITED`：超过调用频率限制。

## 6. 最小可用实现（MVP）建议

- 第一阶段只实现 5 个接口：
- `POST /v1/sessions`
- `POST /v1/realtime/analyze`
- `GET /v1/sessions/{session_id}/state`
- `GET /v1/sessions/{session_id}/report`
- `PATCH /v1/sessions/{session_id}/consent`

## 7. 非功能性要求（建议）

- 延迟目标：`/v1/realtime/analyze` P95 < 500ms（不含端侧采集时延）。
- 可观测性：所有接口返回 `trace_id`，并记录模型版本与阈值快照。
- 安全：全链路 TLS，JWT 鉴权，按租户隔离会话数据。

## 8. 示例：实时推理请求

```json
{
  "session_id": "58e6f770-f4f2-4cc0-aa0f-4ca8f4d7f71f",
  "window": {
    "window_id": "w-000091",
    "start_ts": "2026-04-08T09:01:21.000Z",
    "end_ts": "2026-04-08T09:01:23.000Z",
    "sync_error_ms": 42
  },
  "video": {
    "frame_rate": 20,
    "face_presence_ratio": 0.96,
    "blur_score": 0.08,
    "low_light_ratio": 0.03,
    "au_summary": { "AU12": 0.35, "AU4": 0.21 },
    "gaze_stability": 0.82,
    "head_pose_variance": 0.12
  },
  "audio": {
    "sample_rate_hz": 16000,
    "snr_db": 21.5,
    "silence_ratio": 0.15,
    "speech_rate_wpm": 132,
    "pitch_mean_hz": 182,
    "energy_mean": 0.47,
    "sentiment_text_hint": "I feel a little stressed"
  },
  "behavior": {
    "event_count": 14,
    "active_time_ms": 1800,
    "error_count": 1,
    "click_rate": 2.1,
    "dwell_time_ms": 900,
    "response_latency_ms": 460
  }
}
```

## 9. 示例：实时推理响应

```json
{
  "session_id": "58e6f770-f4f2-4cc0-aa0f-4ca8f4d7f71f",
  "window_id": "w-000091",
  "emotion_label": "neutral",
  "vad_score": {
    "valence": 0.12,
    "arousal": 0.41,
    "dominance": -0.08
  },
  "confidence": 0.84,
  "quality_flag": {
    "audio_ok": true,
    "video_ok": true,
    "behavior_ok": true,
    "low_confidence_reason": null
  },
  "modality_weight": {
    "audio": 0.35,
    "video": 0.45,
    "behavior": 0.2
  },
  "trend_30s": "stable",
  "events": []
}
```
