"""격리 컨테이너에서 공식 바이너리의 로그와 OS 지표만 수집한다."""
import os,sys,time,signal,subprocess,json
from pathlib import Path
assert Path('/etc/codyssey-lab-id').read_text().strip()=='codyssey-isolated-lab-20261211'
assert os.getuid()!=0
name,mem,cpu,multi,seconds=sys.argv[1:];seconds=int(seconds)
assert 2<=seconds<=180 and name.replace('-','').isalnum()
out=Path('/srv/agent-app/diagnosis')/name;out.mkdir(exist_ok=False)
env=os.environ.copy();env.update(AGENT_HOME='/srv/agent-app',AGENT_PORT='15034',AGENT_UPLOAD_DIR='/srv/agent-app/upload_files',AGENT_KEY_PATH='/srv/agent-app/api_keys',AGENT_LOG_DIR='/var/log/agent-app',MEMORY_LIMIT=mem,CPU_MAX_OCCUPY=cpu,MULTI_THREAD_ENABLE=multi)
with (out/'app.log').open('w') as log:
    app=subprocess.Popen(['/srv/agent-app/agent-leak-app'],env=env,stdout=log,stderr=subprocess.STDOUT,start_new_session=True)
    begin=time.monotonic();observer=None;top_process=None;top_stream=None;target=app.pid
    try:
        time.sleep(1)
        children=Path(f'/proc/{app.pid}/task/{app.pid}/children')
        if children.exists() and children.read_text().strip():target=int(children.read_text().split()[0])
        if 'cpu' in name:
            top_stream=(out/'top.txt').open('w')
            top_process=subprocess.Popen(['top','-H','-b','-d','0.1','-p',str(target)],stdout=top_stream,stderr=subprocess.STDOUT)
        with (out/'observer.log').open('w') as obs,(out/'ps.txt').open('w') as ps:
            if Path(f'/proc/{target}').exists():observer=subprocess.Popen(['/srv/agent-app/diagnosis/monitor.sh',str(target),str(seconds),str(out/'usage.csv')],stdout=obs,stderr=subprocess.STDOUT)
            while time.monotonic()-begin<seconds and app.poll() is None:
                ps.write(time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime())+'\n');ps.flush()
                subprocess.run(['ps','-L','-p',str(target),'-o','pid,ppid,tid,stat,pcpu,rss,wchan:24,args'],stdout=ps,stderr=ps)
                time.sleep(1)
            natural_code=app.poll();elapsed=time.monotonic()-begin
            if observer is not None and observer.poll() is None:
                observer.terminate();observer.wait(timeout=4)
        result=dict(name=name,MEMORY_LIMIT=int(mem),CPU_MAX_OCCUPY=int(cpu),MULTI_THREAD_ENABLE=multi,parent_pid=app.pid,observed_pid=target,elapsed_seconds=round(elapsed,2),natural_exit=natural_code,observation_limit=seconds,ended_by_observer=natural_code is None)
        (out/'result.json').write_text(json.dumps(result,indent=2)+'\n')
        print(json.dumps(result),flush=True)
    finally:
        try:os.killpg(app.pid,signal.SIGTERM)
        except ProcessLookupError:pass
        try:app.wait(timeout=3)
        except subprocess.TimeoutExpired:
            os.killpg(app.pid,signal.SIGKILL);app.wait(timeout=3)
        if observer and observer.poll() is None:observer.terminate();observer.wait(timeout=4)
        if top_process and top_process.poll() is None:top_process.terminate();top_process.wait(timeout=4)
        if top_stream:top_stream.close()
