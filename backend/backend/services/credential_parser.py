"""凭证解析工具 - 薄荷双模式凭证共享池

提供凭证 JSON 的解析、批量解析和序列化功能

Requirements: 8.1, 8.5, 9.1, 9.5, 15.1, 15.2, 15.3
"""
import json
from typing import Dict, Any, List, Optional, Tuple


class CredentialParseError(Exception):
    """凭证解析错误"""
    pass


def parse_credential_json(credential_str: str) -> Dict[str, Any]:
    """解析单个凭证 JSON 字符串
    
    解析用户输入的凭证 JSON，验证必要字段存在
    
    Args:
        credential_str: JSON 格式的凭证字符串
        
    Returns:
        Dict[str, Any]: 解析后的凭证字典，包含以下字段：
            - refresh_token (必需)
            - project_id (可选)
            - access_token (可选)
            - client_id (可选)
            - client_secret (可选)
            
    Raises:
        CredentialParseError: JSON 解析失败或缺少必要字段
        
    Requirements: 8.1, 9.1, 15.1 - 解析并验证凭证格式
    """
    if not credential_str or not credential_str.strip():
        raise CredentialParseError("凭证字符串为空")
    
    credential_str = credential_str.strip()
    
    try:
        data = json.loads(credential_str)
    except json.JSONDecodeError as e:
        raise CredentialParseError(f"JSON 解析失败: {str(e)}")
    
    # 验证数据类型
    if not isinstance(data, dict):
        raise CredentialParseError("凭证必须是 JSON 对象")
    
    # 验证必要字段
    if "refresh_token" not in data:
        raise CredentialParseError("凭证缺少必要字段: refresh_token")
    
    if not data["refresh_token"]:
        raise CredentialParseError("refresh_token 不能为空")
    
    # 构建标准化的凭证对象
    credential = {
        "refresh_token": data["refresh_token"],
    }
    
    # 添加可选字段
    optional_fields = ["project_id", "access_token", "client_id", "client_secret"]
    for field in optional_fields:
        if field in data and data[field]:
            credential[field] = data[field]
    
    return credential


def parse_batch_credentials(batch_str: str) -> List[Dict[str, Any]]:
    """解析批量凭证（使用 ,,, 分隔）
    
    支持用户一次提交多个凭证，使用 ,,, 作为分隔符
    
    Args:
        batch_str: 使用 ,,, 分隔的多个凭证 JSON 字符串
        
    Returns:
        List[Dict[str, Any]]: 解析成功的凭证列表
        
    Raises:
        CredentialParseError: 所有凭证都解析失败时抛出
        
    Requirements: 8.5, 9.5 - 批量处理每个凭证
    """
    if not batch_str or not batch_str.strip():
        raise CredentialParseError("凭证字符串为空")
    
    # 使用 ,,, 分隔
    parts = batch_str.split(",,,")
    
    credentials = []
    errors = []
    
    for i, part in enumerate(parts):
        part = part.strip()
        if not part:
            continue
        
        try:
            credential = parse_credential_json(part)
            credentials.append(credential)
        except CredentialParseError as e:
            errors.append(f"凭证 {i + 1}: {str(e)}")
    
    if not credentials:
        if errors:
            raise CredentialParseError(f"所有凭证解析失败: {'; '.join(errors)}")
        else:
            raise CredentialParseError("未找到有效的凭证")
    
    return credentials


def serialize_credential(credential: Dict[str, Any]) -> str:
    """序列化凭证为 JSON 字符串
    
    将凭证字典序列化为格式化的 JSON 字符串
    
    Args:
        credential: 凭证字典
        
    Returns:
        str: JSON 格式的凭证字符串
        
    Requirements: 15.2, 15.3 - 将凭证序列化为 JSON 格式
    """
    if not isinstance(credential, dict):
        raise CredentialParseError("凭证必须是字典类型")
    
    # 确保必要字段存在
    if "refresh_token" not in credential:
        raise CredentialParseError("凭证缺少必要字段: refresh_token")
    
    return json.dumps(credential, ensure_ascii=False, indent=2)


def parse_and_validate_credentials(
    credential_str: str
) -> Tuple[List[Dict[str, Any]], List[str]]:
    """解析并验证凭证（支持单个或批量）
    
    自动检测是单个凭证还是批量凭证，并返回解析结果和错误信息
    
    Args:
        credential_str: 凭证字符串（单个 JSON 或 ,,, 分隔的批量）
        
    Returns:
        Tuple[List[Dict[str, Any]], List[str]]:
            - 解析成功的凭证列表
            - 解析失败的错误信息列表
    """
    if not credential_str or not credential_str.strip():
        return [], ["凭证字符串为空"]
    
    credential_str = credential_str.strip()
    
    # 检测是否为批量凭证
    if ",,," in credential_str:
        parts = credential_str.split(",,,")
    else:
        parts = [credential_str]
    
    credentials = []
    errors = []
    
    for i, part in enumerate(parts):
        part = part.strip()
        if not part:
            continue
        
        try:
            credential = parse_credential_json(part)
            credentials.append(credential)
        except CredentialParseError as e:
            error_msg = str(e) if len(parts) == 1 else f"凭证 {i + 1}: {str(e)}"
            errors.append(error_msg)
    
    return credentials, errors
