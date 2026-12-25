# Currency Converter

命令行货币换算工具，用于将一种货币的金额按实时汇率或静态汇率表换算为另一种货币（例如 `100 USD -> EUR`）。金额与汇率全程使用 `Decimal` 计算，支持可插拔汇率源与外部 YAML 配置覆盖。

## 安装与使用

```bash
python -m venv .venv
.venv\Scripts\activate        # Windows
# source .venv/bin/activate   # macOS / Linux

pip install .
# 开发模式（含测试与 lint 依赖）：
# pip install -e ".[dev]"
```

安装后可直接运行 `currency-converter` 或 `python -m currency_converter`：

```bash
currency-converter --amount 100 --from USD --to EUR
currency-converter --list-currencies
currency-converter --config path/to/rates.yaml --amount 500 --from CNY --to JPY
```

开发检查：

```bash
ruff check src tests
pytest -q
```

## 配置说明

包内自带默认配置 `src/currency_converter/configs/default.yaml`，不传 `--config` 时自动加载。默认启用在线汇率接口 `https://open.er-api.com/v6/latest`（免 API Key）。

`rates.provider` 支持三种模式：

| 值 | 说明 |
|----|------|
| `api` | 默认。通过标准库 `urllib` 请求配置的 HTTPS JSON 接口（支持 `rates` / `conversion_rates` 字段） |
| `static` | 读取配置中的 `static_rates` 表离线计算交叉汇率 |
| `forex` | 可选，使用 `forex-python`（需额外安装 `pip install ".[forex]"`） |

如果需要使用带密钥的接口，可在 `rates.api.base_url` 中使用 `{api_key}`（以及可选的 `{base}`）占位符，并在 `.env` 或环境变量中设置 `EXCHANGE_RATE_API_KEY`（参见 `.env.example`）：

```yaml
rates:
  provider: api
  api:
    base_url: "https://v6.exchangerate-api.com/v6/{api_key}/latest"
    timeout_seconds: 10
```

## 目录结构

```text
currency-converter/
├── src/currency_converter/
│   ├── configs/default.yaml   # 内置默认配置
│   ├── cli.py                 # 命令行入口
│   ├── config.py              # YAML / 环境变量配置加载与校验
│   ├── converter.py           # 核心换算逻辑（Decimal）
│   ├── rates.py               # 汇率源（api / static / forex）
│   ├── models.py              # 请求与结果数据模型
│   └── exceptions.py          # 异常定义
└── tests/
```

## 相关仓库

本仓库为独立项目，与量化研究仓库并列维护，路线图见 [quant-research-notes](https://github.com/PureSaber/quant-research-notes)。

## License

MIT
