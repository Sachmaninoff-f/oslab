"""内存实验。get_memory_info是已提供的示例，其余TODO由学生完成。"""
from lab_common import psutil,result,own_process,integer,duration,StudentTaskPending
from students.algorithms import REFERENCE,page_replace
import re
import sys
import os
import time
from datetime import datetime, timezone


def get_memory_info() -> dict:
    """【已提供示例】真实内存快照，展示采集、单位和局限的统一写法。

    请据此实现其他接口，勿由一次快照推断局部性或抖动。
    该函数在内存任务中仅用作环境基线，不计作学生独立实现。
    """
    vm,swap=psutil.virtual_memory(),psutil.swap_memory()
    data={k:getattr(vm,k) for k in ['total','available','used','free','percent']}
    data['swap']=swap._asdict()
    return result('psutil.virtual_memory / swap_memory',data,
                  units={'memory':'bytes','percent':'percent'},limitations=[
                      'available是估计值；一次快照不足以证明抖动。',
                      'swap.total=0表示未配置可用交换区，不能据此断言无缺页。'])


def list_top_processes(limit: int=5) -> dict:
    """【TODO M1】列出同用户进程中RSS最高的limit项。

    输入：limit为1..10，基本参数校验已提供。
    输出：result(...,data={'processes':[{'pid':int,'ppid':int,'name':str,
        'rss':int}], 'excluded':int},units={'rss':'bytes'})，kind=observation。
    行为：只统计当前真实UID；RSS降序；少于limit时返回全部实际项。
    边界：遍历时进程可退出或拒绝访问，跳过并记录excluded；不能伪造PID。
    提示：查看psutil.process_iter，避免向模型发送命令行或环境中的秘密。
    """
    integer(limit,1,10,'limit')
    # TODO：过滤、采样和排序；每项结果必须来自当前真实进程。

    current_uid = os.getuid()
    processes = []
    excluded = 0
    for proc in psutil.process_iter():
        try:
            uid = proc.uids().real
            if uid != current_uid:
                continue
            rss = proc.memory_info().rss
            processes.append({
                'pid': proc.pid,
                'ppid': proc.ppid(),
                'name': proc.name(),
                'rss': rss
            })
        except(psutil.NoSuchProcess, psutil.AccessDenied):
            excluded += 1
            continue

    processes.sort(key=lambda p: p['rss'], reverse=True)
    top_proc = processes[:limit]
    data = {
        'processes': top_proc,
        'excluded': excluded
    }
    return result(
        'psutil.process_iter / memory_info',
        data,
        units={'rss': 'bytes'},
    )
    raise StudentTaskPending('M1','students/memory.py:list_top_processes')


def parse_smaps(text: str,limit: int=12) -> list:
    """【TODO M2a】将给定的Linux smaps文本解析为最多limit个映射。

    返回list[dict]，每项含address、permissions、label及实际存在的
    Size_KiB、Rss_KiB、Pss_KiB、Private_Dirty_KiB。值按KiB保留，缺字段不补0。
    处理多映射、匿名段、空输入、不含PSS的记录及最后一段。
    label仅保留文件基名或[heap]一类标签，不泄露完整文件路径。
    这是纯解析函数，可在任意平台用人工短文本独立测试。
    """
    integer(limit,1,20,'limit')
    # TODO：识别映射头与后续指标的所属关系，截断需由调用者声明。
    target_fields = {
        'Size': 'Size_KiB',
        'Rss': 'Rss_KiB',
        'Pss': 'Pss_KiB',
        'Private_Dirty': 'Private_Dirty_KiB'
    }
    mappings = []
    current = None
    header_pattern = re.compile(
        r'^([0-9a-fA-F]+-[0-9a-fA-F]+)\s+(\S{4})\s+'
    )
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        match = header_pattern.match(line)
        if match:
            if current is not None:
                mappings.append(current)
                if len(mappings) >= limit:
                    break
            parts = line.split(maxsplit=5)
            #a header like: 7f1234000000-7f1234020000 rw-p 00000000 00:00 0 [heap]
            raw_label = parts[5] if len(parts) > 5 else ''
            if raw_label.startswith('[') and ']' in raw_label:
                label = raw_label.split(']', 1)[0] + ']'
            elif raw_label:
                label = os.path.basename(raw_label)
            else:
                label = ''
            current = {
                'address': match.group(1),
                'permissions': match.group(2),
                'label': label
            }
            continue
        if current is not None:
            metric_match = re.match(
                r'^(\w+):\s+(\d+)\s+kB\b',
                line
            )
            if metric_match:
                field = metric_match.group(1)
                value = int(metric_match.group(2))
                if field in target_fields:
                    current[target_fields[field]] = value
    if current is not None and len(mappings) < limit:
        mappings.append(current)
    return mappings
    raise StudentTaskPending('M2a','students/memory.py:parse_smaps')


def get_process_memory(pid: int,max_maps: int=12) -> dict:
    """【TODO M2】读取同用户进程RSS与有界smaps映射。

    own_process权限检查已提供。输出data含pid、name、memory(psutil字节字段)、
    maps(parse_smaps结果)、maps_partial。读取文本最多2,000,000字节，映射最多20。
    Linux读/proc/PID/smaps；其他平台可保留psutil项并声明maps不可用。
    RSS可能重复计入共享页，不能等同私有物理内存；一次映射列表可不完整。
    若进程退出/权限拒绝，让异常交给Server返回错误，勿返回成功的零值。
    """
    integer(max_maps,1,20,'max_maps');proc=own_process(pid)
    # TODO：真实读取proc、调用自己的parse_smaps，再使用result封装。
    name = proc.name()
    memory = proc.memory_info()._asdict()

    maps = []
    maps_partial = False
    limitations = [
        'RSS可能重复诗篇共享页, 不能等同于私有物理内存. '
    ]    

    if sys.platform.startswith('linux'):
        smaps_path = f'/proc/{pid}/smaps'
        with open(smaps_path, 'rb') as f:
            raw = f.read(2_000_001)
        truncated = len(raw) > 2_000_000
        raw = raw[:2_000_000]
        smaps_text = raw.decode('utf-8', errors='replace')
        maps = parse_smaps(smaps_text, max_maps)
        header_pattern = re.compile(
            r'^[0-9a-fA-F]+-[0-9a-fA-F]+\s+\S{4}\s+',
            re.MULTILINE # 内部行首
        )
        total_maps = len(header_pattern.findall(smaps_text))
        maps_partial = truncated or total_maps > max_maps
        if maps_partial:
            limitations.append('映射列表可能不完整，已按读取字节数和映射数量限制截断。')
    else :
        limitations.append('当前平台不是Linux，无法读取/proc/PID/smaps。')
        maps_partial = True
    data = {
        'pid': pid,
        'name': name,
        'memory': memory,
        'maps': maps,
        'maps_partial': maps_partial
    }   
    return result(
        'psutil.Process.memory_info + /proc/PID/smaps',
        data,
        units={
            'memory': 'bytes',
            'maps': 'KiB'
        },
        limitations=limitations
    ) 
    raise StudentTaskPending('M2','students/memory.py:get_process_memory')


def analyze_memory_patterns(pages: list[int]|None=None) -> dict:
    """【TODO M3】分析显式引用序列的复用与相邻页号代理指标。

    None使用REFERENCE。1..128项，每项0..4095的整数，禁止bool。
    输出data：length、distinct_pages、repeated_references、mean_reuse_interval、
    adjacent_page_ratio。复用间隔定义为同页相邻两次出现的索引之差；无复用为None。
    相邻比例定义为相邻访问中abs(页号差)<=1的比例；单项序列定义为0。
    kind=simulation；单位分别为references与fraction。
    结果仅描述输入序列，不能由此认定当前真实程序的时间/空间局部性。
    """
    pages=REFERENCE if pages is None else pages
    # TODO：校验序列、定义分母和无复用情况，再计算指标。

    if not isinstance(pages, list):
        raise ValueError("pages must be a list")
    if not 1 <= len(pages) <= 128:
        raise ValueError("pages length must be between 1 and 128")
    for page in pages:
        if isinstance(page, bool) or not isinstance(page, int):
            raise ValueError("each page must be an integer")
        if not 0 <= page <= 4095:
            raise ValueError("each page must be between 0 and 4095")

    length = len(pages)
    distinct_pages = len(set(pages))
    repeated_references = length - distinct_pages

    last_seen = {}
    reuse_intervals = []
    for index, page in enumerate(pages):
        if page in last_seen:
            interval = index - last_seen[page]
            reuse_intervals.append(interval)
        last_seen[page] = index
    if reuse_intervals:
        mean_reuse_interval = (
            sum(reuse_intervals) / len(reuse_intervals)
        )
    else:
        mean_reuse_interval = None
    if length == 1:
        adjacent_page_ratio = 0.0
    else:
        adjacent_count = 0
        for index in range(1, length):
            if abs(pages[index] - pages[index - 1]) <= 1:
                adjacent_count += 1
        adjacent_page_ratio = adjacent_count / (length - 1)
    data = {
        "length": length,
        "distinct_pages": distinct_pages,
        "repeated_references": repeated_references,
        "mean_reuse_interval": mean_reuse_interval,
        "adjacent_page_ratio": adjacent_page_ratio
    }
    return result(
        "explicit page reference sequence",
        data,
        units={
            "length": "references",
            "distinct_pages": "pages",
            "repeated_references": "references",
            "mean_reuse_interval": "references",
            "adjacent_page_ratio": "fraction"
        },
        kind="simulation",
        limitations=[
            "结果仅描述输入的页号序列，不能据此认定真实程序的时间或空间局部性。"
        ]
    )



    raise StudentTaskPending('M3','students/memory.py:analyze_memory_patterns')


def simulate_page_fault(algorithm='FIFO',frames=3,pages=None,seed=42) -> dict:
    """【已提供调用框架】计算逻辑位于students/algorithms.py的A1。

    完成page_replace后本接口即可调用；未实现异常由Server变成NOT_IMPLEMENTED。
    """
    return result('students.algorithms.page_replace',
                  page_replace(REFERENCE if pages is None else pages,frames,algorithm,seed),
                  kind='simulation',units={'fault_rate':'fraction','faults':'count'})

def _parse_proc_stat_faults(text: str) -> dict:
    end = text.rfind(')')
    if end == -1:
        raise ValueError("无效的 /proc/PID/stat 内容")
    fields = text[end + 1:].split()
    if len(fields) <= 9:
        raise ValueError("stat字段数量不足")
    return {
        'minor_faults': int(fields[7]),
        'major_faults': int(fields[9])
    }
def read_proc_faults(pid: int) -> dict:
    """【TODO M4a】解析/proc/PID/stat中的minor_faults、major_faults累计计数。

    输出{'minor_faults':int,'major_faults':int}。comm名称可含空格及括号，不能对
    整行直接split后用固定下标。调用者负责同用户检查；本函数不改内核计数。
    可自行另写纯文本解析函数，用包含特殊comm的短样本验证字段位置。
    """
    """     一个/proc/PID/stat格式大概是: 
            PID (comm) state ppid pgrp session ... minflt cminflt majflt ...
    """

    if isinstance(pid, bool) or not isinstance(pid, int) or pid <= 0:
        raise ValueError("pid must be an positive integer")
    with open(f'/proc/{pid}/stat', 'r') as f:
        text = f.read()
    return _parse_proc_stat_faults(text)


    raise StudentTaskPending('M4a','students/memory.py:read_proc_faults')


def sample_process_memory(pid: int,samples=3,interval=0.2) -> dict:
    """【TODO M4】对同用户存活进程做有界时间序列采样。

    samples=2..10、interval=0.1..0.5秒。保留创建时间以识别PID复用。
    data含pid、samples(list)、delta(dict)。每行有sampled_at、monotonic_seconds、
    rss_bytes、system_swap_in_bytes、system_swap_out_bytes，Linux加minor/major_faults。
    delta为末项减首项；两种时钟用途不同，实际间隔需保留。不可无限采样。
    全局swap差不等于该进程IO；minor/major fault、RSS变化和抖动须区分。
    """
    integer(samples,2,10,'samples');duration(interval,0.1,0.5);proc=own_process(pid)
    # TODO：采样、存活和PID复用检查、计数差与局限说明。

    create_time = proc.create_time()
    is_linux = sys.platform.startswith('linux')
    sample_list = []

    def check_process():
        try:
            current = psutil.Process(pid)
            if not current.is_running() or current.create_time() != create_time:
                raise ValueError('process exited or PID was reused')
        except psutil.NoSuchProcess:
            raise ValueError('process exited or PID was reused')
            
    for index in range(samples):
        check_process()

        sampled_at = datetime.now(timezone.utc).isoformat()
        monotonic_seconds = time.monotonic()

        rss_bytes = proc.memory_info().rss
        swap = psutil.swap_memory()

        item = {
            'sampled_at': sampled_at,
            'monotonic_seconds': monotonic_seconds,
            'rss_bytes': rss_bytes,
            'system_swap_in_bytes': swap.sin,
            'system_swap_out_bytes': swap.sout
        }

        if is_linux:
            faults = read_proc_faults(pid)
            item['minor_faults'] = faults['minor_faults']
            item['major_faults'] = faults['major_faults']

        check_process()
        sample_list.append(item)

        if index < samples - 1:
            time.sleep(interval)
    first = sample_list[0]
    last = sample_list[-1]

    delta = {
        'rss_bytes': last['rss_bytes'] - first['rss_bytes'],
        'system_swap_in_bytes': last['system_swap_in_bytes'] - first['system_swap_in_bytes'],
        'system_swap_out_bytes': last['system_swap_out_bytes'] - first['system_swap_out_bytes'],
        'elapsed_monotonic_seconds': last['monotonic_seconds'] - first['monotonic_seconds']
    }
    if is_linux:
        delta['minor_faults'] = (
            last['minor_faults'] - first['minor_faults']
        )
        delta['major_faults'] = (
            last['major_faults'] - first['major_faults']
        )

    data = {
        'pid': pid,
        'samples': sample_list,
        'delta': delta
    }
    return result(
        'psutil.Process.memory_info + psutil.swap_memory + /proc/PID/stat',
        data,
        units={
            'rss_bytes': 'bytes',
            'system_swap_in_bytes': 'bytes',
            'system_swap_out_bytes': 'bytes',
            'minor_faults': 'count',
            'major_faults': 'count',
            'elapsed_monotonic_seconds': 'seconds'
        },
        limitations=[
            'system swap是全局系统统计，不能当作当前进程的独立IO。',
            'minor/major faults是缺页次数，不能直接等同于磁盘读写次数。',
            'RSS变化不等于物理内存使用量的等量变化。',
            '一次有限时间采样不足以单独证明内存抖动。'
        ]
    )




    raise StudentTaskPending('M4','students/memory.py:sample_process_memory')
 