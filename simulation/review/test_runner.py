"""Local contract tests. No network, credentials or live calls."""
import unittest
from unittest.mock import patch
import run_review as rr
class Checks(unittest.TestCase):
    def test_saved_cases(self):rr.check_examples()
    def test_status_without_login(self):
        with patch.object(rr.subprocess,'run') as run:
            run.return_value.returncode=1
            self.assertFalse(rr.signed_in('agy'))
            self.assertEqual(run.call_args.args[0],['agy','login','--status'])
    def test_only_the_question(self):
        cmd=rr.invocation('agy','gemini-example')
        self.assertEqual(cmd[-1],(rr.ROOT/'QUESTION.md').read_text())
        self.assertNotIn('--dangerously-skip-permissions',cmd)
        self.assertIn('--sandbox',cmd)
        self.assertIn('plan',cmd)
    def test_model_check(self):
        for k in ['','another-model','gemini --arg','gemini/foo']:
            with self.assertRaises(ValueError):rr.invocation('agy',k)
    def test_failed_result(self):
        with self.assertRaises(ValueError):rr.parse('{"status":"ERROR","response":"refused"}')
        with self.assertRaises(ValueError):rr.parse('{"status":"SUCCESS","response":""}')
    def test_response_parser(self):
        self.assertEqual(rr.parse(rr.json.dumps(dict(status='SUCCESS',response='X'*90))),'X'*90)
if __name__=='__main__':unittest.main()
