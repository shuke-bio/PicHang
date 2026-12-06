"""挂图 · PicHang —— 把截图挂在屏幕顶部的一条绳子上。

双击运行（无控制台）；也可用 pythonw main.py。
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from picheng.main import main  # noqa: E402

if __name__ == "__main__":
    raise SystemExit(main())
