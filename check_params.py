import os, django
os.environ['DJANGO_SETTINGS_MODULE'] = 'saw_dss.settings'
os.environ['DATABASE_URL'] = 'sqlite:///test.db'
django.setup()
from apps.analysis.services import parameters
params = parameters.get_active_parameters(force_refresh=True)
print(params['version'], params['warnings'])
