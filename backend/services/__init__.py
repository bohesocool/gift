# Services module
# 薄荷双模式凭证共享池服务模块

from .cli_validator import (
    validate_cli_key,
    refresh_access_token,
    create_project,
    enable_cli_api,
    test_cli_key_alive,
    generate_project_id,
)

from .anti_validator import (
    validate_anti_key,
    call_load_code_assist,
)

from .pool_service import (
    get_cli_pool_stats,
    get_cli_pro_pool_stats,
    get_anti_pool_stats,
    upload_keys_to_cli_pool,
    upload_keys_to_anti_pool,
    get_pool_stats,
    upload_keys_to_pool,
)

from .credential_parser import (
    parse_credential_json,
    parse_batch_credentials,
    serialize_credential,
    parse_and_validate_credentials,
    CredentialParseError,
)

__all__ = [
    # CLI 验证服务
    "validate_cli_key",
    "refresh_access_token",
    "create_project",
    "enable_cli_api",
    "test_cli_key_alive",
    "generate_project_id",
    # Antigravity 验证服务
    "validate_anti_key",
    "call_load_code_assist",
    # 号池服务
    "get_cli_pool_stats",
    "get_cli_pro_pool_stats",
    "get_anti_pool_stats",
    "upload_keys_to_cli_pool",
    "upload_keys_to_anti_pool",
    "get_pool_stats",
    "upload_keys_to_pool",
    # 凭证解析工具
    "parse_credential_json",
    "parse_batch_credentials",
    "serialize_credential",
    "parse_and_validate_credentials",
    "CredentialParseError",
]
