# Claude Code SDK Agent Architecture

Claude Code SDK agents are essentially **ReAct (Reasoning + Acting) agents** enhanced with a rich tool ecosystem, MCP extensibility, and session persistence.

## Core Concept

1. **Reason** — the model thinks about what to do (thinking blocks)
2. **Act** — it calls a tool (Read, Bash, MCP tool, etc.)
3. **Observe** — it receives the tool result
4. **Repeat** until the task is complete, then emit a final response

## Architecture Diagram

```mermaid
graph TB
    subgraph ReAct["🔄 ReAct Core Loop"]
        direction TB
        Reason["Reason<br/>(Thinking Blocks)"]
        Act["Act<br/>(Tool Call)"]
        Observe["Observe<br/>(Tool Result)"]
        Respond["Respond<br/>(Final Output)"]

        Reason --> Act
        Act --> Observe
        Observe -->|"needs more info"| Reason
        Observe -->|"task complete"| Respond
    end

    subgraph BuiltIn["🔧 Built-in Tools"]
        FS["File System<br/>Read · Write · Edit<br/>Glob · Grep"]
        Shell["Bash"]
        Web["WebSearch · WebFetch"]
    end

    subgraph MCP["🔌 MCP Servers"]
        direction TB
        MCP_Proto["stdio / SSE / HTTP"]
        MCP_Tools["External Tools<br/>(ms365, eodhd, playwright, ...)"]
        ToolSearch["ToolSearch<br/>(Deferred Loading)"]
        MCP_Proto --> MCP_Tools
        MCP_Proto --> ToolSearch
    end

    subgraph Skills["📋 Skills"]
        SkillTemplates["Domain-Specific<br/>Prompt Templates"]
        SkillExamples["company_data · pdf<br/>pptx · docx · ..."]
        SkillTemplates --> SkillExamples
    end

    subgraph SubAgents["🤖 Sub-Agents"]
        AgentTool["Agent Tool"]
        ChildLoop["Child ReAct Loop<br/>(parallel / delegated)"]
        AgentTool --> ChildLoop
    end

    subgraph Planning["📐 Planning & Tracking"]
        PlanMode["Planning Mode"]
        Todo["Todo Tracking"]
    end

    subgraph Session["⚡ Persistent Session"]
        Subprocess["Claude Subprocess<br/>(alive per browser session)"]
        Context["Conversation State<br/>(no context replay needed)"]
    end

    Act --> BuiltIn
    Act --> MCP
    Act --> SubAgents
    Reason --> Planning
    Reason --> Skills
    ReAct --> Session

    style ReAct fill:#1a1a2e,stroke:#e94560,stroke-width:3px,color:#fff,font-size:16px
    style BuiltIn fill:#16213e,stroke:#4ea8de,stroke-width:2px,color:#fff,font-size:15px
    style MCP fill:#16213e,stroke:#4ea8de,stroke-width:2px,color:#fff,font-size:15px
    style Skills fill:#16213e,stroke:#4ea8de,stroke-width:2px,color:#fff,font-size:15px
    style SubAgents fill:#16213e,stroke:#4ea8de,stroke-width:2px,color:#fff,font-size:15px
    style Planning fill:#16213e,stroke:#4ea8de,stroke-width:2px,color:#fff,font-size:15px
    style Session fill:#0f3460,stroke:#e94560,stroke-width:3px,color:#fff,font-size:15px

    style Reason fill:#2a1a3e,stroke:#c77dff,stroke-width:2px,color:#fff,font-size:14px
    style Act fill:#2a1a3e,stroke:#c77dff,stroke-width:2px,color:#fff,font-size:14px
    style Observe fill:#2a1a3e,stroke:#c77dff,stroke-width:2px,color:#fff,font-size:14px
    style Respond fill:#2a1a3e,stroke:#c77dff,stroke-width:2px,color:#fff,font-size:14px

    style FS fill:#1a2a4e,stroke:#72efdd,stroke-width:2px,color:#fff,font-size:14px
    style Shell fill:#1a2a4e,stroke:#72efdd,stroke-width:2px,color:#fff,font-size:14px
    style Web fill:#1a2a4e,stroke:#72efdd,stroke-width:2px,color:#fff,font-size:14px

    style MCP_Proto fill:#1a2a4e,stroke:#72efdd,stroke-width:2px,color:#fff,font-size:14px
    style MCP_Tools fill:#1a2a4e,stroke:#72efdd,stroke-width:2px,color:#fff,font-size:14px
    style ToolSearch fill:#1a2a4e,stroke:#72efdd,stroke-width:2px,color:#fff,font-size:14px

    style SkillTemplates fill:#1a2a4e,stroke:#72efdd,stroke-width:2px,color:#fff,font-size:14px
    style SkillExamples fill:#1a2a4e,stroke:#72efdd,stroke-width:2px,color:#fff,font-size:14px

    style AgentTool fill:#1a2a4e,stroke:#72efdd,stroke-width:2px,color:#fff,font-size:14px
    style ChildLoop fill:#1a2a4e,stroke:#72efdd,stroke-width:2px,color:#fff,font-size:14px

    style PlanMode fill:#1a2a4e,stroke:#72efdd,stroke-width:2px,color:#fff,font-size:14px
    style Todo fill:#1a2a4e,stroke:#72efdd,stroke-width:2px,color:#fff,font-size:14px

    style Subprocess fill:#1a2a4e,stroke:#72efdd,stroke-width:2px,color:#fff,font-size:14px
    style Context fill:#1a2a4e,stroke:#72efdd,stroke-width:2px,color:#fff,font-size:14px

    linkStyle default stroke:#ffd166,stroke-width:2px
```

## Capabilities Beyond Vanilla ReAct

| Capability | Description |
|---|---|
| **Built-in Tools** | File system (Read, Write, Edit, Glob, Grep), Bash, WebSearch, WebFetch |
| **MCP Servers** | External tool servers connected via stdio/SSE/HTTP, dynamically loaded via ToolSearch |
| **Skills** | Domain-specific prompt templates that expand into detailed instructions |
| **Sub-Agents** | Child ReAct loops for parallel/delegated work via the Agent tool |
| **Deferred Tool Loading** | Tools resolved on demand via ToolSearch to keep context lean |
| **Planning Mode** | Structured planning before execution |
| **Todo Tracking** | Task management within a session |
| **Persistent Session** | Claude subprocess maintains conversation state across turns — no context replay needed |
