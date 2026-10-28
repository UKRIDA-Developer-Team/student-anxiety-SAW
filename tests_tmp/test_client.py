import os, sys
sys.path.insert(0, '.')
os.environ['DATABASE_URL'] = 'sqlite:///./test_local.db'
os.environ['DJANGO_SETTINGS_MODULE'] = 'saw_dss.settings'
import django
django.setup()
from django.test import Client
import json
c = Client()
resp = c.post('/api/v1/analysis/assess/', json.dumps({'answers':{'q01':3,'q02':1,'q03':1,'q04':1,'q05':0}}), content_type='application/json')
print(resp.status_code)
try:
    d = json.loads(resp.content)
    print(d.get('run_id'))
    print(d.get('category'))
    print(d.get('redirect_url'))
except Exception as e:
    print(e)
    print(resp.content[:200])
