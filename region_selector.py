"""
屏幕区域框选工具
在屏幕上显示半透明遮罩，用户拖拽鼠标框选区域后返回坐标
"""
import tkinter as tk
from typing import Optional, Tuple


class RegionSelector:
    """屏幕区域框选器"""

    def __init__(self):
        self.start_x = 0
        self.start_y = 0
        self.end_x = 0
        self.end_y = 0
        self.rect_id = None
        self.result = None  # (x1, y1, x2, y2)

    def _on_mouse_down(self, event):
        self.start_x = event.x
        self.start_y = event.y
        self.rect_id = self.canvas.create_rectangle(
            self.start_x, self.start_y, self.start_x, self.start_y,
            outline="red", width=3, dash=(5, 3),
        )

    def _on_mouse_move(self, event):
        if self.rect_id:
            self.canvas.coords(
                self.rect_id,
                self.start_x, self.start_y, event.x, event.y,
            )

    def _on_mouse_up(self, event):
        self.end_x = event.x
        self.end_y = event.y
        # 确保坐标有序（左上 -> 右下）
        x1 = min(self.start_x, self.end_x)
        y1 = min(self.start_y, self.end_y)
        x2 = max(self.start_x, self.end_x)
        y2 = max(self.start_y, self.end_y)
        self.result = (x1, y1, x2, y2)
        self.root.destroy()

    def _on_escape(self, event):
        self.result = None
        self.root.destroy()

    def select(self) -> Optional[Tuple[int, int, int, int]]:
        """
        显示全屏遮罩，等待用户框选区域

        Returns:
            (x1, y1, x2, y2) 或 None（用户按 ESC 取消）
        """
        self.root = tk.Tk()
        self.root.attributes("-fullscreen", True)
        self.root.attributes("-topmost", True)
        self.root.attributes("-alpha", 0.3)  # 半透明
        self.root.configure(bg="gray")

        # 提示文字
        self.canvas = tk.Canvas(self.root, bg="gray", highlightthickness=0)
        self.canvas.pack(fill=tk.BOTH, expand=True)

        screen_w = self.root.winfo_screenwidth()
        screen_h = self.root.winfo_screenheight()
        self.canvas.create_text(
            screen_w // 2, screen_h // 2,
            text="🖱 拖拽框选题目区域\n按 ESC 取消",
            fill="white",
            font=("Microsoft YaHei", 24, "bold"),
            justify=tk.CENTER,
        )

        self.canvas.bind("<ButtonPress-1>", self._on_mouse_down)
        self.canvas.bind("<B1-Motion>", self._on_mouse_move)
        self.canvas.bind("<ButtonRelease-1>", self._on_mouse_up)
        self.canvas.bind("<Escape>", self._on_escape)

        # 聚焦窗口以接收键盘事件
        self.root.focus_force()
        self.root.mainloop()

        return self.result


def select_region() -> Optional[Tuple[int, int, int, int]]:
    """便捷函数：框选并返回区域坐标"""
    selector = RegionSelector()
    return selector.select()


if __name__ == "__main__":
    region = select_region()
    if region:
        print(f"选中区域: {region}")
    else:
        print("已取消")
