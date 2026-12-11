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
def early_warnings(row, memory_mib, cpu_limit, elapsed_seconds):
    """실습 관측값을 알림 항목으로 바꿉니다. 실제 종료 판단은 별도로 합니다."""
    warnings = []
    if memory_mib and row['rss_kb'] >= memory_mib * 1024 * .8:
        warnings.append('rss>=80%')
    if cpu_limit and row['cpu_percent_one_core'] >= cpu_limit:
        warnings.append('cpu-threshold')
    wait_channels = row['wait_channels'].split('|')
    if elapsed_seconds >= 10 and sum('futex' in item for item in wait_channels) >= 2:
        warnings.append('possible-thread-stall')
    return warnings

def main():
    p=argparse.ArgumentParser();p.add_argument('pid',type=int);p.add_argument('--seconds',type=int,default=30);p.add_argument('--out',type=Path,required=True)
    # Early warning is output-only; the observer does not change the target.
    p.add_argument('--warn-memory-mib', type=int, default=0, help='RSS가 설정값 80%%에 도달하면 경고')
    p.add_argument('--warn-cpu-percent', type=float, default=0, help='1코어 기준 CPU%% 경고')
    a = p.parse_args()
    if a.warn_memory_mib < 0 or not 0 <= a.warn_cpu_percent <= 100:
        p.error('경고 한도를 확인해주세요.')
    if not Path('/etc/codyssey-lab-id').exists():p.error('전용 컨테이너에서만 사용하세요.')
    if not 2<=a.seconds<=180:p.error('관찰 시간은 2~180초입니다.')
    proc=Path('/proc')/str(a.pid)
    if proc.stat().st_uid!=os.getuid():p.error('현재 일반 계정이 소유한 앱 PID만 관찰합니다.')
    args=(proc/'cmdline').read_bytes().replace(b'\0',b' ').decode(errors='replace')
    if 'agent-leak-app' not in args:p.error('공식 agent-leak-app 프로세스인지 확인해주세요.')
    previous=None
    with a.out.open('x',encoding='utf-8',newline='') as stream:
        writer=csv.DictWriter(stream,fieldnames=['time','pid','rss_kb','threads','ticks','cpu_percent_one_core','wait_channels']);writer.writeheader()
        start = time.monotonic()
        end = start + a.seconds
        consecutive = {}
        emitted = set()
        while time.monotonic()<end:
            try:row=snapshot(a.pid)
            except FileNotFoundError:print('앱이 종료됐습니다. 제공 앱 로그와 마지막 관측을 함께 확인하세요.');break
            cpu=0.0 if previous is None else 100*(row['ticks']-previous['ticks'])/os.sysconf('SC_CLK_TCK')/(row['time']-previous['time'])
            row['cpu_percent_one_core'] = round(cpu, 2)
            writer.writerow(row)
            stream.flush()
            previous = row
            active = early_warnings(row, a.warn_memory_mib, a.warn_cpu_percent, time.monotonic() - start)
            consecutive = {warning: consecutive.get(warning, 0) + 1 for warning in active}
            emitted.intersection_update(active)
            for warning, count in consecutive.items():
                if count >= 3 and warning not in emitted:
                    print(f"OBS_WARN {warning} pid={a.pid} rss_kib={row['rss_kb']} cpu_pct={row['cpu_percent_one_core']} time={row['time']:.3f}")
                    emitted.add(warning)
            time.sleep(1)
    print('관찰 기록 저장:',a.out)
if __name__=='__main__':main()
