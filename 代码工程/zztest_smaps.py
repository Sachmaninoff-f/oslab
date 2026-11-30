
from students.memory import parse_smaps
import json

# 人工模拟一段 Linux smaps 内容
sample = """
7f1234000000-7f1234020000 rw-p 00000000 00:00 0 [heap]
Size:                 128 kB
Rss:                   96 kB
Pss:                   80 kB
Private_Dirty:         64 kB

7f1235000000-7f1235100000 r-xp 00000000 08:01 12345 /usr/lib64/libc.so.6
Size:                1024 kB
Rss:                  512 kB
Private_Dirty:          0 kB

7f1236000000-7f1236100000 rw-p 00000000 00:00 0
Size:                 256 kB
Rss:                  128 kB
Pss:                   64 kB
"""

# 测试1：正常解析
result = parse_smaps(sample)

print("===== 测试1：正常解析 =====")
print(json.dumps(result, indent=2, ensure_ascii=False))

assert len(result) == 3
print("通过：成功解析三个映射区域")

# 测试2：检查特殊标签
assert result[0]['label'] == '[heap]'
print("通过：正确保留 [heap] 标签")

# 测试3：检查文件路径是否隐藏
assert result[1]['label'] == 'libc.so.6'
assert '/usr/lib64/' not in result[1]['label']
print("通过：只保留文件基名")

# 测试4：检查缺失字段
assert 'Pss_KiB' not in result[1]
print("通过：缺少 PSS 时没有补 0")

# 测试5：检查最后一个映射
assert result[2]['address'] == '7f1236000000-7f1236100000'
print("通过：最后一个映射没有丢失")

# 测试6：检查 limit
limited = parse_smaps(sample, limit=1)
assert len(limited) == 1
print("通过：limit=1 时只返回一个映射")

# 测试7：检查空输入
assert parse_smaps('') == []
print("通过：空输入返回空列表")

# 测试8：检查非法 limit
try:
    parse_smaps(sample, limit=0)
    assert False, "非法 limit 没有触发异常"
except Exception:
    print("通过：非法 limit 触发异常")

print("\n所有测试完成！")
