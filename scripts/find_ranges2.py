weights = {'study_hours_per_day': 0.128, 'academic_performance': 0.103, 'sleep_hours': 0.231, 'physical_activity': 0.154, 'financial_stress': 0.179, 'family_expectation': 0.205}
vals = {'study_hours_per_day': 8, 'academic_performance': 72, 'sleep_hours': 5, 'physical_activity': 1, 'financial_stress': 4, 'family_expectation': 5}
dirs = {'study_hours_per_day': 'benefit', 'academic_performance': 'cost', 'sleep_hours': 'cost', 'physical_activity': 'cost', 'financial_stress': 'benefit', 'family_expectation': 'benefit'}
# Try to match: V~0.75, dominant order family_expectation, sleep_hours, financial_stress (physical_activity also dominant but outside top 3?)
# Plan says: "Pada kasus A, faktor dominan berurutan: family_expectation, sleep_hours, financial_stress (physical_activity ikut dominan tetapi di luar 3 teratas)."
# Dominant means r >= 0.70
r = {'study_hours_per_day': (0,10), 'academic_performance': (0,100), 'sleep_hours': (0,6), 'physical_activity': (0,5), 'financial_stress': (0,5), 'family_expectation': (0,5)}
V = 0; res = []
for k,v in vals.items():
    mn,mx = r[k]
    if dirs[k] == 'benefit': rn = (v-mn)/(mx-mn) if mx!=mn else 0
    else: rn = (mx-v)/(mx-mn) if mx!=mn else 0
    rn = max(0,min(1,rn)); c = weights[k]*rn
    res.append((k,rn,c)); V+=c
res.sort(key=lambda x:x[2],reverse=True)
print('V=',V)
for x in res: 
    print(x[0], x[1], x[2], 'dom' if x[1]>=0.7 else '')
