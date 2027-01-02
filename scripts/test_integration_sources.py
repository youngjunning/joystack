"""Validate attribution/navigation, not historical causality or Agent execution."""
from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]
STACK = ROOT / 'skills/joy-stack'
REFS = STACK / 'references'


class IntegrationSourceRecordsTests(unittest.TestCase):
    def test_sync_routes_to_local_methods_and_preserves_read_only_queries(self):
        for path in (STACK / 'SKILL.md', REFS / 'stack-contract.md',
                     REFS / 'integration-sources.md'):
            for term in ('上游同步', '有机融合', '只读', '基线'):
                self.assertIn(term, path.read_text(), path)
        for path, terms in {
            'joy-shape/references/domain-modeling.md': ('订单状态', '支付状态', '简称'),
            'joy-debug/SKILL.md': ('共同依赖的前提', '未命中'),
            'joy-test/SKILL.md': ('执行节点', '未受影响的对照'),
            'joy-review/SKILL.md': ('读取前后', '重新获取', '本地讨论'),
            'joy-verify/SKILL.md': ('交替运行', '完成量', '组合版本'),
        }.items():
            content = (STACK.parent / path).read_text()
            for term in terms:
                self.assertIn(term, content, path)

    def test_every_source_has_its_own_linked_record(self):
        index = (REFS / 'integration-sources.md').read_text()
        for file in ('matt-pocock-integration.md', 'pstack-integration.md',
                     'tstack-integration.md', 'oil-dev-integration.md',
                     'oil-ui-pro-integration.md'):
            self.assertTrue((REFS / file).is_file())
            self.assertIn(f']({file})', index)
            for readme in ('README.md', 'README.zh-CN.md'):
                self.assertIn(f'references/{file}', (ROOT / readme).read_text())
        self.assertIn('references/integration-sources.md', (STACK / 'SKILL.md').read_text())
        self.assertIn('](integration-sources.md)', (REFS / 'stack-contract.md').read_text())

    def test_distinct_authors_and_reviewed_snapshots(self):
        matt = (REFS / 'matt-pocock-integration.md').read_text()
        pstack = (REFS / 'pstack-integration.md').read_text()
        tstack = (REFS / 'tstack-integration.md').read_text()
        self.assertIn('Matt Pocock', matt)
        self.assertIn('abeeaf95660ba9e8b7c753eb38f441ca707a8823', matt)
        self.assertIn('Lauren Tan', pstack)
        self.assertIn('7a583913eb1b8d1a0ee76753d1a2cf072e7b54f9', pstack)
        self.assertIn('Theo Browne', tstack)
        self.assertIn('11e37a74d0a6868c121cd0910ab2b3bd9873b92a', tstack)

    def test_old_unknown_provenance_not_fabricated_as_new_execution(self):
        for file in ('matt-pocock-integration.md', 'pstack-integration.md'):
            text = (REFS / file).read_text()
            for phrase in ('最初参考版本', '未整体引入', '验证边界', 'MIT'):
                self.assertIn(phrase, text, file)
            self.assertIn('cce7d148bd716d40d650010c22f0dea69462b61a', text)
            self.assertIn('本次', text)
        oil = (REFS / 'oil-dev-integration.md').read_text()
        self.assertIn('不安装、不调用', oil)
        self.assertIn('不作为可选执行实现或缺失能力的降级依赖', oil)
        oil_ui = (REFS / 'oil-ui-pro-integration.md').read_text()
        self.assertIn('0.39.0', oil_ui)
        self.assertIn('没有携带许可证、NOTICE', oil_ui)
        self.assertIn('不复制、不安装、不调用', oil_ui)

    def test_current_comparison_is_linked_and_keeps_evidence_boundaries(self):
        relative = 'docs/research/2026-11-23-matt-pstack-current-comparison.md'
        report = (ROOT / relative).read_text()
        for sha in ('abeeaf95660ba9e8b7c753eb38f441ca707a8823',
                    '7a583913eb1b8d1a0ee76753d1a2cf072e7b54f9',
                    '950183f1fd3af4a45e112c3c608994f382535a7f'):
            self.assertIn(sha, report)
        for phrase in ('已覆盖', '部分覆盖', '未覆盖', '增量建议尚未实施',
                       '不能补造最初参考版本', '真实 Agent', '不安装、不调用'):
            self.assertIn(phrase, report)
        for file in ('integration-sources.md', 'matt-pocock-integration.md',
                     'pstack-integration.md'):
            self.assertIn(f'](https://github.com/youngjunning/joystack/blob/main/{relative})',
                          (REFS / file).read_text())
        for readme in ('README.md', 'README.zh-CN.md'):
            self.assertIn(f']({relative})', (ROOT / readme).read_text())


if __name__ == '__main__':
    unittest.main()
