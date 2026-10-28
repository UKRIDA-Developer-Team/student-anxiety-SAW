import os, django
os.environ['DJANGO_SETTINGS_MODULE'] = 'saw_dss.settings'
django.setup()
from apps.analysis.services import scoring
# Case A
factors = {'study_hours_per_day': 8, 'academic_performance': 72, 'sleep_hours': 5, 'physical_activity': 1, 'financial_stress': 4, 'family_expectation': 5}
symptoms = {'anxiety_score': 14, 'burnout_score': 8, 'stress_level': 8}
weights = {'study_hours_per_day': 0.128, 'academic_performance': 0.103, 'sleep_hours': 0.231, 'physical_activity': 0.154, 'financial_stress': 0.179, 'family_expectation': 0.205}
res = scoring.assess_student(factors, symptoms, weights=weights)
print('A:', round(res['V'],3), round(res['S'],3), res['category'], res['override'])
for d in res['dominant_factors']:
    print('  ', d['factor'])
# Case B
factors = {'study_hours_per_day': 4, 'academic_performance': 85, 'sleep_hours': 8, 'physical_activity': 4, 'financial_stress': 2, 'family_expectation': 3}
symptoms = {'anxiety_score': 5, 'burnout_score': 3, 'stress_level': 4}
res = scoring.assess_student(factors, symptoms, weights=weights)
print('B:', round(res['V'],3), round(res['S'],3), res['category'])
# Case C
factors = {'study_hours_per_day': 10, 'academic_performance': 60, 'sleep_hours': 4, 'physical_activity': 0, 'financial_stress': 5, 'family_expectation': 5}
symptoms = {'anxiety_score': 4, 'burnout_score': 2, 'stress_level': 3}
res = scoring.assess_student(factors, symptoms, weights=weights)
print('C:', round(res['V'],3), round(res['S'],3), res['category'])
# Case D
factors = {'study_hours_per_day': 4, 'academic_performance': 85, 'sleep_hours': 8, 'physical_activity': 4, 'financial_stress': 2, 'family_expectation': 3}
symptoms = {'anxiety_score': 16, 'burnout_score': 3, 'stress_level': 4}
res = scoring.assess_student(factors, symptoms, weights=weights)
print('D:', round(res['V'],3), res['category'], res['override'], res['override_reason'])
