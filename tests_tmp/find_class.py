path = r'C:\coding_stuff\student-anxiety-SAW\apps\analysis\views.py'
with open(path,'r',encoding='utf-8',errors='ignore') as f:
    s = f.read()
idx = s.find('AssessmentResultView')
if idx>=0:
    end = s.find('\nclass ', idx+1)
    if end==-1: end = len(s)
    print(s[idx:end])
else:
    print('none')
