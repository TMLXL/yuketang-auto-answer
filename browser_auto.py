"""
浏览器自动化模块
负责打开雨课堂页面、截图题目、自动点击答案
"""
import os
import time
import asyncio
from typing import List, Dict
from playwright.async_api import async_playwright, Page, Browser
import pyautogui

from config import YUKETANG_URL, SCREENSHOT_DIR


class RainClassroomBot:
    """长江雨课堂自动答题机器人"""

    def __init__(self):
        self.browser: Browser = None
        self.page: Page = None
        self._playwright = None
        self._ensure_screenshot_dir()

    def _ensure_screenshot_dir(self):
        """确保截图目录存在"""
        os.makedirs(SCREENSHOT_DIR, exist_ok=True)

    async def start(self):
        """启动浏览器并导航到雨课堂"""
        self._playwright = await async_playwright().start()

        # 使用持久化用户数据目录（正常浏览器，非无痕）
        user_data_dir = os.path.join(os.path.dirname(__file__), "edge_profile")
        os.makedirs(user_data_dir, exist_ok=True)

        context = await self._playwright.chromium.launch_persistent_context(
            user_data_dir=user_data_dir,
            headless=False,
            channel="msedge",
            no_viewport=True,
            args=[
                "--start-maximized",
                "--no-proxy-server",
                "--ignore-certificate-errors",
            ],
        )
        self.page = context.pages[0] if context.pages else await context.new_page()
        # networkidle 太严格（雨课堂有 WebSocket 长连接），改用 load
        await self.page.goto(YUKETANG_URL, wait_until="load", timeout=60000)
        print(f"[INFO] 浏览器已打开: {YUKETANG_URL}")
        print("[INFO] 请手动登录（微信扫码），然后进入章节习题页面...")
        print("[INFO] 登录完成后，按 Enter 继续...")

    async def wait_for_login(self):
        """等待用户手动登录"""
        input(">>> 登录完成后按 Enter 继续...\n")
        print("[INFO] 已确认登录，准备就绪！")
        print(f"[INFO] 单题答题: Ctrl+Shift+A | 批量答题: Ctrl+Shift+B")

    async def screenshot_region(self, region: tuple, filename: str = None) -> str:
        """
        截取屏幕指定区域（使用 PIL，不依赖浏览器）

        Args:
            region: (x1, y1, x2, y2) 左上和右下坐标
            filename: 文件名

        Returns:
            str: 截图文件路径
        """
        from PIL import ImageGrab
        if filename is None:
            filename = f"region_{int(time.time())}.png"
        filepath = os.path.join(SCREENSHOT_DIR, filename)
        img = ImageGrab.grab(bbox=region)
        img.save(filepath, "PNG")
        w = region[2] - region[0]
        h = region[3] - region[1]
        print(f"[INFO] 区域截图: {w}x{h} -> {filepath}")
        return filepath

    async def screenshot_full_page(self, filename: str = None) -> str:
        """截取整个页面"""
        if filename is None:
            filename = f"screenshot_{int(time.time())}.png"
        filepath = os.path.join(SCREENSHOT_DIR, filename)
        await self.page.screenshot(path=filepath, full_page=True)
        print(f"[INFO] 已截图: {filepath}")
        return filepath

    async def screenshot_visible(self, filename: str = None) -> str:
        """截取当前可见区域"""
        if filename is None:
            filename = f"screenshot_{int(time.time())}.png"
        filepath = os.path.join(SCREENSHOT_DIR, filename)
        await self.page.screenshot(path=filepath, full_page=False)
        print(f"[INFO] 已截图: {filepath}")
        return filepath

    async def take_question_screenshots(self) -> List[Dict]:
        """
        尝试找到页面中的题目并逐个截图
        返回: [{"index": 0, "path": "xxx.png"}, ...]
        """
        screenshots = []

        # 尝试多种常见的题目选择器
        selectors = [
            ".question",
            ".problem",
            ".exam-item",
            ".topic-item",
            "[class*=question]",
            "[class*=problem]",
            "[class*=topic]",
            ".subject-item",
            ".test-item",
        ]

        questions = []
        for sel in selectors:
            elements = await self.page.query_selector_all(sel)
            if elements:
                questions = elements
                print(f"[INFO] 找到 {len(questions)} 个题目 (选择器: {sel})")
                break

        if not questions:
            # 没找到独立题目，退化为整页截图
            print("[WARN] 未找到独立题目元素，将对整个页面截图")
            path = await self.screenshot_full_page()
            screenshots.append({"index": 0, "path": path})
            return screenshots

        # 逐个截图
        for i, q in enumerate(questions):
            try:
                filename = f"question_{i + 1}.png"
                filepath = os.path.join(SCREENSHOT_DIR, filename)
                await q.screenshot(path=filepath)
                screenshots.append({"index": i, "path": filepath})
                print(f"[INFO] 题目{i + 1} 已截图: {filepath}")
            except Exception as e:
                print(f"[WARN] 题目{i + 1} 截图失败: {e}")

        return screenshots

    def click_screen(self, x: int, y: int):
        """点击屏幕坐标"""
        pyautogui.click(x, y)
        print(f"[ACTION] 已点击屏幕 ({x}, {y})")

    async def click_answer(self, answer_letter: str) -> bool:
        """
        点击对应答案的选项

        Args:
            answer_letter: 答案字母，如 "A"、"ABD"

        Returns:
            bool: 是否成功点击
        """
        if not answer_letter:
            print("[WARN] 答案为空，跳过点击")
            return False

        # 单选题或多选题，逐字母点击
        letters = list(answer_letter.upper())

        # 尝试多种选择器找到选项元素
        option_selectors = [
            "label",
            "li",
            "[class*=option]",
            "[class*=choice]",
            ".radio",
            ".checkbox",
        ]

        success = False
        for letter in letters:
            clicked = False

            # 方式1: 查找包含 "A." "A、" "A)" 等模式的元素
            patterns = [f"{letter}.", f"{letter}、", f"{letter})", f"{letter}．", f"{letter} "]
            for pattern in patterns:
                try:
                    element = await self.page.get_by_text(pattern, exact=False).first
                    if element:
                        await element.click(timeout=3000)
                        print(f"[ACTION] 已点击选项 {letter}")
                        clicked = True
                        success = True
                        await asyncio.sleep(0.3)
                        break
                except Exception:
                    continue

            # 方式2: 通过选择器查找
            if not clicked:
                for sel in option_selectors:
                    try:
                        elements = await self.page.query_selector_all(sel)
                        for el in elements:
                            text = await el.inner_text()
                            text = text.strip()
                            for pat in patterns:
                                if text.startswith(pat) or letter in text[:3]:
                                    await el.click(timeout=3000)
                                    print(f"[ACTION] 已点击选项 {letter}")
                                    clicked = True
                                    success = True
                                    await asyncio.sleep(0.3)
                                    break
                            if clicked:
                                break
                    except Exception:
                        continue
                    if clicked:
                        break

            if not clicked:
                print(f"[WARN] 未找到选项 {letter}，请手动点击")

        return success

    async def click_judge_answer(self, is_correct: bool, question_region: tuple = None) -> bool:
        """
        点击判断题的 勾(正确) 或 叉(错误) 按钮

        Args:
            is_correct: True=正确/对, False=错误/错
            question_region: (x1, y1, x2, y2) 题目区域屏幕坐标，用于OCR坐标定位

        Returns:
            bool: 是否成功点击
        """
        label = "✓正确" if is_correct else "✗错误"

        # === 策略1: Element UI el-radio 组件查找（判断题选项） ===
        for sel in [".el-radio", ".el-checkbox"]:
            try:
                elements = await self.page.query_selector_all(sel)
                visible = [el for el in elements if await el.is_visible()]
                if len(visible) >= 2:
                    idx = 0 if is_correct else 1
                    t = visible[idx]
                    try:  # JS click
                        await t.evaluate("el => el.click()")
                        print(f"[ACTION] 已点击判断题: {label}（{sel}[{idx}] JS）")
                        return True
                    except Exception:
                        pass
                    try:  # coordinate click
                        box = await t.bounding_box()
                        if box:
                            await self.page.mouse.click(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)
                            print(f"[ACTION] 已点击判断题: {label}（{sel}[{idx}] 坐标）")
                            return True
                    except Exception:
                        pass
                    try:  # inner input
                        inp = await t.query_selector("input")
                        if inp:
                            await inp.evaluate("el => el.click()")
                            print(f"[ACTION] 已点击判断题: {label}（{sel}[{idx}]>input）")
                            return True
                    except Exception:
                        pass
            except Exception:
                continue

        # === 策略2: 文本查找（对/错/正确/错误 等） ===
        if is_correct:
            text_targets = ["对", "正确", "✓", "✔", "√", "是"]
        else:
            text_targets = ["错", "错误", "✗", "✘", "×", "否"]

        for text in text_targets:
            try:
                element = await self.page.get_by_text(text, exact=False).first
                if element:
                    await element.click(timeout=3000)
                    print(f"[ACTION] 已点击判断题: {label}（文本匹配: {text}）")
                    return True
            except Exception:
                continue

        # === 策略3: OCR 坐标定位（利用 OCR 识别的文字位置直接点击屏幕） ===
        if question_region:
            try:
                from deepseek_api import find_judge_click_position
                pos = find_judge_click_position(question_region, is_correct)
                if pos:
                    screen_x, screen_y = pos
                    # 用 pyautogui 点击屏幕坐标
                    self.click_screen(screen_x, screen_y)
                    await asyncio.sleep(0.3)
                    print(f"[ACTION] 已点击判断题(OCR坐标): {label}")
                    return True
            except Exception as e:
                print(f"[DEBUG] OCR坐标定位异常: {e}")

        # === 策略4: 查找包含勾/叉图标的元素 ===
        icon_selectors = ["svg", "img", "i", "span[class*=icon]", "[class*=icon]"]
        for sel in icon_selectors:
            try:
                elements = await self.page.query_selector_all(sel)
                for el in elements:
                    try:
                        text = (await el.inner_text()).strip()
                        if is_correct and text in ["✓", "✔", "√", "对"]:
                            await el.evaluate("el => el.click()")
                            print(f"[ACTION] 已点击判断题(图标): {label}（图标文本: {text}）")
                            return True
                        if not is_correct and text in ["✗", "✘", "×", "错"]:
                            await el.evaluate("el => el.click()")
                            print(f"[ACTION] 已点击判断题(图标): {label}（图标文本: {text}）")
                            return True
                    except Exception:
                        continue
            except Exception:
                continue

        print(f"[WARN] 未找到判断题 {label} 按钮，请手动点击")
        return False

    async def close(self):
        """断开 Playwright 连接（不关闭浏览器）"""
        # 不关闭浏览器窗口，只断开 Playwright 内部资源
        self.page = None
        self._playwright = None
        print("[INFO] 已断开浏览器控制（浏览器窗口保留）")
