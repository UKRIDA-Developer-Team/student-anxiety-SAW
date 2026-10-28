from apps.analysis.services import scoring
import csv

cases = []
with open('static/dataset_example.csv') as f:
    reader = csv.DictReader(f)
    for i, row in enumerate(reader):
        if i < 5:
            data = {
                'study_hours_per_day': float(row['study_hours_per_day']),
                'academic_performance': float(row['academic_performance']),
                'sleep_hours': float(row['sleep_hours']),
                'physical_activity': float(row['physical_activity']),
                'financial_stress': float(row['financial_stress']),
                'family_expectation': float(row['family_expectation']),
                'anxiety_score': float(row['anxiety_score']),
                'burnout_score': float(row['burnout_score']),
                'stress_level': float(row['stress_level']),
            }
            res = scoring.assess_student(data)
            print(i, res['V'], res['S'], res['category'], res['override'], res['override_reason'])
        else:
            break
