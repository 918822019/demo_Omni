# 🎭 Qwen-Omni 情绪识别服务

基于 **Qwen2.5-Omni** 多模态模型的端到端情绪识别 API 服务。支持实时视频帧 + 音频的情绪分析。

## 📋 系统要求

### 硬件

- **GPU**: NVIDIA T4 及以上（最少 16GB VRAM）；建议 A10/A100
- **内存**: 至少 32GB RAM（模型加载需要）
- **存储**: 至少 25GB 可用空间（模型文件 ~15GB）
- **网络**: 稳定的国际网络或 ModelScope 镜像访问

### 软件

- Python 3.9+
- CUDA 11.8+ （用于 GPU 推理）
- cuDNN 8.x+

## 🚀 快速开始

### 1. 克隆并进入项目

```bash
git clone <repo-url>
cd demo_Omni
```

### 2. 设置 Python 环境

```bash
python3 -m venv .venv
source .venv/bin/activate  # Linux/macOS
# 或 .venv\Scripts\activate  # Windows
```

### 3. 安装依赖

```bash
pip install -r requirements.txt
```

### 4. 配置环境变量

```bash
cp .env.example .env
# 编辑 .env（可选），默认配置已足够
cat .env
```

**配置说明：**

```
OMNI_MODEL_ID=Qwen/Qwen2.5-Omni-7B    # ModelScope 模型 ID
OMNI_DEVICE=cuda                       # gpu 推理设备（cuda 或 cpu）
USE_FLASH_ATTN=true                    # 启用 Flash Attention 2（加速 ~30%）
```

### 5. 启动服务

```bash
# 首次启动会自动从 ModelScope 下载模型（~20-30 分钟）
uvicorn app.main:app --reload --port 8000
```

### 6. 访问 API

- **Swagger 文档**: http://127.0.0.1:8000/docs
- **ReDoc 文档**: http://127.0.0.1:8000/redoc
- **健康检查**: http://127.0.0.1:8000/healthz

## 📡 API 使用示例

### 创建会话

```bash
curl -X POST "http://127.0.0.1:8000/v1/sessions" \
  -H "Content-Type: application/json" \
  -d '{
    "user_id": "user123",
    "scenario": "interview",
    "consent": {
      "granted": true,
      "scope": ["audio", "video", "behavior", "report"],
      "timestamp": "2026-04-08T10:00:00Z"
    }
  }'
```

### 实时情绪分析

```bash
curl -X POST "http://127.0.0.1:8000/v1/realtime/analyze" \
  -H "Content-Type: application/json" \
  -d '{
    "session_id": "<session_id>",
    "window": {
      "window_id": "w001",
      "start_ts": "2026-04-08T10:00:00Z",
      "end_ts": "2026-04-08T10:01:00Z",
      "sync_error_ms": 0
    },
    "video": {
      "video_frame_base64": "<JPEG base64 编码的单帧图像>"
    },
    "audio": {
      "audio_data_base64": "<WAV base64 编码的音频片段>",
      "sample_rate_hz": 16000
    },
    "behavior": {
      "event_count": 0,
      "active_time_ms": 1000,
      "error_count": 0
    }
  }'
```

响应示例：

```json
{
  "session_id": "<uuid>",
  "window_id": "w001",
  "emotion_label": "happy",
  "vad_score": {
    "valence": 0.8,
    "arousal": 0.6,
    "dominance": 0.7
  },
  "confidence": 0.85,
  "quality_flag": {
    "audio_ok": true,
    "video_ok": true,
    "behavior_ok": true,
    "low_confidence_reason": null
  },
  "modality_weight": {
    "audio": 0.33,
    "video": 0.33,
    "behavior": 0.34
  },
  "trend_30s": "stable",
  "events": []
}
```

## 📁 项目结构

```
demo_Omni/
├── app/
│   ├── __init__.py
│   ├── main.py              # FastAPI 应用入口
│   ├── config.py            # 环境配置 + 模型单例
│   ├── models.py            # Pydantic 数据模型
│   ├── service.py           # 业务逻辑层
│   ├── api.py               # API 路由定义
│   └── omni_inference.py    # Qwen-Omni 推理适配层
├── docs/
│   ├── api-draft.md         # API 设计文档
│   ├── full-draft.md        # 完整技术规格
│   └── README.md            # 文档索引
├── openapi.emotion.yaml     # OpenAPI 3.1.0 规范
├── plan.md                  # 功能需求文档
├── requirements.txt         # 依赖列表
├── .env.example             # 环境变量模板
├── download_model.py        # 模型预热脚本
└── README.md                # 本文件
```

## ⚙️ 核心组件

### `app/config.py`

- 环境变量管理（OMNI_MODEL_ID, OMNI_DEVICE, USE_FLASH_ATTN）
- 全局模型单例（进程启动时加载一次）

### `app/omni_inference.py`

- Base64 图像/音频解码
- 调用 Qwen-Omni 推理
- 情绪标签解析（happy/sad/angry/fear/surprise/disgust/neutral）
- VAD 分数映射

### `app/service.py`

- 会话生命周期管理
- 实时情绪分析编排
- 趋势计算和事件检测
- 报告生成

### `app/api.py`

- 8 个 RESTful 端点（创建/查询会话、实时分析、反馈、报告）
- 异步推理调用

## 🔍 故障排除

### 模型下载失败

**问题**: `ModuleNotFoundError: No module named 'modelscope'`

**解决**:

```bash
pip install modelscope
```

**问题**: `CUDA out of memory`

**解决**:

- 减小批处理大小（当前为 1）
- 使用 CPU 推理: 修改 `.env` 中 `OMNI_DEVICE=cpu`（速度会降低 5-10 倍）
- 启用梯度检查点或量化（见下方高级配置）

### 服务器超时

**问题**: Docker 容器内首次启动超时

**解决**:

1. 在服务器上预执行 `python3 download_model.py`
2. 或在容器启动前挂载已下载的模型缓存

### 推理精度问题

**问题**: 情绪识别不准确

**分析**:

- 当前使用 Qwen-Omni 的通用推理，未针对情绪领域微调
- 建议收集人工标注数据后重新微调

## 🔧 高级配置

### 启用 Flash Attention 2（推荐）

```bash
# .env
USE_FLASH_ATTN=true
```

性能提升：~30% 速度，~20% 显存节省

### CPU 推理（开发环境）

```bash
# .env
OMNI_DEVICE=cpu
```

推理速度: ~3-5 秒/帧（GPU 为 100-300ms）

### 自定义情绪解析 Prompt

编辑 `app/omni_inference.py` 中的 system_content：

```python
"content": [
    {
        "type": "text",
        "text": "你的自定义 prompt..."  # 改这里
    }
]
```

## 📊 性能指标

| 指标         | 数值                |
| ------------ | ------------------- |
| 推理延迟     | 100-300ms（GPU T4） |
| 模型加载时间 | 30-60 秒（首次）    |
| 显存占用     | ~16GB（7B 模型）    |
| QPS（单机）  | 3-4 请求/秒         |

## 🚢 部署到生产

### Docker 服务器（推荐）

```dockerfile
FROM nvcr.io/nvidia/cuda:11.8.0-runtime-ubuntu22.04

WORKDIR /app
COPY . /app

RUN apt-get update && apt-get install -y python3-pip
RUN pip install -r requirements.txt

# 预热模型（可选，加快首次启动）
RUN python3 download_model.py

EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
```

构建与运行：

```bash
docker build -t omni-emotion-api .
docker run --gpus all -p 8000:8000 omni-emotion-api
```

### 使用 Gunicorn（多进程）

```bash
pip install gunicorn python-multipart
gunicorn app.main:app --workers 1 --worker-class uvicorn.workers.UvicornWorker --bind 0.0.0.0:8000
```

⚠️ **注意**: 仅推荐 1 个 worker（模型加载成本高），使用 nginx 做负载均衡

### 监控与日志

添加 APM 观测（推荐）：

```python
# app/main.py 中添加
from opentelemetry import trace
from opentelemetry.exporter.jaeger.thrift import JaegerExporter
# ... 配置代码
```

## 📝 API 文档

完整 OpenAPI 规范: [openapi.emotion.yaml](openapi.emotion.yaml)

关键端点：

- `POST /v1/sessions` - 创建情绪分析会话
- `POST /v1/realtime/analyze` - 实时情绪分析
- `GET /v1/sessions/{session_id}/report` - 生成会话报告
- `DELETE /v1/sessions/{session_id}` - 删除会话和数据

## 🤝 前端集成

### 视频/音频编码示例（JavaScript）

```javascript
// 获取视频帧 base64
const canvas = document.createElement("canvas");
const ctx = canvas.getContext("2d");
ctx.drawImage(videoElement, 0, 0);
const videoFrameBase64 = canvas.toDataURL("image/jpeg").split(",")[1];

// 获取音频 base64
const audioContext = new AudioContext();
const processor = audioContext.createScriptProcessor(4096);
// ... 处理音频
const audioDataBase64 = btoa(String.fromCharCode.apply(null, audioBuffer));

// 调用 API
fetch("http://api-server:8000/v1/realtime/analyze", {
  method: "POST",
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify({
    session_id: sessionId,
    window: {
      /* ... */
    },
    video: { video_frame_base64: videoFrameBase64 },
    audio: { audio_data_base64: audioDataBase64, sample_rate_hz: 16000 },
    behavior: {
      /* ... */
    },
  }),
});
```

## 📄 许可证

MIT

## 👥 联系方式

Issues & PRs 欢迎！
