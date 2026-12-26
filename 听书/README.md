# 悦听书屋 · 听书平台与智能客服

在原有 `customer-service` 和 `ai-service` 内完成听书领域改造，业务数据仍由 `audio-data` 提供。不需要启动电商服务。前端位于 `听书/audio-web`，包含用户端、独立客服中心和调试页，不包含运营或坐席管理界面。

## 快速启动（Docker Compose）

需要 Python 3、可用的 Docker 引擎和 Compose v2。从仓库根目录执行：

```powershell
cd 听书
python scripts/configure.py
docker compose config --quiet
docker compose up --build
```

首次启动会拉取镜像、安装锁定的依赖、创建独立数据库并预置演示数据。等 `web` 启动后打开 [悦听书屋](http://127.0.0.1:5173/)，选择 **小满 · VIP 会员**。客服接口文档在 [customer-service/docs](http://127.0.0.1:8000/docs)。页面通过同源 `/api` 转发，无需在前端填写 API Key。

- `configure.py` 只在 `听书/.env` 不存在时生成随机密码和共享密钥。不要提交该文件，也不要在保留数据库卷的情况下重新生成密码。
- 查看启动状态：`docker compose ps`；排查问题：`docker compose logs --tail 100 audio ai customer web`。`docker compose down` 停止服务并保留命名数据卷。再次启动使用 `docker compose up -d`。
- 默认演示登录与调试功能仅供本机使用。Compose 只映射回环地址的 5173 和 8000；不要将演示登录、调试页或直接接受 `X-User-Id` 的业务服务暴露到公网。
- 如果 Docker 不可用，请参阅 [分服务启动与配置](docs/启动与配置.md)。验证步骤和测试命令见 [验收指南](docs/验收指南.md)。

## 先试这三件事

1. 首页点 **立即收听**，听几秒后暂停。点右下角 **智能客服**，问“刚才听到哪里了？”，在回复卡片中继续播放。
2. 在 **我的订单** 选择 `ORD20240501010` 申请退款。先问“昨天听到哪里了？”，回答后客服会继续追问退款原因。回复“买错了”→“整单退款”，核对明细。想保留样本可以点取消；确认提交会写入真实演示库，**仅创建申请，不代表已到账**。
3. 打开 [客服中心](http://127.0.0.1:5173/customer-service)，新建会话，发送“购买的课程一直播放不了”，补充订单号 `ORD20240501011` 或回复“无订单”，确认后到“我的工单”查看。切换历史会话或刷新页面可以恢复未完成任务。

## 结构与数据

| 组件 | 职责 |
| --- | --- |
| [audio-web](audio-web/) | Vue 3、TypeScript、Pinia。发现、分类、搜索、榜单、专辑、全局播放器、书架、收听记录、会员、订单与售后，支持桌面和移动布局。 |
| [customer-service](../customer-service/) | 验证 JWT，代理允许的业务接口，保存消息、任务栈、状态版本和确认记录，运行 Worker，提供同步、SSE、WebSocket 和会话恢复。 |
| [ai-service](../ai-service/) | 意图与槽位识别、FAQ 和知识检索、工作流、只读工具、确认后写入、执行记录。默认本地规则模式，按需启用 LangChain 模型。 |
| [audio-data](../audio-data/) | MySQL 业务数据，负责用户归属、播放进度、可退明细及退款与工单幂等写入。 |

Compose 使用 MySQL 8.4、PostgreSQL 16（会话和 AI 各一个库）和 Redis 7。Redis 用于事件通知，持久状态以数据库为准。客服页面不直接读取 AI 服务、业务服务或数据库。

**演示范围**：12 张专辑中只有《山谷来信》提供 3 段原创中文合成朗读，音频和封面随前端提供，其他专辑用于信息咨询、会员权限和订单演示。演示订单不是实际支付；不包含支付渠道、自动退款打款或人工工单处理后台。未设置 `TICKET_ETA` 时不承诺处理时间。

## 界面预览

[桌面首页](docs/home.png) · [边听边问](docs/chat.png) · [移动端](docs/mobile.png)
