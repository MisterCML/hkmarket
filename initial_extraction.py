# -*- coding: utf-8 -*-
"""
Initial Extraction Module - 初步识别需要的信息
从 Bookmarks 文本中筛选相关信息并进行初步提取
"""

import re
from pathlib import Path
from typing import List

from llm_client import LLMClient


# 需要跳过的 Bookmark 列表
SKIP_BOOKMARKS = [
    "WARNING",
    "IMPORTANT",
    "EXPECTED TIMETABLE",
    "CONTENTS",
    "DEFINITIONS",
    "GLOSSARY OF TECHNICAL TERMS",
    "FORWARD-LOOKING STATEMENTS",
    "RISK FACTORS",
    "WAIVERS AND EXEMPTION",
    "WAIVERS AND EXEMPTIONS",
    "INFORMATION ABOUT THIS DOCUMENT",
    "REGULATORY OVERVIEW",
    "FUTURE PLANS",
    "SUMMARY OF THE ARTICLES OF ASSOCIATION",
    "ARTICLES OF ASSOCIATION",
    "DOCUMENTS DELIVERED TO THE REGISTRAR"
]


# 初步识别的 Prompt 模板（英文）
INITIAL_EXTRACTION_PROMPT = """You are a professional prospectus analyst. Please extract the following information from the text below:

a) Company basic information (incorporation date, industry, main business, market position)
b) Financial information for 2025 and latest valuation
c) Executives and shareholders information (individual shareholdings, salaries, market value of holdings)
d) Stock code and underwriters

If there is no relevant information in the text, return "No relevant information".
Do not over-process the content, preserve key information from the original text.

Text content:
{bookmark_content}
"""


def should_skip_bookmark(title: str, skip_list: List[str] = SKIP_BOOKMARKS) -> bool:
    """
    判断 bookmark 是否应该跳过
    使用不区分大小写 + 词序无关 + 部分匹配算法
    
    Args:
        title: Bookmark 标题
        skip_list: 需要跳过的 bookmark 列表
    
    Returns:
        True 如果应该跳过，False 否则
    """
    title_normalized = title.upper()
    title_words = set(re.findall(r'\w+', title_normalized))
    
    for skip_pattern in skip_list:
        skip_words = set(re.findall(r'\w+', skip_pattern))
        
        # 如果 skip_words 的 70% 以上出现在 title_words 中，则跳过
        if skip_words and len(skip_words & title_words) >= len(skip_words) * 0.7:
            return True
    
    return False


def extract_bookmark_title(content: str) -> str:
    """
    从 bookmark 文本内容中提取标题
    
    Args:
        content: Bookmark 文件内容
    
    Returns:
        Bookmark 标题
    """
    lines = content.split('\n')
    for line in lines:
        if line.startswith('# Bookmark:'):
            return line.replace('# Bookmark:', '').strip()
    return "Unknown"


def perform_initial_extraction(pdf_base_dir: Path) -> Path:
    """
    执行初步信息提取
    
    Args:
        pdf_base_dir: PDF 输出基础目录（例如：sehk26012601375/）
    
    Returns:
        FirstExtract.txt 文件的路径
    """
    bookmarks_dir = pdf_base_dir / "Bookmarks"
    log_dir = pdf_base_dir / "Log"
    first_extract_path = pdf_base_dir / "FirstExtract.txt"
    
    if not bookmarks_dir.exists():
        raise FileNotFoundError(f"Bookmarks 目录不存在: {bookmarks_dir}")
    
    # 初始化 LLM Client
    llm_client = LLMClient(log_dir=log_dir, verify_ssl=False)
    
    print(f"\n=== 步骤2: 初步信息提取 ===")
    print(f"读取 Bookmarks 目录: {bookmarks_dir}")
    
    # 获取所有 bookmark 文件（按文件名排序）
    bookmark_files = sorted(bookmarks_dir.glob("*.txt"))
    print(f"找到 {len(bookmark_files)} 个 bookmark 文件")
    
    # 打开 FirstExtract 文件用于写入
    with open(first_extract_path, "w", encoding="utf-8") as first_extract:
        first_extract.write("=== Initial Extraction Results ===\n")
        first_extract.write("=" * 80 + "\n\n")
        
        processed_count = 0
        skipped_count = 0
        relevant_count = 0
        
        for idx, bookmark_file in enumerate(bookmark_files, 1):
            # 读取 bookmark 内容
            content = bookmark_file.read_text(encoding="utf-8")
            title = extract_bookmark_title(content)
            
            print(f"\n[{idx}/{len(bookmark_files)}] 处理: {title}")
            
            # 检查是否应该跳过
            if should_skip_bookmark(title):
                print(f"  ⊗ 跳过 (匹配 SKIP 列表)")
                skipped_count += 1
                continue
            
            # 限制内容长度（避免超出 token 限制）
            # 保留前 8000 个字符（约 2000 tokens）
            if len(content) > 8000:
                content_for_llm = content[:8000] + "\n\n[Content truncated...]"
            else:
                content_for_llm = content
            
            # 构造 Prompt
            prompt = INITIAL_EXTRACTION_PROMPT.format(bookmark_content=content_for_llm)
            
            try:
                # 调用 LLM
                print(f"  → 调用 LLM 进行初步筛选...")
                response = llm_client.call_with_logging(
                    prompt=prompt,
                    log_type="initial",
                    bookmark_title=title
                )
                
                # 检查是否有相关信息
                if "no relevant information" in response.lower():
                    print(f"  ⊘ 无相关信息")
                else:
                    print(f"  ✓ 提取到相关信息")
                    relevant_count += 1
                    
                    # 写入 FirstExtract
                    first_extract.write(f"### Bookmark: {title}\n")
                    first_extract.write(f"File: {bookmark_file.name}\n")
                    first_extract.write("-" * 80 + "\n")
                    first_extract.write(response.strip() + "\n")
                    first_extract.write("=" * 80 + "\n\n")
                
                processed_count += 1
            
            except Exception as e:
                print(f"  ✗ 错误: {e}")
                # 记录错误但继续处理
                first_extract.write(f"### Bookmark: {title}\n")
                first_extract.write(f"ERROR: {str(e)}\n")
                first_extract.write("=" * 80 + "\n\n")
    
    print(f"\n=== 初步提取完成 ===")
    print(f"总共处理: {processed_count} 个 bookmarks")
    print(f"跳过: {skipped_count} 个 bookmarks")
    print(f"找到相关信息: {relevant_count} 个 bookmarks")
    print(f"结果已保存到: {first_extract_path}")
    print(f"日志已保存到: {log_dir}")
    
    return first_extract_path


# 测试代码
if __name__ == "__main__":
    import sys
    
    if len(sys.argv) < 2:
        print("用法: python initial_extraction.py <PDF基础目录>")
        print("示例: python initial_extraction.py sehk26012601375")
        sys.exit(1)
    
    pdf_base_dir = Path(sys.argv[1])
    perform_initial_extraction(pdf_base_dir)
