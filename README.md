# codex-usage-widget
Codex 使用额度桌面小组件,实时显示剩余配额
# Codex 使用额度桌面小组件

一个 Windows 桌面小工具,实时显示 OpenAI Codex 的使用额度情况,支持透明背景常驻桌面。

## 功能

- 显示 5 小时滚动额度剩余百分比
- 显示每周额度剩余百分比及重置时间
- 每 5 分钟自动刷新
- 支持透明背景(仅 Windows),可拖动到屏幕任意位置

## 使用前提

- 已在本机安装并登录过 [Codex CLI](https://github.com/openai/codex)(即 `~/.codex/auth.json` 文件已存在)
- 安装 Python 3

## 安装

```bash
pip install requests
```

## 运行

将文件重命名为 `codex_usage_widget.pyw`,直接双击运行(不会弹出黑色命令行窗口)。

也可以用命令行运行:

```bash
pythonw codex_usage_widget.py
```

## 开机自启动(可选)

1. 右键该文件 → 创建快捷方式
2. 按 `Win + R`,输入 `shell:startup` 打开启动文件夹
3. 把快捷方式拖进去即可

## ⚠️ 注意事项

- 本工具依赖一个**非官方的、未公开文档化的内部接口**(`chatgpt.com/backend-api/wham/usage`),OpenAI 随时可能调整或下线该接口,导致工具失效
- 工具只读取本机已有的 Codex CLI 登录凭证,不会上传任何数据到第三方
- 仅在 Windows 上完整支持(透明背景效果依赖 Windows 特有 API),Mac/Linux 可运行但背景为不透明深色

## License

MIT
