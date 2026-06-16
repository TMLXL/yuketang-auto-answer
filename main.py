"""
长江雨课堂 - 章节习题自动答题工具
流程：框选题目区域 → 框选下一题按钮 → 自动循环：OCR+答题+点击下一题

使用方法：
  1. 运行本脚本
  2. 在弹出的浏览器中手动登录雨课堂
  3. 进入章节习题页面
  4. Ctrl+Shift+A 开始：先框选题目区域，再框选【下一题】按钮
  5. 自动循环答题，完成后弹窗提示

快捷键：
  Ctrl+Shift+A  →  开始自动答题循环
  Ctrl+Q       →  退出程序
"""
import asyncio
import hashlib
from queue import Queue

import keyboard

from browser_auto import RainClassroomBot
from deepseek_api import ask_with_image, preload_ocr
from region_selector import select_region


# ============================================================
# 全局状态
# ============================================================
task_queue = Queue()
bot: RainClassroomBot = None
is_running = False  # 是否正在自动答题中


def on_auto_start():
    """快捷键回调：开始自动答题"""
    global is_running
    if is_running:
        print("[INFO] 自动答题已在运行中...")
        return
    print("\n[热键] Ctrl+Shift+A → 开始自动答题")
    task_queue.put("auto")


def on_quit():
    """快捷键回调：退出"""
    print("\n[热键] Ctrl+Q → 退出程序")
    task_queue.put("quit")


def register_hotkeys():
    """注册全局快捷键"""
    keyboard.add_hotkey("ctrl+shift+a", on_auto_start)
    keyboard.add_hotkey("ctrl+q", on_quit)
    print("[INFO] 快捷键已注册:")
    print("  Ctrl+Shift+A  → 开始自动答题循环")
    print("  Ctrl+Q       → 退出程序")


async def process_auto_loop(bot: RainClassroomBot):
    """自动循环答题：框选题目+下一题 → 循环 → 完成弹窗"""
    global is_running
    is_running = True

    try:
        # ========== Step 1: 框选题目区域 ==========
        print("\n" + "=" * 60)
        print(">>> 第1步：请框选【题目+选项】区域...")
        question_region = select_region()
        if question_region is None:
            print("[INFO] 已取消")
            return
        print(f">>> 题目区域: {question_region}")

        # ========== Step 2: 框选下一题按钮 ==========
        print("\n>>> 第2步：请框选【下一题】按钮位置...")
        next_region = select_region()
        if next_region is None:
            print("[INFO] 已取消")
            return
        next_cx = (next_region[0] + next_region[2]) // 2
        next_cy = (next_region[1] + next_region[3]) // 2
        print(f">>> 下一题按钮中心: ({next_cx}, {next_cy})")

        # ========== Step 3: 循环答题 ==========
        print("\n" + "=" * 60)
        print(">>> 🚀 开始自动循环答题！（按 Ctrl+Q 可随时退出）")
        print("=" * 60)

        question_count = 0
        judge_count = 0  # 判断题数量
        last_ocr_text = ""  # 用于检测是否到最后一题
        same_count = 0  # 连续相同次数
        flagged = []  # 标记选项数异常的题目（非4的选择题 + 非2的判断题）

        while True:
            question_count += 1
            print(f"\n{'─' * 50}")
            print(f">>> 📝 第 {question_count} 题")

            # 截取题目区域
            filepath = await bot.screenshot_region(
                question_region,
                filename=f"q{question_count:03d}.png"
            )

            # OCR + DeepSeek 答题
            result = ask_with_image(filepath)

            if not result["answer"]:
                print("[ERROR] AI 未能给出答案，停止循环")
                break

            # 显示结果
            is_judge = result.get("is_judge", False)
            opt_count = len(result.get("options", []))

            # 判断题计数
            if is_judge:
                judge_count += 1

            # 确定题型标签
            if is_judge:
                type_label = "判断题"
                answer_display = "✓ 正确" if result["answer"] == "A" else "✗ 错误"
            elif result["is_multi"]:
                type_label = "多选题"
                answer_display = result["answer"]
            else:
                type_label = "单选题"
                answer_display = result["answer"]

            # 标记选项数异常的题目（选择题非4个，判断题非2个）
            flag = ""
            if is_judge:
                if opt_count != 2 and opt_count > 0:
                    flag = f" ⚠️ 选项数={opt_count}（判断题应为2个）"
                    flagged.append((question_count, result.get("question", "")[:40], f"判断题,选项数={opt_count}"))
            else:
                if opt_count != 4 and opt_count > 0:
                    flag = f" ⚠️ 选项数={opt_count}（非4个）"
                    flagged.append((question_count, result.get("question", "")[:40], f"选择题,选项数={opt_count}"))

            if is_judge:
                print(f"   🎯 答案: {answer_display} ({type_label}){flag}")
            else:
                print(f"   🎯 答案: {answer_display} ({type_label}){flag}")
            print(f"   💡 {result['reason'][:80]}{'...' if len(result['reason']) > 80 else ''}")

            # 检测题目是否相同（可能的最后一题）
            ocr_key = result.get("question", "")[:50]
            if ocr_key == last_ocr_text:
                same_count += 1
            else:
                same_count = 0
                last_ocr_text = ocr_key

            # 点击答案
            print(">>> 点击答案...")
            if is_judge:
                await bot.click_judge_answer(result["answer"] == "A", question_region)
            else:
                await bot.click_answer(result["answer"])
            await asyncio.sleep(0.5)

            # 点击下一题
            print(f">>> 点击下一题按钮 ({next_cx}, {next_cy})...")
            bot.click_screen(next_cx, next_cy)
            await asyncio.sleep(2.5)  # 等待页面加载

            # 如果连续3次题目相同，认为做完了
            if same_count >= 3:
                print("\n>>> 检测到题目不再变化，可能已完成所有题目！")
                break

            # 检查退出
            try:
                msg = task_queue.get_nowait()
                if msg == "quit":
                    print("\n[INFO] 收到退出信号")
                    return
            except:
                pass

        # ========== 完成 ==========
        print("\n" + "=" * 60)
        print(f"  🎉 答题完成！共完成 {question_count} 题")
        if judge_count > 0:
            print(f"     其中：判断题 {judge_count} 题，选择题 {question_count - judge_count} 题")

        if flagged:
            print("-" * 40)
            print(f"  ⚠️ 以下 {len(flagged)} 题选项数异常，请人工复核：")
            for qno, qtext, desc in flagged:
                print(f"    第{qno}题 ({desc}): {qtext}...")

        print("=" * 60)

        # 弹窗提示
        import tkinter.messagebox as mb
        msg = f"已自动完成 {question_count} 道题！"
        if judge_count > 0:
            msg += f"\n（判断题 {judge_count} 题，选择题 {question_count - judge_count} 题）"
        if flagged:
            msg += f"\n\n⚠️ 有 {len(flagged)} 题选项数异常，请人工复核。"
        msg += "\n请检查并手动提交。"
        mb.showinfo("答题完成", msg)

    finally:
        is_running = False


async def main_loop(bot: RainClassroomBot):
    """主事件循环：处理快捷键触发的任务"""
    print("\n" + "=" * 60)
    print("  长江雨课堂 - 自动答题工具")
    print("  请进入章节习题页面后按 Ctrl+Shift+A")
    print("=" * 60)

    register_hotkeys()

    while True:
        try:
            while True:
                task = task_queue.get_nowait()

                if task == "quit":
                    print("[INFO] 正在退出...")
                    keyboard.unhook_all()
                    return
                elif task == "auto":
                    await process_auto_loop(bot)

        except:
            pass

        await asyncio.sleep(0.2)


async def main():
    """主函数"""
    global bot

    # 预加载 OCR 模型（避免首次调用时卡住）
    print("正在预加载 OCR 模型...")
    preload_ocr()

    print("正在启动浏览器...")
    bot = RainClassroomBot()
    await bot.start()
    await bot.wait_for_login()

    try:
        await main_loop(bot)
    except KeyboardInterrupt:
        print("\n[INFO] 收到中断信号")
    finally:
        keyboard.unhook_all()
        await bot.close()
        print("[INFO] 程序已退出")


if __name__ == "__main__":
    asyncio.run(main())
