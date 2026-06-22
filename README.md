# 医美价格稽核工具

面向总部审计、财务稽核和信息管理员的命令行工具，用于定期检查各门店上报价格是否与总部标准一致。

## 功能特性

- **项目别名识别**: 自动匹配"超皮秒全面部"与"皮秒全脸"等同项目异名
- **多维价格比对**: 原价、成交价、医生费、麻药费、耗材费全面核查
- **底价监控**: 自动标记低于总部底价的订单
- **频繁改价统计**: 识别某门店频繁变动价格的项目
- **灵活筛选**: 按咨询师、医生、日期范围筛选异常
- **三级严重度**: 严重、提醒、可忽略三级异常分级
- **人工备注**: 稽核人员可补充人工说明
- **双报告输出**: 店长整改明细 + 财务金额汇总
- **历史追溯**: 保留每次检查结果，支持月度复盘

## 快速开始

### 1. 导入总部标准价

```bash
python price_audit_tool.py import-standard data/samples/标准价.csv
```

### 2. 导入门店成交价

```bash
python price_audit_tool.py import-transaction 朝阳门店 data/samples/朝阳门店_流水.csv
```

### 3. 运行差异检查

```bash
python price_audit_tool.py audit 朝阳门店
```

### 4. 生成稽核报告

```bash
python price_audit_tool.py report 朝阳门店
```

### 5. 导出整改清单

```bash
python price_audit_tool.py rectify 朝阳门店
```

## 完整命令列表

| 命令 | 说明 |
|------|------|
| `import-standard <文件>` | 导入总部标准价格 |
| `import-transaction <门店> <文件>` | 导入门店成交记录 |
| `audit <门店>` | 运行价格差异检查 |
| `report <门店>` | 生成稽核报告 |
| `rectify <门店>` | 生成整改清单 |
| `list stores` | 列出所有门店 |
| `history` | 查看稽核历史 |
| `note <门店> <稽核ID> <异常ID> <备注>` | 添加人工备注 |
| `severity <门店> <稽核ID> <异常ID> <级别>` | 设置严重级别 |
| `filter <门店>` | 筛选异常记录 |
| `monthly` | 月度复盘 |

## 数据文件格式

### 标准价 CSV 格式

```csv
项目编码,项目名称,标准价,底价,医生费,麻药费,耗材费,分类,别名
PRJ001,超皮秒全面部,3800.00,3200.00,800.00,200.00,500.00,激光美容,皮秒全脸;超皮秒全脸
```

### 成交记录 CSV 格式

```csv
门店,订单号,日期,项目名称,原价,成交价,医生费,麻药费,耗材费,咨询师,医生,客户姓名,备注
朝阳门店,ZD202406001,2024-06-15,超皮秒全面部,3800.00,3200.00,800.00,200.00,500.00,张美丽,李医生,王女士,
```

## 目录结构

```
data/
├── standard/          # 标准价格数据
├── transactions/      # 门店成交数据
│   └── 朝阳门店/
├── audit_history/     # 稽核历史记录
│   └── 朝阳门店/
├── reports/           # 生成的报告
└── aliases.json       # 项目别名库
```

## 异常类型

- **低于底价**: 成交价低于总部规定的最低限价
- **原价不符**: 门店标价与标准原价不一致
- **医生费不符**: 医生费用与标准不一致
- **麻药费不符**: 麻药费用与标准不一致
- **耗材费不符**: 耗材费用与标准不一致
- **项目未匹配**: 无法识别的项目名称
- **名称差异提醒**: 名称存在差异但可能是同一项目

## 使用示例

```bash
# 按严重级别筛选
python price_audit_tool.py filter 朝阳门店 --severity 严重

# 按咨询师筛选
python price_audit_tool.py filter 朝阳门店 --consultant 张美丽

# 按日期范围筛选
python price_audit_tool.py filter 朝阳门店 --start-date 2024-06-01 --end-date 2024-06-30

# 生成财务汇总报告
python price_audit_tool.py report 朝阳门店 --financial

# 月度复盘
python price_audit_tool.py monthly --year 2024 --month 6
```
