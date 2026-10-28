import os
import sys
sys.path.insert(0, r'C:\coding_stuff\student-anxiety-SAW')
os.environ['DATABASE_URL'] = 'sqlite:///./test_local.db'
os.environ['DJANGO_SETTINGS_MODULE'] = 'saw_dss.settings'
import django
django.setup()

from rest_framework.test import APIRequestFactory
from apps.analysis.views import AssessmentResultView
from django.contrib.sessions.middleware import SessionMiddleware
rf = APIRequestFactory()
req = rf.post('/api/v1/analysis/assess/', {'answers':{'q01':3,'q02':1,'q03':1,'q04':1,'q05':0}}, format='json')
mw = SessionMiddleware(lambda x: None)
mw.process_request(req)
req.session.save()
v = AssessmentResultView()
resp = v.post(req)
print(resp.status_code)
try:
    print(resp.data.get('run_id'))
    print(resp.data.get('category'))
except Exception as e:
    print(e)
