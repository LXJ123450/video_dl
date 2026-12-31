"""程序入口：装配窗口并进入主循环。"""

import sys

from src.app.ui_main import MainWindow


def main() -> int:
    window = MainWindow()
    window.mainloop()
    return 0


if __name__ == "__main__":
    sys.exit(main())
