import os
import tempfile
import unittest

db_fd, db_path = tempfile.mkstemp(suffix=".db")
os.close(db_fd)

os.environ["SECRET_KEY"] = "test-secret-key-only"
os.environ["ADMIN_USERNAME"] = "admin_test"
os.environ["ADMIN_PASSWORD"] = "admin_test_123"
os.environ["USER_USERNAME"] = "user_test"
os.environ["USER_PASSWORD"] = "user_test_123"
os.environ["DATABASE_PATH"] = db_path

import app as aplikasi


class SecurityTests(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        aplikasi.app.config["TESTING"] = True
        aplikasi.init_db()

    @classmethod
    def tearDownClass(cls):
        if os.path.exists(db_path):
            os.remove(db_path)

    def setUp(self):
        self.client = aplikasi.app.test_client()

    def get_csrf_token(self):
        self.client.get("/login")
        with self.client.session_transaction() as session:
            return session["csrf_token"]

    def login(self, username, password):
        token = self.get_csrf_token()
        return self.client.post("/login", data={
            "username": username,
            "password": password,
            "csrf_token": token
        })

    def test_01_login_admin_berhasil(self):
        response = self.login("admin_test", "admin_test_123")
        self.assertEqual(response.status_code, 302)
        print("PASS - Login admin berhasil")

    def test_02_password_salah_ditolak(self):
        response = self.login("admin_test", "password_salah")
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Username atau password salah", response.data)
        print("PASS - Password salah ditolak")

    def test_03_user_dilarang_masuk_admin(self):
        self.login("user_test", "user_test_123")
        response = self.client.get("/admin")
        self.assertEqual(response.status_code, 403)
        print("PASS - User biasa ditolak dari halaman admin")

    def test_04_admin_bisa_membuka_dashboard(self):
        self.login("admin_test", "admin_test_123")
        response = self.client.get("/admin")
        self.assertEqual(response.status_code, 200)
        print("PASS - Admin berhasil membuka dashboard")

    def test_05_pengunjung_belum_login_ditolak(self):
        response = self.client.get("/admin")
        self.assertEqual(response.status_code, 302)
        print("PASS - Pengunjung tanpa login ditolak")

if __name__ == "__main__":
    unittest.main(verbosity=2)