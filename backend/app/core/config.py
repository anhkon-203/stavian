import os
from pydantic_settings import BaseSettings

class Settings(BaseSettings):
    # Core Config
    PROJECT_NAME: str = "Stavian Price Predictor API"
    BASE_DIR: str = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    DATABASE_URL: str = os.getenv("DATABASE_URL", f"sqlite:///{os.path.join(BASE_DIR, 'stavian.db')}")
    
    # Flexible LLM Config (OpenAI-compatible or Gemini API)
    # Hỗ trợ tùy chỉnh API Key, Base URL và Model cho phép kết nối tới bất kỳ API Provider nào (OpenAI, Gemini, Qwen, DeepSeek...)
    LLM_API_KEY: str = os.getenv("LLM_API_KEY", "")
    LLM_BASE_URL: str = os.getenv("LLM_BASE_URL", "https://generativelanguage.googleapis.com/v1beta/openai/")  # Mặc định là Gemini OpenAI-compatible
    LLM_MODEL: str = os.getenv("LLM_MODEL", "gemini-2.5-flash")
    FRED_API_KEY: str = os.getenv("FRED_API_KEY", "")
    HF_TOKEN: str = os.getenv("HF_TOKEN", "")
    EIA_API_KEY: str = os.getenv("EIA_API_KEY", "")

    # YQN Freight Provider Config
    YQN_USERNAME: str = os.getenv("YQN_USERNAME", "")
    YQN_PASSWORD: str = os.getenv("YQN_PASSWORD", "")
    YQN_BASE_URL: str = os.getenv("YQN_BASE_URL", "https://www.yqn.com")
    FREIGHT_PROVIDER: str = os.getenv("FREIGHT_PROVIDER", "freightos")

    class Config:
        case_sensitive = True
        # Tự động tải cấu hình từ file .env tại thư mục backend/
        env_file = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), ".env")

settings = Settings()
