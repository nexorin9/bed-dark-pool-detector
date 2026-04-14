# 床位供需「暗池」实时发现与急诊流转优化系统

## 项目概述

本系统（bed-dark-pool-detector）实时采集各科室出院记录、床位状态、跨科转科数据，建立床位「实际可用性」模型，检测名义床位 vs 实际可用床位的差距（暗池），输出可视化看板帮助急诊和住院处快速匹配真正可住科室。

## 核心问题

医院床位管理中，名义床位数 ≠ 实际可用床位数：
- 已预约但未出院的床位
- 专科限制床位（如ICU专用）
- 感染隔离床位（需消杀后再用）
- 转科流程中床位（患者已转出但床位未释放）

这些「看不见的约束」形成床位「暗池」，导致急诊收治时科室答复「有床」却实际住不进去。

## 核心模块

### 数据适配层
- `BedStatusAdapter`：床位状态适配器，支持 CSV/数据库/API 多数据源
- `DischargeAdapter`：出院记录适配器
- `TransferAdapter`：转科记录适配器
- `DataLoader`：统一数据加载器，合并多源数据

### 引擎层
- `AvailabilityEngine`：床位可用性判断引擎，计算「实际可用床位」
- `DarkPoolDetector`：暗池检测算法，计算暗池深度和异常标记
- `Config`：配置管理，支持 .env 和 YAML 配置

### API 层
- `GET /health`：健康检查
- `GET /api/beds`：床位状态查询
- `GET /api/dark-pool`：暗池分析结果
- `GET /api/recommendations`：急诊流转建议
- `GET /api/dashboard`：Web 看板数据聚合接口

### CLI 层
- `analyze`：执行暗池分析
- `list-beds`：列出各科室床位状态
- `recommend`：获取急诊收治建议

### Web 看板
- 热力图：科室 × 时段 床位可用率
- 甘特图：急诊患者等待时长
- 暗池评分表格：各科室暗池深度和异常标记
- 30 秒自动刷新

## 技术栈

- Python 3.11+
- FastAPI + Uvicorn
- Typer (CLI)
- Rich (终端输出)
- SQLAlchemy (数据访问)
- Chart.js (可视化)
- Pytest (测试)

## 安装

```bash
cd bed-dark-pool-detector
pip install -r requirements.txt
cp .env.example .env  # 根据需要修改配置
```

## 使用

### CLI 模式

```bash
# 分析暗池
python cli.py analyze

# 列出床位状态
python cli.py list-beds

# 获取急诊收治建议
python cli.py recommend
```

### API 模式

```bash
python scripts/run_api.py
```

服务启动后访问 http://localhost:8000 查看 Web 看板。

### Web 看板

访问 http://localhost:8000/static/index.html 或通过 API 获取数据：

```bash
curl http://localhost:8000/api/dashboard
```

## 示例数据

`data/` 目录包含示例数据文件：
- `beds.csv`：床位状态
- `discharges.csv`：出院记录
- `transfers.csv`：转科记录

## 项目结构

```
bed-dark-pool-detector/
├── README.md
├── .gitignore
├── .env.example
├── config.yaml.example
├── requirements.txt
├── pytest.ini
├── cli.py
├── buymeacoffee.png
├── data/
│   ├── beds.csv
│   ├── discharges.csv
│   └── transfers.csv
├── logs/
├── scripts/
│   └── run_api.py
├── src/
│   ├── __init__.py
│   ├── models.py
│   ├── config.py
│   ├── logging_config.py
│   ├── exporter.py
│   ├── adapters/
│   │   ├── __init__.py
│   │   ├── base.py
│   │   ├── bed_status_adapter.py
│   │   ├── discharge_adapter.py
│   │   ├── transfer_adapter.py
│   │   ├── adapter_factory.py
│   │   └── data_loader.py
│   ├── engine/
│   │   ├── __init__.py
│   │   ├── availability_engine.py
│   │   └── dark_pool_detector.py
│   ├── api/
│   │   ├── __init__.py
│   │   ├── main.py
│   │   └── routes/
│   │       ├── __init__.py
│   │       ├── beds.py
│   │       ├── dark_pool.py
│   │       ├── recommendations.py
│   │       └── dashboard.py
│   ├── cli/
│   │   ├── __init__.py
│   │   └── main.py
│   └── web/
│       ├── __init__.py
│       ├── gantt.py
│       └── heatmap.py
├── static/
│   └── dashboard.js
├── templates/
│   └── index.html
└── tests/
    ├── __init__.py
    ├── test_adapters.py
    ├── test_engine.py
    ├── test_api.py
    └── test_cli.py
```

## 许可

MIT License

---

## 支持作者

如果您觉得这个项目对您有帮助，欢迎打赏支持！
Wechat:gdgdmp
![Buy Me a Coffee](buymeacoffee.png)

**Buy me a coffee (crypto)**

| 币种 | 地址 |
|------|------|
| BTC | `bc1qc0f5tv577z7yt59tw8sqaq3tey98xehy32frzd` |
| ETH / USDT | `0x3b7b6c47491e4778157f0756102f134d05070704` |
| SOL | `6Xuk373zc6x6XWcAAuqvbWW92zabJdCmN3CSwpsVM6sd` |
