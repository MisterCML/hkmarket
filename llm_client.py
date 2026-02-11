# -*- coding: utf-8 -*-
"""
LLM Client Module - 封装公司内部 AI API 调用
包含两步流程：Token 获取 + 模型调用
"""

import json
import time
from datetime import datetime
from pathlib import Path
from typing import Optional

import requests


class LLMClient:
    """封装内部 AI API 的客户端类"""
    
    # API 配置
    TOKEN_API_URL = "https://cmb-lb2b-dsp-pprod-ap.hk:8443/dsp/rest-sts/iB2B_tokenTranslator?_action=translate"
    MODEL_API_URL = "https://gaip-api-ppd-12152296-gaipppd-dev.dev.gcp.cloud.hk"
    
    # Token 请求参数（固定）
    TOKEN_REQUEST_PARAMS = {
        "input_token_state": {
            "token_type": "CREDENTIAL",
            "username": "HK-DEV",
            "password": "Dhhsx"
        },
        "output_token_state": {
            "token_type": "JWT"
        }
    }
    
    # 模型调用固定参数
    MODEL_NAME = "GPT-4o-mini"
    MAX_TOKENS = 16384
    USER_ID = "UC0"
    
    # 固定 Headers
    FIXED_HEADERS = {
        "x-correlation-id": "19c30c1f",
        "x-usersession-id": "abc"
    }
    
    def __init__(self, log_dir: Optional[Path] = None, verify_ssl: bool = False):
        """
        初始化 LLM Client
        
        Args:
            log_dir: 日志目录路径，如果为 None 则不记录日志
            verify_ssl: 是否验证 SSL 证书
        """
        self.log_dir = log_dir
        self.verify_ssl = verify_ssl
        
        if self.log_dir:
            self.log_dir.mkdir(parents=True, exist_ok=True)
    
    def get_token(self) -> str:
        """
        获取 JWT Token（有效期 30 秒）
        
        Returns:
            JWT token 字符串
        
        Raises:
            Exception: Token 获取失败
        """
        try:
            response = requests.post(
                self.TOKEN_API_URL,
                json=self.TOKEN_REQUEST_PARAMS,
                verify=self.verify_ssl,
                timeout=30
            )
            response.raise_for_status()
            
            result = response.json()
            token = result.get("issued_token")
            
            if not token:
                raise ValueError(f"Token API 返回格式错误: {result}")
            
            return token
        
        except requests.RequestException as e:
            raise Exception(f"Token 获取失败: {e}")
    
    def call_model(self, prompt: str, retry_count: int = 3, retry_delay: int = 2) -> str:
        """
        调用 LLM 模型（自动获取 Token）
        
        Args:
            prompt: 用户输入的 prompt
            retry_count: 失败重试次数
            retry_delay: 重试间隔（秒）
        
        Returns:
            模型返回的文本内容
        
        Raises:
            Exception: API 调用失败
        """
        last_error = None
        
        for attempt in range(retry_count):
            try:
                # 每次调用前获取新 Token（有效期仅 30 秒）
                token = self.get_token()
                
                # 构造请求
                headers = {
                    **self.FIXED_HEADERS,
                    "X-E2E-Trust-Token": token
                }
                
                payload = {
                    "model": self.MODEL_NAME,
                    "messages": [
                        {
                            "role": "user",
                            "content": prompt
                        }
                    ],
                    "max_tokens": self.MAX_TOKENS,
                    "user": self.USER_ID
                }
                
                # 调用模型 API
                start_time = time.time()
                response = requests.post(
                    self.MODEL_API_URL,
                    json=payload,
                    headers=headers,
                    verify=self.verify_ssl,
                    timeout=120
                )
                duration = time.time() - start_time
                
                response.raise_for_status()
                result = response.json()
                
                # 提取响应内容
                choices = result.get("choices", [])
                if not choices:
                    raise ValueError(f"API 返回格式错误（无 choices）: {result}")
                
                content = choices[0].get("message", {}).get("content")
                if content is None:
                    raise ValueError(f"API 返回格式错误（无 content）: {result}")
                
                # 提取 token 使用情况
                usage = result.get("usage", {})
                total_tokens = usage.get("total_tokens", 0)
                
                return content, duration, total_tokens
            
            except Exception as e:
                last_error = e
                if attempt < retry_count - 1:
                    print(f"  警告: API 调用失败 (尝试 {attempt + 1}/{retry_count}): {e}")
                    print(f"  等待 {retry_delay} 秒后重试...")
                    time.sleep(retry_delay)
                else:
                    raise Exception(f"API 调用失败（已重试 {retry_count} 次）: {last_error}")
    
    def log_interaction(self, 
                       prompt: str, 
                       response: str, 
                       log_type: str,
                       bookmark_title: str = "",
                       duration: float = 0.0,
                       token_count: int = 0):
        """
        记录 API 交互到日志文件
        
        Args:
            prompt: 输入 prompt
            response: API 响应
            log_type: 日志类型（"initial" 或 "precise"）
            bookmark_title: Bookmark 标题（可选）
            duration: API 调用耗时（秒）
            token_count: Token 使用数量
        """
        if not self.log_dir:
            return
        
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        log_filename = f"{timestamp}_{log_type}.log"
        log_path = self.log_dir / log_filename
        
        # 追加模式写入日志
        with open(log_path, "a", encoding="utf-8") as f:
            f.write("=" * 80 + "\n")
            f.write(f"=== API Call Log ===\n")
            f.write(f"Time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
            f.write(f"Type: {log_type}\n")
            if bookmark_title:
                f.write(f"Bookmark: {bookmark_title}\n")
            f.write("-" * 80 + "\n")
            f.write("Input Prompt:\n")
            f.write(prompt + "\n")
            f.write("-" * 80 + "\n")
            f.write("Output Response:\n")
            f.write(response + "\n")
            f.write("-" * 80 + "\n")
            f.write(f"Token Count: {token_count}\n")
            f.write(f"Duration: {duration:.2f}s\n")
            f.write("=" * 80 + "\n\n")
    
    def call_with_logging(self, 
                         prompt: str, 
                         log_type: str,
                         bookmark_title: str = "") -> str:
        """
        调用模型并自动记录日志
        
        Args:
            prompt: 用户输入的 prompt
            log_type: 日志类型（"initial" 或 "precise"）
            bookmark_title: Bookmark 标题（可选）
        
        Returns:
            模型返回的文本内容
        """
        content, duration, token_count = self.call_model(prompt)
        
        # 记录到日志
        if self.log_dir:
            self.log_interaction(
                prompt=prompt,
                response=content,
                log_type=log_type,
                bookmark_title=bookmark_title,
                duration=duration,
                token_count=token_count
            )
        
        return content


# 测试代码（仅在直接运行时执行）
if __name__ == "__main__":
    print("LLM Client 模块已加载")
    print("注意：由于 API 为内网地址，需要在内网环境中测试")
    print("\n使用示例：")
    print("  from llm_client import LLMClient")
    print("  client = LLMClient(log_dir=Path('logs'))")
    print("  response = client.call_with_logging('Your prompt here', 'initial')")
