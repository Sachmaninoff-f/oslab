import os
import json
from students.memory import get_process_memory

# 获取当前Python程序自己的PID
pid = os.getpid()

# 读取当前进程的内存信息
result = get_process_memory(pid, max_maps=5)

# 打印结果
print(json.dumps(result, indent=2, ensure_ascii=False))

# 基本检查
assert result['ok'] is True

data = result['data']

assert data['pid'] == pid
assert isinstance(data['name'], str)
assert isinstance(data['memory'], dict)
assert data['memory']['rss'] > 0
assert isinstance(data['maps'], list)
assert len(data['maps']) <= 5
assert isinstance(data['maps_partial'], bool)

print("基本测试通过！")

# 测试非法参数
try:
    get_process_memory(pid, max_maps=0)
except ValueError:
    print("非法参数测试通过！")
else:
    raise AssertionError("max_maps=0 时应该报错")
