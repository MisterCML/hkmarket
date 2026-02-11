# -*- coding: utf-8 -*-
"""
使用 PyMuPDF 从港交所招股说明书 PDF 提取所有 bookmark，
并为每个 bookmark 生成包含完整页面内容的 txt 文件（表格以 JSON 存储）。
输出目录结构：<PDF文件名>/Bookmarks/
"""

import json
import os
import re
import sys
from pathlib import Path

import fitz  # PyMuPDF


SCRIPT_DIR = Path(__file__).resolve().parent


def sanitize_filename(title: str, index: int) -> str:
    """将 bookmark 标题转为安全文件名，避免重复。"""
    # 移除或替换 Windows 非法字符
    s = re.sub(r'[\\/:*?"<>|]', "_", title)
    s = re.sub(r"\s+", " ", s).strip()
    s = s[:200] if len(s) > 200 else s  # 限制长度
    if not s:
        s = f"bookmark_{index}"
    return f"{index:04d}_{s}.txt"


def get_toc_with_page_ranges(doc: fitz.Document):
    """
    获取 TOC 并为每个条目计算 (level, title, start_page_0, end_page_0)。
    get_toc() 返回的 page 在 PyMuPDF 中为 1-based。
    """
    toc = doc.get_toc()
    if not toc:
        return []
    page_count = len(doc)
    # PyMuPDF get_toc: (level, title, page), page 通常为 1-based
    one_based = toc[0][2] >= 1 and (page_count == 0 or toc[0][2] <= page_count)

    result = []
    for i, item in enumerate(toc):
        level, title, page = item[0], item[1], item[2]
        if one_based:
            start_0 = max(0, page - 1)
        else:
            start_0 = max(0, page)

        # 结束页：到“下一个同级或更高级”bookmark 的起始页（不含）为止
        end_0 = page_count - 1
        for j in range(i + 1, len(toc)):
            if toc[j][0] <= level:
                next_page = toc[j][2]  # 下一段的起始页（1-based 或 0-based）
                if one_based:
                    next_start_0 = max(0, next_page - 1)
                else:
                    next_start_0 = max(0, next_page)
                end_0 = next_start_0 - 1  # 当前段结束于前一页
                break
        end_0 = min(end_0, page_count - 1)
        if end_0 < start_0:
            end_0 = start_0
        result.append((level, title, start_0, end_0))
    return result


def bbox_vertical_order(bbox):
    """用于按垂直位置排序的 key：(y0, x0)。"""
    if hasattr(bbox, "y0"):
        return (bbox.y0, bbox.x0)
    if isinstance(bbox, (list, tuple)) and len(bbox) >= 4:
        return (bbox[1], bbox[0])
    return (0, 0)


def extract_tables_as_json(page: fitz.Page):
    """检测页面表格并返回 [(bbox, json_string), ...]。"""
    try:
        tables = page.find_tables()
    except Exception:
        return []
    out = []
    for t in tables:
        try:
            rows = t.extract()
            if not rows:
                continue
            # 表格式化为 list of list，再转为可序列化结构（确保为字符串）
            data = [[str(cell) if cell is not None else "" for cell in row] for row in rows]
            out.append((t.bbox, json.dumps(data, ensure_ascii=False, indent=2)))
        except Exception:
            continue
    return out


def extract_page_content_ordered(page: fitz.Page) -> str:
    """
    按阅读顺序提取页面内容：普通文本与表格交错。
    表格区域用表格的 JSON 表示，其余为普通文本。
    """
    try:
        block_dict = page.get_text("dict", flags=fitz.TEXT_PRESERVE_WHITESPACE)
    except Exception:
        block_dict = page.get_text("dict")

    blocks = block_dict.get("blocks") or []
    try:
        table_list = page.find_tables()
        table_bboxes = [(t.bbox, t) for t in table_list]
    except Exception:
        table_bboxes = []

    # 收集所有“输出单元”：文本块 或 表格
    class Item:
        def __init__(self, y0, x0, kind, content):
            self.y0, self.x0 = y0, x0
            self.kind = kind  # "text" | "table"
            self.content = content

    items = []
    for block in blocks:
        bbox = block.get("bbox")
        if not bbox:
            continue
        x0, y0, x1, y1 = bbox
        # 检查是否落在某个表格内（中心或大部分重叠则视为表格内）
        in_table = False
        for (tb_bbox, _) in table_bboxes:
            if hasattr(tb_bbox, "contains"):
                if tb_bbox.contains((x0 + x1) / 2, (y0 + y1) / 2):
                    in_table = True
                    break
            else:
                tx0, ty0, tx1, ty1 = tb_bbox
                if tx0 <= (x0 + x1) / 2 <= tx1 and ty0 <= (y0 + y1) / 2 <= ty1:
                    in_table = True
                    break
        if in_table:
            continue
        lines = block.get("lines") or []
        text_parts = []
        for line in lines:
            for span in line.get("spans") or []:
                text_parts.append(span.get("text") or "")
        text = "".join(text_parts)
        if text.strip():
            items.append(Item(y0, x0, "text", text))

    for bbox, table in table_bboxes:
        try:
            rows = table.extract()
            data = [[str(c) if c is not None else "" for c in row] for row in rows]
            json_str = json.dumps(data, ensure_ascii=False, indent=2)
            y0 = bbox.y0 if hasattr(bbox, "y0") else bbox[1]
            x0 = bbox.x0 if hasattr(bbox, "x0") else bbox[0]
            items.append(Item(y0, x0, "table", json_str))
        except Exception:
            pass

    items.sort(key=lambda x: (x.y0, x.x0))
    out_lines = []
    for it in items:
        if it.kind == "text":
            out_lines.append(it.content)
        else:
            out_lines.append("\n[TABLE_JSON]\n" + it.content + "\n[/TABLE_JSON]\n")
    return "\n".join(out_lines)


def extract_bookmarks_from_pdf(pdf_path: str) -> Path:
    """
    从指定的 PDF 文件提取 bookmarks 并保存到 <PDF名>/Bookmarks/ 目录。
    
    Args:
        pdf_path: PDF 文件的路径（相对或绝对）
    
    Returns:
        输出目录的 Path 对象
    """
    pdf_file = Path(pdf_path)
    if not pdf_file.exists():
        print(f"错误：未找到 PDF 文件: {pdf_file}", file=sys.stderr)
        sys.exit(1)
    
    # 创建输出目录：<PDF名>/Bookmarks/
    pdf_stem = pdf_file.stem  # 文件名（不含扩展名）
    output_base_dir = SCRIPT_DIR / pdf_stem
    bookmarks_dir = output_base_dir / "Bookmarks"
    bookmarks_dir.mkdir(parents=True, exist_ok=True)
    
    print(f"正在处理 PDF: {pdf_file.name}")
    print(f"输出目录: {bookmarks_dir}")
    
    doc = fitz.open(str(pdf_file))
    try:
        toc_ranges = get_toc_with_page_ranges(doc)
        if not toc_ranges:
            print("警告：该 PDF 没有 bookmark（目录）。")
            return output_base_dir
        
        print(f"共 {len(toc_ranges)} 个 bookmark，开始按顺序提取内容...")
        
        for idx, (level, title, start_0, end_0) in enumerate(toc_ranges):
            filename = sanitize_filename(title, idx)
            out_path = bookmarks_dir / filename
            parts = [
                f"# Bookmark: {title}\n",
                f"# Level: {level}\n",
                f"# Pages: {start_0 + 1}–{end_0 + 1} (1-based)\n",
                "=" * 60 + "\n\n",
            ]
            for page_num in range(start_0, end_0 + 1):
                page = doc.load_page(page_num)
                parts.append(f"\n--- Page {page_num + 1} (1-based) ---\n\n")
                parts.append(extract_page_content_ordered(page))
                parts.append("\n")
            text = "".join(parts)
            out_path.write_text(text, encoding="utf-8")
            print(f"  [{idx+1}/{len(toc_ranges)}] {out_path.name} (pages {start_0 + 1}-{end_0 + 1})")
    finally:
        doc.close()
    
    print(f"✓ 完成！所有 bookmarks 已保存到: {bookmarks_dir}")
    return output_base_dir


def main():
    """主函数，支持命令行参数指定 PDF 路径。"""
    if len(sys.argv) > 1:
        pdf_path = sys.argv[1]
    else:
        # 默认路径（向后兼容）
        pdf_path = SCRIPT_DIR / "港交所招股说明书" / "sehk26012601375.pdf"
    
    extract_bookmarks_from_pdf(pdf_path)


if __name__ == "__main__":
    main()
