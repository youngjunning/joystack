"""Do not contact GitHub from these tests."""
from pathlib import Path
import sqlite3
import sys
import unittest
from unittest.mock import patch

with patch.object(sys, "path", [str(Path(__file__).resolve().parents[1]/"skills/joy-stack/scripts"), *sys.path]):
    import stars


class Reminders(unittest.TestCase):
    def setUp(self):
        self.db=sqlite3.connect(":memory:")
        self.addCleanup(self.db.close)
        self.calls=[]
        self.login="member"
        self.status=404

    def api(self,route,method="GET"):
        self.calls.append((method,route))
        if route=="user":
            return 200, {"login":self.login}
        if route!=stars.STAR:
            return 200, {}
        if method=="PUT":
            self.status=204
        return self.status, {}

    def hit(self,i):
        return stars.handle(self.db,"hit",str(i),api=self.api)

    def batch(self,start):
        for i in range(start,start+99):
            self.assertEqual(self.hit(i)["status"],"quiet")
        return self.hit(start+99)

    def test_100_200_and_consent(self):
        first=self.batch(1)
        self.assertEqual(first["count"],100)
        self.assertEqual(len(self.calls),3)
        self.assertEqual(self.hit(100)["status"],"duplicate")
        second=self.batch(101)
        self.assertNotEqual(first["message"],second["message"])
        def consent(ask):
            return stars.handle(self.db,"confirm",ask["ticket"],"member",self.api)["status"]
        self.assertEqual(consent(first),"no_pending_consent")
        self.assertFalse(any(m=="PUT" for m,_ in self.calls))
        self.assertEqual(consent(second),"starred")
        self.assertEqual(consent(second),"no_pending_consent")
        self.assertEqual(self.calls.count(("PUT",stars.STAR)),1)
        self.assertEqual(self.calls[-1],("GET",stars.STAR))
        self.assertEqual(self.batch(201)["status"],"already_starred")

    def test_unknown_account_switch_and_opt_out(self):
        self.status=403
        self.assertEqual(self.batch(1)["status"],"unknown")
        self.status=404
        invite=self.batch(101)
        self.login="other"
        self.assertEqual(stars.handle(self.db,"confirm",invite["ticket"],"member",self.api)["status"],
                         "account_changed")
        stars.handle(self.db,"mute")
        self.assertEqual(self.hit(201)["status"],"muted")
        self.assertFalse(any(m=="PUT" for m,_ in self.calls))
