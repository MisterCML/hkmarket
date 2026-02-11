# 港交所招股说明书信息提取系统

HKEX Prospectus Information Extraction System

## 项目简介

这是一个基于 AI 的招股说明书信息提取系统，用于从港交所上市公司的招股说明书 PDF 中自动提取受益人信息、公司基本信息、财务数据等，并生成结构化的 JSON 输出，用于私人银行财富管理线索生成。

## 功能特点

1. **智能 PDF 解析**：按照 PDF Bookmarks 自动拆分文档，提取文本和表格内容
2. **两阶段 AI 提取**：
   - 初步筛选：快速识别包含关键信息的章节
   - 精准提取：深度解析并输出结构化 JSON
3. **多格式输出**：
   - 受益人详细信息（持股、市值、背景等）
   - 受益人线索格式（含优先级、匹配评分）
   - 公司完整信息（基本信息、业务、财务、IPO 估值）
   - 下游系统专用格式
4. **完整日志记录**：记录所有 LLM API 调用的输入输出，便于审计和优化

## 系统架构

```
港交所最终版/
├── extract_bookmarks.py      # PDF Bookmarks 提取模块
├── llm_client.py              # LLM API 客户端封装
├── initial_extraction.py      # 初步信息筛选模块
├── precise_extraction.py      # 精准信息提取模块
├── main.py                    # 主程序入口
├── requirements.txt           # 依赖包列表
└── README.md                  # 本文档
```

## 环境要求

- **Python**: 3.12.7
- **操作系统**: Windows / Linux / macOS
- **网络**: 需要访问内网 AI API（仅内网环境）

## 安装步骤

### 1. 安装依赖

```bash
pip install -r requirements.txt
```

### 2. 验证安装

```bash
python -c "import fitz; import requests; print('依赖安装成功')"
```

## 使用方法

### 基本用法

```bash
python main.py <PDF文件路径>
```

### 示例

```bash
# 使用相对路径
python main.py "港交所招股说明书/sehk26012601375.pdf"

# 使用绝对路径
python main.py "D:/Documents/sehk26012601375.pdf"
```

### 执行流程

系统将自动执行以下三个步骤：

**步骤 1: 提取 PDF Bookmarks**
- 读取 PDF 文件的目录结构
- 为每个 bookmark 创建独立的文本文件
- 提取表格并转换为 JSON 格式
- 输出到 `<PDF名>/Bookmarks/` 目录

**步骤 2: 初步信息筛选**
- 遍历所有 bookmark 文本文件
- 跳过无关章节（WARNING、DEFINITIONS 等）
- 调用 LLM 识别包含关键信息的章节
- 输出到 `<PDF名>/FirstExtract.txt`

**步骤 3: 精准信息提取**
- 读取初步筛选结果
- 调用 LLM 进行深度解析和结构化提取
- 计算持股市值、去重合并受益人
- 生成多格式 JSON 输出到 `<PDF名>/Output/`

## 输出文件说明

### 目录结构

```
<PDF文件名>/
├── Bookmarks/                 # Bookmark 文本文件
│   ├── 0000_WARNING.txt
│   ├── 0001_IMPORTANT.txt
│   ├── 0010_SUMMARY.txt
│   └── ...
├── FirstExtract.txt           # 初步提取结果
├── Output/                    # JSON 输出文件
│   ├── complete_extraction.json       # 完整数据（推荐）
│   ├── beneficiaries_format1.json     # 受益人详细格式
│   ├── beneficiaries_format2.json     # 受益人线索格式
│   └── downstream_system.json         # 下游系统格式
└── Log/                       # API 调用日志
    ├── 20260211_103045_initial.log
    └── 20260211_103512_precise.log
```

### JSON 文件详解

#### 1. `complete_extraction.json` - 完整提取数据（推荐）

整合了所有提取的信息，结构清晰，便于查询和处理。

```json
{
  "pdf_name": "sehk26012601375",
  "extraction_date": "2026-02-11",
  "company_info": {
    "basic_info": { ... },
    "business": { ... },
    "market_position": { ... },
    "financial_highlights": { ... },
    "ipo_details": { ... }
  },
  "beneficiaries": [ ... ]
}
```

#### 2. `beneficiaries_format1.json` - 受益人详细格式

包含受益人的完整信息（持股、市值、背景等）。

```json
[
  {
    "name": "张三",
    "name_en": "Zhang San",
    "role": "Executive Director",
    "shareholding": {
      "shares": "10000000",
      "percentage": "5.5%",
      "market_value": {
        "net_worth_estimation": "HK$50,000,000",
        "currency": "HK"
      }
    },
    "category": "董事"
  }
]
```

#### 3. `beneficiaries_format2.json` - 受益人线索格式

为私人银行财富管理定制的线索格式，含优先级和匹配评分。

```json
[
  {
    "id": "1001",
    "name": "Zhang San",
    "role": "Executive Director",
    "targetCompany": "Company Name Ltd.",
    "netWorthEstimate": "HK$50,000,000",
    "rational": "Executive Director at Company Name Ltd. with 5.5% shareholding",
    "priority": "High",
    "status": "New",
    "matchScore": 3
  }
]
```

#### 4. `downstream_system.json` - 下游系统格式

为特定下游系统定制的格式。

```json
{
  "ticker": "9988.HK",
  "companyName": "Company Name Ltd.",
  "sector": "Technology",
  "listingDate": "2026-03-15",
  "offeringSize": "$500M HKD",
  "description": "公司业务描述...",
  "underwriters": ["HSBC", "Goldman Sachs"]
}
```

## 配置说明

### LLM API 配置

API 配置位于 `llm_client.py` 文件中，包括：

- **Token API**: 获取 JWT Token（有效期 30 秒）
- **Model API**: 调用 GPT-4o-mini 模型
- **固定参数**: 已内置，无需修改

### 跳过的 Bookmarks

系统会自动跳过以下无关章节（可在 `initial_extraction.py` 中修改）：

- WARNING
- IMPORTANT
- EXPECTED TIMETABLE
- CONTENTS
- DEFINITIONS
- GLOSSARY OF TECHNICAL TERMS
- FORWARD-LOOKING STATEMENTS
- RISK FACTORS
- ... 等

## 注意事项

1. **内网环境**：LLM API 为内网地址，必须在内网环境中运行
2. **Token 有效期**：Token 仅有效 30 秒，系统会自动在每次调用前重新获取
3. **处理时间**：取决于 PDF 大小和 bookmark 数量，通常需要 5-30 分钟
4. **日志记录**：所有 API 调用都会记录到 Log 目录，便于审计和调试
5. **错误处理**：如果 API 调用失败，系统会自动重试 3 次

## 单独运行模块

除了使用 `main.py` 统一执行外，也可以单独运行各个模块：

```bash
# 仅提取 Bookmarks
python extract_bookmarks.py "港交所招股说明书/sehk26012601375.pdf"

# 仅初步提取（需要先运行 extract_bookmarks.py）
python initial_extraction.py sehk26012601375

# 仅精准提取（需要先运行 initial_extraction.py）
python precise_extraction.py sehk26012601375
```

## 故障排查

### 问题 1: `ModuleNotFoundError: No module named 'fitz'`

**解决方法**:
```bash
pip install PyMuPDF
```

### 问题 2: LLM API 调用失败

**可能原因**:
- 不在内网环境
- Token 过期（系统会自动处理）
- API 服务暂时不可用

**解决方法**: 查看 `Log/` 目录中的日志文件获取详细错误信息

### 问题 3: JSON 解析失败

**可能原因**: LLM 返回的格式不标准

**解决方法**: 
- 查看 `Output/error_response.txt` 文件
- 调整 Prompt 或手动修复 JSON

### 问题 4: PDF 文件找不到

**解决方法**: 使用绝对路径或确保相对路径正确

```bash
# 使用绝对路径
python main.py "D:/full/path/to/file.pdf"

# 或者先切换到 PDF 所在目录
cd 港交所招股说明书
python ../main.py sehk26012601375.pdf
```

## 开发和测试

### 测试准备

由于 LLM API 为内网服务，无法在开发环境直接测试。建议：

1. **分阶段测试**：先测试 PDF 解析（步骤1），再测试 LLM 调用（步骤2、3）
2. **模拟数据**：创建 mock 数据测试 JSON 生成逻辑
3. **内网环境**：在有权限的内网机器上进行完整测试

### 日志分析

查看 `Log/` 目录中的日志文件了解：
- API 调用的 Prompt 和 Response
- Token 使用情况
- 调用耗时

## 版本历史

- **v1.0.0** (2026-02-11): 初始版本
  - PDF Bookmarks 提取
  - 两阶段 AI 信息提取
  - 多格式 JSON 输出
  - 完整日志记录

## 技术支持

如有问题或建议，请联系开发团队。

---

**注意**: 本系统处理的数据可能包含敏感信息，请遵守公司数据安全政策。
