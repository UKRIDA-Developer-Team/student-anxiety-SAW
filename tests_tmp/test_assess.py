from django.test import RequestFactory
from django.contrib.sessions.middleware import SessionMiddleware
from apps.analysis.views import AssessmentResultView
from apps.core.models import QuestionSection, Question

rf = RequestFactory()
req = rf.post('/api/v1/analysis/assess/', {'answers':{'q01':3,'q02':1,'q03':1,'q04':1,'q05':0}}, content_type='application/json')
mw = SessionMiddleware(lambda x: None)
mw.process_request(req)
req.session.save()
v = AssessmentResultView()
resp = v.post(req)
print(resp.status_code)
print(resp.data.get('run_id'))
