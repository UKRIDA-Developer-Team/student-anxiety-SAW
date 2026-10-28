path = r'C:\coding_stuff\student-anxiety-SAW\apps\analysis\views.py'
s = open(path,encoding='utf-8').read()
start = s.find('class AssessmentResultView')
end = s.find('\nclass ', start+1)
old = s[start:end]
new = '''class AssessmentResultView(APIView):
    """POST /api/v1/analysis/assess/ - assess student using Opsi B model."""
    permission_classes = [AllowAny]

    def post(self, request, *args, **kwargs):
        data = request.data or {}
        try:
            answers = data.get("answers") if isinstance(data, dict) else None
            if isinstance(answers, dict) and answers:
                from apps.core.models import Question

                factors = {}
                symptoms = {}
                for code, value in answers.items():
                    try:
                        q = Question.objects.filter(code=str(code), is_active=True).first()
                        if not q:
                            continue
                        val = float(value)
                        if q.question_type == "symptom":
                            key = (q.factor_key or q.code).lower()
                            if "anxiety" in key:
                                symptoms["anxiety_score"] = val
                            elif "burnout" in key:
                                symptoms["burnout_score"] = val
                            elif "stress" in key:
                                symptoms["stress_level"] = val
                            else:
                                symptoms[key] = val
                        else:
                            key = q.factor_key or code
                            factors[key] = val
                    except Exception:
                        continue
                mapped = {"factors": factors, "symptoms": symptoms}
                result = scoring.assess_student(**mapped)
            else:
                result = scoring.assess_student(data)

            import uuid

            run_id = uuid.uuid4()
            try:
                request.session[f"assessment_result_{run_id}"] = result
                request.session.modified = True
            except Exception:
                pass
            result_out = dict(result)
            result_out["run_id"] = str(run_id)
            result_out["redirect_url"] = f"/result/{run_id}/"
            return Response(result_out, status=status.HTTP_200_OK)
        except Exception as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)


'''
s2 = s[:start] + new + s[end:]
open(path,'w',encoding='utf-8').write(s2)
print('done')
