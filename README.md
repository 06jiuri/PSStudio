# PSStudio 2.0

用 JSON 操作 Windows 桌面版 Photoshop。可以从空白画布建立分层设计，也可以在素材副本上批量添加水印。支持桌面界面、命令行，以及能执行本机命令的 AI 助手。无需模型密钥。

## 在 Windows 上运行

需要 64 位 Windows、支持 COM 和 JSX 的已激活 Photoshop、Windows Script Host，以及带 Tk 的 Python 3.12。中文示例使用微软雅黑。录制过程视频需另装 FFmpeg。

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

## 授权

采用 [MIT + NO CLAUDE](./LICENSE)（MITNC-1.0）源码公开许可证，排除 Anthropic 等协议列明的主体。项目不含 Adobe Photoshop、客户文件或 Python 运行环境。
