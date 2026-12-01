"""学生算法实现区：只提供契约、输入样例和约束，不含完整算法答案。"""
from lab_common import integer,StudentTaskPending

REFERENCE=[7,0,1,2,0,3,0,4,2,3,0,3,2]
JOBS=[dict(id='A',arrival=0,burst=5),dict(id='B',arrival=1,burst=3),dict(id='C',arrival=2,burst=1)]
DISK_OPS=[('create','A',8),('create','B',5),('create','C',6),('delete','B',0),('create','D',7)]


def page_replace(pages,frames=3,algorithm='FIFO',seed=42) -> dict:
    """【TODO A1】页面置换教学模拟，纯函数，不读真实内存、不改内核。

    基础FIFO/LRU/CLOCK/OPT；进阶RANDOM/SECOND_CHANCE/HYBRID按课程要求实现。
    若暂未实现某策略，必须继续抛StudentTaskPending，勿假借其他算法的结果。
    输入1..128页号(0..4095)，frames=1..16；bool不可作为整数；固定seed。
    输出至少：algorithm、selected_algorithm、seed、frame_count、faults、fault_rate、
    log、assumptions。log每步含step(从1)、page、hit、evicted(无则None)、frames。
    CLOCK/SECOND_CHANCE另保留reference_bits、hand、cleared_slots以支持推演。
    空闲页框先填充，命中不增加faults；fault_rate=缺页次数/引用长度。
    边界：单页框、全重复、淘汰页号0、同优先级、非法算法、局部随机源。
    OPT可预知未来，须说明假设；HYBRID启发式自行定义规则，不能宣称总更优。
    提示：先手算短序列并保存逐步状态，再写策略；不要只返回一个缺页总数。
    """
    integer(frames,1,16,'frames');integer(seed,0,2**32-1,'seed')
    # TODO：输入校验、策略状态与每次引用的轨迹。可分阶段完成各算法。

    """参数检验"""
    if not isinstance(pages, list):
        raise ValueError("pages must be a list")
    if not 1 <= len(pages) <= 128:
        raise ValueError("pages length must be between 1 and 128")
    for page in pages:
        if isinstance(page, bool) or not isinstance(page, int):
            raise ValueError("each page must be an integer")
        if not 0 <= page <= 4095:
            raise ValueError("ecah page must be between 0 and 4095")
    if not isinstance(algorithm, str):
        raise ValueError("algorithm must be a string")
    algorithm = algorithm.upper()
    supported = ("FIFO", "LRU", "CLOCK", "OPT")
    if algorithm not in supported:
        if algorithm in ("RANDOM", "SECOND_CHANCE", "HYBRID"):
            raise StudentTaskPending("A1", "students/algorithm.py:page_replace")
        raise ValueError("unsupported algorithm")
    
    """ """
    frame_list = [None] * frames
    faults = 0
    log = []

    fifo_pointer = 0

    last_used = {}

    reference_bits = [0] * frames
    hand = 0

    for index, page in enumerate(pages):
        hit = page in frame_list
        evicted = None
        cleared_slots = []

        if hit:
            slot = frame_list.index(page)
            if algorithm == "LRU":
                last_used[page] = index
            if algorithm == "ClOCK":
                reference_bits[slot] = 1
        else:
            faults += 1
            if None in frame_list:
                slot = frame_list.index(None)
            else:
                if algorithm == "FIFO":
                    slot = fifo_pointer
                    fifo_pointer = (fifo_pointer + 1) % frames
                elif algorithm == "LRU":
                    slot = min(range(frames), key=lambda i: last_used[frame_list[i]])
                elif algorithm == "OPT":
                    def next_use(slot_index):
                        old_page = frame_list[slot_index]
                        try:
                            return pages.index(old_page, index + 1)
                        except ValueError:
                            return float("inf")
                    slot = max(range(frames), key=next_use)
                elif algorithm == "CLOCK":
                    while reference_bits[hand] == 1:
                        reference_bits[hand] = 0
                        cleared_slots.append(hand)
                        hand = (hand + 1) % frames
                    slot = hand
                    hand = (hand + 1) % frames

                evicted = frame_list[slot]
                if algorithm == "LRU":
                    del last_used[evicted]
            """挑选受害者"""
            frame_list[slot] = page
            if algorithm == "LRU":
                last_used[page] = index
            if algorithm == "CLOCK":
                reference_bits[slot] = 1

        step_record = {
            "step": index + 1,
            "page": page,
            "hit": hit,
            "evicted": evicted,
            "frames": frame_list.copy()
        }
        if algorithm == "CLOCK":
            step_record["reference_bits"] = reference_bits.copy()
            step_record["hand"] = hand
            step_record["cleared_slots"] = cleared_slots
        log.append(step_record)
    
    fault_rate = faults / len(pages)
    return {
        "algorithm": algorithm,
        "selected_algorithm": algorithm,
        "seed": seed,
        "frame_count": frames,
        "faults": faults,
        "fault_rate": fault_rate,
        "log": log,
        "assumptions": [
            "这是页面置换教学模拟，不读取真实物理内存。",
            "OPT假设能够预知未来页面访问序列。",
            "CLOCK使用引用位和循环指针选择淘汰页面。"
        ]
    }



    #raise StudentTaskPending('A1','students/algorithms.py:page_replace')


def scheduler(jobs,algorithm='RR',quantum=2,boost_interval=20) -> dict:
    """【TODO A2】单CPU离散tick调度：FCFS/SJF/RR基础，MLFQ进阶。

    jobs为1..12字典，每项id(唯一、1..12字符、禁用IDLE)、arrival(0..50)、
    burst或bursts二选一。bursts是奇数长度1..9的CPU/IO交替列表，每项1..30，
    每任务总量<=90。priority(0/1/2)为MLFQ初始级，默认0。
    SJF在已到达就绪任务中选下一段CPU最短，采用非抢占；不能先运行未来任务。
    RR边界先处理新到达/IO完成，再放回时间片用尽任务；保留稳定输入顺序。
    MLFQ进阶规则：q/2q/4q三级、耗尽配额降级、高优先级抢占、周期提升，
    boost_interval=0关闭提升；IO返回配额规则须明确，与自己的报告保持一致。
    输出algorithm、timeline([{id,start,end}])、jobs逐任务指标、events、
    mean_waiting、mean_response、mean_turnaround、cpu_utilization、assumptions。
    每任务含completion/turnaround/waiting/response/cpu_time/io_time/max_ready_wait。
    响应=首次运行-到达；周转=完成-到达；等待不含IO；周转=等待+CPU+IO。
    无就绪任务记录IDLE；固定模拟上限避免无限循环。只比较有限输入，不证明无饥饿。
    """
    integer(quantum,1,10,'quantum');integer(boost_interval,0,100,'boost_interval')
    import copy
    if not isinstance(jobs,list) or not 1<=len(jobs)<=12: raise ValueError('jobs must contain 1..12 jobs')
    normalized=[]; ids=set()
    for j in jobs:
        if not isinstance(j,dict): raise ValueError('each job must be a dict')
        jid=j.get('id'); arr=j.get('arrival')
        if not isinstance(jid,str) or not 1<=len(jid)<=12 or jid.upper()=='IDLE' or jid in ids: raise ValueError('job id must be unique, 1..12 chars, and not IDLE')
        ids.add(jid)
        if type(arr) is not int or not 0<=arr<=50: raise ValueError('arrival must be integer 0..50')
        if ('burst' in j)==('bursts' in j): raise ValueError('provide exactly one of burst or bursts')
        seq=j.get('bursts',[j.get('burst')])
        if not isinstance(seq,list) or not 1<=len(seq)<=9 or len(seq)%2!=1 or any(type(x)is not int or not 1<=x<=30 for x in seq): raise ValueError('bursts must be odd-length list of integers 1..30')
        if sum(seq[::2])>90: raise ValueError('total CPU burst must be <=90')
        pr=j.get('priority',0)
        if type(pr)is not int or pr not in (0,1,2): raise ValueError('priority must be 0, 1, or 2')
        normalized.append({'id':jid,'arrival':arr,'bursts':seq,'priority':pr,'order':len(normalized)})
    algorithm=algorithm.upper()
    if algorithm not in ('FCFS','SJF','RR','MLFQ'): raise ValueError('unsupported algorithm')
    if algorithm=='MLFQ':
        # This implementation explicitly uses fixed levels, RR quanta q/2q/4q,
        # strict higher-level preemption, and boosts all ready/running jobs periodically.
        levels=[[] for _ in range(3)]; rem={j['id']:j['bursts'][0] for j in normalized}
        idx={j['id']:0 for j in normalized}; quant={j['id']:quantum*(2**j['priority']) for j in normalized}
        pri={j['id']:j['priority'] for j in normalized}; run_left=0
    else: levels=None
    state={j['id']:{'cpu_time':0,'io_time':sum(j['bursts'][1::2]),'waiting':0,'response':None,'completion':None,'max_ready_wait':0,'ready_since':None,'burst_index':0,'remaining':j['bursts'][0]} for j in normalized}
    pending=sorted(normalized,key=lambda j:(j['arrival'],j['order'])); ready=[]; blocked=[]; timeline=[]; events=[]; current=None; slice_left=0; t=0; last_boost=0
    def enqueue(jid,when,priority=None):
        st=state[jid]; st['ready_since']=when
        if algorithm=='MLFQ':
            if priority is not None: pri[jid]=priority
            levels[pri[jid]].append(jid)
        else: ready.append(jid)
    def drain(now):
        while pending and pending[0]['arrival']<=now: enqueue(pending.pop(0)['id'],now)
        for done in [x for x in blocked if x[0]<=now]:
            blocked.remove(done); jid=done[1]; st=state[jid]; st['burst_index']+=1; st['remaining']=normalized[next(i for i,z in enumerate(normalized) if z['id']==jid)]['bursts'][st['burst_index']]; enqueue(jid,now)
    limit=100000
    while any(s['completion'] is None for s in state.values()) and t<limit:
        drain(t)
        if algorithm=='MLFQ' and boost_interval and t>0 and t%boost_interval==0:
            allready=[x for q in levels for x in q]
            if current is not None: allready.append(current)
            for q in levels:q.clear()
            for jid in allready: pri[jid]=0; quant[jid]=quantum; levels[0].append(jid)
            if current is not None: current=None
            events.append({'time':t,'event':'priority_boost'})
        if current is not None and algorithm=='MLFQ' and any(levels[p] for p in range(pri[current])):
            enqueue(current,t); current=None
        if current is None:
            if algorithm=='MLFQ':
                current=next((levels[p].pop(0) for p in range(3) if levels[p]),None)
            elif ready:
                if algorithm=='SJF': current=min(ready,key=lambda x:(state[x]['remaining'],next(j['order'] for j in normalized if j['id']==x)))
                else: current=ready[0]
                ready.remove(current)
            if current is not None:
                st=state[current]; waited=t-st['ready_since']; st['waiting']+=waited; st['max_ready_wait']=max(st['max_ready_wait'],waited); st['ready_since']=None
                if st['response'] is None: st['response']=t-next(j['arrival'] for j in normalized if j['id']==current)
                slice_left=quant[current] if algorithm=='MLFQ' else quantum if algorithm=='RR' else 10**9
        if current is None:
            if not pending and not blocked: break
            next_t=min([pending[0]['arrival']] if pending else []+[x[0] for x in blocked])
            if timeline and timeline[-1]['id']=='IDLE' and timeline[-1]['end']==t: timeline[-1]['end']=next_t
            else: timeline.append({'id':'IDLE','start':t,'end':next_t})
            t=next_t; continue
        if not timeline or timeline[-1]['id']!=current or timeline[-1]['end']!=t: timeline.append({'id':current,'start':t,'end':t+1})
        else: timeline[-1]['end']+=1
        st=state[current]; st['remaining']-=1; st['cpu_time']+=1; slice_left-=1; t+=1; drain(t)
        if st['remaining']==0:
            seq=next(j['bursts'] for j in normalized if j['id']==current)
            if st['burst_index']+1<len(seq): blocked.append((t+seq[st['burst_index']+1],current))
            else: st['completion']=t
            current=None
        elif algorithm in ('RR','MLFQ') and slice_left==0:
            if algorithm=='MLFQ':
                pri[current]=min(2,pri[current]+1); quant[current]=quantum*(2**pri[current]); enqueue(current,t)
            else: enqueue(current,t)
            current=None
    if t>=limit: raise RuntimeError('simulation limit reached')
    rows=[]
    for j in normalized:
        s=state[j['id']]; turn=s['completion']-j['arrival']
        rows.append({'id':j['id'],'arrival':j['arrival'],'completion':s['completion'],'turnaround':turn,'waiting':s['waiting'],'response':s['response'],'cpu_time':s['cpu_time'],'io_time':s['io_time'],'max_ready_wait':s['max_ready_wait']})
    makespan=max((x['end'] for x in timeline),default=0); means=lambda k:sum(x[k] for x in rows)/len(rows)
    return {'algorithm':algorithm,'timeline':timeline,'jobs':rows,'events':events,'mean_waiting':means('waiting'),'mean_response':means('response'),'mean_turnaround':means('turnaround'),'cpu_utilization':sum(x['cpu_time'] for x in rows)/makespan if makespan else 0,'assumptions':['离散单CPU tick；CPU与IO段按bursts交替，等待时间只累计就绪队列时间。','FCFS与SJF非抢占；SJF按当前CPU段选择。','RR在每个tick先接纳到达和IO完成，再将时间片耗尽任务放回队尾。','MLFQ采用q/2q/4q时间片，时间片耗尽降级，高级队列可抢占低级任务；IO完成保留当前级别并重置该级时间片。','MLFQ周期提升将运行及就绪任务提升到最高级；模拟结果不证明普遍最优或无饥饿。']}


def disk_allocate(strategy='contiguous',blocks=24,operations=None,block_size=4096) -> dict:
    """【TODO A3】抽象磁盘块的连续/链接/单级索引分配，不改真实磁盘。

    operations=None采用DISK_OPS。每项action=create/delete、name；create的blocks与
    size_bytes二选一。blocks表示请求的数据块数量；size_bytes表示准确逻辑字节。
    允许1..128块、1..32操作、block_size=64..65536。链接指针8字节，索引块一块，
    单索引容量为block_size//8。分别记录逻辑字节、元数据和尾块浪费。
    创建失败不得留下部分分配；删除不存在/重复创建需记录错误；块号0有效。
    输出strategy、block_count、block_size_bytes、files、log、assumptions。
    每步log含operation、success、error、map、allocated_this_step、index_block、
    free_blocks、largest_free_run、free_run_fragmentation、logical_bytes、
    internal_waste_bytes、metadata_bytes、allocated_fraction。
    free_run_fragmentation按1-最大空闲连续段/总空闲定义，无空闲时为0，
    必须说明它是模拟指标。选做toy_head_path/distance不能标为SSD延迟。
    提示：先设计空闲块表示和事务式分配，画出同操作序列下三种策略的块图。
    """
    integer(blocks,1,128,'blocks');integer(block_size,64,65536,'block_size')
    # TODO：分配、释放、失败回滚、空间成本与逐步块图。
    raise StudentTaskPending('A3','students/algorithms.py:disk_allocate')
