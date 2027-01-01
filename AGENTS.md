# JoyStack 维护约定

- `skills/` 是公开技能的唯一维护源；JoyStack 是一套自动协作的工程能力，不要求使用者记住或点名子模块。
- 只保留可公开、可验证的通用工程方法。不得加入内部项目、账号、绝对路径、凭证、私有流程或未经审查的会话材料。
- 优化 JoyStack 时，按真实任务的正确性、数据保护、故障恢复和维护成本安排优先级。依照[质量验收案例](docs/quality.md)记录可复现的失败、修复结果和未覆盖的边界。Stars 和安装量仅用于判断项目采用情况。
- 新建 Skill 前先查优秀现成 Skill，比较原文、许可和实际效果，再有机融入。仅 shadcn 这类需跟随官方工具演进的开发 Skill 按约定保留 vendor。Joyally Skills 是候选来源之一。实际复用或维护候选时，主动按 [Govern 甄选约定](skills/joy-govern/references/skill-promotion.md)判断归属。
- 复查融合索引中的上游时，从[上游基线](skills/joy-stack/references/upstreams.json)读取 `base_commit`。按[增量核对协议](skills/joy-stack/references/integration-sources.md)确定范围，完成核对后把来源记录和新基线放在同一提交。
- 新增或调整模块时，同步更新 `catalog.json`、README 和共享的 `joy-stack/references/stack-contract.md`；每个模块都要说明触发场景、输出、边界和交接条件。
- 修改文本使用 `apply_patch`。完成后运行 `python3 scripts/validate.py` 和受影响的测试。
- 面向使用者的变更在提交正文用独立的 `Release-Note: 一句话说明实际影响` 行写发布摘要，可多行。只写可公开内容。交付时回读 Release 正文，确认摘要和比较链接。
- 提交作者使用 `杨俊宁 <luozhu2021@gmail.com>`。`main` 的 GitHub Release 由已授权的[发布工作流](.github/workflows/release.yml)自动维护；不手工递增版本、补打 tag 或创建 Release。脱离这个流程的手工发布、修改用户安装或发布到其他平台须由用户明确授权。
