import os
import re
import unittest
from datetime import timedelta

os.environ.update(PORTAL_LOCAL='1',LOCAL_DB='sqlite:///:memory:')
from app import app, db, Account, Application, hash_password, today

class Workflow(unittest.TestCase):
    def setUp(self):
        app.testing = True
        with app.app_context():
            assert db.engine.url.database == ':memory:'
            db.drop_all()
            db.create_all()
            hashed = hash_password('test-only-1234')
            for role,name in [('Officer','office'),('Company','first'),('Company','second')]:
                db.session.add(Account(name=name,email=name+'@example.org',role=role,password=hashed))
            db.session.commit()

    def post(self,c,path,**data):
        with c.session_transaction() as s:
            page = '/' if s.get('uid') else '/login'
        token = re.search(rb'name="csrf_token" value="([^"]+)"',c.get(page).data)[1].decode()
        return c.post(path,data=dict(data,csrf_token=token),follow_redirects=True)

    def login(self,name):
        c=app.test_client()
        response=self.post(c,'/login',email=name+'@example.org',password='test-only-1234')
        self.assertIn(b'Overview',response.data)
        return c

    def test_workflow(self):
        c=app.test_client()
        self.assertEqual(c.post('/register').status_code,400)
        self.post(c,'/register',email='student@example.org',password='test-only-1234',
                  name='Student',usn='ABC123',branch='CSE',cgpa='8',role='Officer')
        s,o,a,b=map(self.login,['student','office','first','second'])
        self.assertEqual(s.get('/?page=Directory').status_code,403)
        for client in [s,o,a]:
            for page in ['Drives','Applications','Announcements','Profile']:
                self.assertEqual(client.get('/?page='+page).status_code,200)
        self.assertIn(b'ABC123',o.get('/?page=Directory').data)
        self.post(o,'/action/notice', body='Placement day')
        self.assertIn(b'Placement day',s.get('/').data)
        for minimum in ['7','9']:
            self.post(a,'/action/drive',title='Engineer',city='Pune',salary='9',minimum=minimum,
                      deadline=str(today()+timedelta(days=1)),branch='All',description='Hiring')
        self.assertEqual(self.post(s,'/action/apply/1').status_code,403)
        self.post(o,'/action/verify/4')
        self.assertEqual(self.post(s,'/action/apply/2').status_code,403)
        self.assertIn(b'Applied',self.post(s,'/action/apply/1').data)
        self.post(s,'/action/apply/1')
        with app.app_context():
            self.assertEqual(Application.query.count(),1)
        self.assertNotIn(b'ABC123',b.get('/?page=Applications').data)
        self.assertEqual(self.post(b,'/action/status/1',status='Selected').status_code,403)
        self.assertEqual(self.post(b,'/action/toggle/1').status_code,403)
        self.post(a,'/action/status/1',status='Interview')
        self.assertIn(b'Interview',s.get('/?page=Applications').data)
        self.post(s,'/action/password',current='test-only-1234',password='new-pass-123456')
        self.assertEqual(s.get('/').status_code,302)
        self.post(o,'/action/access/2')
        self.assertEqual(a.get('/').status_code,302)

if __name__=='__main__':
    unittest.main()
