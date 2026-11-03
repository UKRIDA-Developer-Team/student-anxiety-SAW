# Try to find fixed ranges that give V ~ 0.75 for case A
weights = {'study_hours_per_day': 0.128, 'academic_performance': 0.103, 'sleep_hours': 0.231, 'physical_activity': 0.154, 'financial_stress': 0.179, 'family_expectation': 0.205}
# Case A
vals = {'study_hours_per_day': 8, 'academic_performance': 72, 'sleep_hours': 5, 'physical_activity': 1, 'financial_stress': 4, 'family_expectation': 5}
# Try common ranges
# study 0-24 or 0-16, academic 0-100, sleep 0-12, physical 0-7 or 0-10, financial 1-5, family 1-5
ranges = [
    # guess 1
    {'study_hours_per_day': (0,12), 'academic_performance': (0,100), 'sleep_hours': (0,12), 'physical_activity': (0,7), 'financial_stress': (1,5), 'family_expectation': (1,5)},
    {'study_hours_per_day': (0,16), 'academic_performance': (0,100), 'sleep_hours': (0,10), 'physical_activity': (0,10), 'financial_stress': (1,5), 'family_expectation': (1,5)},
    {'study_hours_per_day': (0,24), 'academic_performance': (0,100), 'sleep_hours': (0,12), 'physical_activity': (0,7), 'financial_stress': (0,5), 'family_expectation': (0,5)},
]
dirs = {'study_hours_per_day': 'benefit', 'academic_performance': 'cost', 'sleep_hours': 'cost', 'physical_activity': 'cost', 'financial_stress': 'benefit', 'family_expectation': 'benefit'}
for r in ranges:
    V = 0
    for k,v in vals.items():
        mn,mx = r[k]
        if dirs[k] == 'benefit':
            rn = (v-mn)/(mx-mn) if mx!=mn else 0
        else:
            rn = (mx-v)/(mx-mn) if mx!=mn else 0
        if rn < 0: rn = 0
        if rn > 1: rn = 1
        V += weights[k]*rn
    print(V, r)
