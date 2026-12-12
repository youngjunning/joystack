"""Regression guards for the explicit teaching-workspace integration."""
from pathlib import Path
import unittest

from validate import ROOT, validate_skill_bundle


JOY_STACK = ROOT / 'skills/engineering/joy-stack'


class TeachingWorkspaceTests(unittest.TestCase):
    def read(self, relative):
        return (JOY_STACK / relative).read_text()

    def test_joy_stack_routes_explicit_long_term_learning(self):
        entry = self.read('SKILL.md')
        for phrase in ('系统学习', '跨多次会话',
                       'references/teaching-workspace.md', '普通解释'):
            self.assertIn(phrase, entry)
        self.assertNotIn('`teach` 保持独立', entry)

    def test_workspace_contract_preserves_state_and_learning_evidence(self):
        contract = self.read('references/teaching-workspace.md')
        for phrase in ('MISSION.md', 'RESOURCES.md', 'GLOSSARY.md',
                       'learning-records/NNNN-slug.md', 'lessons/NNNN-slug.html',
                       '最近发展区', '检索练习', '间隔', '交错练习',
                       '“本课讲过”不是学习证据', '流畅感和长期保持'):
            self.assertIn(phrase, contract)

    def test_formats_and_upstream_license_ship_with_isolated_skill(self):
        for name in ('MISSION-FORMAT.md', 'RESOURCES-FORMAT.md',
                     'LEARNING-RECORD-FORMAT.md', 'GLOSSARY-FORMAT.md',
                     'NOTICE.md', 'LICENSE'):
            self.assertTrue((JOY_STACK / 'references/teaching' / name).is_file(), name)
        notice = self.read('references/teaching/NOTICE.md')
        self.assertIn('Matt Pocock', notice)
        self.assertIn('abeeaf95660ba9e8b7c753eb38f441ca707a8823', notice)
        self.assertEqual(validate_skill_bundle(JOY_STACK), [])

    def test_plain_explanations_do_not_create_persistent_state(self):
        contract = self.read('references/teaching-workspace.md')
        self.assertIn('普通解释、一次性答疑、代码讲解', contract)
        self.assertIn('不自动创建文件', contract)
        self.assertIn('修改 `MISSION.md` 前先确认', contract)
        self.assertIn('不自动写入全局记忆', contract)


if __name__ == '__main__':
    unittest.main()
