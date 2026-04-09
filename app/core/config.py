from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = Field(default="Enterprise FastAPI Boilerplate", alias="APP_NAME")
    app_env: str = Field(default="development", alias="APP_ENV")
    app_port: int = Field(default=8000, alias="APP_PORT")
    api_v1_prefix: str = Field(default="/api/v1", alias="API_V1_PREFIX")
    debug: bool = Field(default=False, alias="DEBUG")

    log_level: str = Field(default="INFO", alias="LOG_LEVEL")
    log_json: bool = Field(default=True, alias="LOG_JSON")

    jwt_secret_key: str = Field(default="change-me", alias="JWT_SECRET_KEY")
    jwt_algorithm: str = Field(default="HS256", alias="JWT_ALGORITHM")
    jwt_access_token_expire_minutes: int = Field(
        default=60,
        alias="JWT_ACCESS_TOKEN_EXPIRE_MINUTES",
    )

    cors_origins: str = Field(default="http://localhost:3000", alias="CORS_ORIGINS")
    allowed_hosts: str = Field(default="localhost,127.0.0.1,testserver", alias="ALLOWED_HOSTS")

    postgres_dsn: str = Field(
        default="postgresql+asyncpg://postgres:postgres@localhost:5432/enterprise_db",
        alias="POSTGRES_DSN",
    )
    mysql_dsn: str = Field(
        default="mysql+aiomysql://mysql:mysql@localhost:3306/enterprise_db",
        alias="MYSQL_DSN",
    )
    oracle_dsn: str = Field(
        default="oracle+oracledb://system:oracle@localhost:1521/?service_name=FREEPDB1",
        alias="ORACLE_DSN",
    )
    mongodb_dsn: str = Field(default="mongodb://localhost:27017", alias="MONGODB_DSN")
    mongodb_db_name: str = Field(default="enterprise_db", alias="MONGODB_DB_NAME")

    otel_enabled: bool = Field(default=True, alias="OTEL_ENABLED")
    otel_service_name: str = Field(
        default="enterprise-fastapi-boilerplate",
        alias="OTEL_SERVICE_NAME",
    )
    otel_exporter_otlp_endpoint: str = Field(
        default="http://localhost:4318",
        alias="OTEL_EXPORTER_OTLP_ENDPOINT",
    )
    otel_exporter_otlp_insecure: bool = Field(default=True, alias="OTEL_EXPORTER_OTLP_INSECURE")

    redis_enabled: bool = Field(default=True, alias="REDIS_ENABLED")
    redis_url: str = Field(default="redis://localhost:6379/0", alias="REDIS_URL")

    cache_enabled: bool = Field(default=True, alias="CACHE_ENABLED")
    cache_default_ttl_seconds: int = Field(default=30, alias="CACHE_DEFAULT_TTL_SECONDS")
    cache_max_body_bytes: int = Field(default=1048576, alias="CACHE_MAX_BODY_BYTES")
    cache_include_paths: str = Field(
        default="/api/v1/health",
        alias="CACHE_INCLUDE_PATHS",
    )
    cache_exclude_paths: str = Field(
        default="/docs,/openapi.json,/redoc",
        alias="CACHE_EXCLUDE_PATHS",
    )

    create_db_schema_on_startup: bool = Field(default=True, alias="CREATE_DB_SCHEMA_ON_STARTUP")
    seed_dummy_data_on_startup: bool = Field(default=True, alias="SEED_DUMMY_DATA_ON_STARTUP")

    parquet_cache_enabled: bool = Field(default=False, alias="PARQUET_CACHE_ENABLED")
    parquet_cache_dir: str = Field(default=".cache/parquet", alias="PARQUET_CACHE_DIR")
    parquet_cache_ttl_seconds: int = Field(default=60, alias="PARQUET_CACHE_TTL_SECONDS")

    sql_query_logging_enabled: bool = Field(default=False, alias="SQL_QUERY_LOGGING_ENABLED")
    sql_query_logging_level: str = Field(default="INFO", alias="SQL_QUERY_LOGGING_LEVEL")

    s3_enabled: bool = Field(default=False, alias="S3_ENABLED")
    s3_region_name: str = Field(default="us-east-1", alias="S3_REGION_NAME")
    s3_endpoint_url: str = Field(default="", alias="S3_ENDPOINT_URL")
    s3_access_key_id: str = Field(default="", alias="S3_ACCESS_KEY_ID")
    s3_secret_access_key: str = Field(default="", alias="S3_SECRET_ACCESS_KEY")
    s3_bucket_name: str = Field(default="", alias="S3_BUCKET_NAME")

    rate_limit_enabled: bool = Field(default=True, alias="RATE_LIMIT_ENABLED")
    rate_limit_requests: int = Field(default=120, alias="RATE_LIMIT_REQUESTS")
    rate_limit_window_seconds: int = Field(default=60, alias="RATE_LIMIT_WINDOW_SECONDS")
    rate_limit_exempt_paths: str = Field(
        default="/docs,/openapi.json,/livez,/readyz",
        alias="RATE_LIMIT_EXEMPT_PATHS",
    )

    auth_provider: str = Field(default="custom_jwt", alias="AUTH_PROVIDER")
    auth_fallback_user_id: int = Field(default=1, alias="AUTH_FALLBACK_USER_ID")

    static_api_key_header: str = Field(default="x-api-key", alias="STATIC_API_KEY_HEADER")
    static_api_key_value: str = Field(default="change-me-api-key", alias="STATIC_API_KEY_VALUE")

    entra_tenant_id: str = Field(default="", alias="ENTRA_TENANT_ID")
    entra_client_id: str = Field(default="", alias="ENTRA_CLIENT_ID")
    entra_audience: str = Field(default="", alias="ENTRA_AUDIENCE")
    entra_issuer: str = Field(default="", alias="ENTRA_ISSUER")
    entra_jwks_url: str = Field(default="", alias="ENTRA_JWKS_URL")

    skip_startup_db: bool = Field(default=False, alias="SKIP_STARTUP_DB")

    @property
    def cors_origins_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def allowed_hosts_list(self) -> list[str]:
        return [host.strip() for host in self.allowed_hosts.split(",") if host.strip()]

    @property
    def cache_include_paths_list(self) -> list[str]:
        return [path.strip() for path in self.cache_include_paths.split(",") if path.strip()]

    @property
    def cache_exclude_paths_list(self) -> list[str]:
        return [path.strip() for path in self.cache_exclude_paths.split(",") if path.strip()]

    @property
    def rate_limit_exempt_paths_list(self) -> list[str]:
        return [path.strip() for path in self.rate_limit_exempt_paths.split(",") if path.strip()]

    @property
    def auth_provider_normalized(self) -> str:
        return self.auth_provider.strip().lower()

    @property
    def resolved_entra_issuer(self) -> str:
        if self.entra_issuer.strip():
            return self.entra_issuer.strip()
        if not self.entra_tenant_id.strip():
            return ""
        return f"https://login.microsoftonline.com/{self.entra_tenant_id}/v2.0"

    @property
    def resolved_entra_jwks_url(self) -> str:
        if self.entra_jwks_url.strip():
            return self.entra_jwks_url.strip()
        if not self.entra_tenant_id.strip():
            return ""
        return (
            "https://login.microsoftonline.com/"
            f"{self.entra_tenant_id}/discovery/v2.0/keys"
        )


@lru_cache
def get_settings() -> Settings:
    return Settings()
