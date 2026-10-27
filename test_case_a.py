import os, django
os.environ['DJANGO_SETTINGS_MODULE'] = 'saw_dss.settings'
django.setup()
from apps.analysis.services import scoring
factors = {'study_hours_per_day': 8, 'academic_performance': 72, 'sleep_hours': 5, 'physical_activity': 1, 'financial_stress': 4, 'family_expectation': 5}
symptoms = {'anxiety_score': 14, 'burnout_score': 8, 'stress_level': 8}
weights = {'study_hours_per_day': 0.128, 'academic_performance': 0.103, 'sleep_hours': 0.231, 'physical_activity': 0.154, 'financial_stress': 0.179, 'family_expectation': 0.205}
res = scoring.assess_student(factors, symptoms, weights=weights)
print('V:', res['V'], 'S:', res['S'], 'cat:', res['category'])
for d in res['dominant_factors']:
    print(d['factor'], 'r=', d['r'], 'contrib=', d['contribution'])
