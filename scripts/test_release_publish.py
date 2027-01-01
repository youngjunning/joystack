import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


SCRIPT = Path(__file__).resolve().with_name("publish_release.sh")
MOCK = '''
import os
import sys
from pathlib import Path

env = os.environ
tool = Path(sys.argv[0]).name
args = sys.argv[1:]
with open(env['CALLS'], 'a') as log:
    print(tool, *args, file=log)

if tool == 'git':
    if args == ['rev-parse', 'HEAD']:
        print(env['CHECKED_OUT'])
    elif args == ['rev-parse', 'FETCH_HEAD^{commit}']:
        print(env['TAG_COMMIT'])
    elif args[:2] == ['merge-base', '--is-ancestor']:
        sys.exit(int(env['ANCESTOR_STATUS']))
    elif args[0] == 'log':
        print("fix(evolve): repair retries\\n\\nRelease-Note: Recover interrupted trials.")
    elif args[:2] != ['fetch', '--no-tags']:
        sys.exit(99)
elif args[0] == 'api':
    if args[1].endswith('/git/ref/heads/main'):
        print(env['REMOTE_MAIN'])
    elif args[1:3] == ['--method', 'POST']:
        sys.exit(int(env['TAG_CREATE_STATUS']))
    elif args[1] == '--include':
        status = env['RELEASE_STATUS']
        print(f'HTTP/2.0 {status} mock')
        sys.exit(0 if status == '200' else 1)
    else:
        sys.exit(99)
elif args[:2] == ['release', 'view']:
    if 'body' in args:
        print(env.get('BODY',Path(env['CALLS']+'.notes').read_text()))
        sys.exit(0)
    if args[2] == env['PREVIOUS_TAG'] and env['PREVIOUS_RELEASE_STATUS'] != '0':
        sys.exit(1)
    print(f'https://example.com/releases/{args[2]}')
elif args[:2] == ['release', 'create']:
    Path(env['CALLS']+'.notes').write_text(args[args.index('--notes')+1])
else:
    sys.exit(99)
'''


class PublishReleaseTests(unittest.TestCase):
    def run_publish(self, **overrides):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            for name in ('git', 'gh'):
                command = root / name
                command.write_text(f'#!{sys.executable}\n{MOCK}')
                command.chmod(0o755)
            calls = root / 'calls'
            summary = root / 'summary'
            env = os.environ | {
                'PATH': f'{root}{os.pathsep}{os.environ["PATH"]}',
                'CALLS': str(calls), 'GITHUB_STEP_SUMMARY': str(summary),
                'GH_REPO': 'example/joystack', 'ALREADY_TAGGED': 'false',
                'TAG': 'v0.1.0', 'CHECKED_OUT': 'verified', 'COMMIT': 'verified',
                'REMOTE_MAIN': 'verified', 'TAG_COMMIT': 'verified',
                'TAG_CREATE_STATUS': '0', 'RELEASE_STATUS': '200',
                'PREVIOUS_TAG': '', 'PREVIOUS_RELEASE_STATUS': '1', 'ANCESTOR_STATUS': '0',
            } | overrides
            result = subprocess.run(['bash', SCRIPT], env=env, capture_output=True, text=True)
            return result, calls.read_text(), summary.read_text() if summary.exists() else ''

    def test_creates_verified_ref_before_publishing(self):
        result, calls, summary = self.run_publish()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('ref=refs/tags/v0.1.0 -f sha=verified --silent', calls)
        self.assertLess(calls.index('gh api --method POST'), calls.index('git fetch --no-tags'))
        self.assertLess(calls.index('git rev-parse FETCH_HEAD^{commit}'), calls.index('gh release create'))
        self.assertIn('gh release create v0.1.0 --verify-tag', calls)
        self.assertIn('## 更新摘要', calls)
        self.assertIn('- Recover interrupted trials.', calls)
        self.assertIn('--generate-notes', calls)
        self.assertIn('[v0.1.0](https://example.com/releases/v0.1.0) — `verified`', summary)

    def test_link_only_readback_fails(self):
        result, _, _ = self.run_publish(BODY='**Full Changelog**: link')
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('missing its expected summary', result.stderr)

    def test_conflicting_ref_does_not_publish(self):
        result, calls, _ = self.run_publish(TAG_CREATE_STATUS='1')
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('gh api --method POST', calls)
        self.assertNotIn('gh release create', calls)

    def test_wrong_tag_target_does_not_publish(self):
        result, calls, _ = self.run_publish(ALREADY_TAGGED='true', TAG_COMMIT='other')
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('not the verified commit', result.stderr)
        self.assertNotIn('gh release create', calls)

    def test_existing_tag_without_release_resumes_without_recreating_ref(self):
        result, calls, _ = self.run_publish(ALREADY_TAGGED='true', RELEASE_STATUS='404')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertNotIn('gh api --method POST', calls)
        self.assertIn('gh release create v0.1.0 --verify-tag', calls)

    def test_existing_release_is_read_only(self):
        result, calls, summary = self.run_publish(ALREADY_TAGGED='true')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertNotIn('gh api --method POST', calls)
        self.assertNotIn('gh release create', calls)
        self.assertIn('gh release view v0.1.0', calls)
        self.assertIn('[v0.1.0]', summary)

    def test_failed_lookup_does_not_retry_as_missing_release(self):
        result, calls, _ = self.run_publish(ALREADY_TAGGED='true', RELEASE_STATUS='403')
        self.assertNotEqual(result.returncode, 0)
        self.assertNotIn('gh release create', calls)

    def test_superseded_run_is_read_only(self):
        result, calls, summary = self.run_publish(REMOTE_MAIN='newer')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertNotIn('gh api --method POST', calls)
        self.assertNotIn('gh release create', calls)
        self.assertIn('superseded', summary)

    def test_unverified_checkout_never_calls_github(self):
        result, calls, _ = self.run_publish(CHECKED_OUT='other')
        self.assertNotEqual(result.returncode, 0)
        self.assertNotIn('gh ', calls)

    def test_pending_previous_tag_blocks_next_version_before_writes(self):
        result, calls, _ = self.run_publish(PREVIOUS_TAG='v0.0.9')
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('Rerun its original main workflow', result.stderr)
        self.assertNotIn('gh api --method POST', calls)
        self.assertNotIn('gh release create', calls)

    def test_published_previous_tag_allows_next_version(self):
        result, calls, _ = self.run_publish(TAG='v0.1.1', PREVIOUS_TAG='v0.1.0', PREVIOUS_RELEASE_STATUS='0')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertLess(calls.index('gh release view v0.1.0'), calls.index('gh api --method POST'))
        self.assertIn('gh release create v0.1.1 --verify-tag', calls)
        self.assertIn('refs/tags/v0.1.0..verified', calls)

    def test_older_unpublished_tag_can_recover_only_on_current_main_history(self):
        result, calls, _ = self.run_publish(ALREADY_TAGGED='true', REMOTE_MAIN='newer', RELEASE_STATUS='404')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('git merge-base --is-ancestor verified FETCH_HEAD', calls)
        self.assertNotIn('gh api --method POST', calls)
        self.assertIn('gh release create v0.1.0 --verify-tag', calls)
        result, calls, _ = self.run_publish(ALREADY_TAGGED='true', REMOTE_MAIN='newer', RELEASE_STATUS='404',
                                            ANCESTOR_STATUS='1')
        self.assertNotEqual(result.returncode, 0)
        self.assertNotIn('gh release create', calls)


if __name__ == '__main__':
    unittest.main()
