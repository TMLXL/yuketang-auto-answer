"""
配置文件
"""
import os

# ============================================================
# DeepSeek API 配置
# 请设置环境变量 DEEPSEEK_API_KEY 或在下方直接填写
# ============================================================
DEEPSEEK_API_KEY = os.environ.get("DEEPSEEK_API_KEY", "")
DEEPSEEK_BASE_URL = os.environ.get("DEEPSEEK_BASE_URL", "https://api.deepseek.com")
DEEPSEEK_MODEL = os.environ.get("DEEPSEEK_MODEL", "deepseek-chat")

# ============================================================
# 浏览器配置
# ============================================================
# 长江雨课堂 章节习题 URL（登录后访问）
YUKETANG_URL = "https://changjiang.yuketang.cn/"

# ============================================================
# 快捷键配置
# ============================================================
# 按下此快捷键触发单题截图答题
HOTKEY_SINGLE = "ctrl+shift+a"
# 按下此快捷键批量扫描页面所有题目
HOTKEY_BATCH = "ctrl+shift+b"

# ============================================================
# 截图配置
# ============================================================
SCREENSHOT_DIR = "./screenshots"
