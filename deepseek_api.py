"""
DeepSeek API + RapidOCR 模块
RapidOCR 识别截图文字 → DeepSeek 答题
"""
import json
import os
import re
import sys
import time
import traceback
from typing import List, Dict
import requests
from config import DEEPSEEK_API_KEY, DEEPSEEK_BASE_URL, DEEPSEEK_MODEL

# RapidOCR 全局实例
_ocr = None
_ocr_ready = False
_last_ocr_result = None  # 最近一次 OCR 的原始结果 list of [bbox, text, confidence]


def preload_ocr():
    """预加载 RapidOCR（建议在程序启动时调用一次）"""
    global _ocr, _ocr_ready
    if _ocr_ready:
        return
    try:
        from rapidocr_onnxruntime import RapidOCR
        print("[INFO] 正在初始化 RapidOCR（ONNX 引擎）...", flush=True)
        t0 = time.time()
        _ocr = RapidOCR()
        print(f"[INFO] RapidOCR 初始化完成（{time.time() - t0:.1f}s）", flush=True)
        _ocr_ready = True
    except Exception as e:
        print(f"[ERROR] RapidOCR 初始化失败: {e}")
        traceback.print_exc()
        raise


def _get_ocr():
    """获取 RapidOCR 实例（自动懒加载）"""
    global _ocr, _ocr_ready
    if not _ocr_ready:
        preload_ocr()
    return _ocr


def _ocr_image(image_path: str) -> str:
    """
    用 RapidOCR 识别图片中的文字

    Returns:
        str: 识别出的完整文本
    """
    global _last_ocr_result
    _last_ocr_result = None

    # 检查文件是否存在
    if not os.path.exists(image_path):
        print(f"[ERROR] 截图文件不存在: {image_path}")
        return ""

    file_size = os.path.getsize(image_path)
    print(f"[INFO] 图片: {image_path} ({file_size / 1024:.1f} KB)", flush=True)

    ocr = _get_ocr()
    print("[INFO] RapidOCR 正在识别...", flush=True)
    t0 = time.time()

    try:
        result, elapse = ocr(image_path)
        print(f"[INFO] RapidOCR 识别完成（{time.time() - t0:.1f}s）", flush=True)
    except Exception as e:
        print(f"[ERROR] RapidOCR 识别异常: {e}")
        traceback.print_exc()
        return ""

    if not result:
        print("[WARN] RapidOCR 未识别到文字（图片可能为空或纯色背景）")
        return ""

    # result 是 list of [bbox, text, confidence]
    # bbox 格式: [[x1,y1], [x2,y2], [x3,y3], [x4,y4]] 四个角点
    _last_ocr_result = result
    lines = [item[1] for item in result]
    full_text = "\n".join(lines)
    print(f"[INFO] RapidOCR 识别到 {len(lines)} 行文字")
    return full_text


def find_judge_click_position(question_region: tuple, is_correct: bool):
    """
    利用最近一次 OCR 结果，找到判断题"对"/"错"选项在屏幕上的点击坐标

    Args:
        question_region: (x1, y1, x2, y2) 题目区域在屏幕上的坐标
        is_correct: True=找"对"/"正确", False=找"错"/"错误"

    Returns:
        (screen_x, screen_y) 或 None
    """
    global _last_ocr_result
    if not _last_ocr_result:
        print("[WARN] 无 OCR 位置数据可用")
        return None

    if is_correct:
        keywords = ["对", "正确", "✓", "✔", "√", "是", "A.", "A、", "A)"]
    else:
        keywords = ["错", "错误", "✗", "✘", "×", "否", "B.", "B、", "B)"]

    rx1, ry1, rx2, ry2 = question_region
    region_w = rx2 - rx1
    region_h = ry2 - ry1

    # 收集所有匹配关键词的 OCR 行，优先找位于题目下半部分的（选项区）
    candidates = []
    for bbox, text, conf in _last_ocr_result:
        text_clean = text.strip()
        for kw in keywords:
            if kw in text_clean:
                # bbox 是 [[x1,y1],[x2,y2],[x3,y3],[x4,y4]]
                # 取中心点
                xs = [p[0] for p in bbox]
                ys = [p[1] for p in bbox]
                cx = sum(xs) / len(xs)
                cy = sum(ys) / len(ys)
                # 排除顶部区域（题目编号/类型行）—— 只取 y > 30% 位置的
                if cy > region_h * 0.2:
                    candidates.append((cy, cx, text_clean, conf))
                    break

    if not candidates:
        print(f"[WARN] OCR 结果中未找到 {'正确' if is_correct else '错误'} 选项关键词")
        return None

    # 按 y 坐标排序，取第一个（最靠上的选项）
    candidates.sort(key=lambda t: t[0])
    _, img_cx, img_cy = candidates[0][0], candidates[0][1], candidates[0][0]
    # 使用 bbox 中心
    img_cx = candidates[0][1]

    screen_x = int(rx1 + img_cx)
    screen_y = int(ry1 + img_cy)
    print(f"[OCR定位] {'正确' if is_correct else '错误'} 选项: 图中({img_cx:.0f},{img_cy:.0f}) → 屏幕({screen_x},{screen_y})")
    return (screen_x, screen_y)


def _extract_json(text: str) -> dict:
    """
    从模型回复中提取 JSON，兼容以下格式：
    - 纯 JSON: {"answer": "A"}
    - Markdown 代码块: ```json {...} ```
    - 带前后缀的 JSON
    """
    text = text.strip()
    # 尝试提取 markdown 代码块中的 JSON
    match = re.search(r'```(?:json)?\s*\n?(.*?)\n?```', text, re.DOTALL)
    if match:
        text = match.group(1).strip()
    # 尝试找到第一个 { 和最后一个 } 之间的内容
    start = text.find('{')
    end = text.rfind('}')
    if start != -1 and end != -1 and end > start:
        text = text[start:end + 1]
    return json.loads(text)


def ask_with_image(image_path: str) -> Dict:
    """
    RapidOCR 识别截图 → DeepSeek 答题

    Args:
        image_path: 截图文件路径

    Returns:
        dict: {question, options, answer, is_multi, reason}
    """
    print(">>> 正在 RapidOCR 识别图片文字...")
    ocr_text = _ocr_image(image_path)

    if not ocr_text.strip():
        print("[ERROR] OCR 识别结果为空")
        return {"question": "", "options": [], "answer": "", "is_multi": False, "is_judge": False, "reason": "OCR识别结果为空"}

    print(f">>> 识别文本:\n{ocr_text[:500]}..." if len(ocr_text) > 500 else f">>> 识别文本:\n{ocr_text}")

    headers = {
        "Authorization": f"Bearer {DEEPSEEK_API_KEY}",
        "Content-Type": "application/json",
    }

    prompt = (
        "你是一个专业的考试答题助手。以下是 OCR 识别出来的题目文本（可能有识别误差），请完成以下任务：\n\n"
        "1. 理解题目内容，判断这是选择题还是判断题\n"
        "2. 识别所有选项（选项通常以 A. B. C. D. 或 A、B、C、D 开头；判断题通常只有 A 和 B 两个选项）\n"
        "3. 选出正确答案\n\n"
        f"=== OCR 识别文本 ===\n{ocr_text}\n=== 文本结束 ===\n\n"
        "请严格按照如下 JSON 格式回复，不要包含任何其他内容：\n"
        '{\n'
        '  "question": "题目文字",\n'
        '  "options": ["选项A内容", "选项B内容", ...],\n'
        '  "answer": "A",\n'
        '  "is_multi": false,\n'
        '  "is_judge": false,\n'
        '  "reason": "简要解析"\n'
        '}\n\n'
        "注意：\n"
        "- 单选题 answer 是单个字母如 'A'\n"
        "- 多选题 answer 是多个字母连在一起如 'ABD'，is_multi 设为 true\n"
        "- 判断题 is_judge 设为 true，answer 用 'A'（对/正确）或 'B'（错/错误），options 为 ['对', '错']\n"
        "- 如果 OCR 文本中出现'判断题'、'正确'、'错误'等关键词，优先判定为判断题\n"
        "- options 数组中只包含选项文字内容，不包含字母编号\n"
        "- 如果识别文本中有明显 OCR 错误，请根据上下文纠正\n"
    )

    payload = {
        "model": DEEPSEEK_MODEL,
        "messages": [
            {"role": "user", "content": prompt},
        ],
        "temperature": 0.1,
        "max_tokens": 4096,
        "response_format": {"type": "json_object"},
    }

    try:
        print(">>> 正在发送给 DeepSeek 答题...")
        resp = requests.post(
            f"{DEEPSEEK_BASE_URL}/v1/chat/completions",
            headers=headers,
            json=payload,
            timeout=120,
            proxies={"http": None, "https": None},
        )

        if not resp.ok:
            print(f"[DEBUG] HTTP {resp.status_code}: {resp.text[:500]}")

        resp.raise_for_status()
        result = resp.json()
        content = result["choices"][0]["message"]["content"]
        data = json.loads(content)

        # === Python 层面兜底：OCR 文本含"判断题"关键词时强制修正 ===
        judge_keywords = ["判断题", "判断", "正确", "错误"]
        ocr_has_judge = any(kw in ocr_text for kw in judge_keywords)
        options = data.get("options", [])
        if ocr_has_judge and len(options) <= 2 and not data.get("is_multi", False):
            if not data.get("is_judge", False):
                print("[INFO] OCR 检测到判断题关键词，自动修正 is_judge=True")
            data["is_judge"] = True
            if not options:
                data["options"] = ["对", "错"]

        return {
            "question": data.get("question", ""),
            "options": data.get("options", []),
            "answer": data.get("answer", "").strip().upper(),
            "is_multi": data.get("is_multi", False),
            "is_judge": data.get("is_judge", False),
            "reason": data.get("reason", ""),
        }

    except requests.exceptions.HTTPError as e:
        print(f"[ERROR] API HTTP 错误: {e}")
        print(f"[DEBUG] 状态码: {e.response.status_code}")
        print(f"[DEBUG] 响应体: {e.response.text[:500]}")
        return {"question": "", "options": [], "answer": "", "is_multi": False, "is_judge": False, "reason": str(e)}
    except requests.exceptions.RequestException as e:
        print(f"[ERROR] API 请求失败: {e}")
        return {"question": "", "options": [], "answer": "", "is_multi": False, "is_judge": False, "reason": str(e)}
    except (KeyError, json.JSONDecodeError) as e:
        print(f"[ERROR] 解析响应失败: {e}")
        print(f"[DEBUG] 原始内容: {content[:300] if 'content' in locals() else 'N/A'}")
        return {"question": "", "options": [], "answer": "", "is_multi": False, "is_judge": False, "reason": "解析失败"}


def ask_text_only(question_text: str, options: List[str] = None) -> Dict:
    """
    纯文本问答（无需截图时使用）

    Args:
        question_text: 题目文本
        options: 选项列表

    Returns:
        dict: 同上格式
    """
    headers = {
        "Authorization": f"Bearer {DEEPSEEK_API_KEY}",
        "Content-Type": "application/json",
    }

    parts = ["请回答以下题目：", f"题目：{question_text}"]
    if options:
        for i, opt in enumerate(options):
            parts.append(f"{chr(65 + i)}. {opt}")
    parts.append(
        '\n请以 JSON 格式回复：{"answer":"A", "is_multi":false, "reason":"解析"}'
    )

    payload = {
        "model": DEEPSEEK_MODEL,
        "messages": [
            {"role": "system", "content": "你是专业答题助手，只输出 JSON。"},
            {"role": "user", "content": "\n".join(parts)},
        ],
        "temperature": 0.1,
        "response_format": {"type": "json_object"},
    }

    try:
        resp = requests.post(
            f"{DEEPSEEK_BASE_URL}/v1/chat/completions",
            headers=headers,
            json=payload,
            timeout=60,
            proxies={"http": None, "https": None},
        )
        resp.raise_for_status()
        content = resp.json()["choices"][0]["message"]["content"]
        data = json.loads(content)
        return {
            "question": question_text,
            "options": options or [],
            "answer": data.get("answer", "").strip().upper(),
            "is_multi": data.get("is_multi", False),
            "reason": data.get("reason", ""),
        }
    except Exception as e:
        print(f"[ERROR] 文本问答失败: {e}")
        return {"question": question_text, "options": [], "answer": "", "is_multi": False, "reason": str(e)}
