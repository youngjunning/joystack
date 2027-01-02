"""Regression guards for method routing/portable docs, not Agent competence tests."""
from pathlib import Path
import shutil
import tempfile
import unittest

from validate import ROOT, validate_skill_bundle


MODULES = ROOT / 'skills'
BRANCHES = {
    'joy-select': ('choices.md',),
    'joy-arch': ('decision-template.md', 'market-and-technical-research.md',
                 'hybrid-architecture.md'),
    'joy-review': ('review-axes.md',),
    'joy-debug': ('diagnosis-loop.md',),
    'joy-shape': ('decision-discovery.md', 'domain-modeling.md',
                  'module-design.md', 'tracker-planning.md',
                  'agent-documents.md', 'prototypes.md'),
    'joy-understand': ('primary-research.md',),
    'joy-govern': ('architecture-audit.md', 'tracker-governance.md'),
    'joy-git': ('merge-conflicts.md',),
}


class MethodCompletionTests(unittest.TestCase):
    def read(self, module, filename):
        return (MODULES / module / 'references' / filename).read_text()

    def test_delegated_improvements_survive_handoffs(self):
        # Guard the instructions at each entry point, including standalone installs.
        for module, phrases in {
            'joy-stack': ('审阅效果', '直接实施并验证', '只读', '真正需要用户决定'),
            'joy-continue': ('逐项核对', '委托期限', '不自动恢复', '不催促决定'),
            'joy-shape': ('方案数量', '推荐项', '实际取舍'),
            'joy-build': ('同一验收目标', '回归验证', '无关'),
            'joy-verify': ('可执行的建议', '改进前后', '复验'),
        }.items():
            entry = (MODULES / module / 'SKILL.md').read_text()
            for phrase in phrases:
                self.assertIn(phrase, entry, module)
        shared = self.read('joy-stack', 'stack-contract.md')
        for phrase in ('曾经采纳', '只读', '只暂停', '验收目标'):
            self.assertIn(phrase, shared)
        continuity = self.read('joy-stack', 'task-continuity.md')
        self.assertNotIn('对不阻断主线的细节记下待办', continuity)
        for scenario in ('自行完善', '多种等价实现', '只列建议', '删除历史数据'):
            self.assertIn(scenario, continuity)
        self.assertIn('每个独立事项分别选择处置', self.read('joy-continue', 'inherited-work.md'))

    def test_methods_are_linked_at_the_owning_entry_and_portable(self):
        for module, filenames in BRANCHES.items():
            entry = (MODULES / module / 'SKILL.md').read_text()
            for filename in filenames:
                self.assertIn(f'](references/{filename})', entry, module)
            with tempfile.TemporaryDirectory() as temporary:
                target = Path(temporary) / 'isolated' / module
                shutil.copytree(MODULES / module, target,
                                ignore=shutil.ignore_patterns('__pycache__'))
                self.assertEqual(validate_skill_bundle(target), [])

    def test_review_does_not_invent_a_spec_or_mask_an_axis(self):
        text = self.read('joy-review', 'review-axes.md')
        for phrase in ('Standards', 'Spec', '规格缺失', '不能声称 Spec 通过',
                       '无效 ref', '工作区', '不自动启动两个 reviewer', 'Fowler'):
            self.assertIn(phrase, text)
        for name in ('Mysterious Name', 'Duplicated Code', 'Feature Envy',
                     'Data Clumps', 'Primitive Obsession', 'Repeated Switches',
                     'Shotgun Surgery', 'Divergent Change', 'Speculative Generality',
                     'Message Chains', 'Middle Man', 'Refused Bequest'):
            self.assertIn(name, text)

    def test_diagnosis_keeps_red_capable_feedback_and_original_recheck(self):
        text = self.read('joy-debug', 'diagnosis-loop.md')
        for phrase in ('已实际运行', '用户原始症状', '无法建立反馈', '待验证',
                       '原始完整场景', 'seed', '清理', '不因重复失败自动提高预算',
                       '真实目标环境优先', 'DOM/AX', '精确页面结构', '重载后的原场景'):
            self.assertIn(phrase, text)

    def test_domain_decisions_are_not_implementation_or_permission(self):
        text = self.read('joy-shape', 'domain-modeling.md')
        for phrase in ('GLOSSARY-MAP.md', '不写实现细节', '拟议', '不可逆',
                       '真实取舍', '延续项目原目录', '并发', '授权'):
            self.assertIn(phrase, text)

    def test_release_and_unversioned_deploy_route_to_live_site_checks(self):
        for module in ('joy-stack', 'joy-build', 'joy-git', 'joy-verify'):
            text = (MODULES / module / 'SKILL.md').read_text()
            self.assertIn('官网同步', text)
            self.assertIn('发版或上线', text)
        contract = self.read('joy-stack', 'stack-contract.md').split('### 官网同步\n')[1].split('\n### ')[0]
        for phrase in ('无版本号上线', '推送前', '没有官网', '权威来源', '独立仓库', '缺权限', '回滚', '正式域名'):
            self.assertIn(phrase, contract)
        check = self.read('joy-verify', 'release-readiness.md')
        for phrase in ('官网同步验收', '旧快照', '正式首页', '更新日志'):
            self.assertIn(phrase, check)

    def test_documentation_routes_preserve_scope_and_defaults(self):
        stack = (MODULES / 'joy-stack/SKILL.md').read_text()
        self.assertIn('](references/stack-contract.md#工程记录)', stack)
        contract = self.read('joy-stack', 'stack-contract.md').split('### 工程记录\n')[-1].split('\n### ')[0]
        for phrase in ('只读', '项目约定', '回读', '不预建', '受众'):
            self.assertIn(phrase, contract)
        for module, reference, fallback in (
                ('joy-understand', 'primary-research.md', 'docs/research/YYYY-MM-DD-slug.md'),
                ('joy-shape', 'domain-modeling.md', 'GLOSSARY.md'),
                ('joy-shape', 'domain-modeling.md', 'docs/adr/0001-slug.md'),
                ('joy-arch', 'decision-template.md', 'docs/adr/0001-slug.md')):
            with self.subTest(module=module, fallback=fallback):
                self.assertIn(fallback, contract)
                self.assertIn(fallback, self.read(module, reference))

    def test_confirmed_choices_flow_to_one_record(self):
        discovery = self.read('joy-shape', 'decision-discovery.md')
        self.assertIn('](domain-modeling.md)', discovery)
        domain = self.read('joy-shape', 'domain-modeling.md')
        for phrase in ('首个', '同一决定', '最高编号', '不覆盖', '只读'):
            self.assertIn(phrase, domain)
        arch = (MODULES / 'joy-arch/SKILL.md').read_text()
        self.assertNotIn('Save an ADR or implementation plan only when requested', arch)
        self.assertIn('joy-shape', arch)
        research = self.read('joy-understand', 'primary-research.md')
        for phrase in ('同一问题', '只读', '回读', '不覆盖', '调研任务'):
            self.assertIn(phrase, research)

    def test_open_product_and_technical_choices_route_to_research(self):
        stack = (MODULES / 'joy-stack/SKILL.md').read_text()
        for phrase in ('竞品', '市场', '技术方案', '主动', 'joy-arch'):
            self.assertIn(phrase, stack)
        guide = 'market-and-technical-research.md'
        for source in ('business-product.md', 'discussion-guide.md', 'systems-delivery.md'):
            self.assertIn(f']({guide})', self.read('joy-arch', source))
        self.assertIn('技术方案', self.read('joy-understand', 'primary-research.md'))
        self.assertIn(guide, self.read('joy-stack', 'stack-contract.md'))

    def test_hybrid_architecture_routes_and_recovery_boundaries(self):
        guide = 'hybrid-architecture.md'
        self.assertIn('混合架构', (MODULES / 'joy-stack/SKILL.md').read_text())
        self.assertIn(guide, self.read('joy-stack', 'stack-contract.md'))
        for source in ('ai-engineering.md', 'systems-delivery.md', 'review-checklist.md'):
            self.assertIn(f']({guide})', self.read('joy-arch', source))
        text = self.read('joy-arch', guide).lower()
        for phrase in ('single provider', 'deterministic', 'local', 'asynchronous',
                       'human', 'port', 'adapter', 'registry', 'capability', 'policy',
                       'router', 'orchestrator', 'session', 'idempotency', 'reconcile',
                       'unknown', 'isolation', 'authoritative'):
            self.assertIn(phrase, text)

    def test_research_guide_covers_comparability_and_limits(self):
        guide = self.read('joy-arch', 'market-and-technical-research.md')
        for phrase in ('direct competitors', 'substitutes', 'market size', 'denominator',
                       'open-source', 'managed services', 'version', 'same workload', 'same role',
                       'failure', 'migration', 'first-hand', 'read-only', 'offline',
                       'joy-understand', 'joy-shape'):
            self.assertIn(phrase, guide.lower())

    def test_deepening_does_not_authorize_blind_test_deletion(self):
        text = self.read('joy-shape', 'module-design.md')
        for phrase in ('caller', 'seam', 'adapter', '删除测试', 'joy-test',
                       '进程内', '本地替身', '自有远端', '真正第三方',
                       '项目术语', '不自动并行调用多个模型'):
            self.assertIn(phrase, text)

    def test_prototypes_keep_ui_fidelity_and_are_not_shipping_evidence(self):
        text = self.read('joy-shape', 'prototypes.md')
        for phrase in ('逻辑', 'UI', 'joyally-design', '不套用 Ponytail',
                       '不拦截输入控件', '同一内容', '生产', '不直接晋升',
                       'stub', '用户要求的视觉、交互、状态或动效'):
            self.assertIn(phrase, text)

    def test_research_and_audit_keep_sources_and_authorization(self):
        research = self.read('joy-understand', 'primary-research.md')
        for phrase in ('一手来源', '固定版本', '无命中', '读取失败',
                       '不默认派生后台 Agent', '不自动写入个人记忆'):
            self.assertIn(phrase, research)
        audit = self.read('joy-govern', 'architecture-audit.md')
        for phrase in ('只读', 'before/after', 'joy-shape', 'joyally-image',
                       '无改造价值', '不自动改代码'):
            self.assertIn(phrase, audit)

    def test_decision_discovery_separates_facts_choices_and_writes(self):
        text = self.read('joy-shape', 'decision-discovery.md')
        for phrase in ('决策 frontier', 'Agent 负责调查', '用户负责',
                       '建议默认值', '问卷', '授权', '不自动授权实现'):
            self.assertIn(phrase, text)

    def test_tracker_planning_keeps_vertical_slices_and_frontier(self):
        text = self.read('joy-shape', 'tracker-planning.md')
        for phrase in ('纵向切片', 'blockers', 'expand-contract', 'destination',
                       'decision map', 'fog', 'frontier', 'claim',
                       '草稿不会自动写入外部系统', '规划不等于实现授权'):
            self.assertIn(phrase, text)

    def test_agent_documents_are_pointers_not_duplicate_sources(self):
        text = self.read('joy-shape', 'agent-documents.md')
        for phrase in ('上下文指针', '渐进披露', '共置', '单一事实源',
                       '完成条件', '用户调用', '模型调用', 'no-op'):
            self.assertIn(phrase, text)

    def test_tracker_governance_reads_before_authorized_triage(self):
        text = self.read('joy-govern', 'tracker-governance.md')
        for phrase in ('只读', '项目已经采用的 tracker', '完整正文、评论',
                       '已实现', '被明确拒绝', '授权', '回读'):
            self.assertIn(phrase, text)

    def test_merge_conflicts_preserve_intent_without_inventing_behavior(self):
        text = self.read('joy-git', 'merge-conflicts.md')
        for phrase in ('MERGE_HEAD', 'rebase 状态', '意图', '冲突块（hunk）',
                       '不要', '发明', '只编辑和暂存', 'continue', 'force push'):
            self.assertIn(phrase, text)

    def test_tracker_contract_is_adapter_neutral_and_authorized(self):
        text = self.read('joy-stack', 'tracker-contract.md')
        for phrase in ('不指定默认 tracker', 'stable identity/URL',
                       'blocking/blockers', 'claim/owner', 'authorization',
                       'readback', '项目协议'):
            self.assertIn(phrase, text)
        self.assertIn('](tracker-contract.md)',
                      (MODULES / 'joy-stack/references/stack-contract.md').read_text())

    def test_communication_repair_rebuilds_context_instead_of_repeating(self):
        text = (MODULES / 'joy-understand/SKILL.md').read_text()
        for phrase in ('沟通失配', '重述原问题', '已确认上下文',
                       '指出刚才答偏的位置', '不要只换同义词重复原答'):
            self.assertIn(phrase, text)

    def test_tracker_continuation_refreshes_identity_and_frontier(self):
        text = (MODULES / 'joy-continue/SKILL.md').read_text()
        for phrase in ('回读当前对象', 'blockers', 'claim/owner',
                       '稳定身份/URL', 'frontier', '过时依赖'):
            self.assertIn(phrase, text)

    def test_completion_record_keeps_attribution_and_historical_limits(self):
        entry = MODULES / 'joy-stack/SKILL.md'
        record = MODULES / 'joy-stack/references/matt-method-completion.md'
        self.assertIn('references/matt-method-completion.md', entry.read_text())
        text = record.read_text()
        for phrase in ('abeeaf95660ba9e8b7c753eb38f441ca707a8823',
                       'Matt Pocock', 'MIT', '独立编写', '真实 Agent',
                       'codebase-design', 'domain-modeling', 'prototype',
                       'research', 'improve-codebase-architecture', 'grill-with-docs',
                       'grilling', 'to-questionnaire', 'to-spec', 'to-tickets',
                       'wayfinder', 'setup-matt-pocock-skills', 'triage',
                       'wait-what', 'writing-for-agents',
                       'resolving-merge-conflicts', 'teaching-workspace.md',
                       '显式教学分支'):
            self.assertIn(phrase, text)

        integration = (MODULES /
                       'joy-stack/references/matt-pocock-integration.md').read_text()
        for phrase in ('skills/productivity/grilling/SKILL.md',
                       'skills/productivity/writing-for-agents/SKILL.md',
                       'skills/engineering/to-spec/SKILL.md',
                       'skills/engineering/to-tickets/SKILL.md',
                       'skills/engineering/wayfinder/SKILL.md',
                       'skills/engineering/setup-matt-pocock-skills/SKILL.md',
                       'skills/engineering/triage/SKILL.md',
                       'skills/productivity/teach/SKILL.md',
                       'docs/engineering/resolving-merge-conflicts.md'):
            self.assertIn(phrase, integration)


if __name__ == '__main__':
    unittest.main()
