"""文件系统实验。目录限制和协议封装已提供，采集/事件由学生实现。"""
from lab_common import safe_path,result,integer,duration,StudentTaskPending, ROOT
from students.algorithms import disk_allocate
import os
import stat
import time



def get_filesystem_info(path='.') -> dict:
    """【TODO F1】查询实验目录所在文件系统容量和inode。

    path仅在lab-data内，safe_path已拒绝越界和符号链接。
    data含path(相对允许根目录)、capacity(total/used/free/percent)、
    inodes_total、inodes_free、inodes_used、inodes_available。容量单位bytes。
    区分f_ffree与f_favail；不支持inode时明确报不可用，不能补假值。
    容量属于所在文件系统，并非这个目录的大小；本接口不测碎片率。
    提示：阅读os.statvfs与psutil.disk_usage的字段语义。
    """
    target=safe_path(path)
    # TODO：真实采集、计算已用inode、标注数据来源和单位。
    stat = os.statvfs(target)

    # 每个文件系统块的字节数
    block_size = stat.f_frsize or stat.f_bsize
    if block_size <= 0:
        raise OSError('无法获取有效的文件系统块大小')

    # 计算文件系统容量，单位为bytes
    total = stat.f_blocks * block_size
    free = stat.f_bfree * block_size
    used = total - free

    if total > 0:
        percent = used / total * 100
    else:
        percent = 0.0

    capacity = {
        'total': total,
        'used': used,
        'free': free,
        'percent': percent
    }

    # 获取inode信息
    # f_files为inode总数，0通常表示文件系统未提供inode统计
    if (
        hasattr(stat, 'f_files')
        and hasattr(stat, 'f_ffree')
        and hasattr(stat, 'f_favail')
        and stat.f_files > 0
    ):
        inodes_total = stat.f_files
        inodes_free = stat.f_ffree
        inodes_used = inodes_total - inodes_free
        inodes_available = stat.f_favail

        inode_supported = True
    else:
        inodes_total = None
        inodes_free = None
        inodes_used = None
        inodes_available = None

        inode_supported = False

    # 整理返回数据
    data = {
        'path': str(target.relative_to(ROOT)),
        'capacity': capacity,
        'inodes_total': inodes_total,
        'inodes_free': inodes_free,
        'inodes_used': inodes_used,
        'inodes_available': inodes_available
    }

    limitations = [
        '容量数据属于path所在的整个文件系统，不代表该目录自身占用的空间。',
        'f_bfree包含保留空间，f_favail表示普通用户可用的剩余inode数量。',
        '本接口不测量文件系统碎片率。'
    ]

    if not inode_supported:
        limitations.append(
            '当前文件系统未提供有效的inode统计信息，相关字段标记为None。'
        )

    return result(
        'os.statvfs',
        data,
        kind='observation',
        units={
            'capacity': 'bytes',
            'inodes': 'count',
            'percent': 'percent'
        },
        limitations=limitations
    )
    raise StudentTaskPending('F1','students/filesystem.py:get_filesystem_info')


def analyze_file_distribution(path='.',max_files=500) -> dict:
    """【TODO F2】在受限目录内统计文件分布，最多500条/3层/2秒。

    data含count_by_extension、logical_bytes_by_extension、allocated_bytes_by_extension、
    size_bucket_counts、modification_age_counts、largest_files(最多5项)、
    entries_scanned、skipped、partial。空目录应正常返回空统计。
    普通文件才进入文件计数；符号链接不跟随；拒绝越界。大小桶为<1KiB、
    1KiB..<1MiB、>=1MiB；时间桶0..1d、1..7d、7d+，说明未来mtime处理策略。
    用lstat区分逻辑大小和实际块分配字节；到达时间/深度/条数上限标partial。
    单项权限拒绝或文件并发删除须记录跳过，不使已采集内容冒充完整。
    """
    integer(max_files,1,500,'max_files');target=safe_path(path)
    if not target.is_dir():raise ValueError('directory required')
    # TODO：有界遍历、分类统计、范围和截断标记；不遍历系统根目录。

    # 初始化统计字典
    count_by_extension = {}
    logical_bytes_by_extension = {} # 实际大小
    allocated_bytes_by_extension = {} # 磁盘空间战用

    size_bucket_counts = {
        '<1KiB': 0,
        '1KiB..<1MiB': 0,
        '>=1MiB': 0
    }

    modification_age_counts = {
        '0..1d': 0,
        '1..7d': 0,
        '7d+': 0
    }

    largest_files = []

    entries_scanned = 0 # 已经读取的文件数, >= maxfiles 时退出
    skipped = 0
    partial = False

    # 设置2秒时间限制
    start_time = time.monotonic()
    deadline = start_time + 2.0

    # 记录待遍历目录，初始目录深度为0
    directories = [(target, 0)]

    # 记录当前时间，用于计算文件修改时间
    now = time.time()

    # 开始有界遍历
    while directories:

        # 检查时间限制和条目数量限制
        if time.monotonic() >= deadline or entries_scanned >= max_files:
            partial = True
            break

        current_dir, depth = directories.pop()

        try:
            with os.scandir(current_dir) as iterator:

                for entry in iterator:

                    # 检查时间和条目数量限制
                    if (
                        time.monotonic() >= deadline
                        or entries_scanned >= max_files
                    ):
                        partial = True
                        break

                    entries_scanned += 1

                    try:
                        # lstat不跟随符号链接
                        info = os.lstat(entry.path)

                    except OSError:
                        # 文件可能已删除，或者没有访问权限
                        skipped += 1
                        partial = True
                        continue

                    # 判断是否为符号链接
                    if stat.S_ISLNK(info.st_mode):
                        continue

                    # 如果是目录，继续遍历，但最多深入3层
                    if stat.S_ISDIR(info.st_mode):
                        if depth < 3:
                            directories.append((entry.path, depth + 1))
                        else:
                            # 发现更深层目录，但不再进入
                            partial = True
                        continue

                    # 只统计普通文件
                    if not stat.S_ISREG(info.st_mode):
                        continue

                    # 获取文件扩展名
                    extension = os.path.splitext(entry.name)[1].lower()

                    if not extension:
                        extension = '[no_extension]'

                    # 文件逻辑大小
                    logical_size = info.st_size

                    # 文件实际分配的磁盘空间
                    # st_blocks的单位为512字节
                    if hasattr(info, 'st_blocks'):
                        allocated_size = info.st_blocks * 512
                    else:
                        allocated_size = None

                    # 统计扩展名对应的文件数量
                    count_by_extension[extension] = (
                        count_by_extension.get(extension, 0) + 1
                    )

                    # 统计扩展名对应的逻辑大小
                    logical_bytes_by_extension[extension] = (
                        logical_bytes_by_extension.get(extension, 0)
                        + logical_size
                    )

                    # 统计扩展名对应的实际分配空间
                    if allocated_size is None:
                        allocated_bytes_by_extension[extension] = None
                    else:
                        allocated_bytes_by_extension[extension] = (
                            allocated_bytes_by_extension.get(extension, 0)
                            + allocated_size
                        )

                    # 按文件逻辑大小分类
                    if logical_size < 1024:
                        size_bucket_counts['<1KiB'] += 1
                    elif logical_size < 1024 * 1024:
                        size_bucket_counts['1KiB..<1MiB'] += 1
                    else:
                        size_bucket_counts['>=1MiB'] += 1

                    # 按最后修改时间分类
                    age = max(0, now - info.st_mtime)

                    if age < 86400:
                        modification_age_counts['0..1d'] += 1
                    elif age < 7 * 86400:
                        modification_age_counts['1..7d'] += 1
                    else:
                        modification_age_counts['7d+'] += 1

                    # 记录文件信息，用于筛选最大的5个文件
                    file_info = {
                        'path': str(
                            os.path.relpath(entry.path, ROOT)
                        ),
                        'size_bytes': logical_size,
                        'allocated_bytes': allocated_size
                    }

                    largest_files.append(file_info)

        except OSError:
            # 目录本身无法读取
            skipped += 1
            partial = True

        # 如果本轮遍历已经触发限制，停止整个遍历
        if partial and (
            time.monotonic() >= deadline
            or entries_scanned >= max_files
        ):
            break

    # 选出逻辑大小最大的5个文件
    largest_files.sort(
        key=lambda item: item['size_bytes'],
        reverse=True
    )

    largest_files = largest_files[:5]

    # 整理返回数据
    data = {
        'path': str(target.relative_to(ROOT)),
        'count_by_extension': count_by_extension,
        'logical_bytes_by_extension': logical_bytes_by_extension,
        'allocated_bytes_by_extension': allocated_bytes_by_extension,
        'size_bucket_counts': size_bucket_counts,
        'modification_age_counts': modification_age_counts,
        'largest_files': largest_files,
        'entries_scanned': entries_scanned,
        'skipped': skipped,
        'partial': partial
    }

    limitations = [
        '只统计普通文件，不跟随符号链接。',
        '逻辑大小来自st_size，实际分配空间来自st_blocks乘以512。',
        'entries_scanned统计检查过的目录项，包括目录和符号链接。',
        '未来修改时间按0天处理，归入0..1d。',
        '遍历最多500条目录项、深入3层，运行时间限制约为2秒。',
        '目录遍历期间文件可能发生变化，因此结果是一次有限时间的观测。'
    ]

    if skipped > 0:
        limitations.append(
            '部分文件或目录因权限不足、文件消失或其他系统错误而跳过。'
        )

    if not hasattr(os.stat_result, 'st_blocks'):
        limitations.append(
            '当前平台不支持st_blocks，无法准确统计文件实际分配空间。'
        )

    return result(
        'os.scandir + os.lstat',
        data,
        kind='observation',
        units={
            'logical_bytes_by_extension': 'bytes',
            'allocated_bytes_by_extension': 'bytes',
            'largest_files': 'bytes',
            'entries_scanned': 'count',
            'skipped': 'count'
        },
        limitations=limitations
    )
    raise StudentTaskPending('F2','students/filesystem.py:analyze_file_distribution')


def trace_file_access(path='.',seconds=3) -> dict:
    """【TODO F3】Linux inotify有界观察单层目录事件。

    seconds=0.1..10；最多32事件；必须关闭文件描述符并按时返回。
    data含events([{name,events:[类型]}])、requested_seconds、duration_seconds、
    truncated、overflow。至少区分ACCESS/OPEN/MODIFY/CLOSE/CREATE/DELETE及溢出。
    平台不支持返回ok=false/error=UNSUPPORTED_PLATFORM；这不等于已实现。
    事件可能合并；不递归，不识别每次read的PID与字节数；空事件也不能证明无访问。
    提示：先查inotify系统接口；可以用ctypes或经课程确认的依赖，不必为事件提权。
    """
    duration(seconds,0.1,10);target=safe_path(path)
    if os.name!='posix' or not os.path.exists('/proc/self'): return result('inotify',error='UNSUPPORTED_PLATFORM',limitations=['inotify仅支持Linux'])
    import ctypes, select, struct
    libc=ctypes.CDLL(None,use_errno=True)
    init=getattr(libc,'inotify_init1',None)
    if init is None: return result('inotify',error='UNSUPPORTED_PLATFORM',limitations=['系统未提供inotify_init1'])
    fd=init(os.O_NONBLOCK | getattr(os,'O_CLOEXEC',0))
    if fd<0: raise OSError(ctypes.get_errno(),os.strerror(ctypes.get_errno()))
    mask={'ACCESS':0x1,'MODIFY':0x2,'CLOSE_WRITE':0x8,'CLOSE_NOWRITE':0x10,'OPEN':0x20,'CREATE':0x100,'DELETE':0x200,'Q_OVERFLOW':0x4000}
    watch_mask=0x1|0x2|0x8|0x10|0x20|0x100|0x200
    events=[]; overflow=False; truncated=False; started=time.monotonic(); deadline=started+seconds
    try:
        add=libc.inotify_add_watch; add.argtypes=[ctypes.c_int,ctypes.c_char_p,ctypes.c_uint32]; add.restype=ctypes.c_int
        wd=add(fd,os.fsencode(target),watch_mask)
        if wd<0: raise OSError(ctypes.get_errno(),os.strerror(ctypes.get_errno()))
        while len(events)<32:
            remaining=deadline-time.monotonic()
            if remaining<=0: break
            ready,_,_=select.select([fd],[],[],remaining)
            if not ready: break
            try: buf=os.read(fd,65536)
            except BlockingIOError: continue
            offset=0
            while offset+16<=len(buf):
                event_wd, bits, cookie, name_len=struct.unpack_from('iIII',buf,offset)
                end=offset+16+name_len
                if end>len(buf): truncated=True; break
                raw=buf[offset+16:end].split(b'\0',1)[0]
                name=os.fsdecode(raw) if raw else ''
                if bits & mask['Q_OVERFLOW']: overflow=True
                labels=[label for label,bit in mask.items() if label!='Q_OVERFLOW' and bits&bit]
                if labels:
                    events.append({'name':name,'events':labels})
                    if len(events)>=32:
                        truncated=True
                        if end<len(buf): truncated=True
                        break
                offset=end
    finally:
        os.close(fd)
    elapsed=min(time.monotonic()-started,seconds)
    return result('inotify',{'events':events[:32],'requested_seconds':seconds,'duration_seconds':elapsed,'truncated':truncated,'overflow':overflow},units={'duration_seconds':'seconds','events':'events'},limitations=['只观察目标目录这一层；内核可能合并事件，无法识别读取进程或字节数。','无事件不代表没有访问；达到32条或缓冲区溢出时结果可能不完整。'])


def simulate_disk_allocation(strategy='contiguous',blocks=24,operations=None,block_size=4096) -> dict:
    """【已提供调用框架】学生实现A3后，本工具自动得到教学分配结果。"""
    return result('students.algorithms.disk_allocate',disk_allocate(strategy,blocks,operations,block_size),
                  kind='simulation',units={'space':'abstract blocks'})
