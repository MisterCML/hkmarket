# -*- coding: utf-8 -*-
"""
Precise Extraction Module - 精准识别和提取信息
基于初步识别结果，进行二次精准识别并输出结构化 JSON
"""

import json
import re
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Any

from llm_client import LLMClient


# JSON Schema 模板
JSON_SCHEMA_TEMPLATE = """
{
  "company_info": {
    "basic_info": {
      "name_cn": "公司中文全称",
      "name_en": "公司英文全称",
      "stock_code": "拟上市股票代码",
      "listing_date": "预计上市日期",
      "incorporation": {
        "date": "成立时间",
        "location": "注册地",
        "legal_form": "企业性质"
      }
    },
    "business": {
      "industry": "所属行业",
      "sector": "细分领域",
      "summary": "一句话业务描述（30-50字）",
      "detailed_description": "详细业务说明（200字内）",
      "key_products_services": ["核心产品/服务1", "核心产品/服务2"],
      "business_model": "商业模式简述",
      "target_customers": "目标客户群"
    },
    "market_position": {
      "ranking": "行业排名",
      "market_share": "市场份额",
      "competitive_advantages": ["核心竞争优势1", "核心竞争优势2"],
      "key_partners": ["重要合作伙伴"]
    },
    "financial_highlights": {
      "recent_period": "最近财报期间",
      "revenue": {
        "amount": "收入金额",
        "growth_rate": "增长率",
        "trend": "增长趋势"
      },
      "profitability": {
        "net_profit": "净利润",
        "margin": "利润率"
      },
      "key_metrics": {
        "gmv": "GMV等关键指标"
      }
    },
    "ipo_details": {
      "price_range": "发行价格区间（如：HK$10.00 - HK$12.00）",
      "shares_offered": "发行股份数量",
      "percentage_of_total": "发行股份占总股本比例",
      "fundraising_amount": "募资金额区间",
      "total_shares_post_ipo": "发行后总股本",
      "valuation": {
        "pre_money": "发行前估值",
        "post_money": "发行后估值",
        "market_cap_low": "市值下限（按发行价下限）",
        "market_cap_mid": "市值中值",
        "market_cap_high": "市值上限（按发行价上限）"
      },
      "underwriters": ["保荐机构1", "保荐机构2"]
    }
  },
  "beneficiaries": [
    {
      "name": "姓名",
      "name_en": "英文姓名",
      "role": "职位/角色",
      "shareholding": {
        "shares": "持股数量",
        "percentage": "持股比例",
        "share_type": "股份类型（H股/内资股等）",
        "market_value": {
          "net_worth_estimation": "按发行价下限计算的持股市值",
          "currency": "币种（如HK$、RMB等）"
        }
      },
      "background": "简历背景",
      "other_positions": ["其他职务"],
      "category": "分类（董事/高管/股东）"
    }
  ]
}
"""


# 精准识别的 Prompt 模板（英文）
PRECISE_EXTRACTION_PROMPT = """You are a professional prospectus analyst. Please extract precise information from the preliminary data below and output in JSON format.

Requirements:
1. Extract all beneficiary information (directors, executives, shareholders)
2. Calculate market value of holdings = number of shares × offering price (or shareholding percentage × total market cap)
3. Output complete company basic info, business info, market position, financial highlights, IPO valuation
4. Strictly follow the JSON schema provided below
5. Preserve original text for names and positions (mixed Chinese/English as in source)
6. For missing fields, use null or empty string "" instead of omitting them

JSON Schema:
{json_schema}

Preliminary extracted information:
{first_extract_content}

Please output ONLY valid JSON without any additional explanation or markdown formatting.
"""


def perform_precise_extraction(pdf_base_dir: Path) -> Dict[str, Path]:
    """
    执行精准信息提取并生成多格式 JSON 输出
    
    Args:
        pdf_base_dir: PDF 输出基础目录（例如：sehk26012601375/）
    
    Returns:
        生成的 JSON 文件路径字典
    """
    first_extract_path = pdf_base_dir / "FirstExtract.txt"
    log_dir = pdf_base_dir / "Log"
    output_dir = pdf_base_dir / "Output"
    output_dir.mkdir(parents=True, exist_ok=True)
    
    if not first_extract_path.exists():
        raise FileNotFoundError(f"FirstExtract 文件不存在: {first_extract_path}")
    
    print(f"\n=== 步骤3: 精准信息提取 ===")
    print(f"读取初步提取结果: {first_extract_path}")
    
    # 读取 FirstExtract 内容
    first_extract_content = first_extract_path.read_text(encoding="utf-8")
    
    # 初始化 LLM Client
    llm_client = LLMClient(log_dir=log_dir, verify_ssl=False)
    
    # 构造 Prompt
    prompt = PRECISE_EXTRACTION_PROMPT.format(
        json_schema=JSON_SCHEMA_TEMPLATE,
        first_extract_content=first_extract_content
    )
    
    print(f"→ 调用 LLM 进行精准提取...")
    
    try:
        # 调用 LLM
        response = llm_client.call_with_logging(
            prompt=prompt,
            log_type="precise",
            bookmark_title="Complete Extraction"
        )
        
        print(f"✓ LLM 响应已收到")
        
        # 清理响应（移除可能的 markdown 格式）
        response = response.strip()
        if response.startswith("```json"):
            response = response[7:]
        if response.startswith("```"):
            response = response[3:]
        if response.endswith("```"):
            response = response[:-3]
        response = response.strip()
        
        # 解析 JSON
        print(f"→ 解析 JSON 响应...")
        extracted_data = json.loads(response)
        
        print(f"✓ JSON 解析成功")
        
        # 后处理：计算持股市值、去重合并等
        processed_data = post_process_data(extracted_data)
        
        # 生成输出文件
        output_files = generate_output_files(processed_data, output_dir, pdf_base_dir.name)
        
        print(f"\n=== 精准提取完成 ===")
        print(f"生成的文件:")
        for name, path in output_files.items():
            print(f"  - {name}: {path}")
        
        return output_files
    
    except json.JSONDecodeError as e:
        print(f"✗ JSON 解析失败: {e}")
        print(f"尝试手动修复...")
        
        # 保存原始响应用于调试
        error_log_path = output_dir / "error_response.txt"
        error_log_path.write_text(response, encoding="utf-8")
        print(f"原始响应已保存到: {error_log_path}")
        raise
    
    except Exception as e:
        print(f"✗ 精准提取失败: {e}")
        raise


def post_process_data(data: Dict[str, Any]) -> Dict[str, Any]:
    """
    后处理提取的数据：计算市值、去重合并等
    
    Args:
        data: 提取的原始数据
    
    Returns:
        处理后的数据
    """
    print(f"→ 后处理数据...")
    
    # 获取 IPO 估值信息
    ipo_details = data.get("company_info", {}).get("ipo_details", {})
    valuation = ipo_details.get("valuation", {})
    
    # 提取发行价下限和市值下限
    price_range = ipo_details.get("price_range", "")
    market_cap_low = valuation.get("market_cap_low", "")
    
    # 处理受益人数据
    beneficiaries = data.get("beneficiaries", [])
    for beneficiary in beneficiaries:
        shareholding = beneficiary.get("shareholding", {})
        
        # 如果有持股信息但没有市值，尝试计算
        if shareholding and not shareholding.get("market_value"):
            market_value = calculate_market_value(shareholding, valuation, price_range)
            if market_value:
                shareholding["market_value"] = market_value
        
        # 确保必要字段存在
        if "category" not in beneficiary or not beneficiary["category"]:
            beneficiary["category"] = categorize_beneficiary(beneficiary.get("role", ""))
    
    # 受益人去重合并（基于姓名）
    beneficiaries = deduplicate_beneficiaries(beneficiaries)
    data["beneficiaries"] = beneficiaries
    
    print(f"✓ 后处理完成，共 {len(beneficiaries)} 个受益人")
    
    return data


def calculate_market_value(shareholding: Dict, valuation: Dict, price_range: str) -> Dict:
    """
    计算持股市值
    
    Args:
        shareholding: 持股信息
        valuation: 估值信息
        price_range: 发行价格区间
    
    Returns:
        市值信息字典
    """
    try:
        # 尝试从 price_range 提取发行价下限
        price_match = re.search(r'(HK\$|USD\$|RMB)?\s*([0-9,.]+)', price_range)
        if price_match:
            currency = price_match.group(1) or "HK$"
            price_low = float(price_match.group(2).replace(',', ''))
            
            # 如果有持股数量
            shares = shareholding.get("shares")
            if shares:
                if isinstance(shares, str):
                    shares = float(re.sub(r'[^0-9.]', '', shares))
                market_value = shares * price_low
                return {
                    "net_worth_estimation": f"{currency}{market_value:,.2f}",
                    "currency": currency.rstrip('$')
                }
            
            # 如果有持股比例
            percentage = shareholding.get("percentage")
            if percentage:
                if isinstance(percentage, str):
                    percentage = float(re.sub(r'[^0-9.]', '', percentage)) / 100
                
                # 从 market_cap_low 计算
                market_cap_low = valuation.get("market_cap_low", "")
                if market_cap_low:
                    cap_match = re.search(r'([0-9,.]+)', str(market_cap_low))
                    if cap_match:
                        cap_value = float(cap_match.group(1).replace(',', ''))
                        market_value = cap_value * percentage
                        return {
                            "net_worth_estimation": f"{currency}{market_value:,.2f}",
                            "currency": currency.rstrip('$')
                        }
    
    except Exception as e:
        print(f"  警告: 市值计算失败: {e}")
    
    return None


def categorize_beneficiary(role: str) -> str:
    """
    根据职位分类受益人
    
    Args:
        role: 职位描述
    
    Returns:
        分类（董事/高管/股东）
    """
    role_lower = role.lower()
    
    if any(keyword in role_lower for keyword in ["director", "董事", "chairman", "主席"]):
        return "董事"
    elif any(keyword in role_lower for keyword in ["ceo", "cfo", "cto", "总经理", "高管", "executive"]):
        return "高管"
    elif any(keyword in role_lower for keyword in ["shareholder", "股东", "investor"]):
        return "股东"
    else:
        return "其他"


def deduplicate_beneficiaries(beneficiaries: List[Dict]) -> List[Dict]:
    """
    受益人去重合并（基于姓名）
    
    Args:
        beneficiaries: 受益人列表
    
    Returns:
        去重后的受益人列表
    """
    unique_map = {}
    
    for beneficiary in beneficiaries:
        name = beneficiary.get("name") or beneficiary.get("name_en", "")
        
        if name in unique_map:
            # 合并信息（保留更完整的信息）
            existing = unique_map[name]
            for key, value in beneficiary.items():
                if not existing.get(key) and value:
                    existing[key] = value
        else:
            unique_map[name] = beneficiary
    
    return list(unique_map.values())


def generate_output_files(data: Dict[str, Any], output_dir: Path, pdf_name: str) -> Dict[str, Path]:
    """
    生成多格式 JSON 输出文件
    
    Args:
        data: 处理后的数据
        output_dir: 输出目录
        pdf_name: PDF 文件名
    
    Returns:
        生成的文件路径字典
    """
    print(f"→ 生成 JSON 输出文件...")
    
    output_files = {}
    
    # 1. 完整提取数据（整合 JSON）
    complete_data = {
        "pdf_name": pdf_name,
        "extraction_date": datetime.now().strftime("%Y-%m-%d"),
        "company_info": data.get("company_info", {}),
        "beneficiaries": data.get("beneficiaries", []),
        "downstream_formats": {}
    }
    
    complete_path = output_dir / "complete_extraction.json"
    complete_path.write_text(json.dumps(complete_data, ensure_ascii=False, indent=2), encoding="utf-8")
    output_files["complete_extraction"] = complete_path
    
    # 2. 受益人格式1（详细格式）
    beneficiaries_format1 = data.get("beneficiaries", [])
    format1_path = output_dir / "beneficiaries_format1.json"
    format1_path.write_text(json.dumps(beneficiaries_format1, ensure_ascii=False, indent=2), encoding="utf-8")
    output_files["beneficiaries_format1"] = format1_path
    
    # 3. 受益人格式2（线索格式）
    beneficiaries_format2 = convert_to_lead_format(data.get("beneficiaries", []), data.get("company_info", {}))
    format2_path = output_dir / "beneficiaries_format2.json"
    format2_path.write_text(json.dumps(beneficiaries_format2, ensure_ascii=False, indent=2), encoding="utf-8")
    output_files["beneficiaries_format2"] = format2_path
    
    # 4. 下游系统格式
    downstream_format = convert_to_downstream_format(data.get("company_info", {}))
    downstream_path = output_dir / "downstream_system.json"
    downstream_path.write_text(json.dumps(downstream_format, ensure_ascii=False, indent=2), encoding="utf-8")
    output_files["downstream_system"] = downstream_path
    
    return output_files


def convert_to_lead_format(beneficiaries: List[Dict], company_info: Dict) -> List[Dict]:
    """
    转换为线索格式（格式2）
    
    Args:
        beneficiaries: 受益人列表
        company_info: 公司信息
    
    Returns:
        线索格式列表
    """
    lead_format = []
    company_name = company_info.get("basic_info", {}).get("name_en") or company_info.get("basic_info", {}).get("name_cn", "")
    
    for idx, beneficiary in enumerate(beneficiaries, 1):
        # 计算净资产估值
        market_value = beneficiary.get("shareholding", {}).get("market_value", {})
        net_worth = market_value.get("net_worth_estimation", "Unknown")
        
        # 生成 rational
        role = beneficiary.get("role", "")
        shareholding_pct = beneficiary.get("shareholding", {}).get("percentage", "")
        rational = f"{role} at {company_name}"
        if shareholding_pct:
            rational += f" with {shareholding_pct} shareholding"
        
        # 判断优先级
        priority = "High" if "董事" in beneficiary.get("category", "") or "director" in role.lower() else "Medium"
        
        lead = {
            "id": f"{1000 + idx}",
            "name": beneficiary.get("name_en") or beneficiary.get("name", ""),
            "role": role,
            "targetCompany": company_name,
            "netWorthEstimate": net_worth,
            "rational": rational,
            "priority": priority,
            "status": "New",
            "matchScore": 3
        }
        lead_format.append(lead)
    
    return lead_format


def convert_to_downstream_format(company_info: Dict) -> Dict:
    """
    转换为下游系统格式
    
    Args:
        company_info: 公司信息
    
    Returns:
        下游系统格式字典
    """
    basic_info = company_info.get("basic_info", {})
    business = company_info.get("business", {})
    ipo_details = company_info.get("ipo_details", {})
    
    return {
        "ticker": basic_info.get("stock_code", ""),
        "companyName": basic_info.get("name_en") or basic_info.get("name_cn", ""),
        "sector": business.get("industry", ""),
        "listingDate": basic_info.get("listing_date", ""),
        "offeringSize": ipo_details.get("fundraising_amount", ""),
        "description": business.get("detailed_description", ""),
        "underwriters": ipo_details.get("underwriters", [])
    }


# 测试代码
if __name__ == "__main__":
    import sys
    
    if len(sys.argv) < 2:
        print("用法: python precise_extraction.py <PDF基础目录>")
        print("示例: python precise_extraction.py sehk26012601375")
        sys.exit(1)
    
    pdf_base_dir = Path(sys.argv[1])
    perform_precise_extraction(pdf_base_dir)
