# 🧠 AI Research Findings — Full Session Log

**Date:** July 22, 2026
**Session:** Deep-dive analysis of open-source AI tools, platforms, and frameworks
**Total Projects Reviewed:** 18 (+ infrastructure ecosystem)
**Focus:** AI Trading Lab architecture — local inference, agent orchestration, multi-asset execution, RAG/knowledge, backtesting

---

## Table of Contents

### Original 7 Projects (Expanded)
1. [omp (oh-my-pi)](#1-omp-oh-my-pi)
2. [Open-Generative-AI](#2-open-generative-ai)
3. [MoneyPrinterTurbo](#3-moneyprinterturbo)
4. [OpenHuman](#4-openhuman)
5. [Ponytail](#5-ponytail)
6. [jcode](#6-jcode)
7. [ollama](#7-ollama)

### New: Trading-Specific AI Tools
8. [TradingAgents](#8-tradingagents)
9. [Hummingbot](#9-hummingbot)
10. [Freqtrade](#10-freqtrade)
11. [Lumibot](#11-lumibot)
12. [QTradeX](#12-qtradex)
13. [FinAI-Agent-RAG-Spark](#13-finai-agent-rag-spark-pipeline)
14. [FinMCP](#14-finmcp)
15. [Financial Modeling Prep MCP](#15-financial-modeling-prep-mcp-server)

### New: Infrastructure & Data Ecosystem
16. [MCP Ecosystem](#16-mcp-ecosystem)
17. [Vector Databases](#17-vector-databases)
18. [Financial Data APIs](#18-financial-data-apis)
19. [Local LLM Trading Stack](#19-local-llm-trading-stack)

### Architecture
20. [AI Trading Lab — Recommended Architecture](#20-ai-trading-lab--recommended-architecture)

---

## 1. omp (oh-my-pi)

- **Repository:** https://github.com/can1357/oh-my-pi
- **Language:** Go
- **License:** MIT

### What It Is
An AI coding agent designed for the terminal with deep IDE integration. Supports LSP and DAP protocols, subagents, and 40+ LLM providers. Focused on bringing AI-assisted coding directly into the command line.

### Architecture (Deep Dive)
- **Terminal-based AI agent** with full IDE integration via LSP/DAP
- **Subagent orchestration** for parallel task execution — spawns child agents for independent work
- **Provider abstraction** — 40+ LLM providers behind a unified interface (OpenAI, Anthropic, Ollama, LM Studio, OpenRouter, custom)
- **Session persistence** — maintains context and conversation history across restarts
- **MCP support** — Model Context Protocol for tool integration (filesystem, git, web, etc.)

### Key Features for Trading Lab
- Provider flexibility — switch between cloud (Claude, GPT-4) and local (Ollama) models without code changes
- Subagent spawning — can parallelize analysis across multiple instruments/strategies
- LSP/DAP integration — useful for debugging trading code and strategy scripts
- Terminal-native — headless operation possible, ideal for server-side trading infrastructure

### Assessment for AI Trading Lab
| Requirement | Rating |
|-------------|--------|
| Headless operation | ✅ Full |
| Multi-provider LLM | ✅ 40+ providers |
| Subagent orchestration | ✅ Built-in |
| Session persistence | ✅ Yes |
| Custom tools | ⚠️ Via MCP |
| **Best fit** | **Dev environment, strategy coding, debugging LLM prompts** |

---

## 2. Open-Generative-AI

- **Repository:** https://github.com/Anil-matcha/Open-Generative-AI
- **Language:** TypeScript / Python
- **License:** MIT

### What It Is
A self-hostable generative media studio providing 200+ AI models through the MuAPI.ai gateway. 15 creative studios for image, video, audio, text, code generation. Electron desktop app with local inference.

### Trading Lab Relevance
Low direct relevance to trading. Possible use cases:
- **Report generation** — generate visual trading performance reports with charts
- **Strategy documentation** — auto-generate markdown/PDF strategy documentation
- **NLP for news analysis** — text studio could summarize financial news

### Assessment
| Requirement | Rating |
|-------------|--------|
| Trading relevance | ❌ Low (creative media) |
| Local inference | ✅ sd.cpp, Wan2GP |
| API gateway pattern | ✅ 200+ models |
| **Best fit** | **Reporting, documentation, visualization** |

---

## 3. MoneyPrinterTurbo

- **Repository:** https://github.com/harry0703/MoneyPrinterTurbo
- **Language:** Python
- **License:** MIT
- **Stars:** ~19k

### What It Is
Automated short-form video pipeline: topic → LLM script → stock footage → TTS → subtitles → MP4 export.

### Pipeline (Deep Dive)
```
Topic/Keyword → LLM Script Generation 
  → Stock Footage Search (Pexels/Pixabay/Pixabay Video)
    → TTS Voiceover (11 providers: ElevenLabs, Azure, Edge, Google, OpenAI, etc.)
      → Subtitle/Watermark Overlay → Video Composition → MP4 Export
```

### Key Features
- 20+ LLM providers for script generation
- 7 TTS providers for voiceovers
- 3 stock footage APIs
- Auto-subtitle generation and watermark overlay
- Batch processing support
- Configurable aspect ratios (9:16, 16:9, 1:1)

### Trading Lab Relevance
- **Strategy education videos** — auto-generate explainer videos for trading strategies
- **Performance recap videos** — weekly/monthly P&L recaps as video content
- **Trading journal video** — narrated trade recaps with chart screenshots

---

## 4. OpenHuman

Two distinct projects share this name:

### 4A. OpenHuman-AI (Digital Human Avatars)
- **Status:** Stalled / Inactive
- **Relevance:** None for trading lab

### 4B. tinyhumansai/openhuman (Local-First AI Assistant)
- **Repository:** https://github.com/tinyhumansai/openhuman
- **Language:** Rust + Tauri (desktop), TypeScript (web)
- **License:** GPL-3.0
- **Stars:** ~34,700

### What It Is
A local-first AI assistant platform with a memory tree, agent orchestration, and 118+ integrations. Built with Rust/Tauri for performance and privacy.

### Architecture (Deep Dive)
- **Desktop app** built with Tauri (Rust backend + web frontend)
- **Memory tree** — persistent hierarchical context across sessions (graph-based, not flat key-value)
- **Agent orchestration engine** — manages multi-agent workflows with dependency resolution
- **118+ integrations** — categorized into tools, APIs, services (browser, filesystem, git, coding, etc.)
- **Privacy-first** — all computation local, no cloud dependency
- **Cross-platform** — Windows, macOS, Linux

### Key Features for Trading Lab
| Feature | Application |
|---------|------------|
| Memory tree | Store and recall trading context, strategy performance history, market conditions |
| Agent orchestration | Coordinate strategy agents, risk agents, execution agents |
| 118+ integrations | Connect to brokers, data providers, analysis tools |
| Local-first | Zero latency, no API costs for inference |
| Desktop app | Full UI for monitoring and manual intervention |

### Assessment
| Requirement | Rating |
|-------------|--------|
| Multi-agent orchestration | ✅ Dedicated engine |
| Persistent memory | ✅ Graph-based tree |
| Local inference | ✅ Full |
| Extensibility | ✅ 118+ integrations + custom |
| **Best fit** | **Personal AI trading assistant, strategy coordinator, portfolio manager interface** |

---

## 5. Ponytail

- **Repository:** https://github.com/DietrichGebert/ponytail
- **Type:** Skill pack / Prompt engineering framework
- **License:** MIT

### What It Is
A portable skill pack for AI coding agents that enforces a "lazy senior dev" personality using a 7-rung competency ladder. Reduces token usage and cost while maintaining code quality.

### The 7-Rung Competency Ladder
1. Minimal prompt scaffolding — no boilerplate, get straight to work
2. Context-aware code generation — understand project structure before writing
3. Self-review and correction — check own output before presenting
4. Proactive dependency management — anticipate what's needed
5. Code quality enforcement — style, testing, documentation
6. Architectural awareness — understand system-level impact of changes
7. Full autonomy with human oversight — execute complex workflows independently

### Benchmarks
- **Code reduction:** ~54% less verbose code
- **Cost reduction:** ~20% fewer tokens per task
- **Speed improvement:** ~27% faster task completion

### Trading Lab Relevance
- **Strategy coding efficiency** — apply Ponytail skills to reduce token cost when using LLMs to generate trading strategies
- **Agent prompting optimization** — use the ladder structure for trading agents (level 3 = self-review signal quality, level 6 = understand portfolio impact)
- **Cost management** — ~20% token savings on every LLM call in the trading pipeline

### Custom Trading Skills (Recommended)
Create Ponytail-compatible skill packs for:
- `trading-strategist` — strategy generation, backtesting, optimization
- `risk-manager` — VaR calculation, position sizing, drawdown analysis
- `market-analyst` — technical analysis, regime detection, sentiment analysis
- `execution-engineer` — order routing, slippage management, trade reconciliation

---

## 6. jcode

Four distinct projects share this name:

### 6A. 1jehuang/jcode (Primary)
- **Repository:** https://github.com/1jehuang/jcode
- **Language:** Rust
- **License:** MIT
- **Stars:** ~8,300

### What It Is
A high-performance agent harness for AI coding agents. 14ms cold startup, multi-session management, swarm orchestration, persistent memory graph.

### Architecture (Deep Dive)

```
┌────────────────────────────────────────────────────────────┐
│                        jcode SERVER                          │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐      │
│  │ Session "fox"│  │ Session "owl"│  │ Session "bear"│     │
│  │ TradingCoord │  │ RiskManager  │  │ Backtester   │      │
│  └──────┬───────┘  └──────┬───────┘  └──────┬───────┘      │
│         │                 │                 │              │
│         └─────────────────┼─────────────────┘              │
│                           ▼                                 │
│  ┌────────────────────────────────────┐                    │
│  │       MEMORY GRAPH (petgraph)      │                    │
│  │  ┌──────┐ ┌──────┐ ┌───────────┐  │                    │
│  │  │Memory│ │Tags  │ │Clusters   │  │                    │
│  │  └──────┘ └──────┘ └───────────┘  │                    │
│  └────────────────────────────────────┘                    │
└────────────────────────────────────────────────────────────┘
```

### Session Management
```
jcode serve --server-name trading-lab    # Start persistent server
jcode --resume coordinator                # Main strategy coordinator
jcode --resume risk-mgr                   # Risk management agent
jcode --resume execution                  # Execution agent
```

### Swarm Orchestration (Deep Mode)
- **DAG-based task execution** — plan as directed acyclic graph
- **Parallel worker spawning** — up to 1000 concurrent workers
- **Optimistic conflict resolution** — agents DM each other to resolve conflicts
- **Typed artifacts** — findings, evidence (file:line), validation, open_questions, confidence levels
- **Low confidence auto-routes** to follow-up nodes

### Memory System (Two-Layer)
| Layer | Speed | Scope | Mechanism |
|-------|-------|-------|-----------|
| Sidecar (per-turn) | ~0ms overhead | Current session | Duplicate detection, contradiction supersede |
| Ambient Garden (background) | Async | Cross-session | HDBSCAN clustering, fact verification, pruning |

### Testing Lab Performance
| Metric | Value | Implication |
|--------|-------|------------|
| Cold startup | 14ms | Agent ready instantly after restart |
| RAM (1 session) | 27.8 MB | Runs on any server hardware |
| RAM (10 sessions) | 117 MB | 10 concurrent trading agents |
| Extra RAM/session | ~9.9 MB | Scales linearly with agents |

### Assessment for Trading Lab
| Requirement | Rating | Notes |
|-------------|--------|-------|
| Fast agent startup | ✅ 14ms | Server stays warm, sessions reconnect |
| Persistent sessions | ✅ Native | Survive crashes, reloads, reboots |
| Multi-agent coordination | ✅ Swarm (DAG) | Deep mode for complex strategy workflows |
| Cross-session memory | ✅ Graph + Cascade | Trading patterns remembered across sessions |
| Custom tools | ✅ Dynamic registry | Register any MCP server at runtime |
| Headless/automation | ✅ `jcode run` | Scriptable, non-interactive mode |
| Resource efficiency | ✅ ~10MB/session | Share embeddings/MCP pool across sessions |
| **Best fit** | **Agent harness for the entire trading lab — coordinator, risk, execution, research agents** |

### 6B-6D Other jcode Variants
| Variant | Language | Use Case |
|---------|----------|----------|
| cnjack/jcode | Go | Alternative agent harness |
| codewithjoe-tech/jcode | Python | MCP server for code intelligence |
| Jcode-Official | — | Educational block-coding platform |

---

## 7. ollama

- **Repository:** https://github.com/ollama/ollama
- **Language:** Go
- **License:** MIT
- **Stars:** ~176,504
- **Forks:** ~17,033
- **Website:** https://ollama.com
- **Docker:** ollama/ollama on Docker Hub

### What It Is
The dominant open-source platform for running, managing, and serving LLMs locally. Built in Go with a REST API, CLI, Python/JS client libraries.

### Architecture (Deep Dive)

```
┌─────────────────────────────────────────────────────┐
│                   Ollama CLI                          │
│  run, pull, push, create, serve, list, rm, cp        │
└─────────────────────┬───────────────────────────────┘
                      │
┌─────────────────────▼───────────────────────────────┐
│               REST API (port 11434)                   │
│  /api/generate    /api/chat    /api/embeddings       │
│  /api/pull        /api/push    /api/create           │
│  /api/copy        /api/list    /api/show             │
│  /v1/chat/completions  /v1/embeddings (OpenAI compat)│
└─────────────────────┬───────────────────────────────┘
                      │
┌─────────────────────▼───────────────────────────────┐
│              llama.cpp Runtime Engine                 │
│  GGUF model format   Metal/CUDA/ROCm/Vulkan/CPU      │
│  Flash attention     K-quants (q2-q8)  IQ-quants     │
│  KV cache            Prompt caching  Batching        │
└─────────────────────┬───────────────────────────────┘
                      │
┌─────────────────────▼───────────────────────────────┐
│           Storage (~/.ollama/models/)                 │
│  blobs/  manifests/  layers/                          │
│  Model index: ~/.ollama/models/manifests/             │
└─────────────────────────────────────────────────────┘
```

### API Endpoints for Trading Lab
| Endpoint | Function | Trading Use |
|----------|----------|-------------|
| `/api/generate` | Text completion | Strategy code generation |
| `/api/chat` | Multi-turn conversation | Agent reasoning, debate |
| `/api/embeddings` | Vector embeddings | RAG document search |
| `/v1/chat/completions` | OpenAI-compatible chat | Drop-in for any OpenAI library |
| `/v1/embeddings` | OpenAI-compatible embedding | RAG with existing tooling |

### Trading-Optimal Models
| Model | Size | Quant | RAM | Best For |
|-------|------|-------|-----|----------|
| Llama 3.1 8B | 8B | Q4_K_M | ~6 GB | Strategy analysis, agent reasoning |
| Qwen 2.5 7B | 7B | Q4_K_M | ~5 GB | Code generation, strategy coding |
| DeepSeek R1 7B | 7B | Q4_K_M | ~5 GB | Reasoning, debate, risk analysis |
| Mistral 7B | 7B | Q4_K_M | ~5 GB | Fast inference, chat |
| nomic-embed-text | — | — | ~2 GB | Embeddings for RAG |
| mxbai-embed-large | — | — | ~2 GB | High-quality embeddings |
| Llama 3.2 Vision 11B | 11B | Q4_K_M | ~8 GB | Chart pattern recognition |

### OpenAI-Compatible Client Libraries
```python
from openai import OpenAI

client = OpenAI(base_url="http://localhost:11434/v1", api_key="ollama")
# Use same code for local or cloud models — just change base_url
```

### Hardware Sizing for Trading Lab
| Use Case | Model | Hardware |
|----------|-------|----------|
| Strategy agent | 7-8B q4 | 8-12 GB RAM or 6-8 GB VRAM |
| Embedding server | nomic-embed-text | 4 GB RAM |
| Multi-model server | 3x 7B models concurrently | 24 GB RAM or 12 GB VRAM |
| RAG pipeline | Embedding + 7B chat | 16 GB RAM total |

### Custom Modelfile for Trading
```dockerfile
FROM qwen2.5-coder:7b
SYSTEM """You are a quantitative trading strategist. Analyze market data,
identify patterns, calculate risk metrics, and generate executable strategies.
Always include stop-loss and position sizing with every signal."""
PARAMETER temperature 0.3
PARAMETER top_p 0.9
PARAMETER num_ctx 32768
```

### Assessment for Trading Lab
| Requirement | Rating | Notes |
|-------------|--------|-------|
| Local inference | ✅ Core feature | Fully offline, private |
| OpenAI API compat | ✅ Drop-in | Use any OpenAI client library |
| Embeddings for RAG | ✅ `/api/embeddings` | Essential for knowledge base |
| Custom models | ✅ Modelfile | Custom system prompts for trading agents |
| Multi-model serving | ✅ Run multiple models | Strategy + risk + embeddings simultaneously |
| **Best fit** | **Local LLM backbone — all agents connect to Ollama for inference and embeddings** |

---

## 8. TradingAgents

- **Repository:** https://github.com/TauricResearch/TradingAgents
- **Language:** Python (LangGraph)
- **License:** MIT
- **Stars:** ~44,000
- **Paper:** arxiv 2412.20138 (UCLA/MIT, ICML 2025)

### What It Is
A multi-agent LLM financial trading framework that simulates a professional trading firm with 9 specialized AI agents. Built with LangGraph state machine. Zero GPU required (pure LLM API calls).

### Architecture — 9 Specialized Roles

```
┌─────────────────────────────────────────────────────────────┐
│                     TRADING FIRM                              │
├─────────────────────────────────────────────────────────────┤
│  ANALYST TEAM (Parallel Data Collection)                     │
│  ┌──────────┐ ┌──────────────┐ ┌──────────┐ ┌───────────┐  │
│  │Fundament │ │ Sentiment    │ │ News     │ │Technical  │  │
│  │Analyst   │ │ Analyst      │ │ Analyst  │ │Analyst    │  │
│  └────┬─────┘ └──────┬───────┘ └────┬─────┘ └─────┬─────┘  │
│       └──────────────┼──────────────┼──────────────┘         │
│                       ▼              ▼                       │
│  RESEARCH TEAM (Collaborative Debate)                        │
│  ┌──────────────┐ ┌──────────────┐ ┌────────────────┐       │
│  │ Bull         │ │ Bear         │ │ Research       │       │
│  │ Researcher   │ │ Researcher   │ │ Manager        │       │
│  └──────┬───────┘ └──────┬───────┘ └───────┬────────┘       │
│         └────────────────┼─────────────────┘                │
│                          ▼                                   │
│  EXECUTION TEAM (Decision & Risk)                            │
│  ┌──────────┐ ┌──────────────┐ ┌──────────────────┐         │
│  │ Trader   │ │ Risk Manager │ │ Portfolio        │         │
│  │ Agent    │ │              │ │ Manager          │         │
│  └──────────┘ └──────────────┘ └──────────────────┘         │
└─────────────────────────────────────────────────────────────┘
```

### Data Sources
- **Yahoo Finance** — global equities, ETFs, crypto, forex
- **News feeds** — real-time news ingestion
- **Social media** — sentiment signals
- **SEC filings** — fundamentals, 10-K, 10-Q
- **Technical indicators** — MACD, RSI, Bollinger, moving averages

### LangGraph State Machine
```python
# Conceptual flow
graph = StateGraph(TradingState)
graph.add_node("fundamentals_analyst", analyze_fundamentals)
graph.add_node("sentiment_analyst", analyze_sentiment)
graph.add_node("news_analyst", analyze_news)
graph.add_node("technical_analyst", analyze_technical)
graph.add_node("bull_researcher", build_bull_case)
graph.add_node("bear_researcher", build_bear_case)
graph.add_node("research_manager", synthesize_research)
graph.add_node("trader", make_trade_decision)
graph.add_node("risk_manager", evaluate_risk)
graph.add_node("portfolio_manager", approve_trade)
# Edges define the structured debate flow
graph.set_entry_point("fundamentals_analyst")
```

### Key Innovations for Trading Lab
1. **Debate-driven decision making** — Bull and Bear agents cross-examine evidence before trade
2. **Multi-layer risk** — Risk Manager + Portfolio Manager both gate every trade
3. **Explainable decisions** — full reasoning trace for every signal
4. **Model-agnostic** — works with OpenAI, DeepSeek, Claude, Ollama, any API provider
5. **Global coverage** — US, HK, JP, UK, IN, CN equities + crypto

### Assessment for Trading Lab
| Requirement | Rating | Notes |
|-------------|--------|-------|
| Multi-agent debate | ✅ Core feature | Bull/Bear cross-examination |
| Risk management | ✅ Dual-layer | Risk Manager + Portfolio Manager |
| Explainability | ✅ Full traces | Every decision logged |
| Model flexibility | ✅ Any LLM | Swap models without code changes |
| Backtesting | ✅ Simulated exchange | Historical execution |
| **Best fit** | **Primary trading decision framework — runs the strategy generation and debate pipeline** |

---

## 9. Hummingbot

- **Repository:** https://github.com/hummingbot/hummingbot
- **Language:** Python
- **License:** Apache 2.0
- **Stars:** ~8,500
- **Volume:** $36B+ reported trade volume

### What It Is
The leading open-source framework for crypto market making and algorithmic trading. 300+ exchange connectors (CEX + DEX), strategy framework, MCP integration for AI agents.

### Architecture

```
┌──────────────────────────────────────────────────────────────┐
│  User Interfaces                                              │
│  ┌──────────┐  ┌──────────────────────┐  ┌───────────────┐   │
│  │ Condor   │  │ MCP (AI Agent)       │  │ Telegram/Disc │   │
│  │ (Telegram)│  │ Integration          │  │ ord           │   │
│  └────┬─────┘  └──────────┬───────────┘  └───────┬───────┘   │
│       └───────────────────┼───────────────────────┘           │
│                           ▼                                    │
│  ┌──────────────────────────────────────────────────┐         │
│  │           Hummingbot API Server                   │         │
│  │  REST + WebSocket for bot management              │         │
│  └──────────────────────┬─────────────────────────┘         │
│                         ▼                                    │
│  ┌──────────────────────────────────────────────────┐         │
│  │           Hummingbot Client (Core)                │         │
│  │  ┌────────────┐  ┌────────────┐  ┌────────────┐  │         │
│  │  │Strategies  │  │Connectors  │  │Data Feed   │  │         │
│  │  │(V2 Scripts │  │(300+ CEX/  │  │(Real-time   │  │         │
│  │  │+ Ctrlers) │  │DEX)       │  │OHLCV)      │  │         │
│  │  └────────────┘  └────────────┘  └────────────┘  │         │
│  └──────────────────────┬─────────────────────────┘         │
│                         ▼                                    │
│  ┌──────────────────────────────────────────────────┐         │
│  │           Gateway (DEX Middleware)                │         │
│  │  Blockchain RPC → DEX order routing              │         │
│  └──────────────────────────────────────────────────┘         │
└──────────────────────────────────────────────────────────────┘
```

### Strategy Framework (V2)
- **Scripts** — simple Python files, define `on_tick()` actions
- **Controllers** — modular sub-strategies with Executors, enable backtesting
- **Legacy V1** — older rigid templates (AMM, CLOB, market making, arbitrage)

### Exchange Connectors (Partial)
| Type | Examples |
|------|----------|
| CEX | Binance, Coinbase, Kraken, OKX, Bybit, KuCoin, Gate |
| DEX | Uniswap v2/v3, PancakeSwap, SushiSwap, QuickSwap |
| Perpetuals | Hyperliquid, dYdX, GMX |

### Key Features for Trading Lab
| Feature | Trading Use |
|---------|------------|
| 300+ connectors | Trade any exchange without custom integration |
| Market making strategies | Liquidity provision, arbitrage |
| MCP integration | AI agents can control Hummingbot directly |
| Condor (Telegram) | Mobile monitoring and control |
| Backtesting | Strategy V2 supports historical simulation |
| Gateway | DEX access for on-chain trading |

### Assessment
| Requirement | Rating |
|-------------|--------|
| Exchange connectivity | ✅ 300+ CEX/DEX connectors |
| Strategy framework | ✅ V2 Scripts + Controllers |
| AI agent integration | ✅ MCP protocol |
| Backtesting | ⚠️ Limited (V2 only) |
| **Best fit** | **Execution layer — connects to exchanges, executes trades, manages orders** |

---

## 10. Freqtrade

- **Repository:** https://github.com/freqtrade/freqtrade
- **Language:** Python
- **License:** GPL-3.0
- **Stars:** ~36,000
- **Website:** https://www.freqtrade.io

### What It Is
The most popular open-source crypto trading bot in Python. CCXT-based exchange connectivity, backtesting, hyperparameter optimization, and FreqAI module for ML/AI strategies.

### Architecture

```
┌────────────────────────────────────────────────────────────┐
│                     Freqtrade Core                           │
├────────────────────────────────────────────────────────────┤
│  ┌──────────────────────────────────────────┐              │
│  │          Data Layer                       │              │
│  │  CCXT OHLCV   Candle Cache   Pairlist    │              │
│  │  (100+ exchanges)                        │              │
│  └──────────────────┬───────────────────────┘              │
│                     ▼                                       │
│  ┌──────────────────────────────────────────┐              │
│  │          Strategy Engine                  │              │
│  │  populate_indicators()  populate_entry() │              │
│  │  populate_exit()  custom_stoploss()      │              │
│  └──────────────────┬───────────────────────┘              │
│                     ▼                                       │
│  ┌───────────────┬──────────────────┬───────────────────┐  │
│  │   FreqAI      │   Hyperopt       │   Backtesting     │  │
│  │ ML/AI models  │   Parameter opt  │   Historical sim  │  │
│  │ PyTorch/LGBM  │   Genetic algo   │   Realistic fees  │  │
│  └───────────────┴──────────────────┴───────────────────┘  │
│                     │                                       │
│  ┌──────────────────▼──────────────────────────────────────┐│
│  │          Interfaces                                      ││
│  │  Telegram  WebUI  REST API  Webhook                     ││
│  └─────────────────────────────────────────────────────────┘│
└────────────────────────────────────────────────────────────┘
```

### FreqAI — ML Strategy Module
- **PyTorch models** — neural networks for price prediction
- **LightGBM/XGBoost** — gradient boosting for classification
- **Reinforcement learning** (freqai-rl) — PPO, A2C via Stable Baselines3
- **Feature engineering** — automatic technical indicator pipeline
- **Label creation** — customizable target (future return, direction, volatility)

```python
# FreqAI strategy example
class MLStrategy(IStrategy):
    freqai = {
        "enabled": True,
        "model_save_type": "pytorch",  # or "lightgbm", "xgboost"
        "features": ["%rsi", "%adx", "%bb_width", "%ema_50", "%ema_200"],
        "label_periods": 24,  # predict next 24 bars
    }

    def populate_indicators(self, dataframe, metadata):
        dataframe["%rsi"] = ta.RSI(dataframe, timeperiod=14)
        dataframe["%adx"] = ta.ADX(dataframe)
        # FreqAI auto-trains the model and generates predictions
        dataframe = self.freqai.start(dataframe, metadata)
        return dataframe
```

### Key Features for Trading Lab
| Feature | Details |
|---------|---------|
| Backtesting | Event-driven, realistic slippage/fees, walk-forward analysis |
| Hyperopt | Genetic algorithm for parameter optimization (multi-objective) |
| FreqAI | ML/AI model integration (PyTorch, LightGBM, RL) |
| CCXT | 100+ exchange support |
| Risk management | Trailing stop, stop-loss, position sizing, max drawdown |
| DB persistence | SQLite/PostgreSQL for trade history and performance |

### Assessment
| Requirement | Rating | Notes |
|-------------|--------|-------|
| Backtesting | ✅ Best-in-class | Event-driven, realistic fees, walk-forward |
| ML integration | ✅ FreqAI + freqai-rl | PyTorch, LightGBM, RL |
| Production readiness | ✅ Battle-tested | 36k stars, active community |
| Exchange coverage | ✅ 100+ via CCXT | Crypto only |
| Parameter optimization | ✅ Hyperopt | Genetic algorithm |
| **Best fit** | **Crypto trading bot + backtesting + ML strategy development** |

---

## 11. Lumibot

- **Repository:** https://github.com/Lumiwealth/lumibot
- **Language:** Python
- **License:** MIT
- **Website:** https://lumibot.lumiwealth.com

### What It Is
A unique AI-agent-in-the-loop backtesting and live trading framework. The AI agent runs inside the backtest, reasoning over bar-by-bar data, calling tools, and submitting orders — then the same strategy code runs live. Supports MCP servers, @agent_tool decorators, and replay caching.

### Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                    Lumibot Agent Framewor                        │
├─────────────────────────────────────────────────────────────────┤
│  on_trading_iteration() — called every bar during backtest      │
│  ┌───────────────────────────────────────────────┐              │
│  │  1. Receive point-in-time market state         │              │
│  │  2. AI agent reasons over data                 │              │
│  │  3. Agent calls tools (@agent_tool or MCP)     │              │
│  │  4. Agent decides: BUY/SELL/HOLD               │              │
│  │  5. Submit orders via self.create_order()      │              │
│  │  6. Backtest records trade with realistic fill │              │
│  └───────────────────────────────────────────────┘              │
│                              │                                    │
│  ┌──────────────────────────▼────────────────────────────────┐  │
│  │  Replay Cache — deterministic warm reruns                  │  │
│  │  Same LLM inputs → same outputs → fast iteration           │  │
│  └───────────────────────────────────────────────────────────┘  │
│                              │                                    │
│  ┌──────────────────────────▼────────────────────────────────┐  │
│  │  MCP Integration — 20,000+ servers                        │  │
│  │  @agent_tool — wrap any REST API as a callable tool       │  │
│  │  DuckDB — time-series queries                             │  │
│  └───────────────────────────────────────────────────────────┘  │
└─────────────────────────────────────────────────────────────────┘
```

### Why This Is Different
- **LLM in the loop on every bar** — AI agent makes decisions inside the backtest simulation
- **Point-in-time data** — no lookahead bias (agent sees only data available at that bar)
- **Same code path** for backtest and live — no translation errors
- **@agent_tool** wraps any REST API as a callable LLM tool
- **Replay cache** makes warm reruns deterministic and fast

### Example Strategy
```python
class AITradingStrategy(Strategy):
    parameters = {
        "symbol": "SPY",
        "agent_model": "ollama/llama3.1",
    }

    def initialize(self):
        self.symbol = self.parameters["symbol"]
        self.sleeptime = "1D"  # Daily bars

    def on_trading_iteration(self):
        # Get current market state (point-in-time)
        bars = self.get_last_n_bars(self.symbol, 60)
        position = self.get_position(self.symbol)

        # AI agent analyzes and decides
        signal = self.ask_agent(
            model=self.parameters["agent_model"],
            prompt=f"Analyze {self.symbol}: {len(bars)} bars, pos={position}",
            tools=[self.get_positions, self.get_indicators, self.get_risk_metrics],
        )

        if signal["action"] == "BUY":
            qty = self.calculate_position_size(signal["confidence"])
            order = self.create_order(self.symbol, qty, "buy")
            self.submit_order(order)
```

### Assessment for Trading Lab
| Requirement | Rating | Notes |
|-------------|--------|-------|
| LLM-in-the-loop backtesting | ✅ Core feature | Unique in the ecosystem |
| MCP integration | ✅ 20,000+ servers | Connect to any data source |
| Replay cache | ✅ Fast iteration | Deterministic reruns |
| Same code for live | ✅ Yes | Backtest → live without translation |
| Broker support | ✅ Alpaca, IB, Tradier, etc. | US equities focus |
| **Best fit** | **AI strategy testing and prototyping — validate AI decisions before live deployment** |

---

## 12. QTradeX

- **Repository:** https://github.com/squidKid-deluxe/QTradeX-Algo-Trading-SDK
- **Language:** Python
- **License:** MIT

### What It Is
A lightning-fast backtesting and optimization framework for algorithmic trading. 200+ backtests/second, CCXT integration for 100+ exchanges, genetic optimization (QPSO, LSGA), disk-cached market data.

### Key Features
| Feature | Detail |
|---------|--------|
| Vectorized backtesting | 200+ backtests/sec on a Raspberry Pi |
| CCXT integration | 100+ CEX/DEX exchanges |
| Genetic optimization | QPSO, LSGA for multi-objective parameter tuning |
| Tulip indicators | Wrapped Tulip library for blazing performance |
| Custom bot classes | Extend BaseBot class |
| Disk-cached data | Cached OHLCV for ultra-fast reruns |
| Modular architecture | Swap components independently |

### Optimization Flow
```
Strategy → Parameter Space → Genetic Optimizer (QPSO/LSGA)
  → 200+ backtests/sec → Performance Metrics (ROI, Sortino, Win Rate)
    → Best Parameter Set → Live Trading
```

### Assessment
| Requirement | Rating | Notes |
|-------------|--------|-------|
| Backtesting speed | ✅ 200+/sec | Fastest in this list |
| Optimization | ✅ Genetic algorithms | Multi-objective |
| Exchange coverage | ✅ 100+ CCXT | Crypto + CeFi/DeFi |
| **Best fit** | **Rapid strategy iteration and parameter optimization** |

---

## 13. FinAI-Agent-RAG-Spark-Pipeline

- **Repository:** https://github.com/Dellagi/FinAI-Agent-RAG-Spark-Pipeline
- **Language:** Python
- **License:** MIT

### What It Is
An end-to-end trading system combining local LLM (Ollama), distributed computing (Apache Spark), vector-based episodic memory (ChromaDB), and hybrid RAG (BM25 + dense embeddings).

### Architecture

```
┌─────────────────┐    ┌──────────────────┐    ┌────────────────┐
│  Market Data    │───▶│  Spark Streaming │───▶│  Technical     │
│  Stream (Alpaca)│    │  Processing      │    │  Analysis      │
└─────────────────┘    └──────────────────┘    └────────────────┘
                                                       │
┌─────────────────┐    ┌──────────────────┐            ▼
│  Research       │───▶│  Local LLM       │    ┌────────────────┐
│  Aggregation    │    │  & RAG System    │◀───│  Trading Agent │
└─────────────────┘    └──────────────────┘    └────────────────┘
                              ▲                        │
┌─────────────────┐    ┌──────┴───────────┐            ▼
│  ChromaDB       │◀──▶│  Memory System   │    ┌────────────────┐
│  Vector Store   │    │  & BM25 Index    │◀───│  Decision      │
└─────────────────┘    └──────────────────┘    │  Engine        │
                                               └────────────────┘
```

### RAG System (Hybrid)
- **Dense retrieval** — ChromaDB with embedding similarity search
- **Sparse retrieval** — BM25 keyword search
- **Cross-encoder reranking** — MiniLM model for relevance refinement
- **Time-window filtering** — market context-aware document retrieval

### Memory System
- **Episodic memory** — stores trading experiences in ChromaDB
- **Importance scoring** — weights memories by significance
- **Automatic consolidation** — merges related memories
- **Context-aware retrieval** — retrieves relevant past trades

### Assessment
| Requirement | Rating | Notes |
|-------------|--------|-------|
| Local LLM | ✅ Ollama integration | Fully local |
| RAG pipeline | ✅ Hybrid (dense + sparse) | Best of both approaches |
| Streaming data | ✅ Kafka + Spark | Real-time processing |
| Episodic memory | ✅ Importance-scored vectors | Learn from past trades |
| **Best fit** | **Reference architecture for local LLM + RAG + stream processing trading system** |

---

## 14. FinMCP

- **Repository:** https://github.com/Finance-LLMs/FinMCP
- **Language:** Python / TypeScript
- **License:** MIT

### What It Is
A unified Model Context Protocol (MCP) ecosystem for financial AI applications. Provides deep research, trading integrations, and specialized AI model training pipelines.

### Sub-Projects
| Component | Description |
|-----------|-------------|
| Deep-Research | AI-powered iterative research with web scraping and synthesis |
| Digital-Persona | Financial AI assistant personality |
| Yahoo-Finance MCP | Real-time global market data via MCP |
| Indian-Markets MCP | NSE/BSE market data integration |
| Upstox-MCP-Server | Direct brokerage connectivity (Indian markets) |

### Ecosystem Architecture
```
FinMCP Ecosystem
├── Core MCP Framework (mcp.json config)
├── Research & Analysis
│   ├── Deep Research Engine (web scraping + synthesis)
│   └── Digital Persona AI
├── Market Data Sources
│   ├── Yahoo Finance (global)
│   └── Indian Markets (NSE/BSE)
├── Trading Integration
│   └── Upstox Trading Platform
└── AI Models
    ├── LLMs via NVIDIA/OpenAI
    └── Fine-tuned Financial Models
```

### Assessment
| Requirement | Rating |
|-------------|--------|
| MCP implementation | ✅ Reference architecture |
| Financial data | ✅ Yahoo Finance + Indian markets |
| Broker integration | ✅ Upstox |
| **Best fit** | **MCP server template for custom financial data integrations** |

---

## 15. Financial Modeling Prep MCP Server

- **Repository:** https://github.com/imbenrabi/Financial-Modeling-Prep-MCP-Server
- **Language:** TypeScript
- **License:** Apache 2.0
- **Stars:** ~140

### What It Is
An MCP server exposing 250+ financial data tools across 24 categories (stocks, ETFs, crypto, forex, commodities, economics). Dynamic tool management via toolception.

### Key Features
- **250+ tools** across 24 categories
- **Dynamic tool management** — enable/disable toolsets at runtime
- **Three server modes** — Dynamic (meta-tools), Static (pre-loaded), All Tools (default)
- **Hosted instance** available, or self-host via npm/Docker
- **HTTP/SSE transport** — compatible with Claude.ai, Claude Desktop

### Tool Categories (Partial)
| Category | Tools |
|----------|-------|
| Company fundamentals | Income statement, balance sheet, cash flow, ratios |
| Stock data | Quote, historical, real-time, screener |
| ETF data | Holdings, sectors, dividends |
| Crypto | OHLCV, market dominance, news |
| Forex | Currency pairs, historical rates |
| Economic | GDP, inflation, unemployment, interest rates |
| Technical | SMA, EMA, RSI, MACD, Bollinger Bands |

### Assessment
| Requirement | Rating | Notes |
|-------------|--------|-------|
| Financial data MCP | ✅ 250+ tools | Most comprehensive financial MCP |
| Self-hostable | ✅ npm/Docker | Run locally |
| Dynamic tools | ✅ Runtime enable/disable | Reduce token usage |
| **Best fit** | **Primary financial data source for AI trading agents via MCP** |

---

## 16. MCP Ecosystem

The **Model Context Protocol** (Anthropic, 2024) has become the de facto standard for AI-tool integration by 2026. Supported natively by OpenAI, Google, Claude, Cursor, and all major AI platforms.

### How MCP Works for Trading

```
┌─────────────────────────────────────────────────────────────────────┐
│  AI Trading Agent (Host)                                             │
│  ┌──────────────────────────────────────────────────────────────┐   │
│  │  LLM (Ollama / Claude / GPT)                                 │   │
│  │  "Get current AAPL price, check risk, if OK place limit order"│   │
│  └──────────┬───────────────────────────────────────────────────┘   │
│             │ MCP Protocol (JSON-RPC 2.0)                           │
└─────────────┼───────────────────────────────────────────────────────┘
              │
┌─────────────▼───────────────────────────────────────────────────────┐
│  MCP Client (in agent framework)                                     │
│  Routes tool calls to appropriate MCP servers                        │
└─────────────┬───────────────────────────────────────────────────────┘
              │
┌─────────────┴───────────────────────────────────────────────────────┐
│  MCP Servers (one per data source / broker / service)                │
│                                                                      │
│  ┌────────────────┐ ┌────────────────┐ ┌──────────────────────┐    │
│  │ Market Data    │ │ Risk Analysis │ │ Broker Execution     │    │
│  │ Server         │ │ Server        │ │ Server               │    │
│  │ (Polygon/FMP)  │ │ (VaR/Kelly)   │ │ (Alpaca/IB/Deriv)    │    │
│  └────────────────┘ └────────────────┘ └──────────────────────┘    │
│                                                                      │
│  ┌────────────────┐ ┌────────────────┐ ┌──────────────────────┐    │
│  │ News/Sentiment │ │ Backtest      │ │ Strategy Library     │    │
│  │ Server         │ │ Server        │ │ Server               │    │
│  │ (NewsAPI/Twtr) │ │ (VectorBT)    │ │ (Custom strategies)  │    │
│  └────────────────┘ └────────────────┘ └──────────────────────┘    │
└─────────────────────────────────────────────────────────────────────┘
```

### Trading MCP Servers (Recommended)
| Server | Source | Tools Provided |
|--------|--------|----------------|
| FMP MCP | `financial-modeling-prep-mcp-server` | 250+ financial data tools |
| FinMCP | `Finance-LLMs/FinMCP` | Yahoo Finance + Indian markets |
| TradingAgents | `TauricResearch/TradingAgents` | Multi-agent trading analysis |
| Filesystem | Built-in | Read/write strategy files, configs |
| Memory | Built-in | Knowledge graph persistence |
| Git | Built-in | Version control for strategies |

### Benefits of MCP for Trading Lab
- **Single protocol** — one integration pattern for all data sources and brokers
- **Hot-swappable** — swap data providers without changing agent code
- **Security** — server-level access control, no API keys in agent prompts
- **Standardization** — any MCP-compatible agent can use any trading server

---

## 17. Vector Databases

For the AI Trading Lab, vector databases power RAG (Retrieval-Augmented Generation) — storing trading knowledge, market patterns, and historical context as embeddings.

### Comparison

| Feature | ChromaDB | Qdrant | pgvector |
|---------|----------|--------|----------|
| **Language** | Python | Rust | PostgreSQL ext |
| **Stars** | ~17k | ~23k | — |
| **Setup** | `pip install` | Docker | PG extension |
| **Scale ceiling** | ~5M vectors | 100M+ | ~10M |
| **Query latency (p99)** | ~50ms | ~5ms | ~20ms |
| **Throughput (QPS)** | ~100 | ~5,000 | ~1,000 |
| **Hybrid search** | No | Yes (BM25+dense) | Partial |
| **Pre-filter** | No | Yes | Partial |
| **Best for** | Prototyping, small RAG | Production, speed, filtering | Already on Postgres |

### Recommendation for Trading Lab

**Start with ChromaDB** for prototyping and local RAG:
```python
import chromadb
from chromadb.utils import embedding_functions

client = chromadb.PersistentClient(path="./trading_knowledge")
emb_fn = embedding_functions.OllamaEmbeddingFunction(
    model_name="nomic-embed-text",
    url="http://localhost:11434/api/embeddings"
)
collection = client.create_collection(
    name="trading_strategies",
    embedding_function=emb_fn
)
# Store strategy documentation
collection.add(
    documents=["Mean reversion on Vol75: entry at BB 1.2σ..."],
    metadatas=[{"strategy": "mean_reversion", "asset": "Vol75", "date": "2026-07-01"}],
    ids=["strat_001"]
)
# Query similar strategies
results = collection.query(query_texts=["volatility index mean reversion"], n_results=5)
```

**Migrate to Qdrant** when:
- Dataset exceeds 1M vectors
- Need hybrid search (keyword + semantic)
- Require production query speeds (<10ms p99)

**Use pgvector** if:
- Already using PostgreSQL for trade logging
- Need transactional consistency between trades and embeddings
- Dataset stays under a few million vectors

### RAG Architecture for Trading Knowledge

```
┌─────────────────┐    ┌──────────────────┐    ┌─────────────┐
│  Trading Docs    │───▶│  Chunking        │───▶│  Embeddings │
│  Strategies      │    │  (512 tokens,     │    │  (Ollama    │
│  Papers          │    │   20% overlap)    │    │  nomic-emb) │
│  Performance     │    └──────────────────┘    └──────┬──────┘
│  Logs                                               │
└─────────────────┘                                    │
                                          ┌────────────▼──────┐
                                          │  Vector Database   │
                                          │  (ChromaDB/Qdrant) │
                                          └────────────┬──────┘
                                                       │
┌─────────────────┐    ┌──────────────────┐            │
│  LLM Agent       │◀───│  Retrieval       │◀──────────┘
│  (Ollama/GPT)    │    │  Top-K + Rerank  │
│  Trading Signal  │    │  Relevance Check │
└─────────────────┘    └──────────────────┘
```

### Knowledge to Store
| Category | Content | Chunk Strategy |
|----------|---------|----------------|
| Trading strategies | Full strategy descriptions with entry/exit/rules | By strategy, 512 tokens |
| Market regimes | Historical regime patterns and characteristics | By date+instrument |
| Performance logs | Trade outcomes with context | By trade, with metadata |
| Research papers | Financial ML papers, arxiv | By section |
| News analysis | Significant events and market reactions | By date |
| Risk models | VaR, Kelly, drawdown methodologies | By model type |

---

## 18. Financial Data APIs

### Comparison for Trading Lab

| API | Free Tier | Coverage | Pros | Cons |
|-----|-----------|----------|------|------|
| **Alpha Vantage** | 25 req/day | US equities, forex, crypto, 50+ indicators | Free, documented, indicators | Low rate limit, no WebSocket |
| **Polygon.io** | 5 calls/min | US stocks, options, forex, crypto | WebSocket, tick-level, institutional | Real-time $199/mo |
| **Yahoo Finance (yfinance)** | Unlimited (unofficial) | Global equities, ETF, FX, crypto | Wide coverage, free | Unofficial, can break |
| **Finnhub** | 60 calls/min | 100+ markets, SEC filings, news | Good coverage, $0.80/1k after free | 20-min delay on free |
| **Financial Modeling Prep** | 250 req/day | 250+ tools, fundamentals | FMP MCP has 250+ tools | API key required |
| **Twelve Data** | 800 calls/day | Stocks, forex, crypto, commodities | Good coverage, WebSocket | 4-hour delay on free |

### Recommendation
- **Primary** → Financial Modeling Prep (FMP) via MCP server for 250+ structured tools
- **Real-time prices** → Polygon.io (paid) or WebSocket from broker
- **Global coverage** → yfinance for free broad access
- **SEC filings** → FMP or EDGAR API directly
- **Historical backtesting data** → Polygon.io flat files or Dukascopy

---

## 19. Local LLM Trading Stack

### Complete Local Stack (No Cloud Dependency)

```
┌─────────────────────────────────────────────────────────────────────┐
│                    AI Trading Lab — Local Stack                       │
├─────────────────────────────────────────────────────────────────────┤
│                                                                      │
│  ┌──────────────────────────────────────────────────────────────┐   │
│  │  AGENT ORCHESTRATION                                         │   │
│  │  jcode (Rust) — Multi-session, swarm, persistent memory      │   │
│  └──────────────────────────┬───────────────────────────────────┘   │
│                             │                                        │
│  ┌──────────────────────────▼──────────────────────────────────┐   │
│  │  LOCAL LLM INFERENCE                                      │   │
│  │  Ollama — llama3.1:8b (agent), nomic-embed-text (RAG),     │   │
│  │           deepseek-r1:7b (reasoning), qwen2.5-coder:7b     │   │
│  │           (strategy coding)                                │   │
│  └──────────────────────────┬──────────────────────────────────┘   │
│                             │                                        │
│  ┌──────────────────────────▼──────────────────────────────────┐   │
│  │  RAG / KNOWLEDGE                                          │   │
│  │  ChromaDB (vector store) + Ollama embeddings                │   │
│  │  Trading strategies, market analysis, performance history   │   │
│  └──────────────────────────┬──────────────────────────────────┘   │
│                             │                                        │
│  ┌──────────────────────────▼──────────────────────────────────┐   │
│  │  DATA & EXECUTION via MCP                                  │   │
│  │  FMP MCP (250+ financial data tools)                        │   │
│  │  Hummingbot MCP (exchange connectivity/execution)           │   │
│  │  Custom MCP servers (risk calc, backtesting)                │   │
│  └─────────────────────────────────────────────────────────────┘   │
│                                                                      │
└─────────────────────────────────────────────────────────────────────┘
```

### Model Allocation per Agent
| Agent Role | Model | Purpose |
|------------|-------|---------|
| Strategy coordinator | Llama 3.1 8B | General reasoning, orchestration |
| Market analyst | DeepSeek R1 7B | Deep reasoning, debate, risk analysis |
| Strategy coder | Qwen 2.5 Coder 7B | Code generation, strategy implementation |
| Embedding/RAG | nomic-embed-text | All embedding operations |
| Fast inference fallback | Mistral 7B | Quick responses, simple queries |

### Hardware Requirements
| Component | Minimum | Recommended |
|-----------|---------|-------------|
| CPU | 8 cores | 16+ cores |
| RAM | 16 GB | 32-64 GB |
| GPU | 8 GB VRAM | 24 GB VRAM (RTX 4090) |
| Storage | 50 GB SSD | 200 GB+ SSD |
| Network | Low latency | Sub-10ms to broker |

---

## 20. AI Trading Lab — Recommended Architecture

### Complete Architecture

```
┌─────────────────────────────────────────────────────────────────────────────────────┐
│                           AI TRADING LAB — FULL ARCHITECTURE                         │
├─────────────────────────────────────────────────────────────────────────────────────┤
│                                                                                       │
│  ┌────────────────────────────────────────────────────────────────────────────┐     │
│  │  LAYER 1: AGENT ORCHESTRATION                                                │     │
│  │                                                                              │     │
│  │  ┌──────────┐ ┌───────────┐ ┌──────────┐ ┌───────────┐ ┌───────────────┐   │     │
│  │  │Coordina  │ │  Strategy │ │  Risk    │ │Execution  │ │  Performance  │   │     │
│  │  │tor Agent │ │  Agents   │ │  Manager │ │Agent      │ │  Tracker      │   │     │
│  │  └────┬─────┘ └─────┬─────┘ └────┬─────┘ └─────┬─────┘ └──────┬────────┘   │     │
│  │       └─────────────┼────────────┼─────────────┼──────────────┘             │     │
│  │                     │  (Debate)  │             │                              │     │
│  │                    ┌▼───────────▼┐            │                              │     │
│  │                    │TradingAgents│            │                              │     │
│  │                    │Bull/Bear Deb│            │                              │     │
│  │                    └─────────────┘            │                              │     │
│  └──────────────────────────┬───────────────────────────────────────────────────┘     │
│                             │                                                            │
│  ┌──────────────────────────▼─────────────────────────────────────────────────────┐     │
│  │  LAYER 2: LOCAL LLM INFERENCE (Ollama)                                         │     │
│  │                                                                              │     │
│  │  ┌──────────────┐ ┌──────────────┐ ┌──────────────┐ ┌──────────────────┐   │     │
│  │  │llama3.1:8b   │ │deepseek-r1:7b│ │qwen2.5-coder │ │nomic-embed-text  │   │     │
│  │  │(Coordinator) │ │(Debate/Risk) │ │(Strategy Code)│ │(RAG Embeddings)  │   │     │
│  │  └──────────────┘ └──────────────┘ └──────────────┘ └──────────────────┘   │     │
│  ├──────────────────────────────────────────────────────────────────────────────┤     │
│  │  Fallback: Cloud API (OpenAI/Anthropic) for complex analysis when local models │     │
│  │  aren't sufficient                                                            │     │
│  └──────────────────────────┬─────────────────────────────────────────────────────┘     │
│                             │                                                            │
│  ┌──────────────────────────▼─────────────────────────────────────────────────────┐     │
│  │  LAYER 3: KNOWLEDGE & MEMORY (RAG)                                             │     │
│  │                                                                              │     │
│  │  ┌──────────────────────────────────────┐  ┌────────────────────────────┐   │     │
│  │  │  ChromaDB/Qdrant                     │  │  jcode Memory Graph        │   │     │
│  │  │  ├─ Strategy knowledge base          │  │  ├─ Session memory         │   │     │
│  │  │  ├─ Market pattern library           │  │  ├─ Cross-session context  │   │     │
│  │  │  ├─ Performance history              │  │  ├─ Agent relationships    │   │     │
│  │  │  └─ Research papers / documentation  │  │  └─ Tactical preferences   │   │     │
│  │  └──────────────────────────────────────┘  └────────────────────────────┘   │     │
│  └──────────────────────────┬─────────────────────────────────────────────────────┘     │
│                             │                                                            │
│  ┌──────────────────────────▼─────────────────────────────────────────────────────┐     │
│  │  LAYER 4: DATA & EXECUTION (MCP)                                              │     │
│  │                                                                              │     │
│  │  ┌────────────────┐ ┌────────────────┐ ┌────────────────┐ ┌──────────────┐  │     │
│  │  │ FMP Market     │ │ Hummingbot     │ │ TradingAgents │ │ Custom MCP   │  │     │
│  │  │ Data MCP       │ │ Execution MCP  │ │ Analysis MCP  │ │ Servers      │  │     │
│  │  │ (250+ tools)   │ │ (300+ exch)    │ │ (Debate)      │ │ (Backtest,   │  │     │
│  │  └────────────────┘ └────────────────┘ └────────────────┘ │ Risk Calc)   │  │     │
│  │                                                           └──────────────┘  │     │
│  └──────────────────────────┬─────────────────────────────────────────────────────┘     │
│                             │                                                            │
│  ┌──────────────────────────▼─────────────────────────────────────────────────────┐     │
│  │  LAYER 5: BACKTESTING & OPTIMIZATION                                           │     │
│  │                                                                              │     │
│  │  ┌──────────────┐ ┌──────────────┐ ┌──────────────┐ ┌──────────────────┐   │     │
│  │  │ Freqtrade    │ │ QTradeX      │ │ Lumibot      │ │ FreqAI           │   │     │
│  │  │ Backtesting  │ │ Optimization │ │ AI Agent     │ │ ML Strategy      │   │     │
│  │  │ + Hyperopt   │ │ (Genetic)    │ │ Backtesting  │ │ Training         │   │     │
│  │  └──────────────┘ └──────────────┘ └──────────────┘ └──────────────────┘   │     │
│  └──────────────────────────┬─────────────────────────────────────────────────────┘     │
│                             │                                                            │
│  ┌──────────────────────────▼─────────────────────────────────────────────────────┐     │
│  │  LAYER 6: STREAMING & DATA PIPELINE                                            │     │
│  │                                                                              │     │
│  │  ┌──────────────┐ ┌──────────────┐ ┌──────────────┐ ┌──────────────────┐   │     │
│  │  │ Market Data  │ │ Real-time    │ │ Trade Logger │ │ Performance      │   │     │
│  │  │ Feed (MT5/   │ │ Events       │ │ (SQLite/     │ │ Analytics        │   │     │
│  │  │ Deriv WS)    │ │ (Kafka/Redis)│ │ PostgreSQL)  │ │ (Dashboard)      │   │     │
│  │  └──────────────┘ └──────────────┘ └──────────────┘ └──────────────────┘   │     │
│  └─────────────────────────────────────────────────────────────────────────────┘     │
│                                                                                       │
└─────────────────────────────────────────────────────────────────────────────────────┘
```

### Data Flow

```
Market Data (MT5/Deriv WS)
    │
    ▼
Streaming Pipeline (Kafka/Redis)
    │
    ├──▶ Historical DB (PostgreSQL) ──▶ Backtesting (Freqtrade/QTradeX)
    │
    └──▶ Real-time Feed ──▶ TradingAgents (Multi-Agent Debate)
                                │
                    ┌───────────┼───────────┐
                    ▼           ▼           ▼
            Strategy Agent  Risk Agent  Execution Agent
                    │           │           │
                    └───────────┼───────────┘
                                ▼
                        Consensus Signal
                                │
                                ▼
                    MCP Execution (Hummingbot/Alpaca)
                                │
                                ▼
                        Exchange/Broker
                                │
                                ▼
                    Performance Tracker → RAG Memory
```

### Agent Personalities (Ponytail-Compatible Skills)

```yaml
# trading-coordinator-skill.yaml
name: trading-coordinator
version: 1.0
description: Coordinates multi-agent trading debate
rungs:
  1: "Receive market data from streaming pipeline"
  2: "Route to TradingAgents for analysis"
  3: "Facilitate Bull/Bear debate"
  4: "Ensure risk check before execution"
  5: "Log all decisions to performance tracker"
  6: "Maintain cross-session context"
  7: "Full autonomous trading with human oversight"

# risk-manager-skill.yaml
name: risk-manager
version: 1.0
description: Enforces risk parameters on every trade
rungs:
  1: "Read risk config (Kelly, VaR, drawdown limits)"
  2: "Validate every signal against risk bounds"
  3: "Check correlation matrix before approval"
  4: "Adjust position sizing for market conditions"
  5: "Enforce circuit breaker on drawdown"
  6: "Update risk models from performance data"
  7: "Proactive risk aversion in extreme conditions"
```

### Session Configuration (jcode)

```bash
# Start the trading lab server
jcode serve --server-name trading-lab

# Launch coordinator session
jcode --resume coordinator \
  --provider ollama \
  --model llama3.1:8b \
  --skill trading-coordinator

# Launch risk manager session
jcode --resume risk-mgr \
  --provider ollama \
  --model deepseek-r1:7b \
  --skill risk-manager

# Launch strategy coder session
jcode --resume strategy-coder \
  --provider ollama \
  --model qwen2.5-coder:7b

# Launch execution agent (headless)
jcode run --session execution --script trade_executor.py

# Launch backtesting session
jcode --resume backtester \
  --provider ollama \
  --model llama3.1:8b
```

### Minimum Viable Trading Lab

For a single machine (16-32 GB RAM, 8 GB VRAM):

```
┌──────────────┐  ┌─────────────────────┐  ┌──────────────────┐
│  Ollama      │  │  jcode (Agent Hub)  │  │  ChromaDB        │
│  llama3.1:8b │◀─┤  ┌───────────────┐  │  │  + FMP MCP       │
│  nomic-embed  │  │  │ Coordinator  │  │  │                  │
└──────────────┘  │  ├───────────────┤  │  └──────────────────┘
                  │  │ Risk Manager  │  │
                  │  ├───────────────┤  │  ┌──────────────────┐
                  │  │ Execution     │──┼──▶  MT5 Broker      │
                  │  └───────────────┘  │  └──────────────────┘
                  └─────────────────────┘
```

### Quick Reference — Project Fit Matrix

| # | Project | Agent Orchestr. | Local LLM | Backtesting | RAG/Memory | Execution | Data APIs | Risk Mgmt | Best For |
|---|---------|:---:|:---:|:---:|:---:|:---:|:---:|:---:|:---:|---------|
| 1 | omp | ✅ | ✅ | ❌ | ❌ | ❌ | ❌ | ❌ | Dev environment, agent testing |
| 2 | Open-Generative-AI | ❌ | ✅ | ❌ | ❌ | ❌ | ❌ | ❌ | Report/media generation |
| 3 | MoneyPrinterTurbo | ❌ | ❌ | ❌ | ❌ | ❌ | ❌ | ❌ | Video content automation |
| 4 | OpenHuman | ✅ | ✅ | ❌ | ✅ | ❌ | ❌ | ❌ | Personal AI trading assistant |
| 5 | Ponytail | ✅ | ❌ | ❌ | ❌ | ❌ | ❌ | ❌ | Prompt optimization for agents |
| 6 | jcode | ✅✅ | ✅ | ❌ | ✅✅ | ❌ | ❌ | ❌ | **Agent orchestration backbone** |
| 7 | ollama | ❌ | ✅✅ | ❌ | ✅ | ❌ | ❌ | ❌ | **Local LLM + embeddings** |
| **8** | **TradingAgents** | ✅✅ | ❌ | ✅ | ❌ | ❌ | ✅ | ✅ | **Multi-agent trading debate** |
| **9** | **Hummingbot** | ❌ | ❌ | ✅ | ❌ | ✅✅ | ✅ | ✅ | **Exchange execution layer** |
| **10** | **Freqtrade** | ❌ | ✅ | ✅✅ | ❌ | ✅ | ✅ | ✅ | **Crypto backtesting + ML** |
| **11** | **Lumibot** | ✅ | ❌ | ✅✅ | ❌ | ✅ | ❌ | ❌ | **AI agent backtesting** |
| **12** | **QTradeX** | ❌ | ❌ | ✅✅ | ❌ | ❌ | ✅ | ❌ | **Rapid optimization** |
| **13** | **FinAI-Agent** | ❌ | ✅ | ❌ | ✅✅ | ❌ | ✅ | ❌ | **RAG + streaming pattern** |
| **14** | **FinMCP** | ❌ | ❌ | ❌ | ❌ | ❌ | ✅ | ❌ | **MCP financial data** |
| **15** | **FMP MCP** | ❌ | ❌ | ❌ | ❌ | ❌ | ✅✅ | ❌ | **250+ financial data tools** |

### Component Recommendation Summary

| Component | Recommended Tool | Why |
|-----------|----------------|-----|
| **Agent orchestration** | jcode | 14ms startup, persistent sessions, swarm orchestration, memory graph |
| **Local LLM** | Ollama | 176k stars, OpenAI-compatible, massive model library, embeddings API |
| **Trading decision framework** | TradingAgents | 9-specialist agent debate, Bull/Bear cross-examination, risk gates |
| **Exchange execution** | Hummingbot | 300+ connectors, MCP integration, battle-tested at $36B+ volume |
| **Crypto backtesting** | Freqtrade + FreqAI | Event-driven, realistic fees, ML strategy support, hyperparameter opt |
| **AI agent backtesting** | Lumibot | LLM-in-the-loop on every bar, replay cache, same code for live |
| **Fast optimization** | QTradeX | 200+ backtests/sec, genetic algorithms |
| **RAG vector store** | ChromaDB → Qdrant | Start with ChromaDB (pip install), migrate to Qdrant at scale |
| **Financial data** | FMP MCP Server | 250+ tools via single MCP endpoint |
| **Prompt optimization** | Ponytail | ~20% token savings on all LLM calls |

---

## Appendix: Key Repositories

| # | Project | URL | License |
|---|---------|-----|---------|
| 1 | omp (oh-my-pi) | https://github.com/can1357/oh-my-pi | MIT |
| 2 | Open-Generative-AI | https://github.com/Anil-matcha/Open-Generative-AI | MIT |
| 3 | MoneyPrinterTurbo | https://github.com/harry0703/MoneyPrinterTurbo | MIT |
| 4 | OpenHuman (tinyhumansai) | https://github.com/tinyhumansai/openhuman | GPL-3.0 |
| 5 | Ponytail | https://github.com/DietrichGebert/ponytail | MIT |
| 6 | jcode (1jehuang) | https://github.com/1jehuang/jcode | MIT |
| 7 | ollama | https://github.com/ollama/ollama | MIT |
| 8 | TradingAgents | https://github.com/TauricResearch/TradingAgents | MIT |
| 9 | Hummingbot | https://github.com/hummingbot/hummingbot | Apache 2.0 |
| 10 | Freqtrade | https://github.com/freqtrade/freqtrade | GPL-3.0 |
| 11 | Lumibot | https://github.com/Lumiwealth/lumibot | MIT |
| 12 | QTradeX | https://github.com/squidKid-deluxe/QTradeX-Algo-Trading-SDK | MIT |
| 13 | FinAI-Agent-RAG-Spark | https://github.com/Dellagi/FinAI-Agent-RAG-Spark-Pipeline | MIT |
| 14 | FinMCP | https://github.com/Finance-LLMs/FinMCP | MIT |
| 15 | FMP MCP Server | https://github.com/imbenrabi/Financial-Modeling-Prep-MCP-Server | Apache 2.0 |

---

## Session Notes

- **Goal:** Expand AI research to cover all tools needed for an AI Trading Lab
- **Coverage:** 15 primary projects + ecosystem (MCP, vector databases, data APIs)
- **Architecture focus:** Local-first, multi-agent, RAG-powered, MCP-integrated
- **All projects are open-source** with permissive licenses
- **Recommended stack:** jcode (orchestration) + Ollama (LLM) + TradingAgents (debate) + Hummingbot (execution) + ChromaDB (RAG) + FMP MCP (data)

---

*End of expanded session report — July 22, 2026*
