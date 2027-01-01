# gstack 发布验收方法

## 2027-01-01 增量核对

从 `1baa1ea26c48afbbd44f41b061c48cc3ffe61e69` 到 `1ec93813b05036cc3e3d9121818985d8acf0cbfd`，全仓 179 个提交。[固定比较](https://github.com/garrytan/gstack/compare/1baa1ea26c48afbbd44f41b061c48cc3ffe61e69...1ec93813b05036cc3e3d9121818985d8acf0cbfd) · [本批验证](integration-sources.md#2027-01-01-批次)

限 canary、qa-only、benchmark 及相关共享说明。Verify 吸收常用小输入、行为等价和多项优化组合实测，与 oil 的配对采样合并。canary 入口调整不改变验收需求。qa-only 已删除，保留下方历史来源和本地独立回归规则。跳过上游执行器、生成模板和无关设计工具的 NOTICE 调整。

2026-12-23 首次核对 Garry Tan 的 [garrytan/gstack](https://github.com/garrytan/gstack/tree/1baa1ea26c48afbbd44f41b061c48cc3ffe61e69)，MIT。仅参考方法，独立表述在 joy-verify。基线 `1baa1ea26c48afbbd44f41b061c48cc3ffe61e69` 仅覆盖下列模板及影响这些方法的共享约定和许可。后续增量仍按此范围筛选，其他模块首次采用时单独核对完整快照。

- [canary](https://github.com/garrytan/gstack/blob/1baa1ea26c48afbbd44f41b061c48cc3ffe61e69/canary/SKILL.md.tmpl) 区分发布前采样和开始留观时的快照。后者可能已包含故障。
- [qa-only](https://github.com/garrytan/gstack/blob/1baa1ea26c48afbbd44f41b061c48cc3ffe61e69/qa-only/SKILL.md.tmpl) 按检查项保留回放证据。一项缺基线时继续其余检查，不能用其他项的通过填补缺口。
- [benchmark](https://github.com/garrytan/gstack/blob/1baa1ea26c48afbbd44f41b061c48cc3ffe61e69/benchmark/SKILL.md.tmpl) 区分单次快测与多次比较。保留样本数、中位数和波动信息，避免用单次超限推断回归，或把噪声解释成没有风险。

不引入浏览器进程、存储布局、固定采样次数、评分或监控权限。浏览器证据继续由 Spotlight 处理，门禁和预算取自项目。验证范围见[本批记录](integration-sources.md#2026-12-23-批次)。
