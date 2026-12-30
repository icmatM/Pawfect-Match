"""End-to-end tests on a temporary database and an ephemeral local port."""
import json
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from http.cookiejar import CookieJar
from pathlib import Path
from threading import Thread
from urllib.error import HTTPError
from urllib.request import Request, build_opener, HTTPCookieProcessor

from server import make_server

SAMPLE = dict(id=1, home="House", message="I can provide regular walks and a fenced yard.")
ACCOUNT = dict(name="Chris Lee", email="chris@example.com", password="SampleOnly99")


def client():
    return build_opener(HTTPCookieProcessor(CookieJar()))


class ShelterTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.db = Path(folder.name) / "test.sqlite"
        self.start()
        self.addCleanup(self.stop)
        self.a, self.b, self.staff = client(), client(), client()
        self.api(self.a, "demo", {"role": "adopter"})
        self.api(self.staff, "demo", {"role": "staff"})

    def start(self):
        self.http = make_server(self.db, 0)
        self.url = f"http://127.0.0.1:{self.http.server_port}"
        Thread(target=self.http.serve_forever, args=(0.02,), daemon=True).start()

    def stop(self):
        self.http.shutdown()
        self.http.server_close()

    def api(self, browser, route="state", data=None, expected=200):
        body = json.dumps(data).encode() if data is not None else None
        request = Request(self.url+"/api/"+route, body, {"Content-Type": "application/json", "X-Pawfect": "1"})
        try:
            response = browser.open(request, timeout=10)
        except HTTPError as error:
            response = error
        with response:
            result = json.load(response)
            if expected is None:
                return response.code
            self.assertEqual(response.code, expected, result)
            return result

    def test_accounts_and_permissions(self):
        self.assertEqual(len(self.api(self.b)["pets"]), 9)
        self.api(self.b, "apply", SAMPLE, 401)
        self.api(self.b, "demo", {"role":"owner"}, 400)
        user = self.api(self.b, "register", dict(ACCOUNT, role="staff"))["user"]
        self.assertEqual(user["role"], "adopter")
        self.assertNotIn("password_hash", user)
        self.api(self.b, "archive", {"id": 1}, 403)
        self.api(self.b, "logout", {})
        self.assertIsNone(self.api(self.b)["user"])
        self.api(self.b, "register", ACCOUNT, 409)
        self.api(self.b, "login", dict(ACCOUNT,password="wrongpassword"), 401)
        self.assertEqual(self.api(self.b, "login", ACCOUNT)["user"], user)

    def test_saved_after_restart(self):
        self.api(self.a, "favorite", dict(id=1,save=True))
        self.stop()
        self.start()
        self.assertEqual(self.api(self.a)["saved"], [1])
        self.assertFalse(self.api(self.b)["saved"])
        self.assertFalse(self.api(self.a, "favorite", dict(id=1,save=False))["saved"])

    def test_validation_and_history(self):
        self.api(self.a, "apply", dict(SAMPLE,message="short"), 400)
        self.api(self.a, "apply", SAMPLE)
        self.api(self.a, "apply", SAMPLE, 409)
        self.api(self.staff, "archive", {"id":1}, 409)
        self.api(self.b, "register", ACCOUNT)
        self.assertFalse(self.api(self.b)["applications"])
        withdraw = dict(id=1,status="Withdrawn")
        self.api(self.b, "decision", withdraw, 403)
        self.api(self.a, "decision", dict(id=1,status="Approved"), 403)
        self.api(self.a, "decision", withdraw)
        self.api(self.a, "apply", SAMPLE)
        self.api(self.staff, "decision", dict(id=2,status="Declined"))
        self.assertEqual([a["status"] for a in self.api(self.a)["applications"]], ["Declined","Withdrawn"])

    def test_competing_approvals(self):
        self.api(self.b, "register", ACCOUNT)
        self.api(self.a, "apply", SAMPLE)
        self.api(self.b, "apply", SAMPLE)
        def approve(i):
            return self.api(self.staff, "decision", dict(id=i, status="Approved"), expected=None)
        with ThreadPoolExecutor(2) as pool:
            self.assertEqual(sorted(pool.map(approve, [1,2])), [200,409])
        self.assertEqual(sorted(a["status"] for a in self.api(self.staff)["applications"]),["Approved","Declined"])
        self.assertEqual(len(self.api(self.a)["pets"]), 8)
        self.api(self.a, "apply", SAMPLE, 409)
        self.stop()
        self.start()
        self.assertEqual(self.api(self.staff)["pets"][0]["status"], "Adopted")

    def test_listing_lifecycle(self):
        pet = dict(name="Max", breed="Aspin", months=10, sex="Male", species="Dog", photo=6, bio="Max is an affectionate puppy.")
        self.api(self.staff, "pet", dict(pet,photo=1), 400)
        self.api(self.staff, "pet", pet)
        self.api(self.staff, "pet", dict(pet,id=10,name="Buddy"))
        self.assertEqual(self.api(self.a)["pets"][-1]["name"],"Buddy")
        self.api(self.staff, "archive", {"id":10})
        self.assertEqual(len(self.api(self.a)["pets"]),9)
        self.api(self.staff, "restore", {"id":10})
        self.assertEqual(len(self.api(self.a)["pets"]),10)

    def test_public_files(self):
        for path in ("/", "/app.js", "/style.css", "/assets/pets.webp"):
            with self.b.open(self.url+path) as response:
                self.assertTrue(response.read())
        for path in ("/server.py", "/../schema.sql", "/test.sqlite"):
            with self.assertRaises(HTTPError) as error:
                self.b.open(self.url+path)
            self.assertEqual(error.exception.code, 404)


if __name__ == "__main__":
    unittest.main()
