"""Static contract regression checks; these do not simulate Agent or PR execution."""
from pathlib import Path
import json
import unittest

ROOT = Path(__file__).resolve().parents[1]
SKILLS = ROOT / 'skills' / 'engineering'


def read(module, path='SKILL.md'):
    return (SKILLS / module / path).read_text()


class TstackIntegrationTests(unittest.TestCase):
    def test_inherited_work_is_reachable_and_read_only_first(self):
        self.assertIn('references/inherited-work.md', read('joy-continue'))
        contract = read('joy-continue', 'references/inherited-work.md')
        for disposition in ('KEEP', 'REWORK', 'SUPERSEDED', 'UNRESOLVED'):
            self.assertIn(disposition, contract)
        for rule in ('只读', '最新纠正', 'git range-diff', 'Co-authored-by', 'squash', '不猜邮箱'):
            self.assertIn(rule, contract)

    def test_review_budget_is_elapsed_not_only_round_count(self):
        self.assertIn('references/review-lifecycle.md', read('joy-loop'))
        contract = read('joy-loop', 'references/review-lifecycle.md')
        for rule in ('单轮', '10 分钟', '总计 30 分钟', '50 分钟', '剩余预算', '终止', '基线', 'diff', 'BLOCKED'):
            self.assertIn(rule, contract)
        self.assertIn('Loop 进入条件成立且宿主允许委托时，直接启动只读 reviewer', contract)
        self.assertIn('不为同一步骤再次询问', contract)
        self.assertIn('宿主禁止或不支持委托时报告缺口', contract)
        self.assertIn('名称调用本身不扩大任务或授予子 Agent', read('joy-stack', 'references/stack-contract.md'))

    def test_observation_cannot_authorize_merge(self):
        self.assertIn('references/pr-delivery.md', read('joy-git'))
        self.assertIn('](pr-observation.md)', read('joy-git', 'references/pr-delivery.md'))
        self.assertTrue((SKILLS / 'joy-git/references/pr-observation.md').is_file())
        observation = read('joy-git', 'references/pr-observation.md')
        for rule in ('单一所有者', 'head', 'base', '完整性', 'UNKNOWN', 'cursor', '不是合并许可', '预算', '停止'):
            self.assertIn(rule, observation)
        self.assertIn('没有实现新的 watcher', observation)

    def test_pr_publication_and_credit_remain_separate_gates(self):
        contract = read('joy-git', 'references/pr-delivery.md')
        for rule in ('Problem', 'Solution', 'Evidence', 'Limits', '原作者', 'squash', 'ready', 'merged', 'resolve', '授权', 'auto-merge'):
            self.assertIn(rule, contract)

    def test_worktree_creation_requires_concrete_admission(self):
        skill = read('joy-git')
        lifecycle = read('joy-git', 'references/worktrees.md')
        checks = read('joy-git', 'references/worktree-checks.md')
        self.assertIn('创建准入门', skill)
        for admission in ('explicit-requirement', 'project-required-isolation', 'task-path-overlap', 'active-checkout-use',
                          'required-baseline', 'unsafe-delivery-history'):
            self.assertIn(admission, lifecycle)
        for non_trigger in ('当前工作树有未提交改动', 'ahead/behind', '预计创建分支或 PR'):
            self.assertIn(non_trigger, lifecycle)
        self.assertIn('--human-confirmed', lifecycle)
        self.assertIn('--expected-plan-id', lifecycle)
        self.assertIn('--worktree-disposition', lifecycle)
        self.assertIn('--in-place-alternative', lifecycle)
        self.assertIn('人工确认', skill)
        self.assertIn('本任务只改一份新笔记', checks)
        self.assertIn('不得调用宿主或 CLI 创建入口', checks)

    def test_pr_submission_checks_existing_checkout_and_platform_route(self):
        contract = read('joy-git', 'references/pr-delivery.md')
        for rule in ('已授权的平台操作可从已有任务工作树执行', 'git worktree list --porcelain',
                     'git rev-parse --show-toplevel', '路径或版本不一致时暂停平台写入',
                     '无需另行确认目录或先合回主工作树', '新建工作树仍走创建确认流程',
                     '项目要求通过专用变更平台发起评审时', '不直接创建独立 PR/MR'):
            self.assertIn(rule, contract)
        self.assertIn('references/pr-delivery.md', read('joy-git'))
        self.assertIn('获准操作可在已有附加工作树执行',
                      read('joy-stack', 'references/stack-contract.md'))

    def test_multi_perspective_is_optional_and_evidence_based(self):
        contract = read('joy-review')
        for rule in ('可选多视角', '同一不可变基线', '模型评分', '调用权限'):
            self.assertIn(rule, contract)

    def test_acceptance_catalog_covers_host_neutral_cases(self):
        text = read('joy-stack', 'references/tstack-integration.md')
        for n in range(1, 13):
            self.assertEqual(text.count(f'| TS{n:02d} |'), 1)
        names = {s['name'] for s in json.loads((ROOT / 'catalog.json').read_text())}
        self.assertNotIn('joy-send', names)
        self.assertNotIn('joy-stop', names)
        self.assertIn('非 Agent 行为评测', text)
        self.assertIn('11e37a74d0a6868c121cd0910ab2b3bd9873b92a', text)


if __name__ == '__main__':
    unittest.main()
