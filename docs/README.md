# 文档索引

## 推荐阅读顺序

1. plan.md
2. docs/full-draft.md
3. openapi.emotion.yaml
4. docs/api-draft.md

## 各文档作用

- plan.md
  - 方案目标、三位一体定义、架构与里程碑。

- docs/full-draft.md
  - 完整工程草案：状态机、数据模型、降级策略、测试、验收标准。

- openapi.emotion.yaml
  - 接口契约主文件，可用于后端实现与契约测试。

- docs/api-draft.md
  - 接口调用说明与示例请求响应。

## 下一步实施建议

- 先按 openapi.emotion.yaml 生成服务端骨架。
- 再按 full-draft 的数据模型建立数据库迁移。
- 最后联调实时 analyze 与报告链路。
