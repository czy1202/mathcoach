"""数据结构定义。

本文件只定义"数据长什么样"，不含任何业务逻辑。
"""

from enum import Enum


class Verdict(Enum):
    """解题结论的三种状态。"""

    PASS = "pass"
    FAIL = "fail"
    UNCERTAIN = "uncertain"
