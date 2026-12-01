# exile-updater

单文件 Bash CLI，用于生成 Python 3.12+ 的 FastAPI 服务。

```bash
./init_fastapi_project.sh --name demo-service --target /tmp/demo-service
cd /tmp/demo-service
uv sync
uv run alembic upgrade head
uv run local_run.py
```

默认开发端口 7777，健康检查位于 `/api/v1/health`，接口文档位于 `/docs`。开发与测试使用 SQLite，Redis 和调度器按需开启。生成项目的 README 提供配置、迁移和测试命令。

| 参数 | 用途 |
| --- | --- |
| `-n, --name` | 项目名，默认 `exile_updater`。连字符在数据库文件名和队列名中转换为下划线。 |
| `-a, --author` | Python 文件头作者，默认 `yangyuexiong`。 |
| `-t, --target` | 输出目录，默认当前目录。 |
| `--table-prefix` | 生成时固定的数据库表名前缀，默认空。例如 `demo_`。 |
| `--dry-run` | 查看待生成文件。 |
| `--force` | 重写模板清单内的文件。默认跳过已有文件。 |
| `--skip-assets` | 跳过 Swagger 静态资源下载，文档页使用 CDN 回退。 |
| `-h, --help` | 显示命令帮助。 |

## 维护骨架

在 `templates/fastapi/` 修改模板，在 `tools/initializer.sh.in` 修改 CLI 参数和写入逻辑。运行以下命令同步独立脚本和仓库内可运行的默认样例，并检查两者是否过期。

```bash
python3 tools/build_scaffold.py
python3 tools/build_scaffold.py --check
uv sync
uv run pytest
uv run ruff check .
```

## 已使用旧骨架的项目

本版的 `/` 和 `/api/v1/health` 都将原有的 `status` 字段移入 `data`。令牌鉴权需要显式启用 Redis，调用方可按 HTTP 401 或 404 判断鉴权和用户查找失败。SQLite、MySQL、PostgreSQL 均通过 Alembic 管理表结构。

已有数据库应先核对表名、字段、约束和注释，再编写适用于现有数据的迁移。初始迁移面向空库；`--force` 会覆盖同名源码、环境配置和初始迁移。升级已有项目时可先生成到新目录，按差异合并。
