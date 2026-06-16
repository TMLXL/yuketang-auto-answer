<<<<<<< HEAD
# yuketang-auto-answer
自动写雨课堂章节习题，不提交，需要接入deepseek的api，暂时只支持选择，多选，判断。
=======
# 雨课堂自动答题助手

长江雨课堂章节习题自动答题工具，基于 **OCR + DeepSeek AI** 实现智能识别与作答。

## 功能特性

- 🖱 **可视化框选** — 拖拽框选题目区域和下一题按钮，所见即所得
- 🔍 **RapidOCR 文字识别** — 离线 OCR 引擎，无需联网即可提取题目文本
- 🧠 **DeepSeek AI 答题** — 调用 DeepSeek 大模型理解题目并给出答案
- ✅ **支持多题型** — 单选题、多选题、判断题全覆盖
- 🚀 **全自动循环** — 一键启动后自动答题→点击下一题→循环直至完成
- ⚠️ **异常检测** — 自动标记选项数异常的题目供人工复核
- ⌨ **全局快捷键** — `Ctrl+Shift+A` 开始答题，`Ctrl+Q` 退出

## 环境要求

- Python 3.8+
- Windows 系统（使用 Edge 浏览器）
- DeepSeek API Key（[申请地址](https://platform.deepseek.com/)）

## 快速开始

### 1. 安装依赖

```bash
pip install -r requirements.txt
playwright install msedge
```

### 2. 配置 API Key

```powershell
# PowerShell
$env:DEEPSEEK_API_KEY = "sk-xxxxxxxxxxxxxxxxxxxxxxxx"
```

也可创建 `.env` 文件（参考 `.env.example`）。

### 3. 运行

```bash
python main.py
```

### 4. 使用流程

1. 运行脚本后，浏览器自动打开雨课堂页面
2. 手动扫码登录，进入章节习题页面
3. 在终端按 **Enter** 确认登录完成
4. 按 **Ctrl+Shift+A** 开始：
   - 先拖拽框选**题目+选项区域**
   - 再拖拽框选**下一题按钮**
5. 自动循环答题，完成后弹窗提示

## 快捷键

| 快捷键 | 功能 |
|--------|------|
| `Ctrl+Shift+A` | 开始自动答题循环 |
| `Ctrl+Q` | 退出程序 |
| `ESC` | 框选时取消 |

## 项目结构

```
├── main.py              # 主程序入口，快捷键调度
├── browser_auto.py      # 浏览器自动化（Playwright）
├── deepseek_api.py      # OCR 识别 + DeepSeek AI 答题
├── region_selector.py   # 屏幕区域框选工具（Tkinter）
├── config.py            # 配置文件（API Key 等）
├── requirements.txt     # Python 依赖
└── .env.example         # 环境变量模板
```

## 技术栈

- [Playwright](https://playwright.dev/) — 浏览器自动化
- [RapidOCR](https://github.com/RapidAI/RapidOCR) — 离线 OCR 文字识别
- [DeepSeek API](https://platform.deepseek.com/) — AI 答题推理
- [Tkinter](https://docs.python.org/3/library/tkinter.html) — 区域框选 GUI
- [Keyboard](https://github.com/boppreh/keyboard) — 全局快捷键监听
- [PyAutoGUI](https://pyautogui.readthedocs.io/) — 屏幕点击操作

## 注意事项

- 仅支持 **长江雨课堂** (`changjiang.yuketang.cn`)
- 浏览器使用 **Edge**，如需切换请修改 `browser_auto.py` 中的 `channel` 参数
- 如遇代理问题，请设置 `NO_PROXY=*` 环境变量
- 本工具仅供学习交流，请勿用于违规用途

## License

MIT
>>>>>>> 91ed483 (feat: 雨课堂自动答题助手 - 基于OCR+DeepSeek AI)
