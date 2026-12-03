from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    OPENAI_API_KEY: str
    MYSQL_URL: str = "mysql+aiomysql://immport_user@localhost:3306/immport_dr62"
    OPENAI_MODEL: str = "gpt-5.4"
    # Retries the OpenAI SDK makes on a rate limit, a connection error or a 5xx before the
    # call fails. The SDK's own default is 2. The assay chain turns a call that fails after
    # its retries into a soft loss -- a skipped round, an ERROR record -- rather than a crash,
    # so over a corpus a short budget shows up as silently poorer registries, not as errors.
    OPENAI_MAX_RETRIES: int = 5
    ANTHROPIC_API_KEY: str = ""
    IMMPORT_BASE_URL: str = "https://www.immport.org"
    IMMPORT_USERNAME: str = ""
    IMMPORT_PASSWORD: str = ""

    # ── Login (email one-time code) ──────────────────────────────────────────
    # Comma-separated approved addresses. Empty means nobody can sign in.
    AUTH_ALLOWED_EMAILS: str = ""
    # Signs the session cookie. Empty means a random key per process: safe, but every
    # restart signs everyone out.
    AUTH_SECRET_KEY: str = ""
    AUTH_CODE_TTL_MINUTES: int = 10
    AUTH_SESSION_DAYS: int = 7
    # A Secure cookie is only stored over HTTPS (browsers make an exception for localhost).
    AUTH_COOKIE_SECURE: bool = True
    # Empty SMTP_HOST means no email is sent and the code is written to the server log.
    SMTP_HOST: str = ""
    SMTP_PORT: int = 587
    SMTP_USER: str = ""
    SMTP_PASSWORD: str = ""
    SMTP_FROM: str = ""

    model_config = {"env_file": ".env", "env_file_encoding": "utf-8", "extra": "ignore"}


settings = Settings()
