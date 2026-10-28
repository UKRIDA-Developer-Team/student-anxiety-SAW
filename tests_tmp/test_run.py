import os, sys
sys.path.insert(0, '.')
os.environ['DATABASE_URL'] = 'sqlite:///./test_local.db'
os.environ['DJANGO_SETTINGS_MODULE'] = 'saw_dss.settings'
import django
django.setup()

from rest_framework.test import APIRequestFactory
from rest_framework.request import Request
from apps.analysis.views import AssessmentResultView
from django.contrib.sessions.middleware import SessionMiddleware
rf = APIRequestFactory()
req = rf.post('/api/v1/analysis/assess/', {'answers':{'q01':3,'q02':1,'q03':1,'q04':1,'q05':0}}, format='json')
r = Request(req)
mw = SessionMiddleware(lambda x: None)
mw.process_request(r._request)
r._request.session.save()
v = AssessmentResultView()
resp = v.post(r)
print(resp.status_code)
try:
    print(resp.data.get('run_id'))
    print(resp.data.get('category'))
    print(resp.data.get('decision'))
except Exception as e:
    print(e)
    import traceback
    traceback.print_exc()
