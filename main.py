# -*- coding: utf-8 -*-
"""
Main Program - 港交所招股说明书信息提取系统
整合所有模块，提供统一的执行入口
"""

import sys
import time
from pathlib import Path

from extract_bookmarks import extract_bookmarks_from_pdf
from initial_extraction import perform_initial_extraction
from precise_extraction import perform_precise_extraction


def print_banner():
    """打印程序标题"""
    print("=" * 80)
    print("港交所招股说明书信息提取系统")
    print("HKEX Prospectus Information Extraction System")
    print("=" * 80)
    print()


def print_usage():
    """打印使用说明"""
    print("用法: python main.py <PDF文件路径>")
    print()
    print("示例:")
    print('  python main.py "港交所招股说明书/sehk26012601375.pdf"')
    print('  python main.py sehk26012601375.pdf')
    print()
    print("功能:")
    print("  1. 按照 Bookmarks 拆分 PDF，提取所有页面内容")
    print("  2. 使用 LLM 进行初步信息筛选")
    print("  3. 使用 LLM 进行精准信息提取")
    print("  4. 生成多格式 JSON 输出（受益人、公司信息、下游系统格式）")
    print()
    print("输出目录结构:")
    print("  <PDF名>/")
    print("    ├── Bookmarks/          # Bookmark 文本文件")
    print("    ├── FirstExtract.txt    # 初步提取结果")
    print("    ├── Output/             # JSON 输出文件")
    print("    └── Log/                # API 调用日志")


def main():
    """主函数"""
    print_banner()
    
    # 检查命令行参数
    if len(sys.argv) < 2:
        print("错误：缺少 PDF 文件路径参数\n")
        print_usage()
        sys.exit(1)
    
    pdf_path = sys.argv[1]
    pdf_file = Path(pdf_path)
    
    # 检查文件是否存在
    if not pdf_file.exists():
        print(f"错误：PDF 文件不存在: {pdf_path}")
        sys.exit(1)
    
    print(f"目标 PDF: {pdf_file.name}")
    print(f"完整路径: {pdf_file.resolve()}")
    print()
    
    start_time = time.time()
    
    try:
        # ===== 步骤 1: 提取 Bookmarks =====
        print("▶ 步骤 1/3: 提取 PDF Bookmarks")
        print("-" * 80)
        
        step1_start = time.time()
        pdf_base_dir = extract_bookmarks_from_pdf(str(pdf_file))
        step1_duration = time.time() - step1_start
        
        print(f"✓ 步骤 1 完成 (耗时: {step1_duration:.1f}秒)")
        print()
        
        # ===== 步骤 2: 初步信息提取 =====
        print("▶ 步骤 2/3: 初步信息提取")
        print("-" * 80)
        
        step2_start = time.time()
        first_extract_path = perform_initial_extraction(pdf_base_dir)
        step2_duration = time.time() - step2_start
        
        print(f"✓ 步骤 2 完成 (耗时: {step2_duration:.1f}秒)")
        print()
        
        # ===== 步骤 3: 精准信息提取 =====
        print("▶ 步骤 3/3: 精准信息提取")
        print("-" * 80)
        
        step3_start = time.time()
        output_files = perform_precise_extraction(pdf_base_dir)
        step3_duration = time.time() - step3_start
        
        print(f"✓ 步骤 3 完成 (耗时: {step3_duration:.1f}秒)")
        print()
        
        # ===== 完成总结 =====
        total_duration = time.time() - start_time
        
        print("=" * 80)
        print("✓ 所有步骤完成！")
        print("=" * 80)
        print()
        print(f"总耗时: {total_duration:.1f}秒")
        print()
        print("生成的文件:")
        print(f"  📁 Bookmarks 目录: {pdf_base_dir / 'Bookmarks'}")
        print(f"  📄 初步提取结果: {first_extract_path}")
        print(f"  📁 JSON 输出目录: {pdf_base_dir / 'Output'}")
        print()
        print("JSON 文件:")
        for name, path in output_files.items():
            print(f"  • {path.name}")
        print()
        print(f"  📁 日志目录: {pdf_base_dir / 'Log'}")
        print()
        print("建议后续操作:")
        print("  1. 查看 Output/complete_extraction.json 了解完整提取结果")
        print("  2. 检查 beneficiaries_format2.json 获取受益人线索")
        print("  3. 使用 downstream_system.json 对接下游系统")
        print("  4. 查看 Log/ 目录中的日志文件了解 API 调用详情")
        print()
    
    except KeyboardInterrupt:
        print("\n\n⚠ 用户中断执行")
        sys.exit(1)
    
    except Exception as e:
        print(f"\n\n✗ 执行失败: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()
