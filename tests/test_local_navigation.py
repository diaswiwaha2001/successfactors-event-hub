"""Homepage navigation is permitted; foreign API access and framing remain denied."""
import unittest
from fastapi.testclient import TestClient
from backend.app import app


class LocalNavigationTests(unittest.TestCase):
    def test_normal_top_level_navigation_can_open_the_local_workspace(self):
        client=TestClient(app,base_url='http://localhost:8000')
        try:
            response=client.get('/',headers={'Sec-Fetch-Site':'cross-site','Sec-Fetch-Mode':'navigate','Sec-Fetch-Dest':'document'})
            self.assertEqual(response.status_code,200)
            self.assertIn('HttpOnly',response.headers['set-cookie'])
            self.assertIn('SameSite=strict',response.headers['set-cookie'])
            self.assertIn("frame-ancestors 'none'",response.headers['content-security-policy'])
            denied=client.get('/api/employees',headers={'Origin':'https://attacker.example','Sec-Fetch-Site':'cross-site'})
            self.assertEqual(denied.status_code,403)
            self.assertNotIn('employees',denied.json())
        finally: client.close()

    def test_frames_and_cross_site_fetches_cannot_open_the_workspace(self):
        client=TestClient(app,base_url='http://localhost:8000')
        try:
            for mode,destination in [('navigate','iframe'),('cors','empty'),('no-cors','empty')]:
                response=client.get('/',headers={'Sec-Fetch-Site':'cross-site','Sec-Fetch-Mode':mode,'Sec-Fetch-Dest':destination})
                self.assertEqual(response.status_code,403)
        finally: client.close()

    def test_wrong_host_and_foreign_post_are_still_denied(self):
        client=TestClient(app,base_url='http://localhost:8000')
        try:
            response=client.get('/',headers={'Host':'attacker.example','Sec-Fetch-Site':'cross-site','Sec-Fetch-Mode':'navigate','Sec-Fetch-Dest':'document'})
            self.assertEqual(response.status_code,403)
            client.get('/')
            self.assertEqual(client.post('/api/sync',headers={'Origin':'https://attacker.example'}).status_code,403)
        finally: client.close()


if __name__=='__main__': unittest.main()
