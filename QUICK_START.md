# 快速开始指南

## 一、安装依赖（首次使用）

```bash
pip install -r requirements.txt
```

## 二、运行系统

```bash
python main.py "港交所招股说明书/sehk26012601375.pdf"
```

## 三、查看结果

处理完成后，查看以下文件：

### 推荐优先查看：

1. **`sehk26012601375/Output/complete_extraction.json`**
   - 包含所有提取的信息
   - 结构清晰，便于查询

2. **`sehk26012601375/Output/beneficiaries_format2.json`**
   - 受益人线索格式
   - 含优先级和匹配评分
   - 适合财富管理使用

### 其他文件：

- `beneficiaries_format1.json` - 受益人详细信息
- `downstream_system.json` - 下游系统专用格式
- `FirstExtract.txt` - 初步提取结果（中间文件）
- `Log/` - API 调用日志

## 四、常见命令

```bash
# 查看帮助
python main.py

# 使用相对路径
python main.py 港交所招股说明书/sehk26012601375.pdf

# 使用绝对路径
python main.py "D:/Documents/招股书.pdf"

# 仅提取 Bookmarks（不调用 AI）
python extract_bookmarks.py 港交所招股说明书/sehk26012601375.pdf
```

## 五、预期处理时间

- **小型 PDF** (< 100 页): 5-10 分钟
- **中型 PDF** (100-500 页): 10-20 分钟
- **大型 PDF** (> 500 页): 20-40 分钟

*实际时间取决于 Bookmarks 数量和 API 响应速度*

## 六、输出目录结构

```
sehk26012601375/
├── Bookmarks/              ← PDF 章节文本
├── FirstExtract.txt        ← 初步筛选结果
├── Output/                 ← JSON 输出文件 ★
│   ├── complete_extraction.json
│   ├── beneficiaries_format1.json
│   ├── beneficiaries_format2.json
│   └── downstream_system.json
└── Log/                    ← API 调用日志
    ├── 20260211_103045_initial.log
    └── 20260211_103512_precise.log
```

## 七、故障排查

### 错误：找不到模块

```bash
pip install PyMuPDF requests
```

### 错误：找不到 PDF 文件

使用绝对路径或确保相对路径正确。

### 错误：API 调用失败

查看 `Log/` 目录中的日志文件，确认是否在内网环境。

## 八、重要提示

⚠️ **内网环境**：LLM API 为内网地址，必须在内网运行  
⚠️ **处理时间**：初次运行可能较慢，请耐心等待  
⚠️ **日志审计**：所有 API 调用都有完整日志记录  
⚠️ **数据安全**：处理的数据可能包含敏感信息，请注意保密

## 九、下一步

1. ✅ 运行系统提取信息
2. 📊 查看 `complete_extraction.json` 了解提取结果
3. 👥 使用 `beneficiaries_format2.json` 生成客户线索
4. 🔍 检查 `Log/` 目录优化 Prompt
5. 🔄 根据需要调整配置和重新运行

---

详细文档请查看 [README.md](README.md)
