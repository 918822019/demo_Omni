# 全量实现草案（V1）

## 1. 文档定位

本草案用于将已有方案转化为可评审、可开发、可验收的工程规格。

适用前提：

- 已具备 Omni 模型在线推理能力。
- 输入为摄像头、麦克风、行为日志三路信号。
- 目标是实时情绪评估与会话级分析报告。

## 2. 目标与非目标

### 2.1 目标

- 提供窗口级实时情绪输出（离散标签 + VAD 连续分数）。
- 支持会话管理、授权治理、数据删除与审计。
- 支持低质量输入降级与风险事件触发。
- 支持人工反馈闭环以用于后续优化。

### 2.2 非目标

- 本期不做基础模型训练与大规模再标注。
- 本期不做跨端离线 SDK 发布。
- 本期不做生理传感器接入。

## 3. 术语与关键定义

- 会话 Session：一次连续评估过程。
- 窗口 Window：1 到 3 秒时间片，是实时推理最小单元。
- 同步误差 sync_error_ms：音频、视频、行为日志三路时间对齐误差。
- 低置信输出：可展示但不可直接驱动高风险业务动作。

## 4. 业务流程

1. 客户端获取授权并创建会话。
2. 客户端按窗口采集并预处理音视频，聚合同窗行为特征。
3. 客户端调用实时分析接口提交窗口特征。
4. 服务端进行推理、平滑、事件检测并返回结果。
5. 客户端展示实时状态；必要时触发提醒或人工复核。
6. 会话结束后查询报告，支持后续反馈与数据删除。

## 5. 逻辑架构

### 5.1 客户端

- 采集层：Camera Capture、Mic Capture。
- 预处理层：人脸检测、音频分帧、降噪、质量评估。
- 特征层：Feature Adapter 统一三路特征结构。
- 日志层：Event Logger 记录交互行为。

### 5.2 服务端

- API Gateway：鉴权、限流、租户隔离。
- Session Service：会话状态与授权状态管理。
- Realtime Inference Service：调用 Omni 推理。
- Smoothing & Event Engine：时序平滑与事件触发。
- Report Service：会话统计与摘要生成。
- Audit Service：模型版本、阈值、trace 记录。

### 5.3 存储

- Redis：会话热状态、最新输出缓存。
- OLTP（PostgreSQL/MySQL）：会话元数据、授权记录、反馈记录。
- 对象存储（可选）：短期保留特征快照，不保存原始音视频。
- 日志系统（ELK/ADX 等）：可观测性与审计查询。

## 6. 接口草案清单

完整接口定义见 openapi.emotion.yaml。

### 6.1 会话与治理

- POST /v1/sessions
- GET /v1/sessions/{session_id}
- PATCH /v1/sessions/{session_id}/consent
- DELETE /v1/sessions/{session_id}

### 6.2 实时分析

- POST /v1/realtime/analyze
- GET /v1/sessions/{session_id}/state

### 6.3 报告与反馈

- GET /v1/sessions/{session_id}/report
- POST /v1/sessions/{session_id}/feedback

## 7. 状态机设计

### 7.1 会话状态

- active：可接收实时窗口。
- paused：暂不接收实时窗口，可恢复。
- ended：会话结束，只读状态。

状态转换：

- create -> active
- active -> paused -> active
- active/paused -> ended

### 7.2 授权状态

- granted=true：允许处理 scope 指定数据。
- granted=false：停止相关 scope 处理并执行最小化策略。

当授权被撤回时：

- 若不再允许 audio 或 video，realtime/analyze 返回 423。
- 可继续允许 report 查询（取决于 scope）。

## 8. 质量门控与降级策略

### 8.1 输入质量规则

- 视频不可用：face_presence_ratio 低于阈值。
- 音频不可用：snr_db 低于阈值或 silence_ratio 异常。
- 行为缺失：关键字段缺失或事件频率异常。

### 8.2 降级策略

- 单模态不可用时触发动态降权，返回 quality_flag。
- 双模态不可用时输出 uncertain，并附 low_confidence_reason。
- 连续低置信超过阈值窗口后状态标记为待确认。

## 9. 事件检测规则（初始版本）

- low_mood：valence 持续低于阈值且持续时长超阈值。
- stress_spike：arousal 快速升高并伴随行为错误率升高。
- attention_drop：gaze_stability 与 active_time 同时下降。

建议以规则引擎配置化：

- 阈值按场景（interview/learning/customer_service）分组。
- 支持热更新并记录阈值版本。

## 10. 数据模型草案

### 10.1 session

- session_id, user_id, tenant_id, scenario, status, model_version
- created_at, started_at, ended_at

### 10.2 consent_log

- id, session_id, granted, scope, timestamp, revoked_reason, actor

### 10.3 window_result

- id, session_id, window_id, start_ts, end_ts
- emotion_label, valence, arousal, dominance, confidence
- audio_weight, video_weight, behavior_weight
- quality_flag_json, events_json, trace_id

### 10.4 feedback

- id, session_id, window_id, reviewer_id, corrected_label, notes, created_at

### 10.5 deletion_job

- deletion_job_id, session_id, status, submitted_at, finished_at, result

## 11. 错误码与幂等

### 11.1 错误码

- 400 INVALID_INPUT
- 401 UNAUTHORIZED
- 403 FORBIDDEN
- 404 SESSION_NOT_FOUND
- 409 SESSION_CONFLICT
- 423 CONSENT_REQUIRED
- 429 RATE_LIMITED
- 500 INTERNAL_ERROR

### 11.2 幂等策略

- create session 可支持 Idempotency-Key。
- analyze window 以 session_id + window_id 做去重。
- feedback 以 session_id + window_id + reviewer_id 去重。

## 12. 安全与合规

- 传输：全链路 TLS。
- 鉴权：JWT + 租户隔离。
- 存储：默认不保存原始音视频，只保留必要特征与结果。
- 审计：记录 trace_id、模型版本、阈值版本、操作者。
- 数据删除：支持异步删除任务并可查询结果。

## 13. 可观测性

### 13.1 指标

- 接口延迟 P50/P95/P99。
- 推理吞吐与错误率。
- 低质量输入占比（audio/video/behavior）。
- 标签跳变率、uncertain 占比。

### 13.2 日志字段

- trace_id, session_id, window_id, tenant_id, model_version
- sync_error_ms, confidence, low_confidence_reason

### 13.3 告警

- analyze 接口 5xx 比例超阈值。
- 423 比例异常升高。
- 音频或视频低质量比例持续超阈值。

## 14. 性能目标

- analyze 接口服务端处理时延 P95 < 500ms。
- 可用性 >= 99.9%。
- 单实例并发能力按压测结果定标，支持水平扩展。

## 15. 测试策略

### 15.1 功能测试

- 会话生命周期、授权撤回、删除流程、报告生成。

### 15.2 契约测试

- 对照 OpenAPI 的请求响应字段与错误码校验。

### 15.3 回归测试

- 质量门控阈值变更后的结果稳定性。
- 事件规则变更后的误报率/漏报率。

### 15.4 压测

- 按窗口请求速率压测 analyze。
- 覆盖正常、噪声、弱光、行为缺失等场景。

## 16. 验收标准（Definition of Done）

- 接口实现与 OpenAPI 一致，契约测试通过率 100%。
- analyze P95 达标，关键接口可观测性完整。
- 授权撤回后处理链路可即时生效。
- 会话报告字段完整，人工反馈可入库。
- 删除任务可追踪，审计日志可检索。

## 17. 实施计划（建议）

### 第 1 周

- 冻结字段与错误码。
- 完成 DB 表结构与迁移脚本草案。

### 第 2 周

- 实现 Session 与 Consent 接口。
- 完成鉴权、限流、trace 基础设施。

### 第 3 周

- 实现 analyze 主链路与质量门控。
- 打通 Omni 推理适配层。

### 第 4 周

- 实现状态查询、报告聚合与反馈接口。
- 上线规则引擎初版。

### 第 5 周

- 完成压测、回归、灰度。
- 调优阈值与异常告警。

### 第 6 周

- 完成验收、发布与运行手册。

## 18. 待确认项

- 是否需要 WebSocket 流式通道替代轮询。
- 行为日志字段是否需按业务场景扩展。
- 删除策略是否要求硬删除与冷备联动。
- 是否需要对外提供 SDK（Web/移动端）。
