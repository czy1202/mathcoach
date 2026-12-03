"""配置读取。

从项目根目录的 .env 读取 OpenAI 兼容接口配置，集中对外暴露。

设计要点：
1. .env 缺失、变量未填时，对应值为空字符串，不抛异常。
   这样没有真实密钥也能用 StubClient 离线跑通后续步骤。
2. 真实密钥只放在被 .gitignore 忽略的 .env 里，仓库中只提交 .env.example。
"""

import os

from dotenv import load_dotenv

# 文件不存在时 load_dotenv 静默跳过，不会报错
load_dotenv()

OPENAI_API_KEY: str = os.getenv("OPENAI_API_KEY", "")
OPENAI_BASE_URL: str = os.getenv("OPENAI_BASE_URL", "")
OPENAI_MODEL: str = os.getenv("OPENAI_MODEL", "")
# 图片识题用的视觉模型。DeepSeek 官方 Vision 文档目前支持 deepseek-flash；
# 可以和 OPENAI_MODEL 相同，也可以单独指定。
OPENAI_VISION_MODEL: str = (
    os.getenv("OPENAI_VISION_MODEL", "").strip() or "deepseek-flash"
)

# 默认不传 temperature，沿用接口默认值。
# 实测把温度设为 0 会让模型反复重试同一个失败的 sympy 验证，反而撞步数上限。
_temperature = os.getenv("OPENAI_TEMPERATURE", "").strip()
OPENAI_TEMPERATURE: float | None = float(_temperature) if _temperature else None

# DeepSeek 等推理模型默认会先产生一段 reasoning，数学解题需要，但规划/复核
# 和简单对话会明显变慢。设为 none 可以显著降低延迟；留空则沿用接口默认值。
OPENAI_REASONING_EFFORT: str = os.getenv("OPENAI_REASONING_EFFORT", "").strip()

# 图片识别提供方：
#   deepseek  —— 复用 OPENAI_API_KEY / OPENAI_BASE_URL，调用 OPENAI_VISION_MODEL
#                （默认 deepseek-flash）。用户不需要安装 Ollama。
#   ollama    —— 本地开源模型，免费、图片不出本机；需要本机安装 Ollama。
#   simpletex —— 第三方云端数学 OCR，需要 token 或 APP ID/SECRET。
OCR_PROVIDER: str = os.getenv("OCR_PROVIDER", "deepseek").strip().lower() or "deepseek"

# 本地识别：Ollama 已安装并启动后，先 ollama pull glm-ocr（约 2.7 GB）。
OLLAMA_HOST: str = (
    os.getenv("OLLAMA_HOST", "").strip() or "http://127.0.0.1:11434"
).rstrip("/")
OLLAMA_OCR_MODEL: str = (
    os.getenv("OLLAMA_OCR_MODEL", "").strip() or "glm-ocr"
)
# 留空用 GLM-OCR 的整页识别提示；换成 Qwen3-VL 等通用模型时可自定义。
OLLAMA_OCR_PROMPT: str = os.getenv("OLLAMA_OCR_PROMPT", "").strip()
_ollama_timeout = os.getenv("OLLAMA_OCR_TIMEOUT", "").strip()
OLLAMA_OCR_TIMEOUT: float = float(_ollama_timeout) if _ollama_timeout else 240.0
# Ollama 默认上下文窗口很小，整页图片会把上下文占满，导致输出刚开头就被
# 截断（done_reason=length）。16384 对 A4 整页和手机照片实测足够。
_ollama_ctx = os.getenv("OLLAMA_OCR_NUM_CTX", "").strip()
try:
    OLLAMA_OCR_NUM_CTX: int = int(_ollama_ctx) if _ollama_ctx else 16384
except ValueError:
    OLLAMA_OCR_NUM_CTX = 16384
if OLLAMA_OCR_NUM_CTX <= 0:
    OLLAMA_OCR_NUM_CTX = 16384

# 图片识别（SimpleTex）。两种鉴权方式任选其一：
# 1. SIMPLETEX_TOKEN：用户中心生成的授权令牌（AT 开头），本地自用最省事；
# 2. SIMPLETEX_APP_ID + SIMPLETEX_APP_SECRET：开放平台应用，服务端签名。
# 都为空时网页仍可用，只是“拍照识题”按钮会提示未配置。
SIMPLETEX_TOKEN: str = os.getenv("SIMPLETEX_TOKEN", "")
SIMPLETEX_APP_ID: str = os.getenv("SIMPLETEX_APP_ID", "")
SIMPLETEX_APP_SECRET: str = os.getenv("SIMPLETEX_APP_SECRET", "")

# 默认整页识别（中文题干 + 公式混排）。latex_ocr 更擅长纯公式，
# 但不会把题号、中文说明一起识别出来。
SIMPLETEX_MODE: str = os.getenv("SIMPLETEX_MODE", "simpletex_ocr").strip() or "simpletex_ocr"

# 只给测试或自建代理用，正常不需要改。
SIMPLETEX_BASE_URL: str = (
    os.getenv("SIMPLETEX_BASE_URL", "").strip()
    or "https://server.simpletex.cn/api"
).rstrip("/")

# 代码执行工具（run_python）：在子进程里跑模型给出的 Python，用于数值计算与验证。
# 默认开启，适合本地个人使用；如果要部署到公网，建议设为 0 或换成容器沙箱。
RUN_PYTHON_ENABLED: bool = os.getenv(
    "RUN_PYTHON_ENABLED", "1"
).strip().lower() not in {"0", "false", "no", "off"}
_run_python_timeout = os.getenv("RUN_PYTHON_TIMEOUT", "").strip()
try:
    RUN_PYTHON_TIMEOUT: float = float(_run_python_timeout) if _run_python_timeout else 8.0
except ValueError:
    RUN_PYTHON_TIMEOUT = 8.0
if RUN_PYTHON_TIMEOUT <= 0:
    RUN_PYTHON_TIMEOUT = 8.0

_run_python_output = os.getenv("RUN_PYTHON_MAX_OUTPUT", "").strip()
try:
    RUN_PYTHON_MAX_OUTPUT: int = (
        int(_run_python_output) if _run_python_output else 4000
    )
except ValueError:
    RUN_PYTHON_MAX_OUTPUT = 4000
if RUN_PYTHON_MAX_OUTPUT <= 0:
    RUN_PYTHON_MAX_OUTPUT = 4000

# ---------- 反馈与成本估算 ----------

# 用户反馈默认通过邮件/Webhook 送达维护者；留空则只在本地记录。
FEEDBACK_EMAIL: str = os.getenv("FEEDBACK_EMAIL", "").strip()
FEEDBACK_WEBHOOK_URL: str = os.getenv("FEEDBACK_WEBHOOK_URL", "").strip()
FEEDBACK_ISSUE_URL: str = os.getenv("FEEDBACK_ISSUE_URL", "").strip()

# 每百万 token 的价格（人民币）。为 0 时前端不显示费用估算。
def _price(name: str) -> float:
    raw = os.getenv(name, "").strip()
    try:
        value = float(raw) if raw else 0.0
    except ValueError:
        value = 0.0
    return value if value >= 0 else 0.0


OPENAI_PRICE_INPUT: float = _price("OPENAI_PRICE_INPUT")
OPENAI_PRICE_OUTPUT: float = _price("OPENAI_PRICE_OUTPUT")
