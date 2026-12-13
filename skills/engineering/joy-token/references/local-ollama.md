# Ollama 本地适配

这是 `joy-token` 的可选执行适配器，服务于独立、可回验的文本切片。Ollama 官方提供本地服务的 [`GET /api/tags`](https://docs.ollama.com/api/tags) 与 [`POST /api/generate`](https://docs.ollama.com/api/generate)；本工具只访问本机 HTTP 地址，禁用代理和重定向，不使用 Ollama 云 API。`OLLAMA_HOST` 只用于选择本机端口，远程或 HTTPS 地址会跳过。

```bash
python3 scripts/local_ollama.py probe
printf '%s\n' 'A: missing fallback; B: output unverified' | python3 scripts/local_ollama.py run --task '把两条观察归纳为待核对事项'
```

以 `status` 判断结果：`ready` 代表发现已下载的文本模型；`ok` 代表得到候选回答；`skipped` 代表未委派。按 `probe` 名单指定 `--model` 可以控制模型选择，不允许触发自动拉取。工具只返回模型回答和 Ollama 可用的输入/输出计数；后者是本地模型计数，不是宿主额度。不要把 `ok` 当作正确性、成本改善或宿主独立评审通过。

适合的切片例如将经过筛选的公开日志按已知类别归组、从有限的公开文档段落列出待验证的问题、为已确定范围的测试生成候选边界。事实查询、代码修改、权限与安全判断、最终架构取舍、测试通过声明和独立评审结论仍由主导模块负责。每次先估算输入准备与回验成本；若超过直接完成的成本，就不委派。

演练边界：模拟本地服务测试覆盖云模型过滤、模型缺失不拉取、离线跳过和本机请求；一次真实本地模型调用只证明该环境能运行，不证明所有宿主会自动选择此入口。对等任务的 Codex usage、质量和总耗时仍需单独测量。
