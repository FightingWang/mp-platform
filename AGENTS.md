# AGENTS.md

本文件约定 Codex/自动化代理在当前 `mp-platform` 项目中的协作、开发、验证和交付方式。默认少打断、直接改代码交付，并在安全边界内优先并行推进。

## 项目概览

- 产品：Content Studio，商业化微信公众号内容创作与运营平台。
- 后端：Python + FastAPI + SQLAlchemy，入口为 `main.py` / `web.py`。
- 前端：Vue 3 + Vite，目录为 `web_ui`。
- 数据库：默认 SQLite，推荐 PostgreSQL。
- 容器启动：推荐使用 `compose/docker-compose-postgresql.yaml`。
- 默认访问地址：`http://127.0.0.1:8001`。
- 默认管理员：`admin` / `admin@123`。

## 默认工作流

1. 先读当前仓库结构、README、compose、配置和测试命令，再动手。
2. 默认以代码改动和可运行验证为交付目标；文档只做必要沉淀。
3. 多技术栈任务并行拆分：定位、后端、前端、数据/部署、验证可同时推进。
4. 修改前先确认是否存在用户未提交改动；不得回滚无关改动。
5. 每轮改动后至少执行关键路径验证，并如实汇报成功、失败或未执行原因。

## 目录职责

- `apis/`：FastAPI API 路由。
- `core/`：配置、数据库、模型、服务与业务核心。
- `driver/`：公众号、浏览器、授权等外部驱动。
- `jobs/`：定时任务。
- `views/`、`public/templates/`：服务端页面模板。
- `web_ui/`：Vue 管理端。
- `compose/`：Docker Compose 启动文件。
- `script/`：部署、启动、迁移和运维脚本。
- `tests/`：pytest 自动化测试。
- `docs/`：项目文档、计划、记录、报告。

## 本地开发

后端本地启动：

```bash
pip install -r requirements.txt
cp config.example.yaml config.yaml
python init_sys.py
python main.py -job True -init False
```

前端本地构建：

```bash
cd web_ui
npm install
npm run build
```

运行测试：

```bash
python -m pytest
```

## Docker + PostgreSQL 推荐启动

使用仓库推荐方式启动：

```bash
cd compose
docker compose -f docker-compose-postgresql.yaml up -d --build
```

验证：

```bash
docker compose -f compose/docker-compose-postgresql.yaml ps
curl http://127.0.0.1:8001/api/docs
```

停止：

```bash
cd compose
docker compose -f docker-compose-postgresql.yaml down
```

如需清理 PostgreSQL 数据卷，必须先确认用户允许，再执行带 `-v` 的清理命令。

## 配置约定

- 运行配置来自 `config.yaml`，默认由 `config.example.yaml` 复制生成。
- 容器环境通过 compose 注入，核心变量包括：
  - `DB=postgresql://rss_user:pass123456@postgres:5432/we_mp_rss`
  - `USERNAME=admin`
  - `PASSWORD=admin@123`
  - `WEB_NAME=商业化内容创作平台`
- 密钥、AI Key、AK/SK 等敏感值只允许通过环境变量或本地忽略文件注入，不得提交到仓库。
- `.env.deploy` 是本地部署密钥文件，已在 `.gitignore` 中忽略。

## 代码规范

- 优先沿用现有 FastAPI 路由、SQLAlchemy 模型和服务层风格。
- 数据库字段、模型和接口契约改动必须同步检查初始化、迁移、测试和前端调用。
- 前端改动优先复用 `web_ui/src/api`、`web_ui/src/views`、`web_ui/src/components` 的既有结构。
- 不做无关重构，不批量格式化无关文件。
- 新增注释应解释复杂意图，避免重复代码字面含义。

## 验证标准

- 后端改动优先跑相关 pytest；影响面不明确时跑 `python -m pytest`。
- 前端改动至少跑 `npm run build`。
- 容器或部署改动必须执行 compose 配置校验、构建或启动验证。
- 页面行为改动优先用浏览器或 Playwright 做关键路径验证。

## 安全边界

- 不执行 `git reset --hard`、强制删除、清库、清卷等不可逆操作，除非用户明确要求。
- 不落盘用户提供的 token、密码、API Key。
- 不修改生产发布配置或外部契约，除非任务明确要求并给出回滚方式。
