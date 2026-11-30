"""进程与调度实验。采集逻辑由学生实现，权限及参数边界已提供。"""
from lab_common import result,own_process,integer,duration
import os, platform, time
from pathlib import Path
import psutil
from students.algorithms import JOBS,scheduler


def get_process_tree(limit=50) -> dict:
    """【TODO P1】构造当前真实UID可见进程的父子关系，最多100项。

    data={'nodes':[{'pid':int,'ppid':int,'name':str}], 'omitted':int}。
    以PID/PPID边表示树/森林；父节点可能在用户范围外，不能伪造根进程。
    进程在遍历时可能退出或权限拒绝；快照并不原子，记录遗漏和局限。
    不返回完整命令行、环境或其他用户进程。
    """
    integer(limit,1,100,'limit')
    if platform.system()!='Linux':
        return result('procfs',error='UNSUPPORTED_PLATFORM',limitations=['进程树采集需要Linux /proc'])
    nodes=[]; omitted=0
    for entry in Path('/proc').iterdir():
        if not entry.name.isdigit(): continue
        try:
            p=psutil.Process(int(entry.name)); info=p.as_dict(attrs=['pid','ppid','name','uids'])
            if info['uids'].real != os.getuid(): continue
            if len(nodes)>=limit: omitted+=1; continue
            nodes.append({'pid':info['pid'],'ppid':info['ppid'],'name':info['name'] or ''})
        except (psutil.Error,ProcessLookupError,PermissionError,KeyError): omitted+=1
    return result('procfs',{'nodes':nodes,'omitted':omitted},limitations=['进程快照非原子；遍历期间进程可能退出或权限变化'])


def monitor_context_switches(pid=None,seconds=1) -> dict:
    """【TODO P2】测量采样窗口内的上下文切换计数差与频率。

    无pid：系统全局；data含elapsed_seconds、delta、rate_per_second。
    有pid：同用户进程；delta和rate_per_second按voluntary/involuntary分项。
    频率用实际monotonic区间，不直接用请求秒数；单位count与count/s。
    校验进程退出、PID复用或计数回退，不能返回负数并解释成性能提升。
    不由计数估计单次切换耗时、缓存代价或调度延迟。
    """
    duration(seconds,0.1,5)
    if platform.system()!='Linux': return result('procfs',error='UNSUPPORTED_PLATFORM')
    proc=own_process(pid) if pid is not None else None
    def counts():
        if proc is None:
            vals=Path('/proc/stat').read_text().splitlines()[0].split()[1:]
            return sum(map(int,vals))
        return proc.num_ctx_switches()._asdict()
    a=counts(); t=time.monotonic(); time.sleep(seconds); b=counts(); elapsed=time.monotonic()-t
    if pid is not None:
        if proc.create_time()!=psutil.Process(pid).create_time(): raise ValueError('PID reused during sample')
        delta={k:b[k]-a[k] for k in a}
        if any(v<0 for v in delta.values()): raise ValueError('context switch counter decreased')
        data={'pid':pid,'elapsed_seconds':elapsed,'delta':delta,'rate_per_second':{k:v/elapsed for k,v in delta.items()}}
    else:
        d=b-a
        if d<0: raise ValueError('context switch counter decreased')
        data={'elapsed_seconds':elapsed,'delta':d,'rate_per_second':d/elapsed}
    return result('procfs',data,units={'delta':'count','rate_per_second':'count/s'})


def parse_cpu(line: str) -> list[int]:
    """【TODO P3a】解析/proc/stat总cpu行的前8项整数计数。

    顺序user,nice,system,idle,iowait,irq,softirq,steal；输入不完整应报错。
    guest/guest_nice已包含在其他字段中，不再累加。可用人工短行独立测试。
    """
    parts=line.split()
    if not parts or parts[0]!='cpu' or len(parts)<9: raise ValueError('expected cpu row with at least 8 counters')
    try: values=[int(x) for x in parts[1:9]]
    except ValueError as exc: raise ValueError('CPU counters must be integers') from exc
    if any(x<0 for x in values): raise ValueError('CPU counters must be nonnegative')
    return values


def analyze_scheduling(seconds=1) -> dict:
    """【TODO P3】Linux区间CPU时间比例，平台不支持应返回明确错误。

    读两次/proc/stat总cpu行，调用自己的parse_cpu，保留raw_delta_ticks及total_ticks。
    data加elapsed_seconds和user_percent(含nice)、system_percent(含irq/softirq)、
    idle_percent、iowait_percent、steal_percent；有效样本比例和约100。
    计数回退或零总量应报错。iowait解释有局限，比例不能证明调度策略或延迟。
    """
    duration(seconds,0.1,5)
    if platform.system()!='Linux': return result('procfs',error='UNSUPPORTED_PLATFORM')
    def read(): return parse_cpu(next(x for x in Path('/proc/stat').read_text().splitlines() if x.startswith('cpu ')))
    a=read(); t=time.monotonic(); time.sleep(seconds); b=read(); elapsed=time.monotonic()-t
    ds=[y-x for x,y in zip(a,b)]
    if any(x<0 for x in ds): raise ValueError('CPU counter decreased')
    total=sum(ds)
    if total<=0: raise ValueError('zero CPU tick delta')
    user,nice,system,idle,iowait,irq,softirq,steal=ds
    pct=lambda n:100*n/total
    data={'elapsed_seconds':elapsed,'raw_delta_ticks':ds,'total_ticks':total,'user_percent':pct(user+nice),'system_percent':pct(system+irq+softirq),'idle_percent':pct(idle),'iowait_percent':pct(iowait),'steal_percent':pct(steal)}
    return result('procfs',data,units={'raw_delta_ticks':'ticks','total_ticks':'ticks','percent':'%'},limitations=['iowait在Linux内核中的记账语义有限；CPU比例不能证明调度策略或延迟'])


def get_process_schedstat(pid,seconds=0.2) -> dict:
    """【TODO P4】读取同用户/proc/PID/schedstat的两次区间差。

    data含pid、elapsed_seconds、runtime_ns、runqueue_wait_ns、timeslices、
    schedstats_enabled、mean_runqueue_wait_ns。纳秒计数与timeslice次数分别标单位。
    只有统计明确启用且timeslices差>0才算均值；禁用/未知/无有效样本时为None。
    不启用内核参数，不把None解释为零延迟。检查退出、PID复用与计数回退。
    """
    duration(seconds,0.1,5);proc=own_process(pid)
    if platform.system()!='Linux': return result('procfs',error='UNSUPPORTED_PLATFORM')
    path=Path(f'/proc/{pid}/schedstat')
    def read():
        if proc.create_time()!=psutil.Process(pid).create_time(): raise ValueError('PID reused during sample')
        v=list(map(int,path.read_text().split()[:3]))
        if len(v)!=3: raise ValueError('invalid schedstat')
        return v
    a=read(); t=time.monotonic(); time.sleep(seconds); b=read(); elapsed=time.monotonic()-t
    d=[y-x for x,y in zip(a,b)]
    if any(x<0 for x in d): raise ValueError('schedstat counter decreased')
    enabled=Path('/proc/sys/kernel/sched_schedstats').read_text().strip() if Path('/proc/sys/kernel/sched_schedstats').exists() else None
    mean=d[1]/d[2] if enabled=='1' and d[2]>0 else None
    return result('procfs',{'pid':pid,'elapsed_seconds':elapsed,'runtime_ns':d[0],'runqueue_wait_ns':d[1],'timeslices':d[2],'schedstats_enabled':enabled,'mean_runqueue_wait_ns':mean},units={'runtime_ns':'ns','runqueue_wait_ns':'ns','timeslices':'count','mean_runqueue_wait_ns':'ns/timeslice'},limitations=['schedstat可用性取决于内核配置；空均值不表示零等待'])


def simulate_scheduler(algorithm='RR',quantum=2,jobs=None,boost_interval=20) -> dict:
    """【已提供调用框架】学生实现A2后，由此返回教学模拟；不会修改内核调度。"""
    return result('students.algorithms.scheduler',
                  scheduler(JOBS if jobs is None else jobs,algorithm,quantum,boost_interval),
                  kind='simulation',units={'time':'abstract time units'})
