# 直链清单使用说明

- 文件路径：data/paper_seeds/{tenant_id}.yaml
- 示例（数组 YAML）：
```yaml
- title: 2025年语文高考真题（全国甲卷）
  subject: 语文
  exam_type: 高考
  year: 2025
  region: 全国
  tags: [高考, 真题, 全国]
  file_url: https://example.com/path/to/gaokao-2025-chinese-A.pdf
  total_score: 150
  duration: 150
- title: 2025年语文中考试题（北京）
  subject: 语文
  exam_type: 中考
  year: 2025
  region: 北京
  tags: [中考, 真题, 北京]
  file_url: https://example.com/path/to/zhongkao-2025-bj-chinese.pdf
  total_score: 120
  duration: 120
```

注意事项
- 直链需可直接下载 PDF；文件≥10KB 时系统才会自动触发解析。
- 清单优先级最高；抓取只作为补充。