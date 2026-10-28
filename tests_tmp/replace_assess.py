path = r'C:\coding_stuff\student-anxiety-SAW\apps\analysis\views.py'
with open(path, encoding='utf-8') as f:
    content = f.read()

old = """class AssessmentResultView(APIView):
    """POST /api/v1/analysis/assess/ \ufffd?\ufffd? assess student using Opsi B model."""
    permission_classes = [AllowAny]

    def post(self, request, *args, **kwargs):
        data = request.data or {}
        try:
            result = scoring.assess_student(data)
            return Response(result, status=status.HTTP_200_OK)
        except Exception as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)"""

new = """class AssessmentResultView(APIView):
    """POST /api/v1/analysis/assess/ \u2014 assess student using Opsi B model."""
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
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)"""

if old in content:
    content2 = content.replace(old, new)
    with open(path, 'w', encoding='utf-8') as f:
        f.write(content2)
    print('replaced')
else:
    print('not found')
