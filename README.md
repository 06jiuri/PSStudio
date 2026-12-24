# PSStudio 3.0

通过桌面界面、命令行或 MCP 操作 Windows 桌面版 Photoshop。用 JSON 描述分层绘制、PSD 改稿、智能对象套图、照片调色、抠图和批量导出。工作室本地运行无需模型密钥。

## 在 Windows 上运行

建议使用短路径并在可写目录中解压源码。需要 64 位 Windows、支持 COM 和 JSX 的已激活 Photoshop、Windows Script Host，以及带 Tk 的 Python 3.12。中文示例使用微软雅黑。录制过程视频需另装 FFmpeg。

在源码目录打开 PowerShell，执行以下命令。

~~~powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\ps.cmd check .\示例-图文名片.json
.\ps.cmd draw check .\示例.json
~~~

以上两项检查只验证方案。保存手头工作，打开 Photoshop 并关闭弹窗，再执行以下命令生成名片。每次使用新的输出目录。

~~~powershell
.\ps.cmd doctor
.\ps.cmd run .\示例-图文名片.json --out .\orders\card-01
~~~

使用 `.\ps.cmd gui` 打开工作室，或用 `.\ps.cmd help` 查看动作和参数。一次只运行一个任务。仅对已审查的可信脚本使用 `--jsx`，它可以执行原生代码。

## 3.0 工作流

| 任务 | 入口 |
| --- | --- |
| 批量水印、智能对象套图 | 参考 [批量水印](示例-批量水印.json)、[样机制版](示例-样机制版.json)、[套图](示例-套图.json)。输入按 --input 顺序从 1 编号 |
| 曲线、色阶、色彩平衡、色相、模糊 | [调色示例](示例-调色.json)，支持叠加渐变、描边、发光和投影 |
| 读取 PSD 结构、导出独立图层 | `.\ps.cmd analyze 文件.psd` 和 `.\ps.cmd parts 文件.psd --out .\orders\layers-01` |
| 从参考图提取轮廓、中心线和色块 | `.\ps.cmd trace 参考.png --vtracer --lineart --linefiller --out 新方案.json`，可单选工具。用 draw check 检查后再 draw render |
| 本地 CPU 抠图 | 首次手动运行 `.\.venv\Scripts\python.exe setup_model.py`，从 rembg 下载 U²-NetP 并检查 SHA-256。此后可离线运行 [抠图示例](示例-AI抠图.json) |

## DeepSeek Harness 与其他 MCP 客户端

需要能在安装了 Photoshop 的 Windows 桌面启动本地进程的客户端。先从仓库根目录运行以下命令。

~~~powershell
.\.venv\Scripts\python.exe -X utf8 harness.py
~~~

脚本生成当前路径的配置，启动本地 stdio 服务，检查 8 个工具和示例方案。以下接入方式选一种即可。

- DeepSeek Harness 支持配置补丁时，在启动参数中加入 `--patch .\本机配置\harness.yml`。可先运行 `dsh headless --patch .\本机配置\harness.yml --dump-config` 检查是否出现 mcp-psstudio。请勿用补丁覆盖原配置。
- 其他客户端按需导入 `本机配置\MCP.json`，或按其中的 command、args、cwd 添加 psstudio。建议超时 600 秒。换电脑或移动目录后请重建虚拟环境并重新生成配置。

首次使用可发送以下提示词。

> 先用 studio_guide 和 studio_status 检查连接。用 studio_check 验证一个 600×400 的双色几何名片方案，再用 studio_run 生成分层 PSD 和 PNG。使用新的任务名，不覆盖原件。用 studio_inspect_psd 报告图层和输出路径。未经我确认不要发送预览。

另有 studio_draw、studio_export_layers、studio_preview。文件输入限制在素材和 orders 目录。预览会把输出 PNG 缩略图返回给模型，PSD 分析也可能返回文档文字。仅在授权范围内接入客户端。MCP 不提供任意 JSX 执行。

## 验证与升级

- `.\.venv\Scripts\python.exe -X utf8 自检.py` 运行离线板绘检查。
- `.\.venv\Scripts\python.exe -X utf8 harness.py --full` 串行调用全部 8 个工具，使用本地测试客户端和真实 Photoshop。
- 安装抠图模型后运行 `.\.venv\Scripts\python.exe -X utf8 验收.py orders\test-v3` 测试样机、调色、样式、透明背景、图层导出和 PSD 复开。请指定未创建的输出目录。
- [2.0 源码](https://github.com/06jiuri/PSStudio/tree/v2.0.0) 可独立使用。建议在新目录部署 3.0，保留旧项目及运行环境。

## 授权

沿用 [MIT + NO CLAUDE](./LICENSE)（MITNC-1.0）源码公开许可证，排除 Anthropic 等协议列明的主体。此许可含使用主体限制，不属于 OSI 定义的开源许可。第三方代码按[各自许可](第三方组件.md)使用。源码不含 Photoshop、客户文件、模型权重、账号或 Python 运行环境。
