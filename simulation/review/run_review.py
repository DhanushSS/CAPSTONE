"""Local check, interactive Google sign-in or one prompt-only Gemini review through Antigravity."""
import argparse,json,os,re,shutil,subprocess,sys,tempfile
from datetime import datetime,timezone
from pathlib import Path
ROOT=Path(__file__).resolve().parent
def check_examples():
    sys.path.insert(0,str(ROOT/'reference'))
    from position import Observation
    from exclude import classify
    from compare import compare
    cases=json.loads((ROOT/'fixtures.json').read_text())
    verdicts={}
    for k,rows in cases.items():
        x=[Observation(q['local'],q['radio'],q['reference'],q['track_x'],q['packet_x'],'?') for q in rows]
        y=[(q['track_y'],q['packet_y']) for q in rows]
        verdicts[k]=classify('unknown',x,y,3600000)[1]
    record=compare(verdicts)
    if record['different_ids']:raise RuntimeError('Local reproduction failed')
    print('Local sample replay matched',record['matching'],'of',record['total'],'saved decisions. No external reviewer was used for this check.')
def signed_in(agy):
    return subprocess.run([agy,'login','--status'],capture_output=True,timeout=25).returncode==0
def invocation(agy,model):
    if not re.fullmatch(r'gemini[-._A-Za-z0-9]+',model,flags=re.I):raise ValueError('Choose an exact Gemini ID from agy models.')
    return [agy,'--no-server','--sandbox','--mode','plan','--disable-slash-commands',
            '--print-timeout','180s','--output-format','json','--model',model,'-p',(ROOT/'QUESTION.md').read_text(encoding='utf-8')]
def parse(raw):
    result=json.loads(raw)
    response=result.get('response')
    if result.get('status')!='SUCCESS' or not isinstance(response,str) or len(response.strip())<80:
        raise ValueError('No complete review received.')
    return response.strip()
def send(agy,model):
    command=invocation(agy,model)
    with tempfile.TemporaryDirectory(prefix='vt-review-') as isolated:
        job=subprocess.run(command,capture_output=True,text=True,cwd=isolated,timeout=220,stdin=subprocess.DEVNULL)
    if job.returncode!=0:raise RuntimeError('Review could not run. Check agy login --status, model availability and quota.')
    report=parse(job.stdout)
    destination=ROOT/'responses';destination.mkdir(exist_ok=True)
    now=datetime.now(timezone.utc)
    path=destination/('review-'+now.strftime('%Y%m%dT%H%M%S%fZ')+'.txt')
    with path.open('x',encoding='utf8') as f:
        f.write('External model response | requested model '+model+' | '+now.isoformat()+'\n\n'+report+'\n')
    print('Review saved in',path)
    print('Treat the response as feedback. No suggested changes have been applied.')
def main():
    a=argparse.ArgumentParser(description=__doc__)
    m=a.add_mutually_exclusive_group()
    m.add_argument('--login',action='store_true',help='start the official interactive Google sign-in')
    m.add_argument('--models',action='store_true',help='list the models available on this signed-in account')
    m.add_argument('--send',metavar='GEMINI_ID',help='send only the review question with the specified Gemini model')
    m.add_argument('--local',action='store_true',help='run the local check only')
    args=a.parse_args()
    check_examples()
    if args.local:return 0
    agy=shutil.which('agy')
    if not agy:
        print('No agy executable on PATH. For the IDE open this review folder in Antigravity. For the CLI see the official quickstart in README.md.')
        return 2
    print('Antigravity CLI',subprocess.check_output([agy,'--version'],text=True,timeout=20).strip())
    if args.login:return subprocess.call([agy,'login'])
    if not signed_in(agy):
        print('Google sign-in needed on this device. Run python3 run_review.py --login in a terminal. No question was sent.')
        return 3
    print('Signed in. Use an existing account allowance. Check quota first.')
    if args.models:return subprocess.call([agy,'models'])
    if args.send:send(agy,args.send)
    return 0
if __name__=='__main__':
    try:sys.exit(main())
    except (OSError,ValueError,RuntimeError,subprocess.SubprocessError) as e:
        print('Review stopped. Check the local CLI settings and sign-in. If a request timed out, inspect activity before retrying.',type(e).__name__)
        sys.exit(4)
