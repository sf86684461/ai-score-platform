#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""测试百度OCR实际返回的数据结构"""
import sys
import os
import json
import base64
import requests

sys.path.insert(0, 'backend')

# 从配置文件读取
try:
    with open('instance/ocr_settings.json', 'r', encoding='utf-8') as f:
        cfg = json.load(f)
    
    API_KEY = cfg.get('baidu_api_key')
    SECRET_KEY = cfg.get('baidu_secret_key')
    API_URL = cfg.get('baidu_api_url', 'https://aip.baidubce.com/rest/2.0/ocr/v1/paper_cut_edu')
    
    print(f"✓ 读取配置成功")
    print(f"  API Key: {API_KEY[:8]}***")
    print(f"  API URL: {API_URL}")
except Exception as e:
    print(f"✗ 读取配置失败: {e}")
    sys.exit(1)

# 获取 access_token
def get_access_token():
    url = "https://aip.baidubce.com/oauth/2.0/token"
    params = {
        "grant_type": "client_credentials",
        "client_id": API_KEY,
        "client_secret": SECRET_KEY
    }
    try:
        response = requests.post(url, params=params, timeout=10)
        response.raise_for_status()
        data = response.json()
        if 'access_token' in data:
            print(f"✓ 获取 access_token 成功: {data['access_token'][:20]}...")
            return data['access_token']
        else:
            print(f"✗ 获取 access_token 失败: {data}")
            return None
    except Exception as e:
        print(f"✗ 获取 access_token 异常: {e}")
        return None

# 查找一个测试PDF文件
def find_test_pdf():
    # 尝试多个可能的路径
    search_dirs = ['uploads', 'backend/uploads', 'instance/uploads']
    for upload_dir in search_dirs:
        if os.path.exists(upload_dir):
            for root, dirs, files in os.walk(upload_dir):
                for f in files:
                    if f.lower().endswith('.pdf'):
                        return os.path.join(root, f)
    return None

# 测试OCR接口
def test_ocr(pdf_path, token):
    print(f"\n开始测试 OCR 接口...")
    print(f"  PDF 文件: {pdf_path}")
    print(f"  文件大小: {os.path.getsize(pdf_path) / 1024:.1f} KB")
    
    # 读取PDF并转换为base64
    with open(pdf_path, 'rb') as f:
        pdf_content = f.read()
        pdf_b64 = base64.b64encode(pdf_content).decode('utf-8')
    
    print(f"  Base64 长度: {len(pdf_b64)}")
    
    # 准备请求
    url = f"{API_URL}?access_token={token}"
    headers = {"Content-Type": "application/x-www-form-urlencoded"}
    data = {
        "pdf_file": pdf_b64,
        "language_type": "CHN_ENG",
        "detect_direction": "true",
        "skip_no_text": "true"
    }
    
    print(f"\n发送请求到: {API_URL}")
    try:
        response = requests.post(url, data=data, headers=headers, timeout=60)
        print(f"✓ 响应状态码: {response.status_code}")
        
        result = response.json()
        
        # 保存完整响应
        with open('baidu_ocr_response.json', 'w', encoding='utf-8') as f:
            json.dump(result, f, ensure_ascii=False, indent=2)
        print(f"✓ 完整响应已保存到: baidu_ocr_response.json")
        
        # 分析响应
        print(f"\n响应分析:")
        print(f"  顶层字段: {list(result.keys())}")
        
        # 检查各种可能的字段
        for field in ['qus_result', 'qus_result_num', 'results', 'result', 'error_code', 'error_msg']:
            if field in result:
                value = result[field]
                if isinstance(value, list):
                    print(f"  {field}: 列表，长度={len(value)}")
                    if len(value) > 0:
                        print(f"    第一项字段: {list(value[0].keys()) if isinstance(value[0], dict) else type(value[0])}")
                elif isinstance(value, dict):
                    print(f"  {field}: 字典，字段={list(value.keys())}")
                else:
                    print(f"  {field}: {value}")
        
        # 如果有 qus_result，详细分析
        if 'qus_result' in result and isinstance(result['qus_result'], list):
            print(f"\nqus_result 详细信息:")
            for i, item in enumerate(result['qus_result'][:3]):
                print(f"  题目 {i+1}:")
                if isinstance(item, dict):
                    for k, v in item.items():
                        if isinstance(v, str):
                            print(f"    {k}: {v[:100]}..." if len(v) > 100 else f"    {k}: {v}")
                        elif isinstance(v, list):
                            print(f"    {k}: 列表，长度={len(v)}")
                        else:
                            print(f"    {k}: {v}")
        
        return result
        
    except Exception as e:
        print(f"✗ 请求失败: {e}")
        import traceback
        traceback.print_exc()
        return None

if __name__ == '__main__':
    # 1. 获取 token
    token = get_access_token()
    if not token:
        sys.exit(1)
    
    # 2. 查找测试文件
    pdf_path = find_test_pdf()
    if not pdf_path:
        print("✗ 未找到测试PDF文件")
        sys.exit(1)
    
    # 3. 测试OCR
    result = test_ocr(pdf_path, token)
    
    if result:
        print("\n" + "="*60)
        print("测试完成！请查看 baidu_ocr_response.json 了解详细响应")
        print("="*60)
