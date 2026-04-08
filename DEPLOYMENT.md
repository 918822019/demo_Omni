# 🚀 服务器部署清单

## 预检查清单

### 硬件验证

- [ ] GPU 内存 ≥ 16GB（运行 `nvidia-smi`）
- [ ] 可用磁盘空间 ≥ 25GB（运行 `df -h`）
- [ ] 总内存 ≥ 32GB（运行 `free -h`）

### 软件验证

- [ ] Python 3.9+ 已安装（运行 `python3 --version`）
- [ ] CUDA 11.8+ 已安装（运行 `nvcc --version`）
- [ ] cuDNN 已配置（应该会在 pip install torch 时自动处理）

## 快速部署步骤

### 第 1 步：克隆和基础设置（5 分钟）

```bash
# 登录服务器
ssh user@your-server

# 克隆项目
cd /opt
git clone <repo-url>
cd demo_Omni

# 创建虚拟环境
python3 -m venv .venv
source .venv/bin/activate

# 安装依赖
pip install -r requirements.txt
```

### 第 2 步：环境配置（2 分钟）

```bash
# 复制配置文件
cp .env.example .env

# 编辑配置（可选，默认已可用）
vim .env
```

**配置说明：**

```
OMNI_MODEL_ID=Qwen/Qwen2.5-Omni-7B
OMNI_DEVICE=cuda             # 🔧 改 cpu 可用 CPU 推理（但慢 5-10 倍）
USE_FLASH_ATTN=true          # 推荐启用，加快 30%
```

### 第 3 步：测试启动（30-60 分钟，首次）

```bash
# 首次启动会自动从 ModelScope 下载模型
python3 -c "from app.config import get_omni_model; m, p = get_omni_model(); print('✅ 模型加载成功')"
```

**预期输出:**

```
Loading checkpoint shards: 100%|██████████| 2/2 [00:XX<00:00, XXs/it]
✅ 模型加载成功
```

### 第 4 步：启动 API 服务

#### 方案 A：开发模式（快速测试）

```bash
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

#### 方案 B：生产模式（推荐）

```bash
# 使用 Gunicorn + Uvicorn
pip install gunicorn python-multipart
gunicorn app.main:app \
  --workers 1 \
  --worker-class uvicorn.workers.UvicornWorker \
  --bind 0.0.0.0:8000 \
  --timeout 120 \
  --access-logfile - \
  --error-logfile -
```

#### 方案 C：后台运行（推荐）

```bash
# 使用 systemd 或 supervisor

# 选项 1: screen
screen -S omni-api
uvicorn app.main:app --host 0.0.0.0 --port 8000
# 按 Ctrl+A, D 分离

# 选项 2: nohup
nohup uvicorn app.main:app --host 0.0.0.0 --port 8000 > omni.log 2>&1 &

# 选项 3: systemd（最推荐）
# 创建 /etc/systemd/system/omni-api.service
sudo systemctl start omni-api
sudo systemctl enable omni-api  # 开机自启
```

### 第 5 步：验证服务

```bash
# 健康检查
curl http://localhost:8000/healthz
# 预期: {"status":"ok"}

# API 文档
curl http://localhost:8000/docs
# 在浏览器中访问

# 测试 API
curl -X POST http://localhost:8000/v1/sessions \
  -H "Content-Type: application/json" \
  -d '{"user_id":"test","scenario":"interview","consent":{"granted":true,"scope":["audio","video","behavior","report"],"timestamp":"2026-04-08T10:00:00Z"}}'
```

## 常见问题处理

### 1. CUDA 不可用

**错误：** `RuntimeError: CUDA out of memory`

**解决：**

```bash
# 方案 A：使用 CPU 推理（慢但能跑）
sed -i 's/OMNI_DEVICE=cuda/OMNI_DEVICE=cpu/' .env

# 方案 B：检查 GPU 占用
nvidia-smi

# 方案 C：限制显存增长
export CUDA_VISIBLE_DEVICES=0  # 只用第一张卡
```

### 2. 模型下载超时

**错误：** `ConnectionError`, `TimeoutError`

**解决：**

```bash
# 方案 A：配置 ModelScope 镜像（中国用户推荐）
export MODELSCOPE_CACHE=~/.cache/modelscope/models
python3 download_model.py

# 方案 B：手动下载到本地后转移
# 下载地址: https://modelscope.cn/models/Qwen/Qwen2.5-Omni-7B
# 放到 ~/.cache/modelscope/models/Qwen/Qwen2-5-Omni-7B/

# 方案 C：使用代理
export HTTP_PROXY=http://proxy:8080
export HTTPS_PROXY=http://proxy:8080
python3 download_model.py
```

### 3. 推理缓慢

**问题：** 推理耗时 >5 秒

**诊断：**

```bash
# 检查 GPU 使用
nvidia-smi -l 1  # 每秒刷新

# 检查是否使用 Flash Attention
grep "flash_attention" .env
```

**优化：**

```bash
# 1. 启用 Flash Attention 2（推荐）
echo "USE_FLASH_ATTN=true" >> .env

# 2. 检查 CUDA 版本兼容性
torch.cuda.is_available()
torch.__version__

# 3. 减少输入尺寸（如果可能）
# 编辑 app/omni_inference.py，调整图像/音频分辨率
```

## 监控与日志

### 实时监控

```bash
# 监控 GPU
watch -n 1 nvidia-smi

# 监控进程
watch -n 1 'ps aux | grep uvicorn'

# 查看日志
tail -f omni.log
```

### 性能指标

```bash
# 压力测试（需要 stress-ng）
apt install stress-ng
stress-ng --cpu 4 --io 2 --vm 1 --vm-bytes 8G --timeout 60s
```

## Docker 部署（可选）

### 快速部署

```bash
# 1. 构建镜像
docker build -t omni-emotion:latest .

# 2. 运行容器
docker run --gpus all \
  -p 8000:8000 \
  -v ~/.cache/modelscope:/root/.cache/modelscope \
  -e OMNI_DEVICE=cuda \
  -e USE_FLASH_ATTN=true \
  omni-emotion:latest
```

### Kubernetes 部署（企业）

```yaml
# deployment.yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: omni-emotion-api
spec:
  replicas: 1 # 单副本（模型加载成本高）
  template:
    spec:
      containers:
        - name: api
          image: omni-emotion:latest
          ports:
            - containerPort: 8000
          resources:
            limits:
              nvidia.com/gpu: "1"
              memory: "32Gi"
            requests:
              nvidia.com/gpu: "1"
              memory: "32Gi"
          env:
            - name: OMNI_DEVICE
              value: "cuda"
            - name: USE_FLASH_ATTN
              value: "true"
```

## 后续优化

### 短期（1-2 周）

- [ ] 添加请求日志和性能追踪
- [ ] 配置 Prometheus 指标导出
- [ ] 设置告警阈值

### 中期（1 个月）

- [ ] 集成数据库持久化（PostgreSQL）
- [ ] 添加身份认证（JWT）
- [ ] 实现请求限流（Rate Limiter）

### 长期（2-3 个月）

- [ ] 用自有数据微调模型
- [ ] 部署多副本负载均衡
- [ ] 集成 CI/CD 自动部署

## 联系支持

遇到问题？

1. 查阅 README.md 故障排除章节
2. 检查日志：`tail -f omni.log`
3. 提交 Issue：包含 GPU 型号、CUDA 版本、错误日志
