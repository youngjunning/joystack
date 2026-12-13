# Ollama 本地适配

这是 `joy-token` 的可选执行适配器，服务于独立、可回验的文本切片。Ollama 官方提供本地服务的 [`GET /api/tags`](https://docs.ollama.com/api/tags) 与 [`POST /api/generate`](https://docs.ollama.com/api/generate)；本工具只访问本机 HTTP 地址，禁用代理和重定向，不使用 Ollama 云 API。`OLLAMA_HOST` 只用于选择本机端口，远程或 HTTPS 地址会跳过。

## 任务路由

按以下顺序短路判断，任一步不成立就留在主 Agent 或确定性工具，不为了“使用本地模型”额外制造工作：

1. **先看是否需要模型。** 精确检索、计数、聚合、格式转换、运行测试和读取现时状态交给现有工具。只有语义归组、候选边界、有限草稿等确定性规则难以直接完成的切片才继续判断。
2. **切片能否独立交接。** 给出一个目标、有限且有权使用的原始输入、期望输出和停止条件；不需要整段会话、跨仓导航、当前网络事实、隐藏状态、工具调用或写权限。用户要求全程使用指定模型时尊重该约束。
3. **结果能否便宜地验收。** 主 Agent 能从原文逐项比对 ID、引用或约束，或用测试作为 oracle；输出只能作为候选，不能直接成为事实结论、验收声明或外部动作。没有独立 oracle、错误后果高或复核等于重做时不委派。不要让模型的自评信心决定是否采用。
4. **是否可能减少总工作量。** 输入可在工具侧筛选并经 stdin 交给 Ollama，主 Agent 只需读取短候选和关键证据；若主 Agent 已读完全部材料、任务很短、需重试多次或仍要完整重做，就跳过。把输入准备、Ollama 生成、回验与失败回退都算入成本；没有可比宿主 usage 时只记录观察，不报节省比例。
5. **本机是否有合适模型。** 仅在前四步成立后 `probe`。已安装只证明可调用，不能证明胜任；相同任务类型先用小批带 oracle 的案例核对质量、延迟和失败率。模型变化或任务类型变化时重看证据，不按模型体积或名称推断能力。

| 任务切片 | 路由与验收 |
| --- | --- |
| 从一组已筛选的公开 issue 标题给出相近故障组 | 可交本地模型产出候选；主 Agent 核对每个 ID 与标题，决定最终分组。 |
| 从固定规格提出纯函数或测试的候选边界 | 有可运行测试或明确规格时可委派候选；实现、测试和是否覆盖真实边界仍由主导模块负责。 |
| 固定字段提取、日志关键词搜索、状态计数 | 用确定性工具，不为这些步骤调用模型。 |
| 仓库级根因、跨文件修改、架构定案、权限/安全判断、独立代码评审 | 主 Agent 或专业模块负责；本地模型不作这些结果的独立裁决。 |
| 最新事实、在线平台状态或需要授权的写入 | 走对应实时来源和权限链，本地模型没有事实或执行权限。 |

一次委派只做一个切片；`ok` 后仍检查遗漏、错配和杜撰。`skipped`、超时或实质失真直接回原路径，不对同一切片连续换模型碰运气。只有对等任务、质量门槛与完整调用成本的比较才能证明额度收益。[OpenAI 的 Agent 指南](https://cdn.openai.com/business-guides-and-resources/a-practical-guide-to-building-agents.pdf)建议先建质量基线，再按任务尝试较轻模型；[RouteLLM](https://proceedings.iclr.cc/paper_files/paper/2025/hash/5503a7c69d48a2f86fc00b3dc09de686-Abstract-Conference.html)和[FrugalGPT](https://arxiv.org/abs/2305.05176)研究的是有质量评估的动态路由，不能把论文中的成本降幅当作 JoyStack 实测值。

## 本地执行

```bash
python3 scripts/local_ollama.py probe
printf '%s\n' 'A: missing fallback; B: output unverified' | python3 scripts/local_ollama.py run --task '把两条观察归纳为待核对事项'
```

以 `status` 判断结果：`ready` 代表发现已下载的文本模型；`ok` 代表得到候选回答；`skipped` 代表未委派。按 `probe` 名单指定 `--model` 可以控制模型选择，不允许触发自动拉取。`run` 对声明有 thinking 能力且经 `/api/show` 确认支持 `false` 的模型默认传 `think: false`；能力查询失败或不支持时跳过生成，不暗中改用默认 thinking。未声明 thinking 能力的模型沿用默认值；显式 `--thinking model-default` 也保留模型默认推理。返回的 `thinking_mode` 反映实际发送的设置，而非能力推测。关闭 thinking 只用于降低这类草稿的无效生成，不等于更高正确率。

`run` 尝试调用后返回 `attempted: true`、模型名和可用的 Ollama 计量：`prompt_eval_count`、`eval_count`、`prompt_eval_cached_count`、`total_duration_ms`、`load_duration_ms`。耗时由接口纳秒换算为毫秒，缓存输入计数不与输入总数相加；缺失字段为 `null`。失败后若接口已有用量也会保留，连接失败则用量未知。这些均不是宿主额度。不要把 `ok` 当作正确性、成本改善或宿主独立评审通过。

演练边界：模拟本地服务测试覆盖云模型过滤、模型缺失不拉取、离线跳过、thinking 控制和本机请求。一次使用公开质量案例的本地试验中，模型默认推理耗尽输出上限；关闭 thinking 后生成完成但归纳有事实失真；对六条合成公开 issue 标题的语义归组则可逐项核对。这些仅说明当前模型与样本的结果，不能证明所有宿主会自动正确路由，也不能证明 Codex 额度下降。仓库的 `docs/quality.md` 记录质量边界。

## 台账与额度估算

主栈可用时，每个切片只登记一次最终路由结果：`probe` 跳过就记该结果；`probe` 就绪且接着 `run`，只记 `run`。把本次适配器 JSON 在宿主私有变量中保留，经主 Agent 对原文验收后通过 stdin 交给 `joy-stack/scripts/ledger.py local-model record --kind semantic-grouping --review accepted`；避免把含完整模型回答的 JSON 写进普通工作目录。不要猜主栈安装路径。类别可用 `semantic-grouping`、`bounded-draft`、`test-boundaries`、`other`。失败和未调用记录 `--review not-reviewed`。只存结构化元数据，JSON 中的 `response`、原文和任务说明均不入库；不需为了登记重跑模型。`ledger.py local-model summary --kind semantic-grouping` 查看本地总用量、采纳数与估算状态；`ledger.py status` 显示记录数。

有同任务、同质量门槛的配对实验，且宿主提供完整可比 Token 用量时，`record` 可带 `--baseline-codex-tokens N --routed-codex-tokens M --final-quality-matched --cohort EXPERIMENT_ID`。`cohort` 是不含敏感信息的实验标识，固定任务定义、本地模型、宿主模型/设置和宿主计量口径；任一项变化须换标识。二者均是**整段切片的宿主总量**，包括输入、输出和按接口定义计入的推理量，也要覆盖委派准备、读回、核验和失败回退。即使本地候选被拒绝，只要两条路径最终都完成同等质量的任务，也可作为样本。台账按 `N - M` 记录净差，负值表示委派反而消耗更多。同一 `kind` 与 `cohort` 至少三组配对样本，且本地模型名一致后，`summary --kind semantic-grouping --cohort EXPERIMENT_ID --planned-slices 5` 才给出每次路由决定的样本均值与五次同类决定的净节省预估；它是 Token 情景预估，不是账户配额、费用或全局比例。没有可比基线时状态为 `insufficient-paired-samples`，实际节省保持未知。
