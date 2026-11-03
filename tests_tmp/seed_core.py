from apps.core.models import QuestionSection, Question, QuestionOption

s1,_ = QuestionSection.objects.get_or_create(code='section_01', defaults={'title':'Section 01','description':'Durasi Tidur','order':1})
q1,_ = Question.objects.get_or_create(code='q01', defaults={'section':s1,'text':'Berapa rata-rata durasi tidur Anda setiap malam?','hint':'Dihitung saat benar-benar terlelap hingga pagi.','order':1,'factor_key':'sleep_hours','question_type':'factor'})
for code,label,val,ord in [('A','< 5 jam',3,0),('B','5-6 jam',2,1),('C','7-8 jam',0,2),('D','> 9 jam',1,3)]:
    QuestionOption.objects.get_or_create(question=q1, code=code, defaults={'label':label,'value':val,'order':ord})

s2,_ = QuestionSection.objects.get_or_create(code='section_02', defaults={'title':'Section 02','description':'Latensi Tidur','order':2})
q2,_ = Question.objects.get_or_create(code='q02', defaults={'section':s2,'text':'Berapa lama waktu yang Anda butuhkan untuk mulai tidur?','hint':'Indikator latensi permulaan tidur (Sleep Onset Latency).','order':1,'factor_key':'sleep_hours','question_type':'factor'})
for code,label,val,ord in [('A','< 15 menit',0,0),('B','15-30 mnt',1,1),('C','30-60 mnt',2,2),('D','> 1 jam',3,3)]:
    QuestionOption.objects.get_or_create(question=q2, code=code, defaults={'label':label,'value':val,'order':ord})

s3,_ = QuestionSection.objects.get_or_create(code='section_03', defaults={'title':'Section 03','description':'Gangguan Tidur','order':3})
q3,_ = Question.objects.get_or_create(code='q03', defaults={'section':s3,'text':'Seberapa sering Anda terbangun di tengah malam?','hint':'Termasuk ke kamar kecil, mimpi buruk, atau tanpa sebab.','order':1,'factor_key':'sleep_hours','question_type':'factor'})
for code,label,val,ord in [('A','Tdk pernah',0,0),('B','1 kali',1,1),('C','2-3 kali',2,2),('D','> 3 kali',3,3)]:
    QuestionOption.objects.get_or_create(question=q3, code=code, defaults={'label':label,'value':val,'order':ord})

s4,_ = QuestionSection.objects.get_or_create(code='section_04', defaults={'title':'Section 04','description':'Kebugaran Pagi','order':4})
q4,_ = Question.objects.get_or_create(code='q04', defaults={'section':s4,'text':'Bagaimana perasaan tubuh Anda saat bangun pagi?','hint':'Kondisi energi fisik dan kejernihan pikiran 30 menit awal bangun.','order':1,'factor_key':'physical_activity','question_type':'factor'})
for code,label,val,ord in [('A','Segar bugar',0,0),('B','Cukup baik',1,1),('C','Masih lelah',2,2),('D','Pusing lemas',3,3)]:
    QuestionOption.objects.get_or_create(question=q4, code=code, defaults={'label':label,'value':val,'order':ord})

s5,_ = QuestionSection.objects.get_or_create(code='section_05', defaults={'title':'Section 05','description':'Higienitas Layar','order':5})
q5,_ = Question.objects.get_or_create(code='q05', defaults={'section':s5,'text':'Apakah Anda sering menggunakan layar sebelum tidur?','hint':'Paparan layar menyala menghambat pelepasan melatonin tubuh.','order':1,'factor_key':'study_hours_per_day','question_type':'factor'})
for code,label,val,ord in [('A','Tdk pernah',0,0),('B','Jarang <15m',1,1),('C','Sering 30-60m',2,2),('D','Selalu terlelap',3,3)]:
    QuestionOption.objects.get_or_create(question=q5, code=code, defaults={'label':label,'value':val,'order':ord})

print(Question.objects.count())
