"""제공 앱을 수정·역분석하지 않고 현재 사용자 소유 PID의 /proc 지표만 관찰."""
import argparse,csv,os,time
from pathlib import Path

def snapshot(pid):
    base=Path('/proc')/str(pid)
    status={}
    for line in (base/'status').read_text().splitlines():
        key,_,value=line.partition(':');status[key]=value.strip()
    stat=(base/'stat').read_text();tail=stat[stat.rfind(')')+2:].split()
    # tail[0]은 field 3 state, utime/stime은 field 14/15.
    ticks=int(tail[11])+int(tail[12]);threads=[]
    for task in (base/'task').iterdir():
        try:threads.append(task.name+':'+(task/'wchan').read_text().strip())
        except FileNotFoundError:pass
    return {'time':time.time(),'pid':pid,'rss_kb':int(status.get('VmRSS','0 kB').split()[0]),'threads':status['Threads'],'ticks':ticks,'wait_channels':'|'.join(threads)}
def main():
    p=argparse.ArgumentParser();p.add_argument('pid',type=int);p.add_argument('--seconds',type=int,default=30);p.add_argument('--out',type=Path,required=True);a=p.parse_args()
    if not Path('/etc/codyssey-lab-id').exists():p.error('전용 컨테이너에서만 사용하세요.')
    if not 2<=a.seconds<=180:p.error('관찰 시간은 2~180초입니다.')
    proc=Path('/proc')/str(a.pid)
    if proc.stat().st_uid!=os.getuid():p.error('현재 일반 계정이 소유한 앱 PID만 관찰합니다.')
    args=(proc/'cmdline').read_bytes().replace(b'\0',b' ').decode(errors='replace')
    if 'agent-leak-app' not in args:p.error('공식 agent-leak-app 프로세스인지 확인해주세요.')
    previous=None
    with a.out.open('x',encoding='utf-8',newline='') as stream:
        writer=csv.DictWriter(stream,fieldnames=['time','pid','rss_kb','threads','ticks','cpu_percent_one_core','wait_channels']);writer.writeheader()
        end=time.monotonic()+a.seconds
        while time.monotonic()<end:
            try:row=snapshot(a.pid)
            except FileNotFoundError:print('앱이 종료됐습니다. 제공 앱 로그와 마지막 관측을 함께 확인하세요.');break
            cpu=0.0 if previous is None else 100*(row['ticks']-previous['ticks'])/os.sysconf('SC_CLK_TCK')/(row['time']-previous['time'])
            row['cpu_percent_one_core']=round(cpu,2);writer.writerow(row);stream.flush();previous=row;time.sleep(1)
    print('관찰 기록 저장:',a.out)
if __name__=='__main__':main()
